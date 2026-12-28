"""Tools: find, compare, synchronize, rename, pack, and so on.

Each tool first asks with a dialog and then does its work in busy(), which keeps the
screen alive and lets Esc stop it.
"""

import grp
import hashlib
import os
import pwd
import re
import shutil
import stat
import subprocess
import tarfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

from . import ops, undo
from .i18n import T
from .panel import OPT, date, match, natural, owner
from .term import commas, fit, fit_mid, human, swidth, ui
from .vfs import LOCAL
from .viewer import Viewer
from .widgets import ask, busy, choose, error, form, message, modal, prompt


def view_text(title, text, lang=None):
    Viewer(title, data=text.encode("utf-8", "surrogateescape"), lang=lang, start_hex=False).run()


# ---------------------------------------------------------------- find


def _size(s):
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([kmgt]?)b?\s*", s.lower())
    if not m:
        raise ValueError(T("invalid size: {0}").format(s))
    return float(m[1].replace(",", ".")) * 1024 ** " kmgt".index(m[2] or " ")


def contains(path, rx):
    with open(path, "rb") as f:
        tail = b""
        while b := f.read(1 << 20):
            if rx.search(tail + b):
                return True
            tail = b[-512:]
    return False


def find(start):
    """(start folder, [relative paths]) or None"""
    v = form(
        T("Find files"),
        [
            ("input", "dir", T("Search in:"), start, "searchdir"),
            ("input", "mask", T("Name (wildcards, ; separates several):"), "*", "mask"),
            ("input", "text", T("Contains text (empty = don't search):"), "", "search"),
            ("checks", [("case", T("Case sensitive"), False), ("re", "Regex", False)]),
            ("input", "min", T("At least this size (e.g. 10M, empty = any):"), "", None),
            ("input", "days", T("Modified in the last … days (empty = any):"), "", None),
            (
                "checks",
                [
                    ("hidden", T("Hidden"), OPT["hidden"]),
                    ("dirs", T("Folders too"), True),
                    ("xdev", T("One disk"), False),
                ],
            ),
        ],
        (T("Search"), T("Cancel")),
        focus=1,
    )
    if not v:
        return None
    root = os.path.abspath(os.path.expanduser(v["dir"]))
    try:
        minsize = _size(v["min"]) if v["min"].strip() else 0
        since = time.time() - float(v["days"].replace(",", ".")) * 86400 if v["days"].strip() else 0
        rx = re.compile((v["text"] if v["re"] else re.escape(v["text"])).encode(), 0 if v["case"] else re.I)
    except (ValueError, re.error) as e:
        error(e)
        return None
    if not os.path.isdir(root):
        error(T("{0} is not a folder.").format(root))
        return None
    mask = v["mask"].strip() or "*"
    if not re.search(r"[*?\[]", mask):
        mask = ";".join(f"*{m.strip()}*" for m in mask.split(";"))
    out = []

    def work(task):
        dev = os.lstat(root).st_dev
        for d, dirs, files in os.walk(root):
            if not v["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            if v["xdev"]:
                dirs[:] = [n for n in dirs if os.lstat(os.path.join(d, n)).st_dev == dev]
            if d == "/":
                dirs[:] = [n for n in dirs if n not in ("proc", "sys")]
            names = files + (dirs if v["dirs"] and not v["text"] and not minsize else [])
            task.status(T("{0} found — {1}").format(len(out), d))
            for n in names:
                if (n.startswith(".") and not v["hidden"]) or not match(n, mask):
                    continue
                p = os.path.join(d, n)
                try:
                    st = os.lstat(p)
                    if st.st_size < minsize or st.st_mtime < since:
                        continue
                    if v["text"]:
                        if not stat.S_ISREG(st.st_mode):
                            continue
                        task.status(T("{0} found — {1}").format(len(out), p))
                        if not contains(p, rx):
                            continue
                except OSError:
                    continue
                out.append(os.path.relpath(p, root))
        return True

    done = busy(T("Search"), work)
    if not out:
        message(T("Search"), T("Nothing found.") if done else T("Search stopped; nothing found yet."))
        return None
    out.sort(key=natural)
    return root, out


# ---------------------------------------------------------------- compare


def same_content(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        while True:
            x, y = f.read(1 << 20), g.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def compare_dirs(left, right):
    v = form(
        T("Compare folders"),
        [
            ("text", T("Files that differ are selected in both panels.")),
            (
                "radio",
                "m",
                "",
                [
                    T("Date and size (select the newest)"),
                    T("Size only"),
                    T("Full contents"),
                    T("Full contents, with all subfolders (gives a list)"),
                ],
                0,
            ),
        ],
    )
    if not v:
        return
    if v["m"] == 3:
        return compare_trees(left, right)

    def work(task):
        a = {e.name: e for e in left.entries if not e.isdir}
        b = {e.name: e for e in right.entries if not e.isdir}
        sa, sb = set(a) - set(b), set(b) - set(a)
        if v["m"] == 2:
            same = [n for n in set(a) & set(b) if a[n].size == b[n].size]
            x, y = both_sums(left, right, same, task)
        for n in set(a) & set(b):
            task.status(n)
            if v["m"] == 2:
                if n not in x or x[n] != y.get(n):
                    sa.add(n)
                    sb.add(n)
                continue
            d = a[n].mtime - b[n].mtime
            if v["m"] == 0:
                if d > 2 or (abs(d) <= 2 and a[n].size != b[n].size):
                    sa.add(n)
                if d < -2 or (abs(d) <= 2 and a[n].size != b[n].size):
                    sb.add(n)
            elif a[n].size != b[n].size:
                sa.add(n)
                sb.add(n)
        return sa, sb

    r = busy(T("Compare"), work)
    if r:
        left.sel, right.sel = r
        if not r[0] and not r[1]:
            message(T("Compare"), T("The files in both folders are the same."))


def both(left, right, fn):
    """fn for both sides; at the same time if another computer does part of the work."""
    with ThreadPoolExecutor(1 if left.fs.local and right.fs.local else 2) as pool:
        a, b = pool.submit(fn, left), pool.submit(fn, right)
        return a.result(), b.result()


def both_sums(left, right, names, task):
    return both(left, right, lambda p: p.fs.sums(p.path, names, task.status))


def differences(left, right, task):
    """(list of (what, relative path), number of equal files, their size) for two whole trees."""
    a, b = both(left, right, lambda p: p.fs.tree(p.path, task.status))
    names = [n for n in a if a[n] == b.get(n) and a[n][0] == "f"]  # only these need reading
    x, y = both_sums(left, right, names, task)
    out = []
    for n in sorted(set(a) | set(b), key=natural):
        if n not in b:
            out.append(("left", n))
        elif n not in a:
            out.append(("right", n))
        elif a[n][0] == "unreadable" or b[n][0] == "unreadable":
            out.append(("unreadable", n))
        elif a[n] != b[n]:
            out.append(("different", n))
        elif a[n][0] == "f" and (n not in x or n not in y):
            out.append(("unreadable", n))
        elif x.get(n) != y.get(n):
            out.append(("different", n))
    good = [n for n in names if n in x and x[n] == y.get(n)]
    return out, len(good), sum(a[n][1] for n in good)


def compare_trees(left, right):
    """Is a backup complete? Compare everything, also over SSH. (side, path) to go to, or None."""
    r = busy(T("Compare"), lambda task: differences(left, right, task))
    if not r:
        return None
    diff, n, size = r
    good = T("{0} files have the same contents ({1}).").format(commas(n), human(size))
    if not diff:
        message(T("Compare"), T("Everything is the same.") + "\n" + good)
        return None
    word = {
        "left": T("only left"),
        "right": T("only right"),
        "different": T("different"),
        "unreadable": T("unreadable"),
    }
    w = max(map(swidth, word.values())) + 2
    rows = [fit(word[k], w) + n for k, n in diff]
    i, _ = choose(T("Differences: {0}").format(len(rows)), rows, footer=good + "  " + T("Enter go to"))
    return None if i is None else (int(diff[i][0] == "right"), diff[i][1])


def compare_files(a, b):
    r = busy(T("Compare"), lambda t: subprocess.run(["diff", "-u", "--", a, b], capture_output=True))
    if not r:
        return
    if r.returncode == 0:
        message(T("Compare"), T("The files are identical."))
    elif r.returncode > 1:
        error(r.stderr.decode("utf-8", "replace"))
    else:
        view_text(f"{os.path.basename(a)} ↔ {os.path.basename(b)}", r.stdout.decode("utf-8", "surrogateescape"), "diff")


# ---------------------------------------------------------------- synchronize


class SyncWin:
    """List of differences, where the direction can be changed for each file."""

    SYM = {">": "-->", "<": "<--", "=": " = ", "?": " ≠ ", "x": " ✗ ", "X": " ✗ ", "-": " · "}

    def __init__(self, a, b, items):
        self.a, self.b, self.items = a, b, items
        self.cur = self.top = 0

    def draw(self):
        h, w = ui.h, ui.w
        ui.fill(0, 0, h, w, "panel")
        ui.frame(0, 0, h - 1, w, "frame", T("Synchronize folders"), "title.on")
        half = (w - 9) // 2
        ui.put(1, 2, fit_mid(self.a, half), "head")
        ui.put(1, 6 + half, fit_mid(self.b, half), "head")
        n = self.n = h - 5
        self.top = max(0, min(self.top, self.cur, max(0, len(self.items) - n)))
        if self.cur >= self.top + n:
            self.top = self.cur - n + 1
        for r in range(n):
            i = self.top + r
            if i >= len(self.items):
                break
            rel, l, rr, act = self.items[i]
            st = (
                "cur"
                if i == self.cur
                else {">": "exec", "<": "link", "x": "bad", "X": "bad", "?": "sel"}.get(act, "dim")
            )

            def cell(s):
                return fit(rel, half - 27) + f" {human(s.st_size):>8} {date(s.st_mtime, True)}" if s else ""

            ui.put(2 + r, 1, " " + fit(cell(l), half) + self.SYM[act] + " " + fit(cell(rr), half), st, w - 2)
        cnt = {k: sum(i[3] == k for i in self.items) for k in "><xX?"}
        ui.put(
            h - 3,
            2,
            T(" --> {0}   <-- {1}   delete {2}   undecided {3} ").format(
                cnt[">"], cnt["<"], cnt["x"] + cnt["X"], cnt["?"]
            ),
            "head",
        )
        ui.put(
            h - 1, 0, T(" Space/←/→ direction   - skip   Del delete   F3 difference   Enter run   Esc back"), "bar", w
        )

    def loop(self, k):
        n = len(self.items)
        it = self.items[self.cur]
        if k in ("esc", "f10"):
            return False
        if k == "enter":
            return True
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            d = {"up": -1, "down": 1, "pgup": -self.n, "pgdn": self.n, "home": -n, "end": n}[k]
            self.cur = max(0, min(n - 1, self.cur + d))
        elif k == "right" and it[1]:
            it[3] = ">"
        elif k == "left" and it[2]:
            it[3] = "<"
        elif k == "-":
            it[3] = "-"
        elif k == "del":  # x: delete right, X: delete left
            if not (it[1] and it[2]):
                it[3] = "X" if it[1] else "x"
        elif k == " ":
            opts = [c for c, ok in ((">", it[1]), ("<", it[2]), ("-", True)) if ok]
            it[3] = opts[(opts.index(it[3]) + 1) % len(opts)] if it[3] in opts else opts[0]
            self.cur = min(n - 1, self.cur + 1)
        elif k == "f3" and it[1] and it[2]:
            compare_files(os.path.join(self.a, it[0]), os.path.join(self.b, it[0]))
        return None


def sync_dirs(a, b):
    """Compare two folders, let the user adjust the plan, then carry it out as one job."""
    v = form(
        T("Synchronize folders"),
        [
            ("text", T("Left:  {0}\nRight: {1}").format(a, b)),
            (
                "radio",
                "dir",
                T("Direction:"),
                [
                    T("Both ways (newest wins)"),
                    T("Left → right (mirror, deletes on the right)"),
                    T("Right → left (mirror, deletes on the left)"),
                ],
                0,
            ),
            ("check", "content", T("Compare contents instead of dates"), False),
            ("check", "hidden", T("Include hidden files"), OPT["hidden"]),
        ],
        (T("Compare"), T("Cancel")),
        width=70,
    )
    if not v:
        return None
    ra, rb = os.path.realpath(a), os.path.realpath(b)
    if ra == rb or ra.startswith(rb.rstrip("/") + "/") or rb.startswith(ra.rstrip("/") + "/"):
        return error(T("The folders are the same, or one is inside the other."))

    def scan(root, task):
        out = {}

        def fail(e):
            raise e  # an incomplete list would delete files wrongly

        for d, dirs, files in os.walk(root, onerror=fail):
            if not v["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            task.status(d)
            for n in files:
                if v["hidden"] or not n.startswith("."):
                    p = os.path.join(d, n)
                    st = os.lstat(p)
                    if stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
                        out[os.path.relpath(p, root)] = st
        return out

    def work(task):
        l, r, items = scan(a, task), scan(b, task), []
        for rel in sorted(set(l) | set(r), key=natural):
            x, y = l.get(rel), r.get(rel)
            if x and y:
                d = x.st_mtime - y.st_mtime
                if v["content"]:
                    task.status(rel)
                    if x.st_size == y.st_size and same_content(os.path.join(a, rel), os.path.join(b, rel)):
                        continue
                elif abs(d) <= 2 and x.st_size == y.st_size:
                    continue
                act = (">" if d > 2 else "<" if d < -2 else "?") if v["dir"] == 0 else "><"[v["dir"] - 1]
            elif x:
                act = "X" if v["dir"] == 2 else ">"
            else:
                act = "x" if v["dir"] == 1 else "<"
            items.append([rel, x, y, act])
        return items

    items = busy(T("Compare"), work)
    if items is None:
        return None
    if not items:
        return message(T("Synchronize"), T("The folders are already the same."))
    win = SyncWin(a, b, items)
    if not modal(win, win.loop):
        return None
    pairs = []
    for rel, _, _, act in items:
        l, r = os.path.join(a, rel), os.path.join(b, rel)
        pair = {">": (l, r), "<": (r, l), "x": (None, r), "X": (None, l)}.get(act)
        if pair:
            pairs.append(pair)
    nd = sum(p[0] is None for p in pairs)
    if (
        not pairs
        or ask(
            T("Synchronize"),
            T("Copy {0} files and move {1} to the trash?").format(len(pairs) - nd, nd),
            danger=bool(nd),
        )
        != 0
    ):
        return None
    return ops.start(ops.Job("sync", LOCAL, [], LOCAL, pairs=pairs))


# ---------------------------------------------------------------- rename


def new_names(names, v):
    """Work out the new names for a rename mask."""
    rx = None
    if v["find"]:
        rx = re.compile(v["find"] if v["re"] else re.escape(v["find"]), 0 if v["case"] else re.I)
    rep = v["repl"] if v["re"] else v["repl"].replace("\\", "\\\\")
    start, width = int(v["start"] or 1), len(v["start"] or "1")
    out = []
    for i, n in enumerate(names):
        root, _, ext = n.rpartition(".")
        if not root:
            root, ext = n, ""
        if rx:
            root = rx.sub(rep, root)

        def sub(m):
            t = m[1]
            if t == "N":
                return root
            if t == "E":
                return ext
            if t == "C":
                return str(start + i).zfill(width)
            if t == "D":
                return time.strftime("%Y-%m-%d")
            a, _, b = t[1:].partition("-")
            return root[int(a) - 1 : int(b) if b else (len(root) if "-" in t else int(a))]

        s = re.sub(r"\[(N\d+(?:-\d*)?|[NECD])\]", sub, v["mask"])
        if not ext and s.endswith("."):
            s = s[:-1]
        s = [s, s.lower(), s.upper(), s[:1].upper() + s[1:].lower()][v["mode"]]
        out.append(s)
    return out


def multi_rename(path, names):
    v = {"mask": "[N].[E]", "find": "", "repl": "", "start": "1", "mode": 0, "re": False, "case": False}
    while True:
        v = form(
            T("Rename: ") + (names[0] if len(names) == 1 else T("{0} items").format(len(names))),
            [
                ("text", T("[N] name  [N1-3] part of name  [E] extension\n[C] counter  [D] date")),
                ("input", "mask", T("Mask:"), v["mask"], "rename"),
                ("input", "find", T("Find in name:"), v["find"], None),
                ("input", "repl", T("Replace with:"), v["repl"], None),
                ("checks", [("re", "Regex", v["re"]), ("case", T("Case sensitive"), v["case"])]),
                ("input", "start", T("Counter starts at (001 = three digits):"), v["start"], None),
                (
                    "radio",
                    "mode",
                    T("Letters:"),
                    [T("Unchanged"), T("lower case"), T("UPPER CASE"), T("First capital")],
                    v["mode"],
                ),
            ],
            (T("Preview"), T("Cancel")),
        )
        if not v:
            return False
        try:
            new = new_names(names, v)
        except (ValueError, re.error, IndexError) as e:
            error(T("Invalid input: {0}").format(e))
            continue
        todo = [(a, b) for a, b in zip(names, new) if a != b]
        moved = {a for a, _ in todo}
        bad = {
            b
            for _, b in todo
            if not b
            or "/" in b
            or "\0" in b
            or b in (".", "..")
            or new.count(b) > 1
            or (os.path.lexists(os.path.join(path, b)) and b not in moved)
        }
        w = min(34, max(map(len, names)))
        rows = [
            f"{fit(a, w)}  →  {b}" + (T("   ← clashes or is invalid") if a != b and b in bad else "")
            for a, b in zip(names, new)
        ]
        i, _ = choose(T("Preview"), rows, footer=T("Enter = run, Esc = adjust"), filt=False)
        if i is None:
            continue
        if bad:
            error(T("Some names are duplicate, already exist or are invalid. Adjust the mask."))
            continue
        # in two steps, so that a→b and b→a work together
        done, ready = [], []
        try:
            for k, (a, _) in enumerate(todo):
                t = f".qc-rename-{os.getpid()}-{k}"
                os.rename(os.path.join(path, a), os.path.join(path, t))
                done.append((t, a))
            for (t, a), (_, b) in zip(list(done), todo):
                os.rename(os.path.join(path, t), os.path.join(path, b))
                done.remove((t, a))
                ready.append((os.path.join(path, b), None, os.path.join(path, a)))
        except OSError as e:
            for t, a in done:
                os.rename(os.path.join(path, t), os.path.join(path, a))
            error(T("Renaming failed: {0}").format(e))
        undo.add(ready)
        return True


# ---------------------------------------------------------------- pack / unpack

PACK = ["zip", "tar.gz", "tar.xz", "tar.zst", "tar", "7z"]


def pack(path, names, dst):
    base = names[0] if len(names) == 1 else os.path.basename(path) or T("archive")
    kinds = [p for p in PACK if p != "7z" or shutil.which("7z")]
    v = form(
        T("Pack"),
        [
            ("text", T("{0} item(s) from {1}").format(len(names), path)),
            ("input", "name", T("Archive (without extension):"), os.path.join(dst, base), None),
            ("radio", "k", T("Type:"), kinds, 0),
        ],
    )
    if not v or not v["name"]:
        return None
    kind = kinds[v["k"]]
    out = os.path.join(path, os.path.expanduser(v["name"]))
    if not out.endswith("." + kind):
        out += "." + kind
    if (
        os.path.lexists(out)
        and ask(T("Pack"), T("{0} already exists. Overwrite?").format(out), danger=True, focus=1) != 0
    ):
        return None
    tmp = os.path.join(os.path.dirname(out), f".qc-{os.getpid()}.{kind}")

    def work(task):
        try:
            if kind == "7z":
                p = subprocess.Popen(
                    ["7z", "a", "-bd", "-spd", "--", tmp] + [f"./{n}" for n in names],
                    cwd=path,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                try:
                    while p.poll() is None:
                        task.status(f"7z: {human(os.path.getsize(tmp)) if os.path.exists(tmp) else ''}")
                        time.sleep(0.1)
                finally:
                    if p.poll() is None:
                        p.kill()
                        p.wait()
                if p.returncode > 1:
                    raise OSError(T("7z returned error code {0}").format(p.returncode))
            elif kind == "zip":
                with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:

                    def add(rel):
                        p = os.path.join(path, rel)
                        task.status(rel)
                        if p == tmp:
                            return
                        if os.path.isdir(p) and not os.path.islink(p):
                            z.write(p, rel)
                            for n in sorted(os.listdir(p)):
                                add(os.path.join(rel, n))
                        elif os.path.isfile(p):
                            z.write(p, rel)

                    for n in names:
                        add(n)
            else:

                def flt(i):
                    task.status(i.name)
                    return None if os.path.join(path, i.name) == tmp else i

                with tarfile.open(tmp, "w:" + kind.partition(".")[2]) as t:
                    for n in names:
                        t.add(os.path.join(path, n), n, filter=flt)
            os.replace(tmp, out)
            return True
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    return os.path.basename(out) if busy(T("Pack"), work) else None


def unpack(files, dst):
    v = form(
        T("Unpack"),
        [
            ("text", T("{0} archive(s)").format(len(files))),
            ("input", "dir", T("To:"), dst, "dir"),
            ("check", "sub", T("Each in its own folder"), True),
        ],
    )
    if not v or not v["dir"]:
        return False

    def work(task):
        for f in files:
            d = os.path.join(os.path.dirname(f), os.path.expanduser(v["dir"]))
            if v["sub"]:
                d = os.path.join(d, re.sub(r"(\.tar)?\.[^.]+$", "", os.path.basename(f)))
                n, base = 2, d
                while os.path.lexists(d):
                    d, n = f"{base} ({n})", n + 1
            os.makedirs(d, exist_ok=True)
            task.status(f)
            low = f.lower()
            if re.search(r"\.(tar(\.\w+)?|tgz|tbz2?|txz|tzst)$", low):
                with tarfile.open(f) as t:
                    for m in t:
                        task.status(m.name)
                        if not v["sub"] and os.path.lexists(os.path.join(d, m.name)) and not m.isdir():
                            raise OSError(T("{0} already exists; unpack into its own folder").format(m.name))
                        t.extract(m, d, filter="data")
            elif zipfile.is_zipfile(f):
                with zipfile.ZipFile(f) as z:
                    for i in z.infolist():
                        task.status(i.filename)
                        if not v["sub"] and not i.is_dir() and os.path.lexists(os.path.join(d, i.filename)):
                            raise OSError(T("{0} already exists; unpack into its own folder").format(i.filename))
                        z.extract(i, d)
            elif shutil.which("7z"):
                r = subprocess.run(
                    ["7z", "x", "-aos", "-p", "-o" + d, "--", f],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
                if r.returncode > 1:
                    raise OSError(r.stderr.strip()[-300:] or T("7z: extraction failed"))
            else:
                raise OSError(T("unknown archive type (install 7zip)"))
        return True

    busy(T("Unpack"), work)
    return True


# ---------------------------------------------------------------- split / join


def split_file(path, dst):
    size = os.path.getsize(path)
    v = form(
        T("Split file"),
        [
            ("text", T("{0} ({1} bytes)").format(os.path.basename(path), commas(size))),
            ("input", "n", T("Size per part (e.g. 100M, 1440K):"), "100M", "split"),
            ("input", "dir", T("To folder:"), dst, "dir"),
        ],
    )
    if not v:
        return
    try:
        n = int(_size(v["n"]))
        parts = -(-size // n)
        if not 1 < parts <= 999:
            raise ValueError(T("that makes {0} parts (2 to 999 is possible)").format(parts))
    except (ValueError, ZeroDivisionError) as e:
        return error(e)
    base = os.path.join(os.path.expanduser(v["dir"]), os.path.basename(path))
    if any(os.path.lexists(f"{base}.{i:03}") for i in range(1, parts + 1)):
        return error(T("Parts with this name already exist."))

    def work(task):
        with open(path, "rb") as f:
            for i in range(1, parts + 1):
                with open(f"{base}.{i:03}", "xb") as g:
                    left = n
                    while left and (b := f.read(min(left, 1 << 20))):
                        g.write(b)
                        left -= len(b)
                        task.status(T("Part {0} of {1}").format(i, parts))
        return True

    if busy(T("Split"), work):
        message(T("Split"), T("{0} parts created.").format(parts))


def join_files(path, dst):
    base = path[:-4]
    parts, i = [], 1
    while os.path.exists(f"{base}.{i:03}"):
        parts.append(f"{base}.{i:03}")
        i += 1
    if not path.endswith(".001") or len(parts) < 2:
        return error(T("Put the cursor on the first part (*.001)."))
    out = prompt(T("Join"), T("Join {0} parts into:").format(len(parts)), os.path.join(dst, os.path.basename(base)))
    if not out:
        return
    if os.path.lexists(out):
        return error(T("{0} already exists.").format(out))

    def work(task):
        with open(out, "xb") as g:
            for p in parts:
                with open(p, "rb") as f:
                    while b := f.read(1 << 20):
                        task.status(p)
                        g.write(b)
        return True

    if not busy(T("Join"), work) and os.path.exists(out):
        os.unlink(out)


# ---------------------------------------------------------------- checksums, sizes, duplicates


def checksums(path, names):
    algos = ["sha256", "sha1", "md5", "sha512", "blake2b"]
    i, _ = choose("Checksum", algos)
    if i is None:
        return

    def work(task):
        out = []
        for n in names:
            p = os.path.join(path, n)
            if not os.path.isfile(p):
                continue
            h = hashlib.new(algos[i])
            with open(p, "rb") as f:
                while b := f.read(1 << 20):
                    h.update(b)
                    task.status(n)
            out.append(f"{h.hexdigest()}  {n}")
        return out

    r = busy("Checksum", work)
    if r:
        view_text(algos[i].upper(), "\n".join(r) + "\n")


def tree_size(path, task):
    """Total size of all files below path."""
    total, stack = 0, [path]
    while stack:
        d = stack.pop()
        task.status(d)
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                    else:
                        total += e.stat(follow_symlinks=False).st_size
        except OSError:
            pass
    return total


def disk_usage(path):
    """Show where the space goes; returns the folder to go to."""
    cache, idx = {}, 0

    def work(task):
        dev = os.lstat(path).st_dev
        kids = {}
        for d, dirs, files in os.walk(path, topdown=True):
            task.status(d)
            dirs[:] = [n for n in dirs if not os.path.islink(p := os.path.join(d, n)) and os.lstat(p).st_dev == dev]
            own = []
            for n in files:
                try:
                    own.append((n, os.lstat(os.path.join(d, n)).st_blocks * 512, False))
                except OSError:
                    pass
            kids[d] = (own, list(dirs))
        for d in reversed(list(kids)):  # deepest folders first
            own, dirs = kids[d]
            items = own + [(n, sum(i[1] for i in cache.get(os.path.join(d, n), [])), True) for n in dirs]
            cache[d] = sorted(items, key=lambda i: -i[1])
        return True

    if not busy(T("Disk usage"), work):
        return None
    cur = path
    while True:
        items = cache.get(cur, [])
        total = sum(i[1] for i in items) or 1
        bw = max(8, min(30, ui.w // 4))
        rows = [("▲ ..")] if cur != path else []
        for n, s, d in items:
            k = round(s / total * bw)
            rows.append(f"{human(s):>8} {s * 100 / total:5.1f}% {'█' * k}{'░' * (bw - k)} {n}{'/' if d else ''}")
        i, k = choose(
            f"{fit_mid(cur, ui.w - 40)} — {human(total)}",
            rows or [T("(empty)")],
            idx,
            ("f5",),
            T("Enter = open, F5 = go here"),
            width=ui.w - 4,
        )
        if i is None:
            if cur == path:
                return None
            cur, idx = os.path.dirname(cur), 0
            continue
        if k == "f5":
            return cur
        if cur != path:
            if i == 0:
                cur, idx = os.path.dirname(cur), 0
                continue
            i -= 1
        if items and items[i][2]:
            cur, idx = os.path.join(cur, items[i][0]), 0


def duplicates(path):
    """(paths, paths to select)"""

    def digest(p, n, task):
        h = hashlib.blake2b()
        with open(p, "rb") as f:
            left = n
            while left and (b := f.read(min(left, 1 << 20))):
                h.update(b)
                left -= len(b)
                task.status(p)
        return h.digest()

    def work(task):
        sizes = {}
        for d, dirs, files in os.walk(path):
            if not OPT["hidden"]:
                dirs[:] = [n for n in dirs if not n.startswith(".")]
            task.status(d)
            for n in files:
                p = os.path.join(d, n)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode) and st.st_size:
                    sizes.setdefault(st.st_size, {}).setdefault((st.st_dev, st.st_ino), p)
        groups = []
        for size, m in sorted(sizes.items(), reverse=True):
            g = [list(m.values())]
            for n in (4096, size):
                nxt = []
                for ps in g:
                    by = {}
                    for p in ps if len(ps) > 1 else ():
                        try:
                            by.setdefault(digest(p, n, task), []).append(p)
                        except OSError:
                            pass
                    nxt += [x for x in by.values() if len(x) > 1]
                g = nxt
            groups += [(size, sorted(x, key=lambda p: (len(p), p))) for x in g]
        return groups

    g = busy(T("Duplicate files"), work)
    if g is None:
        return None
    if not g:
        return message(T("Duplicate files"), T("No duplicate files found."))
    waste = sum(s * (len(ps) - 1) for s, ps in g)
    if (
        ask(
            T("Duplicate files"),
            T(
                "{0} groups, {1} wasted in total. Show them in the panel, with every copy except the first selected?"
            ).format(len(g), human(waste)),
        )
        != 0
    ):
        return None
    rel = [[os.path.relpath(p, path) for p in ps] for _, ps in g]
    return [p for ps in rel for p in ps], {p for ps in rel for p in ps[1:]}


# ---------------------------------------------------------------- attributes, links, system


def attributes(path, entries):
    """Mode, owner and time of the selected files."""
    e = entries[0]
    st = os.stat(os.path.join(path, e.name)) if not e.broken else os.lstat(os.path.join(path, e.name))
    m = st.st_mode
    bits = [(T("Owner"), 6), (T("Group"), 3), (T("Others"), 0)]
    items = [("text", e.name if len(entries) == 1 else T("{0} items (values of {1})").format(len(entries), e.name))]
    for name, sh in bits:
        items.append(
            (
                "checks",
                [
                    (f"{sh}{c}", f"{name + ' ' if c == 'r' else ''}{l}", m >> sh & b)
                    for c, b, l in (("r", 4, T("read")), ("w", 2, T("write")), ("x", 1, T("execute")))
                ],
            )
        )
    items += [
        ("checks", [("suid", "setuid", m & 0o4000), ("sgid", "setgid", m & 0o2000), ("st", "sticky", m & 0o1000)]),
        ("input", "own", T("Owner:group"), f"{owner(st.st_uid)}:{owner(st.st_gid, True)}", None),
        ("input", "time", T("Modified:"), time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)), None),
        ("check", "rec", T("Everything in subfolders too"), False),
    ]
    old_own, old_time = items[-3][3], items[-2][3]
    v = form(T("Attributes"), items, width=66)
    if not v:
        return False
    mode = sum(b << sh for _, sh in bits for c, b in (("r", 4), ("w", 2), ("x", 1)) if v[f"{sh}{c}"])
    mode |= v["suid"] * 0o4000 | v["sgid"] * 0o2000 | v["st"] * 0o1000
    uid = gid = -1
    mt = None
    try:
        if v["own"] != old_own:
            u, _, g = v["own"].partition(":")
            uid = -1 if not u else int(u) if u.isdigit() else pwd.getpwnam(u)[2]
            gid = -1 if not g else int(g) if g.isdigit() else grp.getgrnam(g)[2]
        if v["time"] != old_time:
            mt = time.mktime(time.strptime(v["time"], "%Y-%m-%d %H:%M:%S"))
    except (KeyError, ValueError) as x:
        error(T("Invalid value: {0}").format(x))
        return False
    chmod = mode != stat.S_IMODE(m) or len(entries) > 1 or v["rec"]

    def work(task):
        errs = []

        def one(p, top):
            task.status(p)
            link = os.path.islink(p)
            try:
                if uid >= 0 or gid >= 0:
                    os.chown(p, uid, gid, follow_symlinks=False)
                if chmod and not (link and not top):
                    mm = mode
                    if not top and not os.path.isdir(p):  # don't give every file the folders' x bit
                        if os.stat(p).st_mode & 0o111 == 0:
                            mm &= ~0o111
                    os.chmod(p, mm)
                if mt is not None and not (link and not top):
                    os.utime(p, (mt, mt))
            except OSError as x:
                errs.append(f"{p}: {x.strerror}")

        for e in entries:
            p = os.path.join(path, e.name)
            if v["rec"] and e.realdir:
                for d, dirs, files in os.walk(p, topdown=False):
                    for n in files + dirs:
                        one(os.path.join(d, n), False)
            one(p, True)
        return errs

    errs = busy(T("Attributes"), work)
    if errs:
        error("\n".join(errs[:8]) + (T("\n… and {0} more").format(len(errs) - 8) if len(errs) > 8 else ""))
    return True


def make_link(src, dst):
    v = form(
        T("Create link"),
        [
            ("input", "t", T("Points to:"), src, None),
            ("input", "n", T("Name of the link:"), dst, None),
            ("radio", "k", "", [T("Symbolic link"), T("Hard link")], 0),
        ],
    )
    if v and v["t"] and v["n"]:
        try:
            (os.link if v["k"] else os.symlink)(v["t"], os.path.expanduser(v["n"]))
        except OSError as e:
            error(T("Creating the link failed: {0}").format(e.strerror))


def mounts():
    """[(mount point, device, type)] of real disks."""
    out, seen = [], set()
    try:
        with open("/proc/self/mounts") as f:
            for l in f:
                dev, mp, typ = l.split()[:3]
                mp = re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), mp)
                if (
                    (dev.startswith("/dev/") or typ in ("nfs", "nfs4", "cifs", "fuse.sshfs", "tmpfs", "9p"))
                    and not mp.startswith(("/proc", "/sys", "/dev", "/run/credentials", "/snap", "/var/lib/"))
                    and (typ != "tmpfs" or not mp.startswith("/run"))
                    and mp not in seen
                    and os.path.isdir(mp)
                ):
                    seen.add(mp)
                    out.append((mp, dev, typ))
    except OSError:
        out.append(("/", "", ""))
    return out
