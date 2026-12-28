"""USB sticks and other disks: mounting and safe removal.

Reading the list is done with lsblk, the work with udisksctl: the same service the
desktop uses. So no root is needed, and the desktop sees the change too. For a disk that
is not yours to mount, udisks asks for a password; that happens on the normal screen.
"""

import json
import shutil
import subprocess

from .i18n import T
from .widgets import busy

NO_FILES = {None, "", "swap", "LVM2_member", "crypto_LUKS", "linux_raid_member", "zfs_member"}
OUTSIDE = ("/run/media/", "/media/", "/mnt/")  # where removable disks are mounted


def parse(text):
    """lsblk's JSON as [{path, usb, removable, parts: [{path, label, size, type, mounts}]}]."""
    out = []
    for d in json.loads(text).get("blockdevices", []):
        if d.get("type") not in ("disk", "rom"):
            continue
        parts, todo = [], [d]
        while todo:
            p = todo.pop(0)
            todo += p.get("children", [])
            mounts = [m for m in p.get("mountpoints") or [] if m]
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
                "removable": bool(d.get("hotplug") or d.get("rm")) and all(m.startswith(OUTSIDE) for m in mounted),
                "parts": parts,
            }
        )
    return out


def disks():
    if not (shutil.which("lsblk") and shutil.which("udisksctl")):
        return []
    cols = "NAME,PATH,TYPE,FSTYPE,LABEL,SIZE,MOUNTPOINTS,HOTPLUG,RM,TRAN"
    try:  # only with NAME in it the list is a tree: partitions inside their disk
        r = subprocess.run(["lsblk", "-J", "-b", "-o", cols], capture_output=True, text=True, timeout=5)
        return parse(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def _udisks(title, verb, dev, suspend):
    """First without questions; only if a password is needed again on the normal screen."""
    cmd = ["udisksctl", verb, "-b", dev]
    r = busy(title, lambda task: subprocess.run([*cmd, "--no-user-interaction"], capture_output=True, text=True))
    if r is None:
        raise OSError(T("stopped"))
    if r.returncode and "NotAuthorized" in r.stderr:
        if suspend(lambda: subprocess.run(cmd)).returncode == 0:
            return
        raise OSError(T("no permission"))
    if r.returncode:
        raise OSError(r.stderr.strip().split("\n")[-1][-200:])


def mount(dev, suspend):
    """Mount and return the folder where the files are."""
    _udisks(T("Mount"), "mount", dev, suspend)
    for d in disks():
        for p in d["parts"]:
            if p["path"] == dev and p["mounts"]:
                return p["mounts"][0]
    raise OSError(T("The disk could not be mounted."))


def remove(disk, suspend):
    """Unmount everything on a disk, which also writes what is still in memory, and switch it off."""
    for p in disk["parts"]:
        for _ in p["mounts"]:
            _udisks(T("Safely remove"), "unmount", p["path"], suspend)
    if disk["usb"]:
        try:
            _udisks(T("Safely remove"), "power-off", disk["path"], suspend)
        except OSError:
            pass  # not every device can be switched off; without mounts it is safe as well
