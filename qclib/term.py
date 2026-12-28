"""Terminal layer: reading keyboard and mouse, colours, drawing.

This is the only module that talks to the terminal itself. Everything above it (widgets,
panels, viewer, editor) works with three simple ideas:

  * Text functions. A terminal shows text in columns, and a character can take 0, 1 or 2 of
    them. swidth(), cut() and fit() therefore count columns where len() counts characters, and
    clean() replaces characters that could disturb the screen, such as an escape in a file name.
  * Keys. ui.getkey() returns a string for a key ("a", "enter", "c-left"), a Mouse object for
    the mouse, a Paste object for pasted text, or "resize" when the window has a new size.
  * Styles. Drawing code says what something is ("panel", "dlg.on", "err"), never which colour
    it has. The current theme maps each style name to a pair of colours, so a theme can be
    replaced without touching the drawing code.

curses is only used to draw. Its keyboard input misses many combinations (Ctrl+arrows,
Shift+function keys), so KeyParser reads the raw bytes itself and gives every key a
name such as "c-left" (Ctrl), "a-f7" (Alt) or "s-f6" (Shift).

There is one screen, so there is one UI object: the global `ui` at the end of this module.
Other modules import it and use ui.put(), ui.getkey(), ui.w, ui.h and so on. Only the main
thread may do that: curses is not made for use from several threads. Background work leaves
its state in plain attributes, and the main thread draws those.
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

# Translation table for str.translate(): control character code -> code of a visible picture.
# Unicode has a block of "control pictures" from U+2400 in the same order as the control
# characters 0-31, so ESC (27) becomes the single character ␛. DEL (127) has its picture at U+2421.
_CTRL = {i: 0x2400 + i for i in range(32)}
_CTRL[127] = 0x2421


def clean(s):
    """Make a string safe to draw (no control characters or surrogates).

    File names and file contents can hold anything. An escape character sent to the terminal
    could move the cursor or change its settings, and characters without a normal width would
    shift the rest of the row. The result has exactly as many characters as s: every unwanted
    character is replaced by one other, so positions in s remain valid in the result.
    """
    # Quick way out: nearly all text is printable, and this check runs in C.
    if s.isprintable():
        return s
    out = []
    for c in s.translate(_CTRL):
        o = ord(c)
        # U+D800-U+DFFF are surrogates: Python uses them for bytes in a file name that are not
        # valid UTF-8 ("surrogateescape"). They cannot be encoded for the terminal. The Unicode
        # categories: Cc control, Cf invisible formatting (such as the marks that reverse the
        # direction of text), Zl/Zp line and paragraph separators, Cn not assigned, Co private use.
        if 0xD800 <= o <= 0xDFFF or unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Cn", "Co"):
            # "?" for what is below U+E000 (including the surrogates), U+FFFD "�" for the rest.
            c = "?" if o < 0xE000 else "\ufffd"
        out.append(c)
    return "".join(out)


def cwidth(c):
    """Number of columns that character c takes on the screen: 0, 1 or 2.

    0 is for accents that are drawn on top of the character before them, 2 for the wide
    characters of East Asian scripts and for most emoji.
    """
    # Below U+0300 (the first combining accent) everything is one column. This covers the Latin
    # scripts, so the slower lookups below are only needed for other text.
    if c < "\u0300":
        return 1
    # Mn and Me are the marks without a width of their own (nonspacing and enclosing).
    if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Me"):
        return 0
    # "W" = wide and "F" = full width in the Unicode table; all other classes take one column.
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def swidth(s):
    """Width of string s in columns. ASCII text has one column per character: no loop needed."""
    return len(s) if s.isascii() else sum(map(cwidth, s))


def cut(s, w):
    """Longest start of s that fits in w columns.

    A wide character that would only fit halfway is left out, so the result can be one column
    narrower than w. s is not cleaned here.
    """
    if w <= 0:
        return ""
    if s.isascii():
        return s[:w]
    # n = columns used up to and including character i.
    n = 0
    for i, c in enumerate(s):
        n += cwidth(c)
        if n > w:
            return s[:i]
    return s


def fit(s, w, align="<", ell="…"):
    """Cut or pad s to exactly w columns.

    align is "<" (text on the left), ">" (on the right) or "^" (centred). ell is the character
    that shows that something was cut off; an empty string means cutting without a sign. The
    text is cleaned, so the result is always safe to draw. Used for columns in lists and
    panels, where every cell must cover exactly its own part of the row.
    """
    if w <= 0:
        return ""
    s = clean(s)
    n = swidth(s)
    if n > w:
        # One column is reserved for the ellipsis.
        s = cut(s, w - 1) + ell if ell else cut(s, w)
        # Measure again: next to a cut wide character there can be one column to spare.
        n = swidth(s)
    pad = w - n
    if align == ">":
        return " " * pad + s
    if align == "^":
        # With an odd number of spaces the extra one goes to the right.
        return " " * (pad // 2) + s + " " * (pad - pad // 2)
    return s + " " * pad


def fit_mid(s, w):
    """Like fit, but cuts out the middle (useful for paths).

    The start of a path tells where it is and the end which file it is, so the middle can be
    missed best. A third of the width is for the start and the rest for the end. Unlike fit()
    the result is not padded: it can be shorter than w.
    """
    s = clean(s)
    # It fits, or there is too little room for a start, an ellipsis and an end.
    if swidth(s) <= w or w < 5:
        return fit(s, w).rstrip()
    a = cut(s, w // 3)
    # Collect characters from the end until the room beside the start and the "…" is used up.
    tail, n = "", 0
    for c in reversed(s):
        n += cwidth(c)
        if n > w - swidth(a) - 1:
            break
        tail = c + tail
    return a + "…" + tail


def human(n):
    """Size of n bytes in a short readable form, such as "512 B", "3.4 K" or "120 M".

    The units are steps of 1024. The next unit is already used from 1000, which keeps the number
    short enough for the narrow size column of a panel. Below 100 there is one decimal, above it
    the decimal would not add anything.
    """
    n = float(n)
    for u in ("B", "K", "M", "G", "T", "P"):
        # The limits are those after rounding: 999.7 would become "1000" and 99.97 "100.0".
        if n < 999.5 or u == "P":
            # Whole bytes never have a decimal. P (peta) is the last unit, whatever the size.
            return f"{n:.0f} {u}" if u == "B" or n >= 99.95 else f"{n:.1f} {u}"
        n /= 1024


def when(t, form):
    """Time t (seconds since 1970) as local time, in a form for time.strftime().

    Archives and odd disks can contain any number as a time. If it can't be converted the result is "?"
    and not an exception, because this is called while drawing.
    """
    try:
        return time.strftime(form, time.localtime(t))
    except (ValueError, OverflowError, OSError):
        return "?"


def drop(s, n):
    """s without its first n columns, for text that is scrolled to the side.

    If the border goes through the middle of a wide character, a space takes the place of its other
    half, so that the rest stays in its column.
    """
    if s.isascii():
        return s[n:]
    for i, c in enumerate(s):
        if n <= 0:
            return " " * -n + s[i:]
        n -= cwidth(c)
    return " " * -n


def commas(n):
    """Whole number n with the separator between thousands of the current language (1,234 or 1.234)."""
    return f"{n:,}".replace(",", i18n.thousands())


# ---------------------------------------------------------------- keys


class Mouse:
    """A mouse event, delivered like a key.

    kind    "down" (pressed), "up" (released), "drag" (moved with a button held down),
            "wheelup" or "wheeldown"
    btn     0 left, 1 middle, 2 right; always 0 for the wheel
    x, y    column and row, both from 0 at the top left, the same as in ui.put()
    double  True when this is the second press of a double click
    ctrl    True when Ctrl was held while pressing
    """

    # Fixed attributes: small objects, and a typing error in a name gives an error at once.
    __slots__ = ("kind", "btn", "x", "y", "double", "ctrl")

    def __init__(self, kind, btn, x, y, double=False, ctrl=False):
        """Store the values; see the class for their meaning."""
        self.kind, self.btn, self.x, self.y, self.double, self.ctrl = kind, btn, x, y, double, ctrl


class Paste:
    """Pasted text, delivered in one piece so that it is never taken for keys.

    Without this, every line break in a pasted text would act as Enter, and a letter as a
    command in a list or the viewer. text uses "\\n" for line breaks, whatever was pasted.
    """

    def __init__(self, text):
        """text: the pasted text, with its line breaks already made uniform."""
        self.text = text


# One complete CSI sequence, the form in which terminals send most special keys:
#   ESC [               the start
#   ([0-9;<=>?:]*)      group 1, the parameters: numbers separated by ";", "<" in front for a mouse
#   [ -/]*              intermediate characters (0x20-0x2F); allowed by the standard, ignored here
#   ([@-~])             group 2, the final character (0x40-0x7E), which says what kind it is
# For example ESC [ 1 ; 5 D is Ctrl+left: parameters "1;5", final "D".
_CSI = re.compile(rb"\x1b\[([0-9;<=>?:]*)[ -/]*([@-~])")
# Key names for a final letter. The same letters are used after ESC [ and after ESC O, the
# two forms that a terminal can choose between for the arrows, Home, End and F1-F4.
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
    "E": "begin",  # the 5 in the middle of the numeric keypad, without Num Lock
}
# Key names for sequences ESC [ number ~, by number. The numbers come from the old VT220
# keyboard and have gaps (16, 22, 27, 30). 1/7 and 4/8 are both Home and End, because terminals
# differ. The Linux console and some terminals send F13-F20 for Shift+F1 to Shift+F8.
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
# Key names for single bytes. A terminal sends Ctrl+letter as the byte 1-26, which is why some
# keys cannot be told apart: Ctrl+M is Enter (13), Ctrl+I is Tab (9) and Ctrl+[ is Esc (27).
# Backspace is 127 on most terminals and 8 on others, so Ctrl+H is a backspace too. Ctrl+J (10)
# stays different from Enter because curses.nonl() leaves carriage returns as they are.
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
    """Prefix for the modifier number m of an escape sequence, such as "c-s-" for Ctrl+Shift.

    Terminals send 1 plus a sum of 1 (Shift), 2 (Alt) and 4 (Ctrl); higher bits, such as the
    Super key, are ignored. The order in the result is always c-, a-, s-, so that every
    combination has one name.
    """
    m = max(m - 1, 0)
    # A missing or zero number means that there are no modifiers.
    return ("c-" if m & 4 else "") + ("a-" if m & 2 else "") + ("s-" if m & 1 else "")


class KeyParser:
    """Turns the terminal's raw bytes into key names.

    feed() adds bytes as they come in and next() takes the first complete key out. The two are
    separate because bytes do not arrive neatly per key: one read can hold ten keys, or only
    half an escape sequence when the connection is slow.

    The hard part is the Esc key. It sends the single byte 27, and that is also the first byte
    of every special key. Only time can tell the difference, so next() answers None ("cannot
    tell yet") and the caller asks again with flush=True when nothing followed for a moment.
    """

    def __init__(self):
        """Start with an empty buffer."""
        # buf: bytes that were received but not used yet.
        # last: the previous mouse press as (time, button, x, y), to recognise a double click.
        # The -1 values can never match a real press.
        # fed: when the last bytes came in, to recognise a paste that never ends.
        self.buf = b""
        self.last = (0, -1, -1, -1)
        self.fed = 0

    def feed(self, data):
        """Add bytes read from the terminal."""
        self.buf += data
        self.fed = time.monotonic()

    def _take(self, n):
        """Remove the first n bytes from the buffer."""
        self.buf = self.buf[n:]

    def _char(self, b, flush):
        """(key, length) for an ordinary character at the start of b.

        length is the number of bytes used. (None, 0) means that the character is not complete yet,
        and ("", 1) that the first byte is no valid UTF-8 and must be skipped. With flush nothing
        more is expected, so an incomplete character counts as invalid.
        """
        c = b[0]
        if c in _SPECIAL:
            return _SPECIAL[c], 1
        # Bytes 1-26 are Ctrl+A to Ctrl+Z; 96 is the character just before "a".
        if c < 32:
            return "c-" + chr(c + 96), 1
        if c < 128:
            return chr(c), 1
        # The first byte of a UTF-8 character tells how many bytes it has: 0xC0 and up two,
        # 0xE0 and up three, 0xF0 and up four. A byte 0x80-0xBF can never be the first one.
        n = 4 if c >= 0xF0 else 3 if c >= 0xE0 else 2 if c >= 0xC0 else 1
        if len(b) < n and not flush:
            return None, 0
        try:
            return b[:n].decode(), n
        except UnicodeDecodeError:
            return "", 1

    def next(self, flush=False):
        """Take the next key from the buffer.

        Returns a key name, a Mouse or a Paste, or None when the buffer is empty or holds only the
        start of something. flush=True says that no more bytes are coming for now: a lone Esc is
        then the Esc key, and an unfinished sequence is thrown away. Only an unfinished paste gets more
        time, see step 3; until then the answer stays None. Sequences that are complete
        but unknown are skipped without a sign, so they never appear as loose characters.
        """
        while self.buf:
            b = self.buf
            # 1. Not an escape: an ordinary character or a Ctrl key.
            if b[0] != 27:
                k, n = self._char(b, flush)
                if not n:
                    return None
                self._take(n)
                if k:
                    return k
                continue
            # 2. Only an escape so far: the Esc key, or the start of a sequence.
            if len(b) == 1:
                if not flush:
                    return None
                self._take(1)
                return "esc"
            # 3. Pasted text. The terminal puts ESC[200~ before it and ESC[201~ after it (switched on
            # in UI._modes). Until the end marker is there, the paste is not complete; that also holds
            # with flush, because a long paste can have pauses. But if nothing came for 2 seconds the
            # marker was lost, and waiting for it would swallow every key. Both markers are 6 bytes long.
            if b.startswith(b"\x1b[200~"):
                end = b.find(b"\x1b[201~")
                if end < 0:
                    if not flush or time.monotonic() - self.fed < 2:
                        return None
                    end = len(b)
                self._take(end + 6)
                return Paste(b[6:end].decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n"))
            # 4. ESC [ : a CSI sequence.
            if b[1:2] == b"[":
                if b[2:3] == b"[":  # Linux console F1-F5
                    if len(b) < 4:
                        if not flush:
                            return None
                        self.buf = b""
                        return "esc"
                    self._take(4)
                    # ESC [ [ A to E are F1 to F5; 64 is the code just before "A".
                    if b"A" <= b[3:4] <= b"E":
                        return "f" + str(b[3] - 64)
                    continue
                m = _CSI.match(b)
                if not m:
                    # Not complete yet. A real sequence is never as long as 64 bytes, so beyond that
                    # it is rubbish that would block the keyboard if it were kept.
                    if not flush and len(b) < 64:
                        return None
                    self.buf = b""
                    # Exactly ESC [ and then silence: count it as Esc. Other remains are dropped.
                    return "esc" if len(b) == 2 else None
                self._take(m.end())
                k = self._csi(m[1].decode(), m[2].decode())
                # None: a sequence without a meaning here, such as the wheel pushed to the side.
                if k:
                    return k
                continue
            # 5. ESC O and one letter (SS3): F1-F4, and the arrows in some terminal modes. When only
            # ESC O has arrived and nothing follows, it is Alt+O, which is handled at step 7.
            if b[1:2] == b"O" and (len(b) > 2 or not flush):
                if len(b) < 3:
                    return None
                f = chr(b[2])
                self._take(3)
                if f in _FINAL:
                    return _FINAL[f]
                # Enter on the numeric keypad.
                if f == "M":
                    return "enter"
                continue
            # 6. Two escapes: the first one is the Esc key. The second stays in the buffer, because
            # it can be the start of a sequence.
            if b[1] == 27:
                self._take(1)
                return "esc"
            # 7. An escape followed by a character: that is how terminals send Alt+character.
            k, n = self._char(b[1:], flush)
            if not n:
                return None
            self._take(1 + n)
            # Useful where the desktop or the terminal keeps the function keys for itself. This is Alt with a
            # digit, or Esc and a digit so fast that they arrive together. App.key() takes care of an Esc
            # with a digit shortly after it.
            if k.isdigit() and k.isascii():  # Alt/Esc + digit = function key
                return "f10" if k == "0" else "f" + k
            if k:
                return "a-" + k
        return None

    def _csi(self, par, fin):
        """Meaning of a CSI sequence: a key name, a Mouse, or None when it is unknown.

        par is the text of the parameters and fin the final character; see _CSI.
        """
        # Mouse, in the "SGR" form: ESC [ < b ; x ; y and then M (pressed or moved) or m (released).
        # b is a sum: 0-3 the button, 4 Shift, 8 Alt, 16 Ctrl, 32 moving, 64 the wheel, 128 the extra
        # buttons such as "back". With 64 the lowest bits are 0 up, 1 down, 2 left and 3 right. The extra
        # buttons and scrolling to the side have no function here.
        if par.startswith("<") and fin in "Mm":
            try:
                b, x, y = (int(v) for v in par[1:].split(";"))
            except ValueError:
                return None
            x, y = x - 1, y - 1  # the terminal counts from 1, curses from 0
            if b & 128 or b & 66 == 66:
                return None
            if b & 64:
                return Mouse("wheelup" if b & 1 == 0 else "wheeldown", 0, x, y)
            btn = b & 3
            if b & 32:
                return Mouse("drag", btn, x, y)
            if fin == "m":
                return Mouse("up", btn, x, y)
            # Two presses of the same button on the same cell within 0.4 s are a double click.
            now = time.monotonic()
            t, lb, lx, ly = self.last
            dbl = now - t < 0.4 and (lb, lx, ly) == (btn, x, y)
            # After a double click start again, so a third press is not a second double click.
            self.last = (0, -1, -1, -1) if dbl else (now, btn, x, y)
            return Mouse("down", btn, x, y, dbl, bool(b & 16))
        # ESC [ Z is Shift+Tab ("back tab").
        if fin == "Z":
            return "btab"
        # The numbers between the ";". A part can have sub-parameters after ":", of which only the
        # first counts; an empty part means the default value 1. The second number, if present,
        # holds the modifiers.
        nums = [int(p.split(":")[0]) if p.split(":")[0].isdigit() else 1 for p in par.split(";")]
        mod = _mods(nums[1]) if len(nums) > 1 else ""
        if fin == "~":
            # ESC [ 27 ; modifiers ; code ~ : xterm's form for keys that have no sequence of
            # their own, with the character code as third number.
            if nums[0] == 27 and len(nums) > 2:
                return self._u(nums[2], mod)
            k = _TILDE.get(nums[0])
            return mod + k if k else None
        # ESC [ code ; modifiers u : the newer form for the same purpose ("CSI u").
        if fin == "u":
            return self._u(nums[0], mod)
        # What is left are the letters: ESC [ A, or with modifiers ESC [ 1 ; 5 A.
        k = _FINAL.get(fin)
        return mod + k if k else None

    @staticmethod
    def _u(code, mod):
        """Key name for a character code with modifiers (the prefix that _mods made).

        None if code is not a valid character. These forms are not switched on by QC itself, but a
        terminal can be set to send them always.
        """
        try:
            k = _SPECIAL.get(code) or chr(code)
        except (ValueError, OverflowError):  # no such character
            return None
        if k == "tab" and mod == "s-":
            return "btab"
        # Shift with a character is already in the character itself (A, !), so no "s-" is added.
        return k if mod == "s-" and len(k) == 1 else mod + k


# ---------------------------------------------------------------- colours

# The colours by name: (256-colour, 8-colour, bold in 8-colour mode)
# The first number is an index in the palette of 256 colours: 16-231 are a cube of 6x6x6
# colours, 232-255 greys from dark to light. These are the same on almost every terminal, unlike
# 0-15, which the user's terminal theme can change. The second number is the nearest of the 8 basic
# colours, for terminals without the large palette; there, bold also makes a colour brighter,
# which gives a few more to choose from.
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
    # old monitors: one colour each, in normal, low (.lo) and high (.hi) strength; see _monitor()
    "phos": (77, 2, 1),
    "phos.lo": (34, 2, 0),
    "phos.hi": (157, 7, 1),
    "amber": (214, 3, 1),
    "amber.lo": (172, 3, 0),
    "amber.hi": (229, 7, 1),
}

# Style name -> (foreground, background), both names from COL. This is the default theme and at the
# same time the complete list of styles: the functions below derive other themes from it.
# ".on" is the chosen item, ".t" a title and ".dim" something less important.
NORTON = {
    "panel": ("lcyan", "blue"),  # file panels: ordinary files and other text
    "frame": ("lcyan", "blue"),  # the lines around panels
    "title": ("lcyan", "blue"),  # title (path) of the panel that is not active
    "title.on": ("black", "cyan"),  # title of the active panel
    "head": ("yellow", "blue"),  # column headings and other headings
    "sel": ("yellow", "blue"),  # selected files
    "cur": ("black", "cyan"),  # the cursor bar
    "cursel": ("yellow", "cyan"),  # the cursor bar on a selected file
    "curoff": ("white", "steel"),  # not used: Panel.style() shows no cursor in the panel that is not active
    "dir": ("white", "blue"),  # folders
    "exec": ("lgreen", "blue"),  # programs; also "added" marks of git
    "link": ("cyan", "blue"),  # symbolic links
    "bad": ("lred", "blue"),  # errors, broken links, conflicts
    "arch": ("lmagenta", "blue"),  # archives
    "media": ("orange", "blue"),  # pictures, sound and video
    "src": ("lblue", "blue"),  # source code
    "dim": ("cyan", "blue"),  # less important text, such as files that git ignores
    "cmd": ("grey", "black"),  # the command line
    "fnum": ("grey", "black"),  # numbers in the function key bar
    "fkey": ("black", "cyan"),  # labels in the function key bar
    "menu": ("black", "cyan"),  # menu bar and open menu
    "menu.on": ("white", "black"),
    "menu.dim": ("dgrey", "cyan"),
    "dlg": ("black", "grey"),  # dialogs
    "dlg.t": ("blue", "grey"),
    "dlg.on": ("black", "cyan"),
    "dlg.in": ("white", "blue"),  # input field in a dialog
    "dlg.insel": ("black", "cyan"),  # input field of which the text will be replaced by typing
    "dlg.dim": ("dgrey", "grey"),
    "err": ("white", "red"),  # warnings and errors: the same three as for dialogs
    "err.t": ("yellow", "red"),
    "err.on": ("black", "grey"),
    "shadow": ("dgrey", "black"),  # the shadow at the edge of dialogs
    "text": ("lcyan", "blue"),  # text in the viewer and the editor
    "bar": ("black", "cyan"),  # title bar of viewer, editor and other full screens
    "hit": ("black", "yellow"),  # text that was found
    "mark": ("black", "cyan"),  # selected text in the editor
    # syntax highlighting: keyword, string, comment, number, and added/deleted lines of a diff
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
    """Make a theme from NORTON by replacing its blue and cyan backgrounds.

    bg     background in place of blue (panels, viewer, editor, input fields)
    fg     ordinary text there, in place of light cyan
    dim    less important text there, in place of cyan
    on_bg  background in place of cyan (cursor, menus, function keys)
    on_fg  text on on_bg, in place of black
    bar    another background for the cyan parts that are not a cursor, if wanted; no theme uses it now

    Grey dialogs and red errors keep their colours. Returns a new dictionary; callers change
    single styles in it afterwards.
    """
    t = {}
    for k, (f, b) in NORTON.items():
        if b == "blue":
            b = bg
            f = {"lcyan": fg, "cyan": dim}.get(f, f)
        elif b == "cyan":
            # These four show a choice; with bar set, only they keep the on_bg colour.
            b = on_bg if not bar or k in ("cur", "cursel", "title.on", "mark") else bar
            f = on_fg if f == "black" else f
        t[k] = (f, b)
    return t


def _black(fg, dim, accent, **more):
    """A theme on black: dialogs are black too, and everything chosen is black on the accent.

    fg is ordinary text, dim less important text and accent the background of what is chosen.
    more sets single styles: a colour name means that colour on black, a tuple is (foreground,
    background). A keyword argument cannot contain a dot, so dlg_in stands for "dlg.in". For the
    style "del", which is a reserved word in Python, callers use **{"del": …}.
    """
    t = {}
    for k, (f, b) in NORTON.items():
        if b == "cyan":
            t[k] = ("black", accent)
        # Already on black in NORTON: command line, function key numbers, chosen menu line, shadow.
        elif b == "black":
            t[k] = (f, b)
        else:
            # Blue panels, grey dialogs and red errors all become black, so their black text
            # must become fg to stay visible.
            t[k] = ({"lcyan": fg, "cyan": dim, "dgrey": dim, "black": fg}.get(f, f), "black")
    more = {k.replace("_", "."): v for k, v in more.items()}
    return t | {k: v if isinstance(v, tuple) else (v, "black") for k, v in more.items()}


def _monitor(name):
    """A screen with one colour in three strengths.

    name is the colour in COL; name.lo and name.hi are its weaker and stronger form. An old
    monochrome monitor could only show differences in brightness, so the styles that have a
    colour of their own elsewhere are divided over these three.
    """
    fg, lo, hi = name, name + ".lo", name + ".hi"
    t = _black(fg, lo, fg, dlg_t=hi, dlg_in=(hi, "night2"), curoff=(hi, "dgrey"), cursel=("black", hi))
    for k in ("sel", "dir", "head", "bad", "kw", "del", "high", "menu.on"):  # stands out: bright
        t[k] = (hi, "black")
    for k in ("exec", "arch", "media", "src", "str", "num", "add", "mid", "cmd", "fnum"):  # ordinary strength
        t[k] = (fg, "black")
    # The rest: weak for quiet things, and bright as a background for errors and search hits.
    t |= {"low": (lo, "black"), "track": ("night2", "black"), "menu.dim": ("night2", fg), "hit": ("black", hi)}
    return t | {"err": ("black", hi), "err.t": ("black", hi), "err.on": (hi, "black"), "link": (lo, "black")}


# The tests calculate whether the themes made for reading well (contrast, cb-rg, cb-by, light, green
# and amber) have enough contrast, and whether the colours of the two colour-blind ones stay different
# in a simulation. Most things don't rely on colour alone: git marks are different characters, root mode
# says "root:" in the title, and selected files also have a √, except in the brief view.
# id -> (name for the user, styles). The id is stored in the settings; the name is translated with
# T() when it is shown. Every theme has all styles of NORTON.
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
            # Ordinary text, frames and bars are grey on black or the reverse. What stands for a kind
            # of file or for an error keeps the colour it has in NORTON; only links are grey too.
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
        # Text must have a contrast of at least 7 to 1, the strictest level (AAA) of the WCAG
        # guidelines for accessibility; for the other themes that the tests check, 4.5 to 1 is enough.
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
        # The only light one, so nearly all styles are set by hand, grouped by colour. The
        # dictionary is written from groups to single styles.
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
    """The screen. layers holds what is drawn, from the panels up to the top dialog.

    A layer is any object with a draw() method. redraw() clears the screen and lets every layer
    draw itself, from the bottom up, so a dialog simply covers what is below it. Nobody has to
    remember what was under a dialog: when it closes it leaves the list, and the next redraw
    shows the rest. This costs little, as curses only sends the cells that really changed.
    """

    def __init__(self):
        """Only prepare the fields; start() takes over the terminal."""
        # The parser with bytes that are not used yet.
        self.keys = KeyParser()
        # What is on the screen, the lowest first. The last one normally gets the keys.
        self.layers = []
        # Where to show the text cursor, as (row, column), or None to hide it. The input field or
        # editor that has the focus sets it while drawing.
        self.cursor = None
        # Style name -> curses attribute, for the current theme; filled by set_theme().
        self.styles = {}
        # (foreground number, background number) -> number of the curses colour pair.
        self.pairs = {}
        # Key in THEMES. It can be changed before start(), which then applies it.
        self.theme = "norton"
        # True while QC has the terminal; False before start() and while another program runs.
        self.active = False
        # Time of the last key or mouse event; the main screen uses it to start the screensaver.
        self.last_key = time.monotonic()
        # Height and width in cells. The usual 24x80 until start() knows the real size.
        self.h, self.w = 24, 80

    def start(self):
        """Take over the terminal. Called once, by the main thread (signal handlers require that).

        Besides starting curses this sets self.scr (the curses window for the whole screen) and
        the wake-up pipe self.wake_r/self.wake_w, which lets getkey() notice a new window size.
        """
        # curses uses the locale to know how to send characters. If the user's locale is not UTF-8,
        # try two that are, because the frames and many file names need it. If there is none, go on
        # with what there is.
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
        # noecho: typed characters are not shown by the terminal. raw: every key arrives at once and
        # as itself, also Ctrl+C, Ctrl+Z, Ctrl+S and Ctrl+Q, which would otherwise stop or pause the
        # program. nonl: Enter stays byte 13 and is not turned into 10 (Ctrl+J). typeahead(-1): curses
        # must not look at waiting input to postpone drawing, as the input is read here.
        curses.noecho()
        curses.raw()
        curses.nonl()
        curses.typeahead(-1)
        curses.start_color()
        # Python writes the number of each received signal to this pipe ("wakeup fd"), and getkey()
        # waits for it together with the keyboard. Without it, select() would just go on waiting after
        # a signal. Non-blocking, so that a full or an empty pipe can never stop the program.
        self.wake_r, self.wake_w = os.pipe()
        os.set_blocking(self.wake_r, False)
        os.set_blocking(self.wake_w, False)
        # SIGWINCH = the window has a new size. The handler does nothing, but there must be one:
        # without a Python handler no number is written to the pipe.
        signal.signal(signal.SIGWINCH, lambda *a: None)
        signal.set_wakeup_fd(self.wake_w, warn_on_full_buffer=False)
        self.active = True
        self.h, self.w = self.scr.getmaxyx()
        self.set_theme(self.theme)
        self._modes(True)

    def _modes(self, on):
        """Switch the terminal's special input on or off.

        ESC [ ? number h switches a mode on, and with l at the end off:
          1002  report mouse buttons, and movement while a button is held down
          1006  send those reports as readable numbers (SGR), without a limit of 223 columns
          2004  put markers around pasted text; see Paste
        These are not part of curses, so they are written directly. They must be off when another
        program or the shell gets the terminal, or it would receive strange characters.
        """
        c = "h" if on else "l"
        sys.stdout.write(f"\x1b[?1002{c}\x1b[?1006{c}\x1b[?2004{c}")
        sys.stdout.flush()  # now, not after curses has sent something else

    def stop(self):
        """Give the terminal back in its normal state: at the end, or before another program runs.

        Safe to call twice. resume() is the reverse.
        """
        if self.active:
            self.active = False
            self._modes(False)
            # Not every terminal can show or hide the cursor; that is no reason to fail here.
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            curses.endwin()

    def resume(self):
        """Take the terminal back after stop(), when another program has used it.

        The next redraw() starts drawing again; resize() makes sure that it draws everything, and
        notices when the window got another size in the meantime.
        """
        self.active = True
        curses.raw()  # the other program may have changed this setting
        self._modes(True)
        self.resize()

    def resize(self):
        """Adapt to the current window size and draw everything again at the next refresh."""
        # Ask the terminal itself and tell curses. A minimum of 2 because curses cannot work with
        # an empty screen.
        try:
            sz = os.get_terminal_size(sys.stdout.fileno())
            curses.resizeterm(max(sz.lines, 2), max(sz.columns, 2))
        except (OSError, curses.error):
            pass
        self.scr.clearok(True)  # do not trust what is on the screen now: clear it and send every cell
        self.h, self.w = self.scr.getmaxyx()

    def set_theme(self, name):
        """Choose a theme by its key in THEMES; an unknown name gives the Norton theme.

        Computes the curses attribute of every style in advance, so that put() only has to look
        one up. The change is visible at the next redraw().
        """
        self.theme = name if name in THEMES else "norton"
        self.styles = {}
        for k, (f, b) in THEMES[self.theme][1].items():
            self.styles[k] = self._attr(f, b)

    def _attr(self, f, b):
        """curses attribute for text in colour f on background b (names from COL).

        curses works with numbered pairs of colours that must be defined first. Each combination
        gets its number when it is needed for the first time, and keeps it in self.pairs, also after
        a change of theme. The screensaver uses this method for colours outside the themes.
        """
        if curses.COLORS >= 256:
            fc, bc, attr = COL[f][0], COL[b][0], 0
        else:
            fc, bc, attr = COL[f][1], COL[b][1], curses.A_BOLD if COL[f][2] else 0
        if (fc, bc) not in self.pairs:
            # Pair 0 is fixed (the terminal's own colours), so counting starts at 1.
            n = len(self.pairs) + 1
            if n >= min(curses.COLOR_PAIRS, 32767):
                return attr  # no numbers left: better the default colours than an error
            curses.init_pair(n, fc, bc)
            self.pairs[fc, bc] = n
        return curses.color_pair(self.pairs[fc, bc]) | attr

    # ---- drawing
    def put(self, y, x, s, style, w=None):
        """Draw string s at row y and column x in a style; the basis of all drawing.

        With w the text is cut or padded to exactly w columns, and cleaned. Without w the caller must
        have cleaned it. What falls outside the screen is cut off, so callers need not check whether
        things fit: that also keeps a tiny window from causing errors.
        """
        if w is not None:
            s = fit(s, w)
        if not 0 <= y < self.h or x >= self.w:
            return
        # Starts left of the screen: drop the part that cannot be seen.
        if x < 0:
            s, x = s[-x:], 0
        s = cut(s, self.w - x)
        if s:
            try:
                self.scr.addstr(y, x, s, self.styles[style])
            except curses.error:
                # Writing the cell in the bottom right corner does draw it, but then curses
                # cannot move the cursor any further and reports an error.
                pass

    def fill(self, y, x, h, w, style, ch=" "):
        """Fill a rectangle of h rows and w columns with character ch, as a rule to clear it."""
        for i in range(h):
            self.put(y + i, x, ch * w, style)

    def frame(self, y, x, h, w, style, title="", tstyle=None, double=True):
        """Draw a frame of h by w cells with its top left corner at (y, x).

        title is shown in the middle of the top line, shortened if needed, in style tstyle (default:
        the style of the frame). double chooses double lines, otherwise single ones. The inside is
        not touched; use fill() first.
        """
        # Four corners (top left, top right, bottom left, bottom right), horizontal and vertical.
        a, b, c, d, hz, vt = "╔╗╚╝═║" if double else "┌┐└┘─│"
        self.put(y, x, a + hz * (w - 2) + b, style)
        for i in range(1, h - 1):
            self.put(y + i, x, vt, style)
            self.put(y + i, x + w - 1, vt, style)
        self.put(y + h - 1, x, c + hz * (w - 2) + d, style)
        if title:
            # 6 = two corners, a space on both sides of the title and at least one line on each side.
            t = " " + fit_mid(title, w - 6) + " "
            self.put(y, x + (w - swidth(t)) // 2, t, tstyle or style)

    def shadow(self, y, x, h, w):
        """Draw the shadow of a box of h by w cells at (y, x): the box seems to lie on top.

        The shadow is a strip of two columns to the right and one row below. Two columns, because a
        cell is about twice as high as it is wide. Only the colour of those cells changes (chgat);
        the text that is already there stays readable.
        """
        st = self.styles["shadow"]
        for i in range(1, h + 1):
            yy = y + i
            # Row by row, one lower than the box: beside it two cells, and under it the whole width,
            # moved two columns to the right.
            xx, n = (x + w, 2) if i < h else (x + 2, w)
            if 0 <= yy < self.h and xx < self.w and xx >= 0:
                try:
                    self.scr.chgat(yy, xx, min(n, self.w - xx), st)
                except curses.error:
                    pass

    def redraw(self):
        """Draw all layers and send the changes to the terminal.

        Each layer can set self.cursor, and the last one to do so wins: the highest layer that wants a
        cursor. A layer without an input field does not hide the cursor of one below it.
        """
        self.cursor = None
        self.scr.erase()
        # A copy, so that a change of the list while drawing does no harm.
        for l in list(self.layers):
            l.draw()
        try:
            # The real cursor goes where the text cursor must be, or it is hidden.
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
        """Next key, Mouse, Paste or "resize"; None when the time is up.

        timeout is in seconds, None waits without end. Callers with something to refresh, such as a
        clock or the progress of a job, use a timeout and draw again when they get None. After
        "resize" the new size is already in self.h and self.w; the caller only has to redraw. Raises
        EOFError when the terminal is gone.
        """
        end = None if timeout is None else time.monotonic() + timeout  # the moment to stop waiting
        while True:
            # Keys that are already in the buffer come first: one read can hold several.
            k = self.keys.next()
            if k is not None:
                self.last_key = time.monotonic()
                return k
            t = None if end is None else max(0, end - time.monotonic())
            # An unfinished sequence is waiting, perhaps just the Esc key. 0.05 s is long enough
            # for the rest of a sequence to arrive, and too short to notice when pressing Esc.
            if self.keys.buf:
                t = 0.05
            # Wait for the keyboard (0 = standard input) or for a signal.
            r = select.select([0, self.wake_r], [], [], t)[0]
            if self.wake_r in r:
                try:
                    # Read everything: several signals can have come in together. Each byte is the
                    # number of one signal. Others than SIGWINCH only wake the loop.
                    sigs = os.read(self.wake_r, 512)
                except BlockingIOError:
                    sigs = b""
                if signal.SIGWINCH in sigs:
                    self.resize()
                    return "resize"
            if 0 in r:
                # Large enough to get a big paste in few steps.
                data = os.read(0, 65536)
                if not data:
                    raise EOFError("terminal closed")  # nothing to read although select() said so: end of input
                self.keys.feed(data)
            elif not r:
                # Nothing came within the time. If something is waiting in the buffer, its time is up:
                # decide with what there is. Otherwise this was the caller's timeout.
                if self.keys.buf:
                    k = self.keys.next(flush=True)
                    if k is not None:
                        self.last_key = time.monotonic()
                        return k
                    if end is not None and time.monotonic() > end:
                        return None
                    continue
                return None


# The one screen of the program. Importing this module does not touch the terminal; start() does.
ui = UI()
