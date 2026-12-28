"""Dialogs, input fields, lists and the menu.

A widget has draw() and loop(key). modal() puts it on top of what is already on screen
and returns as soon as loop() gives an answer. Calls are therefore plain and
sequential: ask(...) returns the button that was chosen.
"""

import textwrap
import threading
import time

from .i18n import T
from .term import Mouse, Paste, clean, cut, fit, swidth, ui

HISTORY = {}  # name -> list, newest first


def remember(name, text):
    if name and text:
        h = HISTORY.setdefault(name, [])
        if text in h:
            h.remove(text)
        h.insert(0, text)
        del h[100:]


class Edit:
    """Single-line input field."""

    def __init__(self, text="", hist=None, fresh=False):
        self.text, self.pos, self.off, self.hist = text, len(text), 0, hist
        self.fresh = fresh and bool(text)  # first letter replaces everything

    def set(self, text):
        self.text, self.pos, self.fresh = text, len(text), False

    def insert(self, s):
        if self.fresh:
            self.text, self.pos, self.fresh = "", 0, False
        self.text = self.text[: self.pos] + s + self.text[self.pos :]
        self.pos += len(s)

    def _word(self, d):
        t, p = self.text, self.pos
        if d < 0:
            while p and not t[p - 1].isalnum():
                p -= 1
            while p and t[p - 1].isalnum():
                p -= 1
        else:
            while p < len(t) and not t[p].isalnum():
                p += 1
            while p < len(t) and t[p].isalnum():
                p += 1
        return p

    def handle(self, k):
        if isinstance(k, Paste):
            self.insert(k.text.replace("\n", " ").strip())
            return True
        if not isinstance(k, str):
            return False
        t, p = self.text, self.pos
        if len(k) == 1:
            self.insert(k)
            return True
        if k == "left":
            self.pos = max(0, p - 1)
        elif k == "right":
            self.pos = min(len(t), p + 1)
        elif k == "c-left":
            self.pos = self._word(-1)
        elif k == "c-right":
            self.pos = self._word(1)
        elif k == "home":
            self.pos = 0
        elif k == "end":
            self.pos = len(t)
        elif k == "bs":
            if p:
                self.text, self.pos = t[: p - 1] + t[p:], p - 1
        elif k == "del":
            self.text = t[:p] + t[p + 1 :]
        elif k in ("c-w", "a-bs"):
            q = self._word(-1)
            self.text, self.pos = t[:q] + t[p:], q
        elif k == "c-y":
            self.set("")
        elif k == "c-k":
            self.text = t[:p]
        else:
            return False
        self.fresh = False
        return True

    def draw(self, y, x, w, style, focus, selstyle=None):
        if self.pos < self.off:
            self.off = self.pos
        while swidth(clean(self.text[self.off : self.pos])) > w - 1:
            self.off += 1
        s = fit(self.text[self.off :], w, ell="")
        ui.put(y, x, s, selstyle if self.fresh and focus and selstyle else style)
        if focus:
            ui.cursor = (y, x + swidth(clean(self.text[self.off : self.pos])))


def modal(layer, loop, timeout=None):
    """Draw layer on top and feed keys to loop() until it returns something other than None."""
    ui.layers.append(layer)
    try:
        while True:
            ui.redraw()
            k = ui.getkey(timeout)
            r = loop(k)
            if r is not None:
                return r
    finally:
        ui.layers.remove(layer)


class Form:
    """Dialog. items:
    ("text", text) ("sep",) ("input", key, label, value, history)
    ("check", key, label, on) ("checks", [(key, label, on), ...])
    ("radio", key, label, [options], index)
    """

    def __init__(self, title, items, buttons=None, danger=False, width=60, focus=None):
        buttons = buttons or ("OK", T("Cancel"))
        self.title, self.buttons, self.danger = title, buttons, danger
        self.st = "err" if danger else "dlg"
        self.width = max(24, min(width, ui.w - 4))
        iw = self.width - 6
        self.rows, self.focus, self.val, self.edits = [], [], {}, {}
        for it in items:
            kind = it[0]
            if kind == "text":
                for line in it[1].split("\n"):
                    for l in textwrap.wrap(clean(line), iw, drop_whitespace=False) or [""]:
                        self.rows.append(("text", l))
            elif kind == "sep":
                self.rows.append(("sep",))
            elif kind == "input":
                _, key, label, value, hist = it
                if label:
                    self.rows.append(("text", label))
                self.edits[key] = Edit(value, hist, True)
                self.focus.append(("input", key, len(self.rows), 0))
                self.rows.append(("input", key))
            elif kind == "check" or kind == "checks":
                row, x = [], 0
                for key, label, on in it[1] if kind == "checks" else [it[1:]]:
                    self.val[key] = bool(on)
                    self.focus.append(("check", key, len(self.rows), x))
                    row.append((key, label, x))
                    x += swidth(label) + 6
                self.rows.append(("checks", row))
            elif kind == "radio":
                _, key, label, opts, idx = it
                self.val[key] = idx
                if label:
                    self.rows.append(("text", label))
                for i, o in enumerate(opts):
                    self.focus.append(("radio", (key, i), len(self.rows), 0))
                    self.rows.append(("radio", key, i, o))
        self.first_button = len(self.focus)
        # spread buttons over several lines if they don't fit
        self.blines, line, x = [], [], 0
        for i, b in enumerate(buttons):
            bw = swidth(b) + 4
            if line and x + bw > iw + 2:
                self.blines.append(line)
                line, x = [], 0
            line.append((i, b, x))
            x += bw + 1
        self.blines.append(line)
        for i in range(len(buttons)):
            self.focus.append(("button", i, 0, 0))
        self.f = focus if focus is not None else 0
        self.hits = []

    def draw(self):
        st = self.st
        h = len(self.rows) + len(self.blines) + 5
        w = self.width
        y, x = max(0, (ui.h - h) // 2), (ui.w - w) // 2
        self.hits = []
        ui.fill(y, x, h, w, st)
        ui.shadow(y, x, h, w)
        ui.frame(y, x + 1, h, w - 2, st, self.title, st + ".t")
        cur = self.focus[self.f]
        for i, r in enumerate(self.rows):
            yy, xx = y + 2 + i, x + 3
            if r[0] == "text":
                ui.put(yy, xx, r[1], st)
            elif r[0] == "sep":
                ui.put(yy, x + 1, "╟" + "─" * (w - 4) + "╢", st)
            elif r[0] == "input":
                e = self.edits[r[1]]
                on = cur[0] == "input" and cur[1] == r[1]
                e.draw(yy, xx, w - 6 - (2 if e.hist else 0), "dlg.in", on, "dlg.insel")
                if e.hist:
                    ui.put(yy, xx + w - 8, " ↓", st)
                self.hits.append((yy, xx, w - 6, ("input", r[1])))
            elif r[0] == "checks":
                for key, label, dx in r[1]:
                    on = cur[:2] == ("check", key)
                    s = f"[{'x' if self.val[key] else ' '}] {label}"
                    ui.put(yy, xx + dx, s, st + ".on" if on else st)
                    self.hits.append((yy, xx + dx, swidth(s), ("check", key)))
            elif r[0] == "radio":
                on = cur[:2] == ("radio", (r[1], r[2]))
                s = f"({'•' if self.val[r[1]] == r[2] else ' '}) {r[3]}"
                ui.put(yy, xx, s, st + ".on" if on else st)
                self.hits.append((yy, xx, swidth(s), ("radio", (r[1], r[2]))))
        for j, line in enumerate(self.blines):
            total = line[-1][2] + swidth(line[-1][1]) + 4
            bx = x + (w - total) // 2
            for i, b, dx in line:
                on = cur[:2] == ("button", i)
                yy = y + 3 + len(self.rows) + j
                ui.put(yy, bx + dx, f"[ {b} ]", st + ".on" if on else st)
                self.hits.append((yy, bx + dx, swidth(b) + 4, ("button", i)))

    def result(self, b):
        v = dict(self.val)
        for k, e in self.edits.items():
            v[k] = e.text
            remember(e.hist, e.text)
        return (b, v)

    def loop(self, k):
        if k is None:
            return None
        cur = self.focus[self.f]
        if isinstance(k, Mouse):
            if k.kind == "down":
                for yy, xx, n, what in self.hits:
                    if k.y == yy and xx <= k.x < xx + n:
                        self.f = next(i for i, f in enumerate(self.focus) if f[:2] == what)
                        if what[0] == "button":
                            return self.result(what[1])
                        self.toggle(what)
            return None
        if k in ("esc", "f10"):
            return (None, {})
        if cur[0] == "input":
            e = self.edits[cur[1]]
            if k in ("c-down", "f4") and e.hist and HISTORY.get(e.hist):
                i, _ = choose(T("History"), HISTORY[e.hist])
                if i is not None:
                    e.set(HISTORY[e.hist][i])
                return None
            if e.handle(k):
                return None
        if k == "enter":
            return self.result(cur[1] if cur[0] == "button" else 0)
        if k in ("tab", "down") or (k == "right" and cur[0] in ("button", "check")):
            self.f = (self.f + 1) % len(self.focus)
        elif k in ("btab", "up") or (k == "left" and cur[0] in ("button", "check")):
            self.f = (self.f - 1) % len(self.focus)
        elif k == " ":
            if cur[0] == "button":
                return self.result(cur[1])
            self.toggle(cur)
        elif cur[0] == "button" and isinstance(k, str) and len(k) == 1:  # first letter of a button
            for i, b in enumerate(self.buttons):
                if b.lower().startswith(k.lower()):
                    return self.result(i)
        return None

    def toggle(self, what):
        if what[0] == "check":
            self.val[what[1]] = not self.val[what[1]]
        elif what[0] == "radio":
            self.val[what[1][0]] = what[1][1]

    def run(self):
        """(button number, values); the button number is None on Esc."""
        return modal(self, self.loop)


def form(title, items, buttons=None, **kw):
    """Values for the first button, otherwise None."""
    b, v = Form(title, items, buttons, **kw).run()
    return v if b == 0 else None


def ask(title, text, buttons=None, danger=False, focus=0, width=60):
    """Number of the chosen button, None on Esc."""
    f = Form(title, [("text", text)], buttons or (T("Yes"), T("No")), danger, width)
    f.f = focus
    return f.run()[0]


def message(title, text, danger=False, width=64):
    ask(title, text, ("OK",), danger, 0, width)


def error(text, title=None):
    message(title or T("Error"), str(text), True)


def prompt(title, label, value="", hist=None):
    v = form(title, [("input", "x", label, value, hist)])
    return v["x"] if v else None


class ListBox:
    """List to choose from. Typing filters it; extra keys can be passed to the caller."""

    def __init__(self, title, items, idx=0, keys=(), footer="", styles=None, width=None, filt=True):
        self.title, self.items, self.keys, self.footer = title, items, keys, footer
        self.styles, self.filt, self.q, self.top = styles, filt, "", 0
        self.w = min(
            ui.w - 4, width or max([swidth(clean(i)) for i in items] + [swidth(title) + 4, swidth(footer) + 2, 24]) + 6
        )
        self.view = list(range(len(items)))
        self.cur = min(max(idx, 0), max(len(items) - 1, 0))

    def refilter(self):
        words = self.q.lower().split()
        self.view = [i for i, s in enumerate(self.items) if all(q in s.lower() for q in words)]
        self.cur = self.top = 0

    def draw(self):
        n = min(max(len(self.items), 1), ui.h - 8)
        self.n = n
        h, w = n + 4, self.w
        y, x = max(0, (ui.h - h) // 2), (ui.w - w) // 2
        self.y, self.x = y, x
        ui.fill(y, x, h, w, "dlg")
        ui.shadow(y, x, h, w)
        ui.frame(y + 1, x + 1, h - 2, w - 2, "dlg", self.title, "dlg.t")
        if self.cur < self.top:
            self.top = self.cur
        if self.cur >= self.top + n:
            self.top = self.cur - n + 1
        for j in range(n):
            if self.top + j < len(self.view):
                i = self.view[self.top + j]
                on = self.top + j == self.cur
                st = "dlg.on" if on else (self.styles[i] if self.styles else "dlg")
                ui.put(y + 2 + j, x + 2, " " + self.items[i], st, w - 4)
        foot = T(" Find: {0}_ ").format(self.q) if self.q else f" {self.footer} " if self.footer else ""
        if len(self.view) > n:
            foot = f"{foot} {self.cur + 1}/{len(self.view)} "
        ui.put(y + h - 2, x + 3, cut(foot, w - 6), "dlg.t")

    def loop(self, k):
        last = len(self.view) - 1
        if isinstance(k, Mouse):
            if k.kind == "wheelup":
                self.cur = max(0, self.cur - 3)
            elif k.kind == "wheeldown":
                self.cur = max(0, min(last, self.cur + 3))
            elif k.kind == "down":
                j = k.y - self.y - 2
                if self.x <= k.x < self.x + self.w and 0 <= j < self.n and self.top + j <= last:
                    if self.cur == self.top + j or k.double:
                        return (self.view[self.cur], "enter")
                    self.cur = self.top + j
                elif not (self.y <= k.y < self.y + self.n + 4 and self.x <= k.x < self.x + self.w):
                    return (None, "esc")
            return None
        if k == "esc" and self.q:
            self.q = ""
            self.refilter()
        elif k in ("esc", "f10"):
            return (None, "esc")
        elif k == "enter" or k in self.keys:
            if self.view:
                return (self.view[self.cur], k)
            if k in self.keys:
                return (None, k)
        elif k == "up":
            self.cur = self.cur - 1 if self.cur > 0 else max(last, 0)
        elif k == "down":
            self.cur = self.cur + 1 if self.cur < last else 0
        elif k == "pgup":
            self.cur = max(0, self.cur - self.n)
        elif k == "pgdn":
            self.cur = max(0, min(last, self.cur + self.n))
        elif k == "home":
            self.cur = 0
        elif k == "end":
            self.cur = max(last, 0)
        elif self.filt and k == "bs" and self.q:
            self.q = self.q[:-1]
            self.refilter()
        elif self.filt and isinstance(k, str) and len(k) == 1:
            self.q += k
            self.refilter()
        return None

    def run(self):
        return modal(self, self.loop)


def choose(title, items, idx=0, keys=(), footer="", **kw):
    """(index or None, key)"""
    return ListBox(title, items, idx, keys, footer, **kw).run()


# ---------------------------------------------------------------- background task with a window


class Cancelled(Exception):
    """Raised in a background task when the user pressed Esc."""

    pass


class Task:
    """What a background task sees: status() shows a text, and stops the task after Esc."""

    def __init__(self):
        self.text, self.cancel = "", False

    def status(self, text):
        self.text = text
        if self.cancel:
            raise Cancelled


class _Busy:
    """Small window that shows what a task is doing."""

    def __init__(self, title, task):
        self.title, self.task, self.t0 = title, task, time.monotonic()

    def draw(self):
        w = min(70, ui.w - 4)
        y, x = ui.h // 2 - 3, (ui.w - w) // 2
        ui.fill(y, x, 6, w, "dlg")
        ui.shadow(y, x, 6, w)
        ui.frame(y, x + 1, 6, w - 2, "dlg", self.title, "dlg.t")
        ui.put(y + 2, x + 3, clean(self.task.text), "dlg", w - 6)
        t = time.monotonic() - self.t0
        spin = "|/-\\"[int(t * 8) % 4]
        ui.put(y + 3, x + 3, T("{0} {1} s    Esc = stop").format(spin, f"{t:.0f}"), "dlg.dim")


def busy(title, fn):
    """Run fn(task) in a thread. Returns its result; None if cancelled."""
    task, box = Task(), {}

    def work():
        try:
            box["r"] = fn(task)
        except Cancelled:
            pass
        except Exception as e:
            box["e"] = e

    th = threading.Thread(target=work, daemon=True)
    th.start()
    th.join(0.15)  # short tasks: no flicker
    if th.is_alive():

        def loop(k):
            if k in ("esc", "c-c", "f10"):
                task.cancel = True
            return None if th.is_alive() else True

        modal(_Busy(title, task), loop, 0.1)
    if "e" in box:
        error(f"{type(box['e']).__name__}: {box['e']}")
    return box.get("r")


# ---------------------------------------------------------------- menu bar


class MenuBar:
    """menus: [(title, [(label, key, function) or None, ...]), ...]"""

    def __init__(self, menus, idx=0, pos=0):
        self.menus, self.m, self.i = menus, idx, pos
        self._fix(1)

    def _fix(self, d):
        items = self.menus[self.m][1]
        self.i %= len(items)
        while items[self.i] is None:
            self.i = (self.i + d) % len(items)

    @staticmethod
    def titles(menus):
        x, out = 1, []
        for t, _ in menus:
            out.append((x, "  " + t + "  "))
            x += swidth(t) + 4
        return out

    @staticmethod
    def draw_bar(menus, on=None):
        ui.put(0, 0, "", "menu", ui.w)
        for i, (x, t) in enumerate(MenuBar.titles(menus)):
            ui.put(0, x, t, "menu.on" if i == on else "menu")

    def geometry(self):
        items = self.menus[self.m][1]
        lw = max(swidth(i[0]) for i in items if i)
        kw = max(len(i[1]) for i in items if i)
        w = lw + kw + 7
        return min(self.titles(self.menus)[self.m][0], max(0, ui.w - w)), w, lw, kw

    def draw(self):
        self.draw_bar(self.menus, self.m)
        items = self.menus[self.m][1]
        x, w, lw, kw = self.geometry()
        ui.fill(1, x, len(items) + 2, w, "menu")
        ui.shadow(1, x, len(items) + 2, w)
        ui.frame(1, x, len(items) + 2, w, "menu")
        for i, it in enumerate(items):
            if it is None:
                ui.put(2 + i, x, "╟" + "─" * (w - 2) + "╢", "menu")
            else:
                on = i == self.i
                ui.put(2 + i, x + 1, f" {fit(it[0], lw)}   {it[1]:>{kw}} ", "menu.on" if on else "menu")

    def loop(self, k):
        items = self.menus[self.m][1]
        if isinstance(k, Mouse):
            if k.kind == "down" or k.kind == "drag":
                if k.y == 0:
                    for i, (x, t) in enumerate(self.titles(self.menus)):
                        if x <= k.x < x + swidth(t):
                            self.m, self.i = i, 0
                            self._fix(1)
                    return None
                x, w, _, _ = self.geometry()
                if x < k.x < x + w - 1 and 2 <= k.y < 2 + len(items):
                    if items[k.y - 2]:
                        self.i = k.y - 2
                        if k.kind == "down":
                            return (items[self.i][2],)
                elif k.kind == "down":
                    return (None,)
            return None
        if k in ("esc", "f9", "f10"):
            return (None,)
        if k == "left":
            self.m = (self.m - 1) % len(self.menus)
            self.i = 0
        elif k in ("right", "tab"):
            self.m = (self.m + 1) % len(self.menus)
            self.i = 0
        elif k == "up":
            self.i -= 1
            self._fix(-1)
        elif k == "down":
            self.i += 1
            self._fix(1)
        elif k == "home":
            self.i = 0
        elif k == "end":
            self.i = len(items) - 1
        elif k == "enter":
            return (items[self.i][2],)
        elif isinstance(k, str) and len(k) == 1:
            order = list(range(self.i + 1, len(items))) + list(range(self.i + 1))
            for i in order:
                if items[i] and items[i][0].lower().startswith(k.lower()):
                    self.i = i
                    break
        self._fix(1)
        return None

    def run(self):
        """Chosen function or None; remembers self.m and self.i."""
        return modal(self, self.loop)[0]
