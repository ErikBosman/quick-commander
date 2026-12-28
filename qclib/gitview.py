"""The Git screen: see what changed, choose what goes along, commit, history.

A repository can make git start programs. Everything here that only looks therefore runs
as in git.py, without hooks, external diff programs or filters. Only a commit runs git the
normal way, hooks included: there you ask for it yourself.
"""

import os
import subprocess

from . import git
from .i18n import T
from .term import clean, ui
from .tools import view_text
from .viewer import Viewer
from .widgets import ask, busy, choose, error, message, prompt


def changes(top):
    """[(state in the index, state on disk, path, old path or None)]"""
    out = git.run(top, "status", "--porcelain", "-z", "--untracked-files=normal", "--ignore-submodules=all")
    items, rows = iter(out.split("\0")), []
    for it in items:
        if len(it) > 3:
            old = next(items, None) if "R" in it[:2] or "C" in it[:2] else None
            rows.append((it[0], it[1], it[3:], old))
    return sorted(rows, key=lambda r: r[2])


def conflict(x, y):
    return "U" in (x, y) or x + y in ("AA", "DD")


def label(row):
    """√ goes into the commit, ± only partly; then the same letters as in the panel."""
    x, y, path, old = row
    staged = " " if x in " ?" or conflict(x, y) else "√" if y == " " else "±"
    kind = "!" if conflict(x, y) else "+" if x in "?A" else "-" if "D" in (x, y) else "R" if x == "R" else "M"
    return f"{staged} {kind}  " + clean(f"{old} → {path}" if old else path)


def toggle(top, row):
    """Into the next commit, or out of it again."""
    x, y, path, old = row
    if y != " ":
        git.run(top, "add", "-A", "--", path)
    else:
        git.run(top, "reset", "-q", "--", path, *([old] if old else []))


def diff(top, row):
    """Difference with the last commit; in a new repository with nothing."""
    try:
        git.run(top, "rev-parse", "--verify", "-q", "HEAD")
        base = ["HEAD"]
    except OSError:
        base = ["--cached"]
    paths = [p for p in (row[3], row[2]) if p]
    return git.run(top, "diff", "--no-ext-diff", "--no-textconv", "--no-color", *base, "--", *paths)


def show(path, suspend):
    """The screen itself. suspend runs a function on the normal terminal screen."""
    if not git.branch(path):
        return message("Git", T("This folder is not in a git repository."))
    git.check(path)
    top, idx = git.run(path, "rev-parse", "--show-toplevel").rstrip("\n"), 0
    while True:
        rows = busy("Git", lambda task: changes(top))
        if rows is None:
            return
        title = f"Git — {os.path.basename(top)} ({git.branch(top)})"
        foot = T("Enter Changes   Space Choose   A All   C Commit   L History   F10 Close")
        labels = [label(r) for r in rows] or [T("Nothing has changed.")]
        i, k = choose(title, labels, idx, (" ", "a", "c", "l", "f3"), foot, filt=False, width=min(ui.w - 4, 100))
        if i is None:
            return
        idx, row = i, rows[i] if rows else None
        if k == "l":
            try:
                log = git.run(top, "log", "--graph", "--decorate", "--date=short", "-n", "1000", FORMAT)
            except OSError:
                log = T("There are no commits yet.")
            view_text(title, log)
        elif not row:
            continue
        elif k == "a":
            if not any(conflict(*r[:2]) for r in rows):
                git.run(top, "add", "-A", "--", ".")
            else:
                error(T("Resolve the conflicts (!) first."))
        elif k == " ":
            if not conflict(*row[:2]) or ask("Git", T("Is the conflict in {0} resolved?").format(row[2])) == 0:
                toggle(top, row)
        elif k == "c":
            commit(top, rows, suspend)
        elif row[0] == "?":
            if row[2].endswith("/"):
                message("Git", T("This whole folder is new."))
            else:
                Viewer(row[2], os.path.join(top, row[2])).run()
        else:
            view_text(row[2], diff(top, row) or T("No differences in the text."), "diff")


FORMAT = "--format=%h %ad %an%d%n  %s"


def commit(top, rows, suspend):
    if any(conflict(*r[:2]) for r in rows):
        return error(T("Resolve the conflicts (!) first."))
    n = sum(r[0] not in " ?" for r in rows)
    if not n:
        return message("Git", T("Nothing has been chosen yet. Space chooses a file, A chooses everything."))
    text = prompt("Git", T("Message for this commit ({0} files):").format(n), "", "commit")
    if text and text.strip():
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        # On the normal screen: hooks show their output there, and signing may ask for a password.
        suspend(lambda: subprocess.run(["git", "-C", top, "commit", "-m", text.strip()], env=env), True)
