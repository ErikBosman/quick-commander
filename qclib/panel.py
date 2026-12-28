"""File panels: views, sorting, selecting, tabs, tree.

A Panel shows the folder of its active Tab. It doesn't care whether that folder is on
disk, in a zip or on another computer: it only talks to the tab's file system (vfs.py).
"""

import fnmatch
import grp
import os
import posixpath
import pwd
import re
import stat
import time

from . import git
from .i18n import T
from .term import commas, cut, fit, fit_mid, human, swidth, ui
from .vfs import CBM, LOCAL, SEVEN, TAR, ZIP, Entry, Results, SudoFS

MEDIA = set("jpg jpeg png gif webp svg bmp ico tif tiff mp3 ogg flac wav m4a opus mp4 mkv webm avi mov sid mod".split())
SOURCE = set("py c h cpp hpp rs go js ts java sh pl rb php lua asm s bas html css json yaml yml toml sql md".split())
ARCH = (ZIP - {"docx", "xlsx", "pptx", "odt", "ods", "odp"}) | TAR | SEVEN | CBM | {"gz", "bz2", "xz", "zst"}

SORTS = [("name", "Name"), ("ext", "Extension"), ("time", "Time"), ("size", "Size"), ("none", "Unsorted")]
MODES = [
    ("full", "Full"),
    ("brief", "Brief"),
    ("long", "Long"),
    ("info", "Info"),
    ("tree", "Tree"),
    ("quick", "Quick view"),
]
OPT = {"hidden": False, "dirsfirst": True}
_names = {}


def natural(s):
    return [(0, int(p), "") if p.isdigit() and p.isascii() else (1, 0, p) for p in re.split(r"([0-9]+)", s.lower())]


def owner(i, group=False):
    if isinstance(i, str):
        return i
    k = (i, group)
    if k not in _names:
        try:
            _names[k] = grp.getgrgid(i)[0] if group else pwd.getpwuid(i)[0]
        except KeyError:
            _names[k] = str(i)
    return _names[k]


def date(t, long=False):
    try:
        l = time.localtime(t)
    except (ValueError, OverflowError, OSError):
        return "?"
    return time.strftime("%d-%m-%Y %H:%M" if long else "%d-%m-%y", l)


def match(name, masks):
    return any(fnmatch.fnmatch(name.lower(), m.strip().lower()) for m in re.split(r"[;,]", masks) if m.strip())


class Tab:
    """What a tab remembers: folder, cursor, sorting, selection and history."""

    def __init__(self, fs=LOCAL, path="/"):
        self.fs, self.path = fs, path
        self.cur = self.top = 0
        self.sort, self.rev, self.mode, self.mask = "name", False, "full", ""
        self.sel = set()
        self.back, self.fwd = [], []


class Panel:
    """One side of the screen."""

    def __init__(self, tabs, active=0):
        self.tabs, self.t = tabs, active
        self.entries, self.err, self.stamp, self.tree = [], "", None, None
        self.qs = None  # quick search text
        self.rect = (1, 0, 10, 40)
        self.quick = None  # (key, Viewer or text)

    # expose the tab's fields as if they belong to the panel
    def __getattr__(self, n):
        if n in ("fs", "path", "cur", "top", "sort", "rev", "mode", "mask", "sel", "back", "fwd"):
            return getattr(self.tabs[self.t], n)
        raise AttributeError(n)

    def __setattr__(self, n, v):
        if n in ("fs", "path", "cur", "top", "sort", "rev", "mode", "mask", "sel", "back", "fwd"):
            setattr(self.tabs[self.t], n, v)
        else:
            object.__setattr__(self, n, v)

    @property
    def is_list(self):
        return self.mode in ("full", "brief", "long")

    @property
    def entry(self):
        return self.entries[self.cur] if 0 <= self.cur < len(self.entries) else None

    def full(self, e=None):
        e = e or self.entry
        return self.fs.join(self.path, e.name) if e else self.path

    def _stamp(self):
        if not self.fs.local or type(self.fs) is not type(LOCAL):
            return None
        try:
            return os.stat(self.path).st_mtime_ns
        except OSError:
            return -1

    def load(self, focus=None):
        """Read the folder again; keep cursor and selection."""
        if focus is None and self.entry:
            focus = self.entry.name
        sizes = {e.name: (e.mtime, e.dirsize) for e in self.entries if e.dirsize is not None}
        self.err = ""
        while True:
            self.stamp = self._stamp()
            try:
                ent = self.fs.list(self.path)
                break
            except OSError as e:
                if self.fs.local and not os.path.isdir(self.path) and self.path != "/":
                    focus, self.path = os.path.basename(self.path), os.path.dirname(self.path) or "/"
                    continue
                self.err, ent = e.strerror or str(e), []
                break
        if not OPT["hidden"] and (self.fs.local and not self.fs.parent or isinstance(self.fs, SudoFS)):
            ent = [e for e in ent if not e.name.startswith(".")]
        if self.mask:
            ent = [e for e in ent if e.isdir or match(e.name, self.mask)]
        for e in ent:
            if e.name in sizes and sizes[e.name][0] == e.mtime:
                e.dirsize = sizes[e.name][1]
        self.entries = ent
        self.order()
        if self.path != "/" or self.fs.parent:
            self.entries.insert(0, Entry("..", isdir=True))
        self.sel &= {e.name for e in ent}
        self.goto(focus)
        if self.fs is LOCAL:
            git.refresh(self.path)

    def order(self):
        """Sort the entries. Ties are always in order of name."""
        ent = [e for e in self.entries if e.name != ".."]
        up = [e for e in self.entries if e.name == ".."]
        key = {
            "name": lambda e: natural(e.name),
            "ext": lambda e: (e.ext, natural(e.name)),
            "time": lambda e: -e.mtime,
            "size": lambda e: -(e.dirsize or 0 if e.isdir else e.size),
        }.get("none" if isinstance(self.fs, Results) else self.sort)
        if key:
            if self.sort != "name":
                ent.sort(key=lambda e: natural(e.name))
            ent.sort(key=key, reverse=self.rev)
        elif self.rev and self.sort == "none":
            ent.reverse()
        if OPT["dirsfirst"] and not isinstance(self.fs, Results):
            ent.sort(key=lambda e: not e.isdir)
        self.entries = up + ent

    def set_sort(self, s):
        name = self.entry.name if self.entry else None
        self.rev = not self.rev if self.sort == s else False
        self.sort = s
        self.order()
        self.goto(name)

    def goto(self, name):
        for i, e in enumerate(self.entries):
            if e.name == name:
                self.cur = i
                return True
        self.cur = max(0, min(self.cur, len(self.entries) - 1))
        return False

    def cd(self, path, fs=None, focus=None, hist=True):
        """Go to another folder. If it can't be read, everything stays as it was."""
        fs = fs or self.fs
        if fs is LOCAL and not os.path.isdir(path):
            raise OSError(T("this folder does not exist") if not os.path.lexists(path) else T("this is not a folder"))
        old = (self.fs, self.path, self.entry.name if self.entry else None)
        oldent = (self.cur, self.top, self.entries, self.sel)
        if (fs, path) == old[:2]:
            return self.load(focus)
        self.fs, self.path, self.sel, self.cur, self.top = fs, path, set(), 0, 0
        self.entries = []
        self.load(focus)
        if self.err:
            err = self.err
            self.fs, self.path = old[:2]
            self.cur, self.top, self.entries, self.sel = oldent
            self.err = ""
            raise OSError(err)
        if hist:
            self.back.append(old)
            del self.back[:-50]
            self.fwd.clear()

    def travel(self, d):
        src, dst = (self.back, self.fwd) if d < 0 else (self.fwd, self.back)
        if src:
            fs, path, name = src.pop()
            dst.append((self.fs, self.path, self.entry.name if self.entry else None))
            self.cd(path, fs, name, False)

    def up(self):
        if self.path == "/" or (self.fs.parent and self.fs.local):
            if self.fs.parent:
                fs, path, name = self.fs.parent
                self.cd(path, fs, name)
        else:
            self.cd(posixpath.dirname(self.path), focus=posixpath.basename(self.path))

    def chosen(self):
        """Selected entries, or else the one under the cursor."""
        r = [e for e in self.entries if e.name in self.sel]
        e = self.entry
        return r or ([e] if e and e.name != ".." else [])

    def toggle(self, i=None):
        e = self.entries[self.cur if i is None else i] if self.entries else None
        if e and e.name != "..":
            self.sel ^= {e.name}

    # ---- navigation
    @property
    def rows(self):
        return max(1, self.rect[2] - (5 if self.mode != "brief" else 4))

    @property
    def cols(self):
        return max(1, (self.rect[3] - 2) // 18) if self.mode == "brief" else 1

    def move(self, k):
        n, page = len(self.entries), self.rows * self.cols
        c = self.cur
        if k == "up":
            c -= 1
        elif k == "down":
            c += 1
        elif k == "pgup":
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
        self.cur = max(0, min(n - 1, c))
        return True

    def search(self, text, d=0):
        n = len(self.entries)
        t = text.lower()
        for want in (lambda s: s.startswith(t), lambda s: t in s):
            for i in range(n):
                j = (self.cur + d + (i if d >= 0 else -i)) % n
                if self.entries[j].name != ".." and want(self.entries[j].name.lower()):
                    self.cur = j
                    return True
        return False

    def hit(self, k):
        """Index of the entry under the mouse."""
        y, x, h, w = self.rect
        r = k.y - y - (2 if self.mode != "brief" else 1)
        if not 0 <= r < self.rows:
            return None
        i = self.top + r
        if self.mode == "brief":
            i += min(self.cols - 1, (k.x - x - 1) * self.cols // (w - 2)) * self.rows
        return i if 0 <= i < len(self.entries) else None

    # ---- drawing
    MARKS = {"M": "sel", "+": "exec", "!": "bad", "·": "dim"}  # colours of the git marks

    def style(self, e, on, active):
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
        if stat.S_ISREG(e.mode) and e.mode & 0o111:
            return "exec"
        return "media" if x in MEDIA else "src" if x in SOURCE else "panel"

    @staticmethod
    def size(e, w=9):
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
        y, x, h, w = self.rect
        ui.fill(y, x, h, w, "panel")
        title = self.fs.label(self.path) if self.is_list else T(dict(MODES)[self.mode])
        ui.frame(y, x, h, w, "frame")
        tabs = ""
        if len(self.tabs) > 1:
            tabs = " " + " ".join(f"[{i + 1}]" if i == self.t else str(i + 1) for i in range(len(self.tabs))) + " "
            ui.put(y, x + 2, tabs, "head")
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
            self.tree = self.tree or DirTree(other.path if other and other.fs.local else os.getcwd())
            self.tree.draw(y + 1, x + 1, h - 2, w - 2, active)
        elif self.mode == "quick":
            self.draw_quick(other)

    def draw_list(self, active):
        """Full, brief and long view, with the status lines below."""
        y, x, h, w = self.rect
        iw, rows = w - 2, self.rows
        page = rows * self.cols
        self.top = max(0, min(self.top, self.cur, max(0, len(self.entries) - (page if self.mode != "brief" else 1))))
        if self.cur >= self.top + page:
            self.top = self.cur - page + 1
        if self.mode == "brief":
            n, cy = self.cols, y + 1
            for c in range(n):
                a, b = c * iw // n, (c + 1) * iw // n
                cw = b - a - (c < n - 1)
                for r in range(rows):
                    i = self.top + c * rows + r
                    if i < len(self.entries):
                        e = self.entries[i]
                        ui.put(
                            cy + r,
                            x + 1 + a,
                            (" " if cw > 14 else "") + e.name,
                            self.style(e, i == self.cur, active),
                            cw,
                        )
                    if c < n - 1:
                        ui.put(cy + r, x + b, "│", "frame")
        else:
            if self.mode == "long" and iw >= 58:
                cols = [(T("Mode"), 10), (T("Owner"), 8), (T("Size"), 9), (T("Modified"), 16)]
            elif self.mode == "long":
                cols = [(T("Mode"), 10), (T("Size"), 9), (T("Date"), 8)]
            else:
                cols = [(T("Size"), 9), (T("Date"), 8), (T("Time"), 5)] if iw >= 40 else [(T("Size"), 9)]
            nw = iw - sum(c[1] + 1 for c in cols)
            arrow = "" if self.sort == "none" else ("▲" if self.rev else "▼")
            mark = {"name": T("Name"), "ext": T("Name"), "size": T("Size"), "time": T("Date")}.get(self.sort)

            def head(t):
                hit = t == mark or (t == T("Modified") and mark == T("Date"))
                return t + arrow if hit and len(t) < 9 else t

            ui.put(y + 1, x + 1, fit(head(T("Name")) + (".ext" if self.sort == "ext" else ""), nw, "^"), "head")
            px = x + 1 + nw
            for t, cw in cols:
                ui.put(y + 1, px, "│", "frame")
                ui.put(y + 1, px + 1, fit(head(t), cw, "^"), "head")
                px += cw + 1
            marks = git.marks(self.path) if self.fs is LOCAL else None
            for r in range(rows):
                i = self.top + r
                e = self.entries[i] if i < len(self.entries) else None
                st = self.style(e, i == self.cur, active) if e else "panel"
                sep = st if e and i == self.cur and active else "frame"
                m = marks.get(e.name, marks.get(None)) if marks and e and e.name != ".." else None
                if m == "·" and sep == "frame" and e.name not in self.sel:
                    st = "dim"
                if e:
                    pre = "√" if e.name in self.sel else " "
                    ui.put(y + 2 + r, x + 1, pre + e.name + ("/" if e.isdir and e.name != ".." else ""), st, nw)
                    if m:
                        ui.put(y + 2 + r, x + nw - 1, f" {m}", st if sep == st else self.MARKS[m])
                px = x + 1 + nw
                for t, cw in cols:
                    ui.put(y + 2 + r, px, "│", sep)
                    if e:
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
                            else time.strftime("%H:%M", time.localtime(e.mtime))
                        )
                        ui.put(y + 2 + r, px + 1, fit(v, cw, ">"), st)
                    px += cw + 1
        if not self.entries or self.err:
            ui.put(y + 1 + rows // 2, x + 1, fit(self.err or T("Empty folder"), iw, "^"), "bad" if self.err else "dim")
        if len(self.entries) > page:  # scroll bar on the border
            sy = y + (2 if self.mode != "brief" else 1)
            ui.put(sy + self.cur * (rows - 1) // max(1, len(self.entries) - 1), x + w - 1, "█", "frame")
        # status lines
        by = y + h - 3
        ui.put(by, x, "╟" + "─" * iw + "╢", "frame")
        e = self.entry
        if self.qs is not None:
            ui.put(by + 1, x + 1, fit(T(" Find: {0}").format(self.qs), iw), "title.on")
            ui.cursor = (by + 1, x + 8 + swidth(self.qs))
        elif e:
            info = f" -> {e.target}" if e.islink else ""
            right = f"{self.size(e)} {date(e.mtime, True) if e.mtime else ''}"
            ui.put(by + 1, x + 1, fit_mid(e.name + info, iw - len(right) - 1), "panel")
            ui.put(by + 1, x + w - 1 - len(right), right, "panel")
        if self.sel:
            es = [e for e in self.entries if e.name in self.sel]
            n = sum((e.dirsize or 0) if e.isdir else e.size for e in es)
            t = T(" {0} bytes in {1} selected ").format(commas(n), len(es))
            ui.put(y + h - 1, x + (w - len(t)) // 2, cut(t, w - 2), "sel")
        else:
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
        y, x, h, w = self.rect
        lines = [("QuickCommander", "head"), None]
        u = os.uname()
        lines.append((f"{u.nodename}  ·  {u.sysname} {u.release}", "panel"))
        try:
            m = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if ":" in l}
            lines += [
                None,
                (T("Memory"), "head"),
                ("G", 1 - m["MemAvailable"] / m["MemTotal"]),
                (T("{0} free of {1}").format(human(m["MemAvailable"]), human(m["MemTotal"])), "panel"),
            ]
        except (OSError, KeyError, ValueError):
            pass
        if o:
            f = o.fs.free(o.path)
            if f and f[1]:
                lines += [
                    None,
                    (T("Disk"), "head"),
                    ("G", 1 - f[0] / f[1]),
                    (T("{0} free of {1}").format(human(f[0]), human(f[1])), "panel"),
                ]
            files = [e for e in o.entries if not e.isdir]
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
                n = w - 8
                k = round(max(0, min(1, l[1])) * n)
                ui.put(y + 1 + i, x + 4, "█" * k + "░" * (n - k), "bad" if l[1] > 0.9 else "panel")
            else:
                ui.put(y + 1 + i, x + 1, fit(fit_mid(l[0], w - 4), w - 2, "^"), l[1])

    def draw_quick(self, o):
        from .viewer import Viewer
        from .vfs import materialize

        y, x, h, w = self.rect
        e = o.entry if o else None
        key = (o.fs, o.path, e.name, e.mtime, e.size) if e else None
        if self.quick is None or self.quick[0] != key:
            if self.quick and isinstance(self.quick[1], Viewer):
                self.quick[1].close()
            v = T("No file")
            if e and e.isdir:
                v = T("Folder: {0}").format(e.name)
            elif e:
                try:
                    if not stat.S_ISREG(e.mode) or e.broken:
                        v = T("Not a regular file")
                    elif not o.fs.local and e.size > 4 << 20:
                        v = T("Too large; use F3")
                    else:
                        v = Viewer(e.name, materialize(o.fs, o.full()))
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
    """Folder tree, for the tree panel and Alt+F10."""

    def __init__(self, path):
        self.open, self.kids, self.top, self.q = set(), {}, 0, ""
        self.show(path)

    def children(self, p):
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
        p = path
        while p != "/":
            p = os.path.dirname(p) or "/"
            self.open.add(p)
            base = os.path.relpath(path, p).split("/")[0]
            if path != p and base not in self.children(p):
                self.kids[p] = self.kids[p] + [base]
        self.open |= {"/"}
        self.build()
        self.cur = next((i for i, r in enumerate(self.rows) if r[0] == path), 0)

    def build(self):
        self.rows = [("/", "/")]

        def walk(p, pre):
            c = self.children(p)
            for i, n in enumerate(c):
                q = os.path.join(p, n)
                last = i == len(c) - 1
                self.rows.append((q, pre + ("└─" if last else "├─") + ("▾ " if q in self.open else "▸ ") + n))
                if q in self.open:
                    walk(q, pre + ("  " if last else "│ "))

        walk("/", "")

    @property
    def path(self):
        return self.rows[self.cur][0]

    def draw(self, y, x, h, w, active):
        self.h, self.y = h, y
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
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            d = {"up": -1, "down": 1, "pgup": -self.h, "pgdn": self.h, "home": -(10**9), "end": 10**9}[k]
            self.cur, self.q = max(0, min(len(self.rows) - 1, self.cur + d)), ""
        elif k in ("right", "+"):
            if self.path not in self.open:
                self.open.add(self.path)
                p = self.cur
                self.build()
                self.cur = p
            else:
                self.cur = min(len(self.rows) - 1, self.cur + 1)
        elif k in ("left", "-"):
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
            q = self.q + k.lower()
            for i in range(len(self.rows)):
                j = (self.cur + i) % len(self.rows)
                if os.path.basename(self.rows[j][0]).lower().startswith(q):
                    self.cur, self.q = j, q
                    break
        else:
            return False
        return True
