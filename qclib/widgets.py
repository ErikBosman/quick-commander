"""Dialogs, input fields, lists and the menu.

A widget has draw() and loop(key). modal() puts it on top of what is already on screen
and returns as soon as loop() gives an answer. Calls are therefore plain and
sequential: ask(...) returns the button that was chosen. There are no callbacks and no event
queue, so a function that needs three answers simply asks three questions, one after another.

What other modules mostly use:

  message, error          show a text
  ask                     a question with buttons
  prompt                  ask for one line of text
  form                    a dialog with several fields, given as a list of tuples
  choose                  pick a line from a list, with a filter while typing
  busy                    run slow work in a thread behind a small window with Esc = stop
  MenuBar                 the pull-down menus of the main screen

The convention for loop(key): None means "stay open", anything else closes the widget and is
the result of modal(). A result can itself be "nothing chosen", and that is why several widgets
return a tuple: (None, "esc") is an answer, None is not.

Dialogs can be opened from within a dialog; each one is just another layer on the screen. All
of this runs in the main thread. Only the function given to busy() runs in another one.
"""

import subprocess
import threading
import time

from .i18n import T
from .term import Mouse, Paste, clean, cut, cwidth, fit, swidth, ui

# Earlier input per kind of field: name -> list, newest first. The name (such as "search" or
# "cmd") is chosen by the caller, so fields that ask for the same thing share their history. The
# main program loads this at the start and saves it at the end.
HISTORY = {}


def remember(name, text):
    """Put text at the front of the history called name.

    Nothing happens without a name (a field without history) or without text. A text that was
    used before moves to the front instead of appearing twice. At most 100 are kept, so that the
    saved settings do not grow without end.
    """
    if name and text:
        h = HISTORY.setdefault(name, [])
        if text in h:
            h.remove(text)
        h.insert(0, text)
        del h[100:]


def wrap(s, w):
    """Divide one line of text over rows of at most w columns. Always at least one row.

    The module textwrap counts characters, and Chinese, Japanese and Korean ones take two columns
    each. Those can be split anywhere; other text at a space, or in a word that is too long by itself.
    Spaces at the start of the line stay, because some texts use them to indent.
    """
    out = []
    while swidth(s) > w:
        # At least one character, or it would never end in a very narrow window.
        i = len(cut(s, w)) or 1
        if s[i] != " " and cwidth(s[i]) < 2 and s[:i].strip():
            # Go back to behind the last space, unless that is part of the indentation.
            j = s.rfind(" ", 0, i) + 1
            i = j if s[:j].strip() else i
        out.append(s[:i])
        s = s[i:].lstrip(" ")
    return [*out, s]


class Edit:
    """Single-line input field.

    It holds the text and handles keys, but is not a widget of its own: a dialog or the command
    line contains it, calls draw() with a position, and gives it the keys through handle().

    text   the current text
    pos    position of the cursor in text, from 0 to len(text)
    off    number of characters that have scrolled out of view on the left
    hist   name of the list in HISTORY, or None
    fresh  True as long as the text is a suggestion: the first letter replaces everything, while
           a key such as an arrow or End keeps it for editing
    """

    def __init__(self, text="", hist=None, fresh=False):
        """text: the first contents. hist: name of the history. fresh: see the class.

        An empty text is never fresh, as there is nothing to replace.
        """
        self.text, self.pos, self.off, self.hist = text, len(text), 0, hist
        self.fresh = fresh and bool(text)  # first letter replaces everything

    def set(self, text):
        """Replace the whole text and put the cursor at the end."""
        self.text, self.pos, self.fresh = text, len(text), False

    def insert(self, s):
        """Insert string s at the cursor; a suggestion that was not touched yet disappears first."""
        if self.fresh:
            self.text, self.pos, self.fresh = "", 0, False
        self.text = self.text[: self.pos] + s + self.text[self.pos :]
        self.pos += len(s)

    def _word(self, d):
        """Position of the start of the previous word (d < 0) or the end of the next one (d > 0).

        First the signs next to the cursor are skipped and then the letters and digits, so in a
        path every part counts as a word.
        """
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
        """Process a key. True if the field used it, False if the caller can do something with it.

        This lets a dialog offer every key to the field first and still have Tab, Enter and the
        like for itself.
        """
        if isinstance(k, Paste):
            # There is only one line, so line breaks become spaces.
            self.insert(k.text.replace("\n", " ").strip())
            return True
        # Mouse events and None (time is up) are not for the field.
        if not isinstance(k, str):
            return False
        t, p = self.text, self.pos
        # Key names of one character are ordinary characters; all others are longer.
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
        # Delete the word before the cursor.
        elif k in ("c-w", "a-bs"):
            q = self._word(-1)
            self.text, self.pos = t[:q] + t[p:], q
        # Delete everything.
        elif k == "c-y":
            self.set("")
        # Delete from the cursor to the end.
        elif k == "c-k":
            self.text = t[:p]
        else:
            return False
        # Every key that was handled ends the suggestion, also one that only moved the cursor.
        self.fresh = False
        return True

    def draw(self, y, x, w, style, focus, selstyle=None):
        """Draw the field at (y, x), w columns wide.

        focus: it has the focus, so the cursor is shown here. selstyle: the style for a suggestion
        that the next letter will replace, so that this can be seen in advance.
        """
        # Scroll just far enough to keep the cursor visible: first to the left, then to the right. The
        # limit is w - 1 because the cursor itself needs a column behind the last character. This
        # counts columns and not characters, for text with wide characters.
        if self.pos < self.off:
            self.off = self.pos
        while swidth(clean(self.text[self.off : self.pos])) > w - 1:
            self.off += 1
        # No ellipsis: that would look like a part of the text.
        s = fit(self.text[self.off :], w, ell="")
        ui.put(y, x, s, selstyle if self.fresh and focus and selstyle else style)
        if focus:
            ui.cursor = (y, x + swidth(clean(self.text[self.off : self.pos])))


def modal(layer, loop, timeout=None):
    """Draw layer on top and feed keys to loop() until it returns something other than None.

    That value is the result. timeout is in seconds: loop() then also gets None now and then,
    and the screen is drawn again, for windows that show something that changes. layer and loop
    are separate, so a caller can handle keys in its own way with an existing window.
    """
    ui.layers.append(layer)
    try:
        while True:
            ui.redraw()
            k = ui.getkey(timeout)
            r = loop(k)
            if r is not None:
                return r
    # Also after an exception, or a dialog that no longer works would stay on the screen.
    finally:
        ui.layers.remove(layer)


class Form:
    """Dialog. items:
    ("text", text) ("sep",) ("input", key, label, value, history)
    ("check", key, label, on) ("checks", [(key, label, on), ...])
    ("radio", key, label, [options], index)

    "text" is wrapped to the width and "sep" is a horizontal line. "input" is a field with its
    label above it, "check" a box to tick, "checks" several of those on one row, and "radio" a
    choice of one, with index as the option chosen at first. key is the name of the value in the
    result: a string for "input", True or False for a box, and the number of the option for "radio".

    The constructor turns items into two lists, because drawing and moving around need different
    things. rows has one entry per screen row:

      ("text", line)  ("sep",)  ("input", key)  ("checks", [(key, label, x), ...])
      ("radio", key, option number, option text)

    focus has everything that Tab can stop at, in order, the buttons last, as (kind, id, row, x).
    id is the key, for "radio" (key, option number), and for "button" its number. Only kind and id
    are used to recognise something; together they are called "what" below.
    """

    def __init__(self, title, items, buttons=None, danger=False, width=60, focus=None):
        """Lay out the dialog.

        buttons  labels; the default is OK and Cancel. The first one is also what Enter does when the
                 focus is not on a button
        danger   red, for errors and for questions about losing something
        width    wanted width; a small screen makes it less
        focus    index in self.focus of what has the focus at first; the default is the first item
        """
        buttons = buttons or ("OK", T("Cancel"))
        self.title, self.buttons, self.danger = title, buttons, danger
        # Base of the style names: "dlg" or "err", with ".t", ".on" and so on behind it.
        self.st = "err" if danger else "dlg"
        self.width = max(24, min(width, ui.w - 4))
        # Width of the contents. On each side 3 columns are lost: an empty one, the frame and a space.
        iw = self.width - 6
        # val: values of boxes and options. edits: the input fields. Both by key.
        self.rows, self.focus, self.val, self.edits = [], [], {}, {}
        for it in items:
            kind = it[0]
            if kind == "text":
                for line in it[1].split("\n"):
                    for l in wrap(clean(line), iw):
                        self.rows.append(("text", l))
            elif kind == "sep":
                self.rows.append(("sep",))
            elif kind == "input":
                _, key, label, value, hist = it
                if label:
                    self.rows.append(("text", label))
                # True: the value is a suggestion that typing replaces.
                self.edits[key] = Edit(value, hist, True)
                self.focus.append(("input", key, len(self.rows), 0))
                self.rows.append(("input", key))
            elif kind == "check" or kind == "checks":
                # A single box is a row with one box. x is where the box starts within the row.
                row, x = [], 0
                for key, label, on in it[1] if kind == "checks" else [it[1:]]:
                    self.val[key] = bool(on)
                    self.focus.append(("check", key, len(self.rows), x))
                    row.append((key, label, x))
                    x += swidth(label) + 6  # 4 for "[x] " and 2 between two boxes
                self.rows.append(("checks", row))
            elif kind == "radio":
                _, key, label, opts, idx = it
                self.val[key] = idx
                if label:
                    self.rows.append(("text", label))
                for i, o in enumerate(opts):
                    self.focus.append(("radio", (key, i), len(self.rows), 0))
                    self.rows.append(("radio", key, i, o))
        # Index in self.focus where the buttons start.
        self.first_button = len(self.focus)
        # spread buttons over several lines if they don't fit
        # blines: per line a list of (button number, label, x). x: where the button starts.
        self.blines, line, x = [], [], 0
        for i, b in enumerate(buttons):
            bw = swidth(b) + 4  # 4 for "[ " and " ]"
            if line and x + bw > iw + 2:
                self.blines.append(line)
                line, x = [], 0
            line.append((i, b, x))
            x += bw + 1
        self.blines.append(line)
        for i in range(len(buttons)):
            self.focus.append(("button", i, 0, 0))
        # Index in self.focus of what has the focus now.
        self.f = focus if focus is not None else 0
        # What is where, for the mouse: (row, column, width, what). Filled again by each draw().
        self.hits = []

    def draw(self):
        """Draw the dialog in the middle of the screen, and note in self.hits where everything is."""
        st = self.st
        # 5 = the frame above and below, and an empty row above the contents, above the buttons
        # and below the buttons.
        h = len(self.rows) + len(self.blines) + 5
        w = self.width
        y, x = max(0, (ui.h - h) // 2), (ui.w - w) // 2
        self.hits = []
        ui.fill(y, x, h, w, st)
        ui.shadow(y, x, h, w)
        ui.frame(y, x + 1, h, w - 2, st, self.title, st + ".t")
        # The item with the focus, to be drawn in the ".on" style.
        cur = self.focus[self.f]
        for i, r in enumerate(self.rows):
            yy, xx = y + 2 + i, x + 3
            if r[0] == "text":
                ui.put(yy, xx, r[1], st)
            elif r[0] == "sep":
                # The ends join the double lines of the frame at the sides.
                ui.put(yy, x + 1, "╟" + "─" * (w - 4) + "╢", st)
            elif r[0] == "input":
                # A field with a history is two columns shorter, for the arrow that shows this.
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
        # Each line of buttons is centred. total is its width: start of the last button plus its
        # own width.
        for j, line in enumerate(self.blines):
            total = line[-1][2] + swidth(line[-1][1]) + 4
            bx = x + (w - total) // 2
            for i, b, dx in line:
                on = cur[:2] == ("button", i)
                yy = y + 3 + len(self.rows) + j
                ui.put(yy, bx + dx, f"[ {b} ]", st + ".on" if on else st)
                self.hits.append((yy, bx + dx, swidth(b) + 4, ("button", i)))

    def result(self, b):
        """Result when button number b is chosen: (b, values by key).

        The input is also put in the history here, whichever button it was. So text typed before
        choosing Cancel can be found again, but not after Esc, which does not come here.
        """
        v = dict(self.val)
        for k, e in self.edits.items():
            v[k] = e.text
            remember(e.hist, e.text)
        return (b, v)

    def loop(self, k):
        """Process a key; see modal(). Returns (button number, values), or (None, {}) after Esc or F10."""
        if k is None:
            return None
        cur = self.focus[self.f]
        # A click goes to what is under it, and does the same as the space bar there.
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
        # In an input field, the field gets the keys first. What it does not use continues below.
        if cur[0] == "input":
            e = self.edits[cur[1]]
            # The history opens as a list on top of this dialog. Up and down are not available for
            # it: those move between the fields.
            if k in ("c-down", "f4") and e.hist and HISTORY.get(e.hist):
                i, _ = choose(T("History"), HISTORY[e.hist])
                if i is not None:
                    e.set(HISTORY[e.hist][i])
                return None
            if e.handle(k):
                return None
        # Enter confirms the whole dialog, from anywhere. Only on a button is it that button.
        if k == "enter":
            return self.result(cur[1] if cur[0] == "button" else 0)
        # Left and right also move, but not in options, and in a field they have already been
        # used to move the cursor. % makes it go round from the last item to the first.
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
        """Switch a box over, or choose an option; what is (kind, id), see the class.

        Other kinds, such as an input field that was clicked, are ignored.
        """
        if what[0] == "check":
            self.val[what[1]] = not self.val[what[1]]
        elif what[0] == "radio":
            self.val[what[1][0]] = what[1][1]

    def run(self):
        """(button number, values); the button number is None on Esc."""
        return modal(self, self.loop)


def form(title, items, buttons=None, **kw):
    """Show a Form and return the values for the first button, otherwise None.

    The usual way for "OK or nothing". kw goes to Form: danger, width, focus.
    """
    b, v = Form(title, items, buttons, **kw).run()
    return v if b == 0 else None


def ask(title, text, buttons=None, danger=False, focus=0, width=60):
    """Ask a question. Number of the chosen button, None on Esc.

    The default buttons are Yes and No. focus is the button chosen at first; callers use 1 with a
    dangerous question, so that Enter without reading does no harm. Note that 0 means the first
    button, so test the result with == 0 and not for being true.
    """
    f = Form(title, [("text", text)], buttons or (T("Yes"), T("No")), danger, width)
    # There are only texts and buttons here, so the index in the focus list is the button number.
    f.f = focus
    return f.run()[0]


def message(title, text, danger=False, width=64):
    """Show a text with an OK button, and wait until it is closed."""
    ask(title, text, ("OK",), danger, 0, width)


def error(text, title=None):
    """Show an error in red. text may also be an exception."""
    message(title or T("Error"), str(text), True)


def prompt(title, label, value="", hist=None):
    """Ask for one line of text. Returns it (it can be empty), or None when cancelled.

    value is the suggestion that is there at first, hist the name of the history.
    """
    v = form(title, [("input", "x", label, value, hist)])
    return v["x"] if v else None


class ListBox:
    """List to choose from. Typing filters it; extra keys can be passed to the caller.

    items   the lines, as strings
    view    indexes in items of the lines that match the filter, in order
    cur     position of the cursor, as an index in view (not in items)
    top     index in view of the first line on the screen
    q       the filter that was typed
    keys    names of extra keys that close the list, such as "del"; the caller sees which one it was

    The result is (index in items, key), or (None, "esc"). So the index is right whatever filter was
    used. draw() stores the position (x, y) and n, the number of lines that fit in the window. loop()
    needs those, and the width w, for the mouse and for Page Up and Down.
    """

    def __init__(self, title, items, idx=0, keys=(), footer="", styles=None, width=None, filt=True):
        """title: above the list. idx: line with the cursor at first. footer: hint below the list.

        styles: a list with a style name for every item, or None if all have the normal one. width: fixed
        width; by default the longest line decides. filt=False: typing does not filter, for lists that use
        letters as keys.
        """
        self.title, self.items, self.keys, self.footer = title, items, keys, footer
        self.styles, self.filt, self.q, self.top = styles, filt, "", 0
        # The longest of the lines, title and footer, at least 24, plus 6 for the frame and the space
        # beside it. Never wider than the screen.
        self.w = min(
            ui.w - 4, width or max([swidth(clean(i)) for i in items] + [swidth(title) + 4, swidth(footer) + 2, 24]) + 6
        )
        self.view = list(range(len(items)))
        self.cur = min(max(idx, 0), max(len(items) - 1, 0))

    def refilter(self):
        """Work out view after a change of q, and go back to the top.

        Every word must occur somewhere in the line, in any order and without looking at capitals:
        "doc pro" also finds "projects/documents".
        """
        words = self.q.lower().split()
        self.view = [i for i, s in enumerate(self.items) if all(q in s.lower() for q in words)]
        self.cur = self.top = 0

    def draw(self):
        """Draw the list in the middle, with the cursor in view."""
        # The height depends on all items and not on what the filter left, so the window keeps its
        # size while typing. 8 rows are kept free for the frame and for some space around it.
        n = min(max(len(self.items), 1), ui.h - 8)
        self.n = n
        h, w = n + 4, self.w
        y, x = max(0, (ui.h - h) // 2), (ui.w - w) // 2
        self.y, self.x = y, x
        ui.fill(y, x, h, w, "dlg")
        ui.shadow(y, x, h, w)
        ui.frame(y + 1, x + 1, h - 2, w - 2, "dlg", self.title, "dlg.t")
        # Scroll no further than needed to show the cursor.
        if self.cur < self.top:
            self.top = self.cur
        if self.cur >= self.top + n:
            self.top = self.cur - n + 1
        for j in range(n):
            if self.top + j < len(self.view):
                i = self.view[self.top + j]  # number in items of the line on this row
                on = self.top + j == self.cur
                st = "dlg.on" if on else (self.styles[i] if self.styles else "dlg")
                ui.put(y + 2 + j, x + 2, " " + self.items[i], st, w - 4)
        # On the bottom line of the frame: the filter if there is one, else the hint, and a counter
        # if not everything fits.
        foot = T(" Find: {0}_ ").format(self.q) if self.q else f" {self.footer} " if self.footer else ""
        if len(self.view) > n:
            foot = f"{foot} {self.cur + 1}/{len(self.view)} "
        ui.put(y + h - 2, x + 3, cut(foot, w - 6), "dlg.t")

    def loop(self, k):
        """Process a key; see modal(). Returns (index in items or None, key) when the list closes."""
        last = len(self.view) - 1
        if isinstance(k, Mouse):
            if k.kind == "wheelup":
                self.cur = max(0, self.cur - 3)
            elif k.kind == "wheeldown":
                self.cur = max(0, min(last, self.cur + 3))
            elif k.kind == "down":
                # Row in the list that was clicked; the first line is two rows below the top.
                j = k.y - self.y - 2
                if self.x <= k.x < self.x + self.w and 0 <= j < self.n and self.top + j <= last:
                    # The first click only moves the cursor there; a click on the cursor opens it.
                    if self.cur == self.top + j or k.double:
                        return (self.view[self.cur], "enter")
                    self.cur = self.top + j
                # Outside the window: close it. A click on the frame does nothing.
                elif not (self.y <= k.y < self.y + self.n + 4 and self.x <= k.x < self.x + self.w):
                    return (None, "esc")
            return None
        # The first Esc clears the filter, the next one closes the list.
        if k == "esc" and self.q:
            self.q = ""
            self.refilter()
        elif k in ("esc", "f10"):
            return (None, "esc")
        # Extra keys come before the filter, so a letter in keys is a command and not a filter.
        elif k == "enter" or k in self.keys:
            if self.view:
                return (self.view[self.cur], k)
            # An extra key such as "ins" (add something) also has a use in an empty list; Enter does not.
            if k in self.keys:
                return (None, k)
        # Up and down go round at the ends.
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
        """Show the list and wait; result as in loop()."""
        return modal(self, self.loop)


def choose(title, items, idx=0, keys=(), footer="", **kw):
    """Show a ListBox: (index or None, key).

    Test the index with "is not None", because the first line has index 0.
    """
    return ListBox(title, items, idx, keys, footer, **kw).run()


# ---------------------------------------------------------------- background task with a window


class Cancelled(Exception):
    """Raised in a background task when the user pressed Esc.

    An exception, because it ends the work at any depth and still runs every finally and with on
    the way, so that temporary files are cleaned up and files are closed.
    """

    pass


class Task:
    """What a background task sees: status() shows a text, and stops the task after Esc.

    This is all that the two threads share while the task runs. text is written by the task and read
    by the window; cancel is written by busy() and read by the task. Assigning an attribute is a
    single step in Python, so no lock is needed.
    """

    def __init__(self):
        """No text yet, and not cancelled."""
        self.text, self.cancel = "", False

    def status(self, text):
        """Show text in the window; called by the task, often, for example for each file.

        Raises Cancelled after Esc. A thread cannot be stopped from outside, so the task has to come
        here regularly: a task that never calls status() cannot be stopped.
        """
        self.text = text
        if self.cancel:
            raise Cancelled


class _Busy:
    """Small window that shows what a task is doing.

    Only draws; busy() handles the keys. t0 is the start, to show the time that has passed.
    """

    def __init__(self, title, task):
        """title: above the window. task: the Task whose text is shown."""
        self.title, self.task, self.t0 = title, task, time.monotonic()

    def draw(self):
        """Draw the text of the task, a turning line and the number of seconds."""
        w = min(70, ui.w - 4)
        y, x = ui.h // 2 - 3, (ui.w - w) // 2
        ui.fill(y, x, 6, w, "dlg")
        ui.shadow(y, x, 6, w)
        ui.frame(y, x + 1, 6, w - 2, "dlg", self.title, "dlg.t")
        ui.put(y + 2, x + 3, clean(self.task.text), "dlg", w - 6)
        t = time.monotonic() - self.t0
        # Eight steps per second: shows that the program is alive, even when the text stays the same.
        spin = "|/-\\"[int(t * 8) % 4]
        ui.put(y + 3, x + 3, T("{0} {1} s    Esc = stop").format(spin, f"{t:.0f}"), "dlg.dim")


def busy(title, fn):
    """Run fn(task) in a thread. Returns its result; None if cancelled.

    The main thread meanwhile keeps the screen alive and listens for Esc. For the caller it is an
    ordinary call that takes some time. An exception in fn is shown to the user and also gives None,
    so a caller for whom None is a normal result cannot tell the difference. fn must not draw
    or ask anything: only the main thread may use the screen.
    """
    # box brings the result ("r") or the exception ("e") from the thread to here.
    task, box = Task(), {}

    def work():
        """The body of the thread. No exception may escape: a thread has nobody to pass it on to."""
        try:
            box["r"] = fn(task)
        except Cancelled:
            pass
        except Exception as e:
            box["e"] = e

    # daemon: a task that does not stop cannot keep the program from ending.
    th = threading.Thread(target=work, daemon=True)
    th.start()
    th.join(0.15)  # short tasks: no flicker
    if th.is_alive():

        def loop(k):
            """Ask the task to stop on Esc, and close the window once the thread has ended.

            Not at Esc itself: the task must first have finished cleaning up.
            """
            if k in ("esc", "c-c", "f10"):
                task.cancel = True
            return None if th.is_alive() else True

        modal(_Busy(title, task), loop, 0.1)
    if "e" in box:
        error(f"{type(box['e']).__name__}: {box['e']}")
    return box.get("r")


def command(task, cmd, timeout=None):
    """Run a program inside a task, so that Esc can stop it.

    cmd is a list with the program and its arguments. It gets no input, and the result is the same as that
    of subprocess.run() with capture_output: returncode, stdout and stderr, as bytes. After Esc the program
    is stopped and Cancelled goes on to busy(). timeout is in seconds; after it subprocess.TimeoutExpired
    is raised.
    """
    end = None if timeout is None else time.monotonic() + timeout
    pipe = subprocess.PIPE
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=pipe, stderr=pipe) as p:
        try:
            while True:
                # communicate() can be called again after its time is up, without losing output.
                try:
                    out, err = p.communicate(timeout=0.1)
                    return subprocess.CompletedProcess(cmd, p.returncode, out, err)
                except subprocess.TimeoutExpired:
                    task.status(task.text)  # raises Cancelled after Esc
                    if end is not None and time.monotonic() > end:
                        raise subprocess.TimeoutExpired(cmd, timeout)
        except BaseException:
            p.kill()  # the end of the with waits until it is gone
            raise


# ---------------------------------------------------------------- menu bar


class MenuBar:
    """Pull-down menus. menus: [(title, [(label, key, function) or None, ...]), ...]

    None is a separator line. key is only the text on the right that tells which key does the
    same; the main screen handles the keys itself. self.m is the number of the open menu and
    self.i the number of the chosen line in it. The caller keeps both, to open the menu at the
    same place next time.
    """

    def __init__(self, menus, idx=0, pos=0):
        """idx: number of the menu to open. pos: line in it."""
        self.menus, self.m, self.i = menus, idx, pos
        self._fix(1)

    def _fix(self, d):
        """Make self.i valid: go round at the ends, and step over separators in direction d (1 or -1).

        Every menu must have at least one line that is not a separator.
        """
        items = self.menus[self.m][1]
        self.i %= len(items)
        while items[self.i] is None:
            self.i = (self.i + d) % len(items)

    @staticmethod
    def titles(menus):
        """Position of the titles in the bar: a list of (x, text with two spaces on each side).

        One calculation for drawing and for the mouse, so that the two always agree.
        """
        x, out = 1, []
        for t, _ in menus:
            out.append((x, "  " + t + "  "))
            x += swidth(t) + 4
        return out

    @staticmethod
    def draw_bar(menus, on=None):
        """Draw the bar on the top row; on is the number of the open menu, None if there is none.

        A static method, because the main screen also shows the bar when no menu is open.
        """
        ui.put(0, 0, "", "menu", ui.w)
        for i, (x, t) in enumerate(MenuBar.titles(menus)):
            ui.put(0, x, t, "menu.on" if i == on else "menu")

    def geometry(self):
        """Place and size of the open menu: (x, width, width of the labels, width of the keys)."""
        items = self.menus[self.m][1]
        lw = max(swidth(i[0]) for i in items if i)
        kw = max(len(i[1]) for i in items if i)
        # 7 = the frame (2), a space at both ends (2) and three between label and key.
        w = lw + kw + 7
        # Below its title, but moved to the left when it would fall off the screen.
        return min(self.titles(self.menus)[self.m][0], max(0, ui.w - w)), w, lw, kw

    def draw(self):
        """Draw the bar and the open menu below it."""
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
        """Process a key; see modal(). Returns (function,) or (None,) when the menu closes.

        The tuple with one element is needed because None by itself means "stay open". The function
        is not called here but by the caller, after the menu has gone from the screen.
        """
        items = self.menus[self.m][1]
        if isinstance(k, Mouse):
            # With the button held down the menus can be walked through, as with a press.
            if k.kind == "down" or k.kind == "drag":
                if k.y == 0:
                    for i, (x, t) in enumerate(self.titles(self.menus)):
                        if x <= k.x < x + swidth(t):
                            self.m, self.i = i, 0
                            self._fix(1)
                    return None
                x, w, _, _ = self.geometry()
                # Inside the frame. A separator does nothing. A press chooses, a drag only moves.
                if x < k.x < x + w - 1 and 2 <= k.y < 2 + len(items):
                    if items[k.y - 2]:
                        self.i = k.y - 2
                        if k.kind == "down":
                            return (items[self.i][2],)
                # A press next to the menu closes it.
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
        # A letter goes to the next line that starts with it: first those below the cursor and
        # then from the top, so pressing it again goes to the next one.
        elif isinstance(k, str) and len(k) == 1:
            order = list(range(self.i + 1, len(items))) + list(range(self.i + 1))
            for i in order:
                if items[i] and items[i][0].lower().startswith(k.lower()):
                    self.i = i
                    break
        # The new place may be a separator, after Home, End or a change of menu.
        self._fix(1)
        return None

    def run(self):
        """Chosen function or None; remembers self.m and self.i."""
        return modal(self, self.loop)[0]
