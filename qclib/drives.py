"""USB sticks and other disks: mounting and safe removal.

Reading the list is done with lsblk, the work with udisksctl: the same service the desktop uses. So no
root is needed, and the desktop sees the change too. For a disk that is not yours to mount, udisks asks
for a password; that happens on the normal screen.

app.py uses this for the drives window: disks() for the list, mount() when a disk is chosen, and
remove() to take it out safely. If one of the two programs is missing the list is empty, and nothing is
offered.

A disk is a dictionary:

  path       device of the whole disk, such as /dev/sdb
  usb        connected with USB
  removable  may be offered for safe removal
  parts      list of what can hold files on it, each with path (/dev/sdb1), label, size in bytes, type of file
             system, and mounts, a list of folders where it is mounted now
"""

import json
import shutil
import subprocess

from .i18n import T
from .widgets import busy

# Types that hold no files you can look at: nothing recognised, swap, and building blocks of something
# else (LVM, encryption, RAID, ZFS). What is made from these is a device of its own.
NO_FILES = {None, "", "swap", "LVM2_member", "crypto_LUKS", "linux_raid_member", "zfs_member"}
# Used below to tell a removable disk from one that the system itself needs.
OUTSIDE = ("/run/media/", "/media/", "/mnt/")  # where removable disks are mounted


def parse(text):
    """lsblk's JSON as [{path, usb, removable, parts: [{path, label, size, type, mounts}]}].

    Apart from disks(), so that it can be tried with fixed text. Raises ValueError if the text is not
    JSON.
    """
    out = []
    for d in json.loads(text).get("blockdevices", []):
        # "rom" is a CD or DVD drive. Others, such as loop devices, are not real disks.
        if d.get("type") not in ("disk", "rom"):
            continue
        # Go through the disk and everything in it. That can be several levels deep: a partition with
        # encryption, and in that the real file system. The disk itself counts too, as a stick does not
        # need to have partitions.
        parts, todo = [], [d]
        while todo:
            p = todo.pop(0)
            todo += p.get("children", [])
            # Leave out the null that lsblk can give for something that is not mounted.
            mounts = [m for m in p.get("mountpoints") or [] if m]
            # A mounted one always counts, whatever its type: it has to be unmounted before removal.
            if p.get("fstype") not in NO_FILES or mounts:
                parts.append(
                    {
                        "path": p["path"],
                        "label": p.get("label") or "",
                        "size": int(p.get("size") or 0),
                        "type": p.get("fstype") or "",
                        "mounts": mounts,
                    }
                )
        mounted = [m for p in parts for m in p["mounts"]]
        out.append(
            {
                "path": d["path"],
                "usb": d.get("tran") == "usb",
                # A disk the system itself runs from is never offered, not even on USB.
                # hotplug: can be connected while the computer is on; rm: the medium can be taken out.
                "removable": bool(d.get("hotplug") or d.get("rm")) and all(m.startswith(OUTSIDE) for m in mounted),
                "parts": parts,
            }
        )
    return out


def disks():
    """All disks, as from parse(). An empty list if that is not possible."""
    if not (shutil.which("lsblk") and shutil.which("udisksctl")):
        return []
    cols = "NAME,PATH,TYPE,FSTYPE,LABEL,SIZE,MOUNTPOINTS,HOTPLUG,RM,TRAN"
    try:  # only with NAME in it the list is a tree: partitions inside their disk
        # -J = JSON, -b = sizes in bytes, -o = which columns. The time limit keeps a disk that does not
        # answer from holding up the program for long.
        r = subprocess.run(["lsblk", "-J", "-b", "-o", cols], capture_output=True, text=True, timeout=5)
        return parse(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def _udisks(title, verb, dev, suspend):
    """First without questions; only if a password is needed again on the normal screen.

    title is for the window, verb the command for udisksctl (mount, unmount or power-off), dev the
    device. suspend(fn) runs fn on the normal terminal and gives its result; it comes from app.py.
    Raises OSError with the reason if it did not work.
    """
    cmd = ["udisksctl", verb, "-b", dev]
    # In a window, because unmounting can take long: everything still in memory is written first.
    r = busy(title, lambda task: subprocess.run([*cmd, "--no-user-interaction"], capture_output=True, text=True))
    # None: udisksctl could not be started; busy() has already shown why. Not after Esc: the work above
    # never looks at its task, so it can't be stopped halfway and always goes on to the end.
    if r is None:
        raise OSError(T("stopped"))
    # This is in the error text if a password would be needed. Now without --no-user-interaction, so
    # that udisksctl can ask for it in the terminal.
    if r.returncode and "NotAuthorized" in r.stderr:
        if suspend(lambda: subprocess.run(cmd)).returncode == 0:
            return
        raise OSError(T("no permission"))
    if r.returncode:
        # Only the last line, and at most 200 characters of it, to fit in the dialog.
        raise OSError(r.stderr.strip().split("\n")[-1][-200:])


def mount(dev, suspend):
    """Mount and return the folder where the files are.

    dev is the path of a part. The folder is chosen by udisks. It is looked up in a new list, rather
    than taken from the text that udisksctl prints.
    """
    _udisks(T("Mount"), "mount", dev, suspend)
    for d in disks():
        for p in d["parts"]:
            if p["path"] == dev and p["mounts"]:
                return p["mounts"][0]
    raise OSError(T("The disk could not be mounted."))


def remove(disk, suspend):
    """Unmount everything on a disk, which also writes what is still in memory; switch it off if it is USB.

    disk is one from disks(). OSError if something cannot be unmounted, for example because it is still
    in use; then the disk must stay connected.
    """
    for p in disk["parts"]:
        # Once for each folder: the same part can be mounted in more than one place.
        for _ in p["mounts"]:
            _udisks(T("Safely remove"), "unmount", p["path"], suspend)
    if disk["usb"]:
        try:
            _udisks(T("Safely remove"), "power-off", disk["path"], suspend)
        except OSError:
            pass  # not every device can be switched off; without mounts it is safe as well
