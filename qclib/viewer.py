"""Viewer (F3): text, hex, C64 BASIC, search; also used for Quick view.

The file is mapped into memory instead of read, and only the rows on screen are worked
out. That is why a file of many gigabytes opens at once.
"""

import mmap
import os
import re

from .i18n import T
from .term import Mouse, clean, cut, cwidth, fit, commas, ui
from .widgets import choose, error, form, prompt

ENCODINGS = ["utf-8", "cp1252", "latin-1", "cp437", "cp850", "utf-16-le"]
MAXLINE = 16384

# ---------------------------------------------------------------- syntax highlighting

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
_compiled = {}


def lang_for(name, first=""):
    n = name.rpartition("/")[2].lower()
    if n.endswith((".diff", ".patch")):
        return "diff"
    l = LANGS.get(n.rpartition(".")[2])
    if l is None and first.startswith("#!"):
        l = _PY if "python" in first else _SH if "sh" in first else None
    return l


def highlight(line, lang):
    """List of (text, style) for one line."""
    if not lang:
        return [(line, "text")]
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
        com, words = lang
        cm = r"rem.*|^;.*" if com == "rem" else re.escape(com) + ".*"
        if com == "//":
            cm += r"|/\*.*?(?:\*/|$)|^\s*\*(?=[\s/]).*"
        kw = "|".join(re.escape(w) for w in sorted(words.split(), key=len, reverse=True))
        flags = re.I if lang in (_ASM, _BAS) else 0
        rx = _compiled[lang] = re.compile(
            rf"(?P<str>\"(?:[^\"\\]|\\.)*\"?|'(?:[^'\\]|\\.)*'|`[^`]*`)|(?P<com>{cm})|"
            rf"(?P<num>{r'\$?\d[\d.]*' if lang is _BAS else r'(?<!\w)[$%#]?(?:0x)?\d[\da-fA-F_.]*\b'})|(?P<kw>{'' if lang is _BAS else r'(?<![\w.$])'}(?:{kw}){'' if lang is _BAS else r'(?!\w)'})",
            flags,
        )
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

_TOK = (
    "END FOR NEXT DATA INPUT# INPUT DIM READ LET GOTO RUN IF RESTORE GOSUB RETURN REM STOP ON WAIT LOAD SAVE "
    "VERIFY DEF POKE PRINT# PRINT CONT LIST CLR CMD SYS OPEN CLOSE GET NEW TAB( TO FN SPC( THEN NOT STEP + - * / "
    "^ AND OR > = < SGN INT ABS USR FRE POS SQR RND LOG EXP COS SIN TAN ATN PEEK LEN STR$ VAL ASC CHR$ LEFT$ "
    "RIGHT$ MID$ GO"
).split()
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


def basic_list(data):
    """BASIC listing of a PRG, or None if it is not BASIC."""
    if len(data) < 8 or data[:2] != b"\x01\x08":
        return None
    out, p = [], 2
    while p + 4 < len(data):
        nxt = data[p] | data[p + 1] << 8
        if nxt == 0:
            break
        num = data[p + 2] | data[p + 3] << 8
        end = data.find(b"\0", p + 4)
        if end < 0 or end - p > 260 or nxt <= 0x801:
            break
        s, quote, rem = f"{num} ", False, False
        for c in data[p + 4 : end]:
            if c == 34:
                quote = not quote
            if c >= 128 and not quote and not rem and c - 128 < len(_TOK):
                s += _TOK[c - 128]
                rem = c == 143
            elif c in _PET:
                s += _PET[c]
            elif 32 <= c < 96:
                s += "π" if c == 94 and quote else chr(c)
            else:
                s += f"{{${c:02x}}}"
        out.append(s)
        p = end + 1
    if not out:
        return None
    rest = len(data) - p - 2
    head = [T("; C64 BASIC, load address $0801, {0} bytes").format(len(data))]
    if rest > 2:
        head.append(T("; followed by {0} bytes of machine code/data from ${1}").format(rest, f"{2049 + p:04x}"))
    return "\n".join(head + [""] + out) + "\n"


# ---------------------------------------------------------------- viewer


class Viewer:
    """Shows one file. top is the byte offset of the first row on screen."""

    def __init__(self, title, path=None, data=None, lang=None, start_hex=None):
        self.title, self.path = title, path
        self.file = None
        if data is None:
            size = os.path.getsize(path)
            self.file = open(path, "rb")
            if size > 32 << 20:
                data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
            else:  # also /proc, which reports size 0
                data = self.file.read(32 << 20)
        self.raw = self.data = data
        self.basic = None
        self.enc = "utf-8"
        head = bytes(data[:4096])
        if head[:2] == b"\xff\xfe":
            self.data = self.raw = bytes(data[2:]).decode("utf-16-le", "replace").encode()
            head = self.data[:4096]
        else:
            try:
                head.decode()
            except UnicodeDecodeError as e:
                if e.start < len(head) - 4:
                    self.enc = "cp1252"
        self.hex = start_hex if start_hex is not None else b"\0" in head
        if title.lower().endswith((".prg", ".prg~2")) and start_hex is None:
            self.basic = basic_list(bytes(data[:65536]))
            if self.basic:
                self.data, self.hex, self.enc, lang = self.basic.encode(), False, "utf-8", _BAS
        self.lang = lang or lang_for(title, head[:80].decode("latin-1").split("\n")[0])
        self.wrap, self.left, self.top = True, 0, 0
        self.pat, self.hit = None, None
        self.rect = (0, 0, 1, 1)
        self.rows = []

    def close(self):
        if isinstance(self.raw, mmap.mmap):
            self.raw.close()
        if self.file:
            self.file.close()

    # ---- lines
    def line_start(self, off):
        i = self.data.rfind(b"\n", max(0, off - MAXLINE), off)
        if i >= 0:
            return i + 1
        return 0 if off <= MAXLINE else off - off % MAXLINE if off % MAXLINE else off - MAXLINE

    def split(self, start, w):
        """(rows, start of next line); row = (offset, text)."""
        i = self.data.find(b"\n", start, start + MAXLINE)
        size = len(self.data)
        end = i if i >= 0 else min(size, start + MAXLINE)
        nxt = i + 1 if i >= 0 else end
        s = bytes(self.data[start:end]).rstrip(b"\r").decode(self.enc, "surrogateescape")
        if not self.wrap:
            return [(start, s)], nxt
        rows, off, a, col = [], start, 0, 0
        for j, c in enumerate(s):
            cw = 8 - col % 8 if c == "\t" else cwidth(c)
            if col + cw > w and j > a:
                rows.append((off, s[a:j]))
                off += len(s[a:j].encode(self.enc, "surrogateescape"))
                a, col = j, 0
                cw = 8 if c == "\t" else cw
            col += cw
        rows.append((off, s[a:]))
        return rows, nxt

    def down(self, off):
        """Offset of the next screen row, or None at the end."""
        w = self.rect[3]
        if self.hex:
            n = off + self.bpl
            return n if n < len(self.data) else None
        rows, nxt = self.split(self.line_start(off), w)
        for o, _ in rows:
            if o > off:
                return o
        return nxt if nxt < len(self.data) else None

    def up(self, off):
        if self.hex:
            return max(0, off - self.bpl)
        if off <= 0:
            return 0
        ls = self.line_start(off)
        if ls == off:
            ls = self.line_start(off - 1)
        prev = ls
        for o, _ in self.split(ls, self.rect[3])[0]:
            if o >= off:
                break
            prev = o
        return prev

    def scroll(self, n):
        for _ in range(abs(n)):
            t = self.down(self.top) if n > 0 else self.up(self.top)
            if t is None or t == self.top:
                break
            self.top = t

    def end(self):
        if self.hex:
            self.top = max(0, (len(self.data) - 1) // self.bpl * self.bpl)
        else:
            self.top = len(self.data)
        self.scroll(-(self.rect[2] - (1 if self.hex else 0)))

    @property
    def bpl(self):
        return 16 if self.rect[3] >= 76 else 8

    # ---- drawing
    def draw_in(self, y, x, h, w):
        self.rect = (y, x, h, w)
        ui.fill(y, x, h, w, "text")
        if not len(self.data):
            ui.put(y + h // 2, x, fit(T("(empty file)"), w, "^"), "dim")
            return
        if self.hex:
            return self.draw_hex(y, x, h, w)
        off, n = self.top, 0
        self.last = off
        rows, nxt = self.split(self.line_start(off), w)
        while n < h:
            for o, s in rows:
                if o < off:
                    continue
                self.draw_row(y + n, x, w, o, s)
                self.last = o
                n += 1
                if n >= h:
                    return
            if nxt >= len(self.data):
                self.last = len(self.data)
                return
            off = nxt
            rows, nxt = self.split(nxt, w)

    def draw_row(self, y, x, w, off, s):
        col = -self.left
        a = b = -1
        if self.hit:
            ha, hb = self.hit
            enc = lambda n: len(s.encode(self.enc, "surrogateescape")[: max(0, n)].decode(self.enc, "ignore"))
            if ha < off + len(s.encode(self.enc, "surrogateescape")) and hb > off:
                a, b = enc(ha - off), enc(hb - off)
        i = 0
        for text, st in highlight(s, self.lang):
            parts = [(text, st)]
            if a < i + len(text) and b > i:
                p, q = max(0, a - i), min(len(text), b - i)
                parts = [(text[:p], st), (text[p:q], "hit"), (text[q:], st)]
            i += len(text)
            for t, sty in parts:
                if "\t" in t:
                    out, c0 = "", col + self.left
                    for ch in t:
                        out += " " * (8 - (c0 + len(out)) % 8) if ch == "\t" else ch
                    t = out
                t = clean(t)
                if col < 0:
                    k = min(len(t), -col)
                    t, col = t[k:], col + k
                if t and 0 <= col < w:
                    t = cut(t, w - col)
                    ui.put(y, x + col, t, sty)
                col += len(t) if t.isascii() else sum(map(cwidth, t))

    def draw_hex(self, y, x, h, w):
        n = self.bpl
        for r in range(h):
            o = self.top + r * n
            self.last = o + n
            if o >= len(self.data):
                self.last = len(self.data)
                break
            b = bytes(self.data[o : o + n])
            ui.put(y + r, x, f"{o:08X} ", "head")
            px = x + 10
            for i, c in enumerate(b):
                hit = self.hit and self.hit[0] <= o + i < self.hit[1]
                if px + 2 <= x + w:
                    ui.put(y + r, px, f"{c:02X}", "hit" if hit else "dim" if c == 0 else "text")
                ax = x + 10 + n * 3 + (n // 8) + i
                if ax < x + w:
                    ch = bytes([c]).decode("cp437") if c >= 32 and c != 127 else "·"
                    ui.put(y + r, ax, ch, "hit" if hit else "text")
                px += 4 if i % 8 == 7 else 3

    def draw(self):
        ui.put(0, 0, "", "bar", ui.w)
        size = len(self.data)
        self.draw_in(1, 0, ui.h - 2, ui.w)
        mode = "Hex" if self.hex else "BASIC" if self.basic else self.enc
        pct = min(100, self.last * 100 // size) if size else 100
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

    # ---- controls
    def search(self, again=False, back=False):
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
                pat = bytes.fromhex(v["q"]) if v["hex"] and not v["re"] else v["q"].encode(self.enc)
                self.pat = re.compile(pat if v["re"] else re.escape(pat), 0 if v["case"] else re.I)
            except (ValueError, re.error) as e:
                return error(T("Invalid search term: {0}").format(e))
            self.hit = None
        if back:
            m, lim = None, self.hit[0] if self.hit else self.top
            for m2 in self.pat.finditer(self.data, 0, lim):
                m = m2
        else:
            m = self.pat.search(self.data, max(self.hit[0] + 1, 0) if self.hit else self.top)
        if not m or m.start() == m.end():
            return error(T("Not found."), T("Search"))
        self.hit = m.span()
        if self.hex:
            self.top = m.start() - m.start() % self.bpl
        else:
            ls = self.line_start(m.start())
            self.top = max((o for o, _ in self.split(ls, self.rect[3])[0] if o <= m.start()), default=ls)
        self.scroll(-(self.rect[2] // 3))

    def key(self, k):
        page = max(1, self.rect[2] - 1)
        if isinstance(k, Mouse):
            if k.kind == "wheelup":
                self.scroll(-3)
            elif k.kind == "wheeldown":
                self.scroll(3)
            elif k.kind == "down" and k.y == ui.h - 1:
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
            self.top = self.line_start(self.top) if not self.hex else self.top
        elif k in ("f4", "h"):
            if self.basic:  # hex always shows the real bytes
                self.basic, self.data, self.lang, self.top = None, self.raw, None, 0
                self.hit = None
            self.hex = not self.hex
            self.top = self.top - self.top % 16 if self.hex else self.line_start(self.top)
        elif k in ("f5", "g"):
            s = prompt(T("Go to"), T("Line number, or an offset such as 0x1F0, or 50%:"))
            try:
                if s and s.endswith("%"):
                    self.top = self.line_start(len(self.data) * min(100, max(0, int(s[:-1]))) // 100)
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
            i, _ = choose(T("Encoding"), ENCODINGS[:5], ENCODINGS.index(self.enc))
            if i is not None:
                self.enc = ENCODINGS[i]
        elif k == "f9":
            text = basic_list(bytes(self.raw[:65536]))
            if self.basic:
                self.basic, self.data, self.hex, self.lang = None, self.raw, True, None
            elif text:
                self.basic, self.data, self.hex, self.enc, self.lang = text, text.encode(), False, "utf-8", _BAS
            else:
                error(T("This is not a C64 BASIC program (load address $0801)."))
            self.top, self.hit = 0, None
        elif k == "f1":
            from .help import show

            show("viewer")
        elif k in ("f6", "+", "-"):
            return {"f6": "edit", "+": "next", "-": "prev"}[k]
        elif k in ("esc", "f3", "f10", "q", "c-c"):
            return "quit"
        return None

    def run(self):
        """quit, edit, next or prev"""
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
    """Norton function key bar at the bottom."""
    y, n = ui.h - 1, 10
    ui.put(y, 0, "", "fnum", ui.w)
    for i in range(n):
        x, e = i * ui.w // n, (i + 1) * ui.w // n
        num = str(i + 1)
        ui.put(y, x, num, "fnum")
        ui.put(y, x + len(num), T("~" + labels[i]), "fkey", e - x - len(num) - (i < n - 1))


def fkey_at(x):
    for i in range(10):
        if i * ui.w // 10 <= x < (i + 1) * ui.w // 10:
            return f"f{i + 1}"
