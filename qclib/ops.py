"""Copy, move and delete, as background jobs.

A Job runs in its own thread and never touches the screen, because curses is not made
for threads. When it needs an answer ("file exists") it puts a question in
Job.question and waits; the main thread shows the dialog and replies. A new file is
written under a temporary name and moved into place at the end, so an aborted copy
never leaves a half-written file or a damaged old one.
"""

import errno
import hashlib
import os
import posixpath
import shlex
import shutil
import stat
import tempfile
import threading
import time

from . import undo
from .i18n import T
from .term import commas, fit, fit_mid, human, ui
from .trashbin import trash
from .vfs import LOCAL, ShellFS
from .widgets import Cancelled, Form, ask, modal, prompt

JOBS = []
QUEUED = ("copy", "move", "sync")  # these wait for each other: two at once make a disk slower
queue = True  # setting
CHUNK = 8 << 20


# ---------------------------------------------------------------- job


def _uncache(f):
    """Out of memory with a new file, so that the disk or USB stick itself is read."""
    os.fsync(f.fileno())
    os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


class _Reader:
    """Counts the bytes read, allows pausing and aborting, and can keep a checksum."""

    def __init__(self, f, job, sum=None):
        self.f, self.job, self.sum = f, job, sum

    def read(self, n=-1):
        self.job.check()
        b = self.f.read(n)
        self.job.advance(len(b))
        if self.sum:
            self.sum.update(b)
        return b


class Job(threading.Thread):
    """kind: copy, move, trash, delete, sync or undo."""

    def __init__(
        self, kind, sfs, sources, dfs=None, dst="", follow=False, into=True, pairs=(), overwrite=None, verify=False
    ):
        super().__init__(daemon=True)
        self.kind, self.sfs, self.sources, self.dfs, self.dst = kind, sfs, sources, dfs, dst
        self.follow, self.into, self.pairs = follow, into, pairs
        self.verify, self.checked = verify, 0
        self.passes = 2 if verify else 1  # checking reads every byte a second time
        self.total = self.files = self.done = self.fdone = 0
        self.cur, self.csize, self.cdone = "", 0, 0
        self.paused = self.cancel = self.scanning = False
        self.policy, self.skip_errors = overwrite, False
        self.question, self.answer, self._ev = None, None, threading.Event()
        self.error, self.finished, self.skipped = None, False, 0
        self.t0, self.background = time.monotonic(), False
        self.moved = []  # for Ctrl+Z, see undo.py
        self.before = []  # jobs that go first

    TITLES = {
        "copy": "Copy",
        "move": "Move",
        "trash": "Move to trash",
        "delete": "Delete",
        "sync": "Synchronize",
        "undo": "Undo",
    }

    @property
    def title(self):
        return T(self.TITLES[self.kind])

    # ---- helpers for the worker thread
    def check(self):
        while self.paused and not self.cancel:
            time.sleep(0.05)
        if self.cancel:
            raise Cancelled

    def advance(self, n):
        self.done += n
        self.cdone += n

    def ask(self, *q):
        self._ev.clear()
        self.question = q
        while not self._ev.wait(0.2):
            if self.cancel:
                raise Cancelled
        return self.answer

    def reply(self, a):
        self.question, self.answer = None, a
        if a in (None, "abort"):
            self.cancel = True
        self._ev.set()

    def guard(self, name, fn):
        """Run fn; on an error the user decides. False = skipped."""
        while True:
            self.check()
            try:
                r = fn()
                return True if r is None else r
            except OSError as e:
                if self.skip_errors:
                    self.skipped += 1
                    return False
                a = self.ask("error", name, e.strerror or str(e))
                if a == "retry":
                    continue
                if a == "skip_all":
                    self.skip_errors = True
                self.check()
                self.skipped += 1
                return False

    # ---- execution
    def run(self):
        try:
            while self.waiting:
                self.check()
                time.sleep(0.05)
            self.t0 = time.monotonic()
            self._run()
        except Cancelled:
            pass
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            undo.add(self.moved)
            self.finished = True

    @property
    def waiting(self):
        return any(not j.finished for j in self.before)

    def _undo(self):
        """Put everything back, the last one first. What fails can be tried again with Ctrl+Z."""
        todo, back = list(self.pairs), {i[2] for i in self.pairs}
        self.moved = todo  # should it stop halfway
        for n, (now, info, was) in enumerate(todo):
            if now in back and info is None:  # a and b were swapped: free both names first
                tmp = tempfile.mktemp(prefix=".qc-undo-", dir=os.path.dirname(now))
                os.rename(now, tmp)
                todo[n] = (tmp, info, was)
        self.files = len(todo)

        def put(now, info, was):
            if os.path.lexists(was):
                raise OSError(T("{0} exists again").format(was))
            os.makedirs(os.path.dirname(was), exist_ok=True)
            if self._item(LOCAL, now, LOCAL, was, True) is False:
                return False
            if info:
                os.unlink(info)

        left = list(todo)
        try:
            for item in reversed(todo):
                if self.guard(item[2], lambda: put(*item)):
                    left.remove(item)
        finally:
            self.moved = left

    def _run(self):
        """The work itself, by kind of job."""
        if self.kind == "undo":
            return self._undo()
        if self.kind == "trash":
            self.files = len(self.sources)
            for p in self.sources:
                self.cur = p
                self.guard(p, lambda: self.moved.append(trash(p)))
                self.fdone += 1
            return
        if self.kind == "delete":
            if not self.sfs.local:
                self.cur = self.sources[0]
                self.sfs.begin()
                try:
                    self.sfs.remove_tree(self.sources)
                except BaseException:
                    self.sfs.rollback()
                    raise
                self.sfs.commit()
                return
            self.scan(self.sources)
            for p in self.sources:
                self.delete(p)
            return
        if self.kind == "sync":
            self.files = len(self.pairs)
            self.total = sum(LOCAL.stat(s).size for s, d in self.pairs if s and LOCAL.stat(s))
            self.policy = "over"
            for s, d in self.pairs:
                if s is None:
                    self.guard(d, lambda: self.moved.append(trash(d)))
                    self.fdone += 1
                else:
                    self.guard(d, lambda: os.makedirs(os.path.dirname(d), exist_ok=True))
                    self.item(LOCAL, s, LOCAL, d, False)
            return
        move = self.kind == "move"
        fast = self.sfs.local and self.dfs.local
        targets = [(s, self.dfs.join(self.dst, posixpath.basename(s)) if self.into else self.dst) for s in self.sources]
        if not (move and fast and all(self.same_dev(s, d) for s, d in targets)):
            self.scan(self.sources)
        else:
            self.files = len(self.sources)
        if fast:
            for s, d in targets:
                self.item(self.sfs, s, self.dfs, d, move)
            return
        # Through an archive or SSH: remove sources only once the destination is committed.
        self.dfs.begin()
        try:
            ok = [s for s, d in targets if self.item(self.sfs, s, self.dfs, d, False)]
        except BaseException:
            self.dfs.rollback()
            raise
        self.dfs.commit()
        if move and ok:
            self.cur = T("deleting source files")
            self.sfs.begin()
            try:
                self.sfs.remove_tree(ok)
            except BaseException:
                self.sfs.rollback()
                raise
            self.sfs.commit()

    @staticmethod
    def same_dev(s, d):
        try:
            return os.lstat(s).st_dev == os.stat(os.path.dirname(d) or "/").st_dev
        except OSError:
            return False

    def scan(self, paths):
        """Count files and bytes first, for the progress bar."""
        self.scanning = True

        def walk(p, e):
            self.check()
            if e is None:
                return
            if e.isdir and (not e.islink or self.follow):
                try:
                    for c in self.sfs.list(p):
                        walk(self.sfs.join(p, c.name), c)
                except (OSError, RecursionError):
                    pass
            else:
                self.files += 1
                self.total += 0 if e.islink and not self.follow else e.size * self.passes

        for p in paths:
            self.cur = p
            walk(p, self.sfs.stat(p))
        self.scanning = False

    def delete(self, p):
        def rm():
            self.cur = p
            if os.path.isdir(p) and not os.path.islink(p):
                ok = True
                for n in os.listdir(p):
                    ok = self.delete(os.path.join(p, n)) and ok
                if ok:
                    os.rmdir(p)
                return ok
            size = os.lstat(p).st_size
            os.unlink(p)
            self.fdone += 1
            self.done += size

        return self.guard(p, rm)

    def item(self, sfs, s, dfs, d, move):
        """Copy or move s (recursively) to d. True if everything succeeded."""
        return self.guard(s, lambda: self._item(sfs, s, dfs, d, move))

    def _item(self, sfs, s, dfs, d, move):
        self.cur, self.cdone, self.csize = s, 0, 0
        e = sfs.stat(s)
        if e is None:
            raise FileNotFoundError(errno.ENOENT, T("does not exist (any more)"))
        both = sfs.local and dfs.local
        t = dfs.stat(d)
        if both and t:
            rs, rd = os.path.realpath(s), os.path.realpath(d)
            if os.path.lexists(d) and os.path.samestat(os.lstat(s), os.lstat(d)) and move and s != d:
                if s.lower() == d.lower():  # only the letter case differs
                    os.rename(s, d)
                    self.moved.append((d, None, s))
                    return
            if rs == rd and not e.islink:
                raise OSError(T("source and destination are the same"))
        aslink = e.islink and not self.follow
        if e.isdir and not aslink:
            if sfs is dfs or both:
                a = os.path.realpath(s) if both else s
                b = os.path.realpath(d) if both else d
                if b == a or b.startswith(a.rstrip("/") + "/"):
                    raise OSError(T("cannot put a folder inside itself"))
            if t and not t.isdir:
                raise OSError(T("destination exists and is not a folder: {0}").format(d))
            if move and both and not t:
                try:
                    os.rename(s, d)
                    self.moved.append((d, None, s))
                    self.fdone += 1
                    return
                except OSError as x:
                    if x.errno != errno.EXDEV:
                        raise
            if not t:
                if sfs is dfs and isinstance(dfs, ShellFS) and not self.follow:
                    dfs.clone(s, d)  # one command for the whole tree
                    self.verify_clone(dfs, s, d)
                    return
                dfs.mkdir(d)
            ok, known = True, len(self.moved)
            for c in sfs.list(s):
                ok = self.item(sfs, sfs.join(s, c.name), dfs, dfs.join(d, c.name), move) and ok
            if both and not t:
                shutil.copystat(s, d)
            if move and ok:
                os.rmdir(s)
                if not t:  # a new folder goes back as a whole, not file by file
                    self.moved[known:] = [(d, None, s)]
            return ok
        # file or link
        if t:
            if t.isdir and not t.islink:
                raise OSError(T("destination is a folder: {0}").format(d))
            d = self.conflict(sfs, s, e, dfs, d, t)
            if d is None:
                self.skipped += 1
                self.done += 0 if aslink else e.size * self.passes
                self.fdone += 1
                return False
            if isinstance(d, tuple):  # append
                self.append(s, d[1])
                if move:
                    os.unlink(s)
                self.fdone += 1
                return
        self.csize = 0 if aslink else e.size * self.passes
        if move and both:
            try:
                os.rename(s, d)
                self.moved.append((d, None, s))
                self.advance(self.csize)
                self.fdone += 1
                return
            except OSError as x:
                if x.errno != errno.EXDEV:
                    raise
        if sfs is dfs and isinstance(dfs, ShellFS) and not self.follow:
            dfs.clone(s, d)
            self.verify_clone(dfs, s, d)
            self.advance(self.csize)
            self.fdone += 1
            return
        if aslink:
            if not dfs.local:
                raise OSError(T("symbolic links cannot be stored here"))
            tmp = tempfile.mktemp(prefix=".qc-", dir=os.path.dirname(d))
            os.symlink(e.target, tmp)
            os.replace(tmp, d)
        elif both:
            self.copy_local(s, d)
        else:
            if e.broken:
                raise OSError(T("file is damaged or unreadable"))
            if sfs.local and not stat.S_ISREG(os.stat(s).st_mode):
                raise OSError(T("special file (device, pipe or socket)"))
            with sfs.open(s) as f:
                r = _Reader(f, self, hashlib.sha256() if self.verify else None)
                dfs.put(d, r, e.size, e.mtime, e.mode)
            if self.verify:
                self.verify_put(dfs, d, r.sum)
        if move:
            os.unlink(s)
            self.moved.append((d, None, s))
        self.fdone += 1

    def conflict(self, sfs, s, e, dfs, d, t):
        """Destination path, None (skip) or ("append", path)."""
        while True:
            p = self.policy
            if p == "newer":
                p = "over" if e.mtime > t.mtime + 1 else "skip"
            if p is None:
                a = self.ask("exists", s, e, d, t, sfs.local and dfs.local)
                self.check()
                if isinstance(a, tuple):
                    d = dfs.join(posixpath.dirname(d), a[1])
                    t = dfs.stat(d)
                    if t is None:
                        return d
                    continue
                if a.endswith("_all"):
                    self.policy = p = a[:-4]
                    if p == "newer":
                        continue
                else:
                    p = a
            if p == "append":
                return ("append", d)
            return d if p == "over" else None

    def append(self, s, d):
        with open(s, "rb") as r, open(d, "ab") as w:
            shutil.copyfileobj(_Reader(r, self), w, 1 << 18)

    def copy_local(self, s, d):
        """Copy through a temporary file; instant on btrfs/xfs thanks to reflinks."""
        fs = os.open(s, os.O_RDONLY | os.O_NONBLOCK)
        tmp = None
        try:
            st = os.fstat(fs)
            if not stat.S_ISREG(st.st_mode):
                raise OSError(T("special file (device, pipe or socket)"))
            fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(d))
            try:
                kernel = True
                while True:
                    self.check()
                    n = 0
                    if kernel:
                        try:
                            n = os.copy_file_range(fs, fd, CHUNK)
                        except OSError as e:
                            if e.errno in (errno.ENOSPC, errno.EIO, errno.EDQUOT):
                                raise
                            kernel = False
                        if n == 0:  # done, or not supported (/proc)
                            kernel = False
                            continue
                    else:
                        b = os.read(fs, 1 << 20)
                        n, v = len(b), memoryview(b)
                        while v:
                            v = v[os.write(fd, v) :]
                    if not n:
                        break
                    self.advance(n)
            finally:
                os.close(fd)
            shutil.copystat(s, tmp)
            if os.geteuid() == 0:
                os.chown(tmp, st.st_uid, st.st_gid)
                os.chmod(tmp, stat.S_IMODE(st.st_mode))
            if self.verify:
                self.verify_local(fs, tmp)
            os.replace(tmp, d)
            tmp = None
        finally:
            os.close(fs)
            if tmp and os.path.lexists(tmp):
                os.unlink(tmp)

    # ---- checking a copy (verify)
    def compare(self, same):
        if not same:
            raise OSError(T("the copy differs from the source"))
        self.checked += 1

    def verify_local(self, fs, tmp):
        """Compare byte by byte, before the copy takes its place: a bad one never replaces anything."""
        self.cur = T("checking {0}").format(self.cur)
        with open(tmp, "rb") as r:
            _uncache(r)
            os.lseek(fs, 0, os.SEEK_SET)
            a, b = _Reader(os.fdopen(os.dup(fs), "rb"), self), r
            with a.f:
                while True:
                    x = a.read(1 << 20)
                    if x != b.read(1 << 20):
                        self.compare(False)
                    if not x:
                        return self.compare(True)

    def verify_put(self, dfs, d, want):
        """Read the copy back from the archive or other computer; the source was summed while copying."""
        self.cur = T("checking {0}").format(d)
        with dfs.open(d) as f:
            if dfs.local:
                _uncache(f)
            r = _Reader(f, self, hashlib.sha256())
            while r.read(1 << 20):
                pass
        self.compare(r.sum.digest() == want.digest())

    def verify_clone(self, dfs, s, d):
        """A copy made by the other side itself is also compared there."""
        if self.verify:
            self.cur = T("checking {0}").format(d)
            out = dfs.run(f"diff -rq --no-dereference -- {shlex.quote(s)} {shlex.quote(d)} || [ $? = 1 ]")
            self.compare(not out.strip())

    # ---- display
    def stats(self):
        t = max(time.monotonic() - self.t0, 0.01)
        speed = self.done / t
        eta = (self.total - self.done) / speed if speed > 0 and self.total > self.done else 0
        frac = self.done / self.total if self.total else self.fdone / self.files if self.files else 0
        return min(frac, 1), speed, eta


def serve(job):
    """Answer a job's pending question (in the main thread)."""
    q = job.question
    if not q:
        return
    if q[0] == "error":
        i = ask(job.title, f"{q[1]}\n\n{q[2]}", (T("Skip"), T("Skip all"), T("Retry"), T("Abort")), True)
        job.reply("abort" if i is None else ("skip", "skip_all", "retry", "abort")[i])
        return
    _, s, e, d, t, both = q

    def line(x):
        return T("{0} bytes   {1}").format(
            f"{commas(x.size):>16}", time.strftime("%d-%m-%Y %H:%M:%S", time.localtime(x.mtime))
        )

    newer = T("newer") if e.mtime > t.mtime + 1 else T("older") if e.mtime < t.mtime - 1 else T("the same age")
    acts = [
        (T("Overwrite"), "over"),
        (T("All"), "over_all"),
        (T("Skip"), "skip"),
        (T("Skip all"), "skip_all"),
        (T("Only newer"), "newer_all"),
        (T("Rename"), "rename"),
    ]
    if both:
        acts.append((T("Append"), "append"))
    acts.append((T("Quit"), "abort"))
    f = Form(
        T("File already exists"),
        [
            ("text", d),
            ("text", T("Existing:{0}").format(line(t))),
            ("text", T("New:     {0}").format(line(e))),
            ("text", T("The source is {0}.").format(newer)),
        ],
        [a[0] for a in acts],
        True,
        72,
    )
    f.f = 2 if newer == T("older") else 0
    i, _ = f.run()
    a = acts[i][1] if i is not None else "abort"
    if a == "rename":
        root, ext = posixpath.splitext(posixpath.basename(d))
        new = prompt(T("Rename"), T("New name:"), f"{root} (2){ext}")
        if not new or "/" in new:
            return  # the question stays open
        a = ("rename", new)
    job.reply(a)


class JobView:
    """Progress window of a job. Closing it with B leaves the job running."""

    def __init__(self, job):
        self.job = job

    def draw(self):
        j = self.job
        w = min(72, ui.w - 4)
        y, x, iw = (ui.h - 11) // 2, (ui.w - w) // 2, w - 6
        ui.fill(y, x, 11, w, "dlg")
        ui.shadow(y, x, 11, w)
        ui.frame(
            y,
            x + 1,
            11,
            w - 2,
            "dlg",
            j.title + (T(" — paused") if j.paused else T(" — waiting") if j.waiting else ""),
            "dlg.t",
        )
        frac, speed, eta = j.stats()
        cur = T("Waiting for the task before this one") if j.waiting else j.cur
        ui.put(y + 2, x + 3, fit_mid(cur, iw), "dlg")

        def gauge(yy, f):
            n = int(f * (iw - 5))
            ui.put(yy, x + 3, "█" * n + "░" * (iw - 5 - n) + f"{f * 100:4.0f}%", "dlg.t")

        keys = T("Esc Abort   N Start now   B Background") if j.waiting else T("Esc Abort   P Pause   B Background")
        gauge(y + 3, min(1, j.cdone / j.csize) if j.csize else 0)
        gauge(y + 5, frac)
        if j.scanning:
            ui.put(y + 4, x + 3, T("Scanning… {0} files").format(commas(j.files)), "dlg")
        else:
            ui.put(y + 4, x + 3, T("Total: {0} of {1} files").format(commas(j.fdone), commas(j.files)), "dlg")
            ui.put(
                y + 6,
                x + 3,
                T("{0} of {1}   {2}/s   {3}:{4} left").format(
                    human(j.done), human(j.total), human(speed), int(eta) // 60, f"{int(eta) % 60:02}"
                ),
                "dlg",
                iw,
            )
        ui.put(y + 8, x + 3, fit(keys, iw, "^"), "dlg.dim")

    def loop(self, k):
        j = self.job
        if j.question:
            serve(j)
        if j.finished:
            return True
        if k in ("p", "P", " "):
            j.paused = not j.paused
        elif k in ("n", "N"):
            j.before = []
        elif k in ("b", "B"):
            j.background = True
            return True
        elif k in ("esc", "c-c", "f10"):
            j.paused = True
            if ask(j.title, T("Abort this task?")) == 0:
                j.cancel = True
            j.paused = False
        return None


def start(job, view=True):
    """Start a job; returns when it is done or goes to the background."""
    if queue and job.kind in QUEUED:
        job.before = [j for j in JOBS if j.kind in QUEUED and not j.finished]
    JOBS.append(job)
    job.start()
    job.join(0.12)
    if view and not job.finished:
        watch(job)
    return job


def watch(job):
    job.background = False
    if not job.finished:
        modal(JobView(job), JobView(job).loop, 0.1)
