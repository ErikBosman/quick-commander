"""Git branch and per-file status for the panels.

Status runs in a background thread, so a huge repository never blocks the panel;
the marks simply appear when git is done.

Running git in a folder you merely look at is a risk: a repository can configure
programs that git then starts. Hooks and fsmonitor are therefore switched off, and
a repository that brings its own filters gets no marks at all.
"""

import os
import subprocess
import threading

from .i18n import T

RANK = "·+M!"  # ignored, new, modified, conflict: the last one wins
_marks, _busy = {}, set()  # path -> {name: mark}; paths being read


def branch(path):
    """Branch name (or short commit id) for path, read from .git/HEAD without starting git."""
    while True:
        g = os.path.join(path, ".git")
        try:
            if os.path.isfile(g):  # worktree or submodule: .git points elsewhere
                with open(g) as f:
                    g = os.path.join(path, f.read(4096).partition("gitdir: ")[2].strip())
            with open(os.path.join(g, "HEAD")) as f:
                h = f.read(300).strip()
            return h.removeprefix("ref: refs/heads/") if h.startswith("ref:") else h[:8]
        except (OSError, ValueError):
            pass
        if path in ("/", ""):
            return None
        path = os.path.dirname(path)


def parse(out, prefix):
    """Turn `git status --porcelain -z` into {name: mark} for the folder at prefix.

    The key None means that the mark counts for everything in the folder.
    """
    marks, items = {}, iter(out.split("\0"))
    for it in items:
        if len(it) < 4:
            continue
        xy, path = it[:2], it[3:]
        if "R" in xy or "C" in xy:
            next(items, None)  # a rename is followed by its old name
        if xy == "!!":
            m = "·"
        elif "U" in xy or xy in ("AA", "DD"):
            m = "!"
        else:
            m = "+" if xy == "??" or "A" in xy else "M"
        if prefix.startswith(path):
            return {None: m}
        if not path.startswith(prefix):
            continue
        name, _, sub = path[len(prefix) :].partition("/")
        if sub:  # something inside a folder: the folder has changed
            if m == "·":
                continue
            m = "!" if m == "!" else "M"
        if RANK.index(m) > RANK.find(marks.get(name, " ")):
            marks[name] = m
    return marks


def run(path, *args):
    """Output of a git command that starts no other programs."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"  # only look, never write the index
    r = subprocess.run(
        [
            "git",
            "-C",
            path,
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=/dev/null",
            "--literal-pathspecs",
            *args,
        ],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=20,
        env=env,
    )
    if r.returncode:
        raise OSError("git: " + r.stderr.decode("utf-8", "replace").strip()[-300:])
    return r.stdout.decode("utf-8", "surrogateescape")


def check(path):
    """Refuse a repository with its own filters: even a status would start them."""
    for line in run(path, "config", "--show-scope", "--name-only", "--list").split("\n"):
        scope, _, name = line.partition("\t")
        if scope in ("local", "worktree") and name.startswith("filter."):
            raise OSError(T("This repository brings its own programs (filters). Use git itself here."))


def _read(path):
    try:
        check(path)
        prefix = run(path, "rev-parse", "--show-prefix").rstrip("\n")
        _marks[path] = parse(
            run(
                path,
                "status",
                "--porcelain",
                "-z",
                "--ignored=matching",
                "--untracked-files=normal",
                "--ignore-submodules=all",
                "--",
                ".",
            ),
            prefix,
        )
    except (OSError, subprocess.SubprocessError):
        _marks.pop(path, None)
    finally:
        _busy.discard(path)


def refresh(path):
    """Read the status of path again, in the background."""
    if not branch(path):
        _marks.pop(path, None)
    elif path not in _busy:
        _busy.add(path)
        threading.Thread(target=_read, args=(path,), daemon=True).start()


def marks(path):
    return _marks.get(path)
