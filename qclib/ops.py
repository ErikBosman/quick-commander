"""Copy, move and delete, as background jobs.

A Job runs in its own thread and never touches the screen, because the screen code is not made for use
by several threads at once. When it needs an answer ("file exists") it puts a question in Job.question
and waits; the main thread shows the dialog and replies. A new file is written under a temporary name
and moved into place at the end, so an aborted copy never leaves a half-written file or a damaged old
one. The only exception is Append, see Job.append.

How it is used: app.py and tools.py make a Job and hand it to start(). That adds it to JOBS and shows
the progress window (JobView) if it takes longer than a moment. The window can be closed while the job
goes on; the main loop in app.py then looks at JOBS regularly, answers questions with serve() and
removes jobs that are finished.

There are two ways to copy, and Job._run and Job._item choose:

- from disk to disk, one file at a time, with everything the kernel can do to make it fast. A move is a
  rename wherever possible.
- as soon as an archive, SSH or root is involved, through open() and put() of the file systems in
  vfs.py. A move then first copies everything, and removes the sources only when the copy is complete.
  If source and destination are on the same other computer, or both seen as root, that side makes the
  copy itself (ShellFS.clone) and the data does not come here.

What is done with threads: the worker writes the counters and the main thread only reads them; the main
thread sets paused and cancel, and the worker looks at these between pieces of work. For such simple
values no lock is needed. Only question and answer use an Event, to wait for each other.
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
from .term import commas, fit, fit_mid, human, ui, when
from .trashbin import trash
from .vfs import LOCAL, ShellFS
from .widgets import Cancelled, Form, ask, modal, prompt

# Jobs that are running, waiting, or finished but not yet noticed by the main loop.
JOBS = []
QUEUED = ("copy", "move", "sync")  # these wait for each other: two at once make a disk slower
# Whether jobs wait for each other; app.py sets it from the settings.
queue = True  # setting
# Bytes that the kernel copies in one go (8 MiB), see Job.copy_local. Between two chunks a job can be
# paused or stopped and the progress is updated: large enough to be fast, small enough to react quickly.
# Where QC reads and writes itself, the pieces are smaller.
CHUNK = 8 << 20


# ---------------------------------------------------------------- job


def _uncache(f):
    """Out of memory with a new file, so that the disk or USB stick itself is read.

    Used before checking a copy. What was just written is still in the memory of the kernel; reading it
    back would only compare memory with memory, and say nothing about the disk.
    """
    # First write everything to the disk: the kernel does not drop data that is not written yet.
    os.fsync(f.fileno())
    # From 0, length 0 = the whole file. DONTNEED tells the kernel that it may forget these data.
    os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


class _Reader:
    """Counts the bytes read, allows pausing and aborting, and can keep a checksum.

    A layer around an open file. Whatever copies the data (shutil, zipfile, the input of ssh) only sees
    a file with read(), yet at every block the job is updated and can be stopped.
    """

    def __init__(self, f, job, sum=None):
        """f is the file to read, job the Job to report to, sum a hashlib object or None."""
        self.f, self.job, self.sum = f, job, sum

    def read(self, n=-1):
        """At most n bytes, or everything if n is -1. Raises Cancelled if the job must stop."""
        self.job.check()
        b = self.f.read(n)
        self.job.advance(len(b))
        if self.sum:
            self.sum.update(b)
        return b


class Job(threading.Thread):
    """kind: copy, move, trash, delete, sync or undo.

    The arguments:

      sfs, sources  file system and list of paths to work on
      dfs, dst      file system and path of the destination (copy and move)
      into          true: dst is a folder and the sources go into it; false: dst is the new name
      follow        copy what links point to instead of the links themselves
      pairs         sync: list of (source, destination), with None as source for a file that must go to the
                    trash. undo: a batch as in undo.py, list of (where it is now, trash info file or None, where
                    it was)
      overwrite     what to do with existing files, see policy; None = ask
      verify        read every copy back and compare it with the source. Not done for a plain rename, for a
                    link that is copied as a link, or after Append
    """

    def __init__(
        self, kind, sfs, sources, dfs=None, dst="", follow=False, into=True, pairs=(), overwrite=None, verify=False
    ):
        """Set everything up; the work starts with start()."""
        # daemon: a job that still runs does not keep the program from ending.
        super().__init__(daemon=True)
        self.kind, self.sfs, self.sources, self.dfs, self.dst = kind, sfs, sources, dfs, dst
        self.follow, self.into, self.pairs = follow, into, pairs
        # checked = number of copies that were compared and found equal; a folder that was copied by the
        # other side itself counts as one.
        self.verify, self.checked = verify, 0
        self.passes = 2 if verify else 1  # checking reads every byte a second time
        # Progress: total bytes and files to do, and bytes (done) and files (fdone) done so far.
        self.total = self.files = self.done = self.fdone = 0
        # The present file: what the window shows as name, its size in bytes, and how much of it is
        # done.
        self.cur, self.csize, self.cdone = "", 0, 0
        # paused and cancel are set by the main thread. scanning: still counting, total is not final
        # yet.
        self.paused = self.cancel = self.scanning = False
        # policy: for all existing files "over", "skip" or "newer" (only overwrite if the source is
        # newer), or None to ask each time. skip_errors: the user chose "Skip all" after an error.
        self.policy, self.skip_errors = overwrite, False
        # See ask() and reply(). The Event _ev is what the worker waits for.
        self.question, self.answer, self._ev = None, None, threading.Event()
        # error: text of what ended the job, or None. finished: the very last thing that is set.
        # skipped: number of items that were left out.
        self.error, self.finished, self.skipped = None, False, 0
        # t0: start time for the speed. background: the user closed the window with B.
        self.t0, self.background = time.monotonic(), False
        # A list as in undo.py; also the source of truth if a job stops halfway.
        self.moved = []  # for Ctrl+Z, see undo.py
        self.before = []  # jobs that go first

    # In English, and translated when shown (see title).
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
        """Name of the job in the user's language, for windows and the menu bar."""
        return T(self.TITLES[self.kind])

    # ---- helpers for the worker thread
    def check(self):
        """Wait while paused; raise Cancelled if the job must stop.

        Called between all pieces of work. The exception leaves every function on the way, and each
        cleans up its own temporary files.
        """
        while self.paused and not self.cancel:
            time.sleep(0.05)
        if self.cancel:
            raise Cancelled

    def advance(self, n):
        """Count n more bytes, for the whole job and for the present file."""
        self.done += n
        self.cdone += n

    def ask(self, *q):
        """Ask the user something and wait for the answer; runs in the worker thread.

        q is ("error", name, text), or ("exists", source, its Entry, destination, its Entry, both
        local). serve() shows it and gives the answer to reply().
        """
        # Before setting question: an answer could come at once, and must not be cleared afterwards.
        self._ev.clear()
        self.question = q
        # Not one endless wait: the job can also be stopped in another way than by an answer.
        while not self._ev.wait(0.2):
            if self.cancel:
                raise Cancelled
        return self.answer

    def reply(self, a):
        """Give the answer to the open question; called from the main thread.

        None and "abort" stop the job. cancel is set before the worker wakes up, so it sees that at
        once.
        """
        self.question, self.answer = None, a
        if a in (None, "abort"):
            self.cancel = True
        self._ev.set()

    def guard(self, name, fn):
        """Run fn; on an error the user decides. False = skipped.

        name is what the dialog shows. fn may return nothing, which counts as success (True), or its own
        True or False. False can also come from a folder in which something was skipped. Only an OSError
        leads to a question; anything else, such as Cancelled, goes on to the caller.
        """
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
                # "skip" needs nothing special, and after "abort" check() ends the job.
                if a == "skip_all":
                    self.skip_errors = True
                self.check()
                self.skipped += 1
                return False

    # ---- execution
    def run(self):
        """The thread itself: wait for its turn, do the work, and keep any error for the main thread."""
        try:
            while self.waiting:
                self.check()
                time.sleep(0.05)
            # Waiting does not count for the speed.
            self.t0 = time.monotonic()
            self._run()
        except Cancelled:
            pass
        # An exception would otherwise be lost with the thread, or end up as text across the screen.
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            # Always, also after stopping: what was moved already can then be put back. finished comes
            # last, because the main thread reads the results as soon as that is set.
            undo.add(self.moved)
            self.finished = True

    @property
    def waiting(self):
        """True as long as a job that has to go first is not finished."""
        return any(not j.finished for j in self.before)

    def _undo(self):
        """Put everything back, the last one first. What fails can be tried again with Ctrl+Z.

        pairs is the batch from undo.STACK; app.py has taken it off the stack. run() puts back what is
        in moved at the end, so moved has to be right at every moment. The last first, because a later
        move can depend on an earlier one.
        """
        # back: all the places where something has to return to.
        todo, back = list(self.pairs), {i[2] for i in self.pairs}
        self.moved = todo  # should it stop halfway
        # Only in a batch in which names changed places. Such a file goes to a temporary name; todo,
        # which is the same list as moved, gets the new place at once, so it is not lost if something
        # fails here. Things from the trash (with info) are never in the way.
        for n, (now, info, was) in enumerate(todo):
            if now in back and info is None:  # a and b were swapped: free both names first
                # mktemp only thinks up a free name; the rename then makes the file appear there.
                tmp = tempfile.mktemp(prefix=".qc-undo-", dir=os.path.dirname(now))
                os.rename(now, tmp)
                todo[n] = (tmp, info, was)
        self.files = len(todo)

        # now, info and was are the three parts of an item, see the class.
        def put(now, info, was):
            """Move one item back to where it was. False if part of a folder could not be moved.

            Never overwrites: something new may have come in that place in the meantime. The info file
            of the trash goes last, only when the item itself is back.
            """
            if os.path.lexists(was):
                raise OSError(T("{0} exists again").format(was))
            os.makedirs(os.path.dirname(was), exist_ok=True)
            if self._item(LOCAL, now, LOCAL, was, True) is False:
                return False
            if info:
                os.unlink(info)

        # _item() also writes in self.moved, at the end of todo. That does no harm to going through todo
        # from the back, and moved is replaced by what is left in any case.
        left = list(todo)
        try:
            for item in reversed(todo):
                # The lambda is called at once, inside guard, so using the loop variable is safe.
                if self.guard(item[2], lambda: put(*item)):
                    left.remove(item)
        finally:
            self.moved = left

    def _run(self):
        """The work itself, by kind of job."""
        if self.kind == "undo":
            return self._undo()
        # Within a disk this is only renaming, so there is progress in files and not in bytes.
        if self.kind == "trash":
            self.files = len(self.sources)
            for p in self.sources:
                self.cur = p
                self.guard(p, lambda: self.moved.append(trash(p)))
                self.fdone += 1
            return
        if self.kind == "delete":
            # Everything in one go (see FS.remove_tree), so there is no progress and no question for
            # each item. In a zip the original stays as it was if anything goes wrong.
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
        # Local only. The list was made and approved in tools.py, so existing files are overwritten
        # without asking. What is only at the destination goes to the trash, not away for good.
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
        # From here on: copy and move. fast = both sides are real files on this computer. targets is a
        # list of (source path, destination path).
        move = self.kind == "move"
        fast = self.sfs.local and self.dfs.local
        targets = [(s, self.dfs.join(self.dst, posixpath.basename(s)) if self.into else self.dst) for s in self.sources]
        # Counting is not needed if everything can simply be renamed: that takes no time at all, while
        # counting a large folder does. Then only the number of items is known.
        if not (move and fast and all(self.same_dev(s, d) for s, d in targets)):
            self.scan(self.sources)
        else:
            self.files = len(self.sources)
        if fast:
            for s, d in targets:
                self.item(self.sfs, s, self.dfs, d, move)
            return
        # Through an archive or SSH: remove sources only once the destination is committed.
        # _item() gets move=False: it only copies here. ok holds the sources that arrived completely; a
        # folder in which something was skipped is not in it, and so is not removed.
        self.dfs.begin()
        try:
            ok = [s for s, d in targets if self.item(self.sfs, s, self.dfs, d, False)]
        except BaseException:
            self.dfs.rollback()
            raise
        self.dfs.commit()
        # The copy is final now, so the sources can go. For an archive as source this is a change of its
        # own, with its own begin and commit.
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
        """True if s and the folder that d is in are on the same file system, so that a rename will do.

        False if unknown. It is only an estimate: a rename can still fail (EXDEV), which _item()
        handles.
        """
        try:
            # lstat for the source: for a link it is about the link itself, not about what it points to.
            return os.lstat(s).st_dev == os.stat(os.path.dirname(d) or "/").st_dev
        except OSError:
            return False

    def scan(self, paths):
        """Count files and bytes first, for the progress bar."""
        self.scanning = True

        def walk(p, e):
            """Count path p with Entry e, and everything in it."""
            self.check()
            # Gone in the meantime; the work itself will report that.
            if e is None:
                return
            if e.isdir and (not e.islink or self.follow):
                try:
                    for c in self.sfs.list(p):
                        walk(self.sfs.join(p, c.name), c)
                # Unreadable, or folders inside each other without end. Counting too little only makes
                # the progress bar less exact; a real problem is reported when the folder is copied.
                except (OSError, RecursionError):
                    pass
            else:
                self.files += 1
                # A link itself has no contents to copy.
                self.total += 0 if e.islink and not self.follow else e.size * self.passes

        for p in paths:
            self.cur = p
            walk(p, self.sfs.stat(p))
        self.scanning = False

    def delete(self, p):
        """Delete local path p for good, with everything in it. True if everything is gone.

        One by one and not with shutil.rmtree, so that progress can be shown, the job can be stopped,
        and the user can choose for each problem to skip it or try again.
        """

        def rm():
            """One attempt, for guard(). In a folder every item goes through delete() and so has its own
            guard.
            """
            self.cur = p
            # A link to a folder is removed as a link; never go into it.
            if os.path.isdir(p) and not os.path.islink(p):
                ok = True
                for n in os.listdir(p):
                    ok = self.delete(os.path.join(p, n)) and ok
                # If something was skipped, the folder is not empty and has to stay. No question about
                # that: there has been one about the item itself.
                if ok:
                    os.rmdir(p)
                return ok
            size = os.lstat(p).st_size
            os.unlink(p)
            self.fdone += 1
            self.done += size

        return self.guard(p, rm)

    def item(self, sfs, s, dfs, d, move):
        """Copy or move s (recursively) to d. True if everything succeeded.

        s is a path in file system sfs, d one in dfs. This is _item() with the question to the user in
        case of an error.
        """
        return self.guard(s, lambda: self._item(sfs, s, dfs, d, move))

    def _item(self, sfs, s, dfs, d, move):
        """One attempt to copy or move s to d; the heart of this module.

        Returns nothing or True for success, False if something in it was skipped. An error is raised as
        OSError, for guard(). For a folder it calls item() for everything inside, so that one bad file
        does not stop the rest.

        The order: refuse what cannot be right, then the fast ways (a rename, or a copy made by the
        other side), and only then really copy.
        """
        self.cur, self.cdone, self.csize = s, 0, 0
        e = sfs.stat(s)
        if e is None:
            raise FileNotFoundError(errno.ENOENT, T("does not exist (any more)"))
        # t is the Entry that is at the destination already, or None.
        both = sfs.local and dfs.local
        t = dfs.stat(d)
        if both and t:
            # samestat: both names lead to the very same file. With a move and names that differ only in
            # capitals this is a disk that does not see the difference, such as FAT; then it is a plain
            # change of name. On other disks it can only be two hard links, for which the rename does
            # nothing. The list of names in the folder tells which: there the new name is really in it.
            same = os.path.lexists(d) and os.path.samestat(os.lstat(s), os.lstat(d))
            case = same and move and s != d and s.lower() == d.lower()  # only the letter case differs
            if case and os.path.basename(d) not in os.listdir(os.path.dirname(d)):
                os.rename(s, d)
                self.moved.append((d, None, s))
                self.fdone += 1
                return
            # Never put a file over itself. That is also the case for two hard links of one file: a
            # rename between those does nothing at all, and says that it went well. And for a link and
            # the file it points to: the file would be replaced by a link to itself. Two different
            # links with the same target are fine, as replacing one leaves the file alone.
            if same or os.path.realpath(s) == os.path.realpath(d) and not (e.islink and t.islink):
                raise OSError(T("source and destination are the same"))
        # True: handle the link itself. False: a normal file or folder, or the target of a link.
        aslink = e.islink and not self.follow
        if e.isdir and not aslink:
            # Otherwise the copy would copy itself again and again. The "/" at the end makes sure that
            # /a/bc does not count as being inside /a/b.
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
                    # EXDEV: another disk. Then go on below and copy; every other error is a real one.
                    if x.errno != errno.EXDEV:
                        raise
            if not t:
                if sfs is dfs and isinstance(dfs, ShellFS) and not self.follow:
                    # Over SSH or as root, within the same side: the data need not come here. With
                    # follow this does not work, because clone copies links as links. The files inside
                    # are not counted one by one, so the progress stands still until it is done.
                    dfs.clone(s, d)  # one command for the whole tree
                    self.verify_clone(dfs, s, d)
                    return
                dfs.mkdir(d)
            # known: how many items moved had before this folder, see below.
            ok, known = True, len(self.moved)
            for c in sfs.list(s):
                ok = self.item(sfs, sfs.join(s, c.name), dfs, dfs.join(d, c.name), move) and ok
            if both and not t:
                # Time and permissions of a new folder, after its contents: writing in it changes the
                # time, and a folder without write permission could not have been filled.
                shutil.copystat(s, d)
            # Everything inside has been moved, so the source folder is empty now.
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
            # ("append", path), see conflict().
            if isinstance(d, tuple):  # append
                self.append(s, d[1])
                if move:
                    os.unlink(s)
                self.fdone += 1
                return
        # Times passes, as checking reads everything a second time.
        self.csize = 0 if aslink else e.size * self.passes
        # A rename on the same disk; it also replaces what is there. (The same for a folder is further
        # up.)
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
            # A link cannot be made over an existing file, so make it under another name and then
            # replace. symlink fails if the name does exist, so nobody can slip something in between.
            tmp = tempfile.mktemp(prefix=".qc-", dir=os.path.dirname(d))
            os.symlink(e.target, tmp)
            os.replace(tmp, d)
        elif both:
            self.copy_local(s, d)
        else:
            # From here on: from or to an archive, another computer or root.
            if e.broken:
                raise OSError(T("file is damaged or unreadable"))
            # Opening a pipe would wait for ever, and a device may never end. ShellFS.open checks this itself.
            if sfs.local and not stat.S_ISREG(os.stat(s).st_mode):
                raise OSError(T("special file (device, pipe or socket)"))
            with sfs.open(s) as f:
                # The checksum of the source is made while copying, so it need not be read twice.
                r = _Reader(f, self, hashlib.sha256() if self.verify else None)
                dfs.put(d, r, e.size, e.mtime, e.mode)
            if self.verify:
                self.verify_put(dfs, d, r.sum)
        if move:
            os.unlink(s)
            self.moved.append((d, None, s))
        self.fdone += 1

    def conflict(self, sfs, s, e, dfs, d, t):
        """Destination path, None (skip) or ("append", path).

        There is a file at d already: decide what happens, by the policy or by asking. s and e are the
        source and its Entry, d and t the destination and its Entry.

        It goes round again for a new name that exists as well, and after "Only newer", which then has
        to be applied to this file too.
        """
        while True:
            p = self.policy
            # One second of margin: not every file system or archive keeps fractions of a second, and a
            # copy must not look older than its source because of that.
            if p == "newer":
                p = "over" if e.mtime > t.mtime + 1 else "skip"
            if p is None:
                a = self.ask("exists", s, e, d, t, sfs.local and dfs.local)
                self.check()
                # ("rename", new name)
                if isinstance(a, tuple):
                    d = dfs.join(posixpath.dirname(d), a[1])
                    t = dfs.stat(d)
                    if t is None:
                        return d
                    continue
                # over_all, skip_all, newer_all: the first part becomes the policy from now on.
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
        """Add the contents of s to the end of d; both are local.

        The only case in which an existing file is changed directly, without a temporary file. So s must
        not lead to d itself, for example through a link: it would grow as fast as it is read, until the
        disk is full.
        """
        if os.path.samefile(s, d):
            raise OSError(T("source and destination are the same"))
        with open(s, "rb") as r, open(d, "ab") as w:
            shutil.copyfileobj(_Reader(r, self), w, 1 << 18)

    def copy_local(self, s, d):
        """Copy through a temporary file; instant on btrfs/xfs thanks to reflinks.

        A reflink is a copy that shares its data on the disk with the original until one of them
        changes. copy_file_range lets the kernel do the copying, and that uses a reflink where it can.
        Where it cannot be used at all, this goes on with plain reading and writing.

        The new file only gets its real name when it is complete, with the right time and permissions,
        and checked if that was asked.
        """
        # O_NONBLOCK: opening a pipe would otherwise wait for someone at the other end. It has no effect
        # on normal files.
        fs = os.open(s, os.O_RDONLY | os.O_NONBLOCK)
        tmp = None
        try:
            # Of the open file, not of the name: what is checked is then certainly what will be read.
            st = os.fstat(fs)
            if not stat.S_ISREG(st.st_mode):
                raise OSError(T("special file (device, pipe or socket)"))
            # In the folder of the destination, because the replacement at the end only works within one
            # disk.
            fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(d))
            try:
                # Both ways use the positions of the open files, so the second can go on where the first
                # stopped.
                kernel = True
                while True:
                    self.check()
                    n = 0
                    if kernel:
                        try:
                            n = os.copy_file_range(fs, fd, CHUNK)
                        except OSError as e:
                            # Disk full, read or write error, over quota: real problems. Any other error
                            # only means that the kernel cannot do this between these two files.
                            if e.errno in (errno.ENOSPC, errno.EIO, errno.EDQUOT):
                                raise
                            kernel = False
                        # The next round reads in the normal way; if this was the end, that finds
                        # nothing either.
                        if n == 0:  # done, or not supported (/proc)
                            kernel = False
                            continue
                    else:
                        b = os.read(fs, 1 << 20)
                        n, v = len(b), memoryview(b)
                        # write may write less than it was given. A memoryview moves on without copying
                        # the rest.
                        while v:
                            v = v[os.write(fd, v) :]
                    if not n:
                        break
                    self.advance(n)
            finally:
                os.close(fd)
            # Permissions, times and extended attributes.
            shutil.copystat(s, tmp)
            # Only root can give a file to another owner. chmod again, because chown can clear setuid
            # and setgid; S_IMODE leaves out the file type.
            if os.geteuid() == 0:
                os.chown(tmp, st.st_uid, st.st_gid)
                os.chmod(tmp, stat.S_IMODE(st.st_mode))
            if self.verify:
                self.verify_local(fs, tmp)
            # In one step. tmp = None then tells the cleaning up below that there is nothing left to
            # remove.
            os.replace(tmp, d)
            tmp = None
        finally:
            os.close(fs)
            if tmp and os.path.lexists(tmp):
                os.unlink(tmp)

    # ---- checking a copy (verify)
    def compare(self, same):
        """Count a copy that is right; raise OSError for one that is not."""
        if not same:
            raise OSError(T("the copy differs from the source"))
        self.checked += 1

    def verify_local(self, fs, tmp):
        """Compare byte by byte, before the copy takes its place: a bad one never replaces anything.

        fs is the open source, tmp the path of the finished temporary file.
        """
        self.cur = T("checking {0}").format(self.cur)
        with open(tmp, "rb") as r:
            _uncache(r)
            os.lseek(fs, 0, os.SEEK_SET)
            # Read through a duplicate of fs, as closing that must not close fs itself, which copy_local
            # still needs. Only the source goes through a _Reader, so that the bytes count once.
            a, b = _Reader(os.fdopen(os.dup(fs), "rb"), self), r
            with a.f:
                while True:
                    x = a.read(1 << 20)
                    # If both are equal up to here and the source is finished, the copy has to be
                    # finished as well: an extra part would have been a difference.
                    if x != b.read(1 << 20):
                        self.compare(False)
                    if not x:
                        return self.compare(True)

    def verify_put(self, dfs, d, want):
        """Read the copy back from the archive or other computer; the source was summed while copying.

        want is the checksum of the source. Unlike verify_local this happens when the copy is already in
        its place; in a zip that is still the working copy. A bad copy is reported like any other error,
        but it stays there, also if the user then chooses Skip.
        """
        self.cur = T("checking {0}").format(d)
        with dfs.open(d) as f:
            if dfs.local:
                _uncache(f)
            r = _Reader(f, self, hashlib.sha256())
            # _Reader keeps the sum and the progress; the data itself is not needed.
            while r.read(1 << 20):
                pass
        self.compare(r.sum.digest() == want.digest())

    def verify_clone(self, dfs, s, d):
        """A copy made by the other side itself is also compared there.

        Works for a file and for a whole folder; both count as one check. diff -r goes into folders, -q
        only says that files differ, and --no-dereference compares links as links. Exit code 1 means
        "differences", which is not a failure of the command; the output tells whether there are any.
        """
        if self.verify:
            self.cur = T("checking {0}").format(d)
            out = dfs.run(f"diff -rq --no-dereference -- {shlex.quote(s)} {shlex.quote(d)} || [ $? = 1 ]")
            self.compare(not out.strip())

    # ---- display
    def stats(self):
        """(part done from 0 to 1, bytes per second, seconds left), for the progress window.

        By bytes if the total is known, otherwise by files. The minimum of 0.01 s avoids dividing by
        zero. min(): files can grow after they were counted.
        """
        t = max(time.monotonic() - self.t0, 0.01)
        speed = self.done / t
        eta = (self.total - self.done) / speed if speed > 0 and self.total > self.done else 0
        frac = self.done / self.total if self.total else self.fdone / self.files if self.files else 0
        return min(frac, 1), speed, eta


def serve(job):
    """Answer a job's pending question (in the main thread).

    Shows the dialog and passes the answer on with reply(). Returns without an answer if there is no
    question, if the job is being aborted already, or if the user has typed no valid name for Rename; in
    that last case the question is simply asked again next time.
    """
    q = job.question
    if not q or job.cancel:  # a job that is being aborted no longer needs an answer
        return
    if q[0] == "error":
        # i is the number of the button, or None after Esc.
        i = ask(job.title, f"{q[1]}\n\n{q[2]}", (T("Skip"), T("Skip all"), T("Retry"), T("Abort")), True)
        job.reply("abort" if i is None else ("skip", "skip_all", "retry", "abort")[i])
        return
    # The other kind of question, "exists"; see Job.ask for the parts.
    _, s, e, d, t, both = q

    def line(x):
        """Size and date of Entry x on one line. Fixed widths, so that both files are easy to compare."""
        return T("{0} bytes   {1}").format(f"{commas(x.size):>16}", when(x.mtime, "%d-%m-%Y %H:%M:%S"))

    # With the same margin of a second as in Job.conflict.
    newer = T("newer") if e.mtime > t.mtime + 1 else T("older") if e.mtime < t.mtime - 1 else T("the same age")
    # (text of the button, answer for Job.conflict). Append is only possible with local files.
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
    # Button that Enter presses: Skip if the source is older, else Overwrite.
    f.f = 2 if newer == T("older") else 0
    i, _ = f.run()
    a = acts[i][1] if i is not None else "abort"
    if a == "rename":
        # Suggest "name (2).ext".
        root, ext = posixpath.splitext(posixpath.basename(d))
        new = prompt(T("Rename"), T("New name:"), f"{root} (2){ext}")
        if not new or "/" in new:
            return  # the question stays open
        a = ("rename", new)
    job.reply(a)


class JobView:
    """Progress window of a job. Closing it with B leaves the job running.

    A layer for modal() in widgets.py: draw() draws it, loop() handles a key. It has no state of its
    own, everything comes from the job, so a window can be opened again at any time.
    """

    def __init__(self, job):
        """job is the Job to show."""
        self.job = job

    def draw(self):
        """Draw the window: present file with its progress, the whole job with its progress, and the keys."""
        j = self.job
        # w is the width of the window, y and x its top left corner, iw the width of the text in it. It
        # has 11 lines.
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
            """Progress bar on line yy for f from 0 to 1. The last five columns are for the percentage."""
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
        """Handle key k (None if none was pressed in the last tenth of a second). True closes the window."""
        j = self.job
        # The job is waiting for this, so it goes before the keys.
        if j.question:
            serve(j)
        if j.finished:
            return True
        if k in ("p", "P", " "):
            j.paused = not j.paused
        elif k in ("n", "N"):
            # Start now: forget the jobs that would go first.
            j.before = []
        elif k in ("b", "B"):
            j.background = True
            return True
        # Pause while the question is on the screen, so that nothing more is changed before the answer.
        elif k in ("esc", "c-c", "f10"):
            j.paused = True
            if ask(j.title, T("Abort this task?")) == 0:
                j.cancel = True
            j.paused = False
        return None


def start(job, view=True):
    """Start a job; returns the job, when it is done or goes to the background.

    view=False shows no window; then it returns after 0.12 second at most and the job goes on in the
    background. Called from the main thread.
    """
    if queue and job.kind in QUEUED:
        # Wait for all earlier jobs of these kinds, not only for the last one.
        job.before = [j for j in JOBS if j.kind in QUEUED and not j.finished]
    JOBS.append(job)
    job.start()
    # Give a short job the time to finish, so that no window flashes by.
    job.join(0.12)
    if view and not job.finished:
        watch(job)
    return job


def watch(job):
    """Show the progress window of a job until that is finished or goes to the background."""
    job.background = False
    if not job.finished:
        # Look every 0.1 second, also without a key, to update the numbers and to notice the end.
        modal(JobView(job), JobView(job).loop, 0.1)
