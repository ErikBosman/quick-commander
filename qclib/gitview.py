"""The Git screen: see what changed, choose what goes along, commit, history.

A repository can make git start programs. Everything here except the commit therefore runs through run()
of git.py, without hooks or external diff programs, and a repository with its own filters is refused.
Only a commit runs git the normal way, hooks included: there you ask for it yourself.

show() is the screen, and commit() makes the commit. The rest are small steps for it. A row is a tuple
(x, y, path, old), one for each file that git status mentions:

  x     state in the index, which is what goes into the next commit
  y     state on the disk, compared with the index
  path  relative to the top of the repository
  old   the previous path if the file was renamed or copied, else None

x and y are the letters of git: M changed, T another type (a file became a link, for example), A added,
D deleted, R renamed, C copied, U conflict, ? unknown to git, and a space for no change.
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
    """[(state in the index, state on disk, path, old path or None)]

    For the whole repository; top is its top folder. Sorted by path.
    """
    # -z ends each item with a zero byte and leaves names as they are. A new folder is one item, and
    # changes in submodules are left out.
    out = git.run(top, "status", "--porcelain", "-z", "--untracked-files=normal", "--ignore-submodules=all")
    items, rows = iter(out.split("\0")), []
    for it in items:
        # "XY path". A renamed file has its old path as the next item, so take that from the iterator
        # too.
        if len(it) > 3:
            old = next(items, None) if "R" in it[:2] or "C" in it[:2] else None
            rows.append((it[0], it[1], it[3:], old))
    return sorted(rows, key=lambda r: r[2])


def conflict(x, y):
    """Do the states x and y mean a conflict that has not been resolved?

    U on either side, or added (AA) or deleted (DD) on both sides.
    """
    return "U" in (x, y) or x + y in ("AA", "DD")


def label(row):
    """√ goes into the commit, ± only partly; then the same letters as in the panel.

    ± means that the file was changed again after it was chosen. In addition to those in the panel there
    are "-" for deleted and R for renamed.
    """
    x, y, path, old = row
    staged = " " if x in " ?" or conflict(x, y) else "√" if y == " " else "±"
    kind = "!" if conflict(x, y) else "+" if x in "?A" else "-" if "D" in (x, y) else "R" if x == "R" else "M"
    # clean() takes care of control characters, which a file name can contain and which would disturb
    # the screen.
    return f"{staged} {kind}  " + clean(f"{old} → {path}" if old else path)


def toggle(top, row):
    """Into the next commit, or out of it again.

    If there is anything on the disk that is not in the index yet, the file is added completely; so ±
    becomes √. Only a file that is in completely is taken out.
    """
    x, y, path, old = row
    if y != " ":
        # -A also takes a deleted file along. "--" ends the options, for names that start with "-".
        git.run(top, "add", "-A", "--", path)
    else:
        # Only changes the index, not the file itself. A renamed file has two names in there.
        git.run(top, "reset", "-q", "--", path, *([old] if old else []))


def diff(top, row):
    """Difference with the last commit; in a new repository with nothing.

    Returns the text, "" if there is no difference. It shows everything that has changed in the file,
    chosen for the commit or not. Only in a repository without any commit does it show just what was
    chosen, as git then has nothing else to compare with.
    """
    try:
        # Fails if there is no commit yet. Then --cached compares the index with an empty repository.
        git.run(top, "rev-parse", "--verify", "-q", "HEAD")
        base = ["HEAD"]
    except OSError:
        base = ["--cached"]
    paths = [p for p in (row[3], row[2]) if p]
    # --no-ext-diff and --no-textconv: do not start programs that the repository may have set for
    # showing differences. --no-color: no escape sequences in the text.
    return git.run(top, "diff", "--no-ext-diff", "--no-textconv", "--no-color", *base, "--", *paths)


def show(path, suspend):
    """The screen itself. suspend runs a function on the normal terminal screen.

    path is the folder in the panel; the screen is always about the whole repository. Raises OSError if
    git fails or if check() refuses the repository; app.py shows that.
    """
    if not git.branch(path):
        return message("Git", T("This folder is not in a git repository."))
    git.check(path)
    top, idx = git.run(path, "rev-parse", "--show-toplevel").rstrip("\n"), 0
    while True:
        # Read again after each action. None: it failed, and busy() has shown the error. Esc cannot stop
        # it, as git runs as one command.
        rows = busy("Git", lambda task: changes(top))
        if rows is None:
            return
        title = f"Git — {os.path.basename(top)} ({git.branch(top)})"
        foot = T("Enter Changes   Space Choose   A All   C Commit   L History   F10 Close")
        labels = [label(r) for r in rows] or [T("Nothing has changed.")]
        # Letters are commands here, so filt=False switches off searching by typing.
        i, k = choose(title, labels, idx, (" ", "a", "c", "l", "f3"), foot, filt=False, width=min(ui.w - 4, 100))
        if i is None:
            return
        # Without changes there is still one line, with a text; then row is None.
        idx, row = i, rows[i] if rows else None
        if k == "l":
            try:
                # --graph draws the branches with lines, --decorate shows branches and tags. At most
                # 1000 commits, which keeps it quick in a repository with a long history.
                log = git.run(top, "log", "--graph", "--decorate", "--date=short", "-n", "1000", FORMAT)
            except OSError:
                log = T("There are no commits yet.")
            view_text(title, log)
        elif not row:
            continue
        elif k == "a":
            # Adding a file with a conflict tells git that it is resolved. That must not happen to all
            # of them at once and by accident; with Space it can be done one by one, after a question.
            if not any(conflict(*r[:2]) for r in rows):
                # Large new files can take a while, hence busy() and more time than usual.
                busy("Git", lambda task: git.run(top, "add", "-A", "--", ".", timeout=600))
            else:
                error(T("Resolve the conflicts (!) first."))
        elif k == " ":
            if not conflict(*row[:2]) or ask("Git", T("Is the conflict in {0} resolved?").format(row[2])) == 0:
                toggle(top, row)
        elif k == "c":
            commit(top, rows, suspend)
        # Enter or F3 on a file. A new file has nothing to compare with, so show its contents. A new
        # folder is one row, with "/" at the end.
        elif row[0] == "?":
            if row[2].endswith("/"):
                message("Git", T("This whole folder is new."))
            else:
                Viewer(row[2], os.path.join(top, row[2])).run()
        else:
            view_text(row[2], diff(top, row) or T("No differences in the text."), "diff")


# One commit in the history: %h short id, %ad date, %an author, %d names of branches and tags, %n new
# line, %s first line of the message.
FORMAT = "--format=%h %ad %an%d%n  %s"


def commit(top, rows, suspend):
    """Ask for a message and commit what was chosen. rows are those from changes()."""
    if any(conflict(*r[:2]) for r in rows):
        return error(T("Resolve the conflicts (!) first."))
    # Number of files with something in the index.
    n = sum(r[0] not in " ?" for r in rows)
    if not n:
        return message("Git", T("Nothing has been chosen yet. Space chooses a file, A chooses everything."))
    text = prompt("Git", T("Message for this commit ({0} files):").format(n), "", "commit")
    if text and text.strip():
        # Without the variables that would send git to another repository, as in git.run().
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        # On the normal screen: hooks show their output there, and signing may ask for a password.
        suspend(lambda: subprocess.run(["git", "-C", top, "commit", "-m", text.strip()], env=env), True)
