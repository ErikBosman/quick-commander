"""File systems: local, archives, C64 disk images, SSH, root and search results.

Every FS offers the same few methods (list, stat, open, put, mkdir, remove_tree, rename), so panels,
viewer and copying work the same everywhere. Paths inside an FS always use "/" and start at its own
root. FS.parent remembers where you came from, for going back up out of an archive.

The classes:

  FS                 the common interface; everything that writes is refused by default
    Local            the normal disk; LOCAL is the one instance that everybody shares
      Results        a list of files found by a search, shown as if it were a folder
    Tree             an archive: its whole table of contents is kept in memory
      ZipFS          zip and everything that is a zip inside; the only writable archive
      TarFS          tar, also compressed
      SevenFS        whatever the program 7z can read
      CbmFS          disk images of the Commodore 64
    ShellFS          files reached by running shell commands
      SshFS          on another computer
      SudoFS         on this computer, as root

Ideas that come back everywhere:

- A listing is a list of Entry objects. A path is a plain string; which FS it belongs to is known only
  by whoever holds the path (a Tab in panel.py, a Job in ops.py).
- Failures are normally reported as OSError with a readable text, also when the cause was another
  library or an outside program, so that callers can handle them all in the same way.
- "local" means that the paths are real paths of this computer, which os functions and other programs
  can use directly. "writable" means that put, mkdir and so on work.
- Writing goes to a temporary name first and is moved into place at the end, so what was there stays
  intact until the new contents are complete. For an archive the same is done with the archive as a
  whole: begin(), then changes, then commit() or rollback().
- A program that needs a real file (viewer, editor, an application) gets one from materialize().

None of these classes draws on the screen, so they can be used from a background thread. The connect()
methods are special: they let ssh or sudo ask for a password on the normal terminal.
"""

import atexit
import hashlib
import importlib
import io
import os
import posixpath
import re
import shlex
import shutil
import stat
import struct
import subprocess
import tarfile
import tempfile
import threading
import time
import warnings
import zipfile

from .i18n import T

# Folder that holds all temporary files of this run of QC; None until the first one is needed.
_tmp = None


def tmpdir():
    """Return a new, empty temporary folder that disappears on exit.

    All of them are made inside one folder (qc-... in the system's temporary folder), so a single action
    at exit cleans up everything. Each call makes a separate folder inside it: two files with the same
    name, taken from different archives, then never overwrite each other and can both keep their own
    name.
    """
    global _tmp
    if _tmp is None:
        # mkdtemp makes a folder that only the user can enter (mode 0700).
        _tmp = tempfile.mkdtemp(prefix="qc-")
        # True is ignore_errors: at exit there is nobody left to tell that something could not be
        # removed.
        atexit.register(shutil.rmtree, _tmp, True)
    return tempfile.mkdtemp(dir=_tmp)


class Entry:
    """One file or folder in a listing. isdir is also true for a link to a folder.

    name      name in its folder; in search results a path relative to the search folder
    size      size in bytes; for a link on the local disk or in an archive the size of what it points to, over SSH
              and as root that of the link itself
    mtime     time of the last change, in seconds since 1970; 0 if unknown
    mode      permissions and file type together, as in os.stat (st_mode)
    isdir     a folder, or a link to one: something that can be entered. In an archive a link is never a
              folder, as it cannot be entered there
    islink    a symbolic link
    target    where a link points to, exactly as written in the link
    uid, gid  owner and group: numbers on the local disk, names in a tar and in a ShellFS
    broken    a link to nothing, or a file that cannot be read
    raw       what the file system itself needs to find the contents again: the original name in an archive,
              or (track, sector) on a C64 disk
    dirsize   total size of a folder; None until it has been counted (see App.dirsize in app.py)
    nlink     number of hard links: names that this same file has; only known on the local disk, else 1
    """

    # Fixed fields instead of a dictionary for each object: that saves memory in folders and archives
    # with very many files.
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
        """Store the fields; see the class for their meaning. All but the name can be left out."""
        self.name, self.size, self.mtime, self.isdir = name, size, mtime, isdir
        # Some sources know no permissions (7z, C64 disks, zips made on other systems). Those get the
        # usual ones, 755 for a folder and 644 for a file, with the file type added as os.stat does.
        self.mode = mode or (stat.S_IFDIR | 0o755 if isdir else stat.S_IFREG | 0o644)
        self.islink, self.target, self.uid, self.gid = islink, target, uid, gid
        self.broken, self.raw, self.dirsize, self.nlink = broken, raw, None, nlink

    @property
    def base(self):
        """The name without folders; only different from name in search results."""
        return posixpath.basename(self.name)

    @property
    def realdir(self):
        """A real folder (not a link to one).

        The difference matters for everything that goes into subfolders: following links could lead out
        of the chosen folder or round in circles.
        """
        return self.isdir and not self.islink

    @property
    def ext(self):
        """The extension in lower case, without the dot; "" if there is none.

        A dot at the very beginning does not count (hence i > 0): ".bashrc" is a hidden file without an
        extension, not a file with the extension "bashrc".
        """
        b = self.base
        i = b.rfind(".")
        return b[i + 1 :].lower() if i > 0 else ""


class FS:
    """Base for all file systems: read-only until a subclass says otherwise.

    A subclass must provide list(path), stat(path), open(path) and label(path):

      list(path)    list of Entry objects of a folder, without "." and ".."
      stat(path)    one Entry, or None if it does not exist
      open(path)    file object to read bytes from; closing it is up to the caller. Only read(), close() and
                    "with" are certain to work: a file in an archive cannot go back to an earlier position
      label(path)   how the place is shown to the user, for example "root:/etc"
    """

    # True if paths are real paths on this computer, usable with os functions and other programs.
    local = False
    # True if put, mkdir, rename and remove_tree can be used (a zip has no rename).
    writable = False
    # name is what the cursor goes back to after leaving; it can be None.
    parent = None  # (fs, path, name) we came from

    def begin(self):
        """Start a series of changes. Does nothing where each change is made at once.

        The pattern for callers is begin(), changes, then commit(); or rollback() if anything went
        wrong. Only ZipFS really needs it: see there.
        """
        pass

    def commit(self):
        """Make the changes since begin() final."""
        pass

    def rollback(self):
        """Throw away the changes since begin(). Where changes are made at once this can do nothing."""
        pass

    def free(self, path):
        """(free bytes, total bytes) of the disk that holds path, or None if unknown."""
        return None

    def join(self, path, name):
        """Path of name inside the folder path.

        posixpath instead of os.path, to make clear that the "/" belongs to the path of the FS.
        """
        return posixpath.join(path, name)

    def readonly(self):
        """Refuse a change. put, mkdir, remove_tree and rename all come here unless a subclass replaces them."""
        raise OSError(T("this archive type is read-only"))

    def put(self, path, src, size, mtime, mode):
        """Write a file: the contents of src become the file path, replacing what is there.

        src is anything with read(n) that gives bytes, size the number of bytes it will give, mtime and
        mode what the new file should get. In a background job src is a reader that also counts progress
        and raises Cancelled to stop (see ops.py), so every put must clean up after any exception, or
        leave that to rollback().
        """
        self.readonly()

    def mkdir(self, path):
        """Make a folder; no error if it exists already."""
        self.readonly()

    def remove_tree(self, paths):
        """Delete everything in the list paths for good, folders with all their contents.

        A list and not one path, because for a zip and over SSH doing it all at once is far cheaper than
        one by one.
        """
        self.readonly()

    def rename(self, a, b):
        """Give a the new path b, within this same file system.

        What happens if b exists differs: Local replaces it, ShellFS leaves everything as it was. So the
        caller must check that first.
        """
        self.readonly()

    # ---- for comparing whole folders; status(text) shows progress and stops after Esc
    def tree(self, path, status):
        """{relative path: (kind, size or target of a link)} of everything that is not a folder.

        Used to compare two whole folders. Kinds: "f" a normal file with its size, "l" a link with its
        target, "special" a device, pipe or socket. A folder that cannot be read is in the result as
        "unreadable", with "/" after its name, so that the comparison can say so instead of silently
        calling it equal. Empty folders are not mentioned at all.

        Links are not followed: a link is compared as a link.
        """
        out = {}

        def walk(p, rel):
            """Add everything in folder p to out. rel is the same folder relative to the start, with "/" at
            the end ("" for the start itself).
            """
            status(p)
            for e in self.list(p):
                r = rel + e.name
                if e.islink:
                    out[r] = ("l", e.target)
                elif not e.isdir:
                    # Not every archive stores a file type in the mode; no type at all then counts as a
                    # normal file.
                    out[r] = ("f", e.size) if stat.S_ISREG(e.mode) or not stat.S_IFMT(e.mode) else ("special", 0)
                else:
                    try:
                        walk(self.join(p, e.name), r + "/")
                    # Only for folders below the start: if the start itself cannot be read, the error
                    # goes to the caller.
                    except OSError:
                        out[r + "/"] = ("unreadable", 0)

        walk(path, "")
        return out

    def sums(self, path, names, status):
        """{relative path: SHA-256}; a file that cannot be read is missing.

        names are paths relative to path. status(name) is called for every piece that is read, so that
        Esc also works in the middle of a large file.
        """
        out = {}
        for n in names:
            h = hashlib.sha256()
            try:
                with self.open(self.join(path, n)) as f:
                    # 1 MiB at a time, so a file of any size fits in memory.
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
        """The path itself, with the home folder shortened to "~"."""
        home = os.path.expanduser("~")
        return "~" + path[len(home) :] if path == home or path.startswith(home + "/") else path

    def _entry(self, name, path, st=None):
        """Make an Entry with the given name for the file at path.

        st is the result of lstat if the caller has it already; that saves asking the kernel twice.
        Raises OSError if the file itself is gone; a link to nothing is not an error but gives
        broken=True.
        """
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
        # lstat described the link; what the user wants to see is what it leads to, so folder or not,
        # size and mode come from there. Owner and time stay those of the link.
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
        """All entries of a folder, in the order in which the disk gives them; panel.py sorts them."""
        out = []
        # Each item from scandir can give its own lstat, without the path being put together again here.
        with os.scandir(path) as it:
            for d in it:
                try:
                    out.append(self._entry(d.name, d.path, d.stat(follow_symlinks=False)))
                except OSError:
                    # The name exists but tells nothing about itself, for example because it was deleted
                    # just now or on a damaged disk. Showing it as broken is better than failing for the
                    # whole folder.
                    out.append(Entry(d.name, broken=True))
        return out

    def stat(self, path):
        """Entry for path, or None if it does not exist. Other errors, such as no permission, are raised.

        NotADirectoryError occurs when something in the middle of the path is a file; then the path does
        not exist either.
        """
        try:
            return self._entry(os.path.basename(path), path)
        except (FileNotFoundError, NotADirectoryError):
            return None

    def open(self, path):
        """Open for reading, as bytes."""
        return open(path, "rb")

    def mkdir(self, path):
        """Make a folder, with the folders above it if needed."""
        os.makedirs(path, exist_ok=True)

    def rename(self, a, b):
        """Rename or move on the same disk. Replaces an existing file b, as os.rename does."""
        os.rename(a, b)

    def free(self, path):
        """(free, total) in bytes, or None if the system cannot tell.

        f_bavail is what a normal user can still use; it leaves out the part some file systems reserve
        for root. Both numbers are in blocks of f_frsize bytes.
        """
        try:
            s = os.statvfs(path)
            return s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize
        except OSError:
            return None

    def put(self, path, src, size, mtime, mode):
        """Write src to path through a temporary file next to it.

        Used for what comes out of an archive or from another computer; from disk to disk is done by
        Job.copy_local in ops.py. size is not needed here.
        """
        # In the same folder, because replacing in one step only works within one disk. The name starts
        # with a dot, so that it is a hidden file while it grows.
        fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "wb") as f:
                # Blocks of 256 KiB (1 << 18).
                shutil.copyfileobj(src, f, 1 << 18)
            # Only the nine permission bits: setuid and setgid from an archive are not taken over. No
            # bits at all means that the archive did not know them. Without this line the file would
            # keep mkstemp's own mode, 600.
            os.chmod(tmp, (mode & 0o777) or 0o644)
            # 0 = unknown: then the file simply gets the present time.
            if mtime > 0:
                os.utime(tmp, (mtime, mtime))
            # From here on the new file is there completely, or, if this fails, the old one still is.
            os.replace(tmp, path)
        # Also for Cancelled and Ctrl+C, not only for errors: never leave the temporary file behind.
        except BaseException:
            if os.path.lexists(tmp):
                os.unlink(tmp)
            raise

    def remove_tree(self, paths):
        """Delete for good. A link to a folder is only removed itself; what it points to stays."""
        for p in paths:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.unlink(p)


# The one shared instance. "fs is LOCAL" is used as a test for a normal folder, as opposed to search
# results, which are also local.
LOCAL = Local()


class Results(Local):
    """Search results as a panel: names are paths relative to root.

    It is a Local, because all the files are real files: opening, copying and deleting work as always.
    Only the listing differs.
    """

    def __init__(self, title, root, names, parent):
        """title is what the panel shows, root the folder that was searched, names the paths found in it,
        and parent the place to return to, as in FS.parent.
        """
        self.title, self.root, self.names, self.parent = title, root, names, parent

    def label(self, path):
        """The title of the search instead of a path."""
        return self.title

    def list(self, path):
        """An Entry for every file found; path is ignored, as there is only one list.

        The data is read again each time. What has been deleted or moved since the search is left out.
        """
        out = []
        for n in self.names:
            p = os.path.join(self.root, n)
            try:
                out.append(self._entry(n, p))
            except OSError:
                pass
        return out


# ---------------------------------------------------------------- archives

# What the libraries raise for a damaged archive. None of these is an OSError, so they have to be
# converted, or they would end the program. zlib, lzma and zstd each have an error of their own; bz2 needs
# nothing here, as it raises OSError itself. A Python without one of these has no such module: it can be
# built without them, and zstd only exists from Python 3.14 on.
DAMAGED = (zipfile.BadZipFile, tarfile.TarError, EOFError, ValueError, struct.error)
for _module, _name in (("zlib", "error"), ("lzma", "LZMAError"), ("compression.zstd", "ZstdError")):
    try:
        DAMAGED += (getattr(importlib.import_module(_module), _name),)
    except ImportError:
        pass


class Member:
    """A file in an archive, opened for reading. Damage in it is reported as an OSError.

    Damage often shows only halfway or at the end, when the checksum turns out to be wrong. A layer
    around the real file object f is the one place that sees all of that.
    """

    def __init__(self, f):
        """f is the file object of zipfile, tarfile and so on."""
        self.f = f

    def read(self, n=-1):
        """At most n bytes, or everything if n is -1."""
        try:
            return self.f.read(n)
        except DAMAGED:
            raise OSError(T("file is damaged or unreadable"))

    def close(self):
        """Close the real file."""
        self.f.close()

    def __enter__(self):
        """For use with `with`."""
        return self

    def __exit__(self, *a):
        """Close at the end of the `with`, also after an error."""
        self.close()


class Tree(FS):
    """Archive with its tree in memory.

    An archive has a flat list of names, often without separate items for the folders. Here that list
    becomes a tree once, after which listing a folder needs no reading at all.

    dirs is {path of a folder: {name: Entry}}, with "/" always present. A subclass provides two methods:
    load() reads the table of contents and calls add() for each item; read(entry) returns a file object
    with the contents of one file, found through entry.raw.
    """

    def __init__(self, file, parent):
        """Open the archive file (a real, local path). parent is where it was opened from, see FS.parent."""
        # The real path: a changed zip replaces its file, and that must not be a link to it.
        self.file, self.parent = os.path.realpath(file), parent
        self.name = os.path.basename(file)
        self.reload()

    def reload(self):
        """Read the table of contents again from the start, also after a change."""
        self.dirs = {"/": {}}
        self.load()

    def label(self, path):
        """Name of the archive and the path in it, as in "photos.zip:/2024"."""
        return f"{self.name}:{path}"

    def _parts(self, name):
        r"""Split a name from an archive into its parts, without anything that is not a name.

        Some programs write "\" between folders. "", "." and ".." are dropped, which also makes an
        absolute path relative. This is a safety measure: a hostile archive can contain names such as
        "../../.bashrc", and those must not lead out of the destination folder when copying.
        """
        return [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]

    def add(self, name, e):
        """Put Entry e in the tree under name, a path in the archive. Sets e.name to the last part.

        Folders on the way that the archive does not mention (or not yet) are made here, with the time
        of the item inside. If an item for the folder itself follows, it replaces the made-up one.
        """
        parts = self._parts(name)
        if not parts:
            return
        d = "/"
        # Walk down from the root and make what is missing. A file with the same name as a folder has to
        # give way: otherwise what is in the folder could not be reached.
        for p in parts[:-1]:
            sub = self.dirs[d].get(p)
            if sub is None or not sub.isdir:
                self.dirs[d][p] = Entry(p, isdir=True, mtime=e.mtime)
            d = posixpath.join(d, p)
            self.dirs.setdefault(d, {})
        e.name = parts[-1]
        full = posixpath.join(d, e.name)
        # setdefault: the folder may have contents already.
        if e.isdir:
            self.dirs.setdefault(full, {})
        elif full in self.dirs:
            return
        # If a name occurs more than once the last one counts, as when unpacking.
        self.dirs[d][e.name] = e

    def resolve(self, links):
        """Give symbolic links the size of the file they lead to.

        links is a list of (path in the archive, Entry). Called at the end of load(), as the file can come
        after the link. A link to another link is followed to the end. One that leads to nothing in the
        archive, or round in a circle, is marked as broken. A link to a folder keeps size 0 and cannot be
        entered. The result is a list of (Entry of the link, Entry it leads to or None).
        """
        out = []
        for name, e in links:
            path, to = "/" + "/".join(self._parts(name)), e
            # 40 steps is also the limit of Linux itself; more is a circle.
            for _ in range(40):
                path = posixpath.normpath(posixpath.join(posixpath.dirname(path), to.target))
                to = self.stat("/" + "/".join(self._parts(path)))
                if to is None or not to.islink:
                    break
            if to is None or to.islink:
                e.broken, to = True, None
            else:
                e.size = 0 if to.isdir else to.size
            out.append((e, to))
        return out

    def list(self, path):
        """Entries of a folder in the archive. FileNotFoundError if there is no such folder."""
        if path not in self.dirs:
            raise FileNotFoundError(path)
        return list(self.dirs[path].values())

    def stat(self, path):
        """Entry for path, or None. The root has no item in the archive, so it gets one made here."""
        if path == "/":
            return Entry("/", isdir=True)
        d, n = posixpath.split(path)
        return self.dirs.get(d, {}).get(n)

    def open(self, path):
        """File object with the contents of a file.

        FileNotFoundError for a folder or an unknown path, OSError for damage. What the subclass gives is
        wrapped in a Member, because damage can also show later, while reading.
        """
        e = self.stat(path)
        if e is None or e.isdir:
            raise FileNotFoundError(path)
        try:
            return Member(self.read(e))
        except DAMAGED:
            raise OSError(T("file is damaged or unreadable"))

    def _all(self, path):
        """Generate path and the paths of everything below it.

        For a file that is just the file: it is not in dirs, so there is nothing to go through.
        """
        yield path
        for e in self.dirs.get(path, {}).values():
            yield from self._all(posixpath.join(path, e.name))


class ZipFS(Tree):
    """A zip, writable.

    A zip has its table of contents at the end, and an item in it cannot simply be replaced in place. So
    adding is appending to the file, and removing is writing a new zip without the item.

    All changes go to a copy (work) next to the original. begin() makes it, commit() puts it in place of
    the original, rollback() throws it away. put, mkdir and remove_tree only work in between.
    """

    writable = True

    def load(self):
        """Read the table of contents. work, the path of the copy being changed, is None outside changes."""
        self.work = None
        links = []
        with zipfile.ZipFile(self.file) as z:
            for i in z.infolist():
                # Zips made on Unix keep the mode in the upper 16 bits; if these are 0, Entry fills in
                # the usual permissions.
                mode = i.external_attr >> 16
                try:
                    # A zip stores local time as (year, month, day, hour, minute, second). The two zeros
                    # are weekday and day of the year, which mktime ignores; -1 lets it work out summer
                    # time itself.
                    mt = time.mktime(i.date_time + (0, 0, -1))
                # A date that cannot be converted: unknown.
                except (ValueError, OverflowError):
                    mt = 0
                e = Entry("", i.file_size, mt, mode, i.is_dir(), raw=i.filename)
                # A link is a file with the target as its contents. The mode becomes that of a normal file,
                # as for links in a tar. 4096 bytes is the longest path that Linux allows.
                if stat.S_ISLNK(mode) and i.file_size <= 4096:
                    try:
                        e.target = z.read(i).decode("utf-8", "surrogateescape")
                        e.islink, e.mode = True, stat.S_IFREG | 0o777
                        links.append((i.filename, e))
                    # With a password or damaged: then it stays what it was, a small file.
                    except (RuntimeError, *DAMAGED):
                        pass
                self.add(i.filename, e)
        # Reading a link gives the file it leads to. None: there is nothing to read.
        for e, to in self.resolve(links):
            e.raw = None if to is None or to.isdir else to.raw

    def read(self, e):
        """File object for one file in the zip, unpacked while reading.

        During changes it reads from the copy, so that a file just written can be checked. The zipfile
        module raises RuntimeError for a file with a password, and also for an unknown compression
        method; both become an OSError.
        """
        if e.raw is None:  # a link to a folder or to nothing
            raise OSError(T("{0}: not a regular file").format(e.name))
        z = zipfile.ZipFile(self.work or self.file)
        try:
            return z.open(e.raw)
        except RuntimeError as x:  # encrypted
            raise OSError(str(x))
        finally:
            z.close()  # open members keep the file alive

    # Changes are made on a copy; only commit() replaces the original.
    def begin(self):
        """Make the working copy, in the same folder, so that commit() can replace the original in one
        step.

        It needs as much free space as the zip itself. In return an aborted or failed change never
        damages the original.
        """
        fd, self.work = tempfile.mkstemp(prefix=".qc-", suffix=".zip", dir=os.path.dirname(self.file))
        # Only the unique name is needed; the file is opened by name from here on.
        os.close(fd)
        try:
            # copy2 also takes over the permissions, which mkstemp has set to 600.
            shutil.copy2(self.file, self.work)
        except BaseException:
            self.rollback()
            raise

    def commit(self):
        """Replace the original by the changed copy and read the table of contents again."""
        os.replace(self.work, self.file)
        self.work = None
        self.reload()

    def rollback(self):
        """Delete the copy, and forget the changes made to the tree in memory by reading the original
        again.
        """
        if self.work and os.path.exists(self.work):
            os.unlink(self.work)
        self.work = None
        self.reload()

    def _info(self, path, mtime, mode, d=False):
        """ZipInfo (the item in the table of contents) for a new file, or for a folder if d is true."""
        # A zip cannot store dates before 1980. 315619200 is 2 January 1980 in UTC: one day of margin,
        # so that in no time zone it becomes 1979. Older or unknown times are replaced by the present
        # time. The last year is 2107: later times become 30 December of that year, again with a margin.
        t = time.localtime(min(mtime, 4354646400) if mtime > 315619200 else time.time())[:6]
        # In a zip, names have no "/" at the start, and a "/" at the end means a folder.
        zi = zipfile.ZipInfo(path.strip("/") + ("/" if d else ""), t)
        zi.compress_type = zipfile.ZIP_STORED if d else zipfile.ZIP_DEFLATED
        # The counterpart of load(): file type and permissions go in the upper 16 bits.
        zi.external_attr = ((stat.S_IFDIR if d else stat.S_IFREG) | (mode & 0o777)) << 16
        return zi

    def put(self, path, src, size, mtime, mode):
        """Add a file to the working copy, in place of one with the same name.

        The old one is only removed when the new one is complete. After an error the working copy is as
        it was, so the user can skip this file and go on with the others.
        """
        zi = self._info(path, mtime, mode)
        # The table of contents is at the end of the zip, and what is added is written over it. Keep it:
        # putting it back in its place undoes everything.
        with zipfile.ZipFile(self.work) as z:
            start, count = z.start_dir, len(z.infolist())
        with open(self.work, "rb") as f:
            f.seek(start)
            table = f.read()
        try:
            # For a short time there can be two files with this name, about which zipfile gives a warning.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                # "a" appends. The size decides about the zip64 format, needed from 2 GiB on; it has to be
                # chosen before the first byte is written. Choosing it from 1 GiB on leaves room for a file
                # that grows; one that still gets too large gives a RuntimeError.
                try:
                    with zipfile.ZipFile(self.work, "a") as z, z.open(zi, "w", force_zip64=size > 1 << 30) as f:
                        shutil.copyfileobj(src, f, 1 << 18)
                except RuntimeError as x:
                    raise OSError(str(x))
            # Now take out the old one. The first count items were there before, so of those the one with
            # this name goes; what comes after them is the new one, which stays.
            if self.stat(path):
                parts = self._parts(path)
                self._rewrite(lambda n, i: n >= count or self._parts(i.filename) != parts)
        except BaseException:
            with open(self.work, "r+b") as f:
                f.seek(start)
                f.truncate()
                f.write(table)
            raise
        self.add(path, Entry("", size, mtime, mode, raw=zi.filename))

    def mkdir(self, path):
        """Add an empty folder, if it is not there yet."""
        if self.stat(path) is None:
            zi = self._info(path, 0, 0o755, True)
            with zipfile.ZipFile(self.work, "a") as z:
                z.writestr(zi, b"")
            self.add(path, Entry("", isdir=True, mtime=time.time(), raw=zi.filename))

    def remove_tree(self, paths):
        """Remove the given paths with everything in them, in one pass for the whole list."""
        # Names are compared in the form _parts gives them, so without "\", "." or a "/" at the end.
        # This way the original spelling in the zip does not matter.
        gone = {"/".join(self._parts(q)) for p in paths for q in self._all(p)}
        self._rewrite(lambda n, i: "/".join(self._parts(i.filename)) not in gone)
        # Now the same in memory: out of the parent folder, and the folder itself with all subfolders.
        for p in paths:
            d, n = posixpath.split(p)
            self.dirs.get(d, {}).pop(n, None)
            for q in [q for q in self.dirs if q == p or q.startswith(p + "/")]:
                del self.dirs[q]

    def _rewrite(self, keep):
        """Write the working copy again with only the items for which keep(number, ZipInfo) is true.

        Everything that stays is unpacked and packed again; that also means that it fails in a zip with a
        password, or with damage in it. Then the working copy stays as it was.
        """
        fd, new = tempfile.mkstemp(prefix=".qc-", suffix=".zip", dir=os.path.dirname(self.file))
        os.close(fd)
        try:
            with zipfile.ZipFile(self.work) as a, zipfile.ZipFile(new, "w") as b:
                b.comment = a.comment
                for n, i in enumerate(a.infolist()):
                    if not keep(n, i):
                        continue
                    # A folder has a name but no contents.
                    if i.is_dir():
                        b.writestr(i, b"")
                        continue
                    try:
                        # The same ZipInfo for both, which keeps name, time, mode and method. The order
                        # matters: opening for writing resets the sizes and checksum in it, and by then
                        # the reader has taken them over.
                        with a.open(i) as r, b.open(i, "w", force_zip64=i.file_size > 1 << 30) as w:
                            shutil.copyfileobj(r, w, 1 << 18)
                    except (RuntimeError, *DAMAGED) as x:
                        raise OSError(f"{i.filename}: {x}")
            # mkstemp makes files with mode 600; the zip has to keep its own permissions.
            shutil.copymode(self.file, new)
            os.replace(new, self.work)
        except BaseException:
            if os.path.exists(new):
                os.unlink(new)
            raise


class TarFS(Tree):
    """A tar, compressed or not; read-only.

    A compressed tar can only be read from the front, and changing it would mean writing everything
    again.
    """

    def load(self):
        """Read all headers. For a compressed tar that means unpacking it once completely."""
        # sizes: {name in the tar: size}, for hard links. links: the symbolic links.
        sizes, links = {}, []
        # "r:*" recognises the compression by the contents, whatever the extension says.
        with tarfile.open(self.file, "r:*") as t:
            for m in t:
                # A hard link has no contents of its own: it names an earlier item, and has that size.
                size = sizes[m.name] = sizes.get(m.linkname, 0) if m.islnk() else m.size
                e = Entry("", size, m.mtime, m.mode & 0o7777, m.isdir(), uid=m.uname, gid=m.gname, raw=m.name)
                # A tar stores the permissions apart from the file type; put them together as os.stat
                # does. Links and special files get the type of a normal file here; symbolic links are
                # marked below.
                e.mode |= stat.S_IFDIR if m.isdir() else stat.S_IFREG
                if m.issym():
                    e.islink, e.target = True, m.linkname
                    links.append((m.name, e))
                self.add(m.name, e)
        self.resolve(links)
        # The open tarfile for read() is in here, opened when the first file is needed. Each thread has its
        # own: a file can be viewed while a job is copying from the same tar, and with a shared one they
        # would move each other's position in the file.
        self.open_tar = threading.local()

    def read(self, e):
        """File object for one file.

        The tar stays open for the next one. A compressed tar can then continue where it was, as long as
        files are read in order, instead of unpacking from the start for every file.
        """
        tar = getattr(self.open_tar, "tar", None)
        if tar is None:
            tar = self.open_tar.tar = tarfile.open(self.file, "r:*")
        # A link is followed. KeyError: to something that is not in the tar. RecursionError: in a circle.
        try:
            f = tar.extractfile(e.raw)
        except (KeyError, RecursionError):
            f = None
        # extractfile itself gives None for what has no contents, such as a device or pipe.
        if f is None:
            raise OSError(T("{0}: not a regular file").format(e.name))
        return f


class SevenFS(Tree):
    """Everything 7z can read: 7z, rar, iso, rpm, cab, ...

    Read-only, through the program 7z. The options used in both commands:

      -p    an empty password: without it 7z would ask for one
      --    end of the options, so that a file name starting with "-" is not taken for one

    7z ends with 0 if all is well and 1 after a warning; only from 2 on has it really failed.
    """

    def load(self):
        """Read the table of contents from the output of "7z l"."""
        # l = list, -slt = technical form with one "Key = value" per line, -ba = no header and totals.
        # surrogateescape keeps bytes that are not UTF-8, so such names can be given back to 7z
        # unchanged.
        r = subprocess.run(
            ["7z", "l", "-slt", "-ba", "-p", "--", self.file],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="surrogateescape",
        )
        if r.returncode > 1:
            raise OSError((r.stderr or r.stdout).strip().split("\n")[-1] or T("7z cannot read this"))
        # There is an empty line after each item. v becomes for example {"Path": ..., "Size": ...,
        # "Folder": "-"}.
        for block in r.stdout.split("\n\n"):
            v = dict(l.split(" = ", 1) for l in block.splitlines() if " = " in l)
            if "Path" not in v:
                continue
            try:
                # The first 19 characters are date and time up to the second; a fraction can follow.
                mt = time.mktime(time.strptime(v.get("Modified", "")[:19], "%Y-%m-%d %H:%M:%S"))
            except ValueError:
                mt = 0
            # Accept either sign of a folder: not every type of archive gives the same fields.
            d = v.get("Folder") == "+" or v.get("Attributes", "").startswith("D")
            size = v.get("Size", "")
            self.add(v["Path"], Entry("", int(size) if size.isdigit() else 0, mt, 0, d, raw=v["Path"]))

    def read(self, e):
        """Unpack one file to an anonymous temporary file and return that.

        Not a pipe: this way an error is known before the caller has used any of the contents. A
        TemporaryFile has no name, so it disappears by itself when it is closed.
        """
        # The folder above a new tmpdir() is the common temporary folder of this run.
        f = tempfile.TemporaryFile(dir=os.path.dirname(tmpdir()))
        # x = extract, -so = contents to standard output, -spd = take * and ? in a name literally.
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
    """Readable text for a name in PETSCII, the character set of the C64. b is bytes.

    The C64 has two character sets. This follows the one with lower and upper case, in which a normal
    letter is lower case and one typed with Shift is a capital.

      0x41-0x5A    lower case letters (ASCII has the capitals there; 32 further are the small ones)
      0xC1-0xDA    capitals: 0x80 above their ASCII code
      0x2F         "/", which cannot be in a file name on Linux, so it becomes "-"
      0x5C         the pound sign; ASCII has "\\" there, which would be taken for the end of a folder name
      0x20-0x5D    the rest is taken as in ASCII
      others       graphic and control characters without a simple counterpart: "_"
    """
    out = []
    for c in b:
        if 0x41 <= c <= 0x5A:
            out.append(chr(c + 32))
        elif 0xC1 <= c <= 0xDA:
            out.append(chr(c - 0x80))
        elif c == 0x2F:
            out.append("-")
        elif c == 0x5C:
            out.append("£")
        elif 0x20 <= c < 0x5E:
            out.append(chr(c))
        else:
            out.append("_")
    return "".join(out)


class CbmFS(Tree):
    """D64, D71 and D81 (read-only).

    Exact copies of the disks of the Commodore 1541, 1571 and 1581 drives: just all sectors of 256 bytes
    one after the other. A sector is found by its track (from 1) and its number in the track (from 0).

    Everything on such a disk is a chain: the first two bytes of a sector are track and sector of the
    next one. Track 0 means that this was the last; the second byte then tells which byte in the sector
    is the last one used. The directory is such a chain, and so is each file.

    Folders are not supported here: everything is in the root. The file type is shown as an extension.
    """

    # File types by their number in the directory. Entries of type 0 (del) are skipped in load().
    TYPES = ("del", "seq", "prg", "usr", "rel", "cbm")

    def load(self):
        """Read the whole image into memory, check it, and read the directory."""
        with open(self.file, "rb") as f:
            # At most 2 MiB (2 << 20): more than the largest valid image, and a limit in case it is
            # something else.
            self.img = f.read(2 << 20)
        n = len(self.img)
        # A D81 has 80 tracks of 40 sectors, 819200 bytes; 822400 with one byte of error information for
        # each sector. 174848 is the smallest D64: 683 sectors.
        self.d81 = n in (819200, 822400)
        if not self.d81 and n < 174848:
            raise OSError(T("not a valid D64/D71/D81 image"))
        # Where the directory begins. The header with the name of the disk is in sector 0 of the same
        # track: 16 characters at position 4 (D81) or 0x90, filled up with 0xA0, a space typed with
        # Shift.
        t, s = (40, 3) if self.d81 else (18, 1)
        head = self.sector(40, 0)[4:20] if self.d81 else self.sector(18, 0)[0x90:0xA0]
        self.title = petscii(head.rstrip(b"\xa0"))
        # Files on such a disk have no date, so all get that of the image. seen stops a chain that goes
        # round in circles in a damaged image.
        mt, seen = os.path.getmtime(self.file), set()
        while t and (t, s) not in seen:
            seen.add((t, s))
            b = self.sector(t, s)
            # Eight entries of 32 bytes in a sector. In each: byte 2 the type, 3 and 4 track and sector
            # of the first block, 5 to 20 the name.
            for i in range(0, 256, 32):
                typ = b[i + 2]
                # The lowest three bits are the type; the higher ones say whether the file is closed and
                # locked.
                if typ & 7 and typ & 7 < len(self.TYPES):
                    name = petscii(b[i + 5 : i + 21].split(b"\xa0")[0]) or "_"
                    name = base = f"{name}.{self.TYPES[typ & 7]}"
                    k = 2
                    # The same name can occur twice, and names that differ in odd characters can become
                    # the same. Number them, or only the last one would be reachable.
                    while name in self.dirs["/"]:
                        name, k = f"{base}~{k}", k + 1
                    e = Entry("", 0, mt, raw=(b[i + 3], b[i + 4]))
                    try:
                        # The directory only knows the number of blocks. The real size is found by
                        # following the chain; that is quick, since it is all in memory.
                        e.size = len(self.chain(*e.raw))
                    except OSError:
                        e.broken = True
                    self.add(name, e)
            t, s = b[0], b[1]

    def sector(self, t, s):
        """The 256 bytes of sector s on track t. OSError if it does not exist."""

        def count(t):
            """Number of sectors on track t of a 1541 disk: outer tracks are longer and hold more."""
            return 21 if t < 18 else 19 if t < 25 else 18 if t < 31 else 17

        if self.d81:
            # o is the number of sectors before this one, ok whether track and sector are possible.
            o, ok = (t - 1) * 40 + s, 1 <= t <= 80 and s < 40
        else:
            # A D71 (1366 sectors, 349696 bytes) has two sides: tracks 36 to 70 are tracks 1 to 35 of
            # the second side, which comes after the 683 sectors of the first. u is the track on its own
            # side. Up to track 42, because some D64 images have more than the normal 35 tracks.
            side, u = (683, t - 35) if t > 35 and len(self.img) >= 349696 else (0, t)
            o, ok = side + sum(map(count, range(1, u))) + s, 1 <= u <= 42 and s < count(u)
        b = self.img[o * 256 : o * 256 + 256]
        if not ok or len(b) < 256:
            raise OSError(T("invalid sector {0}/{1}").format(t, s))
        return b

    def chain(self, t, s):
        """Contents of the file (or other chain) that starts at track t, sector s.

        OSError for a chain that comes back to itself or leads to a sector that does not exist.
        """
        out, seen = [], set()
        while t:
            if (t, s) in seen:
                raise OSError(T("sector chain loops"))
            seen.add((t, s))
            b = self.sector(t, s)
            t, s = b[0], b[1]
            # In the last sector (t is 0) s is the position of the last byte used, so up to and
            # including s.
            out.append(b[2:] if t else b[2 : s + 1])
        return b"".join(out)

    def label(self, path):
        """Name of the image, and the name of the disk in quotes, as the C64 itself shows it."""
        return f'{self.name}: "{self.title}"'

    def read(self, e):
        """File object with the contents, straight from memory."""
        return io.BytesIO(self.chain(*e.raw))


# ---------------------------------------------------------------- SSH and root


class ShellFS(FS):
    """Files reached by running shell commands somewhere else: over SSH, or as root.

    A subclass only says how to start such a command. Needs GNU find, xargs and coreutils there, and diff
    for checking a copy that was made there (Job.verify_clone in ops.py).

    Nothing of QC has to be installed on the other side, and for root QC itself needs no rights. Most
    methods are a single command, as each command costs a round trip. Names always go through
    shlex.quote, so spaces, quotes and "$" in a name cannot become part of the command.
    """

    writable = True
    # Name of the other side, shown before the path.
    host = ""

    def argv(self, cmd):
        """Command line that runs cmd without ever asking anything.

        cmd is text for a shell; the result is a list for subprocess. Used for all work in the
        background, where a question for a password would disturb the screen and hold up the work.
        """
        raise NotImplementedError

    def tty(self, cmd):
        """The same, but with the terminal: for commands the user types, and for a shell (see app.py)."""
        raise NotImplementedError

    def run(self, cmd, **kw):
        """Run cmd and return its output as bytes. OSError with the end of the error text if it fails.

        Extra arguments go to subprocess.run. Without them the command gets no input: standard input is
        the keyboard, and that belongs to QC.
        """
        r = subprocess.run(self.argv(cmd), capture_output=True, **({"stdin": subprocess.DEVNULL} | kw))
        if r.returncode:
            # 300 characters: enough for the reason, small enough for a dialog.
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:] or f"ssh: code {r.returncode}")
        return r.stdout

    @staticmethod
    def _kill(p):
        """Stop the process p. False if that is not allowed: as root it no longer belongs to this user."""
        try:
            p.kill()
            return True
        except PermissionError:
            return False

    def label(self, path):
        """The path with the name of the other side before it: host:/path."""
        return f"{self.host}:{path}"

    # What find prints for each file: nine fields, each closed by a zero byte. A zero byte is the only
    # character besides "/" that cannot be in a name, so names with spaces or line breaks are safe as
    # well.
    #
    #   %y  type: f, d, l (link), ...
    #   %Y  the same after following a link; N, L or ? if there is nothing there, it loops or it fails
    #   %s  size in bytes
    #   %T@  time of change in seconds since 1970, with a fraction
    #   %m  permissions, octal
    #   %u, %g  names of owner and group
    #   %l  target of a link
    #   %f  name without folder
    #
    # The raw string leaves "\0" as it is: find turns it into the zero byte, not Python.
    FMT = r"-printf '%y\0%Y\0%s\0%T@\0%m\0%u\0%g\0%l\0%f\0'"

    # Letters of %Y that need their own file type in the mode: pipe, socket, block and character device.
    SPECIAL = {"p": stat.S_IFIFO, "s": stat.S_IFSOCK, "b": stat.S_IFBLK, "c": stat.S_IFCHR}

    def _parse(self, data):
        """Turn output in the format FMT into a list of Entry objects.

        surrogateescape keeps bytes that are not UTF-8 in a form that goes back unchanged later on. The
        mode has the type of what is behind a link; if there is nothing there, that of a normal file.
        """
        f = data.decode("utf-8", "surrogateescape").split("\0")
        out = []
        # Nine fields at a time. After the last zero byte split gives one more, empty field; the end of
        # the range skips it.
        for i in range(0, len(f) - 8, 9):
            # In the order of FMT: type, type behind a link, size, time, mode, user, group, link target,
            # name.
            y, yy, size, mt, mode, u, g, l, name = f[i : i + 9]
            d = yy == "d"
            e = Entry(
                name,
                int(size),
                float(mt),
                int(mode, 8) | (stat.S_IFDIR if d else self.SPECIAL.get(yy, stat.S_IFREG)),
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
        """Entries of a folder.

        mindepth 1 leaves out the folder itself, maxdepth 1 stays out of its subfolders. LC_ALL=C makes
        the output independent of the language that is set on the other side.
        """
        # The "/" at the end makes find go into the folder if path is a link to one.
        q = shlex.quote(path.rstrip("/") + "/")
        return self._parse(self.run(f"LC_ALL=C find {q} -mindepth 1 -maxdepth 1 {self.FMT}"))

    def tree(self, path, status):
        """Same result as FS.tree, but with one command for the whole tree.

        Asking folder by folder would take a round trip for each. status is called once at the start, so
        Esc cannot stop the command itself. Links are not followed.
        """
        status(path)
        # find exits with 1 if anything went wrong on the way, for example a folder that was deleted in the
        # meantime. That must not spoil the rest. Folders it may not read are in the list as "unreadable".
        # Two cases, tried in this order ( -o is "or"):
        #
        # - a folder that may not be read: print it as "unreadable" and do not enter it (-prune). In
        #   "\0000" find reads \000 as the zero byte, after which the last 0 is the size.
        # - anything that is not a folder: print type, size, link target and path. %P is the path
        #   without the start folder.
        #
        # Other folders print nothing; find just goes into them. The last part, || [ $? = 1 ], turns
        # exit code 1 into success; other codes are still errors. That would also hide that the start
        # folder itself is missing or can't be read, so ls tries that first and gives the error message.
        q = shlex.quote(path.rstrip("/") + "/")
        text = self.run(
            f"LC_ALL=C ls {q} >/dev/null || exit 1; LC_ALL=C find {q} -mindepth 1 "
            r"\( -type d ! -readable -printf 'unreadable\0000\0\0%P/\0' -prune \) -o "
            r"\( ! -type d -printf '%y\0%s\0%l\0%P\0' \) 2>/dev/null || [ $? = 1 ]"
        )
        f = text.decode("utf-8", "surrogateescape").split("\0")
        out = {}
        # Four fields for each item: type, size, link target, path.
        for kind, size, target, name in zip(*[iter(f)] * 4):
            # Other types are the letters of find for a device, pipe or socket: p, s, b and c.
            known = {"f": ("f", int(size)), "l": ("l", target), "unreadable": ("unreadable", 0)}
            out[name] = known.get(kind, ("special", 0))
        return out

    def sums(self, path, names, status):
        """The other side does the calculating, so the files themselves never travel.

        Same result as FS.sums. A file that cannot be read gives no line, and so is missing. status is
        called after each file and not for each piece, so in a large file Esc only works at its end.
        """
        out = {}
        with tempfile.TemporaryFile() as todo:
            # The names go through standard input, as together they can be too long for a command line.
            # "./" in front keeps a name that starts with "-" from being taken for an option. xargs -0
            # expects a zero byte after each and starts sha256sum as often as is needed.
            todo.write("".join(f"./{n}\0" for n in names).encode("utf-8", "surrogateescape"))
            todo.seek(0)
            cmd = f"cd {shlex.quote(path)} && xargs -0 sha256sum"
            # Popen and not run: the output is read line by line while it is made, to show progress.
            p = subprocess.Popen(self.argv(cmd), stdin=todo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                for line in p.stdout:
                    # A line is "<64 hex digits> <space or *>./<name>". A "\" at the very start (group
                    # 1) says that the name is written with escapes, which sha256sum does for names with
                    # a line break or "\". So one line is always one file. re.S lets "." match anything
                    # in the name.
                    m = re.fullmatch(
                        r"(\\?)([0-9a-f]{64}) [ *]\./(.*)\n", line.decode("utf-8", "surrogateescape"), re.S
                    )
                    if m:  # a name with odd characters is written with backslashes
                        odd = {"\\\\": "\\", "\\n": "\n", "\\r": "\r"}
                        n = re.sub(r"\\[\\nr]", lambda x: odd[x[0]], m[3]) if m[1] else m[3]
                        out[n] = m[2]
                        status(n)
                # 255 is ssh's own exit code for a failed connection. Other codes are not an error here:
                # what could not be read is simply missing.
                if p.wait() == 255:
                    raise OSError(T("the connection was lost"))
            finally:
                # Also after Esc, when status() raises Cancelled. If the process has ended already this
                # does nothing. One that may not be killed stops by itself, because nobody reads its
                # output any more; waiting for that could take long.
                killed = self._kill(p)
                p.stdout.close()
                if killed:
                    p.wait()
        return out

    def stat(self, path):
        """Entry for path, or None if it does not exist.

        test -e is false for a link to nothing, hence -L as well. Without this check find would fail,
        and "does not exist" could not be told from other errors. maxdepth 0 describes only path itself.
        """
        q = shlex.quote(path)
        r = self._parse(self.run(f"if [ -e {q} ] || [ -L {q} ]; then LC_ALL=C find {q} -maxdepth 0 {self.FMT}; fi"))
        return r[0] if r else None

    def open(self, path):
        """Fetch the whole file to an anonymous temporary file and return that.

        So an error is known before anything is used, and the caller can read from any position. With
        "<" the shell opens the file, so a name starting with "-" is no problem for cat.

        A device, pipe or socket is refused, with exit code 9: reading a pipe would wait for ever, and a
        device may never end. A folder is left to cat, which has a clear message for it.
        """
        q = shlex.quote(path)
        # The common temporary folder of this run, as in SevenFS.read.
        f = tempfile.TemporaryFile(dir=os.path.dirname(tmpdir()))
        r = subprocess.run(
            self.argv(f"[ -e {q} ] && [ ! -f {q} ] && [ ! -d {q} ] && exit 9; cat < {q}"),
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.PIPE,
        )
        if r.returncode:
            f.close()
            if r.returncode == 9:
                raise OSError(T("special file (device, pipe or socket)"))
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:])
        f.seek(0)
        return f

    def put(self, path, src, size, mtime, mode):
        """Send src to the other side and put it in place as path, in one command.

        The contents go through standard input to a temporary name, path + ".qc-part". Only if they
        arrived completely are owner, mode and time set and is the file moved into place. mode is only
        used for a new file.
        """
        t = shlex.quote(path + ".qc-part")
        # The permissions as octal digits, for chmod; 644 if they are unknown.
        m = f"{mode & 0o777 or 0o644:o}"
        # A time of 0 means unknown: then it keeps the present time. ":" does nothing.
        touch = f"touch -d @{int(mtime)} {t}" if mtime else ":"
        # The length check stops an aborted copy from replacing the destination.
        # A link stays a link: its target is written. An existing file keeps its owner and mode. For the
        # SELinux label, chcon copies that of the existing file, which can be a special one that somebody has
        # chosen. A new file, or one where that fails, gets the label that belongs to its place, from
        # restorecon.
        # Line by line (d is the real destination, {t} the temporary file):
        #
        # - readlink -f follows links to the final place; it fails if the folder does not exist
        # - cat stores what comes in, and wc -c counts whether that is exactly size bytes; if not, the
        #   part is removed and the command fails
        # - existing file: --reference copies owner, mode and SELinux context from it. Failures of chown
        #   and chcon are ignored, as a normal user may not always do that. chmod comes after chown,
        #   which can clear bits of the mode. label is not empty if restorecon has to do its work
        # - touch -d @N sets the time, in seconds since 1970; mv -f never asks, and -T treats the
        #   destination as a file, never as a folder to move into. If that fails, the part is removed
        # - restorecon only exists on systems with SELinux; ":" at the end makes sure that this last
        #   step never counts as a failure
        cmd = f"""d=$(readlink -f -- {shlex.quote(path)}) && [ -n "$d" ] || exit 1
            cat > {t} && [ "$(wc -c < {t})" -eq {size} ] || {{ rm -f {t}; echo incomplete >&2; exit 1; }}
            label=1
            if [ -e "$d" ]; then
                chown --reference="$d" {t} 2>/dev/null; chmod --reference="$d" {t}
                chcon --reference="$d" {t} 2>/dev/null && label=
            else chmod {m} {t}; fi
            {touch} && mv -fT -- {t} "$d" || {{ rm -f {t}; exit 1; }}
            [ -z "$label" ] || [ -z "$(command -v restorecon)" ] || restorecon -- "$d" 2>/dev/null || :"""
        # Errors go to a file. With a pipe that nobody reads during the copy, both sides could end up
        # waiting for each other.
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(self.argv(cmd), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
            try:
                shutil.copyfileobj(src, p.stdin, 1 << 18)
                # End of the contents: cat stops and the rest of the command goes on.
                p.stdin.close()
            except BrokenPipeError:
                pass  # ssh's error message follows below
            except BaseException:
                # Before closing: otherwise cat sees a normal end. If it may not be killed, closing has
                # to do, and then the length check refuses what is not complete.
                if not self._kill(p):
                    try:
                        p.stdin.close()
                    except OSError:
                        pass
                p.wait()
                try:
                    self.run(f"rm -f {t}")
                except OSError:
                    pass
                raise
            # err is shared with the process, so go back to its start before reading.
            if p.wait():
                err.seek(0)
                raise OSError(err.read().decode("utf-8", "replace").strip()[-300:] or T("ssh: write failed"))

    def mkdir(self, path):
        """Make a folder, with the folders above it (-p); no error if it exists."""
        self.run(f"mkdir -p {shlex.quote(path)}")

    def rename(self, a, b):
        """Rename or move on the other side.

        -n never overwrites. Not every version of mv reports that as an error, so the caller must check
        first whether the name is free; App.copy in app.py does.
        """
        self.run(f"mv -n {shlex.quote(a)} {shlex.quote(b)}")

    def remove_tree(self, paths):
        """Delete everything in the list for good, in one command. rm does not follow links."""
        self.run("rm -rf -- " + " ".join(map(shlex.quote, paths)))

    def clone(self, src, dst):
        """Copy within this file system, keeping owner and mode; the data never travels through QC.

        src can also be a folder: then this one command copies the whole tree. The options of cp: -d
        copies links as links, -R goes into folders, -T takes the destination as the exact name. As
        everywhere, the copy is made under a temporary name; if something fails that is removed again.
        """
        s, d, t = shlex.quote(src), shlex.quote(dst), shlex.quote(dst + ".qc-part")
        self.run(
            f"cp -dRT --preserve=mode,ownership,timestamps,links -- {s} {t} && mv -fT -- {t} {d} || "
            f"{{ rm -rf -- {t}; exit 1; }}"
        )


class SshFS(ShellFS):
    """A folder on another computer.

    Uses the normal ssh program, so ~/.ssh/config, keys and known hosts all work as usual.
    """

    # Program to use; the variable QC_SSH can name another one.
    SSH = os.environ.get("QC_SSH", "ssh")

    def __init__(self, host, parent):
        """host is what you would type after ssh: "name" or "user@name". Does not connect yet."""
        # ssh would take a name starting with "-" as an option, and some options run a command. The "--"
        # further on guards against the same.
        if host.startswith("-") or not host.strip():
            raise OSError(T("invalid host name"))
        self.host, self.parent, self.home = host, parent, "/"
        # The place for the control socket: a folder of the user's own, because whoever can use the
        # socket can use the connection.
        run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
        os.makedirs(run, 0o700, exist_ok=True)
        # %C is filled in by ssh: a short code for this computer, host, port and user together. The path
        # of a socket may not be long, so a long host name would be a problem.
        ctl = os.path.join(run, "qc-ssh-%C")
        # One connection for all commands: the first one opens it (ControlMaster=auto), later ones go
        # through its socket, so without a new login. It stays open for 300 seconds after the last
        # command.
        self.base = [self.SSH, "-o", "ControlMaster=auto", "-o", f"ControlPath={ctl}", "-o", "ControlPersist=300"]

    def connect(self):
        """Interactive (password/host key); the screen must be suspended.

        Only the output is caught; questions and errors of ssh go straight to the terminal. Afterwards
        the connection is open, and argv() can use it without questions. Sets home, the folder to start
        in.
        """
        r = subprocess.run(self.base + ["--", self.host, "pwd"], stdout=subprocess.PIPE, text=True)
        if r.returncode:
            raise OSError(T("ssh to {0} failed (code {1})").format(self.host, r.returncode))
        # The last line: scripts that run at login may have printed something before it.
        self.home = r.stdout.strip().split("\n")[-1] or "/"

    def argv(self, cmd):
        """BatchMode=yes makes ssh fail instead of asking for a password."""
        return self.base + ["-o", "BatchMode=yes", "--", self.host, cmd]

    def tty(self, cmd):
        """-t gives the command a terminal on the other side, which programs such as an editor need."""
        return self.base + ["-t", "--", self.host, cmd]


class SudoFS(ShellFS):
    """This computer's own disk, seen as root.

    QC itself does not become root: only these single commands run as root, through sudo.

    local stays False, although the files are on this computer: with local=True the rest of QC would
    open them directly, as the normal user, and that is what does not work here.
    """

    # Program to use; the variable QC_SUDO can name another one.
    SUDO = os.environ.get("QC_SUDO", "sudo")
    # Shown before the path; and the home folder of root.
    host, home = "root", "/root"
    # Going up from "/" leads back to the normal disk.
    parent = (LOCAL, "/", None)

    def alive(self):
        """Can sudo do its work without asking for a password? Asking also extends its patience.

        -v only checks and renews the permission, without running anything; -n fails instead of asking.
        sudo forgets a password after some minutes, so App.keep_root in app.py calls this at most once a
        minute, before a key is handled, while a panel shows root.
        """
        return subprocess.run([self.SUDO, "-n", "-v"], stdin=subprocess.DEVNULL, capture_output=True).returncode == 0

    def connect(self):
        """Let sudo ask for the password; the screen must be suspended."""
        if subprocess.run([self.SUDO, "-v"]).returncode:
            raise OSError(T("sudo did not give permission"))

    def argv(self, cmd):
        """-n: fail instead of asking for a password."""
        return [self.SUDO, "-n", "--", "sh", "-c", cmd]

    def tty(self, cmd):
        """Here sudo may ask, and the command runs in the user's own shell, as the user typed it."""
        return [self.SUDO, "--", os.environ.get("SHELL") or "/bin/sh", "-c", cmd]

    def free(self, path):
        """Same disk, and asking for the free space needs no root.

        Only in a folder that the user may not enter is the answer None (unknown).
        """
        return LOCAL.free(path)


# ---------------------------------------------------------------- opening

# Extensions by the class that can open them, in lower case. All of these are zips inside, also the
# documents of office programs. panel.py uses the sets for the colour of archives as well.
ZIP = {"zip", "jar", "war", "apk", "epub", "cbz", "odt", "ods", "odp", "docx", "xlsx", "pptx", "whl", "xpi"}
# Enter opens these as a folder; the others, such as documents, with their own program.
BROWSE_ZIP = {"zip", "jar", "war", "apk", "cbz", "whl", "xpi"}
# Short forms; names such as x.tar.gz are recognised in archive_kind.
TAR = {"tar", "tgz", "tbz", "tbz2", "txz", "tzst"}
# For these the program 7z must be installed.
SEVEN = {"7z", "rar", "iso", "rpm", "deb", "cab", "arj", "lzh", "lha", "cpio", "dmg", "wim", "cbr"}
# Disk images of the C64.
CBM = {"d64", "d71", "d81"}


def archive_kind(name):
    """The class that can open a file with this name, or None if it is not a known archive.

    Decides by name only, so the file does not have to be opened or fetched for it. What needs 7z only
    counts as an archive if that program is installed.
    """
    # The extension is what follows the last dot. In "x.tar.gz" that is only "gz", and a single
    # compressed file has that too, so the double extensions are checked in full.
    n = name.lower()
    _, dot, ext = n.rpartition(".")
    # A file that is just called "zip" has no extension.
    if not dot:
        return None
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
    """Open the archive at path in fs and return it as a new FS.

    parent is (fs, path, name) to go back to, see FS.parent. What the libraries usually raise for a file
    that is not a valid archive becomes an OSError.
    """
    kind = archive_kind(path)
    if not kind:
        raise OSError(T("unknown archive type"))
    if not fs.local:
        # An archive in an archive or on another computer is fetched first. It is then a temporary copy,
        # and changes to it would be lost without notice. So make a subclass that is not writable.
        path = materialize(fs, path)
        kind = type(kind.__name__, (kind,), {"writable": False})  # a copy: don't write to it
    try:
        return kind(path, parent)
    # RuntimeError: a zip that needs a newer version of the format.
    except (RuntimeError, *DAMAGED) as e:
        raise OSError(T("cannot read archive: {0}").format(e))


def materialize(fs, path):
    """Local path holding the contents of path.

    For programs and functions that need a real file. On the local disk that is the file itself, not a
    copy, so changes to it are real changes. Otherwise it is a copy that disappears when QC ends; app.py
    writes an edited copy back.
    """
    if fs.local:
        return path
    # With its own name, as programs use the extension and show the name.
    dst = os.path.join(tmpdir(), posixpath.basename(path))
    with fs.open(path) as r, open(dst, "wb") as w:
        shutil.copyfileobj(r, w, 1 << 18)
    return dst
