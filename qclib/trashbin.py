"""The trash of the desktop (KDE, GNOME), following the freedesktop specification.

Every disk has its own trash, so that deleting never has to copy anything: the home folder uses
~/.local/share/Trash, other disks a folder .Trash-<user number> at their top. In it, files/ holds what
was deleted and info/ a small text file for each item, with the original place and the date.

Because the format is a shared one, the desktop shows what was deleted here, and the other way round. An
info file looks like this:

  [Trash Info]
  Path=/home/me/some%20file.txt
  DeletionDate=2024-05-31T14:05:00

files/NAME always belongs to info/NAME.trashinfo.

The first half, trash(), puts one item in the trash; ops.py uses it for a job. The second half is the
trash screen, with everything from all disks in one list. An item in that list is a tuple:

  (date, size, file, info, original)

date is text, size is None for a folder, file and info are the two paths in the trash, and original is
the path where the item was.
"""

import errno
import os
import re
import shutil
import time
from urllib.parse import quote, unquote_to_bytes

from . import undo
from .i18n import T
from .term import cut, fit_mid, human, ui
from .widgets import ask, busy, choose, error, message, prompt


def _home():
    """Path of the trash in the home folder; XDG_DATA_HOME can put it in another place."""
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")


def _trash_dir(path):
    """The trash for path: (trash folder, top folder of its disk). The top is None for the home trash.

    Makes the folder if it is not there yet. The top is needed because a trash on another disk stores
    paths relative to the top of that disk: they stay right when it is mounted somewhere else.
    """
    home = _home()
    os.makedirs(home, 0o700, exist_ok=True)
    # st_dev is the number of the file system. lstat: a link is itself put in the trash, so its own disk
    # counts and not the disk of what it points to.
    dev = os.lstat(path).st_dev
    if dev == os.stat(home).st_dev:
        return home, None
    top = os.path.dirname(os.path.abspath(path))
    # Go up until the place where this disk is mounted.
    while not os.path.ismount(top):
        top = os.path.dirname(top)
    t = os.path.join(top, f".Trash-{os.getuid()}")
    os.makedirs(t, 0o700, exist_ok=True)
    # On a disk that others can write to, someone could have made this folder in advance, or a link in
    # its place, and so get hold of what is deleted.
    if os.path.islink(t) or os.stat(t).st_uid != os.getuid():
        raise OSError(T("unsafe trash folder {0}").format(t))
    return t, top


def trash(path):
    """Move to the (KDE/GNOME) trash following the freedesktop specification.

    Returns (new place, info file, original path): exactly the form that undo.py needs to take it back.
    The original path is the real one, so if a folder above the file is a link it differs from path.
    Raises OSError if it cannot be done; then the file is still in its old place.
    """
    # Without links in the folders above it, but the file itself may be a link: that is what goes. A link
    # in between could lead to another disk, and then the search for the top of that disk would go wrong.
    path = os.path.abspath(path)
    path = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    t, top = _trash_dir(path)
    os.makedirs(t + "/files", 0o700, exist_ok=True)
    os.makedirs(t + "/info", 0o700, exist_ok=True)
    # Find a free name: "name", then "name.2", "name.3" and so on.
    base, n = os.path.basename(path), 1
    while True:
        num = "" if n == 1 else f".{n}"
        # A name can have 255 bytes, and the info file adds ".trashinfo" to it (10 bytes). A longer one is
        # shortened; the real name is in the info file. "ignore" drops half a character at the end.
        room = 245 - len(num)
        long = os.fsencode(base)
        name = (base if len(long) <= room else long[:room].decode("utf-8", "ignore")) + num
        info, dst = f"{t}/info/{name}.trashinfo", f"{t}/files/{name}"
        n += 1
        # Something with that name is in the trash already; do not overwrite it.
        if os.path.lexists(dst):
            continue
        try:
            # O_EXCL fails if the file exists. So making the info file also claims the name in one step,
            # even if the desktop is putting something in the trash at the same moment.
            fd = os.open(info, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            continue
    try:
        with os.fdopen(fd, "wb") as f:
            # Relative to the top of the disk, or the full path for the home trash. quote() writes
            # special characters as %XX, working with bytes, so any file name can be stored.
            p = os.path.relpath(path, top) if top else path
            f.write(
                f"[Trash Info]\nPath={quote(os.fsencode(p))}\n"
                f"DeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n".encode()
            )
        # The info file is there first: a file in the trash without one could not be restored.
        os.rename(path, dst)
    except OSError:
        # Not moved, so give the name back.
        os.unlink(info)
        raise
    return dst, info, path


# ---------------------------------------------------------------- the trash as a whole


def _all():
    """(trash folder, top of its disk) for every disk; the top is None for the home trash.

    A generator, and only of folders that really exist and are to be trusted.
    """
    found = [(_home(), None)]
    try:
        with open("/proc/self/mounts", "rb") as f:
            for line in f:
                # A line is: device, mount point, type of file system, options and two numbers.
                _, top, typ = line.split()[:3]
                if typ != b"autofs":  # looking inside would mount it
                    # The kernel writes a space, tab, line break and "\" in a mount point as "\" and
                    # three octal digits, such as \040 for a space. Turn those back into the character.
                    top = os.fsdecode(re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), top))
                    found.append((os.path.join(top, f".Trash-{os.getuid()}"), top))
    except OSError:
        pass
    # Folders that were already given, by disk and inode number: these are the same for the same folder,
    # whatever path leads to it.
    seen = set()
    for t, top in found:
        try:
            # The user may have made the home trash a link to elsewhere. On other disks a link is not
            # followed here, so what is checked below is the owner of the link itself.
            st = os.stat(t, follow_symlinks=top is None)
        except OSError:
            continue
        # Another user's folder is not ours to trust, and a disk can be mounted in several places.
        if os.path.isdir(t) and st.st_uid == os.getuid() and (st.st_dev, st.st_ino) not in seen:
            seen.add((st.st_dev, st.st_ino))
            yield t, top


def contents():
    """Everything in the trash as (date, size, file, info, original), newest first.

    What is not complete or not to be trusted is left out: files without info, info without a file, info
    without a path, and on other disks a path that leads outside that disk.
    """
    out = []
    for t, top in _all():
        try:
            names = os.listdir(t + "/info")
        except OSError:
            continue
        for n in names:
            # ".trashinfo" has 10 characters; the next line checks that the name really ends with it.
            file, info = f"{t}/files/{n[:-10]}", f"{t}/info/{n}"
            if not n.endswith(".trashinfo") or not os.path.lexists(file):
                continue
            try:
                with open(info, "rb") as f:
                    # At most 64 KiB: a real one is much smaller, and the disk may come from someone
                    # else.
                    text = f.read(1 << 16)
                # Not counted for a folder: that would mean going through all of it.
                size = None if os.path.isdir(file) and not os.path.islink(file) else os.lstat(file).st_size
            except OSError:
                continue
            # re.M lets ^ and $ match at every line. Of the date the day (10 characters) and the hours
            # and minutes (5) are kept.
            path = re.search(rb"^Path=(.+)$", text, re.M)
            date = re.search(rb"^DeletionDate=([\d-]{10})T([\d:]{5})", text, re.M)
            if not path:
                continue
            # unquote_to_bytes is the reverse of quote() in trash(). A relative path is joined to the
            # top of the disk; normpath takes out any "..", so that the next check cannot be fooled by
            # it.
            orig = os.path.normpath(os.path.join(top or "/", os.fsdecode(unquote_to_bytes(path[1].strip()))))
            # A disk from someone else must not be able to put files outside that disk.
            if top and not orig.startswith(top.rstrip("/") + "/"):
                continue
            out.append((b" ".join(date.groups()).decode() if date else "", size, file, info, orig))
    # The date is written as year, month, day, time, so sorting it as text gives the right order.
    return sorted(out, key=lambda i: i[0], reverse=True)


def restore(item, to):
    """Put an item from contents() back, as path to. OSError if there is something already."""
    _, _, file, info, _ = item
    if os.path.lexists(to):
        raise OSError(T("{0} exists again").format(to))
    os.makedirs(os.path.dirname(to), exist_ok=True)
    try:
        os.rename(file, to)
    except OSError as e:
        # EXDEV: the place is on another disk; then it has to be copied.
        if e.errno != errno.EXDEV:
            raise
        shutil.move(file, to)
    os.unlink(info)
    # Ctrl+Z must not try to restore it a second time.
    undo.forget(file)


def erase(items, task=None):
    """Delete for good. The info goes last: what could not be deleted stays in the list.

    items as from contents(). task is that of busy(): it shows the name, and stops the work after Esc.
    Returns a list of error texts, empty if all went well: one item that fails does not stop the rest.
    """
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
            undo.forget(file)
        except OSError as e:
            errs.append(f"{orig}: {e.strerror or e}")
    return errs


def show():
    """The trash screen: look, restore, delete one item or empty it.

    It reads everything again after each action, as the desktop can change the trash too.
    """
    title, idx = T("Trash"), 0
    while True:
        # In the background with a window: a slow or sleeping disk may take a while. The result is None
        # if that failed (busy() has shown the error then), and an empty list if there is nothing.
        items = busy(title, lambda task: contents())
        if not items:
            return message(title, T("The trash is empty.")) if items == [] else None
        # Rows of 16 columns for the date, 9 for the size, and what is left for the path. The 35 is
        # those two, the spaces in between and the edge of the window.
        w = min(ui.w - 4, 100)
        rows = [
            f"{date:16}  {'<SUB-DIR>' if size is None else human(size):>9}  {fit_mid(orig, w - 35)}"
            for date, size, _, _, orig in items
        ]
        foot = T("Enter Restore   F8 Delete   Shift+F8 Empty trash   F10 Close")
        # i is the chosen row (None = close), k the key: Enter, or one of the extra keys given here.
        i, k = choose(title, rows, idx, ("f8", "del", "s-f8"), foot, width=w - 6)
        if i is None:
            return
        idx, item = i, items[i]
        if k == "enter":
            to = item[4]
            # As long as the place is taken, ask for another name. Empty or Esc ends the loop.
            while to and os.path.lexists(to):
                to = prompt(T("Restore"), cut(T("{0} exists again").format(fit_mid(to, 40)), 60), to)
                # A name without a folder goes in the original folder; join leaves a full path as it is.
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
