"""File systems: local, archives, C64 disk images, SSH, root and search results.

Every FS offers the same few methods (list, stat, open, put, mkdir, remove_tree,
rename), so panels, viewer and copying work the same everywhere. Paths inside an FS
always use "/" and start at its own root. FS.parent remembers where you came from, for
going back up out of an archive.
"""

import atexit
import hashlib
import io
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import zipfile

from .i18n import T

_tmp = None


def tmpdir():
    """Temporary folder that disappears on exit."""
    global _tmp
    if _tmp is None:
        _tmp = tempfile.mkdtemp(prefix="qc-")
        atexit.register(shutil.rmtree, _tmp, True)
    return tempfile.mkdtemp(dir=_tmp)


class Entry:
    """One file or folder in a listing. isdir is also true for a link to a folder."""

    __slots__ = (
        "name",
        "size",
        "mtime",
        "mode",
        "isdir",
        "islink",
        "target",
        "uid",
        "gid",
        "broken",
        "raw",
        "dirsize",
        "nlink",
    )

    def __init__(
        self,
        name,
        size=0,
        mtime=0,
        mode=0,
        isdir=False,
        islink=False,
        target="",
        uid="",
        gid="",
        broken=False,
        raw=None,
        nlink=1,
    ):
        self.name, self.size, self.mtime, self.isdir = name, size, mtime, isdir
        self.mode = mode or (stat.S_IFDIR | 0o755 if isdir else stat.S_IFREG | 0o644)
        self.islink, self.target, self.uid, self.gid = islink, target, uid, gid
        self.broken, self.raw, self.dirsize, self.nlink = broken, raw, None, nlink

    @property
    def base(self):
        return posixpath.basename(self.name)

    @property
    def realdir(self):
        """A real folder (not a link to one)."""
        return self.isdir and not self.islink

    @property
    def ext(self):
        b = self.base
        i = b.rfind(".")
        return b[i + 1 :].lower() if i > 0 else ""


class FS:
    """Base for all file systems: read-only until a subclass says otherwise."""

    local = False
    writable = False
    parent = None  # (fs, path, name) we came from

    def begin(self):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass

    def free(self, path):
        return None

    def join(self, path, name):
        return posixpath.join(path, name)

    def readonly(self):
        raise OSError(T("this archive type is read-only"))

    def put(self, path, src, size, mtime, mode):
        self.readonly()

    def mkdir(self, path):
        self.readonly()

    def remove_tree(self, paths):
        self.readonly()

    def rename(self, a, b):
        self.readonly()

    # ---- for comparing whole folders; status(text) shows progress and stops after Esc
    def tree(self, path, status):
        """{relative path: (kind, size or target of a link)} of everything that is not a folder."""
        out = {}

        def walk(p, rel):
            status(p)
            for e in self.list(p):
                r = rel + e.name
                if e.islink:
                    out[r] = ("l", e.target)
                elif not e.isdir:
                    out[r] = ("f", e.size) if stat.S_ISREG(e.mode) or not stat.S_IFMT(e.mode) else ("special", 0)
                else:
                    try:
                        walk(self.join(p, e.name), r + "/")
                    except OSError:
                        out[r + "/"] = ("unreadable", 0)

        walk(path, "")
        return out

    def sums(self, path, names, status):
        """{relative path: SHA-256}; a file that cannot be read is missing."""
        out = {}
        for n in names:
            h = hashlib.sha256()
            try:
                with self.open(self.join(path, n)) as f:
                    while b := f.read(1 << 20):
                        status(n)
                        h.update(b)
                out[n] = h.hexdigest()
            except OSError:
                pass
        return out


# ---------------------------------------------------------------- local


class Local(FS):
    """The normal disk."""

    local = writable = True

    def label(self, path):
        home = os.path.expanduser("~")
        return "~" + path[len(home) :] if path == home or path.startswith(home + "/") else path

    def _entry(self, name, path, st=None):
        st = st or os.lstat(path)
        e = Entry(
            name,
            st.st_size,
            st.st_mtime,
            st.st_mode,
            stat.S_ISDIR(st.st_mode),
            uid=st.st_uid,
            gid=st.st_gid,
            nlink=st.st_nlink,
        )
        if stat.S_ISLNK(st.st_mode):
            e.islink = True
            try:
                e.target = os.readlink(path)
                t = os.stat(path)
                e.isdir, e.size, e.mode = stat.S_ISDIR(t.st_mode), t.st_size, t.st_mode
            except OSError:
                e.broken = True
        return e

    def list(self, path):
        out = []
        with os.scandir(path) as it:
            for d in it:
                try:
                    out.append(self._entry(d.name, d.path, d.stat(follow_symlinks=False)))
                except OSError:
                    out.append(Entry(d.name, broken=True))
        return out

    def stat(self, path):
        try:
            return self._entry(os.path.basename(path), path)
        except (FileNotFoundError, NotADirectoryError):
            return None

    def open(self, path):
        return open(path, "rb")

    def mkdir(self, path):
        os.makedirs(path, exist_ok=True)

    def rename(self, a, b):
        os.rename(a, b)

    def free(self, path):
        try:
            s = os.statvfs(path)
            return s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize
        except OSError:
            return None

    def put(self, path, src, size, mtime, mode):
        fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "wb") as f:
                shutil.copyfileobj(src, f, 1 << 18)
            os.chmod(tmp, (mode & 0o777) or 0o644)
            if mtime > 0:
                os.utime(tmp, (mtime, mtime))
            os.replace(tmp, path)
        except BaseException:
            if os.path.lexists(tmp):
                os.unlink(tmp)
            raise

    def remove_tree(self, paths):
        for p in paths:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.unlink(p)


LOCAL = Local()


class Results(Local):
    """Search results as a panel: names are paths relative to root."""

    def __init__(self, title, root, names, parent):
        self.title, self.root, self.names, self.parent = title, root, names, parent

    def label(self, path):
        return self.title

    def list(self, path):
        out = []
        for n in self.names:
            p = os.path.join(self.root, n)
            try:
                out.append(self._entry(n, p))
            except OSError:
                pass
        return out


# ---------------------------------------------------------------- archives


class Tree(FS):
    """Archive with its tree in memory."""

    def __init__(self, file, parent):
        self.file, self.parent = file, parent
        self.name = os.path.basename(file)
        self.reload()

    def reload(self):
        self.dirs = {"/": {}}
        self.load()

    def label(self, path):
        return f"{self.name}:{path}"

    def _parts(self, name):
        return [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]

    def add(self, name, e):
        parts = self._parts(name)
        if not parts:
            return
        d = "/"
        for p in parts[:-1]:
            sub = self.dirs[d].get(p)
            if sub is None or not sub.isdir:
                self.dirs[d][p] = Entry(p, isdir=True, mtime=e.mtime)
            d = posixpath.join(d, p)
            self.dirs.setdefault(d, {})
        e.name = parts[-1]
        full = posixpath.join(d, e.name)
        if e.isdir:
            self.dirs.setdefault(full, {})
        elif full in self.dirs:
            return
        self.dirs[d][e.name] = e

    def list(self, path):
        if path not in self.dirs:
            raise FileNotFoundError(path)
        return list(self.dirs[path].values())

    def stat(self, path):
        if path == "/":
            return Entry("/", isdir=True)
        d, n = posixpath.split(path)
        return self.dirs.get(d, {}).get(n)

    def open(self, path):
        e = self.stat(path)
        if e is None or e.isdir:
            raise FileNotFoundError(path)
        return self.read(e)

    def _all(self, path):
        yield path
        for e in self.dirs.get(path, {}).values():
            yield from self._all(posixpath.join(path, e.name))


class ZipFS(Tree):
    """A zip, writable."""

    writable = True

    def load(self):
        self.work = None
        with zipfile.ZipFile(self.file) as z:
            for i in z.infolist():
                mode = i.external_attr >> 16
                try:
                    mt = time.mktime(i.date_time + (0, 0, -1))
                except (ValueError, OverflowError):
                    mt = 0
                self.add(i.filename, Entry("", i.file_size, mt, mode, i.is_dir(), raw=i.filename))

    def read(self, e):
        z = zipfile.ZipFile(self.work or self.file)
        try:
            return z.open(e.raw)
        except RuntimeError as x:  # encrypted
            raise OSError(str(x))
        finally:
            z.close()  # open members keep the file alive

    # Changes are made on a copy; only commit() replaces the original.
    def begin(self):
        fd, self.work = tempfile.mkstemp(prefix=".qc-", suffix=".zip", dir=os.path.dirname(self.file))
        os.close(fd)
        try:
            shutil.copy2(self.file, self.work)
        except BaseException:
            self.rollback()
            raise

    def commit(self):
        os.replace(self.work, self.file)
        self.work = None
        self.reload()

    def rollback(self):
        if self.work and os.path.exists(self.work):
            os.unlink(self.work)
        self.work = None
        self.reload()

    def _info(self, path, mtime, mode, d=False):
        t = time.localtime(mtime if mtime > 315619200 else time.time())[:6]
        zi = zipfile.ZipInfo(path.strip("/") + ("/" if d else ""), t)
        zi.compress_type = zipfile.ZIP_STORED if d else zipfile.ZIP_DEFLATED
        zi.external_attr = ((stat.S_IFDIR if d else stat.S_IFREG) | (mode & 0o777)) << 16
        return zi

    def put(self, path, src, size, mtime, mode):
        old = self.stat(path)
        if old:
            self.remove_tree([path])
        zi = self._info(path, mtime, mode)
        try:
            with zipfile.ZipFile(self.work, "a") as z, z.open(zi, "w", force_zip64=size > 1 << 30) as f:
                shutil.copyfileobj(src, f, 1 << 18)
        except OSError:  # don't leave half a file behind
            self.add(path, Entry("", raw=zi.filename))
            self.remove_tree([path])
            raise
        self.add(path, Entry("", size, mtime, mode, raw=zi.filename))

    def mkdir(self, path):
        if self.stat(path) is None:
            zi = self._info(path, 0, 0o755, True)
            with zipfile.ZipFile(self.work, "a") as z:
                z.writestr(zi, b"")
            self.add(path, Entry("", isdir=True, mtime=time.time(), raw=zi.filename))

    def remove_tree(self, paths):
        gone = {"/".join(self._parts(q)) for p in paths for q in self._all(p)}
        fd, new = tempfile.mkstemp(prefix=".qc-", suffix=".zip", dir=os.path.dirname(self.file))
        os.close(fd)
        try:
            with zipfile.ZipFile(self.work) as a, zipfile.ZipFile(new, "w") as b:
                b.comment = a.comment
                for i in a.infolist():
                    if "/".join(self._parts(i.filename)) in gone:
                        continue
                    if i.is_dir():
                        b.writestr(i, b"")
                        continue
                    try:
                        with a.open(i) as r, b.open(i, "w", force_zip64=i.file_size > 1 << 30) as w:
                            shutil.copyfileobj(r, w, 1 << 18)
                    except RuntimeError as x:
                        raise OSError(str(x))
            shutil.copymode(self.file, new)
            os.replace(new, self.work)
        except BaseException:
            if os.path.exists(new):
                os.unlink(new)
            raise
        for p in paths:
            d, n = posixpath.split(p)
            self.dirs.get(d, {}).pop(n, None)
            for q in [q for q in self.dirs if q == p or q.startswith(p + "/")]:
                del self.dirs[q]


class TarFS(Tree):
    """A tar, compressed or not; read-only."""

    def load(self):
        with tarfile.open(self.file, "r:*") as t:
            for m in t:
                e = Entry("", m.size, m.mtime, m.mode & 0o7777, m.isdir(), uid=m.uname, gid=m.gname, raw=m.name)
                e.mode |= stat.S_IFDIR if m.isdir() else stat.S_IFREG
                if m.issym():
                    e.islink, e.target = True, m.linkname
                self.add(m.name, e)
        self.tar = None

    def read(self, e):
        if self.tar is None:
            self.tar = tarfile.open(self.file, "r:*")
        f = self.tar.extractfile(e.raw)
        if f is None:
            raise OSError(T("{0}: not a regular file").format(e.name))
        return f


class SevenFS(Tree):
    """Everything 7z can read: 7z, rar, iso, rpm, cab, ..."""

    def load(self):
        r = subprocess.run(
            ["7z", "l", "-slt", "-ba", "-p", "--", self.file],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="surrogateescape",
        )
        if r.returncode > 1:
            raise OSError((r.stderr or r.stdout).strip().split("\n")[-1] or T("7z cannot read this"))
        for block in r.stdout.split("\n\n"):
            v = dict(l.split(" = ", 1) for l in block.splitlines() if " = " in l)
            if "Path" not in v:
                continue
            try:
                mt = time.mktime(time.strptime(v.get("Modified", "")[:19], "%Y-%m-%d %H:%M:%S"))
            except ValueError:
                mt = 0
            d = v.get("Folder") == "+" or v.get("Attributes", "").startswith("D")
            size = v.get("Size", "")
            self.add(v["Path"], Entry("", int(size) if size.isdigit() else 0, mt, 0, d, raw=v["Path"]))

    def read(self, e):
        f = tempfile.TemporaryFile(dir=os.path.dirname(tmpdir()))
        r = subprocess.run(
            ["7z", "x", "-so", "-spd", "-p", "--", self.file, e.raw],
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.PIPE,
        )
        if r.returncode > 1:
            f.close()
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[-200:] or T("7z: extraction failed"))
        f.seek(0)
        return f


# ---------------------------------------------------------------- C64


def petscii(b):
    out = []
    for c in b:
        if 0x41 <= c <= 0x5A:
            out.append(chr(c + 32))
        elif 0xC1 <= c <= 0xDA:
            out.append(chr(c - 0x80))
        elif c == 0x2F:
            out.append("-")
        elif 0x20 <= c < 0x5E:
            out.append(chr(c))
        else:
            out.append("_")
    return "".join(out)


class CbmFS(Tree):
    """D64, D71 and D81 (read-only)."""

    TYPES = ("del", "seq", "prg", "usr", "rel", "cbm")

    def load(self):
        with open(self.file, "rb") as f:
            self.img = f.read(2 << 20)
        n = len(self.img)
        self.d81 = n in (819200, 822400)
        if not self.d81 and n < 174848:
            raise OSError(T("not a valid D64/D71/D81 image"))
        t, s = (40, 3) if self.d81 else (18, 1)
        head = self.sector(40, 0)[4:20] if self.d81 else self.sector(18, 0)[0x90:0xA0]
        self.title = petscii(head.rstrip(b"\xa0"))
        mt, seen = os.path.getmtime(self.file), set()
        while t and (t, s) not in seen:
            seen.add((t, s))
            b = self.sector(t, s)
            for i in range(0, 256, 32):
                typ = b[i + 2]
                if typ & 7 and typ & 7 < len(self.TYPES):
                    name = petscii(b[i + 5 : i + 21].split(b"\xa0")[0]) or "_"
                    name = base = f"{name}.{self.TYPES[typ & 7]}"
                    k = 2
                    while name in self.dirs["/"]:
                        name, k = f"{base}~{k}", k + 1
                    e = Entry("", 0, mt, raw=(b[i + 3], b[i + 4]))
                    try:
                        e.size = len(self.chain(*e.raw))
                    except OSError:
                        e.broken = True
                    self.add(name, e)
            t, s = b[0], b[1]

    def sector(self, t, s):
        def count(t):
            return 21 if t < 18 else 19 if t < 25 else 18 if t < 31 else 17

        if self.d81:
            o, ok = (t - 1) * 40 + s, 1 <= t <= 80 and s < 40
        else:
            side, u = (683, t - 35) if t > 35 and len(self.img) >= 349696 else (0, t)
            o, ok = side + sum(map(count, range(1, u))) + s, 1 <= u <= 42 and s < count(u)
        b = self.img[o * 256 : o * 256 + 256]
        if not ok or len(b) < 256:
            raise OSError(T("invalid sector {0}/{1}").format(t, s))
        return b

    def chain(self, t, s):
        out, seen = [], set()
        while t:
            if (t, s) in seen:
                raise OSError(T("sector chain loops"))
            seen.add((t, s))
            b = self.sector(t, s)
            t, s = b[0], b[1]
            out.append(b[2:] if t else b[2 : s + 1])
        return b"".join(out)

    def label(self, path):
        return f'{self.name}: "{self.title}"'

    def read(self, e):
        return io.BytesIO(self.chain(*e.raw))


# ---------------------------------------------------------------- SSH and root


class ShellFS(FS):
    """Files reached by running shell commands somewhere else: over SSH, or as root.

    A subclass only says how to start such a command. Needs GNU find and coreutils there.
    """

    writable = True
    host = ""

    def argv(self, cmd):
        """Command line that runs cmd without ever asking anything."""
        raise NotImplementedError

    def tty(self, cmd):
        """The same, but with the terminal: for commands the user types."""
        raise NotImplementedError

    def run(self, cmd, **kw):
        r = subprocess.run(self.argv(cmd), capture_output=True, **({"stdin": subprocess.DEVNULL} | kw))
        if r.returncode:
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:] or f"ssh: code {r.returncode}")
        return r.stdout

    def label(self, path):
        return f"{self.host}:{path}"

    FMT = r"-printf '%y\0%Y\0%s\0%T@\0%m\0%u\0%g\0%l\0%f\0'"

    def _parse(self, data):
        f = data.decode("utf-8", "surrogateescape").split("\0")
        out = []
        for i in range(0, len(f) - 8, 9):
            y, yy, size, mt, mode, u, g, l, name = f[i : i + 9]
            d = yy == "d"
            e = Entry(
                name,
                int(size),
                float(mt),
                int(mode, 8) | (stat.S_IFDIR if d else stat.S_IFREG),
                d,
                y == "l",
                l,
                u,
                g,
                yy in "NL?",
            )
            out.append(e)
        return out

    def list(self, path):
        q = shlex.quote(path.rstrip("/") + "/")
        return self._parse(self.run(f"LC_ALL=C find {q} -mindepth 1 -maxdepth 1 {self.FMT}"))

    def tree(self, path, status):
        status(path)
        # find exits with 1 for a folder it may not read; those are in the list as "unreadable".
        text = self.run(
            f"LC_ALL=C find {shlex.quote(path.rstrip('/') + '/')} -mindepth 1 "
            r"\( -type d ! -readable -printf 'unreadable\0000\0\0%P/\0' -prune \) -o "
            r"\( ! -type d -printf '%y\0%s\0%l\0%P\0' \) 2>/dev/null || [ $? = 1 ]"
        )
        f = text.decode("utf-8", "surrogateescape").split("\0")
        return {f[i + 3]: (f[i], f[i + 2] if f[i] == "l" else int(f[i + 1])) for i in range(0, len(f) - 4, 4)}

    def sums(self, path, names, status):
        """The other side does the calculating, so the files themselves never travel."""
        out = {}
        with tempfile.TemporaryFile() as todo:
            todo.write("".join(f"./{n}\0" for n in names).encode("utf-8", "surrogateescape"))
            todo.seek(0)
            cmd = f"cd {shlex.quote(path)} && xargs -0 sha256sum"
            p = subprocess.Popen(self.argv(cmd), stdin=todo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                for line in p.stdout:
                    m = re.fullmatch(
                        r"(\\?)([0-9a-f]{64}) [ *]\./(.*)\n", line.decode("utf-8", "surrogateescape"), re.S
                    )
                    if m:  # a name with odd characters is written with backslashes
                        odd = {"\\\\": "\\", "\\n": "\n", "\\r": "\r"}
                        n = re.sub(r"\\[\\nr]", lambda x: odd[x[0]], m[3]) if m[1] else m[3]
                        out[n] = m[2]
                        status(n)
                if p.wait() == 255:
                    raise OSError(T("the connection was lost"))
            finally:
                p.kill()
                p.stdout.close()
                p.wait()
        return out

    def stat(self, path):
        q = shlex.quote(path)
        r = self._parse(self.run(f"if [ -e {q} ] || [ -L {q} ]; then LC_ALL=C find {q} -maxdepth 0 {self.FMT}; fi"))
        return r[0] if r else None

    def open(self, path):
        f = tempfile.TemporaryFile(dir=os.path.dirname(tmpdir()))
        r = subprocess.run(
            self.argv(f"cat < {shlex.quote(path)}"), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.PIPE
        )
        if r.returncode:
            f.close()
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:])
        f.seek(0)
        return f

    def put(self, path, src, size, mtime, mode):
        t = shlex.quote(path + ".qc-part")
        m = f"{mode & 0o777 or 0o644:o}"
        # The length check stops an aborted copy from replacing the destination.
        # A link stays a link: its target is written. An existing file keeps its owner, mode and
        # SELinux label (chcon); a new one gets the label that belongs to its place (restorecon).
        cmd = f"""d=$(readlink -f -- {shlex.quote(path)}) && [ -n "$d" ] || exit 1
            cat > {t} && [ "$(wc -c < {t})" -eq {size} ] || {{ rm -f {t}; echo incomplete >&2; exit 1; }}
            if [ -e "$d" ]; then
                chown --reference="$d" {t} 2>/dev/null; chmod --reference="$d" {t}
                chcon --reference="$d" {t} 2>/dev/null
            else chmod {m} {t}; fi
            touch -d @{int(mtime)} {t} && mv -fT -- {t} "$d" || exit 1
            [ -z "$(command -v restorecon)" ] || restorecon -- "$d" 2>/dev/null || :"""
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(self.argv(cmd), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
            try:
                shutil.copyfileobj(src, p.stdin, 1 << 18)
                p.stdin.close()
            except BrokenPipeError:
                pass  # ssh's error message follows below
            except BaseException:
                p.kill()  # before closing: otherwise cat sees a normal end
                p.wait()
                try:
                    self.run(f"rm -f {t}")
                except OSError:
                    pass
                raise
            if p.wait():
                err.seek(0)
                raise OSError(err.read().decode("utf-8", "replace").strip()[-300:] or T("ssh: write failed"))

    def mkdir(self, path):
        self.run(f"mkdir -p {shlex.quote(path)}")

    def rename(self, a, b):
        self.run(f"mv -n {shlex.quote(a)} {shlex.quote(b)}")

    def remove_tree(self, paths):
        self.run("rm -rf -- " + " ".join(map(shlex.quote, paths)))

    def clone(self, src, dst):
        """Copy within this file system, keeping owner and mode; the data never travels through QC."""
        s, d, t = shlex.quote(src), shlex.quote(dst), shlex.quote(dst + ".qc-part")
        self.run(
            f"cp -dRT --preserve=mode,ownership,timestamps,links -- {s} {t} && mv -fT -- {t} {d} || "
            f"{{ rm -rf -- {t}; exit 1; }}"
        )


class SshFS(ShellFS):
    """A folder on another computer."""

    SSH = os.environ.get("QC_SSH", "ssh")

    def __init__(self, host, parent):
        if host.startswith("-") or not host.strip():
            raise OSError(T("invalid host name"))
        self.host, self.parent, self.home = host, parent, "/"
        run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
        os.makedirs(run, 0o700, exist_ok=True)
        ctl = os.path.join(run, "qc-ssh-%C")
        self.base = [self.SSH, "-o", "ControlMaster=auto", "-o", f"ControlPath={ctl}", "-o", "ControlPersist=300"]

    def connect(self):
        """Interactive (password/host key); the screen must be suspended."""
        r = subprocess.run(self.base + ["--", self.host, "pwd"], stdout=subprocess.PIPE, text=True)
        if r.returncode:
            raise OSError(T("ssh to {0} failed (code {1})").format(self.host, r.returncode))
        self.home = r.stdout.strip().split("\n")[-1] or "/"

    def argv(self, cmd):
        return self.base + ["-o", "BatchMode=yes", "--", self.host, cmd]

    def tty(self, cmd):
        return self.base + ["-t", "--", self.host, cmd]


class SudoFS(ShellFS):
    """This computer's own disk, seen as root.

    QC itself never runs as root: only these single commands do, through sudo.
    """

    SUDO = os.environ.get("QC_SUDO", "sudo")
    host, home = "root", "/root"
    parent = (LOCAL, "/", None)

    def alive(self):
        """Can sudo do its work without asking for a password? Asking also extends its patience."""
        return subprocess.run([self.SUDO, "-n", "-v"], stdin=subprocess.DEVNULL, capture_output=True).returncode == 0

    def connect(self):
        """Let sudo ask for the password; the screen must be suspended."""
        if subprocess.run([self.SUDO, "-v"]).returncode:
            raise OSError(T("sudo did not give permission"))

    def argv(self, cmd):
        return [self.SUDO, "-n", "--", "sh", "-c", cmd]

    def tty(self, cmd):
        return [self.SUDO, "--", os.environ.get("SHELL") or "/bin/sh", "-c", cmd]

    def free(self, path):
        return LOCAL.free(path)


# ---------------------------------------------------------------- opening

ZIP = {"zip", "jar", "war", "apk", "epub", "cbz", "odt", "ods", "odp", "docx", "xlsx", "pptx", "whl", "xpi"}
BROWSE_ZIP = {"zip", "jar", "war", "apk", "cbz", "whl", "xpi"}  # Enter opens these as a folder
TAR = {"tar", "tgz", "tbz", "tbz2", "txz", "tzst"}
SEVEN = {"7z", "rar", "iso", "rpm", "deb", "cab", "arj", "lzh", "lha", "cpio", "dmg", "wim", "cbr"}
CBM = {"d64", "d71", "d81"}


def archive_kind(name):
    n = name.lower()
    ext = n.rpartition(".")[2]
    if ext in TAR or n.endswith((".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst")):
        return TarFS
    if ext in ZIP:
        return ZipFS
    if ext in CBM:
        return CbmFS
    if ext in SEVEN and shutil.which("7z"):
        return SevenFS
    return None


def open_archive(fs, path, parent):
    kind = archive_kind(path)
    if not kind:
        raise OSError(T("unknown archive type"))
    if not fs.local:
        path = materialize(fs, path)
        kind = type(kind.__name__, (kind,), {"writable": False})  # a copy: don't write to it
    try:
        return kind(path, parent)
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, ValueError) as e:
        raise OSError(T("cannot read archive: {0}").format(e))


def materialize(fs, path):
    """Local path holding the contents of path."""
    if fs.local:
        return path
    dst = os.path.join(tmpdir(), posixpath.basename(path))
    with fs.open(path) as r, open(dst, "wb") as w:
        shutil.copyfileobj(r, w, 1 << 18)
    return dst
