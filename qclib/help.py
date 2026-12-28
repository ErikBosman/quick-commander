"""Help texts (F1), for the main screen, the viewer and the editor.

Each page is (title, rows). A row is (keys, description), or a plain string for a heading.
Without keys the description is a remark that starts at the left. They are data and not
one long text, so that the columns can be lined up in any language: translations differ in
length. The names of keys are not translated.

The same tables, without the remarks, are in docs/manual.md and its translations in
docs/fr, docs/de and docs/nl; a test checks that they are equal. So after a change here, change those too.
"""

from .i18n import T
from .term import swidth

MAIN = (
    "QUICKCOMMANDER",
    [
        "Function keys",
        ("F1", "Help"),
        ("F2", "User menu"),
        ("F3", "View; on a folder: its size"),
        ("Shift+F3", "View as hex"),
        ("F4", "Edit"),
        ("Shift+F4", "New file"),
        ("F5", "Copy"),
        ("Shift+F5", "Copy within this folder"),
        ("F6", "Move or rename"),
        ("Shift+F6", "Rename"),
        ("F7", "New folder"),
        ("F8", "Move to trash"),
        ("Shift+F8", "Delete permanently"),
        ("F9", "Menu bar"),
        ("Shift+F9", "Start screensaver now"),
        ("F10", "Quit"),
        ("Alt+F1/F2, Shift+F1/F2", "Disks, left or right panel"),
        ("Alt+F5/F6", "Pack / unpack"),
        ("Alt+F7", "Find files"),
        ("Alt+F8, Ctrl+F", "Visited folders"),
        ("Alt+F9", "Command history"),
        ("Alt+F10", "Folder tree"),
        ("Ctrl+F1/F2", "Hide a panel"),
        ("Ctrl+F3..F7", "Sort by name, extension, time, size, none"),
        ("Ctrl+F8", "Git: changes, commit, history"),
        ("", "Is your desktop catching a key? Press Esc and then a digit (Esc 1 = F1,"),
        ("", "Esc 0 = F10), or use Ctrl+K: it finds every function."),
        "Panels",
        ("Tab", "Other panel; completes text on the command line"),
        ("Enter", "Open folder, archive, disk image or file"),
        ("Ctrl+PgUp/PgDn", "Folder up / open"),
        ("Alt+a..z, Ctrl+S", "Quick search by name"),
        ("Alt+←/→", "Previous / next folder"),
        ("Ctrl+T/W", "Open / close tab"),
        ("Alt+PgUp/PgDn", "Switch tabs"),
        ("Ctrl+Q/L", "Quick view / info in the other panel"),
        ("Ctrl+U", "Swap panels"),
        ("Ctrl+E", "Same folder in other panel"),
        ("Ctrl+P", "Hide the other panel"),
        ("Ctrl+D", "Favourite folders"),
        ("Alt+.", "Hidden files on/off"),
        ("Ctrl+R", "Refresh"),
        "Selecting",
        ("Insert", "Select and move down"),
        ("Space", "Select; also shows the size of a folder"),
        ("+ - *", "Select, deselect or invert a group"),
        ("", "Right mouse button and Ctrl+click select too"),
        "Files",
        ("Ctrl+A", "Attributes: mode, owner, time"),
        ("Ctrl+N", "Rename several files"),
        ("Ctrl+Z", "Undo deleting, moving or renaming"),
        ("Alt+Del", "Trash: look, restore or empty"),
        ("Ctrl+B", "Background tasks"),
        ("Ctrl+X", "Root mode on/off"),
        ("Ctrl+V", "System, network, services"),
        ("M + ! ·", "Git: modified, new, conflict, ignored"),
        "Command line",
        ("? word", "Search examples of terminal commands"),
        ("cd word", "Jump to a visited folder with this word"),
        ("Ctrl+↑/↓", "Previous / next command"),
        ("Alt+Enter, Ctrl+J", "Insert file name"),
        ("Ctrl+O", "Show output of commands"),
        ("Ctrl+G", "Shell in this folder"),
        ("Ctrl+Y", "Clear the line"),
    ],
)
VIEWER = (
    "VIEWER",
    [
        "Function keys",
        ("↑ ↓ PgUp PgDn Home End", "Scroll"),
        ("F2", "Wrap lines on/off; when off, ← and → scroll"),
        ("F4", "Hex / text"),
        ("F5", "Go to a line, offset (0x100) or percentage (50%)"),
        ("F6", "Edit"),
        ("F7", "Search: text, hex or regex"),
        ("n / N", "Next / previous match"),
        ("F8", "Text encoding"),
        ("F9", "C64 BASIC listing of a PRG on/off"),
        ("+ / -", "Next / previous file in the folder"),
        ("F3, F10, Esc, q", "Close"),
    ],
)
EDITOR = (
    "EDITOR",
    [
        "Function keys",
        ("F2, Ctrl+S", "Save"),
        ("Shift+F2", "Save as"),
        ("Shift+←↑↓→", "Select"),
        ("F3", "Marking on/off"),
        ("Ctrl+A", "Select all"),
        ("Ctrl+C/X/V", "Copy, cut, paste through the system clipboard"),
        ("Ctrl+Z/R", "Undo / redo"),
        ("F7, Ctrl+F", "Search"),
        ("Shift+F7", "Find next"),
        ("F4", "Find and replace"),
        ("F8", "Delete selection or line"),
        ("Ctrl+Y", "Delete line"),
        ("Tab, Shift+Tab", "Indent; also works on selected lines"),
        ("F9, Ctrl+G", "Go to line"),
        ("F10, Esc", "Close"),
    ],
)


def build(page):
    """Turn a page into text, in the language in use.

    The width is measured with swidth(), in columns on the screen, because len() counts
    wrong for wide characters.
    """
    title, rows = page
    out = [f"{T(title)} — {T('KEYS')}"]
    w = max(swidth(r[0]) for r in rows if isinstance(r, tuple))
    for r in rows:
        if isinstance(r, str):
            out += ["", T(r)]
        else:
            out.append("  " + (r[0] + " " * (w - swidth(r[0])) + "  " if r[0] else "") + T(r[1]))
    return "\n".join(out) + "\n"


def show(what="main"):
    """Show a help page in the viewer. what: "main", "viewer" or "editor".

    The viewer brings scrolling and searching for free. It is imported here and not at the
    top, because the viewer itself imports this module for its own F1.
    """
    from .viewer import Viewer

    text = build({"main": MAIN, "viewer": VIEWER, "editor": EDITOR}[what])
    Viewer(T("Help"), data=text.encode(), start_hex=False).run()
