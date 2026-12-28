"""File panels: views, sorting, selecting, tabs, tree.

A Panel shows the folder of its active Tab. It doesn't care whether that folder is on
disk, in a zip or on another computer: it only talks to the tab's file system (vfs.py).

Main ideas:

  Tab       what has to be remembered for each tab: file system, folder, cursor, sorting,
            view, filter, selection and the history for Alt+Left/Right. It holds no files.
  Panel     one half of the screen: a list of tabs, the number of the active one, and the
            entries (vfs.Entry objects) that were last read for that tab. The fields of the
            active tab can be used as if they are fields of the panel itself: panel.path is
            panel.tabs[panel.t].path. That keeps the rest of the program free of tabs.
  DirTree   the folder tree, used by the tree view and by the window of Alt+F10.

A panel has six views ("modes", see MODES). Three of them are lists of files: full, brief
and long. The other three show something about the other panel: info, tree and quick view.

app.py owns the two panels. It calls draw() for every screen, sends keys to move() and
search(), and starts the work on what chosen() returns. Panels only change what is shown:
copying and deleting is done in ops.py. Everything here runs in the main thread, because
drawing with curses may only be done there; only the git marks are read in the background
(git.py), and they appear in the next drawing after they are ready.

Names are the link between two readings of a folder. Cursor and selection are put back by
name and not by position, so they stay on the same files when others come or go.
"""

import fnmatch
import grp
import os
import posixpath
import pwd
import re
import stat

from . import git
from .i18n import T
from .term import commas, cut, fit, fit_mid, human, swidth, ui, when
from .vfs import CBM, LOCAL, SEVEN, TAR, ZIP, Entry, Results, SudoFS

# Extensions (without dot, in lower case) that decide the colour of an ordinary file, see
# Panel.style(). MEDIA: pictures, sound and video. "sid" and "mod" are music of old computers.
MEDIA = set("jpg jpeg png gif webp svg bmp ico tif tiff mp3 ogg flac wav m4a opus mp4 mkv webm avi mov sid mod".split())
# SOURCE: program code, web pages, and data or settings in text form.
SOURCE = set("py c h cpp hpp rs go js ts java sh pl rb php lua asm s bas html css json yaml yml toml sql md".split())
# ARCH: archives and disk images. Office documents are technically zip files, but a user sees
# them as documents, so they don't get the archive colour. gz, bz2, xz and zst are single
# compressed files; they are not in the sets of vfs.py because they can't be entered as a folder.
ARCH = (ZIP - {"docx", "xlsx", "pptx", "odt", "ods", "odp"}) | TAR | SEVEN | CBM | {"gz", "bz2", "xz", "zst"}

# Sort orders as (code, English name). The code is stored in Tab.sort and in state.json; the name
# is translated with T() at the moment it is shown. The menu in app.py links this same sequence to
# the keys Ctrl+F3 to Ctrl+F7.
SORTS = [("name", "Name"), ("ext", "Extension"), ("time", "Time"), ("size", "Size"), ("none", "Unsorted")]
# Views as (code, English name). The first three are lists of files, see Panel.is_list.
MODES = [
    ("full", "Full"),
    ("brief", "Brief"),
    ("long", "Long"),
    ("info", "Info"),
    ("tree", "Tree"),
    ("quick", "Quick view"),
]
# Settings that count for all panels: show names that start with a dot, and put folders before
# files. app.py fills this from state.json. The dictionary is changed in place and never replaced,
# so every module that has imported it sees a change at once.
OPT = {"hidden": False, "dirsfirst": True}
# (number, is it a group) -> name, so that a user or group is looked up only once; see owner().
_names = {}


def natural(s):
    """Sort key that puts "file2" before "file10", without looking at upper or lower case.

    The name is split into pieces of text and pieces of digits, and each piece becomes a
    tuple (kind, length, text): (0, number of digits, digits) for digits and (1, 0, text) for text. A
    number is thus only compared with a number. Without zeros in front, the one with more digits is
    the larger, and with equally many the order of the digits decides. int() is not used, because it
    refuses numbers of more than 4300 digits, which can occur in a name with a long path.
    Because the group in the pattern is a capturing one, re.split() also returns the digits
    themselves. The result always starts with text, if need be the empty string.
    """
    out = []
    for i, p in enumerate(re.split(r"([0-9]+)", s.lower())):
        # Text and digits take turns, so every second piece is a number.
        digits = p.lstrip("0")
        out.append((0, len(digits), digits) if i % 2 else (1, 0, p))
    return out


def owner(i, group=False):
    """Name of user number i, or of group number i if group is True.

    A file system that knows only names (tar, SSH) puts a string in Entry.uid and Entry.gid;
    that is returned as it is. A number without a name, for example of a removed account or of
    a disk from another computer, is shown as the number.
    """
    if isinstance(i, str):
        return i
    k = (i, group)
    # Looking up can be slow when accounts are on a server, and this is called for every line on
    # every drawing; hence the cache.
    if k not in _names:
        try:
            _names[k] = grp.getgrgid(i)[0] if group else pwd.getpwuid(i)[0]
        except KeyError:
            _names[k] = str(i)
    return _names[k]


def date(t, long=False):
    """Time t (seconds since 1970) as local date: "31-12-26", or with long=True "31-12-2026 23:59".

    A time that can't be converted gives "?".
    """
    return when(t, "%d-%m-%Y %H:%M" if long else "%d-%m-%y")


def start_folder():
    """The folder that the program was started in, or the home folder if that has been deleted."""
    try:
        return os.getcwd()
    except OSError:
        return os.path.expanduser("~")


def match(name, masks):
    """True if name matches one of the wildcard masks, such as "*.py;*.md".

    masks is separated by ; or , and spaces around a mask don't count. Empty masks are skipped,
    so an empty string matches nothing. Upper and lower case are the same. Both sides are made
    lower case here, because fnmatch itself does tell them apart on Linux.
    """
    return any(fnmatch.fnmatch(name.lower(), m.strip().lower()) for m in re.split(r"[;,]", masks) if m.strip())


class Tab:
    """What a tab remembers: folder, cursor, sorting, selection and history.

    The files themselves are not kept here: only the active tab is on the screen, and Panel reads
    the folder again when another tab becomes active.
    """

    def __init__(self, fs=LOCAL, path="/"):
        """A new tab at folder path of file system fs, with the default view and sorting."""
        # The file system (vfs.FS) and the folder in it; always an absolute path with "/".
        self.fs, self.path = fs, path
        # cur: index in Panel.entries of the entry under the cursor. top: index of the first visible one.
        self.cur = self.top = 0
        # sort: a code from SORTS. rev: sorted the other way round. mode: a code from MODES.
        # mask: filter such as "*.py;*.md"; only matching files are shown, "" shows everything.
        self.sort, self.rev, self.mode, self.mask = "name", False, "full", ""
        # Names of the selected entries. Names and not entries, because each reading makes new entries.
        self.sel = set()
        # History for Alt+Left and Alt+Right: lists of (fs, path, name under the cursor), newest last.
        self.back, self.fwd = [], []


class Panel:
    """One side of the screen.

    It holds the tabs, the entries that were read for the active tab, and what is needed to draw
    them. Methods that go to another folder raise OSError if that fails; the caller shows it.
    """

    def __init__(self, tabs, active=0):
        """tabs is a list with at least one Tab; active is the index of the one to show.

        Nothing is read here: load() does that, so that the program can first finish starting up.
        """
        # All tabs, and the index of the active one.
        self.tabs, self.t = tabs, active
        # entries: the vfs.Entry objects on screen, sorted and filtered, usually with ".." first.
        # err: why the folder could not be read, or "".
        # stamp: modification time of the folder when it was read, see _stamp().
        # tree: the DirTree of the tree view; made when it is first drawn.
        self.entries, self.err, self.stamp, self.tree = [], "", None, None
        # None means that quick search is off; "" means that it is on and nothing has been typed yet.
        self.qs = None  # quick search text
        # Place on the screen as (first row, first column, height, width). App.draw() sets it before each
        # drawing; the values here only count until then.
        self.rect = (1, 0, 10, 40)
        # The column titles as they were last drawn: (first column, sort order that a click chooses, or ""
        # for none). App.mouse() uses it; it is not kept up to date in brief view, which has no titles.
        self.heads = []
        # What quick view shows now, together with the key that tells which file it belongs to. The
        # second part is an open Viewer, or a text if there is nothing to show. None = not made yet.
        self.quick = None  # (key, Viewer or text)

    # expose the tab's fields as if they belong to the panel
    def __getattr__(self, n):
        """Read a field of the active tab as if it is a field of the panel.

        Python only calls this if the panel has no such attribute itself, so ordinary attributes and
        methods cost nothing extra. The names must be the same as in __setattr__.
        """
        if n in ("fs", "path", "cur", "top", "sort", "rev", "mode", "mask", "sel", "back", "fwd"):
            return getattr(self.tabs[self.t], n)
        raise AttributeError(n)

    def __setattr__(self, n, v):
        """Write the same fields to the active tab; everything else to the panel itself.

        Python calls this for every assignment. object.__setattr__ does the normal assignment; a plain
        "self.x = v" in here would call this method again without end.
        """
        if n in ("fs", "path", "cur", "top", "sort", "rev", "mode", "mask", "sel", "back", "fwd"):
            setattr(self.tabs[self.t], n, v)
        else:
            object.__setattr__(self, n, v)

    @property
    def is_list(self):
        """True if the panel shows files, so that it has a cursor and a selection to work with."""
        return self.mode in ("full", "brief", "long")

    @property
    def entry(self):
        """The entry under the cursor, or None if the list is empty."""
        return self.entries[self.cur] if 0 <= self.cur < len(self.entries) else None

    def full(self, e=None):
        """Full path of entry e, or of the entry under the cursor. In an empty panel: the folder itself.

        The path is one inside self.fs. For ".." the result ends in "/..", it is not worked out.
        """
        e = e or self.entry
        return self.fs.join(self.path, e.name) if e else self.path

    def _stamp(self):
        """A number that changes when the folder changes, to notice changes by other programs.

        It is the modification time of the folder in nanoseconds; that changes when a name is added,
        removed or renamed in it, not when the contents of a file change. App.tick() compares it
        regularly with the one from the last reading. None means that this panel is not watched:
        archives, search results, SSH and root, where looking would be pointless or slow. -1 means that
        the folder can't be reached (any more).
        """
        # vfs.Results is a subclass of Local, so comparing the exact type leaves search results out.
        if not self.fs.local or type(self.fs) is not type(LOCAL):
            return None
        try:
            return os.stat(self.path).st_mtime_ns
        except OSError:
            return -1

    def load(self, focus=None):
        """Read the folder again; keep cursor and selection.

        focus is the name to put the cursor on; without it the cursor stays on the same name. If the
        folder can't be read there is no exception: the panel is empty and self.err says why. A local
        folder that no longer exists is replaced by the nearest one above it that does.
        """
        if focus is None and self.entry:
            focus = self.entry.name
        # Sizes of folders that the user had calculated (name -> (time, size)) survive a new reading, as
        # long as the time of the folder is the same. Calculating them again could take minutes.
        sizes = {e.name: (e.mtime, e.dirsize) for e in self.entries if e.dirsize is not None}
        self.err = ""
        # Repeats only after going up from a folder that has disappeared.
        while True:
            # Before reading, not after: a change made during the reading then gives a different stamp at
            # the next check, and the folder is read once more. The other way round it would be missed.
            self.stamp = self._stamp()
            try:
                ent = self.fs.list(self.path)
                break
            except OSError as e:
                # The folder was deleted or renamed, or its disk was removed. Go one up, with the lost name as
                # focus. "/" always exists, so this ends there at the latest.
                if self.fs.local and not os.path.isdir(self.path) and self.path != "/":
                    focus, self.path = os.path.basename(self.path), os.path.dirname(self.path) or "/"
                    continue
                # Anything else, such as no permission: show the reason in an empty panel.
                self.err, ent = e.strerror or str(e), []
                break
        # Hide dot files only on the ordinary disk (also as root). In archives and over SSH they stay
        # visible, and in search results too: the user has asked for those. Results is local but has a
        # parent, the plain disk has none.
        if not OPT["hidden"] and (self.fs.local and not self.fs.parent or isinstance(self.fs, SudoFS)):
            ent = [e for e in ent if not e.name.startswith(".")]
        # The filter counts for files only; folders stay, so that one can still walk through them.
        if self.mask:
            ent = [e for e in ent if e.isdir or match(e.name, self.mask)]
        for e in ent:
            # Put back the calculated folder sizes.
            if e.name in sizes and sizes[e.name][0] == e.mtime:
                e.dirsize = sizes[e.name][1]
        self.entries = ent
        self.order()
        # ".." where there is something above: a folder, or the place where this archive was opened.
        if self.path != "/" or self.fs.parent:
            self.entries.insert(0, Entry("..", isdir=True))
        # What is gone or filtered away can't be selected any more. Otherwise a later action could
        # work on names that the user doesn't see.
        self.sel &= {e.name for e in ent}
        self.goto(focus)
        # Start reading the git marks in the background; they appear when git is ready.
        if self.fs is LOCAL:
            git.refresh(self.path)

    def order(self):
        """Sort the entries. Ties are always in order of name.

        ".." is kept apart and always comes first. This relies on Python's sort being stable: entries
        that are equal for the key keep their order, also with reverse=True. So sorting by the least
        important thing first and the most important last gives the right result. For "ext" the name is
        part of the key itself, so there "reverse" turns the names around as well. Search results keep
        the order in which the search delivered them, whatever the panel's sorting is; only "none" in
        reverse turns them around.
        """
        ent = [e for e in self.entries if e.name != ".."]
        up = [e for e in self.entries if e.name == ".."]
        key = {
            "name": lambda e: natural(e.name),
            "ext": lambda e: (e.ext, natural(e.name)),
            # Minus, so that the newest and the largest come first without "reverse".
            "time": lambda e: -e.mtime,
            # This reads as: (dirsize or 0) if it is a folder, else size. A folder counts for its
            # calculated size, or 0 if that is not known.
            "size": lambda e: -(e.dirsize or 0 if e.isdir else e.size),
            # There is no "none" in the dictionary, so for that key is None: no sorting.
        }.get("none" if isinstance(self.fs, Results) else self.sort)
        if key:
            # First by name, so that equal times or sizes are listed by name.
            if self.sort != "name":
                ent.sort(key=lambda e: natural(e.name))
            ent.sort(key=key, reverse=self.rev)
        # Unsorted: the order in which the entries are now, which after load() is that of the file system.
        elif self.rev and self.sort == "none":
            ent.reverse()
        # Last, so it is the most important: False (a folder) sorts before True. The order within the
        # folders and within the files is left alone.
        if OPT["dirsfirst"] and not isinstance(self.fs, Results):
            ent.sort(key=lambda e: not e.isdir)
        self.entries = up + ent

    def set_sort(self, s):
        """Sort by s, a code from SORTS. The same one again turns the order around.

        The cursor stays on the same entry. The folder is only read again for "none", because the order
        of the disk itself is lost after sorting.
        """
        name = self.entry.name if self.entry else None
        self.rev = not self.rev if self.sort == s else False
        self.sort = s
        if s == "none":
            return self.load(name)
        self.order()
        self.goto(name)

    def goto(self, name):
        """Put the cursor on the entry with this name. True if it was found.

        If not (also with None) the cursor stays at the same position in the list, but never past the
        end. After deleting a file the cursor is then at the one that took its place.
        """
        for i, e in enumerate(self.entries):
            if e.name == name:
                self.cur = i
                return True
        self.cur = max(0, min(self.cur, len(self.entries) - 1))
        return False

    def cd(self, path, fs=None, focus=None, hist=True):
        """Go to another folder. If it can't be read, everything stays as it was.

        path   folder to go to, absolute within its file system
        fs     file system to go to; None = stay in the present one
        focus  name to put the cursor on
        hist   False: don't put this step in the history (used by travel() itself)

        Raises OSError with a text for the user. The old situation is put back first, so the user never
        ends up in an empty panel without a way back.
        """
        fs = fs or self.fs
        # Check this first: load() would silently go to a folder above when this one doesn't exist.
        # lexists() is also true for a link to nowhere, so that counts as "not a folder".
        if fs is LOCAL and not os.path.isdir(path):
            raise OSError(T("this folder does not exist") if not os.path.lexists(path) else T("this is not a folder"))
        # What is needed to come back: this goes into the history as well.
        old = (self.fs, self.path, self.entry.name if self.entry else None)
        # And this only to undo a failed step.
        oldent = (self.cur, self.top, self.entries, self.sel)
        # The same folder: just read it again, keep the selection, and add nothing to the history.
        if (fs, path) == old[:2]:
            return self.load(focus)
        self.fs, self.path, self.sel, self.cur, self.top = fs, path, set(), 0, 0
        # Empty, because load() would otherwise use the old entries for cursor and folder sizes.
        self.entries = []
        self.load(focus)
        # load() reports a problem in self.err. Go back, and turn it into an exception.
        if self.err:
            err = self.err
            self.fs, self.path = old[:2]
            self.cur, self.top, self.entries, self.sel = oldent
            self.err = ""
            raise OSError(err)
        if hist:
            # Keep the last 50 steps. After a new step there is no "forward" any more, as in a browser.
            self.back.append(old)
            del self.back[:-50]
            self.fwd.clear()

    def travel(self, d):
        """One step through the history: d < 0 is back (Alt+Left), otherwise forward (Alt+Right).

        The present place moves to the other list, so that the step can be reversed. Nothing happens
        if there is no history on that side. The step goes with hist=False, because cd() would add it to
        the history again and clear the way forward. Raises OSError if the folder can't be opened.
        """
        src, dst = (self.back, self.fwd) if d < 0 else (self.fwd, self.back)
        if src:
            fs, path, name = src.pop()
            here = (self.fs, self.path, self.entry.name if self.entry else None)
            self.cd(path, fs, name, False)
            # Only now: a folder that is gone just disappears from the history.
            dst.append(here)

    def up(self):
        """Go to the folder above, with the cursor on the folder we came from.

        At the top of an archive or another computer it returns to where that was opened: fs.parent is
        (file system, folder, name to put the cursor on). Search results have no levels, so there it
        always goes back to the panel from before the search. At "/" of the disk nothing happens.
        """
        if self.path == "/" or (self.fs.parent and self.fs.local):
            if self.fs.parent:
                fs, path, name = self.fs.parent
                self.cd(path, fs, name)
        else:
            self.cd(posixpath.dirname(self.path), focus=posixpath.basename(self.path))

    def chosen(self):
        """Selected entries, or else the one under the cursor.

        This is what nearly every command works on. The selection comes in the order of the panel. The
        result is empty if the panel is empty or the cursor is on ".."; ".." itself is never returned, so
        that no command can hit the folder above by accident.
        """
        r = [e for e in self.entries if e.name in self.sel]
        e = self.entry
        return r or ([e] if e and e.name != ".." else [])

    def toggle(self, i=None):
        """Select entry number i, or the one under the cursor, or undo that if it was selected.

        ".." can't be selected. ^= is the symmetric difference: it adds the name or removes it.
        """
        e = self.entries[self.cur if i is None else i] if self.entries else None
        if e and e.name != "..":
            self.sel ^= {e.name}

    # ---- navigation
    @property
    def rows(self):
        """Number of lines with files.

        The height minus: the upper and lower border, the line with column titles, the line between
        list and status, and the status line. Brief view has no column titles, so it has one more.
        """
        return max(1, self.rect[2] - (5 if self.mode != "brief" else 4))

    @property
    def cols(self):
        """Number of columns with names: one for every 18 positions in brief view, otherwise 1."""
        return max(1, (self.rect[3] - 2) // 18) if self.mode == "brief" else 1

    def move(self, k):
        """Move the cursor for key k. True if this was a key for moving, even at the end of the list.

        False leaves the key to someone else; see App.key(). Left and right only count in brief view,
        where they go one column aside, which is as many entries as there are rows.
        """
        n, page = len(self.entries), self.rows * self.cols
        c = self.cur
        if k == "up":
            c -= 1
        elif k == "down":
            c += 1
        elif k == "pgup":
            # One line less than a page, so that one line stays in view as a point of reference.
            c -= page - 1 if page > 1 else 1
        elif k == "pgdn":
            c += page - 1 if page > 1 else 1
        elif k == "left" and self.mode == "brief":
            c -= self.rows
        elif k == "right" and self.mode == "brief":
            c += self.rows
        elif k == "home":
            c = 0
        elif k == "end":
            c = n - 1
        else:
            return False
        # In an empty panel n - 1 is -1; max() then makes it 0.
        self.cur = max(0, min(n - 1, c))
        return True

    def search(self, text, d=0):
        """Quick search: put the cursor on the next name with text in it. True if there is one.

        d is where to start: 0 = at the cursor itself (while typing, so that the cursor stays put as
        long as it matches), 1 = the next one below, -1 = the next one above. The search goes round past
        the end. Upper and lower case are the same. A name that starts with the text goes before one that
        only contains it, also if the latter is nearer; hence two rounds.
        """
        n = len(self.entries)
        t = text.lower()
        for want in (lambda s: s.startswith(t), lambda s: t in s):
            for i in range(n):
                # Position of the i-th entry to look at, counting down or up, and round past the ends.
                j = (self.cur + d + (i if d >= 0 else -i)) % n
                if self.entries[j].name != ".." and want(self.entries[j].name.lower()):
                    self.cur = j
                    return True
        return False

    def hit(self, k):
        """Index of the entry under the mouse, or None if there is none. k is a term.Mouse.

        It reverses the calculation in draw_list(): the row, then in brief view the column as well.
        """
        y, x, h, w = self.rect
        # Row within the list: below the border, and in most views below the column titles.
        r = k.y - y - (2 if self.mode != "brief" else 1)
        if not 0 <= r < self.rows:
            return None
        i = self.top + r
        if self.mode == "brief":
            # The width is divided evenly over the columns; each column holds self.rows entries. A click
            # on the left or right border counts for the first or last column.
            i += max(0, min(self.cols - 1, (k.x - x - 1) * self.cols // (w - 2))) * self.rows
        return i if 0 <= i < len(self.entries) else None

    # ---- drawing
    # The marks come from git.py: M changed, + new, ! conflict, · ignored. The values are style names
    # from the themes in term.py.
    MARKS = {"M": "sel", "+": "exec", "!": "bad", "·": "dim"}  # colours of the git marks

    def style(self, e, on, active):
        """Style name (see the themes in term.py) for entry e.

        on = the cursor is on it, active = this panel has the keyboard. The first rule that fits wins:
        the cursor before the selection, and the state of the file before its type. In the panel without
        keyboard the cursor is not drawn, so there is never doubt about which panel is active.
        """
        s = e.name in self.sel
        if on and active:
            return "cursel" if s else "cur"
        if s:
            return "sel"
        if e.broken:
            return "bad"
        if e.isdir:
            return "dir"
        if e.islink:
            return "link"
        x = e.ext
        if x in ARCH:
            return "arch"
        # 0o111 are the three execute bits: owner, group and others.
        if stat.S_ISREG(e.mode) and e.mode & 0o111:
            return "exec"
        return "media" if x in MEDIA else "src" if x in SOURCE else "panel"

    @staticmethod
    def size(e, w=9):
        """Text for the size column, for a column of w wide.

        A folder shows <SUB-DIR> until its size has been calculated, and then that size. A link to a
        folder shows <-LINK-->. A number that doesn't fit is shortened to a form such as "12.3 G".
        """
        if e.name == "..":
            return "<UP--DIR>"
        if e.isdir:
            if e.dirsize is None:
                return "<-LINK-->" if e.islink else "<SUB-DIR>"
            n = e.dirsize
        else:
            n = e.size
        return str(n) if n < 10**w else human(n)

    def draw(self, active, other=None):
        """Draw the whole panel: border, tab numbers, title, and the contents of the present view.

        active = this panel has the keyboard; other is the other Panel, which info, tree and quick view
        need. Drawing only goes to the memory of curses; ui.redraw() puts it on the screen.
        """
        y, x, h, w = self.rect
        ui.fill(y, x, h, w, "panel")
        title = self.fs.label(self.path) if self.is_list else T(dict(MODES)[self.mode])
        ui.frame(y, x, h, w, "frame")
        tabs = ""
        # Tab numbers at the left of the upper border, the active one in brackets: " 1 [2] 3 ".
        if len(self.tabs) > 1:
            tabs = " " + " ".join(f"[{i + 1}]" if i == self.t else str(i + 1) for i in range(len(self.tabs))) + " "
            ui.put(y, x + 2, tabs, "head")
        # Room taken by the tab numbers; the title goes in the middle but never over them.
        off = len(tabs) + 2 if tabs else 0
        t = " " + fit_mid(title, w - 6 - off) + " "
        tx = max(x + (w - swidth(t)) // 2, x + 1 + off)
        root = isinstance(self.fs, SudoFS)  # red, as a reminder that everything is allowed here
        ui.put(y, tx, t, "err" if root else "title.on" if active else "title")
        if self.is_list:
            self.draw_list(active)
        elif self.mode == "info":
            self.draw_info(other)
        elif self.mode == "tree":
            # Make the tree on the first drawing, opened at the folder of the other panel.
            self.tree = self.tree or DirTree(other.path if other and other.fs.local else start_folder())
            self.tree.draw(y + 1, x + 1, h - 2, w - 2, active)
        elif self.mode == "quick":
            self.draw_quick(other)

    def draw_list(self, active):
        """Full, brief and long view, with the status lines below.

        active = this panel has the keyboard. It also scrolls: top is corrected here and not when the
        cursor moves, because only here the height is certain, also after the window has changed size.
        """
        y, x, h, w = self.rect
        # iw: width inside the border.
        iw, rows = w - 2, self.rows
        page = rows * self.cols
        # Keep the cursor in view: top never below the cursor, and no empty lines at the end of the list
        # while there is more above. Brief view is allowed to scroll on, down to the very last entry.
        self.top = max(0, min(self.top, self.cur, max(0, len(self.entries) - (page if self.mode != "brief" else 1))))
        # The cursor is below the window: scroll until it is on the last line.
        if self.cur >= self.top + page:
            self.top = self.cur - page + 1
        if self.mode == "brief":
            # cy: first row with names.
            n, cy = self.cols, y + 1
            for c in range(n):
                # Column c goes from a up to b. By multiplying before dividing, the remainder of the width is
                # spread over the columns. cw is the width for the name; all but the last leave room for a line.
                a, b = c * iw // n, (c + 1) * iw // n
                cw = b - a - (c < n - 1)
                for r in range(rows):
                    i = self.top + c * rows + r
                    if i < len(self.entries):
                        e = self.entries[i]
                        ui.put(
                            cy + r,
                            x + 1 + a,
                            # A narrow column has no position to spare for a space in front.
                            (" " if cw > 14 else "") + e.name,
                            self.style(e, i == self.cur, active),
                            cw,
                        )
                    if c < n - 1:
                        ui.put(cy + r, x + b, "│", "frame")
        else:
            # Columns to the right of the name as (title, width). Narrow panels get fewer, so that enough
            # remains for the name.
            if self.mode == "long" and iw >= 58:
                cols = [(T("Mode"), 10), (T("Owner"), 8), (T("Size"), 9), (T("Modified"), 16)]
            elif self.mode == "long":
                cols = [(T("Mode"), 10), (T("Size"), 9), (T("Date"), 8)]
            else:
                cols = [(T("Size"), 9), (T("Date"), 8), (T("Time"), 5)] if iw >= 40 else [(T("Size"), 9)]
            # Width left for the name; each column also takes one position for its line.
            nw = iw - sum(c[1] + 1 for c in cols)
            # Arrow behind the title of the column that is sorted. Titles are compared after translation,
            # because the columns above are translated too.
            arrow = "" if self.sort == "none" else ("▲" if self.rev else "▼")
            mark = {"name": T("Name"), "ext": T("Name"), "size": T("Size"), "time": T("Date")}.get(self.sort)

            def head(t):
                """Column title t, with the arrow if the panel is sorted by it.

                "Modified" in the long view is the same thing as "Date" elsewhere. A title of nine
                characters or more has no room for the arrow.
                """
                hit = t == mark or (t == T("Modified") and mark == T("Date"))
                return t + arrow if hit and len(t) < 9 else t

            ui.put(y + 1, x + 1, fit(head(T("Name")) + (".ext" if self.sort == "ext" else ""), nw, "^"), "head")
            px = x + 1 + nw
            # What a click on a title sorts by; "" for a column without an order of its own.
            orders = {T("Size"): "size", T("Date"): "time", T("Time"): "time", T("Modified"): "time"}
            self.heads = [(x, "name")]
            for t, cw in cols:
                self.heads.append((px, orders.get(t, "")))
                ui.put(y + 1, px, "│", "frame")
                ui.put(y + 1, px + 1, fit(head(t), cw, "^"), "head")
                px += cw + 1
            # Marks of git: {name: mark}, or None if there are none (yet). The key None in it means that one
            # mark counts for everything here, for example when this whole folder is ignored.
            marks = git.marks(self.path) if self.fs is LOCAL else None
            for r in range(rows):
                i = self.top + r
                e = self.entries[i] if i < len(self.entries) else None
                st = self.style(e, i == self.cur, active) if e else "panel"
                # The bar of the cursor goes over the lines between the columns; elsewhere those keep the
                # colour of the border. So sep == st further on means: this is the line with the cursor.
                sep = st if e and i == self.cur and active else "frame"
                m = marks.get(e.name, marks.get(None)) if marks and e and e.name != ".." else None
                # Ignored by git: the whole line is dimmed, unless the cursor or the selection needs its colour.
                if m == "·" and sep == "frame" and e.name not in self.sel:
                    st = "dim"
                if e:
                    # Selected files have a √ as well as a colour, for whoever can't see the difference in colour.
                    pre = "√" if e.name in self.sel else " "
                    ui.put(y + 2 + r, x + 1, pre + e.name + ("/" if e.isdir and e.name != ".." else ""), st, nw)
                    # The mark goes over the last two positions of the name column.
                    if m:
                        ui.put(y + 2 + r, x + nw - 1, f" {m}", st if sep == st else self.MARKS[m])
                px = x + 1 + nw
                for t, cw in cols:
                    ui.put(y + 2 + r, px, "│", sep)
                    if e:
                        # What belongs in this column, chosen by its title. A time of 0 means unknown, as in some
                        # archives, and is left out.
                        v = (
                            self.size(e)
                            if t == T("Size")
                            else stat.filemode(e.mode)
                            if t == T("Mode")
                            else owner(e.uid)
                            if t == T("Owner")
                            else ""
                            if e.name == ".." or not e.mtime
                            else date(e.mtime, t == T("Modified"))
                            if t != T("Time")
                            else when(e.mtime, "%H:%M")
                        )
                        ui.put(y + 2 + r, px + 1, fit(v, cw, ">"), st)
                    px += cw + 1
        # Halfway down the empty list: why there is nothing to see.
        if not self.entries or self.err:
            ui.put(y + 1 + rows // 2, x + 1, fit(self.err or T("Empty folder"), iw, "^"), "bad" if self.err else "dim")
        if len(self.entries) > page:  # scroll bar on the border
            # The block shows how far down the list the cursor is: 0 at the top, rows - 1 at the bottom.
            sy = y + (2 if self.mode != "brief" else 1)
            ui.put(sy + self.cur * (rows - 1) // max(1, len(self.entries) - 1), x + w - 1, "█", "frame")
        # status lines
        # by is the line between list and status; under it the status line, and then the border.
        by = y + h - 3
        ui.put(by, x, "╟" + "─" * iw + "╢", "frame")
        e = self.entry
        # Quick search is on: show what was typed, with the cursor of the terminal behind it.
        if self.qs is not None:
            t = T(" Find: {0}").format(self.qs)
            ui.put(by + 1, x + 1, fit(t, iw), "title.on")
            ui.cursor = (by + 1, x + 1 + min(swidth(t), iw - 1))
        elif e:
            # The entry under the cursor: name (and where a link points) at the left, size and time right.
            info = f" -> {e.target}" if e.islink else ""
            right = f"{self.size(e)} {date(e.mtime, True) if e.mtime else ''}"
            ui.put(by + 1, x + 1, fit_mid(e.name + info, iw - len(right) - 1), "panel")
            ui.put(by + 1, x + w - 1 - len(right), right, "panel")
        # The lower border: the total of the selection, or else the free space of the disk.
        if self.sel:
            es = [e for e in self.entries if e.name in self.sel]
            # Folders only count if their size was calculated.
            n = sum((e.dirsize or 0) if e.isdir else e.size for e in es)
            t = T(" {0} bytes in {1} selected ").format(commas(n), len(es))
            ui.put(y + h - 1, x + (w - len(t)) // 2, cut(t, w - 2), "sel")
        else:
            # (free bytes, total bytes), or None for a file system that can't tell: then the number of items.
            # The filter is shown too, as a reminder that not all files are in view.
            f = self.fs.free(self.path)
            left = f" {self.mask} " if self.mask else ""
            t = (
                T(" {0} free of {1} ").format(human(f[0]), human(f[1]))
                if f
                else T(" {0} items ").format(len(self.entries))
            )
            if left:
                ui.put(y + h - 1, x + 2, cut(left, w - swidth(t) - 6), "head")
            ui.put(y + h - 1, x + w - swidth(t) - 2, t, "frame")

    def draw_info(self, o):
        """Info view: the computer, its memory, and the disk, folder and file of the other panel.

        o is the other Panel or None. lines is first filled and then drawn. Each item is None (an empty
        line), (text, style), or ("G", fraction) for a bar that is filled for that fraction, 0 to 1.
        What doesn't fit in the height is left out.
        """
        y, x, h, w = self.rect
        lines = [("QuickCommander", "head"), None]
        u = os.uname()
        lines.append((f"{u.nodename}  ·  {u.sysname} {u.release}", "panel"))
        try:
            # /proc/meminfo has lines such as "MemTotal:  16303428 kB"; kB means 1024 bytes here.
            # MemAvailable is what programs can still get, including memory that is only used as cache.
            m = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if ":" in l}
            lines += [
                None,
                (T("Memory"), "head"),
                ("G", 1 - m["MemAvailable"] / m["MemTotal"]),
                (T("{0} free of {1}").format(human(m["MemAvailable"]), human(m["MemTotal"])), "panel"),
            ]
        # Without /proc or with another layout the memory is simply not shown.
        except (OSError, KeyError, ValueError):
            pass
        if o:
            # Free and total bytes. A total of 0, as for /proc, would mean dividing by zero.
            f = o.fs.free(o.path)
            if f and f[1]:
                lines += [
                    None,
                    (T("Disk"), "head"),
                    ("G", 1 - f[0] / f[1]),
                    (T("{0} free of {1}").format(human(f[0]), human(f[1])), "panel"),
                ]
            files = [e for e in o.entries if not e.isdir]
            # True counts as 1, so this counts the folders without "..".
            nd = sum(e.isdir and e.name != ".." for e in o.entries)
            lines += [
                None,
                (T("Folder"), "head"),
                (o.fs.label(o.path), "panel"),
                (T("{0} files, {1} folders, {2}").format(len(files), nd, human(sum(e.size for e in files))), "panel"),
            ]
            b = git.branch(o.path) if o.fs.local else None
            if b:
                lines.append((T("Git branch: {0}").format(b), "exec"))
            e = o.entry
            if e and e.name != "..":
                lines += [
                    None,
                    (T("File"), "head"),
                    (e.name, "panel"),
                    (T("{0} bytes  {1}").format(commas(e.size), date(e.mtime, True)), "panel"),
                    (f"{stat.filemode(e.mode)}  {owner(e.uid)}:{owner(e.gid, True)}", "panel"),
                ]
        for i, l in enumerate(lines[: h - 2]):
            if l is None:
                continue
            if l[0] == "G":
                # n: length of the bar; k: how much of it is filled. More than 90% gets the warning colour.
                n = w - 8
                k = round(max(0, min(1, l[1])) * n)
                ui.put(y + 1 + i, x + 4, "█" * k + "░" * (n - k), "bad" if l[1] > 0.9 else "panel")
            else:
                ui.put(y + 1 + i, x + 1, fit(fit_mid(l[0], w - 4), w - 2, "^"), l[1])

    def draw_quick(self, o):
        """Quick view: the contents of the file under the cursor of the other panel, o.

        The Viewer is kept as long as the same file is under the cursor, so the file is not opened again
        for every drawing, and its scroll position stays. App.key() sends the arrow keys to this Viewer
        when the panel is active. A problem is shown as text in the panel and not in a dialog, because
        this happens by itself, while the user only moves the cursor.
        """
        # Imported here and not at the top: nothing else in this module needs them.
        from .viewer import Viewer
        from .vfs import materialize

        y, x, h, w = self.rect
        e = o.entry if o else None
        # What makes it "the same file". Time and size are in it, so a changed file is read again.
        key = (o.fs, o.path, e.name, e.mtime, e.size) if e else None
        if self.quick is None or self.quick[0] != key:
            # The previous file is closed first: each Viewer holds an open file.
            if self.quick and isinstance(self.quick[1], Viewer):
                self.quick[1].close()
            v = T("No file")
            if e and e.isdir:
                v = T("Folder: {0}").format(e.name)
            elif e:
                try:
                    # Only ordinary files. Reading a pipe or a device could wait for ever or have side effects.
                    if not stat.S_ISREG(e.mode) or e.broken:
                        v = T("Not a regular file")
                    # 4 MB. The file has to be fetched from the archive or the other computer first, and that
                    # happens for every file the cursor comes across. F3 does it on request.
                    elif not o.fs.local and e.size > 4 << 20:
                        v = T("Too large; use F3")
                    else:
                        v = Viewer(e.name, materialize(o.fs, o.full()))
                # x is already the column of the panel here, hence the other name.
                except (OSError, ValueError) as x2:
                    v = str(x2)
            self.quick = (key, v)
        v = self.quick[1]
        if isinstance(v, str):
            ui.put(y + h // 2, x + 1, fit(v, w - 2, "^"), "panel")
        else:
            v.draw_in(y + 1, x + 1, h - 2, w - 2)
            ui.put(y, x + 2, " " + fit_mid(v.title, w - 6) + " ", "title")


class DirTree:
    """Folder tree, for the tree panel and Alt+F10.

    It always shows the local disk from "/" down. A folder is only read when it is opened, because
    reading the whole disk first would take far too long. What was read is kept: the tree doesn't
    follow later changes, but Ctrl+R makes a new one.

    open  paths of the folders that are unfolded
    kids  path -> names of the folders in it, for those that have been read
    rows  what is visible, from top to bottom, as (path, text with lines and arrow)
    cur   index in rows of the cursor;  top  index of the first row on the screen
    q     what has been typed to search
    h, y  height and first row of the last drawing, for PgUp/PgDn and for the mouse in app.py
    """

    def __init__(self, path):
        """A tree with the cursor on path, and unfolded as far as needed to see it."""
        self.open, self.kids, self.top, self.q = set(), {}, 0, ""
        self.show(path)

    def children(self, p):
        """Names of the folders in p, in natural order; read once and then remembered.

        Links to folders are left out: one that leads back to a folder above would show the same
        folders again and again. Dot folders follow the setting. A folder that can't be read counts as empty.
        """
        if p not in self.kids:
            try:
                with os.scandir(p) as it:
                    self.kids[p] = sorted(
                        (
                            d.name
                            for d in it
                            if d.is_dir(follow_symlinks=False) and (OPT["hidden"] or not d.name.startswith("."))
                        ),
                        key=natural,
                    )
            except OSError:
                self.kids[p] = []
        return self.kids[p]

    def show(self, path):
        """Unfold everything above path and put the cursor on it."""
        p = path
        while p != "/":
            # Step by step up to "/", opening each folder on the way.
            p = os.path.dirname(p) or "/"
            self.open.add(p)
            # The next step from p towards path. If it is missing from the list because it is hidden or a
            # link, it is added after all: the present folder must always be in the tree.
            base = os.path.relpath(path, p).split("/")[0]
            if path != p and base not in self.children(p):
                self.kids[p] = self.kids[p] + [base]
        self.open |= {"/"}
        self.build()
        self.cur = next((i for i, r in enumerate(self.rows) if r[0] == path), 0)

    def build(self):
        """Make rows again from what is unfolded. The cursor is left alone; it is up to the caller."""
        self.rows = [("/", "/")]

        def walk(p, pre):
            """Add everything below p. pre is the drawing in front: a line for each level above."""
            c = self.children(p)
            for i, n in enumerate(c):
                q = os.path.join(p, n)
                # The last one gets a corner, and no line goes on below it.
                last = i == len(c) - 1
                self.rows.append((q, pre + ("└─" if last else "├─") + ("▾ " if q in self.open else "▸ ") + n))
                if q in self.open:
                    walk(q, pre + ("  " if last else "│ "))

        walk("/", "")

    @property
    def path(self):
        """Path of the folder under the cursor."""
        return self.rows[self.cur][0]

    def draw(self, y, x, h, w, active):
        """Draw the tree at row y and column x, h high and w wide.

        active = it has the keyboard; the cursor is then more striking. h and y are remembered for
        key() and for mouse clicks. The search text covers the last line.
        """
        self.h, self.y = h, y
        # Scroll just enough to keep the cursor in view, as in Panel.draw_list().
        self.top = max(0, min(self.top, self.cur, max(0, len(self.rows) - h)))
        if self.cur >= self.top + h:
            self.top = self.cur - h + 1
        for r in range(h):
            i = self.top + r
            if i < len(self.rows):
                ui.put(y + r, x, " " + self.rows[i][1], ("cur" if active else "title") if i == self.cur else "panel", w)
        if self.q:
            ui.put(y + h - 1, x, T(" Find: {0} ").format(self.q), "title.on")

    def key(self, k):
        """Handle a key. False means that it is not one for the tree.

        Up and down move; right unfolds, or goes down if it was already open; left folds, or goes to the
        folder above; + and - are the same as right and left. Letters search by the start of a name, but
        only in what is unfolded, and Backspace takes the last letter away. The tree must have been drawn
        before, because the page size comes from draw().
        """
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            # Steps for each key. A billion is simply "as far as possible"; the next line limits it.
            # Moving also ends the search.
            d = {"up": -1, "down": 1, "pgup": -self.h, "pgdn": self.h, "home": -(10**9), "end": 10**9}[k]
            self.cur, self.q = max(0, min(len(self.rows) - 1, self.cur + d)), ""
        elif k in ("right", "+"):
            if self.path not in self.open:
                self.open.add(self.path)
                # The new rows come below the cursor, so its number stays right.
                p = self.cur
                self.build()
                self.cur = p
            else:
                self.cur = min(len(self.rows) - 1, self.cur + 1)
        elif k in ("left", "-"):
            # Fold an open folder, or else look for the one above it, which is always in view.
            p = self.path
            if p in self.open and p != "/":
                self.open.discard(p)
                self.build()
            else:
                p = os.path.dirname(p)
            self.cur = next(i for i, r in enumerate(self.rows) if r[0] == p)
        elif k == "bs":
            self.q = self.q[:-1]
        elif isinstance(k, str) and len(k) == 1 and k.isprintable():
            # From the cursor down and then round. A letter that leads to no match is ignored, so the
            # search text always fits the folder under the cursor.
            q = self.q + k.lower()
            for i in range(len(self.rows)):
                j = (self.cur + i) % len(self.rows)
                if os.path.basename(self.rows[j][0]).lower().startswith(q):
                    self.cur, self.q = j, q
                    break
        else:
            return False
        return True
