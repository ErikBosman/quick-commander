"""Tools: find, compare, synchronize, rename, pack, and so on.

Most tools first ask with a dialog and then do their work in busy(), which keeps the
screen alive and lets Esc stop it. Some start at once, such as disk_usage() and
duplicates(). sync_dirs() leaves the copying to a job of ops.py, and make_link() is so
quick that it needs no busy().

How a tool is built
  1. form() shows a dialog and returns {key: value}, or nothing after Cancel. Its fields
     are tuples that start with the kind: ("input", key, label, first value, name of the
     history list or None), ("check", key, label, on), ("checks", [(key, label, on)]),
     ("radio", key, label, [choices], number of the first choice) and ("text", text).
  2. The input is checked, and anything wrong is reported with error().
  3. busy(title, work) runs work(task). The function calls task.status(text) all the time:
     that shows progress and is also the place where Esc takes effect, by raising an
     exception. That is why loops call it for every file or block. busy() returns what
     work returned, or None if it did not finish.

Most tools work with normal paths on this computer, and the main program checks that
before it calls them. Comparing folders is the exception: it gets the two panels and asks
their file systems (vfs.py) for the data, so that it also works over SSH.

What a tool returns depends on what the main program has to do next, such as go to a file
or show a list in the panel; each function describes its own result. Files that are
written get their final name only at the end, or are made with a mode that refuses to
overwrite, so that stopping halfway does not damage an existing file.

Blocks of 1 << 20 bytes (1 MiB) are used for reading everywhere: large enough to be fast,
small enough to react to Esc quickly and to handle files bigger than the memory.
"""

import errno
import grp
import hashlib
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

from . import ops, undo
from .i18n import T
from .panel import OPT, date, match, natural, owner
from .term import commas, fit, fit_mid, human, swidth, ui, when
from .vfs import LOCAL
from .viewer import Viewer
from .widgets import ask, busy, choose, command, error, form, message, modal, prompt


def view_text(title, text, lang=None):
    """Show a text that is not in a file in the viewer (F3), and wait until it is closed.

    lang is the language for colouring, such as "diff". surrogateescape turns bytes that
    were not valid UTF-8 back into the original bytes, so the viewer gets what the command
    or file really held. start_hex=False: always begin as text, never as hexadecimal.
    """
    Viewer(title, data=text.encode("utf-8", "surrogateescape"), lang=lang, start_hex=False).run()


# ---------------------------------------------------------------- find


def _size(s):
    """A size typed by the user, such as "10M" or "1,5 g", as a number of bytes (a float).

    K, M, G and T are powers of 1024. Raises ValueError, with a text for the user, if it is
    not a size.
    """
    # A number, with a dot or comma for the decimals; then perhaps one of the letters
    # k, m, g, t; then perhaps a b. Spaces are allowed around and in between.
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([kmgt]?)b?\s*", s.lower())
    if not m:
        raise ValueError(T("invalid size: {0}").format(s))
    # The position in " kmgt" is the power: space (no letter) 0, k 1, m 2 and so on.
    return float(m[1].replace(",", ".")) * 1024 ** " kmgt".index(m[2] or " ")


def contains(path, rx):
    """Does the file hold something that matches rx, a compiled regular expression for bytes?

    The file is read in blocks, so its size does not matter. Text can lie across the border
    of two blocks; that is why the last 512 bytes of a block are searched again together
    with the next one. A match that crosses a border and is longer than that can be missed.
    Raises OSError if the file can't be read.
    """
    with open(path, "rb") as f:
        tail = b""
        while b := f.read(1 << 20):
            if rx.search(tail + b):
                return True
            tail = b[-512:]
    return False


def find(start):
    """(start folder, [relative paths]) or None

    Asks what to look for and searches a folder with everything below it. start is the
    folder filled in at first. The start folder in the result is absolute, the paths are
    relative to it and sorted. None means cancelled, invalid input or nothing found; the
    user has then already been told.

    If the user stops the search, what was found so far is still returned.
    """
    v = form(
        T("Find files"),
        [
            ("input", "dir", T("Search in:"), start, "searchdir"),
            ("input", "mask", T("Name (wildcards, ; separates several):"), "*", "mask"),
            ("input", "text", T("Contains text (empty = don't search):"), "", "search"),
            ("checks", [("case", T("Case sensitive"), False), ("re", "Regex", False)]),
            ("input", "min", T("At least this size (e.g. 10M, empty = any):"), "", None),
            ("input", "days", T("Modified in the last … days (empty = any):"), "", None),
            (
                "checks",
                [
                    ("hidden", T("Hidden"), OPT["hidden"]),
                    ("dirs", T("Folders too"), True),
                    ("xdev", T("One disk"), False),
                ],
            ),
        ],
        (T("Search"), T("Cancel")),
        focus=1,
    )
    if not v:
        return None
    root = os.path.abspath(os.path.expanduser(v["dir"]))
    try:
        # since is the oldest time of modification that still counts; a day has 86400
        # seconds. The text is searched as bytes, so files need no decoding and binary ones
        # can be searched too. re.I ignores case only for the letters A to Z in bytes.
        # Without the option "Regex", re.escape makes special characters ordinary.
        minsize = _size(v["min"]) if v["min"].strip() else 0
        since = time.time() - float(v["days"].replace(",", ".")) * 86400 if v["days"].strip() else 0
        rx = re.compile((v["text"] if v["re"] else re.escape(v["text"])).encode(), 0 if v["case"] else re.I)
    except (ValueError, re.error) as e:
        error(e)
        return None
    if not os.path.isdir(root):
        error(T("{0} is not a folder.").format(root))
        return None
    # Without any wildcard (* ? [) in the mask, look for names that contain what was typed:
    # "report" becomes "*report*".
    mask = v["mask"].strip() or "*"
    if not re.search(r"[*?\[]", mask):
        mask = ";".join(f"*{m.strip()}*" for m in mask.split(";"))
    out = []

    def work(task):
        """Walk through the folders and add what fits to out.

        out belongs to find() and not to this function, so the results are not lost when
        Esc ends it halfway.
        """
        dev = os.lstat(root).st_dev
        for d, dirs, files in os.walk(root):
            # os.walk visits what is in dirs after this, so removing names from the list
            # itself (dirs[:] = ...) skips those folders with everything in them.
            if not v["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            # st_dev is the number of the file system; another number means that something
            # else is mounted there.
            if v["xdev"]:
                dirs[:] = [n for n in dirs if device(os.path.join(d, n)) == dev]
            # These hold no files on disk but data of the kernel, some of it endless.
            if d == "/":
                dirs[:] = [n for n in dirs if n not in ("proc", "sys")]
            # A folder has no contents to search and no meaningful size, so with those
            # conditions only files are looked at.
            names = files + (dirs if v["dirs"] and not v["text"] and not minsize else [])
            task.status(T("{0} found — {1}").format(len(out), d))
            for n in names:
                if (n.startswith(".") and not v["hidden"]) or not match(n, mask):
                    continue
                p = os.path.join(d, n)
                # The cheap tests first; reading the contents comes last. A file that has
                # just gone or may not be read is passed over.
                try:
                    st = os.lstat(p)
                    if st.st_size < minsize or st.st_mtime < since:
                        continue
                    if v["text"]:
                        # Only normal files: opening a pipe, for example, could wait forever.
                        if not stat.S_ISREG(st.st_mode):
                            continue
                        task.status(T("{0} found — {1}").format(len(out), p))
                        if not contains(p, rx):
                            continue
                except OSError:
                    continue
                out.append(os.path.relpath(p, root))
        return True

    done = busy(T("Search"), work)
    if not out:
        message(T("Search"), T("Nothing found.") if done else T("Search stopped; nothing found yet."))
        return None
    out.sort(key=natural)
    return root, out


# ---------------------------------------------------------------- compare


def device(path):
    """Number of the disk that path is on (the link itself, for a link); None if it has just disappeared."""
    try:
        return os.lstat(path).st_dev
    except OSError:
        return None


def same_content(a, b):
    """Are the files with paths a and b equal, byte for byte? Stops at the first difference.

    Raises OSError if one of them can't be read.
    """
    with open(a, "rb") as f, open(b, "rb") as g:
        while True:
            x, y = f.read(1 << 20), g.read(1 << 20)
            if x != y:
                return False
            # Both blocks are equal here, so an empty one is the end of both files.
            if not x:
                return True


def compare_dirs(left, right):
    """Compare the folders of two panels and select in each panel the files that differ.

    left and right are the Panel objects. A file that exists on one side only is always
    selected there. What else counts as different is chosen in the dialog (v["m"]):

      0  date and size: the newest is selected; same date but another size selects both
      1  size only
      2  the full contents, by checksum
      3  the full contents of all subfolders too; this is done by compare_trees()

    The first three look only at files in the folders themselves, as the panels show them.
    Returns None, or with choice 3 the (side, path) that the user wants to go to.
    """
    v = form(
        T("Compare folders"),
        [
            ("text", T("Files that differ are selected in both panels.")),
            (
                "radio",
                "m",
                "",
                [
                    T("Date and size (select the newest)"),
                    T("Size only"),
                    T("Full contents"),
                    T("Full contents, with all subfolders (gives a list)"),
                ],
                0,
            ),
        ],
    )
    if not v:
        return
    if v["m"] == 3:
        return compare_trees(left, right)

    def work(task):
        """({names to select on the left}, {names to select on the right})"""
        # a and b are the files by name; sa and sb the names to select, starting with those
        # that the other side does not have.
        a = {e.name: e for e in left.entries if not e.isdir}
        b = {e.name: e for e in right.entries if not e.isdir}
        sa, sb = set(a) - set(b), set(b) - set(a)
        # Files with different sizes can't be equal, so only the others need reading.
        if v["m"] == 2:
            same = [n for n in set(a) & set(b) if a[n].size == b[n].size]
            x, y = both_sums(left, right, same, task)
        for n in set(a) & set(b):
            task.status(n)
            if v["m"] == 2:
                # Not in x: another size, or it could not be read. In case of doubt a file
                # counts as different.
                if n not in x or x[n] != y.get(n):
                    sa.add(n)
                    sb.add(n)
                continue
            # d is how many seconds the left one is newer. Up to 2 seconds counts as equal,
            # because FAT, common on USB sticks, keeps times in steps of 2 seconds.
            d = a[n].mtime - b[n].mtime
            if v["m"] == 0:
                if d > 2 or (abs(d) <= 2 and a[n].size != b[n].size):
                    sa.add(n)
                if d < -2 or (abs(d) <= 2 and a[n].size != b[n].size):
                    sb.add(n)
            elif a[n].size != b[n].size:
                sa.add(n)
                sb.add(n)
        return sa, sb

    r = busy(T("Compare"), work)
    if r:
        left.sel, right.sel = r
        if not r[0] and not r[1]:
            message(T("Compare"), T("The files in both folders are the same."))


def both(left, right, fn):
    """fn for both sides; at the same time if another computer does part of the work.

    Returns (fn(left), fn(right)). With one thread the two run one after the other: two
    local folders are often on the same disk, which reading both at once can slow down.
    fn therefore runs in a thread of the pool. An exception in it, also the one of Esc, is
    raised again here by result().
    """
    with ThreadPoolExecutor(1 if left.fs.local and right.fs.local else 2) as pool:
        a, b = pool.submit(fn, left), pool.submit(fn, right)
        return a.result(), b.result()


def both_sums(left, right, names, task):
    """Checksums of the same files on both sides: ({name: SHA-256}, {name: SHA-256}).

    names are relative to the folders of the panels. A file that can't be read is missing.
    Over SSH the other computer calculates them, so the files need not be sent over.
    """
    return both(left, right, lambda p: p.fs.sums(p.path, names, task.status))


def differences(left, right, task):
    """(list of (what, relative path), number of equal files, their size) for two whole trees.

    left and right are panels, or anything with fs and path. what is "left" or "right" (only
    there), "different" or "unreadable". Kept apart from the dialogs, so it can be tested
    without a screen.
    """
    # a and b are {relative path: (kind, size or target of a link)}, from FS.tree(). The kind
    # is "f" for a normal file, "l" for a link, "special" for a device, pipe or socket, and
    # "unreadable" for a folder that could not be read; those last two have 0 as size. x and y
    # are the checksums.
    a, b = both(left, right, lambda p: p.fs.tree(p.path, task.status))
    names = [n for n in a if a[n] == b.get(n) and a[n][0] == "f"]  # only these need reading
    x, y = both_sums(left, right, names, task)
    out = []
    # The order of the tests matters: first whether both exist and could be listed, then
    # kind, size and link target, and only then the contents. Of a device, pipe or socket only
    # the kind counts. Something that could not be read is reported as such and never counted
    # as equal, because the question is whether a copy is complete.
    for n in sorted(set(a) | set(b), key=natural):
        if n not in b:
            out.append(("left", n))
        elif n not in a:
            out.append(("right", n))
        elif a[n][0] == "unreadable" or b[n][0] == "unreadable":
            out.append(("unreadable", n))
        elif a[n] != b[n]:
            out.append(("different", n))
        elif a[n][0] == "f" and (n not in x or n not in y):
            out.append(("unreadable", n))
        elif x.get(n) != y.get(n):
            out.append(("different", n))
    good = [n for n in names if n in x and x[n] == y.get(n)]
    return out, len(good), sum(a[n][1] for n in good)


def compare_trees(left, right):
    """Is a backup complete? Compare everything, also over SSH. (side, path) to go to, or None.

    side is 0 for the left panel and 1 for the right one; path is relative to the folder of
    that panel and ends in "/" for a folder that could not be read.
    """
    r = busy(T("Compare"), lambda task: differences(left, right, task))
    if not r:
        return None
    diff, n, size = r
    good = T("{0} files have the same contents ({1}).").format(commas(n), human(size))
    if not diff:
        message(T("Compare"), T("Everything is the same.") + "\n" + good)
        return None
    word = {
        "left": T("only left"),
        "right": T("only right"),
        "different": T("different"),
        "unreadable": T("unreadable"),
    }
    # The first column is as wide as the longest of these words in the present language.
    w = max(map(swidth, word.values())) + 2
    rows = [fit(word[k], w) + n for k, n in diff]
    i, _ = choose(T("Differences: {0}").format(len(rows)), rows, footer=good + "  " + T("Enter go to"))
    # A file that exists only on the right is opened there, everything else on the left.
    return None if i is None else (int(diff[i][0] == "right"), diff[i][1])


def compare_files(a, b):
    """Show the differences between two text files (paths a and b) in the viewer.

    The command diff does the work: -u gives the unified format, with lines around each
    change, and "--" makes sure that a name starting with "-" is not taken as an option.
    """
    r = busy(T("Compare"), lambda task: command(task, ["diff", "-u", "--", a, b]))
    if not r:
        return
    # Exit code of diff: 0 equal, 1 different, higher means trouble.
    if r.returncode == 0:
        message(T("Compare"), T("The files are identical."))
    elif r.returncode > 1:
        error(r.stderr.decode("utf-8", "replace"))
    else:
        view_text(f"{os.path.basename(a)} ↔ {os.path.basename(b)}", r.stdout.decode("utf-8", "surrogateescape"), "diff")


# ---------------------------------------------------------------- synchronize


class SyncWin:
    """List of differences, where the direction can be changed for each file.

    a and b are the left and right folder. items is a list of [relative path, stat of the
    left file or None, stat of the right file or None, action]; these are lists and not
    tuples, because this window changes the action in place. sync_dirs() reads the result
    from the same list afterwards.

      cur  number of the item under the cursor
      top  number of the first item on screen
      n    how many items fit on screen, set while drawing
    """

    # The action of an item and how it is shown between the two files:
    #   >  copy to the right      <  copy to the left      =  equal
    #   ?  undecided              -  skip
    #   x  delete on the right    X  delete on the left
    # Undecided and skipped items are left alone.
    SYM = {">": "-->", "<": "<--", "=": " = ", "?": " ≠ ", "x": " ✗ ", "X": " ✗ ", "-": " · "}

    def __init__(self, a, b, items):
        """Show items, which must not be empty, with the cursor on the first one."""
        self.a, self.b, self.items = a, b, items
        self.cur = self.top = 0

    def draw(self):
        """Draw the window over the whole screen: left file, action, right file, and the totals."""
        h, w = ui.h, ui.w
        ui.fill(0, 0, h, w, "panel")
        ui.frame(0, 0, h - 1, w, "frame", T("Synchronize folders"), "title.on")
        # half is the width of one side. The other 9 columns are the frame, the action with
        # the spaces around it, and some margin.
        half = (w - 9) // 2
        ui.put(1, 2, fit_mid(self.a, half), "head")
        ui.put(1, 6 + half, fit_mid(self.b, half), "head")
        # Not for the list: two frame lines, the folder names, the totals and the key bar.
        n = self.n = h - 5
        # Scroll just far enough to keep the cursor in view, without empty rows at the end.
        self.top = max(0, min(self.top, self.cur, max(0, len(self.items) - n)))
        if self.cur >= self.top + n:
            self.top = self.cur - n + 1
        for r in range(n):
            i = self.top + r
            if i >= len(self.items):
                break
            rel, l, rr, act = self.items[i]  # l and rr: stat of the left and right file
            st = (
                "cur"
                if i == self.cur
                else {">": "exec", "<": "link", "x": "bad", "X": "bad", "?": "sel"}.get(act, "dim")
            )

            def cell(s):
                """One side of the row: name, size and date, or empty if the file isn't there.

                The 27 columns taken from the name are for the size (8), the date with time
                (16) and the spaces.
                """
                return fit(rel, half - 27) + f" {human(s.st_size):>8} {date(s.st_mtime, True)}" if s else ""

            ui.put(2 + r, 1, " " + fit(cell(l), half) + self.SYM[act] + " " + fit(cell(rr), half), st, w - 2)
        # How often each action occurs; both kinds of deleting are added up.
        cnt = {k: sum(i[3] == k for i in self.items) for k in "><xX?"}
        ui.put(
            h - 3,
            2,
            T(" --> {0}   <-- {1}   delete {2}   undecided {3} ").format(
                cnt[">"], cnt["<"], cnt["x"] + cnt["X"], cnt["?"]
            ),
            "head",
        )
        ui.put(
            h - 1, 0, T(" Space/←/→ direction   - skip   Del delete   F3 difference   Enter run   Esc back"), "bar", w
        )

    def loop(self, k):
        """Handle key k, for modal(): True to carry out the plan, False to go back, None to stay.

        An action can only be chosen if it is possible: copying to the right needs a left
        file and the other way round.
        """
        n = len(self.items)
        it = self.items[self.cur]
        if k in ("esc", "f10"):
            return False
        if k == "enter":
            return True
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            d = {"up": -1, "down": 1, "pgup": -self.n, "pgdn": self.n, "home": -n, "end": n}[k]
            self.cur = max(0, min(n - 1, self.cur + d))
        elif k == "right" and it[1]:
            it[3] = ">"
        elif k == "left" and it[2]:
            it[3] = "<"
        elif k == "-":
            it[3] = "-"
        elif k == "del":  # x: delete right, X: delete left
            # Only for a file on one side: with two it would not be clear which one is meant.
            if not (it[1] and it[2]):
                it[3] = "X" if it[1] else "x"
        elif k == " ":
            # The next possible action, going round, and then on to the next item. From an
            # action outside this round (undecided, delete) it goes to the first one.
            opts = [c for c, ok in ((">", it[1]), ("<", it[2]), ("-", True)) if ok]
            it[3] = opts[(opts.index(it[3]) + 1) % len(opts)] if it[3] in opts else opts[0]
            self.cur = min(n - 1, self.cur + 1)
        elif k == "f3" and it[1] and it[2]:
            compare_files(os.path.join(self.a, it[0]), os.path.join(self.b, it[0]))
        return None


def sync_dirs(a, b):
    """Compare two folders, let the user adjust the plan, then carry it out as one job.

    a and b are the paths of the left and the right folder, both on this computer. There
    are three steps, and nothing is changed before the last one: make a list of the
    differences with a proposed action, let the user change it (SyncWin), and after a final
    question start a job (ops.py) that copies and moves files to the trash.

    Only normal files and links are compared; a link is copied as a link. Folders are made
    when a file in them is copied; empty ones are not copied, and folders are never deleted.

    Returns the job, which may still be running, or None if nothing was started.
    """
    v = form(
        T("Synchronize folders"),
        [
            ("text", T("Left:  {0}\nRight: {1}").format(a, b)),
            (
                "radio",
                "dir",
                T("Direction:"),
                [
                    T("Both ways (newest wins)"),
                    T("Left → right (mirror, deletes on the right)"),
                    T("Right → left (mirror, deletes on the left)"),
                ],
                0,
            ),
            ("check", "content", T("Compare contents instead of dates"), False),
            ("check", "hidden", T("Include hidden files"), OPT["hidden"]),
        ],
        (T("Compare"), T("Cancel")),
        width=70,
    )
    if not v:
        return None
    # realpath follows links, so two different paths to the same folder are recognised. The
    # "/" at the end prevents that /data2 seems to lie inside /data. A folder inside the
    # other would be copied into itself.
    ra, rb = os.path.realpath(a), os.path.realpath(b)
    if ra == rb or ra.startswith(rb.rstrip("/") + "/") or rb.startswith(ra.rstrip("/") + "/"):
        return error(T("The folders are the same, or one is inside the other."))

    def scan(root, task):
        """All files below root, as {relative path: result of os.lstat}.

        Raises OSError if anything can't be read, which stops the whole comparison.
        """
        out = {}

        def fail(e):
            """Called by os.walk for a folder it can't read; by default it would skip that silently."""
            raise e  # an incomplete list would delete files wrongly

        for d, dirs, files in os.walk(root, onerror=fail):
            # Changing the list itself keeps os.walk out of the hidden folders.
            if not v["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            task.status(d)
            # os.walk counts a link to a folder as a folder, but does not go into it.
            for n in files + [n for n in dirs if os.path.islink(os.path.join(d, n))]:
                if v["hidden"] or not n.startswith("."):
                    p = os.path.join(d, n)
                    st = os.lstat(p)
                    # Not devices, pipes and sockets: those can't be copied as a file.
                    if stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
                        out[os.path.relpath(p, root)] = st
        return out

    def work(task):
        """The list for SyncWin: every file that is not the same on both sides."""
        l, r, items = scan(a, task), scan(b, task), []
        for rel in sorted(set(l) | set(r), key=natural):
            x, y = l.get(rel), r.get(rel)
            if x and y:
                p, q = os.path.join(a, rel), os.path.join(b, rel)
                # Links are compared by where they point to. Their times mean nothing, and what is at the
                # other end does not matter; it may not even exist.
                links = [stat.S_ISLNK(s.st_mode) for s in (x, y)]
                if all(links) and os.readlink(p) == os.readlink(q):
                    continue
                # d is how many seconds the left one is newer. Up to 2 seconds counts as the
                # same time, because FAT keeps times in steps of 2 seconds.
                d = x.st_mtime - y.st_mtime
                if any(links):
                    pass  # different: another target, or a link and a file
                elif v["content"]:
                    task.status(rel)
                    if x.st_size == y.st_size and same_content(p, q):
                        continue
                elif abs(d) <= 2 and x.st_size == y.st_size:
                    continue
                # Both ways: the newest wins, and with equal times the user has to decide. For
                # a mirror the direction is fixed: "><"[0] is to the right, [1] to the left.
                act = (">" if d > 2 else "<" if d < -2 else "?") if v["dir"] == 0 else "><"[v["dir"] - 1]
            elif x:
                # Only on the left: copy it, unless the left has to become equal to the right.
                act = "X" if v["dir"] == 2 else ">"
            else:
                act = "x" if v["dir"] == 1 else "<"
            items.append([rel, x, y, act])
        return items

    items = busy(T("Compare"), work)
    if items is None:
        return None
    if not items:
        return message(T("Synchronize"), T("The folders are already the same."))
    win = SyncWin(a, b, items)
    if not modal(win, win.loop):
        return None
    # The job takes pairs of (source, destination); a source of None means: move the
    # destination to the trash. Skipped and undecided items are not in the table.
    pairs = []
    for rel, _, _, act in items:
        l, r = os.path.join(a, rel), os.path.join(b, rel)
        pair = {">": (l, r), "<": (r, l), "x": (None, r), "X": (None, l)}.get(act)
        if pair:
            pairs.append(pair)
    nd = sum(p[0] is None for p in pairs)  # number of files to delete
    # ask() returns the number of the button; 0 is yes. danger warns if files are deleted.
    if (
        not pairs
        or ask(
            T("Synchronize"),
            T("Copy {0} files and move {1} to the trash?").format(len(pairs) - nd, nd),
            danger=bool(nd),
        )
        != 0
    ):
        return None
    return ops.start(ops.Job("sync", LOCAL, [], LOCAL, pairs=pairs))


# ---------------------------------------------------------------- rename


def new_names(names, v):
    """Work out the new names for a rename mask.

    names are the present names. v is the result of the form in multi_rename():

      mask   how the name is built up, with codes such as [N] and [C]
      find   text to replace in the name without extension; empty for nothing
      repl   what to put in its place
      re     find is a regular expression, and repl may refer to its groups
      case   find is case sensitive
      start  first number of the counter; its length is the number of digits
      mode   0 leave the letters, 1 lower case, 2 upper case, 3 only the first a capital

    Returns the new names in the same order. Nothing is renamed or checked here. Raises
    ValueError, re.error or IndexError if something in v is invalid.
    """
    rx = None
    if v["find"]:
        rx = re.compile(v["find"] if v["re"] else re.escape(v["find"]), 0 if v["case"] else re.I)
    # In a replacement a backslash has a special meaning; for plain text it is doubled, which
    # stands for one ordinary backslash.
    rep = v["repl"] if v["re"] else v["repl"].replace("\\", "\\\\")
    start, width = int(v["start"] or 1), len(v["start"] or "1")
    out = []
    for i, n in enumerate(names):
        # Split at the last dot. Nothing before it means a name without a dot, or one such as
        # .bashrc: then all of it is the name and there is no extension.
        root, dot, ext = n.rpartition(".")
        if not root:
            root, dot, ext = n, "", ""
        if rx:
            root = rx.sub(rep, root)

        def sub(m):
            """The text for one code in the mask; m[1] is what is between the brackets."""
            t = m[1]
            if t == "N":
                return root
            if t == "E":
                return ext
            if t == "C":
                return str(start + i).zfill(width)
            if t == "D":
                return time.strftime("%Y-%m-%d")
            # Part of the name, counted from 1: N2 is one character, N2-5 from the second up
            # to and including the fifth, N2- from the second to the end.
            a, _, b = t[1:].partition("-")
            if int(a) < 1:
                raise ValueError(m[0])
            return root[int(a) - 1 : int(b) if b else (len(root) if "-" in t else int(a))]

        # Between square brackets: N with a number and perhaps a dash and a second number, or
        # one of the letters N, E, C, D. Everything is replaced in one go, so codes that
        # happen to be in a file name are not replaced again.
        s = re.sub(r"\[(N\d+(?:-\d*)?|[NECD])\]", sub, v["mask"])
        # The mask "[N].[E]" would leave a dot at the end of a name without one.
        if not dot and s.endswith("."):
            s = s[:-1]
        s = [s, s.lower(), s.upper(), s[:1].upper() + s[1:].lower()][v["mode"]]
        out.append(s)
    return out


def multi_rename(path, names):
    """Rename one or more items in the folder path with a mask, after showing a preview.

    The dialog comes back, with what was typed, until the result is good or the user
    cancels. Returns True if the renaming was started (also if an error came up, which is
    then shown) and False after Cancel. What was renamed can be taken back with Ctrl+Z.
    """
    v = {"mask": "[N].[E]", "find": "", "repl": "", "start": "1", "mode": 0, "re": False, "case": False}
    while True:
        v = form(
            T("Rename: ") + (names[0] if len(names) == 1 else T("{0} items").format(len(names))),
            [
                ("text", T("[N] name  [N1-3] part of name  [E] extension\n[C] counter  [D] date")),
                ("input", "mask", T("Mask:"), v["mask"], "rename"),
                ("input", "find", T("Find in name:"), v["find"], None),
                ("input", "repl", T("Replace with:"), v["repl"], None),
                ("checks", [("re", "Regex", v["re"]), ("case", T("Case sensitive"), v["case"])]),
                ("input", "start", T("Counter starts at (001 = three digits):"), v["start"], None),
                (
                    "radio",
                    "mode",
                    T("Letters:"),
                    [T("Unchanged"), T("lower case"), T("UPPER CASE"), T("First capital")],
                    v["mode"],
                ),
            ],
            (T("Preview"), T("Cancel")),
        )
        if not v:
            return False
        try:
            new = new_names(names, v)
        except (ValueError, re.error, IndexError) as e:
            error(T("Invalid input: {0}").format(e))
            continue
        # todo: the (old, new) pairs that really change. moved: old names that become free.
        todo = [(a, b) for a, b in zip(names, new) if a != b]
        moved = {a for a, _ in todo}
        # New names that can't be used: empty, with a "/" or a zero byte (which no Linux file
        # name can hold), "." or "..", the same for two items, or already used by something
        # that is not renamed itself. lexists also sees a link that points nowhere.
        bad = {
            b
            for _, b in todo
            if not b
            or "/" in b
            or "\0" in b
            or b in (".", "..")
            or new.count(b) > 1
            or (os.path.lexists(os.path.join(path, b)) and b not in moved)
        }
        w = min(34, max(map(len, names)))
        rows = [
            f"{fit(a, w)}  →  {b}" + (T("   ← clashes or is invalid") if a != b and b in bad else "")
            for a, b in zip(names, new)
        ]
        # filt=False: just a list to look at, without a filter to type in.
        i, _ = choose(T("Preview"), rows, footer=T("Enter = run, Esc = adjust"), filt=False)
        if i is None:
            continue
        if bad:
            error(T("Some names are duplicate, already exist or are invalid. Adjust the mask."))
            continue

        # in two steps, so that a→b and b→a work together
        # First everything gets a temporary name, which makes all old names free, and then the
        # new one. os.rename replaces an existing file without asking, so going straight from
        # a to b would lose the old b. The process number keeps the temporary names apart from
        # those of another running copy of the program.
        def rename(a, b):
            """Rename a to b in this folder; an error if b exists, for example since the check above."""
            a, b = os.path.join(path, a), os.path.join(path, b)
            if os.path.lexists(b):
                raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), b)
            os.rename(a, b)

        # steps: every renaming that was carried out, as (from, to).
        temps, steps = [f".qc-rename-{os.getpid()}-{k}" for k in range(len(todo))], []
        try:
            for a, b in [(a, t) for (a, _), t in zip(todo, temps)] + [(t, b) for t, (_, b) in zip(temps, todo)]:
                rename(a, b)
                steps.append((a, b))
        except OSError as e:
            # All or nothing: take back every step, the last one first. That way each name is free again
            # when it is needed. What can't go back keeps the name it has, which is then shown.
            left = []
            for a, b in reversed(steps):
                try:
                    rename(b, a)
                except OSError:
                    left.append(b)
            error("\n".join([T("Renaming failed: {0}").format(e), *left[:8]]))
            return True
        # In the form that undo.py uses; None because no trash is involved.
        undo.add([(os.path.join(path, b), None, os.path.join(path, a)) for a, b in todo])
        return True


# ---------------------------------------------------------------- pack / unpack

# The kinds of archive that can be made; each is also the extension. 7z is offered only if
# that program is installed, the others are made by Python itself; zst needs version 3.14 for that.
PACK = ["zip", "tar.gz", "tar.xz", "tar.zst", "tar", "7z"]


def pack(path, names, dst):
    """Put items of the folder path in a new archive.

    names are the names in path, and dst is the folder proposed for the archive. Returns the
    name of the archive without its folder, so that the panel can put the cursor on it, or
    None if none was made.

    The archive is first written under a temporary name in the folder where it has to come,
    and gets its real name when it is complete. Until then an older archive with the same
    name stays as it was.
    """
    # Proposed name: that of the single item, or else of the folder; "/" has no name.
    base = names[0] if len(names) == 1 else os.path.basename(path) or T("archive")
    can = {"7z": shutil.which("7z"), "tar.zst": sys.version_info >= (3, 14)}
    kinds = [p for p in PACK if can.get(p, True)]
    v = form(
        T("Pack"),
        [
            ("text", T("{0} item(s) from {1}").format(len(names), path)),
            ("input", "name", T("Archive (without extension):"), os.path.join(dst, base), None),
            ("radio", "k", T("Type:"), kinds, 0),
        ],
    )
    if not v or not v["name"]:
        return None
    kind = kinds[v["k"]]
    # A name without a folder ends up in path; join() leaves an absolute one as it is.
    out = os.path.join(path, os.path.expanduser(v["name"]))
    if not out.endswith("." + kind):
        out += "." + kind
    # focus=1 puts the cursor on the second button, so Enter alone does not overwrite.
    if (
        os.path.lexists(out)
        and ask(T("Pack"), T("{0} already exists. Overwrite?").format(out), danger=True, focus=1) != 0
    ):
        return None
    # In the same folder, so that the renaming at the end stays on one disk.
    tmp = os.path.join(os.path.dirname(out), f".qc-{os.getpid()}.{kind}")
    left = []  # what is not in the archive, to tell the user afterwards

    def work(task):
        """Write the archive to tmp and rename it to out; tmp is removed whatever happens."""
        try:
            if kind == "7z":
                # a: add to an archive; -bd: no progress indicator; -spd: take names as they
                # are, without wildcards; --: no more options after this. "./" in front keeps 7z
                # from giving a special meaning to a name that starts with @ (a list of files).
                warn = tempfile.TemporaryFile()
                p = subprocess.Popen(
                    ["7z", "a", "-bd", "-spd", "--", tmp] + [f"./{n}" for n in names],
                    cwd=path,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=warn,
                )
                # Look ten times a second how large the archive is; status() also makes Esc
                # work here. If that ends the loop, 7z must not go on by itself: kill it, and
                # wait() so that no dead process stays behind.
                try:
                    while p.poll() is None:
                        task.status(f"7z: {human(os.path.getsize(tmp)) if os.path.exists(tmp) else ''}")
                        time.sleep(0.1)
                finally:
                    if p.poll() is None:
                        p.kill()
                        p.wait()
                # 0 is good and 1 a warning, about files it could not read; those are named in its
                # messages. The process has its own copy of warn, so read from the start.
                if p.returncode > 1:
                    raise OSError(T("7z returned error code {0}").format(p.returncode))
                if p.returncode:
                    warn.seek(0)
                    left.extend(l for l in warn.read().decode("utf-8", "replace").splitlines() if l.strip())
            elif kind == "zip":
                # The zip format can't hold dates before 1980 or after 2107;
                # strict_timestamps=False takes the nearest possible one instead of failing.
                with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:

                    def add(rel):
                        """Add rel (a path relative to `path`), and for a folder everything in it.

                        A link to a file is stored as the file it points to. Links to folders
                        are not followed, since they could go round in a circle; they are left
                        out, just like broken links, pipes and sockets, and mentioned afterwards.
                        """
                        p = os.path.join(path, rel)
                        task.status(rel)
                        # The new archive may be in one of the folders that are packed.
                        if p == tmp:
                            return
                        if os.path.isdir(p) and not os.path.islink(p):
                            z.write(p, rel)  # the folder itself, so that empty ones are kept too
                            for n in sorted(os.listdir(p)):
                                add(os.path.join(rel, n))
                        elif os.path.isfile(p):
                            z.write(p, rel)
                        else:
                            left.append(rel)

                    for n in names:
                        add(n)
            else:

                def flt(i):
                    """Called by tarfile for each item i (a TarInfo); None leaves it out.

                    Used for showing progress, for Esc, and to leave out the new archive itself.
                    """
                    task.status(i.name)
                    return None if os.path.join(path, i.name) == tmp else i

                # The mode is "w:gz", "w:xz" and so on, from what follows the dot in the kind;
                # for a plain tar that is nothing. tarfile adds folders with their contents and
                # stores links as links.
                with tarfile.open(tmp, "w:" + kind.partition(".")[2]) as t:
                    for n in names:
                        t.add(os.path.join(path, n), n, filter=flt)
            # Replaces an existing archive in one step.
            os.replace(tmp, out)
            return True
        finally:
            # After a success it no longer has this name; this is for errors and Esc.
            if os.path.exists(tmp):
                os.unlink(tmp)

    if not busy(T("Pack"), work):
        return None
    if left:
        more = [f"… +{len(left) - 8}"] if len(left) > 8 else []
        message(T("Pack"), "\n".join([T("Not in the archive:"), *left[:8], *more]))
    return os.path.basename(out)


def unpack(files, dst):
    """Unpack one or more archives; files are their paths and dst is the proposed folder.

    By default each archive gets a new folder of its own. Without that, everything goes into
    the chosen folder, and files that exist there are not overwritten: a tar or zip then
    stops with an error, 7z skips them.

    Returns False if the user cancelled and otherwise True, also after an error or Esc,
    because part of the files may be there by then.
    """
    v = form(
        T("Unpack"),
        [
            ("text", T("{0} archive(s)").format(len(files))),
            ("input", "dir", T("To:"), dst, "dir"),
            ("check", "sub", T("Each in its own folder"), True),
        ],
    )
    if not v or not v["dir"]:
        return False

    def work(task):
        """Unpack the archives one by one into d, the folder for that archive."""
        for f in files:
            # A relative folder is taken from where the archive is.
            d = os.path.join(os.path.dirname(f), os.path.expanduser(v["dir"]))
            if v["sub"]:
                # The name without its extension, and without .tar in front of that: both
                # a.zip and a.tar.gz give "a". If that exists: "a (2)", "a (3)" and so on.
                d = os.path.join(d, re.sub(r"(\.tar)?\.[^.]+$", "", os.path.basename(f)))
                n, base = 2, d
                while os.path.lexists(d):
                    d, n = f"{base} ({n})", n + 1
            os.makedirs(d, exist_ok=True)
            task.status(f)
            low = f.lower()
            # .tar, .tar with one more extension (.tar.gz), or one of the short forms.
            if re.search(r"\.(tar(\.\w+)?|tgz|tbz2?|txz|tzst)$", low):
                with tarfile.open(f) as t:
                    for m in t:
                        task.status(m.name)
                        if not v["sub"] and os.path.lexists(os.path.join(d, m.name)) and not m.isdir():
                            raise OSError(T("{0} already exists; unpack into its own folder").format(m.name))
                        # An archive can't be trusted. The filter "data" refuses names and links
                        # that lead outside d, and device files.
                        t.extract(m, d, filter="data")
            # The contents decide here and not the extension, as many kinds of file are a zip.
            elif zipfile.is_zipfile(f):
                with zipfile.ZipFile(f) as z:
                    for i in z.infolist():
                        task.status(i.filename)
                        if not v["sub"] and not i.is_dir() and os.path.lexists(os.path.join(d, i.filename)):
                            raise OSError(T("{0} already exists; unpack into its own folder").format(i.filename))
                        # extract() itself removes "..", and a "/" at the start, from the name.
                        z.extract(i, d)
            elif shutil.which("7z"):
                # x: unpack with folders; -aos: skip files that exist; -p with nothing after
                # it: an empty password, so that 7z gives an error instead of asking for one;
                # -o: the folder, written without a space in between.
                r = subprocess.run(
                    ["7z", "x", "-aos", "-p", "-o" + d, "--", f],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
                # 1 is only a warning. The end of the messages is the most useful part.
                if r.returncode > 1:
                    raise OSError(r.stderr.strip()[-300:] or T("7z: extraction failed"))
            else:
                raise OSError(T("unknown archive type (install 7zip)"))
        return True

    busy(T("Unpack"), work)
    return True


# ---------------------------------------------------------------- split / join


def split_file(path, dst):
    """Cut a file into parts with the names file.001, file.002 and so on.

    path is the file and dst the proposed folder. The original stays. join_files() puts the
    parts together again, but as they are plain pieces, "cat file.*" does that too. If it is
    stopped halfway, the parts made so far stay behind.
    """
    size = os.path.getsize(path)
    v = form(
        T("Split file"),
        [
            ("text", T("{0} ({1} bytes)").format(os.path.basename(path), commas(size))),
            ("input", "n", T("Size per part (e.g. 100M, 1440K):"), "100M", "split"),
            ("input", "dir", T("To folder:"), dst, "dir"),
        ],
    )
    if not v:
        return
    try:
        n = int(_size(v["n"]))
        parts = -(-size // n)  # rounded up: the last part may be smaller
        # The names have three digits, so 999 is the most; one part would just be a copy.
        if not 1 < parts <= 999:
            raise ValueError(T("that makes {0} parts (2 to 999 is possible)").format(parts))
    except (ValueError, ZeroDivisionError) as e:
        return error(e)
    # A relative folder is taken from where the file is, as in unpack().
    base = os.path.join(os.path.dirname(path), os.path.expanduser(v["dir"]), os.path.basename(path))
    # Check all of them beforehand, so that it does not fail halfway.
    if any(os.path.lexists(f"{base}.{i:03}") for i in range(1, parts + 1)):
        return error(T("Parts with this name already exist."))

    def work(task):
        """Write the parts. Mode "x" fails if a file exists, should one have come up meanwhile."""
        with open(path, "rb") as f:
            for i in range(1, parts + 1):
                with open(f"{base}.{i:03}", "xb") as g:
                    left = n  # bytes that still have to go into this part
                    while left and (b := f.read(min(left, 1 << 20))):
                        g.write(b)
                        left -= len(b)
                        task.status(T("Part {0} of {1}").format(i, parts))
        return True

    if busy(T("Split"), work):
        message(T("Split"), T("{0} parts created.").format(parts))


def join_files(path, dst):
    """Put the parts of a split file together again; path is the first part (*.001).

    dst is the folder proposed for the result. The parts stay. An existing file is never
    overwritten, and an unfinished result is removed.
    """
    # Without the last four characters, ".001". The parts are counted up to the first number
    # that is missing.
    base = path[:-4]
    parts, i = [], 1
    while os.path.exists(f"{base}.{i:03}"):
        parts.append(f"{base}.{i:03}")
        i += 1
    if not path.endswith(".001") or len(parts) < 2:
        return error(T("Put the cursor on the first part (*.001)."))
    out = prompt(T("Join"), T("Join {0} parts into:").format(len(parts)), os.path.join(dst, os.path.basename(base)))
    if not out:
        return
    out = os.path.join(os.path.dirname(path), os.path.expanduser(out))
    if os.path.lexists(out):
        return error(T("{0} already exists.").format(out))

    made = []  # not empty once the new file is there

    def work(task):
        """Copy all parts, one after the other, into the new file."""
        # "x" fails if the file exists; another program can have made it since the question.
        with open(out, "xb") as g:
            made.append(out)
            for p in parts:
                with open(p, "rb") as f:
                    while b := f.read(1 << 20):
                        task.status(p)
                        g.write(b)
        return True

    # Stopped or failed: half a file would look like a good one, so remove it. But only if it is ours.
    if not busy(T("Join"), work) and made and os.path.exists(out):
        os.unlink(out)


# ---------------------------------------------------------------- checksums, sizes, duplicates


def checksums(path, names):
    """Calculate a checksum of the chosen files in the folder path and show the list.

    Folders are passed over. The lines have the same form as the output of sha256sum and
    similar commands (checksum, two spaces, name), so a saved list can be checked with
    their option -c.
    """
    algos = ["sha256", "sha1", "md5", "sha512", "blake2b"]
    i, _ = choose("Checksum", algos)
    if i is None:
        return

    def work(task):
        """The lines of the list, one for each file."""
        out = []
        for n in names:
            p = os.path.join(path, n)
            if not os.path.isfile(p):
                continue
            h = hashlib.new(algos[i])
            with open(p, "rb") as f:
                while b := f.read(1 << 20):
                    h.update(b)
                    task.status(n)
            out.append(f"{h.hexdigest()}  {n}")
        return out

    r = busy("Checksum", work)
    if r:
        view_text(algos[i].upper(), "\n".join(r) + "\n")


def tree_size(path, task):
    """Total size of all files below path.

    This is the sum of the lengths of the files in bytes, not the space they take on disk
    (disk_usage() shows that). Links are not followed. What can't be read is left out
    without a message, and so is a file that disappears in the meantime.
    task.status() gets each folder and raises an exception after Esc.

    A list of folders still to do is used instead of a function that calls itself, so deeply
    nested folders are no problem. scandir already knows for most items whether they are a
    folder, which saves a question to the disk for each.
    """
    total, stack = 0, [path]
    while stack:
        d = stack.pop()
        task.status(d)
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:  # just this one; go on with the rest of the folder
                        pass
        except OSError:
            pass
    return total


def disk_usage(path):
    """Show where the space goes; returns the folder to go to.

    Everything below path is measured once. After that the user can walk through the folders
    without waiting, with the largest items at the top. Returns the folder where F5 was
    pressed, or None if the window was closed or the measuring stopped.
    """
    # cache is {folder: [(name, bytes, is it a folder)]}, sorted from large to small. idx is
    # the row to put the cursor on.
    cache, idx = {}, 0

    def work(task):
        """Fill cache, in two rounds: first read all folders, then add up from the bottom."""
        dev = os.lstat(path).st_dev
        kids = {}  # {folder: ([(file, bytes, False)], [names of subfolders])}
        for d, dirs, files in os.walk(path, topdown=True):
            task.status(d)
            # Stay on this disk and do not follow links: that space does not belong here.
            # Changing the list itself keeps os.walk out of those folders.
            dirs[:] = [n for n in dirs if not os.path.islink(p := os.path.join(d, n)) and device(p) == dev]
            own = []
            for n in files:
                try:
                    # The space really in use on disk; st_blocks always counts blocks of 512
                    # bytes. For a file with holes this is less than its length.
                    own.append((n, os.lstat(os.path.join(d, n)).st_blocks * 512, False))
                except OSError:
                    pass
            kids[d] = (own, list(dirs))
        # A dictionary keeps its order and os.walk gives a folder before what is in it. In
        # reverse, the totals of all subfolders are therefore known when they are needed. A
        # folder that could not be read is not in cache and counts as empty.
        for d in reversed(list(kids)):  # deepest folders first
            own, dirs = kids[d]
            items = own + [(n, sum(i[1] for i in cache.get(os.path.join(d, n), [])), True) for n in dirs]
            cache[d] = sorted(items, key=lambda i: -i[1])
        return True

    if not busy(T("Disk usage"), work):
        return None
    cur = path
    while True:
        items = cache.get(cur, [])
        total = sum(i[1] for i in items) or 1  # not 0, because of the division below
        bw = max(8, min(30, ui.w // 4))  # width of the bars
        # Below the starting point the first row goes back up.
        rows = [("▲ ..")] if cur != path else []
        for n, s, d in items:
            k = round(s / total * bw)
            rows.append(f"{human(s):>8} {s * 100 / total:5.1f}% {'█' * k}{'░' * (bw - k)} {n}{'/' if d else ''}")
        # choose() returns the number of the row (None after Esc) and the key that was used.
        i, k = choose(
            f"{fit_mid(cur, ui.w - 40)} — {human(total)}",
            rows or [T("(empty)")],
            idx,
            ("f5",),
            T("Enter = open, F5 = go here"),
            width=ui.w - 4,
        )
        # Esc goes one folder up, and closes the window at the starting point.
        if i is None:
            if cur == path:
                return None
            cur, idx = os.path.dirname(cur), 0
            continue
        if k == "f5":
            return cur
        # With the row for going up, the items start one row lower.
        if cur != path:
            if i == 0:
                cur, idx = os.path.dirname(cur), 0
                continue
            i -= 1
        # Enter on a folder opens it; on a file nothing happens.
        if items and items[i][2]:
            cur, idx = os.path.join(cur, items[i][0]), 0


def duplicates(path):
    """(paths, paths to select)

    Looks below path for files with the same contents. paths is a list relative to path with
    the copies of one file after each other, the groups with the largest files first. The
    second value is the set of all copies except the first of each group, ready to be
    deleted by the user. Returns None if there is nothing to show, if the user stops, or if the
    answer to the question at the end is no.
    """

    def digest(p, n, task):
        """Checksum of the first n bytes of the file p. Raises OSError if it can't be read."""
        h = hashlib.blake2b()
        with open(p, "rb") as f:
            left = n
            while left and (b := f.read(min(left, 1 << 20))):
                h.update(b)
                left -= len(b)
                task.status(p)
        return h.digest()

    def work(task):
        """[(size, [paths])], a group for each set of equal files.

        Three steps, each on what is left from the one before, so that little has to be read:
        the same size, then the same first 4096 bytes, and then the same contents.
        """
        # {size: {(disk, inode): path}}. Names with the same inode are hard links: one file on
        # disk with several names, so removing one saves nothing. Only one name is kept. Empty
        # files are all equal, but take no space, and are left out.
        sizes = {}
        for d, dirs, files in os.walk(path):
            if not OPT["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            # Data of the kernel and not files on disk, as in find().
            if d == "/":
                dirs[:] = [n for n in dirs if n not in ("proc", "sys")]
            task.status(d)
            for n in files:
                p = os.path.join(d, n)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode) and st.st_size:
                    sizes.setdefault(st.st_size, {}).setdefault((st.st_dev, st.st_ino), p)
        groups = []
        for size, m in sorted(sizes.items(), reverse=True):
            # g is a list of groups, at first one group with all files of this size. In each of
            # the two rounds every group is split up by checksum.
            g = [list(m.values())]
            for n in (4096, size):
                nxt = []
                for ps in g:
                    by = {}  # {checksum: [paths]}
                    # A file on its own has no copy and need not be read.
                    for p in ps if len(ps) > 1 else ():
                        try:
                            by.setdefault(digest(p, n, task), []).append(p)
                        except OSError:
                            pass
                    nxt += [x for x in by.values() if len(x) > 1]
                g = nxt
            # The shortest path comes first and so is the one that is not selected; with equal
            # lengths the alphabet decides.
            groups += [(size, sorted(x, key=lambda p: (len(p), p))) for x in g]
        return groups

    g = busy(T("Duplicate files"), work)
    if g is None:
        return None
    if not g:
        return message(T("Duplicate files"), T("No duplicate files found."))
    # One copy of each group is needed; the others are a waste.
    waste = sum(s * (len(ps) - 1) for s, ps in g)
    if (
        ask(
            T("Duplicate files"),
            T(
                "{0} groups, {1} wasted in total. Show them in the panel, with every copy except the first selected?"
            ).format(len(g), human(waste)),
        )
        != 0
    ):
        return None
    rel = [[os.path.relpath(p, path) for p in ps] for _, ps in g]
    return [p for ps in rel for p in ps], {p for ps in rel for p in ps[1:]}


# ---------------------------------------------------------------- attributes, links, system


def attributes(path, entries):
    """Mode, owner and time of the selected files.

    path is the folder and entries the chosen items of the panel, at least one. The dialog
    shows the values of the first. Returns True if something was carried out, also if some
    files gave an error (those are shown), and False after Cancel or invalid input.

    Owner and time are only changed if the user changed that field. The mode is set if it
    was changed. If nothing at all was changed, OK gives all of several items, or everything in
    subfolders, the mode in the dialog; so that is how to make them all the same as the first.
    """
    e = entries[0]
    # stat follows a link to the file itself; for a broken link only the link is there. The owner is
    # always that of the link itself (own), because that is what will be changed; see one() below.
    own = os.lstat(os.path.join(path, e.name))
    st = own if e.broken else os.stat(os.path.join(path, e.name))
    m = st.st_mode
    # The mode has three groups of three bits. The number says how far to shift a group: the
    # owner's bits are the highest.
    bits = [(T("Owner"), 6), (T("Group"), 3), (T("Others"), 0)]
    items = [("text", e.name if len(entries) == 1 else T("{0} items (values of {1})").format(len(entries), e.name))]
    # Three check boxes a line. The keys are "6r", "6w", "6x", "3r" and so on: the shift and
    # the letter. Read is 4, write 2 and execute 1. The name of the group is only put in front
    # of the first box. >> goes before &, so this is (m >> sh) & b.
    for name, sh in bits:
        items.append(
            (
                "checks",
                [
                    (f"{sh}{c}", f"{name + ' ' if c == 'r' else ''}{l}", m >> sh & b)
                    for c, b, l in (("r", 4, T("read")), ("w", 2, T("write")), ("x", 1, T("execute")))
                ],
            )
        )
    # The special bits: setuid and setgid run a program as its owner or group (setgid on a
    # folder passes its group on to new files), sticky lets only the owner of a file delete it.
    items += [
        ("checks", [("suid", "setuid", m & 0o4000), ("sgid", "setgid", m & 0o2000), ("st", "sticky", m & 0o1000)]),
        ("input", "own", T("Owner:group"), f"{owner(own.st_uid)}:{owner(own.st_gid, True)}", None),
        ("input", "time", T("Modified:"), when(st.st_mtime, "%Y-%m-%d %H:%M:%S"), None),
        ("check", "rec", T("Everything in subfolders too"), False),
    ]
    # What was filled in for owner and time (field 3 of the tuple is the first value), to see
    # afterwards whether the user changed it.
    old_own, old_time = items[-3][3], items[-2][3]
    v = form(T("Attributes"), items, width=66)
    if not v:
        return False
    # Put the mode together again from the check boxes; a box counts as 0 or 1.
    mode = sum(b << sh for _, sh in bits for c, b in (("r", 4), ("w", 2), ("x", 1)) if v[f"{sh}{c}"])
    mode |= v["suid"] * 0o4000 | v["sgid"] * 0o2000 | v["st"] * 0o1000
    # -1 is how chown is told to leave the user or group as it is; mt None leaves the time.
    uid = gid = -1
    mt = None
    try:
        if v["own"] != old_own:
            # "user:group", each a name or a number; an empty one stays as it is. Element 2 of
            # both database entries is the number.
            u, _, g = v["own"].partition(":")
            uid = -1 if not u else int(u) if u.isdigit() else pwd.getpwnam(u)[2]
            gid = -1 if not g else int(g) if g.isdigit() else grp.getgrnam(g)[2]
        if v["time"] != old_time:
            mt = time.mktime(time.strptime(v["time"], "%Y-%m-%d %H:%M:%S"))
    except (KeyError, ValueError) as x:  # KeyError: no such user or group
        error(T("Invalid value: {0}").format(x))
        return False
    # S_IMODE leaves only the permission bits of m, without the bits for the kind of file.
    # Changing only the owner or the time must not give other files the mode of the first one.
    chmod = mode != stat.S_IMODE(m) or uid == gid == -1 and mt is None

    def work(task):
        """Change everything; returns the errors as a list of texts, so one failure stops nothing."""
        errs = []

        def one(p, top):
            """Change one item. top: chosen by the user, and not found in a subfolder.

            For a link found in a subfolder only the owner is changed, that of the link itself.
            Mode and time would go to the file it points to, which may be somewhere else
            entirely. For a chosen link that is what the dialog showed, so there it is done.
            The owner is that of the link itself for a chosen link too, also in the dialog.
            """
            task.status(p)
            link = os.path.islink(p)
            try:
                # The owner first: Linux removes setuid and setgid from a file when its owner
                # changes, and the chmod after it puts them back. If the mode is not set (see chmod
                # above), a chosen file gets its own mode back, as the dialog showed those bits. In
                # subfolders they stay away: there a program would silently get the rights of the
                # new owner.
                if uid >= 0 or gid >= 0:
                    old = stat.S_IMODE(os.lstat(p).st_mode)
                    os.chown(p, uid, gid, follow_symlinks=False)
                    if top and not link and not chmod and stat.S_IMODE(os.lstat(p).st_mode) != old:
                        os.chmod(p, old)
                if chmod and not (link and not top):
                    mm = mode
                    if not top and not os.path.isdir(p):  # don't give every file the folders' x bit
                        # 0o111 is execute for owner, group and others. A file that nobody could
                        # execute stays that way.
                        if os.stat(p).st_mode & 0o111 == 0:
                            mm &= ~0o111
                    os.chmod(p, mm)
                if mt is not None and not (link and not top):
                    os.utime(p, (mt, mt))  # time of last access and of modification
            except OSError as x:
                errs.append(f"{p}: {x.strerror}")

        for e in entries:
            p = os.path.join(path, e.name)
            # From the bottom up, and the folder itself last: without its x bit a folder can't
            # be entered any more, so what is in it has to be done before.
            if v["rec"] and e.realdir:
                for d, dirs, files in os.walk(p, topdown=False):
                    for n in files + dirs:
                        one(os.path.join(d, n), False)
            one(p, True)
        return errs

    errs = busy(T("Attributes"), work)
    # No more than 8 lines, so that the message fits on the screen.
    if errs:
        error("\n".join(errs[:8]) + (T("\n… and {0} more").format(len(errs) - 8) if len(errs) > 8 else ""))
    return True


def make_link(src, dst):
    """Make a symbolic or hard link; src is the proposed target and dst the proposed name.

    The target of a symbolic link is stored exactly as typed. It may be relative, and is then
    taken from the folder of the link, and it does not have to exist. A hard link is a second
    name for the same file and is only possible on the same disk. An error is shown; there is
    no return value.
    """
    v = form(
        T("Create link"),
        [
            ("input", "t", T("Points to:"), src, None),
            ("input", "n", T("Name of the link:"), dst, None),
            ("radio", "k", "", [T("Symbolic link"), T("Hard link")], 0),
        ],
    )
    if v and v["t"] and v["n"]:
        try:
            # Both functions take (target, name of the link).
            (os.link if v["k"] else os.symlink)(v["t"], os.path.expanduser(v["n"]))
        except OSError as e:
            error(T("Creating the link failed: {0}").format(e.strerror))


def mounts():
    """[(mount point, device, type)] of real disks.

    type is that of the file system, such as "ext4". Used for the list of drives and for the
    disks in the system screen (monitor.py). Network disks and a tmpfs such as /tmp count
    too, because they can hold files of the user. If the list can't be read, the result is
    just "/", without device and type.
    """
    out, seen = [], set()
    system = ("/proc", "/sys", "/dev", "/run/credentials", "/snap", "/var/lib")
    try:
        # The kernel's own list of what this process sees as mounted. Each line has the device,
        # the mount point, the type, and then options that are not needed here.
        with open("/proc/self/mounts") as f:
            for l in f:
                dev, mp, typ = l.split()[:3]
                # Fields are separated by spaces, so a space in a name is written as \040: a
                # backslash and three octal digits. Turn those back into characters.
                mp = re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), mp)
                # Keep it if all of these hold:
                #  - it is a device, a network disk (nfs, cifs, sshfs), a tmpfs, zfs, or 9p and
                #    virtiofs, which virtual machines use to share folders
                #  - it is not in a place that belongs to the system; the "/" keeps a folder such as
                #    /development out of that
                #  - it is not a tmpfs below /run, where programs keep their own data
                #  - nothing with this mount point is in the list yet
                #  - it is a folder that can be seen; containers also mount single files
                if (
                    (
                        dev.startswith("/dev/")
                        or typ in ("nfs", "nfs4", "cifs", "fuse.sshfs", "tmpfs", "9p", "virtiofs", "zfs")
                    )
                    and not (mp + "/").startswith(tuple(s + "/" for s in system))
                    and (typ != "tmpfs" or not mp.startswith("/run"))
                    and mp not in seen
                    and os.path.isdir(mp)
                ):
                    seen.add(mp)
                    out.append((mp, dev, typ))
    except OSError:
        out.append(("/", "", ""))
    return out
