"""Viewer (F3): text, hex, C64 BASIC, search; also used for Quick view.

A large file (more than 32 MiB) is mapped into memory instead of read, and only the rows on
screen are worked out. That is why a file of many gigabytes opens at once.

The place in the file is therefore a byte offset and not a line number: counting lines would
mean reading everything before it. Moving up and down looks for the nearest line break around
that offset. The percentage in the title bar comes from the offset too.

Parts of this module:

  highlight, lang_for   syntax colours, line by line; the editor uses them as well
  basic_list            turns a tokenized Commodore 64 BASIC program into readable text
  Viewer                the viewer itself: run() for the full screen, draw_in() inside a panel
  fkeys, fkey_at        the function key bar at the bottom, shared with the main screen and editor

Texts that QC makes itself, such as the help, a diff or a log, are shown in the same viewer by
passing data instead of a path.
"""

import mmap
import os
import re

from .i18n import T
from .term import Mouse, clean, commas, cut, cwidth, drop, fit, swidth, ui
from .widgets import choose, error, form, prompt

# Encodings to choose from with F8. The last one, UTF-16, is not offered there: a file that starts with
# its byte order mark is recognised, and converted when it is opened. That is only done for the "little
# endian" form (low byte first), the one that Windows writes.
ENCODINGS = ["utf-8", "cp1252", "latin-1", "cp437", "cp850", "utf-16-le"]
# Longest line in bytes. Longer lines are shown in pieces of this size, so that a file without line
# breaks (binary, or JSON on one line) does not have to be searched from end to end for each row.
MAXLINE = 16384

# ---------------------------------------------------------------- syntax highlighting

# A language is a tuple (start of a comment, keywords separated by spaces). _C covers all languages
# that look like C, with their keywords together: a word too many in colour does no harm, and one
# list is enough. In the same way _PY is for Python and Ruby, _SH for shells, _ASM for assembler (6502
# and some x86), _BAS for BASIC and _CFG for settings files.
_C = (
    "//",
    "if else for while do switch case break continue return struct union enum typedef static const void int "
    "char long short unsigned signed float double bool auto class public private protected virtual new delete this "
    "namespace using template typename include define ifdef ifndef endif import package func fn let mut pub impl "
    "trait match use mod type interface extends implements throw throws try catch finally null nullptr true false "
    "var function async await export default from of in instanceof typeof undefined string go defer chan map range",
)
_PY = (
    "#",
    "and as assert async await break class continue def del elif else except finally for from global if import "
    "in is lambda nonlocal not or pass raise return try while with yield None True False self match case print",
)
_SH = (
    "#",
    "if then else elif fi for while until do done case esac in function return local export readonly echo exit "
    "set unset source cd test shift trap sudo",
)
_ASM = (
    ";",
    "lda ldx ldy sta stx sty tax tay txa tya tsx txs pha pla php plp and ora eor bit adc sbc cmp cpx cpy inc "
    "inx iny dec dex dey asl lsr rol ror jmp jsr rts rti brk nop bcc bcs beq bmi bne bpl bvc bvs clc cld cli clv "
    "sec sed sei mov push pop call ret add sub mul div xor or not lea",
)
_BAS = (
    "rem",
    "end for next data input dim read let goto run if restore gosub return stop on wait load save verify def "
    "poke print cont list clr cmd sys open close get new tab to fn spc then not step and or sgn int abs usr fre pos "
    "sqr rnd log exp cos sin tan atn peek len str$ val asc chr$ left$ right$ mid$ go else while wend",
)
_CFG = ("#", "true false yes no on off null")
# File name extension -> language. A name without a dot, such as "makefile", counts as extension.
LANGS = {}
for _exts, _l in (
    ("c h cc cpp hpp cxx java js jsx ts tsx go rs php cs swift kt css scss qml json", _C),
    ("py pyw rb", _PY),
    ("sh bash zsh fish bashrc profile", _SH),
    ("asm s a65 inc", _ASM),
    ("bas", _BAS),
    ("ini conf cfg toml yaml yml service desktop makefile cmake", _CFG),
):
    for _e in _exts.split():
        LANGS[_e] = _l
# Language -> compiled regular expression; made by highlight() when it is first needed.
_compiled = {}


def lang_for(name, first=""):
    """Language of a file by its name: one of the tuples above, "diff", or None if unknown.

    first is the first line of the file, for scripts without an extension: "#!" followed by the
    name of the interpreter.
    """
    n = name.rpartition("/")[2].lower()  # file name without its folder
    if n.endswith((".diff", ".patch")):
        return "diff"
    l = LANGS.get(n.rpartition(".")[2])
    if l is None and first.startswith("#!"):
        # "python" first, because the test for "sh" is much wider.
        l = _PY if "python" in first else _SH if "sh" in first else None
    return l


def highlight(line, lang):
    """List of (text, style) for one line.

    The parts together are exactly the line, so the caller can count positions in it. lang is what
    lang_for() returned. The styles are names from the theme.

    Each line is treated by itself. That is not perfect, for instance in a string of several
    lines, but it means that any place in a large file can be shown without reading what is
    before it. The viewer even calls this for each screen row of a wrapped line. lang may be None: then
    everything is ordinary text.
    """
    if not lang:
        return [(line, "text")]
    # A diff is coloured by the first characters of the line. The names of the files (+++ and ---)
    # must be tested before the added and deleted lines (+ and -).
    if lang == "diff":
        st = (
            "num"
            if line.startswith("@@")
            else "head"
            if line.startswith(("+++", "---"))
            else "add"
            if line.startswith("+")
            else "del"
            if line.startswith("-")
            else "text"
        )
        return [(line, st)]
    rx = _compiled.get(lang)
    if rx is None:
        # Build one expression that finds strings, comments, numbers and keywords. The name of the
        # group that matched is at the same time the name of the style.
        #
        # cm, the comment: from the sign to the end of the line. In BASIC it starts with REM; a
        # line that starts with ";" is one that basic_list() added.
        com, words = lang
        cm = r"rem.*|^;.*" if com == "rem" else re.escape(com) + ".*"
        # Languages like C also have /* … */, possibly without its end on this line. A line that
        # starts with "*" is taken for the middle of such a comment, if a space or / follows it.
        if com == "//":
            cm += r"|/\*.*?(?:\*/|$)|^\s*\*(?=[\s/]).*"
        # The longest keywords first, because the first alternative that fits is taken: otherwise
        # "go" would be found in "goto" in BASIC, where no word boundary is required.
        kw = "|".join(re.escape(w) for w in sorted(words.split(), key=len, reverse=True))
        flags = re.I if lang in (_ASM, _BAS) else 0  # capitals do not matter in these two
        # str  "…" with \x as escape; the closing quote may be missing. '…' and `…` need theirs, so
        #      that a single apostrophe in a text does not colour the rest of the line.
        # num  not directly after a letter: digits, also with $, %, # or 0x in front, as in $01, #10 or
        #      0xFF. In assembly $ is the sign for hex, so there $D020 is a number too; elsewhere such a
        #      word is the name of a variable. In BASIC simply digits, as in GOTO100, also with $ in front.
        # kw   whole words only: no letter, digit, "." or "$" before it and no letter or digit after
        #      it. In BASIC without that condition, because there FORI=1TO10 is normal.
        # Strings come first: a comment sign within a string is part of the string.
        num = r"\$?\d[\d.]*"
        if lang is not _BAS:
            hexa = r"\$[\da-fA-F]+|" if lang is _ASM else ""
            num = rf"(?<!\w)(?:0[xX][\da-fA-F_]+|{hexa}[$%#]?\d[\da-fA-F_.]*)\b"
        rx = _compiled[lang] = re.compile(
            rf"(?P<str>\"(?:[^\"\\]|\\.)*\"?|'(?:[^'\\]|\\.)*'|`[^`]*`)|(?P<com>{cm})|"
            rf"(?P<num>{num})|(?P<kw>{'' if lang is _BAS else r'(?<![\w.$])'}(?:{kw}){'' if lang is _BAS else r'(?!\w)'})",
            flags,
        )
    # Go through the matches; what lies between them is ordinary text. p = end of the last one.
    out, p = [], 0
    for m in rx.finditer(line):
        if m.start() > p:
            out.append((line[p : m.start()], "text"))
        out.append((m[0], m.lastgroup))
        p = m.end()
    if p < len(line):
        out.append((line[p:], "text"))
    return out


# ---------------------------------------------------------------- C64 BASIC V2

# The BASIC V2 keywords in the order of their codes: the first is 128 (END), the last 203 (GO). In a
# program in memory or on disk, each keyword is one byte.
_TOK = (
    "END FOR NEXT DATA INPUT# INPUT DIM READ LET GOTO RUN IF RESTORE GOSUB RETURN REM STOP ON WAIT LOAD SAVE "
    "VERIFY DEF POKE PRINT# PRINT CONT LIST CLR CMD SYS OPEN CLOSE GET NEW TAB( TO FN SPC( THEN NOT STEP + - * / "
    "^ AND OR > = < SGN INT ABS USR FRE POS SQR RND LOG EXP COS SIN TAN ATN PEEK LEN STR$ VAL ASC CHR$ LEFT$ "
    "RIGHT$ MID$ GO"
).split()
# PETSCII control codes in strings, such as colours and cursor movements. On a C64 these appear as
# reversed characters; here they get the names in braces that are usual in printed listings.
_PET = {
    5: "{wht}",
    13: "{ret}",
    14: "{lower}",
    17: "{down}",
    18: "{rvs on}",
    19: "{home}",
    28: "{red}",
    29: "{right}",
    30: "{grn}",
    31: "{blu}",
    129: "{orng}",
    144: "{blk}",
    145: "{up}",
    146: "{rvs off}",
    147: "{clr}",
    149: "{brn}",
    150: "{lred}",
    151: "{gry1}",
    152: "{gry2}",
    153: "{lgrn}",
    154: "{lblu}",
    155: "{gry3}",
    156: "{pur}",
    157: "{left}",
    158: "{yel}",
    159: "{cyn}",
}


# Characters of the C64 that differ from ASCII.
_SIGN = {92: "£", 94: "↑", 95: "←", 255: "π"}


def basic_list(data):
    """BASIC listing of a PRG, or None if it is not BASIC.

    data is the start of the file, as bytes. A PRG starts with the address where it is loaded, low
    byte first; for BASIC that is $0801. Then follow the lines, each as:

      2 bytes  address of the next line, 0 at the end of the program
      2 bytes  line number
      ...      text with keywords as single bytes
      1 byte   0

    Often there is machine code after the program, started by a SYS in it; the listing then tells
    where that begins.
    """
    if len(data) < 8 or data[:2] != b"\x01\x08":
        return None
    # p = position in data of the current line.
    out, p = [], 2
    while p + 4 < len(data):
        nxt = data[p] | data[p + 1] << 8  # address of the next line, low byte first
        if nxt == 0:
            break
        num = data[p + 2] | data[p + 3] << 8
        end = data.find(b"\0", p + 4)
        # No end, longer than a BASIC line can be, or a link to before the program: then this is
        # no BASIC any more. The lines so far are kept.
        if end < 0 or end - p > 260 or nxt <= 0x801:
            break
        # Within quotes the bytes are characters and not keywords, and after REM as well.
        s, quote, rem = f"{num} ", False, False
        for c in data[p + 4 : end]:
            if c == 34:  # a double quote
                quote = not quote
            if c >= 128 and not quote and not rem and c - 128 < len(_TOK):
                s += _TOK[c - 128]
                rem = c == 143  # 143 is REM
            elif c in _PET:
                s += _PET[c]
            elif c in _SIGN:
                s += _SIGN[c]
            elif 32 <= c < 96:
                s += chr(c)
            # All other bytes as their code, such as {$a0}.
            else:
                s += f"{{${c:02x}}}"
        out.append(s)
        p = end + 1
    if not out:
        return None
    # After the two zero bytes that end the program. More than 2 bytes there means that something
    # else follows. Its address: 2049 is $0801, and the 2 bytes of the load address before it make
    # up for the 2 zero bytes.
    rest = len(data) - p - 2
    head = [T("; C64 BASIC, load address $0801, {0} bytes").format(len(data))]
    if rest > 2:
        head.append(T("; followed by {0} bytes of machine code/data from ${1}").format(rest, f"{2049 + p:04x}"))
    return "\n".join(head + [""] + out) + "\n"


# ---------------------------------------------------------------- viewer


class Viewer:
    """Shows one file. top is the byte offset of the first row on screen.

    raw    the contents as they are in the file: bytes, or a memory map; UTF-16 is converted to UTF-8
    data   what is shown; differs from raw for a BASIC listing. Offsets always refer to data
    basic  the listing if the file is shown as BASIC, otherwise None
    enc    encoding for text
    hex    True for the hex view
    lang   language for the colours, see lang_for()
    wrap   True when long lines continue on the next row; left is then always 0
    left   number of columns scrolled to the right, without wrap
    pat    compiled search pattern (for bytes), or None
    hit    place of the match that was found, as (start, end) in data, or None
    rect   where it was last drawn: (row, column, height, width); movement depends on the size
    last   how far the screen shows the file, for the percentage: in text the offset of the last row on
           screen, in hex the end of that row, and the size of data if there is room left below the end

    A viewer can be used once: run() closes the file at the end.
    """

    def __init__(self, title, path=None, data=None, lang=None, start_hex=None):
        """Open a file, or show data (bytes) under a title.

        title      name in the title bar; its extension decides about colours and BASIC
        path       the file to open; only used without data
        lang       language for the colours, if the title does not tell
        start_hex  True or False chooses the view; None decides by the contents. A BASIC listing is only
                   made at once with None; otherwise F9 can do it

        Raises OSError when the file cannot be opened.
        """
        self.title, self.path = title, path
        self.file = None
        if data is None:
            size = os.path.getsize(path)
            self.file = open(path, "rb")
            # A memory map is only useful for a large file: the kernel then reads just the parts that
            # are used. A file in /proc reports size 0 and cannot be mapped, but it can be read.
            if size > 32 << 20:
                data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
            else:  # also /proc, which reports size 0
                data = self.file.read(32 << 20)  # 32 << 20 is 32 MiB
        self.raw = self.data = data
        self.basic = None
        self.enc = "utf-8"
        # Look at the first 4 KB to choose an encoding and a view.
        head = bytes(data[:4096])
        if head[:2] == b"\xff\xfe":
            # A UTF-16 byte order mark. Convert everything to UTF-8, since the rest of the class
            # looks for line breaks and offsets in bytes.
            self.data = self.raw = bytes(data[2:]).decode("utf-16-le", "replace").encode()
            head = self.data[:4096]
        else:
            try:
                head.decode()
            except UnicodeDecodeError as e:
                # No valid UTF-8, so probably an older Western encoding. But if there is more than these
                # 4 KB, an error in the last few bytes can also be a character that was cut in two, and
                # does not count.
                if e.start < len(head) - 4 or len(data) <= len(head):
                    self.enc = "cp1252"
        self.hex = start_hex if start_hex is not None else b"\0" in head  # a zero byte does not occur in text
        # A C64 program. "~2" is what the disk image reader adds to a second file of the same name.
        # 64 KB is all the memory that a C64 has.
        if title.lower().endswith((".prg", ".prg~2")) and start_hex is None:
            self.basic = basic_list(bytes(data[:65536]))
            if self.basic:
                self.data, self.hex, self.enc, lang = self.basic.encode(), False, "utf-8", _BAS
        self.lang = lang or lang_for(title, head[:80].decode("latin-1").split("\n")[0])  # latin-1 can decode every byte
        self.wrap, self.left, self.top = True, 0, 0
        self.pat, self.hit = None, None
        self.rect = (0, 0, 1, 1)

    def close(self):
        """Close the file and the memory map. Quick view calls this when another file is chosen."""
        if isinstance(self.raw, mmap.mmap):
            self.raw.close()
        if self.file:
            self.file.close()

    # ---- lines
    def line_start(self, off):
        """Offset where the line that contains offset off starts.

        A line longer than MAXLINE bytes is shown in pieces, and then this gives the start of the piece.
        The pieces begin at the start of the line and at every multiple of MAXLINE in it, so that they can
        be found without knowing where the line starts; split() uses the same places. If off is such a
        multiple itself, the result is the piece before it, so that up() can always go back.
        """
        if off <= 0:
            return 0
        # The last multiple before off. A line break after it: that is where the line or first piece starts.
        block = (off - 1) // MAXLINE * MAXLINE
        i = self.data.rfind(b"\n", block, off)
        if i >= 0:
            return i + 1
        # The line starts before the block. If it is not too long, it is shown whole, over the multiple.
        i = self.data.rfind(b"\n", max(0, off - MAXLINE), block)
        start = i + 1
        near = i >= 0 or off <= MAXLINE
        return start if near and self.whole(start, off) else block

    def whole(self, start, off):
        """Is the line at offset start at most MAXLINE bytes? off is a place in it, to search from."""
        return self.data.find(b"\n", off, start + MAXLINE) >= 0 or len(self.data) <= start + MAXLINE

    def split(self, start, w):
        """Split the line at offset start into screen rows of w columns.

        Returns (rows, start of the next line); a row is (offset, text). There is always at least one
        row, also for an empty line. Without wrap the whole line is one row.
        """
        i = self.data.find(b"\n", start, start + MAXLINE)
        size = len(self.data)
        # Too long: up to the next multiple of MAXLINE, see line_start().
        end = i if i >= 0 else size if size <= start + MAXLINE else start - start % MAXLINE + MAXLINE
        nxt = i + 1 if i >= 0 else end
        # surrogateescape: bytes that are not valid in this encoding survive as special characters,
        # so encoding the text again gives exactly the same number of bytes. The offsets below
        # depend on that. The \r is of a Windows line end.
        s = bytes(self.data[start:end]).rstrip(b"\r").decode(self.enc, "surrogateescape")
        if not self.wrap:
            return [(start, s)], nxt
        # a = index in s where the current row starts, off = its offset in the file, col = the
        # column reached. A tab goes on to the next multiple of 8.
        rows, off, a, col = [], start, 0, 0
        for j, c in enumerate(s):
            cw = 8 - col % 8 if c == "\t" else cwidth(c)
            # Full: finish this row and start a new one with character j. The test j > a makes sure
            # that each row gets at least one character, even in a very narrow window.
            if col + cw > w and j > a:
                rows.append((off, s[a:j]))
                off += len(s[a:j].encode(self.enc, "surrogateescape"))
                a, col = j, 0
                cw = 8 if c == "\t" else cw  # a tab at the start of a row is 8 wide
            col += cw
        rows.append((off, s[a:]))
        return rows, nxt

    def down(self, off):
        """Offset of the next screen row, or None at the end."""
        w = self.rect[3]
        if self.hex:
            n = off + self.bpl
            return n if n < len(self.data) else None
        # Split the line that off is in, and take the first row behind off; otherwise the next line.
        rows, nxt = self.split(self.line_start(off), w)
        if nxt == off:  # off starts a piece of a long line, and line_start() gave the piece before it
            rows, nxt = self.split(off, w)
        for o, _ in rows:
            if o > off:
                return o
        return nxt if nxt < len(self.data) else None

    def up(self, off):
        """Offset of the previous screen row; 0 at the start of the file."""
        if self.hex:
            return max(0, off - self.bpl)
        if off <= 0:
            return 0
        ls = self.line_start(off)
        # off is the first row of its line, so the previous row is in the line before it.
        if ls == off:
            ls = self.line_start(off - 1)
        prev = ls
        # The last row of that line that starts before off.
        for o, _ in self.split(ls, self.rect[3])[0]:
            if o >= off:
                break
            prev = o
        return prev

    def scroll(self, n):
        """Move n rows down, or up if n is negative; stops at the start and at the end."""
        for _ in range(abs(n)):
            t = self.down(self.top) if n > 0 else self.up(self.top)
            if t is None or t == self.top:
                break
            self.top = t

    def end(self):
        """Go to the end, so that the last row is at the bottom of the screen."""
        # Start at (in text: just behind) the last row, and go back the height of the window.
        if self.hex:
            self.top = max(0, (len(self.data) - 1) // self.bpl * self.bpl)
        else:
            self.top = len(self.data)
        self.scroll(-(self.rect[2] - (1 if self.hex else 0)))

    @property
    def bpl(self):
        """Bytes per row in the hex view: 16 if there is room for them, otherwise 8.

        16 bytes need 76 columns: 10 for the offset, 3 for each byte, 2 for the spaces after each
        group of 8, and 16 for the characters. 8 bytes need 43; in a narrower panel the last characters
        are left out.
        """
        return 16 if self.rect[3] >= 76 else 8

    # ---- drawing
    def draw_in(self, y, x, h, w):
        """Draw the contents in a rectangle at (y, x) of h rows and w columns.

        draw() uses this for the full screen, and the quick view panel for its inside.
        """
        self.rect = (y, x, h, w)
        ui.fill(y, x, h, w, "text")
        if not len(self.data):
            ui.put(y + h // 2, x, fit(T("(empty file)"), w, "^"), "dim")
            return
        if self.hex:
            return self.draw_hex(y, x, h, w)
        # Row by row from top. off = where the rows still to be drawn start, n = rows drawn. The line
        # that top is in can start above the screen; its rows before off are skipped.
        off, n = self.top, 0
        self.last = off
        rows, nxt = self.split(self.line_start(off), w)
        while n < h:
            for o, s in rows:
                if o < off:
                    continue
                self.draw_row(y + n, x, w, o, s)
                n += 1
                if n >= h:
                    # The end of this row, for the percentage: that of the line if it is its last row.
                    self.last = nxt if o == rows[-1][0] else o + len(s.encode(self.enc, "surrogateescape"))
                    return
            if nxt >= len(self.data):
                self.last = len(self.data)
                return
            off = nxt
            rows, nxt = self.split(nxt, w)

    def draw_row(self, y, x, w, off, s):
        """Draw one row of text. off is its offset in the file, s the text, w the width."""
        # Column of the next character. Negative means to the left of the visible part.
        col = -self.left
        # a and b: start and end of the search result as positions in s; -1 if it is not in this row.
        a = b = -1
        if self.hit:
            ha, hb = self.hit
            # The match is in bytes. enc(n) tells how many characters the first n bytes of the row are.
            enc = lambda n: len(s.encode(self.enc, "surrogateescape")[: max(0, n)].decode(self.enc, "ignore"))
            if ha < off + len(s.encode(self.enc, "surrogateescape")) and hb > off:
                a, b = enc(ha - off), enc(hb - off)
        i = 0
        for text, st in highlight(s, self.lang):
            parts = [(text, st)]
            # The match covers part of this piece: cut it in three, and colour the middle one.
            if a < i + len(text) and b > i:
                p, q = max(0, a - i), min(len(text), b - i)
                parts = [(text[:p], st), (text[p:q], "hit"), (text[q:], st)]
            i += len(text)
            for t, sty in parts:
                # Replace tabs by spaces. Their number depends on the column in the text, so what was
                # scrolled out of view counts too.
                if "\t" in t:
                    out, c0 = "", col + self.left
                    for ch in t:
                        out += " " * (8 - (c0 + swidth(out)) % 8) if ch == "\t" else ch
                    t = out
                t = clean(t)
                # Drop what is to the left of the visible part.
                if col < 0:
                    t, col = drop(t, -col), min(0, col + swidth(t))
                if t and 0 <= col < w:
                    t = cut(t, w - col)
                    ui.put(y, x + col, t, sty)
                col += swidth(t)

    def draw_hex(self, y, x, h, w):
        """Draw the hex view: the offset, the bytes as hex numbers, and the same bytes as characters."""
        n = self.bpl
        for r in range(h):
            o = self.top + r * n
            self.last = o + n
            if o >= len(self.data):
                self.last = len(self.data)
                break
            b = bytes(self.data[o : o + n])
            ui.put(y + r, x, f"{o:08X} ", "head")
            # px = column of the hex number; ax below = column of the character.
            px = x + 10
            for i, c in enumerate(b):
                # Zero bytes are dimmed, so that the other ones stand out.
                hit = self.hit and self.hit[0] <= o + i < self.hit[1]
                if px + 2 <= x + w:
                    ui.put(y + r, px, f"{c:02X}", "hit" if hit else "dim" if c == 0 else "text")
                ax = x + 10 + n * 3 + (n // 8) + i
                if ax < x + w:
                    # The characters of the old IBM PC (cp437), which has a visible sign for every byte
                    # from 128. Control characters become a dot.
                    ch = bytes([c]).decode("cp437") if c >= 32 and c != 127 else "·"
                    ui.put(y + r, ax, ch, "hit" if hit else "text")
                px += 4 if i % 8 == 7 else 3  # an extra space after each group of 8

    def draw(self):
        """Draw the full screen: title bar, contents and function keys."""
        ui.put(0, 0, "", "bar", ui.w)
        size = len(self.data)
        self.draw_in(1, 0, ui.h - 2, ui.w)
        # The contents first, because that sets self.last.
        mode = "Hex" if self.hex else "BASIC" if self.basic else self.enc
        pct = min(100, self.last * 100 // size) if size else 100
        # The size is that of the file itself, also when a BASIC listing is shown. For UTF-16 it is the size
        # after conversion.
        right = f" {mode}   {commas(len(self.raw))} bytes   {pct:3}% "
        ui.put(0, 0, " " + self.title, "bar", ui.w - len(right))
        ui.put(0, ui.w - len(right), right, "bar")
        fkeys(
            [
                "Help",
                "Unwrap" if self.wrap else "Wrap",
                "Quit",
                "Text" if self.hex else "Hex",
                "Goto",
                "Edit",
                "Search",
                "Encode",
                "BASIC",
                "Quit",
            ]
        )

    def column(self, start, off):
        """Column on the screen, without wrap, of offset off in the line or piece that begins at start."""
        col = 0
        for c in bytes(self.data[start:off]).decode(self.enc, "ignore"):
            col += 8 - col % 8 if c == "\t" else cwidth(c)
        return col

    # ---- controls
    def search(self, again=False, back=False):
        """Search, and show the first match on about a third of the window.

        again: use the previous pattern, if there is one; otherwise ask. back: search towards the
        start. The search goes from the last match, or from the top of the screen if there is none. It
        works on the bytes of the file, so nothing has to be decoded first and it works on a memory
        map. The other side of this is that ignoring capitals only works for A-Z.
        """
        if not again or not self.pat:
            v = form(
                T("Search"),
                [
                    ("input", "q", T("Search for:"), "", "search"),
                    ("checks", [("case", T("Case sensitive"), False), ("hex", T("Hex bytes"), self.hex)]),
                    ("check", "re", T("Regular expression"), False),
                ],
            )
            if not v or not v["q"]:
                return
            try:
                # Hex bytes such as "A9 00", or text in the encoding of the file. A regular expression
                # is always text. A character that does not exist in the encoding gives a ValueError. For
                # hex bytes capitals always matter: 41 must not find 61.
                exact = v["hex"] and not v["re"]
                pat = bytes.fromhex(v["q"]) if exact else v["q"].encode(self.enc)
                self.pat = re.compile(pat if v["re"] else re.escape(pat), 0 if v["case"] or exact else re.I)
            except (ValueError, re.error) as e:
                return error(T("Invalid search term: {0}").format(e))
            self.hit = None  # a new pattern starts at the top of the screen
        if back:
            # There is no search backwards in Python, so go through all matches before the current
            # one and keep the last.
            m, lim = None, self.hit[0] if self.hit else self.top
            for m2 in self.pat.finditer(self.data, 0, lim):
                if m2.end() > m2.start():
                    m = m2
        else:
            # + 1: otherwise the same match would be found again.
            found = self.pat.finditer(self.data, self.hit[0] + 1 if self.hit else self.top)
            m = next((m for m in found if m.end() > m.start()), None)
        # Empty matches, for example of the expression "x*", are skipped above: there is nothing to show.
        if not m:
            return error(T("Not found."), T("Search"))
        self.hit = m.span()
        # Bring the match on screen: the row that it starts in, and then a third of the height back, so
        # that some text before it can be seen.
        if self.hex:
            self.top = m.start() - m.start() % self.bpl
        else:
            ls = self.line_start(m.start())
            self.top = max((o for o, _ in self.split(ls, self.rect[3])[0] if o <= m.start()), default=ls)
            # Without wrap it can be to the left or right of the window: then put it at a third of the width.
            if not self.wrap:
                col, w = self.column(ls, m.start()), self.rect[3]
                if not self.left <= col < self.left + w:
                    self.left = max(0, col - w // 3)
        self.scroll(-(self.rect[2] // 3))

    def key(self, k):
        """Process one key. Returns None to go on, or "quit", "edit", "next" or "prev".

        What to do with the last three is up to the caller, who knows which files are next to this
        one. The letters are those of the pager less: space, b, /, n, N, g and q.
        """
        page = max(1, self.rect[2] - 1)  # one row of the previous page remains visible
        if isinstance(k, Mouse):
            if k.kind == "wheelup":
                self.scroll(-3)
            elif k.kind == "wheeldown":
                self.scroll(3)
            elif k.kind == "down" and k.y == ui.h - 1:
                # A click on the function key bar acts as that key.
                return self.key(fkey_at(k.x))
            return None
        if k == "up":
            self.scroll(-1)
        elif k in ("down", "enter"):
            self.scroll(1)
        elif k in ("pgup", "b"):
            self.scroll(-page)
        elif k in ("pgdn", " "):
            self.scroll(page)
        elif k in ("home", "c-pgup", "c-home"):
            self.top = self.left = 0
        elif k in ("end", "c-pgdn", "c-end"):
            self.end()
        elif k == "left":
            self.left = max(0, self.left - 8)
        elif k == "right" and not self.wrap and not self.hex:
            self.left += 8
        elif k in ("f2", "w"):
            self.wrap, self.left = not self.wrap, 0
            # In another layout top may no longer be the start of a row, but the start of its line
            # always is.
            self.top = self.line_start(self.top) if not self.hex else self.top
        elif k in ("f4", "h"):
            if self.basic:  # hex shows the bytes of the program, not those of the listing
                self.basic, self.data, self.lang, self.top = None, self.raw, None, 0
                self.hit = None
            self.hex = not self.hex
            # Both views show about the same place: down to a multiple of 16, or to the start of a line.
            self.top = self.top - self.top % 16 if self.hex else self.line_start(self.top)
        elif k in ("f5", "g"):
            s = prompt(T("Go to"), T("Line number, or an offset such as 0x1F0, or 50%:"))
            # Three forms: a percentage of the size, an offset in hex, or a line number. Only the
            # last one has to go through the file from the start.
            try:
                if s and s.endswith("%"):
                    self.top = len(self.data) * min(100, max(0, int(s[:-1]))) // 100
                    self.top = self.top - self.top % 16 if self.hex else self.line_start(self.top)
                elif s and s.lower().startswith("0x"):
                    self.top = min(int(s, 16), max(0, len(self.data) - 1))
                    self.top = self.top - self.top % 16 if self.hex else self.line_start(self.top)
                elif s:
                    p = 0
                    for _ in range(int(s) - 1):
                        q = self.data.find(b"\n", p)
                        if q < 0:
                            break
                        p = q + 1
                    self.top = p - p % 16 if self.hex else p
            except ValueError:
                error(T("That is not a valid number."))
        elif k in ("f7", "/", "c-f"):
            self.search()
        elif k in ("s-f7", "n"):
            self.search(True)
        elif k in ("N",):
            self.search(True, True)
        elif k in ("f8", "e"):
            # ENCODINGS[:5]: without UTF-16, see there.
            i, _ = choose(T("Encoding"), ENCODINGS[:5], ENCODINGS.index(self.enc))
            if i is not None:
                self.enc = ENCODINGS[i]
        elif k == "f9":
            # Switch between the listing and the bytes of the program.
            text = basic_list(bytes(self.raw[:65536]))
            if self.basic:
                self.basic, self.data, self.hex, self.lang = None, self.raw, True, None
            elif text:
                self.basic, self.data, self.hex, self.enc, self.lang = text, text.encode(), False, "utf-8", _BAS
            else:
                error(T("This is not a C64 BASIC program (load address $0801)."))
            self.top, self.hit = 0, None
        elif k == "f1":
            # Imported here because help itself imports this module.
            from .help import show

            show("viewer")
        elif k in ("f6", "+", "-"):
            return {"f6": "edit", "+": "next", "-": "prev"}[k]
        elif k in ("esc", "f3", "f10", "q", "c-c"):
            return "quit"
        return None

    def run(self):
        """Show the viewer on the full screen until a key closes it.

        Returns "quit", "edit", "next" or "prev"; see key(). Closes the file.
        """
        ui.layers.append(self)
        try:
            while True:
                ui.redraw()
                r = self.key(ui.getkey())
                if r:
                    return r
        finally:
            ui.layers.remove(self)
            self.close()


def fkeys(labels):
    """Norton function key bar at the bottom.

    labels: ten short English texts, for F1 to F10. Each key gets a tenth of the width; calculating
    every position from the whole width spreads what is left after division over the bar.
    """
    y, n = ui.h - 1, 10
    ui.put(y, 0, "", "fnum", ui.w)
    for i in range(n):
        x, e = i * ui.w // n, (i + 1) * ui.w // n
        num = str(i + 1)
        ui.put(y, x, num, "fnum")
        # "~" marks a label, so that it can have a shorter translation than the same word elsewhere.
        # One column stays free between two keys, but not after the last one.
        ui.put(y, x + len(num), T("~" + labels[i]), "fkey", e - x - len(num) - (i < n - 1))


def fkey_at(x):
    """Name of the function key at column x of that bar ("f1" to "f10"), for a mouse click.

    Uses the same calculation as fkeys(). None if x is outside the screen.
    """
    for i in range(10):
        if i * ui.w // 10 <= x < (i + 1) * ui.w // 10:
            return f"f{i + 1}"
