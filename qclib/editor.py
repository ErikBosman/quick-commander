"""Built-in editor (F4).

The text is a list of lines. Every change goes through Editor.replace(), which also
records how to reverse it; that is what makes undo simple and complete. Bytes that are
not valid text survive unchanged, so editing one line never damages the rest.
"""

import os
import re
import shutil
import stat
import subprocess
import tempfile

from .i18n import T
from .term import Mouse, Paste, clean, cut, cwidth, swidth, ui
from .viewer import fkey_at, fkeys, highlight, lang_for
from .widgets import ask, error, form, prompt

CLIP = [""]


def clip_set(text):
    CLIP[0] = text
    cmd = (
        ["wl-copy"]
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy")
        else ["xclip", "-selection", "clipboard"]
        if os.environ.get("DISPLAY") and shutil.which("xclip")
        else None
    )
    if cmd:
        try:
            subprocess.run(
                cmd,
                input=text.encode("utf-8", "replace"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass


def clip_get():
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        try:
            r = subprocess.run(["wl-paste", "-n", "-t", "text"], capture_output=True, timeout=2)
            if r.returncode == 0:
                return r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return CLIP[0]


def write_file(path, data):
    """Save atomically; in place when ownership or hard links require it."""
    path = os.path.realpath(path)
    st = os.stat(path) if os.path.exists(path) else None
    if st is None or (
        st.st_uid == os.geteuid() and st.st_nlink == 1 and stat.S_ISREG(st.st_mode) and os.access(path, os.W_OK)
    ):
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(path))
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if st:
                shutil.copystat(path, tmp)
                os.utime(tmp)
            else:
                mask = os.umask(0)
                os.umask(mask)
                os.chmod(tmp, 0o666 & ~mask)
            os.replace(tmp, path)
            return
        except PermissionError:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
        except BaseException:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
            raise
    with open(path, "wb") as f:
        f.write(data)


class Editor:
    """One open file. cy/cx is the cursor, mark the other end of a selection."""

    def __init__(self, path, title=None, line=0):
        self.path, self.title = path, title or path
        self.enc, self.crlf, self.mtime = "utf-8", False, None
        data = b""
        if os.path.exists(path):
            if not os.path.isfile(path):
                raise OSError(T("not a regular file"))
            if os.path.getsize(path) > 64 << 20:
                raise OSError(T("file is too large for the built-in editor (64 MB maximum)"))
            with open(path, "rb") as f:
                data = f.read()
            self.mtime = os.stat(path).st_mtime_ns
        text = data.decode("utf-8", "surrogateescape")
        self.binary = "\0" in text
        n = text.count("\r\n")
        if n and n == text.count("\n"):
            self.crlf, text = True, text.replace("\r\n", "\n")
        self.lines = text.split("\n")
        self.y, self.x, self.top, self.left, self.goal = min(line, len(self.lines) - 1), 0, 0, 0, 0
        self.mark, self.sticky = None, False
        self.undo, self.redo, self.saved = [], [], 0
        self.lang = lang_for(path, self.lines[0])
        head = self.lines[:400]
        tabs = sum(l.startswith("\t") for l in head)
        self.tab = "\t" if tabs > sum(l.startswith("  ") for l in head) or "makefile" in path.lower() else "    "
        self.pat, self.repl, self.changed = None, "", False
        self.h = 1

    @property
    def dirty(self):
        return self.saved != len(self.undo) or bool(self.undo and self.saved < 0)

    # ---- editing: everything goes through replace()
    def replace(self, a, b, new, cy, cx, tag=None):
        """Replace lines a..b-1 with new and put the cursor at (cy, cx)."""
        old = self.lines[a:b]
        u = self.undo[-1] if self.undo else None
        if self.saved > len(self.undo):
            self.saved = -1  # the saved version can no longer be reached
        if (
            tag
            and u
            and u[5] == tag
            and u[0] == a
            and len(u[2]) == b - a == len(new) == 1
            and u[4] == (self.y, self.x)
            and self.saved != len(self.undo)
        ):
            u[2], u[4] = new, (cy, cx)
        else:
            self.undo.append([a, old, new, (self.y, self.x), (cy, cx), tag])
        self.redo.clear()
        self.lines[a:b] = new
        self.y, self.x = cy, cx
        self.goal = self.col()

    def _undo(self, src, dst, i, j, cur):
        if src:
            u = src.pop()
            self.lines[u[0] : u[0] + len(u[i])] = u[j]
            self.y, self.x = u[cur]
            u[5] = None
            dst.append(u)
            self.mark = None

    def insert(self, text, tag=None):
        self.delete_sel()
        l = self.lines[self.y]
        parts = text.split("\n")
        cy, cx = self.y + len(parts) - 1, len(parts[-1]) + (self.x if len(parts) == 1 else 0)
        parts[0] = l[: self.x] + parts[0]
        parts[-1] += l[self.x :]
        self.replace(self.y, self.y + 1, parts, cy, cx, tag)

    def sel(self):
        if self.mark is None or self.mark == (self.y, self.x):
            return None
        return tuple(sorted((self.mark, (self.y, self.x))))

    def sel_text(self):
        s = self.sel()
        if not s:
            return ""
        (a, ax), (b, bx) = s
        if a == b:
            return self.lines[a][ax:bx]
        return "\n".join([self.lines[a][ax:]] + self.lines[a + 1 : b] + [self.lines[b][:bx]])

    def delete_sel(self):
        s = self.sel()
        self.mark, self.sticky = None, False
        if s:
            (a, ax), (b, bx) = s
            self.replace(a, b + 1, [self.lines[a][:ax] + self.lines[b][bx:]], a, ax)
        return bool(s)

    # ---- columns
    @staticmethod
    def width(s):
        n = 0
        for c in s:
            n += 8 - n % 8 if c == "\t" else max(cwidth(c), 1 if not c.isprintable() else 0)
        return n

    def col(self):
        return self.width(self.lines[self.y][: self.x])

    def at_col(self, y, col):
        n = 0
        for i, c in enumerate(self.lines[y]):
            w = 8 - n % 8 if c == "\t" else cwidth(c)
            if n + w > col:
                return i
            n += w
        return len(self.lines[y])

    # ---- drawing
    def draw(self):
        h, w = ui.h - 2, ui.w
        self.h = h
        gut = len(str(len(self.lines))) + 1
        self.gut = gut
        self.top = max(min(self.top, self.y), self.y - h + 1)
        c = self.col()
        tw = w - gut
        if c < self.left:
            self.left = max(0, c - 8)
        if c >= self.left + tw:
            self.left = c - tw + 9
        right = T(" L {0}/{1}  C {2}  {3}  {4}{5} ").format(
            self.y + 1,
            len(self.lines),
            c + 1,
            "CRLF" if self.crlf else "LF",
            T("BINARY ") if self.binary else "",
            T("● modified") if self.dirty else T("saved"),
        )
        ui.put(0, 0, " " + self.title, "bar", w - len(right))
        ui.put(0, w - len(right), right, "bar")
        ui.fill(1, 0, h, w, "text")
        sel = self.sel()
        for r in range(h):
            n = self.top + r
            if n >= len(self.lines):
                break
            ui.put(r + 1, 0, f"{n + 1:>{gut - 1}} ", "head" if n == self.y else "dim")
            line = self.lines[n]
            a = b = -1
            if sel and sel[0][0] <= n <= sel[1][0]:
                a = sel[0][1] if n == sel[0][0] else 0
                b = sel[1][1] if n == sel[1][0] else len(line) + 1
            i, x = 0, -self.left
            for text, st in highlight(line[:4000], self.lang):
                parts = [(text, st)]
                if a < i + len(text) and b > i:
                    p, q = max(0, a - i), min(len(text), b - i)
                    parts = [(text[:p], st), (text[p:q], "mark"), (text[q:], st)]
                i += len(text)
                for t, sty in parts:
                    if "\t" in t:
                        out = ""
                        for ch in t:
                            out += " " * (8 - (x + self.left + swidth(out)) % 8) if ch == "\t" else ch
                        t = out
                    t = clean(t)
                    if x < 0:
                        k = min(len(t), -x)
                        t, x = t[k:], x + k
                    if t and 0 <= x < tw:
                        ui.put(r + 1, gut + x, cut(t, tw - x), sty)
                    x += swidth(t)
            if b > len(line) and 0 <= x < tw:
                ui.put(r + 1, gut + x, " ", "mark")
        ui.cursor = (self.y - self.top + 1, gut + c - self.left)
        fkeys(["Help", "Save", "Mark", "Replac", "Copy", "Cut", "Search", "Delete", "Line", "Quit"])

    # ---- commands
    def save(self, path=None):
        path = path or self.path
        try:
            cur = os.stat(path).st_mtime_ns if os.path.exists(path) else None
            if path == self.path and cur is not None and cur != self.mtime:
                if (
                    ask(
                        T("Save"),
                        T("Another program has changed this file in the meantime. Overwrite anyway?"),
                        danger=True,
                        focus=1,
                    )
                    != 0
                ):
                    return False
            if (
                path != self.path
                and cur is not None
                and ask(T("Save"), T("{0} already exists. Overwrite?").format(path), danger=True, focus=1) != 0
            ):
                return False
            text = ("\r\n" if self.crlf else "\n").join(self.lines)
            write_file(path, text.encode("utf-8", "surrogateescape"))
            self.path, self.mtime = path, os.stat(path).st_mtime_ns
            self.saved, self.changed = len(self.undo), True
            return True
        except OSError as e:
            error(T("Saving failed: {0}").format(e.strerror or e))
            return False

    def find(self, again=False):
        if not again or not self.pat:
            s = self.sel_text()
            v = form(
                T("Search"),
                [
                    ("input", "q", T("Search for:"), s if s and "\n" not in s else "", "search"),
                    ("checks", [("case", T("Case sensitive"), False), ("re", "Regex", False)]),
                ],
            )
            if not v or not v["q"]:
                return
            if not self.compile(v):
                return
        if not self.next_match(self.y, self.x):
            error(T("Not found."), T("Search"))

    def compile(self, v):
        try:
            self.pat = re.compile(v["q"] if v["re"] else re.escape(v["q"]), 0 if v["case"] else re.I)
            return True
        except re.error as e:
            error(T("Invalid expression: {0}").format(e))
            return False

    def next_match(self, y, x, wrap=True):
        n = len(self.lines)
        for i in range(n + 1 if wrap else n - y):
            yy = (y + i) % n
            m = self.pat.search(self.lines[yy], x if i == 0 else 0)
            if m and m.end() > m.start():
                self.mark, self.y, self.x = (yy, m.start()), yy, m.end()
                if not self.top <= yy < self.top + self.h - 2:
                    self.top = max(0, yy - self.h // 3)
                return m
        return None

    def replace_dialog(self):
        v = form(
            T("Replace"),
            [
                ("input", "q", T("Search for:"), "", "search"),
                ("input", "r", T("Replace with:"), "", "replace"),
                ("checks", [("case", T("Case sensitive"), False), ("re", "Regex", False)]),
                ("check", "ask", T("Ask each time"), True),
            ],
        )
        if not v or not v["q"] or not self.compile(v):
            return
        rep = v["r"] if v["re"] else v["r"].replace("\\", "\\\\")
        n = 0
        try:
            if v["ask"]:
                self.mark = None
                while m := self.next_match(self.y, self.x, False):
                    ui.redraw()
                    a = ask(
                        T("Replace"),
                        T("Replace with “{0}”?").format(m.expand(rep)),
                        (T("Yes"), T("No"), T("All"), T("Stop")),
                    )
                    if a in (None, 3):
                        break
                    if a == 1:
                        continue
                    if a == 2:
                        self.x, self.mark, v["ask"] = m.start(), None, False
                        break
                    new = m.expand(rep)
                    l = self.lines[self.y]
                    self.mark = None
                    self.replace(
                        self.y, self.y + 1, [l[: m.start()] + new + l[m.end() :]], self.y, m.start() + len(new)
                    )
                    n += 1
                if v["ask"]:
                    return
                y0, x0 = self.y, self.x
            else:
                y0, x0 = 0, 0
            l = self.lines[y0]
            head, k = self.pat.subn(rep, l[x0:])
            new, n = [l[:x0] + head], n + k
            for l in self.lines[y0 + 1 :]:
                l, k = self.pat.subn(rep, l)
                n += k
                new.append(l)
        except (re.error, IndexError) as e:
            return error(T("Invalid replacement: {0}").format(e))
        self.replace(y0, len(self.lines), "\n".join(new).split("\n"), y0, 0)
        ask(T("Replace"), T("{0} replaced.").format(n), ("OK",))

    def move(self, k):
        y, x, n = self.y, self.x, len(self.lines)
        if k in ("up", "down", "pgup", "pgdn"):
            d = {"up": -1, "down": 1, "pgup": -self.h, "pgdn": self.h}[k]
            self.y = max(0, min(n - 1, y + d))
            if k.startswith("pg"):
                self.top = max(0, min(n - 1, self.top + d))
            self.x = self.at_col(self.y, self.goal)
            return True
        if k == "left":
            if x:
                self.x -= 1
            elif y:
                self.y, self.x = y - 1, len(self.lines[y - 1])
        elif k == "right":
            if x < len(self.lines[y]):
                self.x += 1
            elif y < n - 1:
                self.y, self.x = y + 1, 0
        elif k == "c-left":
            l = self.lines[y][:x].rstrip()
            self.x = len(re.sub(r"(\w+|[^\w\s]+)$", "", l))
            if not x and y:
                self.y, self.x = y - 1, len(self.lines[y - 1])
        elif k == "c-right":
            m = re.compile(r"(\w+|[^\w\s]+|)\s*").match(self.lines[y], x)
            self.x = m.end()
            if x == len(self.lines[y]) and y < n - 1:
                self.y, self.x = y + 1, 0
        elif k == "home":
            ind = len(self.lines[y]) - len(self.lines[y].lstrip())
            self.x = 0 if x == ind else ind
        elif k == "end":
            self.x = len(self.lines[y])
        elif k in ("c-home", "c-pgup"):
            self.y = self.x = 0
        elif k in ("c-end", "c-pgdn"):
            self.y, self.x = n - 1, len(self.lines[-1])
        else:
            return False
        self.goal = self.col()
        return True

    def click(self, k):
        y = max(0, min(len(self.lines) - 1, self.top + k.y - 1))
        return y, self.at_col(y, max(0, k.x - self.gut + self.left))

    def key(self, k):
        """One key: movement, editing or a function."""
        if k is None or k == "resize":
            return None
        if isinstance(k, Paste):
            self.insert(k.text)
            return None
        if isinstance(k, Mouse):
            if k.kind in ("wheelup", "wheeldown"):
                d = -3 if k.kind == "wheelup" else 3
                self.top = max(0, min(len(self.lines) - 1, self.top + d))
                self.y = max(self.top, min(self.y, self.top + self.h - 1, len(self.lines) - 1))
                self.x = min(self.x, len(self.lines[self.y]))
            elif k.kind == "down" and k.y == ui.h - 1:
                return self.key(fkey_at(k.x))
            elif k.kind == "down" and k.y:
                self.y, self.x = self.click(k)
                self.mark, self.sticky = (self.y, self.x), False
                self.goal = self.col()
            elif k.kind == "drag" and k.y:
                self.y, self.x = self.click(k)
            return None
        shift = "s-" in k[:-1]
        base = k.replace("s-", "") if shift else k
        nav = base in (
            "up",
            "down",
            "left",
            "right",
            "home",
            "end",
            "pgup",
            "pgdn",
            "c-left",
            "c-right",
            "c-home",
            "c-end",
            "c-pgup",
            "c-pgdn",
        )
        if nav:
            if shift and self.mark is None:
                self.mark = (self.y, self.x)
            elif not shift and not self.sticky:
                self.mark = None
            self.move(base)
            return None
        l = self.lines[self.y]
        if len(k) == 1:
            self.insert(k, "typ")
        elif k == "enter":
            ind = re.match(r"[ \t]*", l[: self.x])[0]
            self.insert("\n" + ind)
        elif k == "tab":
            s = self.sel()
            if s and s[0][0] != s[1][0]:
                self.indent(s, True)
            else:
                self.insert(self.tab)
        elif k == "btab":
            self.indent(self.sel() or ((self.y, 0), (self.y, 1)), False)
        elif k == "bs":
            if not self.delete_sel():
                if self.x:
                    self.replace(self.y, self.y + 1, [l[: self.x - 1] + l[self.x :]], self.y, self.x - 1, "bs")
                elif self.y:
                    p = self.lines[self.y - 1]
                    self.replace(self.y - 1, self.y + 1, [p + l], self.y - 1, len(p))
        elif k == "del":
            if not self.delete_sel():
                if self.x < len(l):
                    self.replace(self.y, self.y + 1, [l[: self.x] + l[self.x + 1 :]], self.y, self.x)
                elif self.y < len(self.lines) - 1:
                    self.replace(self.y, self.y + 2, [l + self.lines[self.y + 1]], self.y, self.x)
        elif k in ("c-w", "a-bs"):
            self.mark = (self.y, self.x)
            self.move("c-left")
            self.delete_sel()
        elif k == "c-y":  # delete line, as in Norton
            if self.y < len(self.lines) - 1:
                self.replace(self.y, self.y + 1, [], self.y, 0)
            else:
                self.replace(self.y, self.y + 1, [""], self.y, 0)
        elif k in ("c-z", "c-u"):
            self._undo(self.undo, self.redo, 2, 1, 3)
        elif k == "c-r":
            self._undo(self.redo, self.undo, 1, 2, 4)
        elif k == "c-a":
            self.mark, self.y, self.x, self.sticky = (0, 0), len(self.lines) - 1, len(self.lines[-1]), False
        elif k in ("c-c", "c-ins"):
            if self.sel():
                clip_set(self.sel_text())
        elif k in ("c-x", "s-del"):
            if self.sel():
                clip_set(self.sel_text())
                self.delete_sel()
        elif k in ("c-v", "s-ins"):
            self.insert(clip_get())
        elif k in ("f2", "c-s"):
            self.save()
        elif k == "s-f2":
            p = prompt(T("Save as"), T("File name:"), self.path)
            if p and self.save(os.path.join(os.path.dirname(self.path), os.path.expanduser(p))):
                self.title = self.path
        elif k == "f3":
            if self.sticky:
                self.sticky = False
            else:
                self.mark, self.sticky = (self.y, self.x), True
        elif k == "f4":
            self.replace_dialog()
        elif k in ("f5", "f6"):
            error(
                T("Select with F3 or Shift+arrows, then use Ctrl+C, Ctrl+X and Ctrl+V."), T("Block")
            ) if not self.sel() else (clip_set(self.sel_text()), self.delete_sel() if k == "f6" else None)
        elif k in ("f7", "c-f"):
            self.find()
        elif k in ("s-f7", "c-n"):
            self.find(True)
        elif k == "f8":
            if not self.delete_sel():
                self.key("c-y")
        elif k in ("f9", "c-g"):
            s = prompt(T("Go to line"), T("Line number (1-{0}):").format(len(self.lines)))
            if s and s.isdigit():
                self.y, self.x, self.mark = max(0, min(len(self.lines), int(s)) - 1), 0, None
                self.top = max(0, self.y - self.h // 2)
        elif k == "f1":
            from .help import show

            show("editor")
        elif k in ("esc", "f10", "c-q"):
            if k == "esc" and self.mark is not None:
                self.mark, self.sticky = None, False
                return None
            if self.dirty:
                a = ask("Editor", T("The file has changed. Save it?"), (T("Save"), T("Don't save"), T("Back")))
                if a in (None, 2) or (a == 0 and not self.save()):
                    return None
            return True
        return None

    def indent(self, s, add):
        a, b = s[0][0], s[1][0] + (1 if s[1][1] or s[0][0] == s[1][0] else 0)
        t = self.tab
        new = [
            (t + l if l else l)
            if add
            else l[len(t) :]
            if l.startswith(t)
            else l.lstrip(" \t")
            if len(l) - len(l.lstrip()) < len(t)
            else l
            for l in self.lines[a:b]
        ]
        mark = self.mark is not None
        self.replace(a, b, new, b - 1, len(new[-1]))
        self.mark = (a, 0) if mark else None

    def run(self):
        """True if anything was saved."""
        ui.layers.append(self)
        try:
            while True:
                ui.redraw()
                if self.key(ui.getkey()):
                    return self.changed
        finally:
            ui.layers.remove(self)
