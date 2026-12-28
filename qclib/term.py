"""Terminal layer: reading keyboard and mouse, colours, drawing.

curses is only used to draw. Its keyboard input misses many combinations (Ctrl+arrows,
Shift+function keys), so KeyParser reads the raw bytes itself and gives every key a
name such as "c-left" (Ctrl), "a-f7" (Alt) or "s-f6" (Shift).
"""

import curses
import locale
import os
import re
import select
import signal
import sys
import time
import unicodedata

from . import i18n

# ---------------------------------------------------------------- text

_CTRL = {i: 0x2400 + i for i in range(32)}
_CTRL[127] = 0x2421


def clean(s):
    """Make a string safe to draw (no control characters or surrogates)."""
    if s.isprintable():
        return s
    out = []
    for c in s.translate(_CTRL):
        o = ord(c)
        if 0xD800 <= o <= 0xDFFF or unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Cn", "Co"):
            c = "?" if o < 0xE000 else "\ufffd"
        out.append(c)
    return "".join(out)


def cwidth(c):
    if c < "\u0300":
        return 1
    if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Me"):
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def swidth(s):
    return len(s) if s.isascii() else sum(map(cwidth, s))


def cut(s, w):
    """Longest start of s that fits in w columns."""
    if w <= 0:
        return ""
    if s.isascii():
        return s[:w]
    n = 0
    for i, c in enumerate(s):
        n += cwidth(c)
        if n > w:
            return s[:i]
    return s


def fit(s, w, align="<", ell="…"):
    """Cut or pad s to exactly w columns."""
    if w <= 0:
        return ""
    s = clean(s)
    n = swidth(s)
    if n > w:
        s = cut(s, w - 1) + ell if ell else cut(s, w)
        n = swidth(s)
    pad = w - n
    if align == ">":
        return " " * pad + s
    if align == "^":
        return " " * (pad // 2) + s + " " * (pad - pad // 2)
    return s + " " * pad


def fit_mid(s, w):
    """Like fit, but cuts out the middle (useful for paths)."""
    s = clean(s)
    if swidth(s) <= w or w < 5:
        return fit(s, w).rstrip()
    a = cut(s, w // 3)
    tail, n = "", 0
    for c in reversed(s):
        n += cwidth(c)
        if n > w - swidth(a) - 1:
            break
        tail = c + tail
    return a + "…" + tail


def human(n):
    n = float(n)
    for u in ("B", "K", "M", "G", "T", "P"):
        if n < 1000 or u == "P":
            return f"{n:.0f} {u}" if u == "B" or n >= 100 else f"{n:.1f} {u}"
        n /= 1024


def commas(n):
    return f"{n:,}".replace(",", i18n.thousands())


# ---------------------------------------------------------------- keys


class Mouse:
    """A mouse event, delivered like a key."""

    __slots__ = ("kind", "btn", "x", "y", "double", "ctrl")

    def __init__(self, kind, btn, x, y, double=False, ctrl=False):
        self.kind, self.btn, self.x, self.y, self.double, self.ctrl = kind, btn, x, y, double, ctrl


class Paste:
    """Pasted text, delivered in one piece so that it is never taken for keys."""

    def __init__(self, text):
        self.text = text


_CSI = re.compile(rb"\x1b\[([0-9;<=>?:]*)[ -/]*([@-~])")
_FINAL = {
    "A": "up",
    "B": "down",
    "C": "right",
    "D": "left",
    "H": "home",
    "F": "end",
    "P": "f1",
    "Q": "f2",
    "R": "f3",
    "S": "f4",
    "E": "begin",
}
_TILDE = {
    1: "home",
    2: "ins",
    3: "del",
    4: "end",
    5: "pgup",
    6: "pgdn",
    7: "home",
    8: "end",
    11: "f1",
    12: "f2",
    13: "f3",
    14: "f4",
    15: "f5",
    17: "f6",
    18: "f7",
    19: "f8",
    20: "f9",
    21: "f10",
    23: "f11",
    24: "f12",
    25: "s-f1",
    26: "s-f2",
    28: "s-f3",
    29: "s-f4",
    31: "s-f5",
    32: "s-f6",
    33: "s-f7",
    34: "s-f8",
}
_SPECIAL = {
    13: "enter",
    10: "c-j",
    9: "tab",
    127: "bs",
    8: "bs",
    0: "c-space",
    28: "c-\\",
    29: "c-]",
    30: "c-^",
    31: "c-_",
    27: "esc",
}


def _mods(m):
    m = max(m - 1, 0)
    return ("c-" if m & 4 else "") + ("a-" if m & 2 else "") + ("s-" if m & 1 else "")


class KeyParser:
    """Turns the terminal's raw bytes into key names."""

    def __init__(self):
        self.buf = b""
        self.last = (0, -1, -1, -1)

    def feed(self, data):
        self.buf += data

    def _take(self, n):
        self.buf = self.buf[n:]

    def _char(self, b, flush):
        """(key, length) for an ordinary character at the start of b."""
        c = b[0]
        if c in _SPECIAL:
            return _SPECIAL[c], 1
        if c < 32:
            return "c-" + chr(c + 96), 1
        if c < 128:
            return chr(c), 1
        n = 4 if c >= 0xF0 else 3 if c >= 0xE0 else 2 if c >= 0xC0 else 1
        if len(b) < n and not flush:
            return None, 0
        try:
            return b[:n].decode(), n
        except UnicodeDecodeError:
            return "", 1

    def next(self, flush=False):
        while self.buf:
            b = self.buf
            if b[0] != 27:
                k, n = self._char(b, flush)
                if not n:
                    return None
                self._take(n)
                if k:
                    return k
                continue
            if len(b) == 1:
                if not flush:
                    return None
                self._take(1)
                return "esc"
            if b.startswith(b"\x1b[200~"):
                end = b.find(b"\x1b[201~")
                if end < 0:
                    return None
                self._take(end + 6)
                return Paste(b[6:end].decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n"))
            if b[1:2] == b"[":
                if b[2:3] == b"[":  # Linux console F1-F5
                    if len(b) < 4:
                        if not flush:
                            return None
                        self.buf = b""
                        return "esc"
                    self._take(4)
                    if b"A" <= b[3:4] <= b"E":
                        return "f" + str(b[3] - 64)
                    continue
                m = _CSI.match(b)
                if not m:
                    if not flush and len(b) < 64:
                        return None
                    self.buf = b""
                    return "esc" if len(b) == 2 else None
                self._take(m.end())
                k = self._csi(m[1].decode(), m[2].decode())
                if k:
                    return k
                continue
            if b[1:2] == b"O" and (len(b) > 2 or not flush):
                if len(b) < 3:
                    return None
                f = chr(b[2])
                self._take(3)
                if f in _FINAL:
                    return _FINAL[f]
                if f == "M":
                    return "enter"
                continue
            if b[1] == 27:
                self._take(1)
                return "esc"
            k, n = self._char(b[1:], flush)
            if not n:
                return None
            self._take(1 + n)
            if k.isdigit() and k.isascii():  # Alt/Esc + digit = function key
                return "f10" if k == "0" else "f" + k
            if k:
                return "a-" + k
        return None

    def _csi(self, par, fin):
        if par.startswith("<") and fin in "Mm":
            try:
                b, x, y = (int(v) for v in par[1:].split(";"))
            except ValueError:
                return None
            x, y = x - 1, y - 1
            if b & 64:
                return Mouse("wheelup" if b & 1 == 0 else "wheeldown", 0, x, y)
            btn = b & 3
            if b & 32:
                return Mouse("drag", btn, x, y)
            if fin == "m":
                return Mouse("up", btn, x, y)
            now = time.monotonic()
            t, lb, lx, ly = self.last
            dbl = now - t < 0.4 and (lb, lx, ly) == (btn, x, y)
            self.last = (0, -1, -1, -1) if dbl else (now, btn, x, y)
            return Mouse("down", btn, x, y, dbl, bool(b & 16))
        if fin == "Z":
            return "btab"
        nums = [int(p.split(":")[0]) if p.split(":")[0].isdigit() else 1 for p in par.split(";")]
        mod = _mods(nums[1]) if len(nums) > 1 else ""
        if fin == "~":
            if nums[0] == 27 and len(nums) > 2:
                return self._u(nums[2], mod)
            k = _TILDE.get(nums[0])
            return mod + k if k else None
        if fin == "u":
            return self._u(nums[0], mod)
        k = _FINAL.get(fin)
        return mod + k if k else None

    @staticmethod
    def _u(code, mod):
        try:
            k = _SPECIAL.get(code) or chr(code)
        except (ValueError, OverflowError):
            return None
        if k == "tab" and mod == "s-":
            return "btab"
        return k if mod == "s-" and len(k) == 1 else mod + k


# ---------------------------------------------------------------- colours

# name: (256-colour, 8-colour, bold in 8-colour mode)
COL = {
    "black": (16, 0, 0),
    "blue": (19, 4, 0),
    "cyan": (37, 6, 0),
    "lcyan": (87, 6, 1),
    "yellow": (227, 3, 1),
    "white": (231, 7, 1),
    "grey": (250, 7, 0),
    "dgrey": (240, 0, 1),
    "red": (124, 1, 0),
    "lred": (210, 1, 1),
    "green": (34, 2, 0),
    "lgreen": (120, 2, 1),
    "magenta": (127, 5, 0),
    "lmagenta": (213, 5, 1),
    "orange": (215, 3, 0),
    "lblue": (111, 4, 1),
    "night": (235, 0, 0),
    "night2": (238, 0, 0),
    "slate": (252, 7, 0),
    "steel": (67, 4, 0),
    "c64bg": (61, 4, 0),
    "c64fg": (147, 6, 1),
    "c64hi": (189, 7, 1),
    # high contrast and colour-blind themes
    "vyellow": (226, 3, 1),
    "vcyan": (51, 6, 1),
    "vgreen": (46, 2, 1),
    "ash": (246, 7, 0),
    "sky": (117, 6, 1),
    "azure": (33, 4, 1),
    "vermilion": (208, 1, 1),
    "mauve": (175, 5, 1),
    "sand": (223, 7, 1),
    "teal": (44, 6, 0),
    "coral": (203, 1, 1),
    "pink": (218, 5, 1),
    "sage": (109, 4, 1),
    # light theme
    "paper": (255, 7, 1),
    "navy": (25, 4, 0),
    "pine": (22, 2, 0),
    "petrol": (23, 6, 0),
    "bronze": (94, 3, 0),
    "plum": (54, 5, 0),
    "mist": (195, 7, 0),
    # old monitors
    "phos": (77, 2, 1),
    "phos.lo": (34, 2, 0),
    "phos.hi": (157, 7, 1),
    "amber": (214, 3, 1),
    "amber.lo": (172, 3, 0),
    "amber.hi": (229, 7, 1),
}

NORTON = {
    "panel": ("lcyan", "blue"),
    "frame": ("lcyan", "blue"),
    "title": ("lcyan", "blue"),
    "title.on": ("black", "cyan"),
    "head": ("yellow", "blue"),
    "sel": ("yellow", "blue"),
    "cur": ("black", "cyan"),
    "cursel": ("yellow", "cyan"),
    "curoff": ("white", "steel"),
    "dir": ("white", "blue"),
    "exec": ("lgreen", "blue"),
    "link": ("cyan", "blue"),
    "bad": ("lred", "blue"),
    "arch": ("lmagenta", "blue"),
    "media": ("orange", "blue"),
    "src": ("lblue", "blue"),
    "dim": ("cyan", "blue"),
    "cmd": ("grey", "black"),
    "fnum": ("grey", "black"),
    "fkey": ("black", "cyan"),
    "menu": ("black", "cyan"),
    "menu.on": ("white", "black"),
    "menu.dim": ("dgrey", "cyan"),
    "dlg": ("black", "grey"),
    "dlg.t": ("blue", "grey"),
    "dlg.on": ("black", "cyan"),
    "dlg.in": ("white", "blue"),
    "dlg.insel": ("black", "cyan"),
    "dlg.dim": ("dgrey", "grey"),
    "err": ("white", "red"),
    "err.t": ("yellow", "red"),
    "err.on": ("black", "grey"),
    "shadow": ("dgrey", "black"),
    "text": ("lcyan", "blue"),
    "bar": ("black", "cyan"),
    "hit": ("black", "yellow"),
    "mark": ("black", "cyan"),
    "kw": ("yellow", "blue"),
    "str": ("lgreen", "blue"),
    "com": ("cyan", "blue"),
    "num": ("lmagenta", "blue"),
    "add": ("lgreen", "blue"),
    "del": ("lred", "blue"),
    # bars and graphs of the monitor: quiet, busy, nearly full, and the empty part
    "low": ("lgreen", "blue"),
    "mid": ("yellow", "blue"),
    "high": ("lred", "blue"),
    "track": ("steel", "blue"),
}


def _recolor(bg, fg, dim, on_bg, on_fg="black", bar=None):
    t = {}
    for k, (f, b) in NORTON.items():
        if b == "blue":
            b = bg
            f = {"lcyan": fg, "cyan": dim}.get(f, f)
        elif b == "cyan":
            b = on_bg if not bar or k in ("cur", "cursel", "title.on", "mark") else bar
            f = on_fg if f == "black" else f
        t[k] = (f, b)
    return t


def _black(fg, dim, accent, **more):
    """A theme on black: dialogs are black too, and everything chosen is black on the accent."""
    t = {}
    for k, (f, b) in NORTON.items():
        if b == "cyan":
            t[k] = ("black", accent)
        elif b == "black":
            t[k] = (f, b)
        else:
            t[k] = ({"lcyan": fg, "cyan": dim, "dgrey": dim, "black": fg}.get(f, f), "black")
    more = {k.replace("_", "."): v for k, v in more.items()}
    return t | {k: v if isinstance(v, tuple) else (v, "black") for k, v in more.items()}


def _monitor(name):
    """A screen with one colour in three strengths."""
    fg, lo, hi = name, name + ".lo", name + ".hi"
    t = _black(fg, lo, fg, dlg_t=hi, dlg_in=(hi, "night2"), curoff=(hi, "dgrey"), cursel=("black", hi))
    for k in ("sel", "dir", "head", "bad", "kw", "del", "high", "menu.on"):
        t[k] = (hi, "black")
    for k in ("exec", "arch", "media", "src", "str", "num", "add", "mid", "cmd", "fnum"):
        t[k] = (fg, "black")
    t |= {"low": (lo, "black"), "track": ("night2", "black"), "menu.dim": ("night2", fg), "hit": ("black", hi)}
    return t | {"err": ("black", hi), "err.t": ("black", hi), "err.on": (hi, "black"), "link": (lo, "black")}


# The tests check that every new theme is readable, and that the colour-blind ones keep
# their meaning in a simulation. No theme relies on colour alone: selected files also have
# a √, git marks are different characters, and root mode says "root:" in the title.
THEMES = {
    "norton": ("Norton blue", NORTON),
    "night": (
        "Night",
        {
            **_recolor("night", "slate", "grey", "steel", "white"),
            "dlg": ("slate", "night2"),
            "dlg.t": ("yellow", "night2"),
            "dlg.dim": ("grey", "night2"),
            "dlg.in": ("white", "black"),
            "curoff": ("white", "night2"),
        },
    ),
    "c64": (
        "Commodore 64",
        {
            **_recolor("c64bg", "c64fg", "c64fg", "c64fg", "blue"),
            "cursel": ("yellow", "c64bg"),
            "src": ("c64hi", "c64bg"),
            "menu.dim": ("steel", "c64fg"),
            "curoff": ("white", "steel"),
        },
    ),
    "mono": (
        "Black and white",
        {
            **_recolor("black", "grey", "grey", "grey"),
            "dlg.t": ("black", "grey"),
            "cursel": ("red", "grey"),
            "dlg.on": ("white", "black"),
            "curoff": ("white", "dgrey"),
            **dict.fromkeys(("low", "mid", "high"), ("grey", "black")),
            "track": ("dgrey", "black"),
        },
    ),
    "contrast": (
        "High contrast, black",
        _black(
            "white",
            "white",
            "vyellow",
            head="vyellow",
            sel="vyellow",
            cursel=("black", "vcyan"),
            curoff=("white", "dgrey"),
            exec="vgreen",
            link="vcyan",
            cmd="white",
            fnum="white",
            menu=("black", "white"),
            menu_dim=("dgrey", "white"),
            dlg_t="vyellow",
            dlg_in=("black", "white"),
            dlg_insel=("white", "blue"),
            err=("white", "red"),
            err_t=("white", "red"),
            err_on=("black", "vyellow"),
            hit=("black", "vyellow"),
            low="white",
            mid="vyellow",
            track="dgrey",
        ),
    ),
    # Red and green look alike with the most common kinds, so blue against orange.
    "cb-rg": (
        "Colour-blind: red-green",
        _black(
            "slate",
            "ash",
            "sky",
            cursel=("black", "yellow"),
            curoff=("white", "dgrey"),
            exec="sky",
            bad="vermilion",
            arch="mauve",
            media="sand",
            src="azure",
            dlg_t="yellow",
            dlg_in=("white", "night2"),
            err=("black", "vermilion"),
            err_t=("black", "vermilion"),
            err_on=("vermilion", "black"),
            hit=("black", "yellow"),
            str="sky",
            num="mauve",
            add="sky",
            low="azure",
            high="vermilion",
            track="dgrey",
            **{"del": "vermilion"},
        ),
    ),
    # Blue looks like green and yellow like pink, so blue-green against red.
    "cb-by": (
        "Colour-blind: blue-yellow",
        _black(
            "slate",
            "ash",
            "teal",
            head="white",
            sel="pink",
            cursel=("black", "pink"),
            curoff=("white", "dgrey"),
            exec="teal",
            bad="coral",
            arch="mauve",
            media="sand",
            src="sage",
            dlg_t="pink",
            dlg_in=("white", "night2"),
            err=("white", "red"),
            err_t=("white", "red"),
            hit=("black", "pink"),
            kw="pink",
            str="teal",
            num="mauve",
            add="teal",
            low="teal",
            mid="white",
            high="coral",
            track="dgrey",
            **{"del": "coral"},
        ),
    ),
    "light": (
        "Light",
        {
            **dict.fromkeys(("panel", "text"), ("night", "paper")),
            **dict.fromkeys(("frame", "title", "head", "src"), ("navy", "paper")),
            **dict.fromkeys(("dir", "kw"), ("blue", "paper")),
            **dict.fromkeys(("sel", "num"), ("magenta", "paper")),
            **dict.fromkeys(("exec", "str", "add", "low"), ("pine", "paper")),
            **dict.fromkeys(("bad", "del", "high"), ("red", "paper")),
            **dict.fromkeys(("media", "mid"), ("bronze", "paper")),
            **dict.fromkeys(("dim", "com"), ("dgrey", "paper")),
            **dict.fromkeys(("cur", "title.on", "bar", "mark", "fkey", "menu"), ("white", "navy")),
            **dict.fromkeys(("dlg.on", "dlg.insel"), ("white", "navy")),
            **dict.fromkeys(("cmd", "fnum"), ("night", "white")),
            "link": ("petrol", "paper"),
            "arch": ("plum", "paper"),
            "track": ("grey", "paper"),
            "cursel": ("yellow", "navy"),
            "curoff": ("black", "grey"),
            "menu.on": ("navy", "white"),
            "menu.dim": ("mist", "navy"),
            "dlg": ("black", "slate"),
            "dlg.t": ("blue", "slate"),
            "dlg.in": ("black", "white"),
            "dlg.dim": ("dgrey", "slate"),
            "err": ("white", "red"),
            "err.t": ("yellow", "red"),
            "err.on": ("black", "grey"),
            "shadow": ("dgrey", "grey"),
            "hit": ("black", "yellow"),
        },
    ),
    "green": ("Green screen", _monitor("phos")),
    "amber": ("Amber screen", _monitor("amber")),
}


# ---------------------------------------------------------------- screen


class UI:
    """The screen. layers holds what is drawn, from the panels up to the top dialog."""

    def __init__(self):
        self.keys = KeyParser()
        self.layers = []
        self.cursor = None
        self.styles = {}
        self.pairs = {}
        self.theme = "norton"
        self.active = False
        self.last_key = time.monotonic()
        self.h, self.w = 24, 80

    def start(self):
        try:
            locale.setlocale(locale.LC_ALL, "")
        except locale.Error:
            pass
        if "utf" not in (locale.nl_langinfo(locale.CODESET) or "").lower():
            for name in ("C.UTF-8", "en_US.UTF-8"):
                try:
                    locale.setlocale(locale.LC_ALL, name)
                    break
                except locale.Error:
                    pass
        self.scr = curses.initscr()
        curses.noecho()
        curses.raw()
        curses.nonl()
        curses.typeahead(-1)
        curses.start_color()
        self.wake_r, self.wake_w = os.pipe()
        os.set_blocking(self.wake_r, False)
        os.set_blocking(self.wake_w, False)
        signal.signal(signal.SIGWINCH, lambda *a: None)
        signal.set_wakeup_fd(self.wake_w, warn_on_full_buffer=False)
        self.active = True
        self.h, self.w = self.scr.getmaxyx()
        self.set_theme(self.theme)
        self._modes(True)

    def _modes(self, on):
        c = "h" if on else "l"
        sys.stdout.write(f"\x1b[?1002{c}\x1b[?1006{c}\x1b[?2004{c}")
        sys.stdout.flush()

    def stop(self):
        if self.active:
            self.active = False
            self._modes(False)
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            curses.endwin()

    def resume(self):
        self.active = True
        curses.raw()
        self._modes(True)
        self.resize()

    def resize(self):
        try:
            sz = os.get_terminal_size(sys.stdout.fileno())
            curses.resizeterm(max(sz.lines, 2), max(sz.columns, 2))
        except (OSError, curses.error):
            pass
        self.scr.clearok(True)
        self.h, self.w = self.scr.getmaxyx()

    def set_theme(self, name):
        self.theme = name if name in THEMES else "norton"
        self.styles = {}
        for k, (f, b) in THEMES[self.theme][1].items():
            self.styles[k] = self._attr(f, b)

    def _attr(self, f, b):
        if curses.COLORS >= 256:
            fc, bc, attr = COL[f][0], COL[b][0], 0
        else:
            fc, bc, attr = COL[f][1], COL[b][1], curses.A_BOLD if COL[f][2] else 0
        if (fc, bc) not in self.pairs:
            n = len(self.pairs) + 1
            if n >= min(curses.COLOR_PAIRS, 32767):
                return attr
            curses.init_pair(n, fc, bc)
            self.pairs[fc, bc] = n
        return curses.color_pair(self.pairs[fc, bc]) | attr

    # ---- drawing
    def put(self, y, x, s, style, w=None):
        if w is not None:
            s = fit(s, w)
        if not 0 <= y < self.h or x >= self.w:
            return
        if x < 0:
            s, x = s[-x:], 0
        s = cut(s, self.w - x)
        if s:
            try:
                self.scr.addstr(y, x, s, self.styles[style])
            except curses.error:
                pass  # bottom right corner

    def fill(self, y, x, h, w, style, ch=" "):
        for i in range(h):
            self.put(y + i, x, ch * w, style)

    def frame(self, y, x, h, w, style, title="", tstyle=None, double=True):
        a, b, c, d, hz, vt = "╔╗╚╝═║" if double else "┌┐└┘─│"
        self.put(y, x, a + hz * (w - 2) + b, style)
        for i in range(1, h - 1):
            self.put(y + i, x, vt, style)
            self.put(y + i, x + w - 1, vt, style)
        self.put(y + h - 1, x, c + hz * (w - 2) + d, style)
        if title:
            t = " " + fit_mid(title, w - 6) + " "
            self.put(y, x + (w - swidth(t)) // 2, t, tstyle or style)

    def shadow(self, y, x, h, w):
        st = self.styles["shadow"]
        for i in range(1, h + 1):
            yy = y + i
            xx, n = (x + w, 2) if i < h else (x + 2, w)
            if 0 <= yy < self.h and xx < self.w and xx >= 0:
                try:
                    self.scr.chgat(yy, xx, min(n, self.w - xx), st)
                except curses.error:
                    pass

    def redraw(self):
        self.cursor = None
        self.scr.erase()
        for l in list(self.layers):
            l.draw()
        try:
            if self.cursor and 0 <= self.cursor[0] < self.h and 0 <= self.cursor[1] < self.w:
                curses.curs_set(1)
                self.scr.move(*self.cursor)
            else:
                curses.curs_set(0)
        except curses.error:
            pass
        self.scr.refresh()

    # ---- input
    def getkey(self, timeout=None):
        """Next key, Mouse, Paste or "resize"; None when the time is up."""
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            k = self.keys.next()
            if k is not None:
                self.last_key = time.monotonic()
                return k
            t = None if end is None else max(0, end - time.monotonic())
            if self.keys.buf:
                t = 0.05
            r = select.select([0, self.wake_r], [], [], t)[0]
            if self.wake_r in r:
                try:
                    sigs = os.read(self.wake_r, 512)
                except BlockingIOError:
                    sigs = b""
                if signal.SIGWINCH in sigs:
                    self.resize()
                    return "resize"
            if 0 in r:
                data = os.read(0, 65536)
                if not data:
                    raise EOFError("terminal gesloten")
                self.keys.feed(data)
            elif not r:
                if self.keys.buf:
                    k = self.keys.next(flush=True)
                    if k is not None:
                        self.last_key = time.monotonic()
                        return k
                    if end is not None and time.monotonic() > end:
                        return None
                    continue
                return None


ui = UI()
