"""The trash of the desktop (KDE, GNOME), following the freedesktop specification.

Every disk has its own trash, so that deleting never has to copy anything: the home
folder uses ~/.local/share/Trash, other disks a folder .Trash-<user number> at their top.
In it, files/ holds what was deleted and info/ a small text file for each item, with the
original place and the date.
"""

import errno
import os
import re
import shutil
import time
from urllib.parse import quote, unquote_to_bytes

from .i18n import T
from .term import cut, fit_mid, human, ui
from .widgets import ask, busy, choose, error, message, prompt

TRASHED = []  # deleted in this session, for Ctrl+Z: stack of lists of (file, info, original)


def _home():
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")


def _trash_dir(path):
    home = _home()
    os.makedirs(home, 0o700, exist_ok=True)
    dev = os.lstat(path).st_dev
    if dev == os.stat(home).st_dev:
        return home, None
    top = os.path.dirname(os.path.abspath(path))
    while not os.path.ismount(top):
        top = os.path.dirname(top)
    t = os.path.join(top, f".Trash-{os.getuid()}")
    os.makedirs(t, 0o700, exist_ok=True)
    if os.path.islink(t) or os.stat(t).st_uid != os.getuid():
        raise OSError(T("unsafe trash folder {0}").format(t))
    return t, top


def trash(path):
    """Move to the (KDE/GNOME) trash following the freedesktop specification."""
    path = os.path.abspath(path)
    t, top = _trash_dir(path)
    os.makedirs(t + "/files", 0o700, exist_ok=True)
    os.makedirs(t + "/info", 0o700, exist_ok=True)
    base, n = os.path.basename(path), 1
    while True:
        name = base if n == 1 else f"{base}.{n}"
        info, dst = f"{t}/info/{name}.trashinfo", f"{t}/files/{name}"
        n += 1
        if os.path.lexists(dst):
            continue
        try:
            fd = os.open(info, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            continue
    try:
        with os.fdopen(fd, "wb") as f:
            p = os.path.relpath(path, top) if top else path
            f.write(
                f"[Trash Info]\nPath={quote(os.fsencode(p))}\n"
                f"DeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n".encode()
            )
        os.rename(path, dst)
    except OSError:
        os.unlink(info)
        raise
    return dst, info, path


def undo_trash():
    """Restore the last batch from the trash. (count, errors)"""
    if not TRASHED:
        return 0, [T("There is nothing to restore.")]
    n, errs, left = 0, [], []
    for item in TRASHED.pop():
        dst, info, orig = item
        try:
            if os.path.lexists(orig):
                raise OSError(T("{0} exists again").format(orig))
            os.makedirs(os.path.dirname(orig), exist_ok=True)
            os.rename(dst, orig)
            os.unlink(info)
            n += 1
        except OSError as e:
            errs.append(str(e))
            left.append(item)
    if left:
        TRASHED.append(left)
    return n, errs


# ---------------------------------------------------------------- the trash as a whole


def _all():
    """(trash folder, top of its disk) for every disk; the top is None for the home trash."""
    found = [(_home(), None)]
    try:
        with open("/proc/self/mounts", "rb") as f:
            for line in f:
                _, top, typ = line.split()[:3]
                if typ != b"autofs":  # looking inside would mount it
                    top = os.fsdecode(re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), top))
                    found.append((os.path.join(top, f".Trash-{os.getuid()}"), top))
    except OSError:
        pass
    seen = set()
    for t, top in found:
        try:
            st = os.stat(t, follow_symlinks=top is None)
        except OSError:
            continue
        # Another user's folder is not ours to trust, and a disk can be mounted in several places.
        if os.path.isdir(t) and st.st_uid == os.getuid() and (st.st_dev, st.st_ino) not in seen:
            seen.add((st.st_dev, st.st_ino))
            yield t, top


def contents():
    """Everything in the trash as (date, size, file, info, original), newest first."""
    out = []
    for t, top in _all():
        try:
            names = os.listdir(t + "/info")
        except OSError:
            continue
        for n in names:
            file, info = f"{t}/files/{n[:-10]}", f"{t}/info/{n}"
            if not n.endswith(".trashinfo") or not os.path.lexists(file):
                continue
            try:
                with open(info, "rb") as f:
                    text = f.read(1 << 16)
                size = None if os.path.isdir(file) and not os.path.islink(file) else os.lstat(file).st_size
            except OSError:
                continue
            path = re.search(rb"^Path=(.+)$", text, re.M)
            date = re.search(rb"^DeletionDate=([\d-]{10})T([\d:]{5})", text, re.M)
            if not path:
                continue
            orig = os.path.normpath(os.path.join(top or "/", os.fsdecode(unquote_to_bytes(path[1].strip()))))
            # A disk from someone else must not be able to put files outside that disk.
            if top and not orig.startswith(top.rstrip("/") + "/"):
                continue
            out.append((b" ".join(date.groups()).decode() if date else "", size, file, info, orig))
    return sorted(out, key=lambda i: i[0], reverse=True)


def _forget(file):
    """Ctrl+Z must not look for something that is no longer in the trash."""
    TRASHED[:] = [b for b in ([i for i in batch if i[0] != file] for batch in TRASHED) if b]


def restore(item, to):
    _, _, file, info, _ = item
    if os.path.lexists(to):
        raise OSError(T("{0} exists again").format(to))
    os.makedirs(os.path.dirname(to), exist_ok=True)
    try:
        os.rename(file, to)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        shutil.move(file, to)
    os.unlink(info)
    _forget(file)


def erase(items, task=None):
    """Delete for good. The info goes last: what could not be deleted stays in the list."""
    errs = []
    for _, _, file, info, orig in items:
        if task:
            task.status(orig)
        try:
            if os.path.isdir(file) and not os.path.islink(file):
                shutil.rmtree(file)
            else:
                os.unlink(file)
            os.unlink(info)
            _forget(file)
        except OSError as e:
            errs.append(f"{orig}: {e.strerror or e}")
    return errs


def show():
    """The trash screen: look, restore, delete one item or empty it."""
    title, idx = T("Trash"), 0
    while True:
        items = busy(title, lambda task: contents())
        if not items:
            return message(title, T("The trash is empty.")) if items == [] else None
        w = min(ui.w - 4, 100)
        rows = [
            f"{date:16}  {'<SUB-DIR>' if size is None else human(size):>9}  {fit_mid(orig, w - 35)}"
            for date, size, _, _, orig in items
        ]
        foot = T("Enter Restore   F8 Delete   Shift+F8 Empty trash   F10 Close")
        i, k = choose(title, rows, idx, ("f8", "del", "s-f8"), foot, width=w - 6)
        if i is None:
            return
        idx, item = i, items[i]
        if k == "enter":
            to = item[4]
            while to and os.path.lexists(to):
                to = prompt(T("Restore"), cut(T("{0} exists again").format(fit_mid(to, 40)), 60), to)
                to = to and os.path.join(os.path.dirname(item[4]), os.path.expanduser(to))
            if not to:
                continue
            try:
                restore(item, to)
            except OSError as e:
                error(e.strerror or e, T("Restore"))
            continue
        gone = items if k == "s-f8" else [item]
        text = T("Delete PERMANENTLY ({0}):").format(len(gone))
        text += "\n  " + (T("everything in the trash") if k == "s-f8" else fit_mid(item[4], 54))
        # Emptying takes everything at once, so there "Cancel" is the default.
        if ask(title, text, (T("Delete"), T("Cancel")), True, focus=int(k == "s-f8")) == 0:
            errs = busy(title, lambda task: erase(gone, task))
            if errs:
                error("\n".join(errs[:10]), title)
