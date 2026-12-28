"""Tests of QuickCommander. Run them with: python3 -m unittest discover -s tests

They need no screen: jobs, file systems, editor and panels are used directly, without
drawing. Nothing outside a temporary folder is changed. Where a real test would need root,
another computer or a USB stick, a stand-in takes its place: a small script instead of ssh
or sudo, or the output of lsblk as text.
"""

import errno
import itertools
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import zipfile
from unittest import mock

# Test the code next to this folder, not a version that is installed.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from qclib import i18n, ops, term, tools, trashbin, undo, vfs, viewer, widgets  # noqa: E402
from qclib.editor import Editor, write_file  # noqa: E402
from qclib.panel import Panel, Tab, natural  # noqa: E402
from qclib.vfs import LOCAL  # noqa: E402


class Base(unittest.TestCase):
    """Shared by most tests: a temporary folder, and short names for working in it."""

    def setUp(self):
        """Make a folder for this test, removed afterwards even if the test fails.

        XDG_DATA_HOME puts the trash inside it, so that a test never touches the real trash. The
        folder is a real path: otherwise a link such as /tmp would make comparing paths fail.
        """
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="qc-t-"))
        self.addCleanup(shutil.rmtree, self.t, True)
        os.environ["XDG_DATA_HOME"] = self.p("data")
        undo.STACK.clear()

    def p(self, *a):
        """Full path of something in the temporary folder."""
        return os.path.join(self.t, *a)

    def w(self, name, data="x", mt=None):
        """Write a file (and the folders above it), with a chosen modification time if given. Returns its path."""
        p = self.p(name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())
        if mt:
            os.utime(p, (mt, mt))
        return p

    def r(self, *name):
        """Contents of a file in the temporary folder, as bytes."""
        with open(self.p(*name), "rb") as f:
            return f.read()

    def job(self, *a, answers=(), **k):
        """Run a job to its end, and give the answers to its questions one by one.

        answers: what the user would choose, in order; when they run out, the job is aborted, so a
        test never hangs. The questions that were asked are in self.asked afterwards. Two things
        hold for every job, so they are checked here: no unexpected error, and no temporary
        files (.qc-…) left behind.
        """
        j = ops.Job(*a, **k)
        j.start()
        ans, asked = list(answers), []
        while not j.finished:
            if j.question:
                q = j.question
                asked.append(q)
                j.reply(ans.pop(0) if ans else "abort")
            time.sleep(0.002)
        self.assertIsNone(j.error)
        self.asked = asked
        left = [f for d, _, fs in os.walk(self.t) for f in fs if f.startswith(".qc-")]
        self.assertEqual(left, [], "temporary files left behind")
        return j

    def undo(self, **k):
        """Press Ctrl+Z; returns how many files went back. What failed is on the stack again and doesn't count."""
        batch = undo.STACK.pop()
        self.job("undo", LOCAL, [], LOCAL, pairs=batch, **k)
        return len(batch) - (len(undo.STACK[-1]) if undo.STACK else 0)


class Copy(Base):
    """Copying, moving, deleting, undoing, the trash, and what is built on them."""

    def test_tree(self):
        """A folder with a large file, a subfolder and a link: contents, mode, time and link stay the
        same, and the counters add up.
        """
        big = os.urandom(9 << 20)
        self.w("a/x", big, 1e9)
        self.w("a/s/y", "y")
        os.symlink("x", self.p("a/l"))
        os.chmod(self.p("a/x"), 0o751)
        os.mkdir(self.p("b"))
        j = self.job("copy", LOCAL, [self.p("a")], LOCAL, self.p("b"))
        self.assertEqual(self.r("b/a/x"), big)
        self.assertEqual(self.r("b/a/s/y"), b"y")
        self.assertEqual(os.readlink(self.p("b/a/l")), "x")
        st = os.stat(self.p("b/a/x"))
        self.assertEqual((stat.S_IMODE(st.st_mode), st.st_mtime), (0o751, 1e9))
        self.assertEqual((j.fdone, j.done), (j.files, j.total))

    def test_conflicts(self):
        """The answers to "File already exists", one after the other on the same two files.

        Skip, abort, another name, append, only newer and overwrite; then skip and overwrite for a move.
        The answers "All" and "Skip all" are not tried here.
        """
        self.w("a/f", "new", 2e9)
        self.w("b/f", "old", 1e9)
        # Copy or move a/f over b/f with these answers.
        go = lambda *ans, kind="copy": self.job(kind, LOCAL, [self.p("a/f")], LOCAL, self.p("b"), answers=ans)
        go("skip")
        self.assertEqual(self.r("b/f"), b"old")
        go("abort")
        self.assertEqual(self.r("b/f"), b"old")
        go(("rename", "g"))
        self.assertEqual(self.r("b/g"), b"new")
        go("append")
        self.assertEqual(self.r("b/f"), b"oldnew")
        os.utime(self.p("b/f"), (3e9, 3e9))
        go("newer_all")
        self.assertEqual(self.r("b/f"), b"oldnew")
        go("over")
        self.assertEqual(self.r("b/f"), b"new")
        go("skip", kind="move")
        self.assertTrue(os.path.exists(self.p("a/f")))
        go("over", kind="move")
        self.assertFalse(os.path.exists(self.p("a/f")))

    def test_self_and_into_self(self):
        """Copying a file onto itself, or a folder into itself, must give an error and lose nothing.

        This is the classic way for a file manager to destroy data: opening the target for writing
        empties the source. A link that points to the source is the hidden version of it.
        """
        self.w("a/s/f", "1")
        for kind in ("copy", "move"):
            self.job(kind, LOCAL, [self.p("a/s/f")], LOCAL, self.p("a/s"), answers=["skip"])
            self.assertEqual(self.asked[0][0], "error")
            self.job(kind, LOCAL, [self.p("a")], LOCAL, self.p("a/s"), answers=["skip"])
            self.assertEqual(self.asked[0][0], "error")
            self.job(kind, LOCAL, [self.p("a")], LOCAL, self.t, answers=["skip", "skip"])
            self.assertEqual(self.r("a/s/f"), b"1")
        os.symlink("f", self.p("a/s/l"))  # copy over a link's own target
        self.job("copy", LOCAL, [self.p("a/s/f")], LOCAL, self.p("a/s/l"), into=False, answers=["over", "skip"])
        self.assertEqual(self.r("a/s/f"), b"1")

    def test_two_names_of_one_file(self):
        """A symbolic or hard link and its own target: whatever the user answers, the contents stay.

        Appending would read what it has just written, for ever. Overwriting would leave a link to
        itself. And renaming one hard link to the other does nothing, but claims that it did.
        """
        f = self.w("b/f", "data")
        os.mkdir(self.p("a"))
        for link, kind, answer in itertools.product((os.symlink, os.link), ("copy", "move"), ("over", "append")):
            link(f, self.p("a/f"))
            self.job(kind, LOCAL, [self.p("a/f")], LOCAL, self.p("b"), answers=[answer, "skip"])
            self.assertEqual(self.asked[-1][0], "error")
            self.assertFalse(os.path.islink(f))
            self.assertEqual((self.r("b/f"), self.r("a/f"), undo.STACK), (b"data", b"data", []))
            os.unlink(self.p("a/f"))
        # Two links to the same file, on the other hand, can replace each other. Appending can't.
        os.symlink(f, self.p("a/l"))
        os.symlink(f, self.p("b/l"))
        self.job("copy", LOCAL, [self.p("a/l")], LOCAL, self.p("b"), answers=["append", "over"])
        self.assertEqual([q[0] for q in self.asked], ["exists", "error"])
        self.job("copy", LOCAL, [self.p("a/l")], LOCAL, self.p("b"), answers=["over"])
        self.assertEqual((self.r("b/f"), os.readlink(self.p("b/l"))), (b"data", f))

    def test_move_case_twins(self):
        """Moving h onto H, when both are names of one file: refused, as the rename would do nothing."""
        f = self.w("h", "data")
        os.link(f, self.p("H"))
        self.job("move", LOCAL, [f], LOCAL, self.p("H"), into=False, answers=["skip"])
        self.assertEqual((self.asked[0][0], sorted(os.listdir(self.t)), undo.STACK), ("error", ["H", "h"], []))

    def test_trash_names(self):
        """A name of 254 bytes, and a file reached through a linked folder.

        255 is the maximum, so there is no room for the ".trashinfo" that the info file gets behind it.
        Moving nothing at all to the trash must not be an error either.
        """
        name = "é" * 127
        self.w("real/" + name, "1")
        os.symlink("real", self.p("link"))
        self.job("trash", LOCAL, [self.p("link", name)])
        self.assertIsNone(self.job("trash", LOCAL, []).error)
        self.assertEqual(os.listdir(self.p("real")), [])
        self.assertEqual((self.undo(), self.r("real", name)), (1, b"1"))

    def test_move_merge_partial(self):
        """Moving into an existing folder merges; what is skipped stays at the source, so the source
        folder stays too.
        """
        self.w("a/d/1", "n1")
        self.w("a/d/2", "n2")
        self.w("b/d/1", "o1")
        self.job("move", LOCAL, [self.p("a/d")], LOCAL, self.p("b"), answers=["skip"])
        self.assertEqual((self.r("b/d/1"), self.r("b/d/2"), self.r("a/d/1")), (b"o1", b"n2", b"n1"))
        self.assertFalse(os.path.exists(self.p("a/d/2")))

    def test_rename(self):
        """Renaming, also when only a capital changes."""
        self.w("f", "1")
        self.job("move", LOCAL, [self.p("f")], LOCAL, self.p("g"), into=False)
        self.assertEqual(self.r("g"), b"1")
        self.job("move", LOCAL, [self.p("g")], LOCAL, self.p("G"), into=False)
        self.assertEqual(self.r("G"), b"1")

    def test_errors(self):
        """A named pipe would block for ever and an unreadable file fails: both are asked about. /proc
        files say size 0 but have contents.
        """
        os.mkfifo(self.p("ff"))
        os.mkdir(self.p("b"))
        self.w("locked/f")
        os.chmod(self.p("locked/f"), 0)
        self.job("copy", LOCAL, [self.p("ff"), self.p("locked")], LOCAL, self.p("b"), answers=["skip"] * 3)
        self.assertFalse(os.path.exists(self.p("b/ff")))
        self.job("copy", LOCAL, ["/proc/version"], LOCAL, self.p("b"))
        self.assertIn(b"Linux", self.r("b/version"))

    def test_delete_keeps_link_target(self):
        """Deleting a folder removes the links in it, never what they point to."""
        self.w("real/f", "1")
        os.mkdir(self.p("gone"))
        # A link inside the folder that will be deleted, to a folder that must stay.
        os.symlink(self.p("real"), self.p("gone/l"))
        self.job("delete", LOCAL, [self.p("gone")])
        self.assertFalse(os.path.exists(self.p("gone")))
        self.assertEqual(self.r("real/f"), b"1")

    def test_trash_undo(self):
        """Two files with the same name in the trash, with a space and an accent; the info file follows the standard."""
        self.w("a é/f", "1")
        self.w("b/a é", "2")
        self.job("trash", LOCAL, [self.p("a é"), self.p("b/a é")])
        self.assertFalse(os.path.exists(self.p("a é")))
        info = self.r("data/Trash/info/a é.trashinfo").decode()
        self.assertIn("Path=" + self.t + "/a%20%C3%A9\n", info)
        self.assertEqual(self.undo(), 2)
        self.assertEqual((self.r("a é/f"), self.r("b/a é")), (b"1", b"2"))
        self.assertEqual(os.listdir(self.p("data/Trash/info")), [])

    def test_undo_move(self):
        """Taking back a move: on one disk, from another disk, and when the old place is taken again."""
        self.w("a/f", "1")
        self.w("a/map/g", "2")
        self.w("b/x", "x")
        self.job("move", LOCAL, [self.p("a/f"), self.p("a/map")], LOCAL, self.p("b"))
        self.assertEqual(sorted(os.listdir(self.p("b"))), ["f", "map", "x"])
        self.assertEqual(self.undo(), 2)
        self.assertEqual((self.r("a/f"), self.r("a/map/g"), os.listdir(self.p("b"))), (b"1", b"2", ["x"]))
        # To another disk everything is copied; a new folder must still go back as a whole.
        with mock.patch.object(ops.os, "rename", side_effect=OSError(errno.EXDEV, "")):
            self.job("move", LOCAL, [self.p("a/map")], LOCAL, self.p("b"))
        self.assertEqual(undo.STACK, [[(self.p("b/map"), None, self.p("a/map"))]])
        self.assertEqual((self.undo(), self.r("a/map/g")), (1, b"2"))
        # Something new in the old place is not overwritten, and can be tried again.
        self.job("move", LOCAL, [self.p("a/f")], LOCAL, self.p("b"))
        self.w("a/f", "new")
        self.assertEqual(self.undo(answers=["skip"]), 0)
        self.assertEqual((self.r("a/f"), self.r("b/f"), len(undo.STACK)), (b"new", b"1", 1))

    def test_undo_swap(self):
        """After a multi-rename that swaps two names: neither can go back directly, as the other is in the way."""
        self.w("a", "was b")
        self.w("b", "was a")
        undo.add([(self.p("b"), None, self.p("a")), (self.p("a"), None, self.p("b"))])
        self.assertEqual(self.undo(), 2)
        self.assertEqual((self.r("a"), self.r("b"), os.listdir(self.t).__len__()), (b"was a", b"was b", 2))

    def test_queue(self):
        """A second copy waits for the first; moving to the trash does not."""
        self.w("a", "1")
        slow = ops.Job("copy", LOCAL, [self.p("a")], LOCAL, self.p("b"), into=False)
        # Paused before it starts, so the first job is certainly still busy when the second begins.
        slow.paused = True
        second = ops.Job("copy", LOCAL, [self.p("a")], LOCAL, self.p("c"), into=False)
        other = ops.Job("trash", LOCAL, [self.p("a")])
        self.addCleanup(ops.JOBS.clear)
        ops.start(slow, view=False)
        ops.start(second, view=False)
        self.assertTrue(second.waiting and not other.waiting)
        self.assertFalse(os.path.exists(self.p("c")))
        slow.paused = False
        second.join(5)
        self.assertEqual((self.r("b"), self.r("c")), (b"1", b"1"))

    def test_compare_trees(self):
        """Comparing whole folders by contents, on this computer and through a shell, as over SSH.

        The file names are awkward on purpose: a backslash and a line break, a space, and one that
        looks like an option. sha256sum prints the first of these with escapes, which must be undone.
        """
        # Stand-in for sudo: drop "-n --" and run the rest as ourselves.
        fake = self.w("sudo", '#!/bin/sh\nshift 2\nexec "$@"\n')
        os.chmod(fake, 0o755)
        for side in "ab":
            self.w(side + "/same", "1")
            self.w(side + "/sub/odd \\ na\nme", "2")
            self.w(side + "/-n", side)
            os.symlink("same", self.p(side, "link"))
        self.w("a/sub/l")
        self.w("b/r r")
        # "same" and the odd name are equal; the links are not compared by contents.
        want = [("different", "-n"), ("right", "r r"), ("left", "sub/l")]
        with mock.patch.object(vfs.SudoFS, "SUDO", fake):
            for fs in (LOCAL, vfs.SudoFS()):
                left, right = (mock.Mock(fs=f, path=self.p(d)) for f, d in ((LOCAL, "a"), (fs, "b")))
                diff, n, size = tools.differences(left, right, widgets.Task())
                self.assertEqual((sorted(diff), n, size), (sorted(want), 2, 2))

    def test_drives(self):
        """Which disks may be removed: a USB stick, but not one that the system itself runs from."""
        from qclib import drives

        stick = '{"path":"/dev/sdb","type":"disk","fstype":null,"hotplug":true,"tran":"usb","children":[%s]}'
        part = '{"path":"/dev/sdb%d","type":"part","fstype":"vfat","label":"X","size":5,"mountpoints":[%s]}'
        for mounts, want in (("null", True), ('"/run/media/me/X"', True), ('"/boot/efi"', False)):
            d = drives.parse('{"blockdevices":[' + stick % (part % (1, mounts)) + "]}")
            self.assertEqual((d[0]["removable"], len(d[0]["parts"])), (want, 1))

    def test_git_screen(self):
        """The Git screen on a real repository: new, chosen, taken out again before the first commit, and renamed."""
        from qclib import gitview

        g = lambda *a: subprocess.run(
            ["git", "-C", self.t, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True
        )
        g("init", "-q", ".")
        self.w("new", "1\n")
        row = gitview.changes(self.t)[0]
        self.assertEqual(gitview.label(row), "  +  new")
        gitview.toggle(self.t, row)
        self.assertEqual(gitview.label(gitview.changes(self.t)[0]), "√ +  new")
        self.assertIn("+1", gitview.diff(self.t, gitview.changes(self.t)[0]))
        gitview.toggle(self.t, gitview.changes(self.t)[0])  # out again, before the first commit
        self.assertEqual(gitview.changes(self.t)[0][:2], ("?", "?"))
        g("add", "new")
        g("commit", "-qm", "x")
        g("mv", "new", "old")
        row = gitview.changes(self.t)[0]
        self.assertEqual(gitview.label(row), "√ R  new → old")
        gitview.toggle(self.t, row)
        self.assertEqual({gitview.label(r) for r in gitview.changes(self.t)}, {"  -  new", "  +  old"})

    def test_services(self):
        """The list of systemctl: failed services get rank 0, so they come first."""
        from qclib import monitor

        text = '[{"unit":"a.service","active":"failed","sub":"failed"},{"unit":"b.service","active":"active","sub":"running"}]'
        self.assertEqual([u[:3] for u in monitor.parse_units(text, False)], [(0, "a", "failed"), (2, "b", "running")])

    def test_trash_contents(self):
        """The trash screen: list, restore to another place, delete one item, and Ctrl+Z for what is left."""
        for n in ("a é", "map/x", "stay"):
            self.w(n, n)
        self.job("trash", LOCAL, [self.p("a é"), self.p("map"), self.p("stay")])
        here = lambda: {os.path.basename(i[4]): i for i in trashbin.contents() if i[4].startswith(self.t)}
        self.assertEqual(set(here()), {"a é", "map", "stay"})
        self.assertIsNone(here()["map"][1])
        self.w("a é", "other")
        with self.assertRaises(OSError):
            trashbin.restore(here()["a é"], self.p("a é"))
        trashbin.restore(here()["a é"], self.p("again"))
        self.assertEqual((self.r("again"), self.r("a é")), ("a é".encode(), b"other"))
        self.assertEqual(trashbin.erase([here()["map"]], widgets.Task()), [])
        self.assertEqual(set(here()), {"stay"})
        self.assertEqual(self.undo(), 1)  # only what is still there
        self.assertEqual(self.r("stay"), b"stay")

    def test_trash_foreign_disk(self):
        """A path that leads out of its own disk is ignored: a stick from someone else could try to
        overwrite our files.
        """
        t = self.p("disk/.Trash-1")
        self.w("disk/.Trash-1/files/ok")
        self.w("disk/.Trash-1/files/bad")
        self.w("disk/.Trash-1/info/ok.trashinfo", "[Trash Info]\nPath=sub/ok\nDeletionDate=2026-01-02T03:04:05\n")
        self.w("disk/.Trash-1/info/bad.trashinfo", "[Trash Info]\nPath=../../bashrc\n")
        with mock.patch.object(trashbin, "_all", lambda: [(t, self.p("disk"))]):
            self.assertEqual([(i[0], i[4]) for i in trashbin.contents()], [("2026-01-02 03:04", self.p("disk/sub/ok"))])

    def test_verify(self):
        """Checking after a copy counts the files, and a damaged copy is reported and does not replace the old file."""
        self.w("a/x", os.urandom(3 << 20))
        self.w("a/e", "")
        os.symlink("x", self.p("a/l"))
        os.mkdir(self.p("b"))
        j = self.job("copy", LOCAL, [self.p("a")], LOCAL, self.p("b"), verify=True)
        self.assertEqual((j.checked, j.done), (2, j.total))
        # A damaged copy is reported and does not replace the old file.
        self.w("c/x", "old")
        with mock.patch.object(os, "copy_file_range", side_effect=OSError(errno.EXDEV, "")):
            with mock.patch.object(os, "write", lambda fd, v: len(v)):
                j = self.job("copy", LOCAL, [self.p("a/x")], LOCAL, self.p("c"), verify=True, answers=["over", "skip"])
        self.assertEqual((j.checked, j.skipped, self.r("c/x")), (0, 1, b"old"))

    def test_verify_archive(self):
        """The same check for copying into and out of a zip file."""
        self.w("a/x", "new")
        with zipfile.ZipFile(self.p("z.zip"), "w") as z:
            z.writestr("x", "old")
        fs = vfs.ZipFS(self.p("z.zip"), None)
        j = self.job("copy", LOCAL, [self.p("a/x")], fs, "/", verify=True, answers=["over"])
        self.assertEqual((j.checked, zipfile.ZipFile(self.p("z.zip")).read("x")), (1, b"new"))
        os.mkdir(self.p("out"))
        self.assertEqual(self.job("copy", fs, ["/x"], LOCAL, self.p("out"), verify=True).checked, 1)
        with mock.patch.object(type(LOCAL), "open", lambda s, p: open(self.w("bad", "bad"), "rb")):
            j = self.job("copy", fs, ["/x"], LOCAL, self.p("a"), verify=True, answers=["over", "skip"])
        self.assertEqual((j.checked, j.skipped), (0, 1))

    def test_sync_job(self):
        """Synchronizing: one new file, one overwritten, one deleted. Only the deleted one can be undone."""
        self.w("a/d/n", "1")
        self.w("a/f", "new")
        self.w("b/f", "old")
        self.w("b/gone", "w")
        self.job(
            "sync",
            LOCAL,
            [],
            LOCAL,
            pairs=[(self.p("a/d/n"), self.p("b/d/n")), (self.p("a/f"), self.p("b/f")), (None, self.p("b/gone"))],
        )
        self.assertEqual((self.r("b/d/n"), self.r("b/f")), (b"1", b"new"))
        self.assertFalse(os.path.exists(self.p("b/gone")))
        self.assertEqual(self.undo(), 1)


class Archives(Base):
    """Archives, disk images and other computers as folders."""

    def zip(self):
        """Make and open a zip file, with one name that tries to escape from the folder (../../evil)."""
        with zipfile.ZipFile(self.p("z.zip"), "w") as z:
            z.writestr("d/a.txt", "a")
            z.writestr("../../evil", "k")
            z.writestr("top", "t")
        return vfs.open_archive(LOCAL, self.p("z.zip"), (LOCAL, self.t, "z.zip"))

    def test_zip(self):
        """Copy out, move in, overwrite and delete. The bad name lands inside the destination, and
        stays unchanged in the zip.
        """
        z = self.zip()
        self.assertEqual({e.name for e in z.list("/")}, {"d", "evil", "top"})
        os.mkdir(self.p("out"))
        self.job("copy", z, ["/d", "/evil"], LOCAL, self.p("out"))
        self.assertEqual((self.r("out/d/a.txt"), self.r("out/evil")), (b"a", b"k"))
        self.w("n/x", "new")
        self.w("top", "replaced")
        self.job("move", LOCAL, [self.p("n"), self.p("top")], z, "/", answers=["over"])
        self.assertFalse(os.path.exists(self.p("n")))
        self.assertEqual(z.open("/n/x").read(), b"new")
        self.job("delete", z, ["/d"])
        with zipfile.ZipFile(self.p("z.zip")) as q:
            self.assertIsNone(q.testzip())
            self.assertEqual(q.read("top"), b"replaced")
            self.assertEqual(sorted(q.namelist()), ["../../evil", "n/", "n/x", "top"])

    def test_zip_abort_keeps_all(self):
        """After aborting, the zip file is byte for byte the same and the source is still there."""
        z = self.zip()
        before = self.r("z.zip")
        self.w("n1")
        self.w("top")
        self.job("move", LOCAL, [self.p("n1"), self.p("top")], z, "/", answers=["abort"])
        self.assertEqual(self.r("z.zip"), before)
        self.assertTrue(os.path.exists(self.p("n1")))

    def test_zip_overwrite_fails(self):
        """If the new file can't be read to its end and the user skips it, the old one is still in the zip."""
        z = self.zip()
        self.w("n1", "1")
        self.w("top", "new")
        read = ops._Reader.read

        def fail(r, n=-1):
            """Fails for the file "top" only, at its end: all its contents have been read by then."""
            b = read(r, n)
            if b == b"" and r.job.cur.endswith("top"):
                raise OSError(errno.EIO, "I/O error")
            return b

        with mock.patch.object(ops._Reader, "read", fail):
            self.job("copy", LOCAL, [self.p("top"), self.p("n1")], z, "/", answers=["over", "skip"])
        with zipfile.ZipFile(self.p("z.zip")) as q:
            self.assertIsNone(q.testzip())
            self.assertEqual((q.read("top"), q.read("n1"), len(q.namelist())), (b"t", b"1", 4))

    def test_zip_through_link(self):
        """Changing a zip through a link changes the real zip and leaves the link."""
        self.zip()
        os.symlink("z.zip", self.p("l.zip"))
        z = vfs.open_archive(LOCAL, self.p("l.zip"), None)
        self.job("delete", z, ["/top"])
        self.assertTrue(os.path.islink(self.p("l.zip")))
        with zipfile.ZipFile(self.p("z.zip")) as q:
            self.assertNotIn("top", q.namelist())

    def test_tar_links(self):
        """A hard link has the size and contents of its target; a link to nothing is an ordinary error."""
        os.mkdir(self.p("s"))
        self.w("s/f", "12345")
        os.link(self.p("s/f"), self.p("s/h"))
        os.symlink("f", self.p("s/l"))
        os.symlink("gone", self.p("s/x"))
        os.symlink("l", self.p("s/a"))  # a link to a link, and a circle
        os.symlink("c", self.p("s/c"))
        with tarfile.open(self.p("t.tar"), "w") as t:
            t.add(self.p("s"), "s")
        fs = vfs.open_archive(LOCAL, self.p("t.tar"), None)
        for n in "fhla":
            with fs.open("/s/" + n) as f:
                self.assertEqual((fs.stat("/s/" + n).size, f.read()), (5, b"12345"))
        self.assertTrue(fs.stat("/s/x").broken and fs.stat("/s/c").broken)
        with self.assertRaises(OSError):
            fs.open("/s/x")

    def test_zip_links(self):
        """Links in a zip are links, and stay so when they are copied out; reading one gives its target."""
        with zipfile.ZipFile(self.p("l.zip"), "w") as z:
            z.writestr("d/f", "12345")
            for name, target in (("a", "l"), ("l", "d/f"), ("dir", "d"), ("x", "gone")):
                i = zipfile.ZipInfo(name)
                i.external_attr = (stat.S_IFLNK | 0o777) << 16
                z.writestr(i, target)
        fs = vfs.open_archive(LOCAL, self.p("l.zip"), None)
        for n in "al":
            with fs.open("/" + n) as f:
                self.assertEqual((fs.stat("/" + n).size, f.read()), (5, b"12345"))
        self.assertTrue(fs.stat("/x").broken)
        for n in ("/x", "/dir"):
            with self.assertRaises(OSError):
                fs.open(n)
        self.job("copy", fs, ["/a", "/x"], LOCAL, self.t)
        self.assertEqual((os.readlink(self.p("a")), os.readlink(self.p("x"))), ("l", "gone"))

    def test_zip_far_date(self):
        """A zip stores no years after 2107; such a file gets the last date that fits."""
        with zipfile.ZipFile(self.p("e.zip"), "w"):
            pass
        fs = vfs.open_archive(LOCAL, self.p("e.zip"), None)
        for mt in (5e9, 1e18):
            self.assertEqual(fs._info("/f", mt, 0o644).date_time[0], 2107)

    def test_tar_and_7z(self):
        """Read tar and, if 7z is installed, 7z files."""
        self.w("s/d/f", "content")
        with tarfile.open(self.p("t.tgz"), "w:gz") as t:
            t.add(self.p("s"), "s")
        files = ["t.tgz"]
        if shutil.which("7z"):
            subprocess.run(["7z", "a", self.p("t.7z"), "s"], cwd=self.t, stdout=subprocess.DEVNULL, check=True)
            files.append("t.7z")
        for n in files:
            fs = vfs.open_archive(LOCAL, self.p(n), None)
            with fs.open("/s/d/f") as f:
                self.assertEqual(f.read(), b"content")
            self.job("copy", fs, ["/s"], LOCAL, self.p("out-" + n), answers=["abort"], into=False)
            self.assertEqual(self.r("out-" + n, "d/f"), b"content")

    def test_broken(self):
        """Damaged archives give a normal error, not a crash."""
        for n in ("x.zip", "x.tar", "x.d64", "x.7z"):
            self.w(n, "garbage")
            with self.assertRaises(OSError):
                vfs.open_archive(LOCAL, self.p(n), None)

    def test_damaged_inside(self):
        """Damage that only shows while unpacking is a normal error too; each compression has its own kind.

        Not gz: that only has a checksum at its very end, which reading one file does not reach.
        The last line is about something else: a file that is just called "zip" is not an archive.
        """
        with zipfile.ZipFile(self.p("a.zip"), "w") as z:
            z.writestr("f", b"hello hello")
        self.w("a.zip", self.r("a.zip").replace(b"hello hello", b"hellO hello"))
        with self.assertRaises(OSError):
            vfs.materialize(vfs.open_archive(LOCAL, self.p("a.zip"), None), "/f")
        for kind in ("xz", "bz2"):
            self.w("big", os.urandom(300000))
            with tarfile.open(self.p("t.tar." + kind), "w:" + kind) as t:
                t.add(self.p("big"), "big")
                t.add(self.p("big"), "big2")
            data = bytearray(self.r("t.tar." + kind))
            data[len(data) // 2] ^= 255
            self.w("t.tar." + kind, bytes(data))
            with self.assertRaises(OSError):
                vfs.materialize(vfs.open_archive(LOCAL, self.p("t.tar." + kind), None), "/big2")
        self.assertIsNone(vfs.archive_kind("zip"))

    def test_d64(self):
        """Build a small Commodore 1541 disk image by hand and read it.

        off() calculates where a sector is: outer tracks hold more sectors than inner ones, 21,
        19, 18 and 17. The directory is on track 18. The file has two sectors; the first two bytes
        of each point to the next one. In the last sector they are 0 and the position of the last byte
        in use: 4 there means bytes 2, 3 and 4.
        """
        img = bytearray(174848)
        off = lambda t, s: (
            (sum(21 if i < 18 else 19 if i < 25 else 18 if i < 31 else 17 for i in range(1, t)) + s) * 256
        )
        o = off(18, 1)
        img[o : o + 2] = b"\0\xff"
        img[o + 2 : o + 21] = bytes([0x82, 1, 0]) + b"HELLO".ljust(16, b"\xa0")
        img[off(1, 0) : off(1, 0) + 256] = bytes([1, 5]) + b"A" * 254
        img[off(1, 5) : off(1, 5) + 5] = bytes([0, 4]) + b"BCD"
        fs = vfs.open_archive(LOCAL, self.w("x.d64", bytes(img)), None)
        self.assertEqual([(e.name, e.size) for e in fs.list("/")], [("hello.prg", 257)])
        self.assertEqual(fs.open("/hello.prg").read(), b"A" * 254 + b"BCD")

    def test_ssh(self):
        """Everything over SSH, with a script in place of ssh that runs the command here.

        The names have a quote, a space and a dollar sign, which would go wrong if a name reached
        the shell without quoting. A host name that looks like an option is refused, because
        ssh -oProxyCommand=… would run a program.
        """
        # Stand-in for ssh: skip the options up to --, and the host, and run the command here.
        fake = self.w("ssh", '#!/bin/sh\nwhile [ "$1" != -- ]; do shift; done\nshift 2\nexec sh -c "$1"\n')
        os.chmod(fake, 0o755)
        old, vfs.SshFS.SSH = vfs.SshFS.SSH, fake
        try:
            fs = vfs.SshFS("test", None)
            fs.connect()
            data = os.urandom(700000)
            self.w("src/it's $x", data, 1e9)
            os.mkdir(self.p("far away"))
            self.job("copy", LOCAL, [self.p("src")], fs, self.p("far away"))
            self.assertEqual(self.r("far away/src/it's $x"), data)
            e = fs.list(self.p("far away/src"))[0]
            self.assertEqual((e.name, e.size, e.mtime), ("it's $x", 700000, 1e9))
            self.assertIsNone(fs.stat(self.p("none")))
            self.job("move", fs, [self.p("far away/src")], LOCAL, self.p("data2"), into=False)
            self.assertEqual(self.r("data2/it's $x"), data)
            self.assertEqual(os.listdir(self.p("far away")), [])
            self.w("target", "old")  # a short read must not touch the target
            import io

            with self.assertRaises(OSError):
                fs.put(self.p("target"), io.BytesIO(b"half"), 99, 0, 0o644)
            self.assertEqual(self.r("target"), b"old")
            # A pipe is recognised and never read; a missing folder is an error, not an empty tree.
            os.mkfifo(self.p("pipe"))
            self.assertTrue(stat.S_ISFIFO(fs.stat(self.p("pipe")).mode))
            with self.assertRaises(OSError):
                fs.open(self.p("pipe"))
            with self.assertRaises(OSError):
                fs.tree(self.p("none"), lambda t: None)
            self.assertEqual(fs.tree(self.p("data2"), lambda t: None), {"it's $x": ("f", 700000)})
            # Replacing fails, as the destination is a folder: no temporary file stays behind.
            os.mkdir(self.p("folder"))
            with self.assertRaises(OSError):
                fs.put(self.p("folder"), io.BytesIO(b"x"), 1, 0, 0o644)
            self.assertFalse(os.path.exists(self.p("folder.qc-part")))
            with self.assertRaises(OSError):
                vfs.SshFS("-oProxyCommand=x", None)
        finally:
            vfs.SshFS.SSH = old


class Rest(Base):
    """Keyboard, texts, editor, viewer, renaming and panels."""

    def test_keys(self):
        """Bytes from the terminal to names of keys, from several kinds of terminals; also pasting and the mouse."""

        def keys(b):
            """All keys in these bytes. next(True) means that nothing more is coming, so a single Esc is Esc."""
            p = term.KeyParser()
            p.feed(b)
            out = []
            while (k := p.next(True)) is not None:
                out.append(k)
            return out

        for b, want in (
            (b"\x1b[15~", ["f5"]),
            (b"\x1b[15;2~", ["s-f5"]),
            (b"\x1b[1;5P", ["c-f1"]),
            (b"\x1bOP", ["f1"]),
            (b"\x1b[18;3~", ["a-f7"]),
            (b"\x1b", ["esc"]),
            (b"\x1b5", ["f5"]),
            (b"\x1bx", ["a-x"]),
            ("é日".encode(), ["é", "日"]),
            (b"\x1b\r", ["a-enter"]),
            (b"\x1b[Z", ["btab"]),
            (b"\x01\x7f\r\t", ["c-a", "bs", "enter", "tab"]),
            (b"\x1b[1;2A", ["s-up"]),
            (b"\x1b\x1b", ["esc", "esc"]),
            (b"\x1b[[A", ["f1"]),
            (b"\x1b[13;5u", ["c-enter"]),
        ):
            self.assertEqual(keys(b), want)
        # The extra mouse buttons and the wheel to the side do nothing.
        self.assertEqual(keys(b"\x1b[<128;5;3M\x1b[<66;5;3Mx"), ["x"])
        p = term.KeyParser()
        p.feed(b"\x1b[200~a\r")
        self.assertIsNone(p.next())
        p.feed(b"b\x1b[201~")
        self.assertEqual(p.next().text, "a\nb")
        p.feed(b"\x1b[200~lost")  # no end marker: after a while it counts as finished
        self.assertIsNone(p.next(True))
        p.fed -= 5
        self.assertEqual(p.next(True).text, "lost")
        p.feed(b"\x1b[<0;5;3M")
        m = p.next()
        self.assertEqual((m.kind, m.x, m.y), ("down", 4, 2))

    def test_text(self):
        """Wide characters take two columns; escape codes in file names are made harmless; 9 sorts before 10."""
        self.assertEqual(term.fit("日本語", 5), "日本…")
        self.assertEqual(term.swidth(term.fit("日本語", 4)), 4)
        self.assertNotIn("\x1b", term.clean("a\x1b[31m\udcff"))
        self.assertEqual(sorted(["b10", "b9", "a"], key=natural), ["a", "b9", "b10"])

    def test_editor(self):
        """Typing, undo and redo; saving keeps the line endings, invalid bytes, the mode, and a link as a link."""
        p = self.w("f", b"one\r\ntwee \xff\r\n")
        os.chmod(p, 0o640)
        e = Editor(p)
        e.key("end")
        for c in "abc":
            e.key(c)
        e.key("enter")
        e.key("c-z")
        e.key("c-z")
        self.assertFalse(e.dirty)
        self.assertEqual(e.lines[0], "one")
        e.key("c-r")
        self.assertEqual(e.lines[0], "oneabc")
        e.save()
        self.assertEqual(self.r("f"), b"oneabc\r\ntwee \xff\r\n")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o640)
        self.assertFalse(e.dirty)
        e.key("c-a")
        e.key("del")
        self.assertEqual(e.lines, [""])
        e.key("c-z")
        self.assertEqual(len(e.lines), 3)
        self.assertFalse(e.dirty)
        os.symlink("f", self.p("l"))
        write_file(self.p("l"), b"through link")
        self.assertEqual(self.r("f"), b"through link")
        self.assertTrue(os.path.islink(self.p("l")))

    def test_editor_replace(self):
        """Replacing one by one with a line break in it, and searching with a pattern that can match nothing.

        The answers are yes, no, yes. Replacing everything at once is only tried with a text that is not
        there: that gives a message and no step to undo. An empty match is passed over.
        """
        e = Editor(self.w("f", "a,b,c\nd,e"))
        v = {"q": ",", "r": r"\n", "re": True, "case": True, "ask": True}
        with mock.patch("qclib.editor.form", return_value=v), mock.patch("qclib.editor.ui"):
            with mock.patch("qclib.editor.ask", side_effect=[0, 1, 0]):
                e.replace_dialog()
            self.assertEqual(e.lines, ["a", "b,c", "d", "e"])
            v.update(q="nothing", ask=False)
            steps = len(e.undo)
            with mock.patch("qclib.editor.error") as error:
                e.replace_dialog()
            self.assertEqual((len(e.undo), error.call_count), (steps, 1))
            with mock.patch("qclib.editor.error") as error:  # the same with a question each time
                v["ask"] = True
                e.replace_dialog()
            self.assertEqual((len(e.undo), error.call_count), (steps, 1))
            # Everything at once: one step to undo, also with line breaks in the replacement.
            v.update(q="[bc]", r=r"x\ny", ask=False)
            with mock.patch("qclib.editor.ask") as ask:
                e.replace_dialog()
            self.assertEqual((e.lines, ask.call_count), (["a", "x", "y,x", "y", "d", "e"], 1))
            e.key("c-z")
            self.assertEqual(e.lines, ["a", "b,c", "d", "e"])
        e = Editor(self.w("g", "ab xx"))
        e.pat = re.compile("x*")
        self.assertEqual(e.next_match(0, 0).span(), (3, 5))

    def test_editor_modes(self):
        """Undo ends selecting with F3, and Esc after a click closes at once: nothing is selected then."""
        e = Editor(self.w("f", "one"))
        e.key("x")
        e.key("f3")
        e.key("c-z")
        self.assertFalse(e.sticky)
        e.key("c-y")  # deletes the line; undo it, so that the text is unchanged
        e.key("c-z")
        e.mark = (e.y, e.x)
        self.assertTrue(e.key("esc"))

    def test_editor_delete_line(self):
        """Ctrl+Y ends the selection: what is typed next must not delete a piece of text."""
        e = Editor(self.w("f", "one\ntwo\nthree"))
        e.key("c-end")
        e.key("s-up")
        e.key("c-y")
        e.key("x")
        self.assertEqual(e.lines, ["one", "xthree"])

    def test_wide_text(self):
        """Scrolling and wrapping count columns, not characters.

        The last line is about numbers: a size just below 1024 K is shown as 1.0 M, and an
        impossible date as "?".
        """
        self.assertEqual([term.drop("日本x", n) for n in range(6)], ["日本x", " 本x", "本x", " x", "x", ""])
        self.assertEqual(widgets.wrap("日本語日本語", 5), ["日本", "語日", "本語"])
        self.assertEqual(widgets.wrap("  one two three", 9), ["  one two", "three"])
        self.assertEqual(widgets.wrap("", 9), [""])
        self.assertEqual((term.human(1023.8 * 1024), term.when(1e30, "%Y")), ("1.0 M", "?"))

    def test_viewer(self):
        """Scrolling up gives exactly the same lines as scrolling down; BASIC listings; colouring never
        changes the text.
        """
        text = "".join(f"line {i} {'x' * (i % 200)}\n" for i in range(2000))
        v = viewer.Viewer("t", data=text.encode())
        v.rect = (0, 0, 20, 80)
        tops = [0]
        while (n := v.down(tops[-1])) is not None:
            tops.append(n)
        for a, b in zip(tops, tops[1:]):
            self.assertEqual(v.up(b), a)
        # The same with lines that are too long and start somewhere in a block of 16 KB, and one that is
        # not too long but goes over the edge of a block. No byte may be lost.
        data = b"short\n" + b"abcdefghi " * 5000 + b"\n" + b"y" * 12000 + b"\n" + b"z" * 9000 + b"\nend\n"
        v = viewer.Viewer("t", data=data)
        v.rect = (0, 0, 20, 80)
        tops = [0]
        while (n := v.down(tops[-1])) is not None:
            self.assertGreater(n, tops[-1])
            tops.append(n)
        for a, b in zip(tops, tops[1:]):
            self.assertEqual(v.up(b), a)
        rows, off = b"", 0
        while off < len(data):
            part, off = v.split(off, 80)
            rows += "".join(s for _, s in part).encode()
        self.assertEqual(rows, data.replace(b"\n", b""))
        self.assertIsNone(viewer.basic_list(b"\x01\x08"))
        prg = b'\x01\x08\x0b\x08\x0a\x00\x99"HI"\x00\x00\x00'
        self.assertIn('10 PRINT"HI"', viewer.basic_list(prg))
        for l in viewer.LANGS.values():
            for s in ('10 rem "x', "if x == 'a': # c", "/* a */ int b = 0x1F;", '"open'):
                self.assertEqual("".join(t for t, _ in viewer.highlight(s, l)), s)

    def test_viewer_search(self):
        """Empty matches are skipped, a match far to the right comes into view, and the end is 100%."""
        v = viewer.Viewer("t", data=b"ab" + b"-" * 300 + b"xx\nlast\n")
        v.rect, v.wrap = (0, 0, 2, 80), False
        v.pat = re.compile(b"x*")
        v.search(True)
        self.assertEqual(v.hit, (302, 304))
        self.assertTrue(v.left <= 302 < v.left + 80)
        with mock.patch("qclib.viewer.ui"):
            v.draw_in(0, 0, 2, 80)
        self.assertEqual(v.last, len(v.data))
        nums = lambda s, l: [t for t, st in viewer.highlight(s, l) if st == "num"]
        self.assertEqual(nums("sta $D020,x", viewer._ASM), ["$D020"])
        self.assertEqual(nums("x = 0xFF + 0x1f", viewer._PY), ["0xFF", "0x1f"])
        self.assertEqual(nums("echo $add", viewer._SH), [])

    def test_command(self):
        """A program in a task: its output and exit code, and Esc stops it."""
        task = widgets.Task()
        r = widgets.command(task, ["sh", "-c", "echo out; exit 3"])
        self.assertEqual((r.returncode, r.stdout), (3, b"out\n"))
        task.cancel = True
        t = time.monotonic()
        with self.assertRaises(widgets.Cancelled):
            widgets.command(task, ["sleep", "20"])
        self.assertLess(time.monotonic() - t, 5)

    def test_shell_init(self):
        """The shell function: exit code 0 when there is no other folder to go to."""
        from qclib import defaults

        self.w("bin/qc", "#!/bin/sh\nexit 0\n")
        os.chmod(self.p("bin/qc"), 0o755)
        env = os.environ | {"PATH": self.p("bin") + ":" + os.environ["PATH"]}
        r = subprocess.run(["bash", "-c", defaults.SHELL_INIT + "qc"], env=env)
        self.assertEqual(r.returncode, 0)

    def test_natural(self):
        """Numbers by value, without a limit to their length."""
        names = ["2", "010", "a2", "a10", "a" + "9" * 5000, "b"]
        self.assertEqual(sorted([names[i] for i in (5, 3, 0, 4, 1, 2)], key=natural), names)

    def test_rename_mask(self):
        """The codes of the rename mask: counter with zeros, part of the name, lower case, regular expression."""
        v = {"mask": "[N]", "find": "", "repl": "", "start": "1", "mode": 0, "re": False, "case": False}
        f = lambda n, **k: tools.new_names(n, {**v, **k})
        self.assertEqual(f(["a.b.txt", "c"], mask="[N]-[C].[E]", start="08"), ["a.b-08.txt", "c-09"])
        self.assertEqual(f(["foo.", "foo"], mask="[N].[E]"), ["foo.", "foo"])
        self.assertEqual(f(["foto1.JPG"], mask="[N1-2].[E]", mode=1), ["fo.jpg"])
        self.assertEqual(f(["x_1.t"], mask="[N].[E]", find=r"(\w)_(\d)", repl=r"\2\1", re=True), ["1x.t"])

    def test_multi_rename_fails(self):
        """If a step fails halfway, every file gets its old name back and nothing is overwritten.

        After that the same renaming without the failure, in which three files change names in a circle.
        """
        for n in "abc":
            self.w("d/" + n, n)
        new = lambda names, v: ["b", "c", "a"]
        rename, calls = os.rename, []

        def fail(a, b):
            """The fifth renaming fails. The first three gave temporary names, so one file has its new name."""
            calls.append(a)
            if len(calls) == 5:
                raise OSError(errno.EIO, "I/O error")
            rename(a, b)

        with (
            mock.patch.multiple(tools, form=mock.Mock(return_value={"x": 1}), new_names=new, error=mock.DEFAULT),
            mock.patch.object(tools, "choose", return_value=(0, None)),
        ):
            with mock.patch.object(os, "rename", fail):
                tools.multi_rename(self.p("d"), ["a", "b", "c"])
            self.assertEqual([self.r("d", n) for n in "abc"], [b"a", b"b", b"c"])
            self.assertEqual((sorted(os.listdir(self.p("d"))), undo.STACK), (["a", "b", "c"], []))
            tools.multi_rename(self.p("d"), ["a", "b", "c"])
        self.assertEqual([self.r("d", n) for n in "abc"], [b"c", b"a", b"b"])

    def test_panel(self):
        """Hidden files, going up puts the cursor on the old folder, and a folder that disappears or doesn't exist."""
        self.w("d/f1", "123")
        self.w("d/.h")
        os.mkdir(self.p("d/m"))
        p = Panel([Tab(LOCAL, self.p("d"))])
        p.load()
        self.assertEqual([e.name for e in p.entries], ["..", "m", "f1"])
        p.cd(self.p("d/m"))
        p.up()
        self.assertEqual(p.entry.name, "m")
        os.rmdir(self.p("d/m"))
        p.path = self.p("d/m")
        p.load()
        self.assertEqual(p.path, self.p("d"))
        with self.assertRaises(OSError):
            p.cd(self.p("missing"))
        self.assertEqual(p.path, self.p("d"))
        self.assertEqual(len(p.entries), 2)


class Extras(Base):
    """Git marks, visited folders, automatic start, root mode and the system screens."""

    def test_git_marks(self):
        """From the output of git status to one mark for each name; a folder gets the mark of what is in it."""
        from qclib import git

        out = " M src/a.py\0?? src/new/\0R  src/to\0src/from\0UU both\0!! src/build/\0 M src/sub/x\0A  src/sub/y\0"
        self.assertEqual(git.parse(out, "src/"), {"a.py": "M", "new": "+", "to": "M", "build": "·", "sub": "M"})
        self.assertEqual(git.parse(out, "")["both"], "!")
        self.assertEqual(git.parse("?? src/\0", "src/deep/"), {None: "+"})

    def test_git_does_not_run_repo_programs(self):
        """Only looking at a repository must never run a program from it.

        Git settings can name programs. In a folder from someone else those could do anything, as
        soon as QC asks git for the state of the files.
        """
        import subprocess
        from qclib import git

        run = lambda *a: subprocess.run(["git", "-C", self.t, *a], check=True, capture_output=True)
        run("init", "-q")
        self.w("f", "x")
        git._read(self.t)
        self.assertEqual(git.marks(self.t), {"f": "+"})
        # A program that leaves a trace if it ever runs, first as file system monitor. Further on it
        # checks signatures, and at the end it is a filter: then there are no marks at all.
        bad = self.w("bad.sh", f"#!/bin/sh\ntouch {self.t}/ran\n")
        os.chmod(bad, 0o755)
        run("config", "core.fsmonitor", bad)
        git._read(self.t)
        self.assertFalse(os.path.exists(self.p("ran")))
        # The same for a program that checks signatures, which the log would start for a signed commit.
        run("-c", "core.fsmonitor=false", "add", "f")
        who = "x <x@x> 1 +0000"
        text = f"tree {git.run(self.t, 'write-tree').strip()}\nauthor {who}\ncommitter {who}\n"
        text += "gpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n\nmessage\n"
        self.w("commit", text)
        run("update-ref", "HEAD", git.run(self.t, "hash-object", "-t", "commit", "-w", self.p("commit")).strip())
        run("config", "gpg.program", bad)
        run("config", "log.showSignature", "true")
        self.assertIn("message", git.run(self.t, "log"))
        self.assertFalse(os.path.exists(self.p("ran")))
        run("config", "filter.x.clean", bad)
        git._read(self.t)
        self.assertIsNone(git.marks(self.t))

    def test_visits(self):
        """Ranking of visited folders, and finding one with a few letters."""
        from qclib.visits import Visits

        v = Visits({"/a/project": [9, 0], "/a/project/docs": [1, 0]})
        v.add("/b/other")
        self.assertEqual(v.ranked(), ["/b/other", "/a/project", "/a/project/docs"])
        self.assertEqual(v.find(["proj"]), "/a/project")
        self.assertEqual(v.find(["proj", "doc"]), "/a/project/docs")
        self.assertIsNone(v.find(["nothing"]))
        self.assertIsNone(v.find([]))

    def test_autostart(self):
        """Switching on twice gives one block, and switching off restores the file, for several beginnings.

        Empty lines at the start and end are not compared. With a shell that is not supported, such as
        fish, switching on is an error.
        """
        from unittest import mock
        from qclib import autostart

        with mock.patch.dict(os.environ, {"HOME": self.t, "SHELL": "/bin/bash"}):
            for before in ("", "alias x=y\n", "no newline"):
                self.w(".bashrc", before)
                autostart.enable(True)
                self.assertTrue(autostart.enabled())
                autostart.enable(True)
                self.assertEqual(self.r(".bashrc").decode().count(autostart.BEGIN), 1)
                autostart.enable(False)
                self.assertEqual(self.r(".bashrc").decode().strip(), before.strip())
            self.w(".bashrc", f"a\n{autostart.BEGIN}\nold\n{autostart.END}\nb\n")
            autostart.enable(True)  # a block of an older version is replaced
            text = self.r(".bashrc").decode()
            self.assertTrue(autostart.BLOCK in text and "old" not in text and "b\n" in text)
        with mock.patch.dict(os.environ, {"HOME": self.t, "SHELL": "/bin/fish"}), self.assertRaises(OSError):
            autostart.enable(True)

    def test_root(self):
        """The sudo view, with a stand-in for sudo that runs the command as ourselves."""
        fake = self.w("sudo", '#!/bin/sh\n[ "$2" = -v ] && exit 0\nshift 2\nexec "$@"\n')
        os.chmod(fake, 0o755)
        old, vfs.SudoFS.SUDO = vfs.SudoFS.SUDO, fake
        try:
            fs = vfs.SudoFS()
            self.assertTrue(fs.alive())
            self.w("etc/conf", "old")
            os.chmod(self.p("etc/conf"), 0o640)
            os.symlink("conf", self.p("etc/link"))
            import io

            fs.put(self.p("etc/link"), io.BytesIO(b"new"), 3, 1e9, 0o777)
            self.assertTrue(os.path.islink(self.p("etc/link")))
            self.assertEqual((self.r("etc/conf"), os.stat(self.p("etc/conf")).st_mode & 0o777), (b"new", 0o640))
            self.job("copy", fs, [self.p("etc")], fs, self.p("copy"), into=False)
            self.assertTrue(os.path.islink(self.p("copy/link")))
            j = self.job("copy", fs, [self.p("etc")], fs, self.p("checked"), into=False, verify=True)
            self.assertEqual((j.checked, j.skipped), (1, 0))
            self.job("move", fs, [self.p("copy")], fs, self.p("moved"), into=False)
            self.assertEqual((self.r("moved/conf"), os.path.exists(self.p("copy"))), (b"new", False))
            with self.assertRaises(OSError):
                fs.clone(self.p("none"), self.p("x"))
        finally:
            vfs.SudoFS.SUDO = old

    def test_monitor(self):
        """Addresses from /proc/net, this program in the list of programs, and speeds: 100 more in 2 seconds is 50."""
        from qclib import monitor

        self.assertEqual(monitor.endpoint("0100007F:0050"), "127.0.0.1:80")
        self.assertEqual(monitor.endpoint("00000000000000000000000001000000:0016"), "[::1]:22")
        self.assertIn(os.getpid(), monitor.processes())
        self.assertGreater(monitor.cpu_times()["cpu"][1], 0)
        r = monitor.Rates()
        r.update({"a": 5})
        self.assertEqual(r["a"], 0)
        r.t -= 2
        r.update({"a": 105})
        self.assertAlmostEqual(r["a"], 50, delta=1)


def rgb(n):
    """A colour number of the terminal as linear light, 0 to 1.

    Numbers 232-255 are greys, 16-231 a cube of 6 x 6 x 6 colours. The last line undoes the
    curve with which screens store brightness (sRGB), as the calculations need real light.
    """
    c = [8 + 10 * (n - 232)] * 3 if n > 231 else [(0, 95, 135, 175, 215, 255)[(n - 16) // d % 6] for d in (36, 6, 1)]
    return [(v / 255 / 12.92) if v < 11 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in c]


class Themes(unittest.TestCase):
    """Can everyone read the colours? Calculated, so that a small change to a theme can't spoil it unseen."""

    # What people see: Machado, Oliveira and Fernandes (2009), full strength.
    # For each kind one 3 x 3 matrix, for linear red, green and blue. protan: no red cells, deutan: no
    # green, tritan: no blue.
    SIGHT = {
        "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
        "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
        "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
    }

    @staticmethod
    def light(name):
        """Relative brightness of a colour, 0 to 1. Green counts the most, as the eye is most sensitive to it."""
        return sum(a * b for a, b in zip((0.2126, 0.7152, 0.0722), rgb(term.COL[name][0])))

    def test_readable(self):
        """Contrast as in the WCAG: at least 4.5, and 7 (AAA) for high contrast.

        The older themes (Norton, night, C64, black and white) are not held to this.
        """
        for name in ("contrast", "cb-rg", "cb-by", "light", "green", "amber"):
            theme = term.THEMES[name][1]
            self.assertEqual(set(theme), set(term.NORTON), name)
            for k, (f, b) in theme.items():
                if k not in ("shadow", "track"):  # no text
                    hi, lo = sorted((self.light(f), self.light(b)), reverse=True)
                    self.assertGreaterEqual((hi + 0.05) / (lo + 0.05), 7 if name == "contrast" else 4.5, (name, k))

    def seen(self, name, kind):
        """CIELAB coordinates of a colour as someone with this kind of sight sees it.

        In CIELAB the distance between two points is about how different the colours look.
        """
        c = [min(1, max(0, sum(a * b for a, b in zip(row, rgb(term.COL[name][0]))))) for row in self.SIGHT[kind]]
        # From linear RGB to XYZ, already divided by the white point, and from there to CIELAB.
        m = ((0.4339, 0.3762, 0.1899), (0.2126, 0.7152, 0.0722), (0.0177, 0.1095, 0.8729))
        x, y, z = (
            v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
            for v in (sum(a * b for a, b in zip(row, c)) for row in m)
        )
        return 116 * y - 16, 500 * (x - y), 200 * (y - z)

    def test_colour_blind(self):
        """Colours with a different meaning stay clearly different, for the kinds of sight each theme is made for."""
        for theme, kinds in (("cb-rg", ("protan", "deutan")), ("cb-by", ("tritan",))):
            t = term.THEMES[theme][1]
            # Styles that appear together: the bars, files in a panel, and lines in a comparison. A distance
            # of 20 is easy to see; from about 2 a difference can just be noticed.
            for group in (("low", "mid", "high"), ("sel", "exec", "bad", "dim"), ("add", "del", "text")):
                for a, b in itertools.combinations(group, 2):
                    for kind in kinds:
                        d = math.dist(self.seen(t[a][0], kind), self.seen(t[b][0], kind))
                        self.assertGreater(d, 20, (theme, kind, a, b))


def key_tables():
    """The help texts as Markdown, for the manual.

    After changing help.py, paste the new result between the two marks in the manual.
    A * would start bold text, so it gets a backslash; chr(92) is that backslash.
    """
    from qclib import help

    out = ""
    for title, rows in (help.MAIN, help.VIEWER, help.EDITOR):
        out += f"\n### {'Main screen' if title == 'QUICKCOMMANDER' else title.capitalize()}\n"
        for r in rows:
            if isinstance(r, str):
                out += f"\n| {r} | |\n|---|---|\n"
            elif r[0]:
                out += f"| {r[0].replace('*', chr(92) + '*')} | {r[1]} |\n"
    return out + "\n"


class Docs(unittest.TestCase):
    """The documentation in the repository."""

    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    PAGES = ("README.md", "docs/install.md", "docs/manual.md", "docs/quick/en.md")

    def text(self, page):
        """Contents of a page."""
        with open(os.path.join(self.ROOT, page), encoding="utf-8") as f:
            return f.read()

    def test_keys(self):
        """The manual shows the same keys as F1."""
        self.assertIn(key_tables(), self.text("docs/manual.md"))

    def test_guide(self):
        """The quick guide names the menus as QC does, and its example "? word" finds something."""
        from qclib import commands

        text = self.text("docs/quick/en.md")
        word = re.search(r"`\? ([^`]+)`", text)[1]
        self.assertTrue(any(word in f"{c} {d}".lower() for c, d in commands.COMMANDS))
        for name in ("Options", "Language…", "SSH connection…"):
            self.assertIn(name, " ".join(text.split()))  # a name can be split over two lines

    def test_links(self):
        """Every link and picture inside the documentation leads somewhere, also to the right heading."""

        def anchors(text):
            """The names that GitHub gives to headings: lower case, no punctuation, - for a space.

            Code blocks are removed first, because # starts a comment there and not a heading.
            """
            heads = re.findall(r"^#+ (.+)$", re.sub(r"```.*?```", "", text, flags=re.S), re.M)
            return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads}

        for page in self.PAGES:
            for link in re.findall(r"\]\(([^)\s]+)\)", self.text(page)):
                if link.startswith("http"):
                    continue
                file, _, anchor = link.partition("#")
                target = os.path.normpath(os.path.join(os.path.dirname(page), file)) if file else page
                self.assertTrue(os.path.exists(os.path.join(self.ROOT, target)), f"{page}: {link}")
                if anchor:
                    self.assertIn(anchor, anchors(self.text(target)), f"{page}: {link}")


class Translations(unittest.TestCase):
    """Every source text must be translated, with the same placeholders."""

    @staticmethod
    def keys():
        """All texts that need a translation, found by reading the source code.

        Most are the argument of T("…"). The code is parsed, not searched, so that texts over several
        lines are found too. The labels of function keys are in calls of fkeys(). Texts that are
        kept in tables are translated later through a variable, so those tables are added by hand.
        """
        import ast
        import glob
        from qclib import help as h
        from qclib import commands, defaults, monitor, panel, saver

        out = set()
        for f in glob.glob(os.path.join(os.path.dirname(term.__file__), "*.py")):
            with open(f) as g:
                tree = ast.parse(g.read())
            for n in ast.walk(tree):
                if not isinstance(n, ast.Call):
                    continue
                name = getattr(n.func, "id", "")
                if name == "T" and isinstance(n.args[0], ast.Constant):
                    out.add(n.args[0].value)
                if name == "fkeys":
                    for c in ast.walk(n.args[0]):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value != "BASIC":
                            out.add("~" + c.value)
        for title, rows in (h.MAIN, h.VIEWER, h.EDITOR):
            out |= {title} | {r if isinstance(r, str) else r[1] for r in rows}
        out |= {d for _, d in commands.COMMANDS}
        out |= {getattr(c, a) for c in (monitor.System, monitor.Network, monitor.Services) for a in ("title", "keys")}
        out |= {n for _, n in panel.SORTS + panel.MODES + saver.KINDS} | set(ops.Job.TITLES.values())
        out |= {n for n, _ in term.THEMES.values()} | set(re.findall(r"@([^@\n]+)@", defaults.MENU_DEFAULT))
        return out - {"QUICKCOMMANDER", "Commodore 64"}

    def test_complete(self):
        """Each language has exactly these texts, none missing and none left over.

        Also checked: the same {0} marks, or format() would fail; the same spaces at both ends, as
        texts are joined together; and labels that fit on a function key.
        """
        import importlib

        keys = self.keys()
        self.assertGreater(len(keys), 350)
        # The placeholders in a text; their order may differ in another language.
        marks = lambda s: sorted(re.findall(r"\{\d\}", s))
        for code in i18n.LANGUAGES:
            if code == "en":
                continue
            text = importlib.import_module(f"qclib.lang_{code}").TEXT
            self.assertEqual(sorted(keys - set(text)), [], f"{code}: missing")
            self.assertEqual(sorted(set(text) - keys), [], f"{code}: unused")
            for k, v in text.items():
                self.assertTrue(v.strip(), f"{code}: {k!r} is empty")
                self.assertEqual(marks(k), marks(v), f"{code}: {k!r}")
                self.assertEqual(
                    (k[:1] == " ", k[-1:] == " "), (v[:1] == " ", v[-1:] == " "), f"{code}: spaces in {k!r}"
                )
                if k.startswith("~"):
                    self.assertLessEqual(term.swidth(v), 8, f"{code}: {k!r} is too wide")


if __name__ == "__main__":
    unittest.main()
