"""The main screen: two panels, a command line, the menus and the keys.

App holds the state and turns each key into an action. The work itself is done in the
other modules; most methods here ask what the user wants and then start it.

How it runs: main() reads the arguments and makes an App; App.run() is a loop that draws the
screen, waits for a key, and calls App.key(). That looks up the key in the key map, or passes it
to the panel or the command line. A menu item, a key and Ctrl+K all lead to the same methods.

Main ideas:

  Panels       self.p holds the left and right panel.Panel, self.a is the number of the active one.
               Methods often start with c = self.cur (active) and o = self.other.
  Main thread  everything here runs in it, dialogs included; only dirsize() hands work to another
               thread, with widgets.busy(). Copying, moving and deleting are jobs with a thread of
               their own (ops.py); tick() looks regularly at what they need.
  Errors       a method that can't do its work raises OSError with a text for the user. run() shows
               it in a dialog. That way hardly any method needs its own error handling.
  File system  a panel can show an archive, another computer, or the disk as root. Methods that need
               real files check that with need_local(), or fetch a copy with vfs.materialize().
  Screen       programs need the normal terminal; suspend() gives it back for as long as they run.
  Root         QC itself runs as the normal user. If something isn't allowed, it can offer to go on
               as root; only the separate commands of vfs.SudoFS then run through sudo.

What is remembered between sessions goes to ~/.config/qc/state.json. The user menu ("menu") and the
file associations ("assoc") are separate text files there, because the user edits those by hand.
"""

import json
import os
import posixpath
import re
import shlex
import shutil
import signal
import subprocess
import sys
import termios
import time
import tty

from . import (
    __version__,
    autostart,
    commands,
    drives,
    git,
    gitview,
    i18n,
    monitor,
    ops,
    saver,
    tools,
    trashbin,
    undo,
    vfs,
)
from .defaults import ASSOC_DEFAULT, MENU_DEFAULT, SHELL_INIT, USAGE
from .editor import Editor, write_file
from .help import show as show_help
from .i18n import LANGUAGES, T
from .panel import MODES, OPT, SORTS, DirTree, Panel, Tab, match, start_folder
from .term import THEMES, Mouse, Paste, clean, fit, fit_mid, human, swidth, ui
from .vfs import LOCAL
from .viewer import Viewer, fkey_at, fkeys
from .visits import Visits
from .widgets import HISTORY, Edit, MenuBar, ListBox, ask, busy, choose, error, form, message, modal, prompt, remember

# Folder for settings. XDG_CONFIG_HOME is the standard variable on Linux for settings in another
# place; "or" instead of a default for get(), so that an empty value counts as not set.
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "qc")


class App:
    """State of the whole program: both panels, the command line and the settings.

    There is one App. It is also the lowest layer of the screen: ui.layers holds it below all dialogs
    and calls its draw().
    """

    # Settings with their default values. The type of each value matters too: on reading, a stored
    # value of another type is refused, see __init__().
    CFG = {
        # Language code, see i18n.LANGUAGES.
        "lang": "en",
        # Name of the colours, a key of term.THEMES.
        "theme": "norton",
        # Which screensaver ("off" for none), and after how many minutes without a key (0 = never).
        "saver": "stars",
        "saver_min": 5,
        # Wait for a key after a command, so that its output can be read.
        "pause": True,
        # F8 uses the trash; without it F8 deletes for good.
        "trash": True,
        # Copy jobs wait for each other instead of running at the same time, see ops.queue.
        "queue": True,
        # Always show the menu bar at the top, with the clock and the running job.
        "menubar": True,
        # F4 starts $VISUAL or $EDITOR instead of the built-in editor.
        "ext_editor": False,
        # Ask before quitting, also when no job is running.
        "confirm_exit": False,
        # Show dot files, and put folders before files. While running these two live in panel.OPT.
        "hidden": False,
        "dirsfirst": True,
    }

    def __init__(self, paths=()):
        """Read the state of the previous session and make both panels.

        paths are the folders from the command line, at most two: the left and the right panel. Without
        them the left panel opens in the current folder and the right one where it was the last time.
        Nothing is drawn here and no folder is read; run() does that.

        state.json may be missing, damaged or from another version, and that must never stop the program
        from starting. So whatever can't be used is skipped and the default stays. The parts are read one
        by one, in the order cfg, hot, visits, history; after a damaged part the ones behind it are skipped too.
        """
        # cfg: the settings. hot: favourite folders (Ctrl+D). visits: visited folders with a score.
        self.cfg, self.hot, self.visits = dict(self.CFG), [], Visits()
        self.root, self.root_seen = None, 0  # the panels' view as root, and when sudo last agreed
        # st: the contents of state.json, see save() for its layout.
        st = {}
        try:
            with open(os.path.join(CONF, "state.json")) as f:
                st = json.load(f)
            # Only take values of the same type as the default. A text where a number belongs would
            # otherwise only cause trouble much later.
            self.cfg.update({k: v for k, v in st.get("cfg", {}).items() if type(v) is type(self.CFG.get(k))})
            self.hot = [str(p) for p in st.get("hot", [])]
            self.visits = Visits(st.get("visits"))
            HISTORY.update({k: list(map(str, v)) for k, v in st.get("history", {}).items()})
        # OSError: no file yet. ValueError: not JSON. The others: JSON, but with another layout.
        except (OSError, ValueError, AttributeError, TypeError, IndexError, KeyError):
            pass
        i18n.use(self.cfg["lang"])
        OPT["hidden"], OPT["dirsfirst"] = self.cfg["hidden"], self.cfg["dirsfirst"]
        self.p = []
        cwd = start_folder()
        # The tabs of both panels. If one is damaged, those before it are still used.
        for i in (0, 1):
            tabs, active = [], 0
            try:
                s = st["panels"][i]
                for t in s["tabs"]:
                    tab = Tab(LOCAL, str(t["path"]))
                    # An unknown sort order or view would fail on drawing, so check them here.
                    tab.sort = t["sort"] if t["sort"] in dict(SORTS) else "name"
                    tab.mode = t["mode"] if t["mode"] in dict(MODES) else "full"
                    tab.rev = bool(t["rev"])
                    tabs.append(tab)
                # Never more than the last tab; max(0, ...) below deals with a negative number.
                active = min(int(s["active"]), len(tabs) - 1)
            except (KeyError, IndexError, TypeError, ValueError):
                pass
            self.p.append(Panel(tabs or [Tab(LOCAL, cwd)], max(0, active)))
        # Number of the active panel: 0 is left, 1 is right.
        self.a = 0
        # Start where the user is now, like any other program. This replaces the folder of the active
        # tab; its other tabs stay as they were.
        self.p[0].path = os.path.abspath(paths[0]) if paths else cwd
        if len(paths) > 1:
            self.p[1].path = os.path.abspath(paths[1])
        # The program starts in the left panel, so that one has to be a list with a cursor.
        if not self.p[0].is_list:
            self.p[0].mode = "full"
        # cmd: the command line. hist_i: place in its history; -1 = not in it, 0 = the latest command.
        self.cmd, self.hist_i = Edit(), -1
        # Number of the panel that is hidden, so that the other has the whole width; None = both visible.
        self.hide = None
        # When Esc was pressed last, for "Esc and then a digit"; see key().
        self.esc = 0
        # Where the menu was the last time, (menu, item), to open it there again.
        self.menu_pos = (1, 0)
        # ((file system, folder), git branch or None) for the command line, so that it isn't looked up on
        # every drawing. The file system is part of it, because the same path as root, on another computer or
        # in an archive is another folder. "" is no such pair, so it means: look it up again.
        self.branch = ("", None)
        # True ends the loop in run().
        self.quit = False
        # Only the name: ui.start() makes the colours, because that needs curses to be running.
        ui.theme = self.cfg["theme"]
        ops.queue = self.cfg["queue"]
        self.keys = self.keymap()

    # ---- basics
    @property
    def cur(self):
        """The active panel: the one with the cursor."""
        return self.p[self.a]

    @property
    def other(self):
        """The other panel; for copying and moving that is the destination."""
        return self.p[1 - self.a]

    def save(self):
        """Write settings, history and open tabs to state.json.

        Called on quitting and after changing a setting. The cursor, the selection, the filter and the
        history of a tab are not kept. A failure is ignored: with a full disk or a read-only home folder the program
        must still be able to quit normally.
        """
        # These are changed elsewhere while the program runs, so copy them back first.
        self.cfg.update(theme=ui.theme, **OPT)
        st = {
            "cfg": self.cfg,
            "hot": self.hot,
            "history": HISTORY,
            "visits": self.visits.d,
            "panels": [
                {
                    "active": p.t,
                    "tabs": [
                        {"path": self.local_path(t), "sort": t.sort, "mode": t.mode, "rev": t.rev} for t in p.tabs
                    ],
                }
                for p in self.p
            ],
        }
        try:
            os.makedirs(CONF, exist_ok=True)
            # write_file() writes a new file and then puts it in place, so a crash can't leave half a file.
            write_file(os.path.join(CONF, "state.json"), json.dumps(st, indent=1).encode())
        except OSError:
            pass

    @staticmethod
    def local_path(t):
        """The nearest real folder of tab t: for an archive, the folder that holds it.

        An archive and another computer know through fs.parent where they were opened. Following that
        leads to the ordinary disk, also for an archive in an archive. For root the path is already one on
        this disk. Search results have the folder that was searched: their names are relative to it.
        """
        fs, path = t.fs, t.path
        # type() and not isinstance(): vfs.Results is a subclass of the local file system.
        while type(fs) is not type(LOCAL) and not isinstance(fs, vfs.SudoFS) and fs.parent:
            if isinstance(fs, vfs.Results):
                return fs.root
            fs, path = fs.parent[:2]
        return path

    def cwd(self):
        """Where to start programs. A folder only root may enter doesn't work for that.

        X_OK is the right to enter a folder. "/" is the fallback, which every user may enter.
        """
        path = self.local_path(self.cur.tabs[self.cur.t])
        return path if os.access(path, os.X_OK) else "/"

    def reload(self, focus=None):
        """Read both panels again, after something may have changed.

        focus is the name to put the cursor on in the active panel. The git branch is forgotten too: a
        command may have switched to another one.
        """
        self.branch = ("", None)
        self.p[self.a].load(focus)
        self.p[1 - self.a].load()

    def cd(self, path, fs=None, focus=None, panel=None):
        """Go to a folder; offers root when it may not be opened.

        path   folder to go to
        fs     its file system; None = the one of the panel
        focus  name to put the cursor on
        panel  the Panel that has to go there; None = the active one

        If the folder can't be opened, a dialog says why and the panel stays where it was. A panel with
        another view (tree, info, quick view) becomes a list again, because that shows the new folder.
        Raises OSError only if the user chose root and sudo refused.
        """
        p = panel or self.cur
        # Only for a folder that exists but may not be read or entered.
        if (
            (fs or p.fs) is LOCAL
            and os.path.isdir(path)
            and not os.access(path, os.R_OK | os.X_OK)
            and self.offer_root(p, True)
        ):
            fs = self.root
        try:
            p.cd(path, fs, focus)
            # Only ordinary folders: the list of visited folders holds paths on this disk and nothing else.
            if p.fs is LOCAL:
                self.visits.add(p.path)
            if not p.is_list:
                p.mode = "full"
        except OSError as e:
            error(f"{path}\n\n{e.strerror or e}", T("Cannot open folder"))

    # ---- root
    def become_root(self, p):
        """Show the panel's folder as root. sudo asks for the password on the normal screen.

        p is a Panel with the ordinary disk. The path stays the same, only the file system changes. Both
        panels share one SudoFS. Raises OSError if sudo refuses; the panel then stays as it was.
        """
        fs = self.root or vfs.SudoFS()
        # Only leave the QC screen if sudo really has to ask for the password.
        if not fs.alive():
            self.suspend(fs.connect)
        self.root, self.root_seen = fs, time.monotonic()
        p.fs = fs
        p.load()

    @staticmethod
    def warn_root(reason=""):
        """Say what root can do before switching. True = go on.

        reason is a text to put in front. "No" is the default (focus=1), so Enter by reflex is harmless.
        ask() returns the number of the button, so 0 is "Yes"; Esc gives None and that also means no.
        """
        text = T(
            "As root you can change or delete anything on this computer, even what the system needs. "
            "Deleting skips the trash and is permanent."
        )
        return ask(T("Root mode"), f"{reason}{text}\n\n{T('Continue as root (sudo)?')}", danger=True, focus=1) == 0

    def leave_root(self, p):
        """Show the panel's folder as the normal user again."""
        p.fs = LOCAL
        p.load()

    def toggle_root(self):
        """Ctrl+X: switch the active panel to root or back.

        Only for the ordinary disk: sudo gives no rights on another computer or in an archive.
        """
        c = self.cur
        if c.fs is self.root:
            self.leave_root(c)
        elif c.fs is LOCAL:
            if self.warn_root():
                self.become_root(c)
        else:
            error(T("This only works in ordinary, local folders."))

    def offer_root(self, p, blocked=None):
        """If the user may not write in the panel's folder, ask to go on as root. True = now root.

        p        the Panel it is about
        blocked  True if the caller already knows that the action isn't allowed, False if it is allowed;
                 None = find out here whether the user may write in the folder

        False means: go on as the normal user. That is so if nothing is blocked, if the panel doesn't show
        the ordinary disk, if QC already runs as root, if there is no sudo, or if the user says no. In that
        last case the action itself then fails with the normal message.
        """
        if blocked is None:
            # To add, rename or remove a name one needs write and enter rights (W and X) on the folder itself;
            # the rights of the file don't matter for that.
            blocked = not os.access(p.path, os.W_OK | os.X_OK)
        if p.fs is not LOCAL or not blocked or os.geteuid() == 0 or not shutil.which(vfs.SudoFS.SUDO):
            return False
        if not self.warn_root(T("A normal user is not allowed to do this here.") + "\n\n"):
            return False
        self.become_root(p)
        return True

    def keep_root(self):
        """sudo forgets the password after a few minutes. Extend that while root is in use.

        run() calls this before each key once root has been used. SudoFS.alive() extends the time as a side
        effect. Not more often than once a minute, because it starts a program. If the password has
        expired, sudo asks for it again; if that fails, the panels go back to the normal user and the
        OSError goes on to run(), which shows it. The key is then not carried out, so nothing happens
        unexpectedly with other rights.
        """
        if time.monotonic() - self.root_seen < 60 or not any(p.fs is self.root for p in self.p):
            return
        try:
            if not self.root.alive():
                self.suspend(self.root.connect)
        except OSError:
            for p in self.p:
                if p.fs is self.root:
                    self.leave_root(p)
            raise
        # Also after a failure, so that the question doesn't come back at every key.
        finally:
            self.root_seen = time.monotonic()

    def need_local(self, *panels):
        """True if the panels (default: the active one) show the local disk; otherwise shows an error.

        For actions that work directly on files, or start programs that do. Search results count as local.
        """
        if all(p.fs.local for p in panels or (self.cur,)):
            return True
        error(T("This only works in ordinary, local folders."))
        return False

    # ---- drawing
    def draw(self):
        """Panels, menu bar with clock and running job, command line and function keys.

        ui.redraw() calls this for every screen, also when a dialog is on top. From top to bottom: menu bar
        (optional), panels, command line, function keys.
        """
        h, w = ui.h, ui.w
        # Smaller than this there is no sensible layout.
        if h < 10 or w < 40:
            ui.put(0, 0, T("Window too small for QC"), "err", w)
            return
        top = 1 if self.cfg["menubar"] else 0
        # ph: height of the panels; the 2 are the command line and the function keys.
        ph, half = h - 2 - top, w // 2
        for i, p in enumerate(self.p):
            if self.hide == i:
                continue
            # Alone on the screen a panel gets the full width. With an odd width the right one gets the
            # column that is left over.
            p.rect = (top, 0, ph, w) if self.hide is not None else (top, i * half, ph, half if i == 0 else w - half)
            p.draw(i == self.a, self.p[1 - i])
        if top:
            MenuBar.draw_bar(self.menus_cache)
            # The first running job with its percentage, " +n" for the others, and then the clock.
            run = [j for j in ops.JOBS if not j.finished]
            t = time.strftime(f" {i18n.date_format()}  %H:%M ")
            if run:
                f = run[0].stats()[0]
                t = f" » {run[0].title} {f * 100:.0f}%{' +' + str(len(run) - 1) if len(run) > 1 else ''} │" + t
            ui.put(0, w - swidth(t), t, "menu")
        ui.put(h - 2, 0, "", "cmd", w)
        c = self.cur
        # Look up the branch only in another folder or file system; reload() empties the memory.
        if self.branch[0] != (c.fs, c.path):
            self.branch = ((c.fs, c.path), git.branch(c.path) if c.fs.local else None)
        x = 0
        # The prompt: folder (at most a third of the width), git branch, "> " and the text itself.
        lab = fit_mid(c.fs.label(c.path), w // 3)
        ui.put(h - 2, 0, lab, "cmd")
        x += swidth(lab)
        if self.branch[1]:
            # min(): a short name isn't padded to 20 positions, a long one is cut off there.
            b = f" ({fit(self.branch[1], min(20, len(self.branch[1]))).strip()})"
            ui.put(h - 2, x, b, "cmd")
            x += swidth(b)
        ui.put(h - 2, x, "> ", "cmd")
        # The terminal's cursor is on the command line, unless a quick search or a dialog has it.
        focus = c.qs is None and ui.layers[-1] is self
        self.cmd.draw(h - 2, x + 2, w - x - 3, "cmd", focus)
        fkeys(["Help", "Menu", "View", "Edit", "Copy", "Move", "MkDir", "Delete", "PullDn", "Quit"])

    # ---- main loop
    def run(self):
        """Main loop: draw, wait for a key, act. An OSError from any action ends up in a dialog here.

        Ends when self.quit is set, or by an exception such as SystemExit from the signal handler in main().
        In all cases the state is saved.
        """
        # Made once and not for every drawing; use_language() makes it again.
        self.menus_cache = self.menus()
        ui.layers.append(self)
        for p in self.p:
            p.load()
        try:
            while not self.quit:
                ui.redraw()
                # Without a key it goes on after a second, for the clock and for changes on disk. With a running
                # job more often, so that its percentage moves and its questions come up soon.
                k = ui.getkey(0.3 if any(not j.finished for j in ops.JOBS) else 1)
                try:
                    self.tick()
                    if k is not None:
                        if self.root:
                            self.keep_root()
                        self.key(k)
                except OSError as e:
                    # Errors from the system have strerror and perhaps a filename; those of QC only have a text.
                    error(e.strerror and f"{e.strerror}: {e.filename or ''}" or e)
        finally:
            self.save()

    def tick(self):
        """Everything that has to happen without a key: jobs, changes on disk, the screensaver.

        run() calls this each time it has waited for a key: before that key is carried out, and also when
        none came, so at least once a second. While a dialog, the viewer or the editor is open it isn't
        called. Jobs may not touch the screen from their own thread; they leave a question in j.question and
        wait, and here it is asked and answered.
        """
        # A copy of the list, because items are removed on the way.
        for j in list(ops.JOBS):
            if j.question:
                ops.serve(j)
            if j.finished:
                ops.JOBS.remove(j)
                self.job_done(j)
        # Has another program added or removed something in the folder? See Panel._stamp().
        for p in self.p:
            if p.stamp is not None and p.stamp != p._stamp():
                p.load()
        # last_key is from time.monotonic(), which doesn't jump when the clock is set.
        m = self.cfg["saver_min"]
        if m > 0 and self.cfg["saver"] != "off" and time.monotonic() - ui.last_key > m * 60:
            saver.run(self.cfg["saver"])

    def job_done(self, j):
        """Show the result of job j that has finished: read the panels again, and report an error.

        If the copy was checked against the source, the number of files that were right is shown.
        Otherwise success needs no message.
        """
        self.reload()
        if j.error:
            error(j.error, j.title)
        elif j.checked:
            message(j.title, T("Checked and identical to the source: {0}").format(j.checked))

    def start(self, job):
        """Start a job, and finish it here if it is already done when ops.start() returns.

        ops.start() shows the progress window, and returns when the job is done or was put in the
        background. In that last case tick() deals with it later.
        """
        ops.start(job)
        if job.finished:
            if job in ops.JOBS:
                ops.JOBS.remove(job)
            # Only clear the selection if everything went well. Otherwise it still shows what was to be done,
            # so that the user can try again.
            if not job.cancel and not job.error and not job.skipped:
                self.cur.sel = set()
            self.job_done(job)

    def key(self, k):
        """Decide who gets a key: quick search, tree, quick view, panel, key map, or else the command line.

        k is the name of a key such as "a", "f5" or "c-left" (see term.py), a Mouse, a Paste or "resize".
        The order is important. The first that can use the key gets it, and some keys mean something else
        when there is text on the command line: then left, right, Home, End and space work on that text.
        """
        c = self.cur
        if isinstance(k, Mouse):
            return self.mouse(k)
        # Pasted text always goes to the command line, so that it can never act as a series of keys.
        if isinstance(k, Paste):
            self.cmd.handle(k)
            return
        # The window has another size; drawing again is enough, and run() does that.
        if k == "resize":
            return
        # Quick search is on. A letter only counts if there is a name that fits.
        if c.qs is not None:
            if len(k) == 1:
                if c.search(c.qs + k):
                    c.qs += k
                return
            if k == "bs":
                c.qs = c.qs[:-1]
                return
            if k in ("down", "c-s"):
                c.search(c.qs, 1)
                return
            if k == "up":
                c.search(c.qs, -1)
                return
            # Any other key ends the search and then does its normal work, so Enter opens the file found.
            c.qs = None
            if k == "esc":
                return
        # Esc followed within 1.5 seconds by a digit is a function key, for terminals and keyboards that
        # don't pass on F1 to F10; Esc and then Tab or Enter is the same as with Alt. self.esc goes back
        # to 0, so it counts for one key only.
        esc, self.esc = time.monotonic() - self.esc < 1.5, 0
        if esc and k.isdigit() and len(k) == 1:
            k = "f10" if k == "0" else "f" + k
        elif esc and k in ("tab", "enter"):
            k = "a-" + k
        # Esc itself clears the command line, and may be the start of such a combination.
        if k == "esc":
            self.esc = time.monotonic()
            self.cmd.set("")
            return
        empty = not self.cmd.text
        # In the tree view Enter opens the folder in the other panel, which shows its files.
        if c.mode == "tree" and empty and c.tree:
            if k == "enter":
                self.cd(c.tree.path, LOCAL, panel=self.other)
                return
            if c.tree.key(k):
                return
        # The keys for scrolling go to the file in quick view.
        if (
            c.mode == "quick"
            and empty
            and c.quick
            and isinstance(c.quick[1], Viewer)
            and k in ("up", "down", "pgup", "pgdn", "home", "end", "left", "right")
        ):
            c.quick[1].key(k)
            return
        if c.is_list:
            # These move in the text of the command line. Without text, left and right are of use to the
            # panel in brief view only; Home and End then work in every list.
            if k in ("left", "right") and not (empty and c.mode == "brief"):
                pass
            elif k in ("home", "end") and not empty:
                pass
            elif c.move(k):
                return
            # On an empty command line these select. In a command they are ordinary characters.
            if empty:
                if k == " ":
                    return self.space()
                if k in ("+", "-", "*"):
                    return self.group(k)
            # Alt with a letter that has no other function starts quick search with that letter. The second
            # call gives it to the search that is now on.
            if k.startswith("a-") and len(k) == 3 and k not in self.keys:
                c.qs = ""
                return self.key(k[2])
        # With text, Tab completes a name; complete() returns False if there is no word before the cursor or
        # the panel isn't local, and then Tab goes to the other panel after all.
        if k == "tab" and not empty and self.complete():
            return
        f = self.keys.get(k)
        if f:
            return f()
        if k == "enter":
            if empty:
                if c.is_list and c.entry:
                    self.enter()
            else:
                self.execute()
            return
        # Everything else is typing.
        self.cmd.handle(k)

    def mouse(self, k):
        """Handle mouse event k: function keys, menu bar, tree, column titles and files.

        One click puts the cursor somewhere and makes that panel active; a double click opens. The right
        button and Ctrl+click select. The wheel moves the cursor in the panel under the mouse, which
        doesn't have to be the active one; in quick view it scrolls the text.
        """
        # The bottom line shows the function keys; a click there is the same as the key itself.
        if k.kind == "down" and k.y == ui.h - 1:
            return self.key(fkey_at(k.x) or "")
        if k.kind == "down" and k.y == 0 and self.cfg["menubar"]:
            # Which title of the menu bar was hit? x is where it starts.
            for i, (x, t) in enumerate(MenuBar.titles(self.menus_cache)):
                if x <= k.x < x + swidth(t):
                    return self.menu(i)
            return
        for i, p in enumerate(self.p):
            y, x, h, w = p.rect
            if self.hide == i or not (y <= k.y < y + h and x <= k.x < x + w):
                continue
            if k.kind in ("wheelup", "wheeldown"):
                # Three lines at a time, limited to the list.
                d = -3 if k.kind == "wheelup" else 3
                if p.is_list:
                    p.cur = max(0, min(len(p.entries) - 1, p.cur + d))
                elif p.mode == "tree" and p.tree:
                    p.tree.cur = max(0, min(len(p.tree.rows) - 1, p.tree.cur + d))
                elif p.quick and isinstance(p.quick[1], Viewer):
                    p.quick[1].scroll(d)
            elif k.kind == "down":
                self.a = i
                if p.mode == "tree" and p.tree:
                    # Row in the tree: how far it is scrolled, plus the distance to its first line on the screen.
                    r = p.tree.top + k.y - p.tree.y
                    if 0 <= r < len(p.tree.rows):
                        p.tree.cur = r
                        # A double click acts as Enter in the tree. Not through key(): with text on the command
                        # line Enter would run that.
                        if k.double:
                            self.cd(p.tree.path, LOCAL, panel=self.other)
                if not p.is_list:
                    return
                # A click on the column titles sorts: the last title that starts at or before the click.
                if k.y == y + 1 and p.mode != "brief":
                    order = [s for hx, s in p.heads if hx <= k.x][-1:]
                    return p.set_sort(order[0]) if order and order[0] else None
                j = p.hit(k)
                if j is not None:
                    p.cur = j
                    # Button 0 is the left one, 1 the middle one and 2 the right one.
                    if k.btn == 2 or k.ctrl:
                        p.toggle()
                    elif k.double:
                        self.enter()

    # ---- opening and running
    def enter(self):
        """Enter on a file: go in, run, or open with the program that belongs to it.

        The first that fits: ".." goes up; a folder is opened; the user's file associations; an archive is
        opened as a folder; else open_default(). The associations come before archives, so the user can
        decide for example that a .cbz goes to a comic reader. Office documents and e-books are zip files
        inside, but nobody wants to see them as a folder: of the zip types only those in vfs.BROWSE_ZIP are
        opened that way, and the others go to open_default().
        """
        c, e = self.cur, self.cur.entry
        path = c.full()
        if e.name == "..":
            return c.up()
        if e.isdir:
            return self.cd(path)
        # A file in an archive or on another computer is first copied to a temporary place.
        for mask, cmd in self.assoc():
            if match(e.base, mask):
                lp = vfs.materialize(c.fs, path)
                # A & at the end means: start and don't wait, for programs with their own window. The name is
                # quoted for the shell, so that spaces and odd characters in it can do no harm.
                bg = cmd.endswith("&")
                line = cmd.rstrip("& ").replace("%f", shlex.quote(lp))
                return self.detach(["sh", "-c", line]) if bg else self.shell(line, here=True)
        # The third argument is where to go back to with "..": file system, folder and name.
        kind = vfs.archive_kind(e.base)
        if kind and (kind is not vfs.ZipFS or e.ext in vfs.BROWSE_ZIP):
            fs = vfs.open_archive(c.fs, path, (c.fs, c.path, e.name))
            return self.cd("/", fs)
        self.open_default(c.fs, path, e)

    def open_default(self, fs, path, e):
        """Open a file for which there is no association: run it, start its desktop program, or view it.

        fs, path and e are the file system, the path in it, and the Entry.
        """
        lp = vfs.materialize(fs, path)
        try:
            with open(lp, "rb") as f:
                # The first bytes tell more than the name.
                head = f.read(4096)
        except OSError as x:
            return error(f"{e.name}: {x.strerror}")
        # Something to run: it has an execute bit (0o111) and starts like a program (an ELF file starts with
        # 0x7F "ELF") or like a script ("#!"). Not from an archive or another computer. A bare name needs
        # "./" in front, because the shell doesn't look for programs in the present folder.
        if fs.local and e.mode & 0o111 and head[:2] in (b"\x7fE", b"#!"):
            return self.shell("./" + shlex.quote(e.base) if "/" not in e.name else shlex.quote(path))
        # Is there a desktop, Wayland or X11?
        gui = os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")
        # A zero byte means that it isn't text. xdg-open starts the program the desktop has for it. C64
        # files (prg, sid) are left out and go to the built-in viewer.
        if b"\0" in head and e.ext not in ("prg", "sid") and gui and shutil.which("xdg-open"):
            return self.detach(["xdg-open", lp])
        self.view()

    def detach(self, argv):
        """Start a program that stands on its own: QC doesn't wait and it doesn't use the terminal.

        argv is a list with the program and its arguments. It gets no input and its output is thrown away,
        because it would otherwise go right through the screen. start_new_session puts it outside the
        session of this terminal, so it goes on when the terminal is closed and Ctrl+C doesn't reach it.
        """
        try:
            env = {k: v for k, v in os.environ.items() if k != "QC_RUNNING"}  # it may be a new terminal
            subprocess.Popen(
                argv,
                cwd=self.cwd(),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as e:
            error(f"{argv[0]}: {e.strerror}")

    def suspend(self, fn, pause=False):
        """Run fn() on the normal terminal screen and return its result.

        Used for everything that needs the terminal itself: commands, a shell, a password question. With
        pause=True it waits for a key afterwards, so that the output can be read. Whatever happens in
        fn(), the QC screen comes back.
        """
        ui.stop()
        # Ctrl+C, Ctrl+\ and Ctrl+Z are meant for the program that runs now, but the terminal can send the
        # signal to QC as well. A function that does nothing, and not SIG_IGN: a program that is started
        # inherits "ignore", so it couldn't be stopped with Ctrl+C any more. A function isn't inherited.
        old = {s: signal.signal(s, lambda *a: None) for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP)}
        try:
            return fn()
        finally:
            try:  # an interactive shell takes over the terminal
                # Such a shell makes itself the foreground group of the terminal and doesn't always give that back.
                # QC takes it back with tcsetpgrp(), on file descriptor 0, the keyboard. A program in the background
                # that does so gets SIGTTOU, which would stop it; hence ignore that signal for a moment.
                ttou = signal.signal(signal.SIGTTOU, signal.SIG_IGN)
                os.tcsetpgrp(0, os.getpgrp())
                signal.signal(signal.SIGTTOU, ttou)
            except OSError:
                pass
            # Escape codes: 7 is reversed colours, 0 is back to normal.
            if pause:
                self.anykey("\n\x1b[7m" + T(" Press any key to return to QC ") + "\x1b[0m")
            for s, h in old.items():
                signal.signal(s, h)
            ui.resume()
            # The keys pressed over there count too, or the screensaver would start at once after a long time.
            ui.last_key = time.monotonic()

    @staticmethod
    def anykey(text=""):
        """Print text and wait for any key.

        In raw mode the terminal passes on each key at once, without waiting for Enter and without showing
        it. The old settings always come back. TCSADRAIN first lets the output be written.
        """
        sys.stdout.write(text)
        sys.stdout.flush()
        old = termios.tcgetattr(0)
        try:
            tty.setraw(0)
            # One read of more than one byte, because a function key sends several.
            os.read(0, 64)
        finally:
            termios.tcsetattr(0, termios.TCSADRAIN, old)
            if text:
                print()

    def shell(self, line, pause=None, here=False):
        """Run a command on the normal screen: here, on the other computer (SSH), or as root.

        line is the text as typed; the shell interprets it, so pipes, wildcards and variables work. pause
        says whether to wait for a key afterwards; None = follow the setting. here=True always runs it on this
        computer as the user, for a command with a file that was fetched to a temporary folder. Both panels are
        read again, because a command can change anything.
        """
        c = self.cur
        # SSH and root both have a ShellFS, which knows how to run a command there with the terminal.
        far = c.fs if isinstance(c.fs, vfs.ShellFS) and not here else None

        def go():
            """The part on the normal screen: show the command and run it."""
            # Show the prompt as a shell would. 1;36 is bold cyan, 33 further on is yellow, 0 is back to normal.
            # clean() replaces control characters, so that an odd name can't send commands to the terminal.
            print(f"\x1b[1;36m{clean(c.fs.label(c.path))}\x1b[0m> {clean(line)}", flush=True)
            if far:
                argv = far.tty(f"cd {shlex.quote(c.path)} && {line}")
            else:
                # -c runs the text that follows. -i makes it an interactive shell, which reads the user's own
                # start-up file, so that aliases and functions work here too.
                argv = [os.environ.get("SHELL") or "/bin/sh", "-ic", line]
            try:
                r = subprocess.run(argv, cwd=self.cwd()).returncode
                # A negative code means that the shell was ended by a signal; nothing is shown for that.
                if r > 0:
                    print("\x1b[33m" + T("(exit code {0})").format(r) + "\x1b[0m")
            except OSError as e:
                print(e)

        self.suspend(go, self.cfg["pause"] if pause is None else pause)
        self.reload()

    def execute(self):
        """Run the command line. cd, exit, quit and ? are handled by QC itself.

        cd has to be done here: a shell that is started would only change its own folder and then stop.
        """
        line = self.cmd.text.strip()
        self.cmd.set("")
        self.hist_i = -1
        if not line:
            return
        if line == "?" or line.startswith("? "):
            return self.cmd_help(line[2:].strip())
        remember("cmd", line)
        # "cd" alone or with something behind it, which becomes group 1. With ; & or | in it, it is part of a
        # longer command, and then the shell gets it.
        m = re.fullmatch(r"cd(?:\s+(.*))?", line)
        if m and not re.search(r"[;&|]", line):
            try:
                # Handle quotes as a shell does. Without argument cd goes to the home folder. A quote that isn't
                # closed gives a ValueError; then the text is taken as it is.
                arg = (shlex.split(m[1] or "") or ["~"])[0]
            except ValueError:
                arg = m[1]
            c = self.cur
            # "cd -" is back to the previous folder, as in a shell. It is one step in the history of the panel, like
            # Alt+Left, so a second time goes further back; in a shell that would return to where one was.
            if arg == "-":
                return c.travel(-1)
            if c.fs.local:
                path = os.path.normpath(os.path.join(c.path, os.path.expandvars(os.path.expanduser(arg))))
                if c.fs is LOCAL and not os.path.lexists(path):  # no such folder: try the visited ones
                    # All words must occur in the path and the last one in its last part, so "cd work doc" can find
                    # ~/work/documents.
                    path = self.visits.find((m[1] or "").split(), c.path) or path
                return self.cd(path, LOCAL)
            # Another computer has its own home folder, so expanduser() is of no use there. An archive has none.
            home = getattr(c.fs, "home", "/")
            if arg == "~" or arg.startswith("~/"):
                arg = home + arg[1:]
            return self.cd(posixpath.normpath(posixpath.join(c.path, arg)))
        if line in ("exit", "quit"):
            return self.exit()
        self.shell(line)

    def complete(self):
        """Tab completion on the command line. False if the key was of no use here.

        Works for names of files, and for the first word also for programs. False means that there is no
        word before the cursor or that the panel isn't local; Tab then has its normal meaning. True means
        that the key was used, even if nothing fitted.
        """
        c = self.cmd
        left = c.text[: c.pos]
        # The last word before the cursor. [^\s\\] is any character but white space or a backslash, \\. is a
        # backslash with the character behind it, so "\ " doesn't end the word. $ ties it to the end.
        m = re.search(r"(?:[^\s\\]|\\.)*$", left)
        word = m[0]
        if not word or not self.cur.fs.local:
            return False
        # The real name, without the backslashes; d is the folder part and base the start of the name.
        plain = re.sub(r"\\(.)", r"\1", word)
        d, base = os.path.split(plain)
        found = set()
        try:
            for n in os.listdir(os.path.join(self.cur.path, os.path.expanduser(d))):
                # Dot files only if a dot was typed, as in a shell.
                if n.startswith(base) and (base.startswith(".") or not n.startswith(".")):
                    # ~ is only worked out to look at the disk; on the command line it stays as it was typed.
                    full = os.path.join(d, n)
                    isdir = os.path.isdir(os.path.join(self.cur.path, os.path.expanduser(full)))
                    found.add(full + ("/" if isdir else ""))
        except OSError:
            pass
        # The first word without a / can be a program from PATH.
        if m.start() == 0 and "/" not in plain:
            for p in os.environ.get("PATH", "").split(":"):
                try:
                    found |= {n for n in os.listdir(p) if n.startswith(plain)}
                except OSError:
                    pass
        if not found:
            return True
        opts = sorted(found)
        # The longest start that all have in common. If that adds nothing to what was typed, the user
        # chooses from a list of at most 500.
        pre = os.path.commonprefix(opts)
        if len(opts) > 1 and len(pre) <= len(plain):
            i, _ = choose(T("Complete"), opts[:500])
            if i is None:
                return True
            opts, pre = [opts[i]], opts[i]
        # Put a backslash before everything that isn't surely safe in a shell. [^...] lists what stays as
        # it is: letters, digits and _ (together \w) and @ % + = : , . / ~ -
        new = re.sub(r"([^\w@%+=:,./~-])", r"\\\1", pre)
        # A complete name gets a space behind it; after a folder one may want to go on.
        if len(opts) == 1 and not pre.endswith("/"):
            new += " "
        c.text = left[: m.start()] + new + c.text[c.pos :]
        c.pos = m.start() + len(new)
        return True

    def cmd_history(self, d):
        """Walk through earlier commands: d = 1 is older, -1 is newer.

        The newest is number 0 of the list. One step newer than that is -1: an empty command line.
        """
        h = HISTORY.get("cmd", [])
        i = self.hist_i + d
        if -1 <= i < len(h):
            self.hist_i = i
            self.cmd.set(h[i] if i >= 0 else "")

    def insert_name(self, full=False):
        """Put the selected names (or the one under the cursor) on the command line, quoted for the shell.

        full=True gives the whole path of each.
        """
        c = self.cur
        names = [c.full(e) if full else e.name for e in c.chosen()] if c.is_list else []
        if names:
            self.cmd.insert(" ".join(map(shlex.quote, names)) + " ")

    def user_screen(self):
        """Ctrl+O: show the normal screen with the output of earlier commands, until a key is pressed."""
        self.suspend(self.anykey)

    def subshell(self):
        """Ctrl+G: a shell in the folder of the panel, until the user leaves it with "exit".

        On another computer or as root the shell runs there. "exec" replaces the shell that did the cd by
        the new one; -l makes it a login shell. $SHELL is not filled in here but by the shell on the other
        side, which has its own value for it.
        """
        c = self.cur
        if isinstance(c.fs, vfs.ShellFS):
            argv = c.fs.tty(f"cd {shlex.quote(c.path)}; exec $SHELL -l")
        else:
            argv = [os.environ.get("SHELL") or "/bin/sh"]

        def go():
            """The part on the normal screen."""
            print(T("Type 'exit' to return to QC."))
            subprocess.run(argv, cwd=self.cwd())

        self.suspend(go)
        self.reload()

    # ---- files
    def view(self, hexa=None):
        """F3: view the file under the cursor. hexa: True = start in hex, None = let the viewer decide.

        On a folder it calculates the size. The loop is for walking from file to file inside the viewer:
        Viewer.run() returns "next", "prev", "edit" or "quit". The cursor of the panel moves along.
        """
        c = self.cur
        while c.is_list and c.entry:
            e = c.entry
            if e.isdir:
                if e.name != "..":
                    self.dirsize([e])
                return
            v = Viewer(c.fs.label(c.full()), vfs.materialize(c.fs, c.full()), start_hex=hexa)
            r = v.run()
            if r == "edit":
                return self.edit()
            if r == "quit":
                return
            # The nearest file in that direction, passing over folders. Without one the same file is shown again.
            d, i = (1 if r == "next" else -1), c.cur
            while 0 <= i + d < len(c.entries):
                i += d
                if not c.entries[i].isdir:
                    c.cur = i
                    break

    def edit(self, new=False):
        """F4. A file that isn't on the local disk is edited as a copy and then written back.

        new=True (Shift+F4) first asks for a name. On the local disk that file may already exist: it is then
        simply opened. The copy is only written back if it was really changed.
        """
        c = self.cur
        if new:
            n = prompt(T("New file"), T("Name:"), "", "file")
            if not n:
                return
            # e is the Entry of the file under the cursor, and None if a name was asked for.
            path, e = c.fs.join(c.path, os.path.expanduser(n) if c.fs.local else n), None
            if c.fs.local and os.path.isdir(path):
                return error(T("That is a folder."))
            if not c.fs.local and c.fs.stat(path):
                return error(T("That file already exists."))
        else:
            e = c.entry if c.is_list else None
            if not e or e.isdir:
                return
            path = c.full()
        if c.fs is LOCAL:
            # Offer root if saving would fail. For an existing file: no write rights, and it belongs to someone
            # else (its owner could still change the rights). For a new file: no write rights in the folder.
            here = os.path.exists(path)
            self.offer_root(
                c,
                here
                and not os.access(path, os.W_OK)
                and os.stat(path).st_uid != os.geteuid()
                or not here
                and not os.access(os.path.dirname(path), os.W_OK),
            )
        if not c.fs.local and not c.fs.writable:
            return error(T("This archive type is read-only; copy the file out first."))
        # After switching to root there can be a file after all, which the user could not read. Without this
        # the editor would start empty, and saving would throw the contents away.
        if not c.fs.local and not e:
            e = c.fs.stat(path)
            if e and e.isdir:
                return error(T("That is a folder."))
        # lp: the local path that the editor really opens. It is the file itself, a copy of it, or for a new
        # file elsewhere a name in a temporary folder.
        lp = (
            path
            if c.fs.local
            else vfs.materialize(c.fs, path)
            if e
            else os.path.join(vfs.tmpdir(), posixpath.basename(path))
        )
        # The time in nanoseconds shows afterwards whether the file was saved.
        before = os.stat(lp).st_mtime_ns if os.path.exists(lp) else None
        if self.cfg["ext_editor"]:
            # shlex.split(), because the variable may contain options, such as "code --wait".
            ed = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi")
            self.suspend(lambda: subprocess.run(ed + [lp], cwd=self.cwd()))
        else:
            Editor(lp, c.fs.label(path)).run()
        if not c.fs.local and os.path.exists(lp) and os.stat(lp).st_mtime_ns != before:
            st = os.stat(lp)
            # begin/commit/rollback: a zip is changed in a copy, which only replaces the real one if all goes
            # well. BaseException also covers SystemExit; it is passed on after cleaning up.
            c.fs.begin()
            try:
                with open(lp, "rb") as f:
                    c.fs.put(path, f, st.st_size, st.st_mtime, e.mode if e else 0o644)
            except BaseException:
                c.fs.rollback()
                raise
            c.fs.commit()
        self.reload(posixpath.basename(path) if new else None)

    def copy(self, move=False, here=False):
        """F5/F6: ask where to and start a job. here = within the same folder (Shift+F5/F6).

        move   True = move or rename, False = copy
        here   True = the default is the name itself and not the other panel: rename, or make a copy with
               another name. It works on one file, the one under the cursor.

        The answer can be a folder (what is chosen goes into it), a new name for one item, or a folder that
        doesn't exist yet. Most of the code finds out which of these it is. In the end:

          dfs    file system of the destination
          dst    path in it
          into   True = dst is a folder to put things in; False = dst is the new name itself
        """
        c, o = self.cur, self.other
        es = c.chosen() if c.is_list else []
        if not es:
            return
        verb = T("Move") if move else T("Copy")
        if here:
            # ".." can't be renamed; with the cursor there, the first selected item is used.
            es = es[:1] if c.entry and c.entry.name == ".." else [c.entry]
            default = es[0].base
        else:
            # A local folder is shown as a path. Another file system gets its label, such as "computer:/folder".
            # If the user leaves that as it is, it stands for the other panel; see below.
            default = o.path if o.fs is LOCAL or type(o.fs) is vfs.Results else o.fs.label(o.path)
            if o.fs.local:
                # The / at the end shows that it is a folder; "/" itself stays "/".
                default = default.rstrip("/") + "/"
        n = len(es)
        if n == 1:
            name = es[0].base
            question = T("Move/rename “{0}” to:").format(name) if move else T("Copy “{0}” to:").format(name)
        else:
            question = T("Move {0} items to:").format(n) if move else T("Copy {0} items to:").format(n)
        # Only a destination folder has a history of earlier answers ("dest").
        items = [("input", "to", question, default, None if here else "dest")]
        if not move:
            items.append(("check", "follow", T("Follow links (copy contents)"), False))
        # Renaming normally copies nothing, so there is nothing to check.
        if not (move and here):
            items.append(("check", "verify", T("Check afterwards (compare with the source)"), False))
        v = form(T("Rename") if move and here else verb, items, width=70)
        if not v or not v["to"].strip():
            return
        to = v["to"]
        # Moving removes from this folder, and a copy with a new name is written in it.
        if move or here:
            self.offer_root(c)
        # Root for the destination only if that is still the folder of the other panel. If the user agrees,
        # o.fs is no longer the local disk, and the next test chooses the other panel.
        if not here and to == default:
            self.offer_root(o)
        new = False  # the destination is a folder that still has to be made
        # Unchanged, and the other panel is an archive, another computer or root: straight to it.
        if not here and not o.fs.local and to == default:
            dfs, dst, into = o.fs, o.path, True
        else:
            # A typed path is one on the local disk if the source is local, or if it starts with / or ~. For a
            # source elsewhere, only a bare name is left: a new name in that same place. With here=True and a
            # source elsewhere it is always about that place, so there a path is one on that side.
            local = c.fs.local or to.startswith(("/", "~")) and not here
            if not local and not (here or "/" not in to):
                return error(T("Enter a full path."))
            dfs = LOCAL if local else c.fs
            dst = (
                os.path.normpath(os.path.join(c.path, os.path.expanduser(to)))
                if local
                else posixpath.normpath(posixpath.join(c.path, to))
            )
            # What is there now? Several items, or a name with / at the end, need a folder.
            t = dfs.stat(dst)
            into = bool(t and t.isdir)
            if not into and (to.endswith("/") or len(es) > 1):
                if ask(verb, T("The folder {0} does not exist. Create it?").format(dst)) != 0:
                    return
                new = into = True
        if not dfs.writable:
            return error(T("The destination is read-only."))
        if move and not c.fs.writable:
            return error(T("The source is read-only; you can copy instead."))
        paths = [c.full(e) for e in es]
        # ShellFS (SSH, root) can copy and rename by itself; an archive can't.
        if not dfs.local and dfs is c.fs and not isinstance(dfs, vfs.ShellFS):
            return error(T("Copying or renaming inside an archive is not possible; extract the file first."))
        # Only now, when nothing can be refused any more.
        if new:
            dfs.mkdir(dst)
        # Renaming on another computer or as root is a single command, so no job is needed. Check first:
        # nothing may be overwritten without asking.
        if move and dfs is c.fs and not dfs.local and not into:
            if dfs.stat(dst):
                return error(T("That name already exists."))
            dfs.rename(paths[0], dst)
            return self.reload(posixpath.basename(dst))
        # follow: copy what a link points to. verify: read everything again afterwards and compare.
        kind, follow, verify = "move" if move else "copy", v.get("follow", False), v.get("verify", False)
        self.start(ops.Job(kind, c.fs, paths, dfs, dst, follow, into, verify=verify))
        if here:
            self.cur.goto(posixpath.basename(dst))

    def mkdir(self):
        """F7: make a folder, and put the cursor on it. "a/b/c" makes all three."""
        c = self.cur
        self.offer_root(c)
        n = prompt(T("New folder"), T("Name (a/b/c works too):"), "", "mkdir")
        if not n:
            return
        path = c.fs.join(c.path, os.path.expanduser(n) if c.fs.local else n)
        if c.fs.stat(path):
            return error(T("That name already exists."))
        # In a zip nothing is changed until commit(); see edit().
        c.fs.begin()
        try:
            c.fs.mkdir(path)
        except BaseException:
            c.fs.rollback()
            raise
        c.fs.commit()
        # Of a/b/c only "a" is visible in this panel.
        self.reload(n.strip("/").split("/")[0])

    def delete(self, perm=False):
        """F8: to the trash, or for good if perm is set or there is no trash.

        Always asks first, with the names. Archives, other computers and root have no trash, so there it is
        always permanent; the question says so, in the colours of a warning.
        """
        c = self.cur
        es = c.chosen() if c.is_list else []
        if not es:
            return
        self.offer_root(c)
        if not c.fs.writable:
            return error(T("This archive type is read-only."))
        perm = perm or not self.cfg["trash"] or not c.fs.local
        # The first six names, and how many more there are.
        names = "\n".join("  " + fit_mid(e.name, 54) for e in es[:6]) + (
            T("\n  … and {0} more").format(len(es) - 6) if len(es) > 6 else ""
        )
        # Button 0 is "Delete".
        if (
            ask(
                T("Delete permanently") if perm else T("Move to trash"),
                (
                    T("Delete PERMANENTLY ({0}):").format(len(es))
                    if perm
                    else T("Move to the trash ({0}):").format(len(es))
                )
                + "\n"
                + names,
                (T("Delete"), T("Cancel")),
                perm,
            )
            != 0
        ):
            return
        # Keep the cursor on its entry, or if that is deleted put it on the first one below that stays. It has
        # to be found before the job starts, because after that the list has changed.
        nxt = c.cur
        while nxt < len(c.entries) and c.entries[nxt] in es:
            nxt += 1
        focus = c.entries[nxt].name if nxt < len(c.entries) else None
        self.start(ops.Job("delete" if perm else "trash", c.fs, [c.full(e) for e in es]))
        if focus:
            c.goto(focus)

    def undo(self):
        """Ctrl+Z: take back the last time something was deleted, moved or renamed.

        The latest item of undo.STACK is a list of (where it is now, trash info file or None, where it was).
        If there is an info file, it was deleted to the trash. The question shows the old places.
        """
        if not undo.STACK:
            return message(T("Undo"), T("There is nothing to restore."))
        batch = undo.STACK[-1]
        rows = [f"  {fit_mid(was, 64)}" for _, _, was in batch[:8]]
        if len(batch) > 8:
            rows.append(T("\n  … and {0} more").format(len(batch) - 8).strip("\n"))
        what = T("Restore from the trash ({0}):") if batch[0][1] else T("Move or rename back to ({0}):")
        if ask(T("Undo"), what.format(len(batch)) + "\n" + "\n".join(rows), width=74) == 0:
            # Remove it first: the job puts back what it couldn't restore, so that can be tried again.
            undo.STACK.remove(batch)
            self.start(ops.Job("undo", LOCAL, [], LOCAL, pairs=batch))

    def trash_screen(self):
        """Alt+Del: the screen of the trash. Something may have been restored, so read the panels again."""
        trashbin.show()
        self.reload()

    def dirsize(self, es):
        """Calculate the total size of the folders in the list es, and keep it in their dirsize.

        Only on the local disk. It runs in a thread with a small window, and Esc stops it (see
        widgets.busy). The panel shows the size from then on.
        """
        c = self.cur
        if not c.fs.local:
            return

        def work(task):
            """In the thread. task.status(), called by tree_size(), stops the work after Esc."""
            for e in es:
                e.dirsize = tools.tree_size(c.full(e), task)
            return True

        busy(T("Folder size"), work)

    def space(self):
        """Space: select or deselect, and for a folder also calculate its size the first time."""
        e = self.cur.entry
        if e and e.isdir and e.name != ".." and e.dirsize is None and e.name not in self.cur.sel:
            self.dirsize([e])
        self.cur.toggle()

    def insert_key(self):
        """Ins: select or deselect, and go one down, so that holding the key selects a series."""
        c = self.cur
        if c.is_list:
            c.toggle()
            c.move("down")

    def group(self, k):
        """The keys + - and *: select by mask, deselect by mask, and invert.

        * works on files only: folders that were selected stay so. For + the box "Folders too" is off, for -
        it is on, so that by default - clears everything.
        """
        c = self.cur
        names = [e for e in c.entries if e.name != ".."]
        if k == "*":
            c.sel ^= {e.name for e in names if not e.isdir}
            return
        v = form(
            T("Select") if k == "+" else T("Deselect"),
            [("input", "m", T("Mask:"), "*", "mask"), ("check", "d", T("Folders too"), k == "-")],
        )
        if v:
            hit = {e.name for e in names if match(e.base, v["m"]) and (v["d"] or not e.isdir)}
            c.sel = c.sel | hit if k == "+" else c.sel - hit

    # ---- tools
    def names(self):
        """Names of what is chosen; empty in a panel that shows no files."""
        return [e.name for e in self.cur.chosen()] if self.cur.is_list else []

    def find(self):
        """Alt+F7: show the results in a list, or as a panel to work with.

        tools.find() asks what to search and returns (start folder, relative paths) or None. In the list
        Enter goes to the file, F3 and F4 also open it, and F5 puts all results in the panel.
        """
        if not self.need_local():
            return
        r = tools.find(self.cur.path)
        if not r:
            return
        root, names = r
        i, k = choose(
            T("{0} found in {1}").format(len(names), fit_mid(root, 40)),
            names,
            keys=("f3", "f4", "f5"),
            footer=T("Enter go to  F3 view  F4 edit  F5 to panel"),
            width=ui.w - 6,
        )
        if i is None:
            return
        if k == "f5":
            return self.results(T("Search results"), root, names)
        path = os.path.join(root, names[i])
        self.cd(os.path.dirname(path), LOCAL, os.path.basename(path))
        if self.cur.entry and self.cur.entry.name != os.path.basename(path):  # hidden file
            OPT["hidden"] = True
            self.cur.load(os.path.basename(path))
        if k == "f3":
            self.view()
        elif k == "f4":
            self.edit()

    def results(self, title, root, names, sel=()):
        """Show a list of files as a panel, so that the commands for files work on them.

        title  what to show as the name of the panel
        root   folder that the names are relative to
        names  relative paths
        sel    names that have to be selected at once

        ".." leads back to where the panel was before.
        """
        c = self.cur
        fs = vfs.Results(title, root, names, (c.fs, c.path, c.entry.name if c.entry else None))
        self.cd(root, fs)
        c.sel = set(sel)

    def duplicates(self):
        """Find files with the same contents, and show them as a panel.

        tools.duplicates() returns (paths, paths to select) or None; selected is every copy but the first.
        """
        if self.need_local():
            r = tools.duplicates(self.cur.path)
            if r:
                self.results(T("Duplicate files"), self.cur.path, *r)

    def usage(self):
        """Show which folders take the space, and go to the one that was chosen."""
        if self.need_local():
            p = tools.disk_usage(self.cur.path)
            if p:
                self.cd(p, LOCAL)

    def compare_files(self):
        """Show the differences between two files, as "diff -u" gives them.

        That is the two selected ones in this panel, or this one and the one under the cursor in the other
        panel. pair is a list of (panel, entry). They can be in an archive or on another computer: diff
        gets a local copy.
        """
        c, o = self.cur, self.other
        es = c.chosen()
        if len(es) == 2:
            pair = [(c, e) for e in es]
        elif es and o.is_list and o.entry and not o.entry.isdir:
            pair = [(c, es[0]), (o, o.entry)]
        else:
            return error(T("Select two files, or put the cursor on a file in both panels."))
        if any(e.isdir for _, e in pair):
            return error(T("Choose files, not folders."))
        tools.compare_files(*[vfs.materialize(p.fs, p.full(e)) for p, e in pair])

    def sync(self):
        """Make the folders of both panels the same. tools.sync_dirs() asks how, and starts the job.

        That job doesn't go through start(), so it is finished here if it is already done.
        """
        if self.need_local(*self.p):
            j = tools.sync_dirs(self.p[0].path, self.p[1].path)
            if j and j.finished and j in ops.JOBS:
                ops.JOBS.remove(j)
                self.job_done(j)

    def tool(self, fn):
        """Wrap a function that takes (path, names) and refresh afterwards.

        The result is a function without arguments for a menu item or key. It does nothing if no files are
        chosen. If fn returns a name, the cursor goes there.
        """

        def go():
            """Run fn on the chosen names of the active panel."""
            if self.need_local() and self.names():
                r = fn(self.cur.path, self.names())
                self.reload(r if isinstance(r, str) else None)

        return go

    def one(self, fn):
        """Wrap a function that takes (path of one file, folder for the result), for splitting and joining.

        It works on the file under the cursor. The result goes to the folder of the other panel, or if that
        isn't local, to the present one.
        """

        def go():
            """Run fn on the file under the cursor."""
            e = self.cur.entry
            if self.need_local() and e and not e.isdir:
                fn(self.cur.full(), self.cwd() if not self.other.fs.local else self.other.path)
                self.reload()

        return go

    def pack(self):
        """Alt+F5: pack what is chosen into an archive, by default in the other panel.

        tools.pack() returns the name of the archive, to put the cursor on, or None.
        """
        if self.need_local() and self.names():
            self.reload(
                tools.pack(self.cur.path, self.names(), self.other.path if self.other.fs.local else self.cur.path)
            )

    def unpack(self):
        """Alt+F6: unpack the chosen archives, by default to the other panel."""
        if self.need_local() and self.names():
            tools.unpack(
                [self.cur.full(e) for e in self.cur.chosen() if not e.isdir],
                self.other.path if self.other.fs.local else self.cur.path,
            )
            self.reload()

    def attrs(self):
        """Ctrl+A: change mode, owner and time of what is chosen."""
        if self.need_local() and self.cur.is_list and self.cur.chosen():
            tools.attributes(self.cur.path, self.cur.chosen())
            self.reload()

    def link(self):
        """Make a link to the file under the cursor, by default with the same name in the other panel."""
        e = self.cur.entry
        if e and self.need_local(*self.p):
            tools.make_link(self.cur.full(), os.path.join(self.other.path, e.base))
            self.reload()

    # ---- navigation windows
    def drives(self, i=None):
        """Alt+F1/F2: disks, favourites and SSH.

        i is the panel that has to go there: 0 left, 1 right, None the active one.

        rows are the lines on screen and dest says for each what it stands for:

          a string          path of a folder to go to
          a dictionary      a partition that has to be mounted first, see drives.parse()
          a function        something to run, such as the trash
          None              ask for an SSH connection
        """
        p = self.p[self.a if i is None else i]
        home = os.path.expanduser("~")
        rows, dest = [T("Home folder         {0}").format(home)], [home]
        for mp, _, typ in tools.mounts():
            f = LOCAL.free(mp)
            rows.append(T("{0} {1} free  {2}").format(fit(mp, 28), f"{(human(f[0]) if f else ''):>7}", typ))
            dest.append(mp)
        disks = drives.disks()
        # Partitions that aren't in use. The mounted ones are already in the list above.
        for d in disks:
            for f in d["parts"]:
                if not f["mounts"]:
                    size = f"{human(f['size']):>7}  {f['type']}"
                    rows.append(f"{fit(f['label'] or f['path'], 28)} {size}  ({T('not mounted')})")
                    dest.append(f)
        for h in self.hot:
            rows.append(f"★ {h}")
            dest.append(h)
        rows.append(T("Trash"))
        dest.append(self.trash_screen)
        rows.append(T("SSH connection…"))
        dest.append(None)
        # Mount point -> disk, for everything that can be taken out safely; these get the ⏏ sign.
        out = {m: d for d in disks if d["removable"] for f in d["parts"] for m in f["mounts"]}
        rows = ["⏏ " + r if isinstance(t, str) and t in out else "  " + r for r, t in zip(rows, dest)]
        j, k = choose(T("Go to"), rows, keys=("del",), footer=T("Enter go to   Del safely remove ⏏"))
        if j is None:
            return
        # Del only does something on a line with that sign.
        if k == "del":
            return self.eject(out[dest[j]]) if isinstance(dest[j], str) and dest[j] in out else None
        if isinstance(dest[j], dict):
            return self.cd(drives.mount(dest[j]["path"], self.suspend), LOCAL, panel=p)
        if dest[j] is None:
            return self.ssh(p)
        if callable(dest[j]):
            return dest[j]()
        self.cd(dest[j], LOCAL, panel=p)

    def eject(self, disk):
        """Safely remove a disk. The panels leave it first.

        disk comes from drives.disks(). A disk can't be unmounted while it is in use, so all tabs that show
        something on it, also those in the background, go to the home folder.
        """
        for p in self.p:
            for t in p.tabs:
                # With / behind both, "/media/a" doesn't count as part of "/media/ab". An archive counts as well,
                # since local_path() gives the folder that it is in.
                here = self.local_path(t) + "/"
                if any(here.startswith(m + "/") for f in disk["parts"] for m in f["mounts"]):
                    t.fs, t.path, t.cur, t.top = LOCAL, os.path.expanduser("~"), 0, 0
            p.load()
        drives.remove(disk, self.suspend)
        message(T("Safely remove"), T("You can take out the disk now."))

    def git_screen(self):
        """Ctrl+F8: changes, commit and history of the repository of this folder; see gitview.py."""
        if self.need_local():
            gitview.show(self.cur.path, self.suspend)
            self.reload()

    def compare_dirs(self):
        """Compare the folders of both panels. The differences are selected, or shown as a list.

        tools.compare_dirs() returns None, or (panel number, relative path) if the user chose something from
        that list. A folder ends in "/" there.
        """
        r = tools.compare_dirs(*self.p)
        if r:  # chosen from the list of differences: go there
            p, path = self.p[r[0]], r[1].rstrip("/")
            self.a = r[0]
            full = p.fs.join(p.path, path)
            self.cd(posixpath.dirname(full), p.fs, posixpath.basename(full), panel=p)

    def ssh(self, p=None):
        """Choose a computer, from ~/.ssh/config or used before, and connect the panel to it.

        p is the panel, None = the active one. ssh may ask for a password or show a new host key, so it
        connects on the normal screen. Later commands share that connection and ask nothing more.
        Raises OSError if it fails; the panel then stays where it was.
        """
        p = p or self.cur
        hosts = []
        try:
            with open(os.path.expanduser("~/.ssh/config")) as f:
                # Lines such as "Host name1 name2". Names with * ? or ! are patterns and not computers.
                for l in f:
                    w = l.split()
                    if w and w[0].lower() == "host":
                        hosts += [h for h in w[1:] if not re.search(r"[*?!]", h)]
        except OSError:
            pass
        # dict.fromkeys() removes doubles and keeps the order: first the config file, then the history.
        rows = list(dict.fromkeys(hosts + HISTORY.get("ssh", [])))
        host = None
        if rows:
            i, _ = choose(T("SSH connection"), rows + [T("Another computer…")])
            if i is None:
                return
            # The extra last line means: type a name.
            host = rows[i] if i < len(rows) else None
        host = host or prompt(T("SSH connection"), T("user@computer:"))
        if not host:
            return
        # ".." at the top of the other computer goes back to the local folder of this tab.
        fs = vfs.SshFS(host.strip(), (LOCAL, self.local_path(p.tabs[p.t]), None))

        def go():
            """The part on the normal screen."""
            print(T("Connecting to {0}…").format(host), flush=True)
            fs.connect()

        self.suspend(go)
        remember("ssh", host.strip())
        self.cd(fs.home, fs, panel=p)

    def hotlist(self):
        """Ctrl+D: favourite folders. Enter goes there, Ins adds the present folder, Del removes one.

        The loop shows the list again after adding or removing; idx is where the cursor then goes.
        """
        idx = 0
        while True:
            i, k = choose(
                T("Favourite folders"),
                self.hot or [T("(still empty)")],
                idx,
                ("ins", "del"),
                T("Enter go to   Ins add this folder   Del remove"),
            )
            if k == "ins":
                if self.cur.fs.local and self.cur.path not in self.hot:
                    self.hot.append(self.cur.path)
                idx = len(self.hot) - 1
            elif i is None or not self.hot:
                return
            elif k == "del":
                del self.hot[i]
                idx = i
            else:
                return self.cd(self.hot[i], LOCAL)

    def dir_history(self):
        """Alt+F8 or Ctrl+F: folders visited before, those used often and recently first; see visits.py.

        The present folder is left out. A folder that no longer exists is forgotten when it is chosen, and
        cd() then says why it can't be opened.
        """
        h = self.visits.ranked(self.cur.path)
        i, _ = choose(T("Visited folders"), h or [T("(empty)")], footer=T("Type to search"))
        if i is not None and h:
            if not os.path.isdir(h[i]):
                del self.visits.d[h[i]]
            self.cd(h[i], LOCAL)

    def cmd_help(self, search=""):
        """Examples of terminal commands. Enter puts one on the command line, to be completed there.

        search is what to look for at once: "? disk" on the command line opens the list with "disk". Nothing
        is run from here, because many examples still need something filled in.
        """
        rows = commands.available()
        # Width of the first column, so that the explanations line up.
        w = max(len(c) for c, _ in rows) + 2
        # The ListBox itself and not choose(), so that text and cursor stay after F1.
        box = ListBox(
            T("Command help"),
            [f"{c:<{w}}{T(d)}" for c, d in rows],
            keys=("f1",),
            footer=T("Enter puts it on the command line") + "   F1 man",
        )
        box.q = search
        box.refilter()
        while True:
            i, k = box.run()
            if i is None:
                return
            cmd = rows[i][0]
            if k == "f1":
                self.suspend(lambda: subprocess.run(["man", commands.program(cmd)]))
                continue
            c = self.cur
            names = " ".join(shlex.quote(e.name) for e in c.chosen()) if c.is_list else ""
            # FILE becomes the chosen names, DEST the folder of the other panel. \b stands for the edge of a word,
            # so only the separate word counts. A function as replacement, because re.sub() would give a
            # backslash in an ordinary text a special meaning. m[0] leaves FILE as it is if nothing is chosen.
            cmd = re.sub(r"\bFILE\b", lambda m: names or m[0], cmd)
            dest = shlex.quote(self.local_path(self.other.tabs[self.other.t]))
            return self.cmd.set(re.sub(r"\bDEST\b", lambda m: dest, cmd))

    def cmd_menu(self):
        """Alt+F9: choose an earlier command. It is put on the command line, not run."""
        h = HISTORY.get("cmd", [])
        i, _ = choose(T("Command history"), h or [T("(empty)")], footer=T("Enter puts it on the command line"))
        if i is not None and h:
            self.cmd.set(h[i])

    def ncd(self):
        """Alt+F10: the folder tree in a window. Typing searches, Enter goes to the folder."""
        t = DirTree(self.cwd())

        class Win:
            """The window around the tree, as a layer for widgets.modal()."""

            def draw(_):
                """Draw the window and the tree in it. The first argument is called _ because it isn't used."""
                h, w = ui.h - 4, min(ui.w - 6, 76)
                y, x = 2, (ui.w - w) // 2
                ui.fill(y, x, h, w, "panel")
                ui.shadow(y, x, h, w)
                ui.frame(y, x, h, w, "frame", T("Folder tree — type to search, Enter goes there"), "title.on")
                t.draw(y + 1, x + 1, h - 2, w - 2, True)

        def loop(k):
            """Handle key k. True = go there, False = cancel, None = go on."""
            if k in ("esc", "f10"):
                return False
            if k == "enter":
                return True
            # A click puts the cursor on a row and a double click goes there. The wheel acts as an arrow key; for
            # all other mouse events k becomes None, and nothing happens.
            if isinstance(k, Mouse):
                if k.kind == "down" and 0 <= t.top + k.y - t.y < len(t.rows):
                    t.cur = t.top + k.y - t.y
                    return True if k.double else None
                k = {"wheelup": "up", "wheeldown": "down"}.get(k.kind)
            if k:
                t.key(k)
            return None

        if modal(Win(), loop):
            self.cd(t.path, LOCAL)

    # ---- tabs and view
    def new_tab(self):
        """Ctrl+T: a new tab next to the present one, with the same folder, sorting and view."""
        c = self.cur
        t = Tab(c.fs, c.path)
        t.sort, t.rev, t.mode = c.sort, c.rev, c.mode
        c.tabs.insert(c.t + 1, t)
        c.t += 1
        c.load()

    def close_tab(self):
        """Ctrl+W: close the present tab; the last one always stays."""
        c = self.cur
        if len(c.tabs) > 1:
            del c.tabs[c.t]
            # The tab to the right takes its place, or if there is none, the one to the left.
            c.t = min(c.t, len(c.tabs) - 1)
            c.entries = []
            c.load()

    def next_tab(self, d):
        """Alt+PgDn/PgUp: go d tabs further (1 or -1), and round past the ends.

        Before that, the name under the cursor is kept in the tab as back_name, to put the cursor on when
        coming back; by name, because the folder may have changed in the meantime.
        """
        c = self.cur
        name = c.entry.name if c.entry else None
        c.tabs[c.t].back_name = name
        c.t = (c.t + d) % len(c.tabs)
        # These are from the previous tab; load() must not take cursor or folder sizes from them.
        c.entries = []
        c.load(getattr(c.tabs[c.t], "back_name", None))

    def mode(self, i, m):
        """Give panel i (0 or 1) view m, a code from panel.MODES.

        A special view (tree, info, quick view) that is chosen again goes back to the full list. Info and
        quick view show something about the other panel, so the keyboard goes there if possible.
        """
        p = self.p[i]
        p.mode = "full" if p.mode == m and m not in ("full", "brief", "long") else m
        if not self.cur.is_list and m in ("info", "quick") and self.other.is_list:
            self.a = 1 - self.a

    def other_mode(self, m):
        """Ctrl+L and Ctrl+Q: give the panel without keyboard view m, or switch it off again.

        If the active panel itself has a special view, it is changed there.
        """
        self.mode(1 - self.a if self.cur.is_list else self.a, m)

    def set_filter(self, i):
        """Ask for a mask such as "*.py"; panel i then only shows files that fit it.

        Empty or * shows everything. Esc (None) leaves it as it was.
        """
        p = self.p[i]
        m = prompt(T("Filter"), T("Show only (e.g. *.py;*.md, empty = all):"), p.mask, "mask")
        if m is not None:
            p.mask = "" if m == "*" else m
            p.load()

    def swap(self):
        """Ctrl+U: swap left and right. The active side stays the same, so the cursor gets the other folder."""
        self.p.reverse()

    def same_dir(self):
        """Ctrl+E: show the present folder in the other panel too."""
        c, o = self.cur, self.other
        self.cd(c.path, c.fs, panel=o)

    def toggle_hidden(self):
        """Alt+.: show or hide names that start with a dot."""
        OPT["hidden"] = not OPT["hidden"]
        self.reload()

    def zoom(self, i):
        """Hide panel i, so that the other gets the whole width; if one is hidden already, show both again.

        The active panel must be visible, so the keyboard goes to the other one if needed.
        """
        self.hide = None if self.hide is not None else i
        if self.hide == self.a:
            self.a = 1 - self.a

    def refresh(self):
        """Ctrl+R: make everything again: folders, tree, quick view and the screen itself.

        clearok() makes curses draw the whole screen on the next refresh, not only what it thinks has
        changed. That repairs a screen on which another program has written.
        """
        for p in self.p:
            p.quick = p.tree = None
        ui.scr.clearok(True)
        self.reload()

    def quicksearch(self):
        """Ctrl+S: start searching by name in the panel; see key()."""
        if self.cur.is_list:
            self.cur.qs = ""

    # ---- options
    def options(self):
        """The settings window. Nothing changes until "Save".

        The names in the form are the same as in CFG, so that the answers can be taken over at once. Three
        are taken out first, because they are kept elsewhere.
        """
        c = self.cfg
        v = form(
            T("Settings"),
            [
                ("check", "trash", T("F8 uses the trash"), c["trash"]),
                ("check", "queue", T("Copy tasks wait for each other"), c["queue"]),
                ("check", "pause", T("Wait for a key after a command"), c["pause"]),
                ("check", "hidden", T("Show hidden files"), OPT["hidden"]),
                ("check", "dirsfirst", T("Folders first"), OPT["dirsfirst"]),
                ("check", "menubar", T("Always show the menu bar"), c["menubar"]),
                (
                    "check",
                    "ext_editor",
                    T("F4 uses $EDITOR ({0})").format(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi"),
                    c["ext_editor"],
                ),
                ("check", "confirm_exit", T("Ask before quitting"), c["confirm_exit"]),
                ("check", "autostart", T("Start QC when a terminal opens"), autostart.enabled()),
            ],
            (T("Save"), T("Cancel")),
        )
        if v:
            OPT["hidden"], OPT["dirsfirst"] = v.pop("hidden"), v.pop("dirsfirst")
            auto = v.pop("autostart")
            c.update(v)
            ops.queue = c["queue"]
            self.save()
            self.reload()
            # Last, because it can fail (unknown shell, no write rights). The rest is saved by then.
            autostart.enable(auto)

    def theme(self):
        """Choose the colours. They change at once and are saved."""
        names, old = list(THEMES), ui.theme
        i, _ = choose(T("Colour theme"), [T(THEMES[n][0]) for n in names], names.index(old))
        if i is not None:
            ui.set_theme(names[i])
            self.save()

    def language(self):
        """Choose the language, and ask whether to keep it."""
        codes = list(LANGUAGES)
        i, _ = choose(T("Language"), list(LANGUAGES.values()), codes.index(i18n.current()))
        old = i18n.current()
        if i is None or codes[i] == old:
            return
        if ask(T("Language"), T("Switch to {0}?").format(LANGUAGES[codes[i]])) != 0:
            return
        # The way back is in the old language, for anyone who cannot read the new one; so is Esc.
        back = T("Back to {0}").format(LANGUAGES[old])
        self.use_language(codes[i])
        if choose(T("Language"), [T("Keep this language"), back])[0] != 0:
            self.use_language(old)
        self.save()

    def use_language(self, code):
        """Switch to a language code. The menus contain translated texts, so they are made again."""
        self.cfg["lang"] = code
        i18n.use(code)
        self.menus_cache = self.menus()

    def saver_opts(self):
        """Choose the screensaver, and after how many minutes without a key it starts (0 = never).

        If something other than a number was filled in, the old number stays.
        """
        kinds = [k for k, _ in saver.KINDS]
        v = form(
            T("Screensaver"),
            [
                (
                    "radio",
                    "k",
                    "",
                    [T(n) for _, n in saver.KINDS],
                    kinds.index(self.cfg["saver"]) if self.cfg["saver"] in kinds else 0,
                ),
                ("input", "m", T("Start after … idle minutes:"), str(self.cfg["saver_min"]), None),
            ],
            (T("Save"), T("Cancel")),
        )
        if v:
            self.cfg["saver"] = kinds[v["k"]]
            self.cfg["saver_min"] = int(v["m"]) if v["m"].isdigit() else self.cfg["saver_min"]
            self.save()

    def conf_file(self, name, default):
        """Path of a settings file of the user; if it doesn't exist it is first made with the text default.

        The files are only made when they are needed. Texts between @ signs in default are translated here,
        once; after that the file is the user's own and QC doesn't change it.
        """
        p = os.path.join(CONF, name)
        if not os.path.exists(p):
            os.makedirs(CONF, exist_ok=True)
            write_file(p, re.sub(r"@(.+)@", lambda m: T(m[1]), default).encode())
        return p

    def assoc(self):
        """File associations as a list of (mask, command), from the file "assoc".

        Each line is "mask = command"; lines that start with # are comments. It is read again every time, so
        a change works at once. Without the file there are none. A byte that isn't valid text is replaced,
        so one bad character doesn't disable the whole file.
        """
        out = []
        try:
            with open(os.path.join(CONF, "assoc"), encoding="utf-8", errors="replace") as f:
                for l in f:
                    if not l.startswith("#") and "=" in l:
                        # Only the first = counts; the command may have more of them.
                        m, _, c = l.partition("=")
                        out.append((m.strip(), c.strip()))
        except OSError:
            pass
        return out

    def user_menu(self):
        """F2: the user's own menu, read from a plain text file each time.

        defaults.MENU_DEFAULT explains the layout. items is a list of (title, [lines to run]). All lines of
        an item go to the shell together, so variables and "cd" keep working from line to line.
        """
        with open(self.conf_file("menu", MENU_DEFAULT), encoding="utf-8", errors="replace") as f:
            items = []
            for l in f:
                if not l.strip() or l.startswith("#"):
                    continue
                # Indented: belongs to the item above. Before the first item it has no meaning.
                if l[0] in " \t":
                    if items:
                        items[-1][1].append(l.strip())
                else:
                    items.append((l.strip(), []))
        # Title "g  Git status": a letter with a space behind it is a shortcut (letter -> item number).
        # filt=False turns off searching by typing, because those letters are needed here.
        hot = {t[:1].lower(): i for i, (t, _) in enumerate(items) if t[1:2].isspace()}
        i, k = choose(T("User menu"), [t for t, _ in items] + [T("Edit this menu…")], keys=set(hot), filt=False)
        if i is None:
            return
        if k in hot:
            i = hot[k]
        # The extra last line: edit the file itself.
        if i == len(items):
            Editor(self.conf_file("menu", MENU_DEFAULT)).run()
            return
        if not self.need_local():
            return
        line = self.macros("\n".join(items[i][1]))
        if line:
            self.shell(line)

    def macros(self, s):
        """Fill in %f, %s and friends for the user menu. None if the user cancels a question.

          %f  file under the cursor         %F  the same in the other panel, with its whole path
          %s  all chosen files              %{text}  asks for text and fills in the answer
          %d  this folder                   %D  folder of the other panel
          %%  a single % sign

        Every value is quoted for the shell, so a file name can never act as a command.
        """
        c, o = self.cur, self.other

        def q(p, e):
            """Name of entry e, quoted, or '' if there is none. p isn't used.

            A name that starts with "-" gets "./" in front; a program would otherwise take it for an option.
            """
            return shlex.quote("./" + e.name if e.name.startswith("-") else e.name) if e else "''"

        def sub(m):
            """Text for one macro; m is the match of the pattern below, m[1] what follows the first %."""
            t = m[1]
            if t.startswith("{"):
                a = prompt(T("User menu"), t[1:-1].rstrip(" :") + ":", "", "macro")
                if a is None:
                    # A way out of the middle of re.sub(); it is caught just below and never leaves macros().
                    raise KeyboardInterrupt
                return shlex.quote(a)
            if t == "f":
                return q(c, c.entry)
            if t == "s":
                return " ".join(q(c, e) for e in c.chosen())
            if t == "d":
                return shlex.quote(c.path)
            if t == "D":
                return shlex.quote(self.local_path(o.tabs[o.t]))
            if t == "F":
                return shlex.quote(o.full()) if o.fs.local else "''"
            return "%"

        try:
            # After a % either {...} without a } in it, or one of the letters. Any other % stays as it is.
            return re.sub(r"%(\{[^}]*\}|[fsdFD%])", sub, s)
        except KeyboardInterrupt:
            return None

    def jobs(self):
        """Ctrl+B: list of the running jobs; Enter opens the progress window of one of them."""
        run = [j for j in ops.JOBS if not j.finished]
        if not run:
            return message(T("Background tasks"), T("No tasks are running."))
        i, _ = choose(
            T("Background tasks"),
            [
                f"{j.title}  {T('waiting') if j.waiting else format(j.stats()[0], '.0%')}  {fit_mid(j.cur, 40)}"
                for j in run
            ],
        )
        if i is not None:
            ops.watch(run[i])

    def about(self):
        """Name, version and a hint on where to find help."""
        message(
            T("About QC"),
            T(
                "QuickCommander {0}\n\nA file manager in the spirit of\nthe Norton Commander.\n\nF1 shows all keys, Ctrl+K finds every function."
            ).format(__version__),
            width=52,
        )

    def exit(self):
        """F10: quit, after a question if a job is still running or if the user wants that.

        It only sets self.quit; run() then ends by itself and saves the state.
        """
        run = [j for j in ops.JOBS if not j.finished]
        if run:
            if (
                ask(
                    T("Exit"),
                    T("A task is still running ({0}). Abort it and exit?").format(run[0].title),
                    danger=True,
                    focus=1,
                )
                != 0
            ):
                return
            # Ask all jobs to stop, and then give each at most 5 seconds. They remove their temporary files, which
            # wouldn't happen if the program simply stopped. Two loops, so that all of them stop at the same time.
            for j in run:
                j.cancel = True
            for j in run:
                j.join(5)
        elif self.cfg["confirm_exit"] and ask(T("Exit"), T("Exit QuickCommander?")) != 0:
            return
        self.quit = True

    # ---- menus
    def menus(self):
        """The menu bar as data. Ctrl+K searches these same entries.

        A list of (title, items). An item is (text, name of the key, function without arguments), or None for
        a line in between. The name of the key is only shown here; keymap() decides what a key does, so both
        have to be kept in step.
        """

        def side(i):
            """The menu for panel i: the first and the last menu are the same, for the left and right panel."""
            alt = "Alt+F1" if i == 0 else "Alt+F2"
            return (
                # m=m keeps the present value in the function. Without it all functions made in this loop would use
                # the last value, because a variable is only looked up when the function runs.
                [(T(n), "", lambda m=m: self.mode(i, m)) for m, n in MODES]
                + [None]
                + [
                    (T("Sort: {0}").format(T(n)), k, lambda s=s: self.p[i].set_sort(s))
                    for (s, n), k in zip(SORTS, ("Ctrl+F3", "Ctrl+F4", "Ctrl+F5", "Ctrl+F6", "Ctrl+F7"))
                ]
                + [
                    None,
                    (T("Filter…"), "", lambda: self.set_filter(i)),
                    (T("Disk or place…"), alt, lambda: self.drives(i)),
                    (T("SSH connection…"), "", lambda: self.ssh(self.p[i])),
                ]
            )

        return [
            (T("Left"), side(0)),
            (
                T("Files"),
                [
                    (T("User menu"), "F2", self.user_menu),
                    (T("View"), "F3", self.view),
                    (T("View as hex"), "Shift+F3", lambda: self.view(True)),
                    (T("Edit"), "F4", self.edit),
                    (T("New file…"), "Shift+F4", lambda: self.edit(True)),
                    (T("Copy…"), "F5", self.copy),
                    (T("Move…"), "F6", lambda: self.copy(True)),
                    (T("Rename…"), "Shift+F6", lambda: self.copy(True, True)),
                    (T("New folder…"), "F7", self.mkdir),
                    (T("Delete"), "F8", self.delete),
                    (T("Delete permanently"), "Shift+F8", lambda: self.delete(True)),
                    (T("Undo"), "Ctrl+Z", self.undo),
                    (T("Trash") + "…", "Alt+Del", self.trash_screen),
                    None,
                    (T("Pack…"), "Alt+F5", self.pack),
                    (T("Unpack…"), "Alt+F6", self.unpack),
                    (T("Attributes…"), "Ctrl+A", self.attrs),
                    (T("Create link…"), "", self.link),
                    (T("Split…"), "", self.one(tools.split_file)),
                    (T("Join…"), "", self.one(tools.join_files)),
                    ("Checksum…", "", self.tool(tools.checksums)),
                    None,
                    (T("Quit"), "F10", self.exit),
                ],
            ),
            (
                T("Commands"),
                [
                    (T("Find function…"), "Ctrl+K", self.palette),
                    (T("Find files…"), "Alt+F7", self.find),
                    (T("Folder tree"), "Alt+F10", self.ncd),
                    (T("Visited folders"), "Alt+F8", self.dir_history),
                    (T("Favourite folders"), "Ctrl+D", self.hotlist),
                    (T("Command history"), "Alt+F9", self.cmd_menu),
                    (T("Command help"), "?", self.cmd_help),
                    None,
                    (T("Compare folders…"), "", self.compare_dirs),
                    (T("Synchronize folders…"), "", self.sync),
                    (T("Compare files"), "", self.compare_files),
                    ("Git…", "Ctrl+F8", self.git_screen),
                    (T("Multi-rename…"), "Ctrl+N", self.tool(tools.multi_rename)),
                    (T("Disk usage"), "", self.usage),
                    (T("Duplicate files"), "", self.duplicates),
                    None,
                    (T("Select group…"), "+", lambda: self.group("+")),
                    (T("Deselect group…"), "-", lambda: self.group("-")),
                    (T("Invert selection"), "*", lambda: self.group("*")),
                    None,
                    (T("Output screen"), "Ctrl+O", self.user_screen),
                    (T("Shell in this folder"), "Ctrl+G", self.subshell),
                    (T("Root mode on/off"), "Ctrl+X", self.toggle_root),
                    (T("Background tasks"), "Ctrl+B", self.jobs),
                ],
            ),
            (
                T("Options"),
                [
                    (T("Settings…"), "", self.options),
                    (T("Language…"), "", self.language),
                    (T("Colour theme…"), "", self.theme),
                    (T("Set up screensaver…"), "", self.saver_opts),
                    (T("Start screensaver now"), "Shift+F9", self.saver_now),
                    None,
                    (T("Edit user menu"), "", lambda: Editor(self.conf_file("menu", MENU_DEFAULT)).run()),
                    (T("Edit file associations"), "", lambda: Editor(self.conf_file("assoc", ASSOC_DEFAULT)).run()),
                    None,
                    (T("Swap panels"), "Ctrl+U", self.swap),
                    (T("Same folder in other panel"), "Ctrl+E", self.same_dir),
                    (T("Hidden files"), "Alt+.", self.toggle_hidden),
                    (T("New tab"), "Ctrl+T", self.new_tab),
                    (T("Close tab"), "Ctrl+W", self.close_tab),
                    None,
                    (T("System information"), "Ctrl+V", monitor.show),
                    (T("Network overview"), "", lambda: monitor.show(1)),
                    (T("Services and log"), "", lambda: monitor.show(2)),
                    (T("Key overview"), "F1", show_help),
                    (T("About QuickCommander"), "", self.about),
                ],
            ),
            (T("Right"), side(1)),
        ]

    def saver_now(self):
        """Shift+F9: start the screensaver now; if it is set to off, the starry sky."""
        k = self.cfg["saver"]
        saver.run("stars" if k == "off" else k)

    def menu(self, i=None):
        """F9 or a click: open the menu, and run what was chosen.

        i is the menu to open; None = where it was the last time. The function runs after the menu has
        been taken off the screen.
        """
        m = MenuBar(self.menus_cache, *(self.menu_pos if i is None else (i, 0)))
        f = m.run()
        self.menu_pos = (m.m, m.i)
        if f:
            f()

    def palette(self):
        """Ctrl+K: search all functions in the menus by name, and run one.

        rows and fs run in step: the text and key of an item, and its function. This function itself is
        left out.
        """
        rows, fs = [], []
        for t, items in self.menus_cache:
            for it in items:
                if it and it[2] != self.palette:
                    rows.append((f"{t} › {it[0]}", it[1]))
                    fs.append(it[2])
        w = max(swidth(r[0]) for r in rows) + 3
        i, _ = choose(T("Find function"), [f"{fit(a, w)}{b:>9}" for a, b in rows], footer=T("Type to search"))
        if i is not None:
            fs[i]()

    def keymap(self):
        """Key name -> function. Only keys with the same meaning everywhere in the main screen.

        The names come from term.KeyParser: "c-" is Ctrl, "a-" is Alt and "s-" is Shift. Keys that depend on
        the situation (arrows, space, Enter, + - *) are in key(). Several functions have more than one key,
        because not every terminal passes on every combination.
        """

        def srt(s):
            """A function that sorts the active panel by s; as a function, so that s keeps its value."""
            return lambda: self.cur.set_sort(s)

        def other():
            """Tab: go to the other panel, unless one of them is hidden."""
            if self.hide is None:
                self.a = 1 - self.a

        k = {
            "tab": other,
            "btab": other,
            "f1": show_help,
            "f2": self.user_menu,
            "f3": self.view,
            "f4": self.edit,
            "f5": self.copy,
            "f6": lambda: self.copy(True),
            "f7": self.mkdir,
            "f8": self.delete,
            "f9": self.menu,
            "f10": self.exit,
            "s-f1": lambda: self.drives(0),
            "s-f2": lambda: self.drives(1),
            "s-f3": lambda: self.view(True),
            "s-f4": lambda: self.edit(True),
            "s-f5": lambda: self.copy(False, True),
            "s-f6": lambda: self.copy(True, True),
            "s-f8": lambda: self.delete(True),
            "s-del": lambda: self.delete(True),
            "s-f9": self.saver_now,
            "c-f1": lambda: self.zoom(0),
            "c-f2": lambda: self.zoom(1),
            "c-f3": srt("name"),
            "c-f4": srt("ext"),
            "c-f5": srt("time"),
            "c-f6": srt("size"),
            "c-f7": srt("none"),
            "c-f8": self.git_screen,
            "a-f1": lambda: self.drives(0),
            "a-f2": lambda: self.drives(1),
            "a-f5": self.pack,
            "a-f6": self.unpack,
            "a-f7": self.find,
            "a-f8": self.dir_history,
            "c-f": self.dir_history,
            "c-x": self.toggle_root,
            "c-v": monitor.show,
            "a-f9": self.cmd_menu,
            "a-f10": self.ncd,
            "ins": self.insert_key,
            "c-o": self.user_screen,
            "c-u": self.swap,
            "c-r": self.refresh,
            "c-l": lambda: self.other_mode("info"),
            "c-q": lambda: self.other_mode("quick"),
            "c-p": lambda: self.zoom(1 - self.a),
            "c-t": self.new_tab,
            "c-w": self.close_tab,
            "a-pgdn": lambda: self.next_tab(1),
            "a-pgup": lambda: self.next_tab(-1),
            "a-left": lambda: self.cur.travel(-1),
            "a-right": lambda: self.cur.travel(1),
            "c-pgup": lambda: self.cur.up(),
            "c-pgdn": lambda: self.cur.entry and self.enter(),
            "c-\\": self.hotlist,
            "c-d": self.hotlist,
            "c-k": self.palette,
            "c-b": self.jobs,
            "c-a": self.attrs,
            "c-n": self.tool(tools.multi_rename),
            "c-z": self.undo,
            "a-del": self.trash_screen,
            "c-s": self.quicksearch,
            "c-e": self.same_dir,
            "c-g": self.subshell,
            "a-.": self.toggle_hidden,
            "a-enter": self.insert_name,
            "c-j": self.insert_name,
            "c-enter": self.insert_name,
            "a-s-enter": lambda: self.insert_name(True),
            "c-up": lambda: self.cmd_history(1),
            "c-down": lambda: self.cmd_history(-1),
            "a-tab": self.complete,
        }
        return k


def main(argv=None):
    """Start the program. Returns the exit code: 0 = fine, 1 = something wrong, 2 = wrong usage.

    argv is the list of arguments without the name of the program; None = those of this process.
    defaults.USAGE describes the arguments. Everything that can be answered or refused without the
    screen comes first, so that those texts end up normally in the terminal.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    # cwd_file: file to write the last folder to, for the shell function that then goes there; a program
    # can't change the folder of the shell that started it. mode: "-v", "-e", "--saver" or None.
    cwd_file = mode = None
    if args and args[0] == "--cwd-file" and len(args) > 1:
        cwd_file, args = args[1], args[2:]
    if args and args[0] in ("-h", "--help"):
        print(USAGE.format(v=__version__), end="")
        return 0
    if args and args[0] == "--version":
        print(f"QuickCommander {__version__}")
        return 0
    if args and args[0] == "--shell-init":
        print(SHELL_INIT, end="")
        return 0
    if args and args[0] in ("-v", "-e") and len(args) == 2:
        mode, args = args[0], args[1:]
        if mode == "-v" and not os.path.isfile(args[0]):
            print(f"qc: {args[0]}: not a file", file=sys.stderr)
            return 1
        if mode == "-e" and os.path.exists(args[0]) and not os.path.isfile(args[0]):
            print(f"qc: {args[0]}: not a regular file", file=sys.stderr)
            return 1
    elif args == ["--saver"]:
        mode, args = "--saver", []
    # An unknown option or too many folders.
    elif any(a.startswith("-") for a in args) or len(args) > 2:
        print(USAGE.format(v=__version__), end="", file=sys.stderr)
        return 2
    else:
        for a in args:
            if not os.path.isdir(a):
                print(f"qc: {a}: not a folder", file=sys.stderr)
                return 1
    # In a pipe or a script there is no screen and no keyboard.
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("qc: needs a terminal", file=sys.stderr)
        return 1

    def stop(*a):
        """Signal handler: end by way of an exception.

        An exception passes through all "finally" parts, so the state is saved and the terminal is put
        back to normal. By default these signals would end the program on the spot.
        """
        raise SystemExit(1)

    # SIGTERM: asked to stop, for example on shutdown. SIGHUP: the terminal was closed.
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    os.environ["QC_RUNNING"] = "1"  # keeps shells started from QC from starting QC again
    # With -v, -e and --saver the App is only made for the settings, such as language and colours.
    app = App(args if not mode else ())
    failed = None
    ui.start()
    try:
        if mode == "-v":
            Viewer(args[0], args[0]).run()
        elif mode == "-e":
            Editor(args[0]).run()
        elif mode:
            app.saver_now()
        else:
            app.run()
    # -v or -e with a file that can't be read or is too large. Print it after the screen is gone. For the
    # panels every error has been shown already, so there one that gets here is a real mistake.
    except OSError as e:
        if not mode:
            raise
        failed = e
    finally:
        ui.stop()
    if failed:
        print(f"qc: {args[0]}: {failed.strerror or failed}", file=sys.stderr)
        return 1
    # A name can contain bytes that aren't valid text. Python keeps those as "surrogates", and
    # surrogateescape writes the same bytes again.
    if cwd_file:
        with open(cwd_file, "w", errors="surrogateescape") as f:
            f.write(app.cwd())
    return 0
