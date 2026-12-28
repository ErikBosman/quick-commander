"""The main screen: two panels, a command line, the menus and the keys.

App holds the state and turns each key into an action. The work itself is done in the
other modules; most methods here ask what the user wants and then start it.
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
from .panel import MODES, OPT, SORTS, DirTree, Panel, Tab, match
from .term import THEMES, Mouse, Paste, clean, fit, fit_mid, human, swidth, ui
from .vfs import LOCAL
from .viewer import Viewer, fkey_at, fkeys
from .visits import Visits
from .widgets import HISTORY, Edit, MenuBar, ListBox, ask, busy, choose, error, form, message, modal, prompt, remember

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "qc")


class App:
    """State of the whole program: both panels, the command line and the settings."""

    CFG = {
        "lang": "en",
        "theme": "norton",
        "saver": "stars",
        "saver_min": 5,
        "pause": True,
        "trash": True,
        "queue": True,
        "menubar": True,
        "ext_editor": False,
        "confirm_exit": False,
        "hidden": False,
        "dirsfirst": True,
    }

    def __init__(self, paths=()):
        self.cfg, self.hot, self.visits = dict(self.CFG), [], Visits()
        self.root, self.root_seen = None, 0  # the panels' view as root, and when sudo last agreed
        st = {}
        try:
            with open(os.path.join(CONF, "state.json")) as f:
                st = json.load(f)
            self.cfg.update({k: v for k, v in st.get("cfg", {}).items() if type(v) is type(self.CFG.get(k))})
            self.hot = [str(p) for p in st.get("hot", [])]
            self.visits = Visits(st.get("visits"))
            HISTORY.update({k: list(map(str, v)) for k, v in st.get("history", {}).items()})
        except (OSError, ValueError, AttributeError, TypeError, IndexError):
            pass
        i18n.use(self.cfg["lang"])
        OPT["hidden"], OPT["dirsfirst"] = self.cfg["hidden"], self.cfg["dirsfirst"]
        self.p = []
        cwd = os.getcwd()
        for i in (0, 1):
            tabs, active = [], 0
            try:
                s = st["panels"][i]
                for t in s["tabs"]:
                    tab = Tab(LOCAL, str(t["path"]))
                    tab.sort = t["sort"] if t["sort"] in dict(SORTS) else "name"
                    tab.mode = t["mode"] if t["mode"] in dict(MODES) else "full"
                    tab.rev = bool(t["rev"])
                    tabs.append(tab)
                active = min(int(s["active"]), len(tabs) - 1)
            except (KeyError, IndexError, TypeError, ValueError):
                pass
            self.p.append(Panel(tabs or [Tab(LOCAL, cwd)], max(0, active)))
        self.a = 0
        self.p[0].path = os.path.abspath(paths[0]) if paths else cwd
        if len(paths) > 1:
            self.p[1].path = os.path.abspath(paths[1])
        if not self.p[0].is_list:
            self.p[0].mode = "full"
        self.cmd, self.hist_i = Edit(), -1
        self.hide = None
        self.esc = 0
        self.menu_pos = (1, 0)
        self.branch = ("", None)
        self.quit = False
        ui.theme = self.cfg["theme"]
        ops.queue = self.cfg["queue"]
        self.keys = self.keymap()

    # ---- basics
    @property
    def cur(self):
        return self.p[self.a]

    @property
    def other(self):
        return self.p[1 - self.a]

    def save(self):
        """Write settings, history and open tabs to state.json."""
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
            write_file(os.path.join(CONF, "state.json"), json.dumps(st, indent=1).encode())
        except OSError:
            pass

    @staticmethod
    def local_path(t):
        """The nearest real folder: for an archive, the folder that holds it."""
        fs, path = t.fs, t.path
        while type(fs) is not type(LOCAL) and not isinstance(fs, vfs.SudoFS) and fs.parent:
            fs, path = fs.parent[:2]
        return path

    def cwd(self):
        """Where to start programs. A folder only root may enter doesn't work for that."""
        path = self.local_path(self.cur.tabs[self.cur.t])
        return path if os.access(path, os.X_OK) else "/"

    def reload(self, focus=None):
        self.branch = ("", None)
        self.p[self.a].load(focus)
        self.p[1 - self.a].load()

    def cd(self, path, fs=None, focus=None, panel=None):
        """Go to a folder; offers root when it may not be opened."""
        p = panel or self.cur
        if (
            (fs or p.fs) is LOCAL
            and os.path.isdir(path)
            and not os.access(path, os.R_OK | os.X_OK)
            and self.offer_root(p, True)
        ):
            fs = self.root
        try:
            p.cd(path, fs, focus)
            if p.fs is LOCAL:
                self.visits.add(p.path)
            if not p.is_list:
                p.mode = "full"
        except OSError as e:
            error(f"{path}\n\n{e.strerror or e}", T("Cannot open folder"))

    # ---- root
    def become_root(self, p):
        """Show the panel's folder as root. sudo asks for the password on the normal screen."""
        fs = self.root or vfs.SudoFS()
        if not fs.alive():
            self.suspend(fs.connect)
        self.root, self.root_seen = fs, time.monotonic()
        p.fs = fs
        p.load()

    @staticmethod
    def warn_root(reason=""):
        """Say what root can do before switching. "No" is the default, so Enter by reflex is harmless."""
        text = T(
            "As root you can change or delete anything on this computer, even what the system needs. "
            "Deleting skips the trash and is permanent."
        )
        return ask(T("Root mode"), f"{reason}{text}\n\n{T('Continue as root (sudo)?')}", danger=True, focus=1) == 0

    def leave_root(self, p):
        p.fs = LOCAL
        p.load()

    def toggle_root(self):
        c = self.cur
        if c.fs is self.root:
            self.leave_root(c)
        elif c.fs is LOCAL:
            if self.warn_root():
                self.become_root(c)
        else:
            error(T("This only works in ordinary, local folders."))

    def offer_root(self, p, blocked=None):
        """If the user may not write in the panel's folder, ask to go on as root. True = now root."""
        if blocked is None:
            blocked = not os.access(p.path, os.W_OK | os.X_OK)
        if p.fs is not LOCAL or not blocked or os.geteuid() == 0 or not shutil.which(vfs.SudoFS.SUDO):
            return False
        if not self.warn_root(T("A normal user is not allowed to do this here.") + "\n\n"):
            return False
        self.become_root(p)
        return True

    def keep_root(self):
        """sudo forgets the password after a few minutes. Extend that while root is in use."""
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
        finally:
            self.root_seen = time.monotonic()

    def need_local(self, *panels):
        if all(p.fs.local for p in panels or (self.cur,)):
            return True
        error(T("This only works in ordinary, local folders."))
        return False

    # ---- drawing
    def draw(self):
        """Panels, menu bar with clock and running job, command line and function keys."""
        h, w = ui.h, ui.w
        if h < 10 or w < 40:
            ui.put(0, 0, T("Window too small for QC"), "err", w)
            return
        top = 1 if self.cfg["menubar"] else 0
        ph, half = h - 2 - top, w // 2
        for i, p in enumerate(self.p):
            if self.hide == i:
                continue
            p.rect = (top, 0, ph, w) if self.hide is not None else (top, i * half, ph, half if i == 0 else w - half)
            p.draw(i == self.a, self.p[1 - i])
        if top:
            MenuBar.draw_bar(self.menus_cache)
            run = [j for j in ops.JOBS if not j.finished]
            t = time.strftime(f" {i18n.date_format()}  %H:%M ")
            if run:
                f = run[0].stats()[0]
                t = f" » {run[0].title} {f * 100:.0f}%{' +' + str(len(run) - 1) if len(run) > 1 else ''} │" + t
            ui.put(0, w - swidth(t), t, "menu")
        ui.put(h - 2, 0, "", "cmd", w)
        c = self.cur
        if self.branch[0] != c.path:
            self.branch = (c.path, git.branch(c.path) if c.fs.local else None)
        x = 0
        lab = fit_mid(c.fs.label(c.path), w // 3)
        ui.put(h - 2, 0, lab, "cmd")
        x += swidth(lab)
        if self.branch[1]:
            b = f" ({fit(self.branch[1], min(20, len(self.branch[1]))).strip()})"
            ui.put(h - 2, x, b, "cmd")
            x += swidth(b)
        ui.put(h - 2, x, "> ", "cmd")
        focus = c.qs is None and ui.layers[-1] is self
        self.cmd.draw(h - 2, x + 2, w - x - 3, "cmd", focus)
        fkeys(["Help", "Menu", "View", "Edit", "Copy", "Move", "MkDir", "Delete", "PullDn", "Quit"])

    # ---- main loop
    def run(self):
        """Main loop: draw, wait for a key, act. An OSError from any action ends up in a dialog here."""
        self.menus_cache = self.menus()
        ui.layers.append(self)
        for p in self.p:
            p.load()
        try:
            while not self.quit:
                ui.redraw()
                k = ui.getkey(0.3 if any(not j.finished for j in ops.JOBS) else 1)
                try:
                    self.tick()
                    if k is not None:
                        if self.root:
                            self.keep_root()
                        self.key(k)
                except OSError as e:
                    error(e.strerror and f"{e.strerror}: {e.filename or ''}" or e)
        finally:
            self.save()

    def tick(self):
        for j in list(ops.JOBS):
            if j.question:
                ops.serve(j)
            if j.finished:
                ops.JOBS.remove(j)
                self.job_done(j)
        for p in self.p:
            if p.stamp is not None and p.stamp != p._stamp():
                p.load()
        m = self.cfg["saver_min"]
        if m > 0 and self.cfg["saver"] != "off" and time.monotonic() - ui.last_key > m * 60:
            saver.run(self.cfg["saver"])

    def job_done(self, j):
        self.reload()
        if j.error:
            error(j.error, j.title)
        elif j.checked:
            message(j.title, T("Checked and identical to the source: {0}").format(j.checked))

    def start(self, job):
        ops.start(job)
        if job.finished:
            if job in ops.JOBS:
                ops.JOBS.remove(job)
            if not job.cancel and not job.error and not job.skipped:
                self.cur.sel = set()
            self.job_done(job)

    def key(self, k):
        """Decide who gets a key: quick search, tree, quick view, panel, key map, or else the command line."""
        c = self.cur
        if isinstance(k, Mouse):
            return self.mouse(k)
        if isinstance(k, Paste):
            self.cmd.handle(k)
            return
        if k == "resize":
            return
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
            c.qs = None
            if k == "esc":
                return
        esc, self.esc = time.monotonic() - self.esc < 1.5, 0
        if esc and k.isdigit() and len(k) == 1:
            k = "f10" if k == "0" else "f" + k
        elif esc and k in ("tab", "enter"):
            k = "a-" + k
        if k == "esc":
            self.esc = time.monotonic()
            self.cmd.set("")
            return
        empty = not self.cmd.text
        if c.mode == "tree" and empty and c.tree:
            if k == "enter":
                self.cd(c.tree.path, LOCAL, panel=self.other)
                return
            if c.tree.key(k):
                return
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
            if k in ("left", "right") and not (empty and c.mode == "brief"):
                pass
            elif k in ("home", "end") and not empty:
                pass
            elif c.move(k):
                return
            if empty:
                if k == " ":
                    return self.space()
                if k in ("+", "-", "*"):
                    return self.group(k)
            if k.startswith("a-") and len(k) == 3 and k not in self.keys:
                c.qs = ""
                return self.key(k[2])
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
        self.cmd.handle(k)

    def mouse(self, k):
        if k.kind == "down" and k.y == ui.h - 1:
            return self.key(fkey_at(k.x) or "")
        if k.kind == "down" and k.y == 0 and self.cfg["menubar"]:
            for i, (x, t) in enumerate(MenuBar.titles(self.menus_cache)):
                if x <= k.x < x + len(t):
                    return self.menu(i)
            return
        for i, p in enumerate(self.p):
            y, x, h, w = p.rect
            if self.hide == i or not (y <= k.y < y + h and x <= k.x < x + w):
                continue
            if k.kind in ("wheelup", "wheeldown"):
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
                    r = p.tree.top + k.y - p.tree.y
                    if 0 <= r < len(p.tree.rows):
                        p.tree.cur = r
                        self.key("enter" if k.double else "")
                if not p.is_list:
                    return
                if k.y == y + 1 and p.mode != "brief":
                    r = x + w - 1 - k.x
                    return p.set_sort("name" if k.x < x + w - 26 else "size" if r > 15 else "time")
                j = p.hit(k)
                if j is not None:
                    p.cur = j
                    if k.btn == 2 or k.ctrl:
                        p.toggle()
                    elif k.double:
                        self.enter()

    # ---- opening and running
    def enter(self):
        """Enter on a file: go in, run, or open with the program that belongs to it."""
        c, e = self.cur, self.cur.entry
        path = c.full()
        if e.name == "..":
            return c.up()
        if e.isdir:
            return self.cd(path)
        for mask, cmd in self.assoc():
            if match(e.base, mask):
                lp = vfs.materialize(c.fs, path)
                bg = cmd.endswith("&")
                line = cmd.rstrip("& ").replace("%f", shlex.quote(lp))
                return self.detach(["sh", "-c", line]) if bg else self.shell(line)
        if vfs.archive_kind(e.base):
            fs = vfs.open_archive(c.fs, path, (c.fs, c.path, e.name))
            return self.cd("/", fs)
        self.open_default(c.fs, path, e)

    def open_default(self, fs, path, e):
        lp = vfs.materialize(fs, path)
        try:
            with open(lp, "rb") as f:
                head = f.read(4096)
        except OSError as x:
            return error(f"{e.name}: {x.strerror}")
        if fs.local and e.mode & 0o111 and head[:2] in (b"\x7fE", b"#!"):
            return self.shell("./" + shlex.quote(e.base) if "/" not in e.name else shlex.quote(path))
        gui = os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")
        if b"\0" in head and e.ext not in ("prg", "sid") and gui and shutil.which("xdg-open"):
            return self.detach(["xdg-open", lp])
        self.view()

    def detach(self, argv):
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
        """Run fn() on the normal terminal screen."""
        ui.stop()
        old = {s: signal.signal(s, lambda *a: None) for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP)}
        try:
            return fn()
        finally:
            try:  # an interactive shell takes over the terminal
                ttou = signal.signal(signal.SIGTTOU, signal.SIG_IGN)
                os.tcsetpgrp(0, os.getpgrp())
                signal.signal(signal.SIGTTOU, ttou)
            except OSError:
                pass
            if pause:
                self.anykey("\n\x1b[7m" + T(" Press any key to return to QC ") + "\x1b[0m")
            for s, h in old.items():
                signal.signal(s, h)
            ui.resume()

    @staticmethod
    def anykey(text=""):
        sys.stdout.write(text)
        sys.stdout.flush()
        old = termios.tcgetattr(0)
        try:
            tty.setraw(0)
            os.read(0, 64)
        finally:
            termios.tcsetattr(0, termios.TCSADRAIN, old)
            if text:
                print()

    def shell(self, line, pause=None):
        """Run a command on the normal screen: here, on the other computer (SSH), or as root."""
        c = self.cur
        far = c.fs if isinstance(c.fs, vfs.ShellFS) else None

        def go():
            print(f"\x1b[1;36m{clean(c.fs.label(c.path))}\x1b[0m> {clean(line)}", flush=True)
            if far:
                argv = far.tty(f"cd {shlex.quote(c.path)} && {line}")
            else:
                argv = [os.environ.get("SHELL") or "/bin/sh", "-ic", line]
            try:
                r = subprocess.run(argv, cwd=self.cwd()).returncode
                if r > 0:
                    print("\x1b[33m" + T("(exit code {0})").format(r) + "\x1b[0m")
            except OSError as e:
                print(e)

        self.suspend(go, self.cfg["pause"] if pause is None else pause)
        self.reload()

    def execute(self):
        """Run the command line. cd, exit and ? are handled by QC itself."""
        line = self.cmd.text.strip()
        self.cmd.set("")
        self.hist_i = -1
        if not line:
            return
        if line == "?" or line.startswith("? "):
            return self.cmd_help(line[2:].strip())
        remember("cmd", line)
        m = re.fullmatch(r"cd(?:\s+(.*))?", line)
        if m and not re.search(r"[;&|]", line):
            try:
                arg = (shlex.split(m[1] or "") or ["~"])[0]
            except ValueError:
                arg = m[1]
            c = self.cur
            if arg == "-":
                return c.travel(-1)
            if c.fs.local:
                path = os.path.normpath(os.path.join(c.path, os.path.expandvars(os.path.expanduser(arg))))
                if c.fs is LOCAL and not os.path.lexists(path):  # no such folder: try the visited ones
                    path = self.visits.find((m[1] or "").split(), c.path) or path
                return self.cd(path, LOCAL)
            home = getattr(c.fs, "home", "/")
            return self.cd(posixpath.normpath(posixpath.join(c.path, home if arg == "~" else arg)))
        if line in ("exit", "quit"):
            return self.exit()
        self.shell(line)

    def complete(self):
        """Tab completion on the command line. False if there is nothing to complete."""
        c = self.cmd
        left = c.text[: c.pos]
        m = re.search(r"(?:[^\s\\]|\\.)*$", left)
        word = m[0]
        if not word or not self.cur.fs.local:
            return False
        plain = re.sub(r"\\(.)", r"\1", word)
        d, base = os.path.split(plain)
        found = set()
        try:
            for n in os.listdir(os.path.join(self.cur.path, os.path.expanduser(d))):
                if n.startswith(base) and (base.startswith(".") or not n.startswith(".")):
                    full = os.path.join(d, n)
                    isdir = os.path.isdir(os.path.join(self.cur.path, os.path.expanduser(full)))
                    found.add(full + ("/" if isdir else ""))
        except OSError:
            pass
        if m.start() == 0 and "/" not in plain:
            for p in os.environ.get("PATH", "").split(":"):
                try:
                    found |= {n for n in os.listdir(p) if n.startswith(plain)}
                except OSError:
                    pass
        if not found:
            return True
        opts = sorted(found)
        pre = os.path.commonprefix(opts)
        if len(opts) > 1 and len(pre) <= len(plain):
            i, _ = choose(T("Complete"), opts[:500])
            if i is None:
                return True
            opts, pre = [opts[i]], opts[i]
        new = re.sub(r"([^\w@%+=:,./~-])", r"\\\1", pre)
        if len(opts) == 1 and not pre.endswith("/"):
            new += " "
        c.text = left[: m.start()] + new + c.text[c.pos :]
        c.pos = m.start() + len(new)
        return True

    def cmd_history(self, d):
        h = HISTORY.get("cmd", [])
        i = self.hist_i + d
        if -1 <= i < len(h):
            self.hist_i = i
            self.cmd.set(h[i] if i >= 0 else "")

    def insert_name(self, full=False):
        c = self.cur
        names = [c.full(e) if full else e.name for e in c.chosen()] if c.is_list else []
        if names:
            self.cmd.insert(" ".join(map(shlex.quote, names)) + " ")

    def user_screen(self):
        self.suspend(self.anykey)

    def subshell(self):
        c = self.cur
        if isinstance(c.fs, vfs.ShellFS):
            argv = c.fs.tty(f"cd {shlex.quote(c.path)}; exec $SHELL -l")
        else:
            argv = [os.environ.get("SHELL") or "/bin/sh"]

        def go():
            print(T("Type 'exit' to return to QC."))
            subprocess.run(argv, cwd=self.cwd())

        self.suspend(go)
        self.reload()

    # ---- files
    def view(self, hexa=None):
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
            d, i = (1 if r == "next" else -1), c.cur
            while 0 <= i + d < len(c.entries):
                i += d
                if not c.entries[i].isdir:
                    c.cur = i
                    break

    def edit(self, new=False):
        """F4. A file that isn't on the local disk is edited as a copy and then written back."""
        c = self.cur
        if new:
            n = prompt(T("New file"), T("Name:"), "", "file")
            if not n:
                return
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
        lp = (
            path
            if c.fs.local
            else vfs.materialize(c.fs, path)
            if e
            else os.path.join(vfs.tmpdir(), posixpath.basename(path))
        )
        before = os.stat(lp).st_mtime_ns if os.path.exists(lp) else None
        if self.cfg["ext_editor"]:
            ed = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi")
            self.suspend(lambda: subprocess.run(ed + [lp], cwd=self.cwd()))
        else:
            Editor(lp, c.fs.label(path)).run()
        if not c.fs.local and os.path.exists(lp) and os.stat(lp).st_mtime_ns != before:
            st = os.stat(lp)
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
        """F5/F6: ask where to and start a job. here = within the same folder (Shift+F5/F6)."""
        c, o = self.cur, self.other
        es = c.chosen() if c.is_list else []
        if not es:
            return
        verb = T("Move") if move else T("Copy")
        if here:
            es = es[:1] if c.entry and c.entry.name == ".." else [c.entry]
            default = es[0].base
        else:
            default = o.path if o.fs is LOCAL or type(o.fs) is vfs.Results else o.fs.label(o.path)
            if o.fs.local:
                default = default.rstrip("/") + "/"
        n = len(es)
        if n == 1:
            name = es[0].base
            question = T("Move/rename “{0}” to:").format(name) if move else T("Copy “{0}” to:").format(name)
        else:
            question = T("Move {0} items to:").format(n) if move else T("Copy {0} items to:").format(n)
        items = [("input", "to", question, default, None if here else "dest")]
        if not move:
            items.append(("check", "follow", T("Follow links (copy contents)"), False))
        if not (move and here):
            items.append(("check", "verify", T("Check afterwards (compare with the source)"), False))
        v = form(T("Rename") if move and here else verb, items, width=70)
        if not v or not v["to"].strip():
            return
        to = v["to"]
        if move or here:
            self.offer_root(c)
        if not here and to == default:
            self.offer_root(o)
        if not here and not o.fs.local and to == default:
            dfs, dst, into = o.fs, o.path, True
        else:
            local = c.fs.local or to.startswith(("/", "~")) and not here
            if not local and not (here or "/" not in to):
                return error(T("Enter a full path."))
            dfs = LOCAL if local else c.fs
            dst = (
                os.path.normpath(os.path.join(c.path, os.path.expanduser(to)))
                if local
                else posixpath.normpath(posixpath.join(c.path, to))
            )
            t = dfs.stat(dst)
            into = bool(t and t.isdir)
            if not into and (to.endswith("/") or len(es) > 1):
                if ask(verb, T("The folder {0} does not exist. Create it?").format(dst)) != 0:
                    return
                dfs.mkdir(dst)
                into = True
        if not dfs.writable:
            return error(T("The destination is read-only."))
        if move and not c.fs.writable:
            return error(T("The source is read-only; you can copy instead."))
        paths = [c.full(e) for e in es]
        if not dfs.local and dfs is c.fs and not isinstance(dfs, vfs.ShellFS):
            return error(T("Copying or renaming inside an archive is not possible; extract the file first."))
        if move and dfs is c.fs and not dfs.local and not into:
            if dfs.stat(dst):
                return error(T("That name already exists."))
            dfs.rename(paths[0], dst)
            return self.reload(posixpath.basename(dst))
        kind, follow, verify = "move" if move else "copy", v.get("follow", False), v.get("verify", False)
        self.start(ops.Job(kind, c.fs, paths, dfs, dst, follow, into, verify=verify))
        if here:
            self.cur.goto(posixpath.basename(dst))

    def mkdir(self):
        c = self.cur
        self.offer_root(c)
        n = prompt(T("New folder"), T("Name (a/b/c works too):"), "", "mkdir")
        if not n:
            return
        path = c.fs.join(c.path, os.path.expanduser(n) if c.fs.local else n)
        if c.fs.stat(path):
            return error(T("That name already exists."))
        c.fs.begin()
        try:
            c.fs.mkdir(path)
        except BaseException:
            c.fs.rollback()
            raise
        c.fs.commit()
        self.reload(n.strip("/").split("/")[0])

    def delete(self, perm=False):
        """F8: to the trash, or for good if perm is set or there is no trash."""
        c = self.cur
        es = c.chosen() if c.is_list else []
        if not es:
            return
        self.offer_root(c)
        if not c.fs.writable:
            return error(T("This archive type is read-only."))
        perm = perm or not self.cfg["trash"] or not c.fs.local
        names = "\n".join("  " + fit_mid(e.name, 54) for e in es[:6]) + (
            T("\n  … and {0} more").format(len(es) - 6) if len(es) > 6 else ""
        )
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
        nxt = c.cur + 1
        while nxt < len(c.entries) and c.entries[nxt] in es:
            nxt += 1
        focus = c.entries[nxt].name if nxt < len(c.entries) else None
        self.start(ops.Job("delete" if perm else "trash", c.fs, [c.full(e) for e in es]))
        if focus:
            c.goto(focus)

    def undo(self):
        """Ctrl+Z: take back the last time something was deleted, moved or renamed."""
        if not undo.STACK:
            return message(T("Undo"), T("There is nothing to restore."))
        batch = undo.STACK[-1]
        rows = [f"  {fit_mid(was, 64)}" for _, _, was in batch[:8]]
        if len(batch) > 8:
            rows.append(T("\n  … and {0} more").format(len(batch) - 8).strip("\n"))
        what = T("Restore from the trash ({0}):") if batch[0][1] else T("Move or rename back to ({0}):")
        if ask(T("Undo"), what.format(len(batch)) + "\n" + "\n".join(rows), width=74) == 0:
            undo.STACK.remove(batch)
            self.start(ops.Job("undo", LOCAL, [], LOCAL, pairs=batch))

    def trash_screen(self):
        trashbin.show()
        self.reload()

    def dirsize(self, es):
        c = self.cur
        if not c.fs.local:
            return

        def work(task):
            for e in es:
                e.dirsize = tools.tree_size(c.full(e), task)
            return True

        busy(T("Folder size"), work)

    def space(self):
        e = self.cur.entry
        if e and e.isdir and e.name != ".." and e.dirsize is None and e.name not in self.cur.sel:
            self.dirsize([e])
        self.cur.toggle()

    def insert_key(self):
        c = self.cur
        if c.is_list:
            c.toggle()
            c.move("down")

    def group(self, k):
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
        return [e.name for e in self.cur.chosen()] if self.cur.is_list else []

    def find(self):
        """Alt+F7: show the results in a list, or as a panel to work with."""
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
        c = self.cur
        fs = vfs.Results(title, root, names, (c.fs, c.path, c.entry.name if c.entry else None))
        self.cd(root, fs)
        c.sel = set(sel)

    def duplicates(self):
        if self.need_local():
            r = tools.duplicates(self.cur.path)
            if r:
                self.results(T("Duplicate files"), self.cur.path, *r)

    def usage(self):
        if self.need_local():
            p = tools.disk_usage(self.cur.path)
            if p:
                self.cd(p, LOCAL)

    def compare_files(self):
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
        if self.need_local(*self.p):
            j = tools.sync_dirs(self.p[0].path, self.p[1].path)
            if j and j.finished and j in ops.JOBS:
                ops.JOBS.remove(j)
                self.job_done(j)

    def tool(self, fn):
        """Wrap a function that takes (path, names) and refresh afterwards."""

        def go():
            if self.need_local() and self.names():
                r = fn(self.cur.path, self.names())
                self.reload(r if isinstance(r, str) else None)

        return go

    def one(self, fn):
        def go():
            e = self.cur.entry
            if self.need_local() and e and not e.isdir:
                fn(self.cur.full(), self.cwd() if not self.other.fs.local else self.other.path)
                self.reload()

        return go

    def pack(self):
        if self.need_local() and self.names():
            self.reload(
                tools.pack(self.cur.path, self.names(), self.other.path if self.other.fs.local else self.cur.path)
            )

    def unpack(self):
        if self.need_local() and self.names():
            tools.unpack(
                [self.cur.full(e) for e in self.cur.chosen() if not e.isdir],
                self.other.path if self.other.fs.local else self.cur.path,
            )
            self.reload()

    def attrs(self):
        if self.need_local() and self.cur.is_list and self.cur.chosen():
            tools.attributes(self.cur.path, self.cur.chosen())
            self.reload()

    def link(self):
        e = self.cur.entry
        if e and self.need_local(*self.p):
            tools.make_link(self.cur.full(), os.path.join(self.other.path, e.base))
            self.reload()

    # ---- navigation windows
    def drives(self, i=None):
        """Alt+F1/F2: disks, favourites and SSH."""
        p = self.p[self.a if i is None else i]
        home = os.path.expanduser("~")
        rows, dest = [T("Home folder         {0}").format(home)], [home]
        for mp, _, typ in tools.mounts():
            f = LOCAL.free(mp)
            rows.append(T("{0} {1} free  {2}").format(fit(mp, 28), f"{(human(f[0]) if f else ''):>7}", typ))
            dest.append(mp)
        disks = drives.disks()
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
        out = {m: d for d in disks if d["removable"] for f in d["parts"] for m in f["mounts"]}
        rows = ["⏏ " + r if isinstance(t, str) and t in out else "  " + r for r, t in zip(rows, dest)]
        j, k = choose(T("Go to"), rows, keys=("del",), footer=T("Enter go to   Del safely remove ⏏"))
        if j is None:
            return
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
        """Safely remove a disk. The panels leave it first."""
        for p in self.p:
            for t in p.tabs:
                here = self.local_path(t) + "/"
                if any(here.startswith(m + "/") for f in disk["parts"] for m in f["mounts"]):
                    t.fs, t.path, t.cur, t.top = LOCAL, os.path.expanduser("~"), 0, 0
            p.load()
        drives.remove(disk, self.suspend)
        message(T("Safely remove"), T("You can take out the disk now."))

    def git_screen(self):
        if self.need_local():
            gitview.show(self.cur.path, self.suspend)
            self.reload()

    def compare_dirs(self):
        r = tools.compare_dirs(*self.p)
        if r:  # chosen from the list of differences: go there
            p, path = self.p[r[0]], r[1].rstrip("/")
            self.a = r[0]
            full = p.fs.join(p.path, path)
            self.cd(posixpath.dirname(full), p.fs, posixpath.basename(full), panel=p)

    def ssh(self, p=None):
        """Choose a computer, from ~/.ssh/config or used before, and connect the panel to it."""
        p = p or self.cur
        hosts = []
        try:
            with open(os.path.expanduser("~/.ssh/config")) as f:
                for l in f:
                    w = l.split()
                    if w and w[0].lower() == "host":
                        hosts += [h for h in w[1:] if not re.search(r"[*?!]", h)]
        except OSError:
            pass
        rows = list(dict.fromkeys(hosts + HISTORY.get("ssh", [])))
        host = None
        if rows:
            i, _ = choose(T("SSH connection"), rows + [T("Another computer…")])
            if i is None:
                return
            host = rows[i] if i < len(rows) else None
        host = host or prompt(T("SSH connection"), T("user@computer:"))
        if not host:
            return
        fs = vfs.SshFS(host.strip(), (LOCAL, self.local_path(p.tabs[p.t]), None))

        def go():
            print(T("Connecting to {0}…").format(host), flush=True)
            fs.connect()

        self.suspend(go)
        remember("ssh", host.strip())
        self.cd(fs.home, fs, panel=p)

    def hotlist(self):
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
        h = self.visits.ranked(self.cur.path)
        i, _ = choose(T("Visited folders"), h or [T("(empty)")], footer=T("Type to search"))
        if i is not None and h:
            if not os.path.isdir(h[i]):
                del self.visits.d[h[i]]
            self.cd(h[i], LOCAL)

    def cmd_help(self, search=""):
        """Examples of terminal commands. Enter puts one on the command line, to be completed there."""
        rows = commands.available()
        w = max(len(c) for c, _ in rows) + 2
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
            cmd = re.sub(r"\bFILE\b", lambda m: names or m[0], cmd)
            dest = shlex.quote(self.local_path(self.other.tabs[self.other.t]))
            return self.cmd.set(re.sub(r"\bDEST\b", lambda m: dest, cmd))

    def cmd_menu(self):
        h = HISTORY.get("cmd", [])
        i, _ = choose(T("Command history"), h or [T("(empty)")], footer=T("Enter puts it on the command line"))
        if i is not None and h:
            self.cmd.set(h[i])

    def ncd(self):
        t = DirTree(self.cwd())

        class Win:
            def draw(_):
                h, w = ui.h - 4, min(ui.w - 6, 76)
                y, x = 2, (ui.w - w) // 2
                ui.fill(y, x, h, w, "panel")
                ui.shadow(y, x, h, w)
                ui.frame(y, x, h, w, "frame", T("Folder tree — type to search, Enter goes there"), "title.on")
                t.draw(y + 1, x + 1, h - 2, w - 2, True)

        def loop(k):
            if k in ("esc", "f10"):
                return False
            if k == "enter":
                return True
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
        c = self.cur
        t = Tab(c.fs, c.path)
        t.sort, t.rev, t.mode = c.sort, c.rev, c.mode
        c.tabs.insert(c.t + 1, t)
        c.t += 1
        c.load()

    def close_tab(self):
        c = self.cur
        if len(c.tabs) > 1:
            del c.tabs[c.t]
            c.t = min(c.t, len(c.tabs) - 1)
            c.entries = []
            c.load()

    def next_tab(self, d):
        c = self.cur
        name = c.entry.name if c.entry else None
        c.tabs[c.t].back_name = name
        c.t = (c.t + d) % len(c.tabs)
        c.entries = []
        c.load(getattr(c.tabs[c.t], "back_name", None))

    def mode(self, i, m):
        p = self.p[i]
        p.mode = "full" if p.mode == m and m not in ("full", "brief", "long") else m
        if not self.cur.is_list and m in ("info", "quick") and self.other.is_list:
            self.a = 1 - self.a

    def other_mode(self, m):
        self.mode(1 - self.a if self.cur.is_list else self.a, m)

    def set_filter(self, i):
        p = self.p[i]
        m = prompt(T("Filter"), T("Show only (e.g. *.py;*.md, empty = all):"), p.mask, "mask")
        if m is not None:
            p.mask = "" if m == "*" else m
            p.load()

    def swap(self):
        self.p.reverse()

    def same_dir(self):
        c, o = self.cur, self.other
        self.cd(c.path, c.fs, panel=o)

    def toggle_hidden(self):
        OPT["hidden"] = not OPT["hidden"]
        self.reload()

    def zoom(self, i):
        self.hide = None if self.hide is not None else i
        if self.hide == self.a:
            self.a = 1 - self.a

    def refresh(self):
        for p in self.p:
            p.quick = p.tree = None
        ui.scr.clearok(True)
        self.reload()

    def quicksearch(self):
        if self.cur.is_list:
            self.cur.qs = ""

    # ---- options
    def options(self):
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
                    T("F4 uses $EDITOR ({0})").format(os.environ.get("EDITOR", "vi")),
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
            autostart.enable(auto)

    def theme(self):
        names, old = list(THEMES), ui.theme
        i, _ = choose(T("Colour theme"), [T(THEMES[n][0]) for n in names], names.index(old))
        if i is not None:
            ui.set_theme(names[i])
            self.save()

    def language(self):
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
        self.cfg["lang"] = code
        i18n.use(code)
        self.menus_cache = self.menus()

    def saver_opts(self):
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
        p = os.path.join(CONF, name)
        if not os.path.exists(p):
            os.makedirs(CONF, exist_ok=True)
            write_file(p, re.sub(r"@(.+)@", lambda m: T(m[1]), default).encode())
        return p

    def assoc(self):
        out = []
        try:
            with open(os.path.join(CONF, "assoc"), encoding="utf-8", errors="replace") as f:
                for l in f:
                    if not l.startswith("#") and "=" in l:
                        m, _, c = l.partition("=")
                        out.append((m.strip(), c.strip()))
        except OSError:
            pass
        return out

    def user_menu(self):
        """F2: the user's own menu, read from a plain text file each time."""
        with open(self.conf_file("menu", MENU_DEFAULT), encoding="utf-8", errors="replace") as f:
            items = []
            for l in f:
                if not l.strip() or l.startswith("#"):
                    continue
                if l[0] in " \t":
                    if items:
                        items[-1][1].append(l.strip())
                else:
                    items.append((l.strip(), []))
        hot = {t[:1].lower(): i for i, (t, _) in enumerate(items) if t[1:2].isspace()}
        i, k = choose(T("User menu"), [t for t, _ in items] + [T("Edit this menu…")], keys=set(hot), filt=False)
        if i is None:
            return
        if k in hot:
            i = hot[k]
        if i == len(items):
            Editor(self.conf_file("menu", MENU_DEFAULT)).run()
            return
        if not self.need_local():
            return
        line = self.macros("\n".join(items[i][1]))
        if line:
            self.shell(line)

    def macros(self, s):
        """Fill in %f, %s and friends for the user menu. None if the user cancels a question."""
        c, o = self.cur, self.other

        def q(p, e):
            return shlex.quote("./" + e.name if e.name.startswith("-") else e.name) if e else "''"

        def sub(m):
            t = m[1]
            if t.startswith("{"):
                a = prompt(T("User menu"), t[1:-1].rstrip(" :") + ":", "", "macro")
                if a is None:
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
            return re.sub(r"%(\{[^}]*\}|[fsdFD%])", sub, s)
        except KeyboardInterrupt:
            return None

    def jobs(self):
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
        message(
            T("About QC"),
            T(
                "QuickCommander {0}\n\nA file manager in the spirit of\nthe Norton Commander.\n\nF1 shows all keys, Ctrl+K finds every function."
            ).format(__version__),
            width=52,
        )

    def exit(self):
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
            for j in run:
                j.cancel = True
            for j in run:
                j.join(5)
        elif self.cfg["confirm_exit"] and ask(T("Exit"), T("Exit QuickCommander?")) != 0:
            return
        self.quit = True

    # ---- menus
    def menus(self):
        """The menu bar as data. Ctrl+K searches these same entries."""

        def side(i):
            alt = "Alt+F1" if i == 0 else "Alt+F2"
            return (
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
        k = self.cfg["saver"]
        saver.run("stars" if k == "off" else k)

    def menu(self, i=None):
        m = MenuBar(self.menus_cache, *(self.menu_pos if i is None else (i, 0)))
        f = m.run()
        self.menu_pos = (m.m, m.i)
        if f:
            f()

    def palette(self):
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
        """Key name -> function. Only keys with the same meaning everywhere in the main screen."""

        def srt(s):
            return lambda: self.cur.set_sort(s)

        def other():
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
    args = list(sys.argv[1:] if argv is None else argv)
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
    elif args == ["--saver"]:
        mode, args = "--saver", []
    elif any(a.startswith("-") for a in args) or len(args) > 2:
        print(USAGE.format(v=__version__), end="", file=sys.stderr)
        return 2
    else:
        for a in args:
            if not os.path.isdir(a):
                print(f"qc: {a}: not a folder", file=sys.stderr)
                return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("qc: needs a terminal", file=sys.stderr)
        return 1

    def stop(*a):
        raise SystemExit(1)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    os.environ["QC_RUNNING"] = "1"  # keeps shells started from QC from starting QC again
    app = App(args if not mode else ())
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
    finally:
        ui.stop()
    if cwd_file:
        with open(cwd_file, "w", errors="surrogateescape") as f:
            f.write(app.cwd())
    return 0
