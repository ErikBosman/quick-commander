"""Built-in editor (F4).

The text is a list of lines. Every change goes through Editor.replace(), which also
records how to reverse it; that is what makes undo simple and complete. Bytes that are
not valid text survive unchanged, so editing one line never damages the rest.

That works because the file is decoded with "surrogateescape": a byte that is not valid UTF-8
becomes a special character, which turns into the same byte again when saving.

A position in the text is always (line, index in that line), both from 0. The index counts
characters. A column on the screen is something else, because of tabs and wide characters;
width(), col() and at_col() convert between the two.

Editor.run() shows the editor on the full screen until it is closed. Other modules also use
write_file(), the safe way to save, for QC's own settings and for the start-up file of the shell.
"""

import os
import re
import shutil
import stat
import subprocess
import tempfile

from .i18n import T
from .term import Mouse, Paste, clean, cut, cwidth, drop, swidth, ui
from .viewer import fkey_at, fkeys, highlight, lang_for
from .widgets import ask, error, form, prompt

# The text that was last copied or cut. A list with one element, so that functions can replace the
# contents without "global"; all editors in this process share it.
CLIP = [""]


def clip_set(text):
    """Put text on the clipboard: always QC's own, and also that of the desktop if possible.

    A program in a terminal is not connected to the desktop itself, so this needs a helper:
    wl-copy for Wayland or xclip for X11. Without one, or if it fails, copying within QC still works.
    """
    CLIP[0] = text
    # A helper is of no use without its display, for example over SSH.
    cmd = (
        ["wl-copy"]
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy")
        else ["xclip", "-selection", "clipboard"]
        if os.environ.get("DISPLAY") and shutil.which("xclip")
        else None
    )
    if cmd:
        # No output, because that would end up in the middle of the screen, and at most 2 seconds,
        # so that a helper that hangs does not block the editor.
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
    """Text to paste: the desktop's clipboard (Wayland or X11), otherwise the text last copied in QC.

    Pasting with the terminal's own key does not come here; that arrives as a Paste.
    """
    # -n: do not add a line break at the end; -t text: only text, no pictures.
    # xclip: -o prints the clipboard; an error means that it is empty or has no text.
    cmd = (
        ["wl-paste", "-n", "-t", "text"]
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste")
        else ["xclip", "-selection", "clipboard", "-o"]
        if os.environ.get("DISPLAY") and shutil.which("xclip")
        else None
    )
    if cmd:
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=2)
            if r.returncode == 0:
                return r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return CLIP[0]


def write_file(path, data):
    """Save atomically; in place when ownership or hard links require it.

    path is the file and data the bytes. "Atomically" means that the new contents are first written
    to a temporary file, which then takes the place of the old one in a single step. If the disk
    fills up or the power fails halfway, the old file is still complete.

    But the result is a new file, and that is not always right. It would belong to the current user
    instead of the owner, a hard link under another name would keep the old contents, and a device
    cannot be replaced at all. The group can be put back, but only if the user is in it. In all those
    cases, and when no new file can be made in the folder, the existing file is overwritten, without
    that protection. Raises OSError when saving fails.
    """
    path = os.path.realpath(path)  # follow symbolic links, so that the link stays and its target changes
    st = os.stat(path) if os.path.exists(path) else None
    # New file, or an ordinary one of our own with a single name that we may write to. The last test
    # matters because replacing needs write permission for the folder only, not for the file.
    if st is None or (
        st.st_uid == os.geteuid() and st.st_nlink == 1 and stat.S_ISREG(st.st_mode) and os.access(path, os.W_OK)
    ):
        tmp = None
        try:
            # In the same folder, because a rename is only a single step within one file system.
            fd, tmp = tempfile.mkstemp(prefix=".qc-", dir=os.path.dirname(path))
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                # Make sure that the contents are on the disk before the new name points to them.
                os.fsync(f.fileno())
            if st:
                # The group first, as changing it can clear some permissions. If the user is not in that
                # group this is a PermissionError, and the file is written in place below.
                if os.stat(tmp).st_gid != st.st_gid:
                    os.chown(tmp, -1, st.st_gid)
                # Same permissions and other attributes as the old file, but the time is now.
                shutil.copystat(path, tmp)
                os.utime(tmp)
            else:
                # mkstemp makes a file that only the user may read. A new file must get the usual
                # permissions: rw for all, less the umask. The umask can only be read by setting it, so
                # set it back at once.
                mask = os.umask(0)
                os.umask(mask)
                os.chmod(tmp, 0o666 & ~mask)
            os.replace(tmp, path)
            return
        except PermissionError:
            # No permission to make a file in this folder or to give it the right group: write into the
            # existing file, below.
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
        except BaseException:
            # Any other failure, including the end of the program: clean up and pass it on.
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
            raise
    # In place. The file is emptied first, so a failure from here on does lose the old contents.
    with open(path, "wb") as f:
        f.write(data)


class Editor:
    """One open file: its text, the cursor, the selection and what can be undone.

    path, title     the file, and the name shown in the title bar
    lines           the text: a list of strings without line breaks, always at least one
    crlf            True if the file has Windows line ends, which are put back when saving
    binary          True if there are zero bytes in it; only shown as a warning
    mtime           change time of the file in ns when it was read or saved, None if it is new
    y, x            the cursor: line, and index in that line. In the methods below, cy and cx are a new
                    place for it
    goal            column that the cursor wants to be in when moving up and down, so that it returns
                    there after a short line
    top, left       first visible line, and number of columns scrolled to the right
    h, gut          height of the text area, and width of the line numbers; set by draw()
    mark            the other end of the selection as (line, index), or None
    sticky          True after F3: moving then selects without Shift
    undo, redo      steps that can be taken back or done again, the last one at the end
    saved           length of undo when the file was last saved, or -1 if that version is out of reach
    changed         True once something was saved; the result of run()
    lang            language for the colours, see viewer.lang_for()
    tab             what the Tab key inserts: a tab or four spaces
    pat             the last search pattern, compiled

    A step in undo and redo is a list:
      [first line, old lines, new lines, cursor before, cursor after, tag]
    A list and not a tuple, because typing changes the last step instead of adding a new one.
    """

    def __init__(self, path, title=None, line=0):
        """Read the file; one that does not exist yet starts empty and is made when saving.

        title: name to show if it differs from path, such as for a file in an archive. line: where
        to put the cursor, counted from 0. Raises OSError if it cannot be read, is not an ordinary file or
        is too large.
        """
        self.path, self.title = path, title or path
        # enc is not used further: reading and saving are always in UTF-8.
        self.enc, self.crlf, self.mtime = "utf-8", False, None
        data = b""
        if os.path.exists(path):
            if not os.path.isfile(path):
                # Reading a pipe or a device could wait for ever.
                raise OSError(T("not a regular file"))
            # 64 << 20 is 64 MiB. All of it is in memory as separate lines, so there must be a limit.
            if os.path.getsize(path) > 64 << 20:
                raise OSError(T("file is too large for the built-in editor (64 MB maximum)"))
            with open(path, "rb") as f:
                data = f.read()
            self.mtime = os.stat(path).st_mtime_ns
        text = data.decode("utf-8", "surrogateescape")
        self.binary = "\0" in text
        # Only if every line ends in \r\n does the file count as a Windows file. With a mixture the
        # \r stays in the text as a character, so that saving does not change any line by itself.
        n = text.count("\r\n")
        if n and n == text.count("\n"):
            self.crlf, text = True, text.replace("\r\n", "\n")
        self.lines = text.split("\n")
        self.y, self.x, self.top, self.left, self.goal = min(line, len(self.lines) - 1), 0, 0, 0, 0
        self.mark, self.sticky = None, False
        self.undo, self.redo, self.saved = [], [], 0
        self.lang = lang_for(path, self.lines[0])
        # Does the file use tabs or spaces? Count how many of the first 400 lines start with each, and
        # do the same. A makefile only works with tabs.
        head = self.lines[:400]
        tabs = sum(l.startswith("\t") for l in head)
        self.tab = "\t" if tabs > sum(l.startswith("  ") for l in head) or "makefile" in path.lower() else "    "
        self.pat, self.changed = None, False
        self.h = 1

    @property
    def dirty(self):
        """True if the text differs from what was last saved.

        It compares the length of undo with that at the time of saving, so undoing back to the saved
        version makes the file unmodified again. If saved is -1 the first part is always true, since a
        length is never negative; the second part only confirms that.
        """
        return self.saved != len(self.undo) or bool(self.undo and self.saved < 0)

    # ---- editing: everything goes through replace()
    def replace(self, a, b, new, cy, cx, tag=None):
        """Replace lines a..b-1 with new and put the cursor at (cy, cx).

        This is the only method that changes the text, apart from undo and redo. a == b inserts lines, and
        an empty new deletes them. tag names a kind of change of which successive ones form one
        step, such as "typ" for typing: undo then takes back a piece of text and not one letter. A
        selection ends here; indent() puts it back afterwards.
        """
        old = self.lines[a:b]
        u = self.undo[-1] if self.undo else None
        if self.saved > len(self.undo):
            self.saved = -1  # the saved version can no longer be reached
        # Add to the previous step if it has the same tag, is about the same single line, and the
        # cursor is still where that step left it. Not right after saving: then the saved version must
        # stay a step of its own, or undo could not return to it.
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
        # After a new change, what was undone no longer fits the text.
        self.redo.clear()
        self.lines[a:b] = new
        # The selection may refer to lines that are different now, or gone.
        self.mark, self.sticky = None, False
        self.y, self.x = cy, cx
        self.goal = self.col()

    def _undo(self, src, dst, i, j, cur):
        """Take the last step from src, reverse it, and move it to dst; for both undo and redo.

        i and j are the places in a step of the lines that are in the text now and of those that must
        replace them: 2 and 1 for undo, 1 and 2 for redo. cur is the place of the cursor to go to:
        3 (before the change) for undo, 4 (after it) for redo.
        """
        if src:
            u = src.pop()
            self.lines[u[0] : u[0] + len(u[i])] = u[j]
            self.y, self.x = u[cur]
            self.goal = self.col()
            u[5] = None  # later typing must not be added to this step
            dst.append(u)
            # The selection may refer to lines that are different now; selecting with F3 ends too.
            self.mark, self.sticky = None, False

    def insert(self, text, tag=None):
        """Insert text at the cursor, in place of the selection if there is one.

        text can have line breaks. tag: see replace(). Deleting the selection is a step of its own
        for undo.
        """
        self.delete_sel()
        l = self.lines[self.y]
        # Put the part of the line before the cursor in front of the first new line, and the part
        # after it behind the last one. The cursor ends up between the new text and that last part.
        parts = text.split("\n")
        cy, cx = self.y + len(parts) - 1, len(parts[-1]) + (self.x if len(parts) == 1 else 0)
        parts[0] = l[: self.x] + parts[0]
        parts[-1] += l[self.x :]
        self.replace(self.y, self.y + 1, parts, cy, cx, tag)

    def sel(self):
        """The selection as ((line, index), (line, index)), in order, or None if it is empty.

        The mark can be before or after the cursor; sorting puts the first of the two in front.
        """
        if self.mark is None or self.mark == (self.y, self.x):
            return None
        return tuple(sorted((self.mark, (self.y, self.x))))

    def sel_text(self):
        """The selected text, with line breaks between lines; an empty string if there is no selection."""
        s = self.sel()
        if not s:
            return ""
        # (a, ax) is the start and (b, bx) the end, which is not included itself.
        (a, ax), (b, bx) = s
        if a == b:
            return self.lines[a][ax:bx]
        return "\n".join([self.lines[a][ax:]] + self.lines[a + 1 : b] + [self.lines[b][:bx]])

    def delete_sel(self):
        """Delete the selected text and end the selection. True if there was something to delete."""
        s = self.sel()
        self.mark, self.sticky = None, False
        if s:
            (a, ax), (b, bx) = s
            # What is left is the start of the first line joined to the end of the last one.
            self.replace(a, b + 1, [self.lines[a][:ax] + self.lines[b][bx:]], a, ax)
        return bool(s)

    # ---- columns
    @staticmethod
    def width(s):
        """Width of s on the screen in columns, for text at the start of a line.

        A tab goes on to the next multiple of 8. A character that cannot be printed is drawn as one
        visible sign (see term.clean), so it always takes at least one column.
        """
        n = 0
        for c in s:
            n += 8 - n % 8 if c == "\t" else max(cwidth(c), 1 if not c.isprintable() else 0)
        return n

    def col(self):
        """Column of the cursor on the screen, without scrolling."""
        return self.width(self.lines[self.y][: self.x])

    def at_col(self, y, col):
        """Index in line y of the character at column col; the end if the line is shorter.

        The reverse of width(), for the mouse and for moving up and down.
        """
        n = 0
        for i, c in enumerate(self.lines[y]):
            w = 8 - n % 8 if c == "\t" else cwidth(c)
            if n + w > col:
                return i
            n += w
        return len(self.lines[y])

    # ---- drawing
    def draw(self):
        """Draw the title bar, the text with line numbers, and the function keys.

        Also scrolls: most methods that move the cursor only change y and x, and here top and left are
        adjusted until the cursor is visible.
        """
        h, w = ui.h - 2, ui.w
        self.h = h
        # The line numbers are as wide as the highest one, plus a space. tw = width left for the text.
        gut = len(str(len(self.lines))) + 1
        self.gut = gut
        self.top = max(min(self.top, self.y), self.y - h + 1)
        # Sideways it jumps 8 columns further than needed, so the text does not move at every letter.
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
        ui.put(0, 0, " " + self.title, "bar", w - swidth(right))
        ui.put(0, w - swidth(right), right, "bar")
        ui.fill(1, 0, h, w, "text")
        sel = self.sel()
        for r in range(h):
            n = self.top + r
            if n >= len(self.lines):
                break
            ui.put(r + 1, 0, f"{n + 1:>{gut - 1}} ", "head" if n == self.y else "dim")
            # a and b: start and end of the selection in this line, -1 if there is none. On a line
            # that is selected to its end, b is one further than the text: the line break is included.
            line = self.lines[n]
            a = b = -1
            if sel and sel[0][0] <= n <= sel[1][0]:
                a = sel[0][1] if n == sel[0][0] else 0
                b = sel[1][1] if n == sel[1][0] else len(line) + 1
            # i = position in the line, x = column on the screen, negative left of the visible part. What is
            # to the right of the window is left out in an extremely long line, to limit the work; and far to
            # the right in such a line there are no colours, for the same reason.
            i, x, end = 0, -self.left, self.left + tw
            for text, st in highlight(line[: max(end, 4000)], self.lang if end <= 4000 else None):
                parts = [(text, st)]
                # The selection covers part of this piece: cut it in three and mark the middle one.
                if a < i + len(text) and b > i:
                    p, q = max(0, a - i), min(len(text), b - i)
                    parts = [(text[:p], st), (text[p:q], "mark"), (text[q:], st)]
                i += len(text)
                for t, sty in parts:
                    # Tabs become spaces, as many as the column in the text asks for.
                    if "\t" in t:
                        out = ""
                        for ch in t:
                            out += " " * (8 - (x + self.left + swidth(out)) % 8) if ch == "\t" else ch
                        t = out
                    t = clean(t)
                    # Drop what is to the left of the visible part.
                    if x < 0:
                        t, x = drop(t, -x), min(0, x + swidth(t))
                    if t and 0 <= x < tw:
                        ui.put(r + 1, gut + x, cut(t, tw - x), sty)
                    x += swidth(t)
            # Show a selected line break as one marked cell, so that empty lines are visible too.
            if b > len(line) and 0 <= x < tw:
                ui.put(r + 1, gut + x, " ", "mark")
        ui.cursor = (self.y - self.top + 1, gut + c - self.left)
        fkeys(["Help", "Save", "Mark", "Replac", "Copy", "Cut", "Search", "Delete", "Line", "Quit"])

    # ---- commands
    def save(self, path=None):
        """Save, under another name if path is given. True if it worked.

        Asks first if that would overwrite something that the user has not seen: changes by another
        program since the file was read, or another file with the new name. No is the button chosen at
        first there. Errors are shown here, and the text stays in the editor.
        """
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
            # Exactly the reverse of reading in __init__.
            text = ("\r\n" if self.crlf else "\n").join(self.lines)
            write_file(path, text.encode("utf-8", "surrogateescape"))
            self.path, self.mtime = path, os.stat(path).st_mtime_ns
            self.saved, self.changed = len(self.undo), True
            return True
        except OSError as e:
            error(T("Saving failed: {0}").format(e.strerror or e))
            return False

    def find(self, again=False):
        """Search from the cursor, and select what is found.

        again: use the previous pattern, if there is one; otherwise ask. A selection within one line is
        the suggestion for the text to search for.
        """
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
        """Make self.pat from the values of a search dialog. False, after a message, if it is invalid.

        v has "q" (what to search), "re" (it is a regular expression) and "case" (capitals matter).
        """
        try:
            self.pat = re.compile(v["q"] if v["re"] else re.escape(v["q"]), 0 if v["case"] else re.I)
            return True
        except re.error as e:
            error(T("Invalid expression: {0}").format(e))
            return False

    def next_match(self, y, x, wrap=True):
        """Go to the next match from (y, x), and select it. Returns the match, or None.

        wrap: continue at the start of the file after the end. Each line is searched separately, so
        a match never covers a line break.
        """
        n = len(self.lines)
        # With wrap, n + 1 lines: the first one comes again at the end, for the part before x.
        for i in range(n + 1 if wrap else n - y):
            yy = (y + i) % n
            # Empty matches are skipped, as there would be nothing to select; there can be a real one
            # further on in the line.
            found = self.pat.finditer(self.lines[yy], x if i == 0 else 0)
            m = next((m for m in found if m.end() > m.start()), None)
            if m:
                self.mark, self.y, self.x = (yy, m.start()), yy, m.end()
                self.goal = self.col()
                # If the match is above the screen, below it or in its last two rows, scroll so that it
                # comes at a third of the height.
                if not self.top <= yy < self.top + self.h - 2:
                    self.top = max(0, yy - self.h // 3)
                return m
        return None

    def replace_dialog(self):
        """Replace, after a dialog: one by one with a question, or everything at once.

        Asking starts at the cursor and goes to the end of the file. Without asking, the whole file is
        done. In a regular expression, a backslash and 1 in the replacement stand for the first group.
        """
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
        # expand() and subn() give backslashes a meaning; in ordinary text they must stay as they are.
        rep = v["r"] if v["re"] else v["r"].replace("\\", "\\\\")
        n = 0
        try:
            if v["ask"]:
                # One by one. next_match() leaves the cursor behind the match, so after "No" the
                # search simply goes on from there.
                self.mark, found = None, False
                while m := self.next_match(self.y, self.x, False):
                    found = True
                    ui.redraw()  # show the match before the question comes over it
                    a = ask(
                        T("Replace"),
                        T("Replace with “{0}”?").format(m.expand(rep)),
                        (T("Yes"), T("No"), T("All"), T("Stop")),
                    )
                    # The answers: 0 yes, 1 no, 2 all, 3 stop, None Esc.
                    if a in (None, 3):
                        break
                    if a == 1:
                        continue
                    # "All": from this match on without questions, by the code below.
                    if a == 2:
                        self.x, self.mark, v["ask"] = m.start(), None, False
                        break
                    new = m.expand(rep)
                    l = self.lines[self.y]
                    # The replacement can contain line breaks. The cursor comes behind it, where the
                    # search goes on.
                    head = (l[: m.start()] + new).split("\n")
                    cy, cx = self.y + len(head) - 1, len(head[-1])
                    head[-1] += l[m.end() :]
                    self.replace(self.y, self.y + 1, head, cy, cx)
                    n += 1
                # Finished without "All": there is nothing more to do.
                if v["ask"]:
                    return None if found else error(T("Not found."), T("Replace"))
                y0, x0 = self.y, self.x
            else:
                y0, x0 = 0, 0
            # Everything from (y0, x0) in one step, so that a single undo takes it all back. n counts the
            # replacements, k those in one line.
            l = self.lines[y0]
            head, k = self.pat.subn(rep, l[x0:])
            new, n = [l[:x0] + head], n + k
            for l in self.lines[y0 + 1 :]:
                l, k = self.pat.subn(rep, l)
                n += k
                new.append(l)
        except (re.error, IndexError) as e:
            return error(T("Invalid replacement: {0}").format(e))
        if not n:
            return error(T("Not found."), T("Replace"))
        # A replacement can contain line breaks: join and split again, so that they become real lines.
        self.replace(y0, len(self.lines), "\n".join(new).split("\n"), y0, 0)
        ask(T("Replace"), T("{0} replaced.").format(n), ("OK",))

    def move(self, k):
        """Move the cursor by the name of a key. False if it is not a key for moving."""
        y, x, n = self.y, self.x, len(self.lines)
        if k in ("up", "down", "pgup", "pgdn"):
            # Up and down go back to the goal column. A page also scrolls the window, so that the cursor
            # stays at about the same height on the screen.
            d = {"up": -1, "down": 1, "pgup": -self.h, "pgdn": self.h}[k]
            self.y = max(0, min(n - 1, y + d))
            if k.startswith("pg"):
                self.top = max(0, min(n - 1, self.top + d))
            self.x = self.at_col(self.y, self.goal)
            return True
        if k == "left":
            # At the start or the end of a line it goes on to the line before or after it.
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
            # To the start of the word before the cursor: skip spaces, then remove one group from the end,
            # either letters and digits (\w+) or other signs ([^\w\s]+).
            l = self.lines[y][:x].rstrip()
            self.x = len(re.sub(r"(\w+|[^\w\s]+)$", "", l))
            if not x and y:
                self.y, self.x = y - 1, len(self.lines[y - 1])
        elif k == "c-right":
            # Past the group at the cursor and the spaces after it. The empty alternative at the end lets
            # the expression also match on spaces and at the end of the line.
            m = re.compile(r"(\w+|[^\w\s]+|)\s*").match(self.lines[y], x)
            self.x = m.end()
            if x == len(self.lines[y]) and y < n - 1:
                self.y, self.x = y + 1, 0
        elif k == "home":
            # Home goes to the first character that is not a space, and from there to the real start.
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
        self.goal = self.col()  # for every movement except up and down, also by a page
        return True

    def click(self, k):
        """Position in the text, as (line, index), of a mouse event on the text."""
        y = max(0, min(len(self.lines) - 1, self.top + k.y - 1))
        # The first row of the screen is the title bar, and on the left are the line numbers.
        return y, self.at_col(y, max(0, k.x - self.gut + self.left))

    def key(self, k):
        """One key: movement, editing or a function. True closes the editor, None goes on."""
        if k is None or k == "resize":
            return None
        if isinstance(k, Paste):
            self.insert(k.text)
            return None
        if isinstance(k, Mouse):
            # The wheel scrolls the window, and the cursor only comes along when it would leave the screen.
            if k.kind in ("wheelup", "wheeldown"):
                d = -3 if k.kind == "wheelup" else 3
                self.top = max(0, min(len(self.lines) - 1, self.top + d))
                self.y = max(self.top, min(self.y, self.top + self.h - 1, len(self.lines) - 1))
                self.x = min(self.x, len(self.lines[self.y]))
            elif k.kind == "down" and k.y == ui.h - 1:
                return self.key(fkey_at(k.x))  # the function key bar
            elif k.kind == "down" and k.y:
                # A press sets the cursor and the mark at the same place, which is an empty selection.
                # Dragging then only moves the cursor, so the text in between becomes selected.
                self.y, self.x = self.click(k)
                self.mark, self.sticky = (self.y, self.x), False
                self.goal = self.col()
            elif k.kind == "drag" and k.y:
                self.y, self.x = self.click(k)
            return None
        # Shift with a key for moving selects. base is the key without Shift.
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
            # The first move with Shift starts a selection; a move without it ends one, unless F3 is on.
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
            # A new line starts with the same spaces and tabs as this one.
            ind = re.match(r"[ \t]*", l[: self.x])[0]
            self.insert("\n" + ind)
        elif k == "tab":
            # With several lines selected Tab indents them, otherwise it is ordinary input.
            s = self.sel()
            if s and s[0][0] != s[1][0]:
                self.indent(s, True)
            else:
                self.insert(self.tab)
        elif k == "btab":
            # Shift+Tab without a selection is for the current line.
            self.indent(self.sel() or ((self.y, 0), (self.y, 1)), False)
        elif k == "bs":
            # Backspace and Delete remove the selection if there is one. At the start or the end of a line
            # they join two lines.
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
            # Delete the word before the cursor: select it by moving, and delete that.
            self.mark = (self.y, self.x)
            self.move("c-left")
            self.delete_sel()
        elif k == "c-y":  # delete line, as in Norton
            if self.y < len(self.lines) - 1:
                self.replace(self.y, self.y + 1, [], self.y, 0)
            else:
                # The last line can only be emptied, as there must always be one line.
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
            # A name without a folder goes in the folder of the current file; join() ignores that
            # folder when the new name is a full path.
            if p and self.save(os.path.join(os.path.dirname(self.path), os.path.expanduser(p))):
                self.title = self.path
        elif k == "f3":
            # F3 starts selecting without Shift, and stops it again; the selection stays.
            if self.sticky:
                self.sticky = False
            else:
                self.mark, self.sticky = (self.y, self.x), True
        elif k == "f4":
            self.replace_dialog()
        elif k in ("f5", "f6"):
            # F5 copies the selection and F6 cuts it. Without a selection they explain how to make one.
            error(
                T("Select with F3 or Shift+arrows, then use Ctrl+C, Ctrl+X and Ctrl+V."), T("Block")
            ) if not self.sel() else (clip_set(self.sel_text()), self.delete_sel() if k == "f6" else None)
        elif k in ("f7", "c-f"):
            self.find()
        elif k in ("s-f7", "c-n"):
            self.find(True)
        elif k == "f8":
            # Without a selection F8 deletes the line.
            if not self.delete_sel():
                self.key("c-y")
        elif k in ("f9", "c-g"):
            s = prompt(T("Go to line"), T("Line number (1-{0}):").format(len(self.lines)))
            if s and s.isdigit():
                # The line goes in the middle of the screen.
                self.y, self.x, self.mark = max(0, min(len(self.lines), int(s)) - 1), 0, None
                self.top, self.goal = max(0, self.y - self.h // 2), 0
        elif k == "f1":
            # Imported here because help uses the viewer, which this module also needs.
            from .help import show

            show("editor")
        elif k in ("esc", "f10", "c-q"):
            # The first Esc only ends the selection. A click leaves an empty one, which nobody sees.
            if k == "esc" and (self.sel() or self.sticky):
                self.mark, self.sticky = None, False
                return None
            if self.dirty:
                # Stay in the editor after Esc or Back, and also when saving failed, so nothing is lost.
                a = ask("Editor", T("The file has changed. Save it?"), (T("Save"), T("Don't save"), T("Back")))
                if a in (None, 2) or (a == 0 and not self.save()):
                    return None
            return True
        return None

    def indent(self, s, add):
        """Indent the selected lines (add is True), or take one level away.

        s is a selection as sel() returns it. The lines remain selected, so the key can be repeated.
        """
        # From line a up to but not including b. A selection that ends at the start of a line does not
        # include that line, unless it is the only one.
        a, b = s[0][0], s[1][0] + (1 if s[1][1] or s[0][0] == s[1][0] else 0)
        t = self.tab
        # Adding: a tab before every line that is not empty. Taking away: one tab if the line starts with
        # it; or all spaces if there are fewer than one level; otherwise the line stays as it is.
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
        """Show the editor until it is closed. True if anything was saved."""
        ui.layers.append(self)
        try:
            while True:
                ui.redraw()
                if self.key(ui.getkey()):
                    return self.changed
        finally:
            ui.layers.remove(self)
