"""Git branch and per-file status for the panels.

Status runs in a background thread, so a huge repository never blocks the panel; the marks simply appear
when git is done.

Running git in a folder you merely look at is a risk: a repository can configure programs that git then
starts. Hooks, fsmonitor and the checking of signatures are therefore switched off (see run()), and a
repository that brings its own filters gets no marks at all (see check()).

How it fits together: panel.py calls refresh() when it has read a folder, and marks() each time it
draws. The branch is shown by branch(), which only reads a small file and so is cheap enough to call
while drawing. run() and check() are also the basis of the Git screen in gitview.py.

A mark is one character, see RANK. The names are those in the listing of the folder.
"""

import os
import subprocess
import threading

from .i18n import T

# The marks in order of importance. A folder can contain several; the one furthest to the right is
# shown.
RANK = "·+M!"  # ignored, new, modified, conflict: the last one wins
# Shared between the main thread and the threads that read. That needs no lock: a result is made
# completely before it is put in _marks in one step.
_marks, _busy = {}, set()  # path -> {name: mark}; paths being read


def branch(path):
    """Branch name (or short commit id) for path, read from .git/HEAD without starting git.

    path may be any folder in the repository: it goes up until there is one with .git. None if there is
    none. Reading a file is quick and starts no programs, so this is safe in any folder.
    """
    while True:
        g = os.path.join(path, ".git")
        try:
            if os.path.isfile(g):  # worktree or submodule: .git points elsewhere
                with open(g) as f:
                    # The file has one line, "gitdir: <path>". If that is relative, it starts from this
                    # folder.
                    g = os.path.join(path, f.read(4096).partition("gitdir: ")[2].strip())
            with open(os.path.join(g, "HEAD")) as f:
                # Either "ref: refs/heads/<branch>", or a full commit id if no branch is checked out; of
                # that the first 8 characters are shown.
                h = f.read(300).strip()
            return h.removeprefix("ref: refs/heads/") if h.startswith("ref:") else h[:8]
        # No .git here, or not a usable one: try the folder above. ValueError includes text that is not
        # valid UTF-8.
        except (OSError, ValueError):
            pass
        if path in ("/", ""):
            return None
        path = os.path.dirname(path)


def parse(out, prefix):
    """Turn `git status --porcelain -z` into {name: mark} for the folder at prefix.

    The key None means that the mark counts for everything in the folder.

    prefix is the folder relative to the top of the repository, with "/" at the end ("" for the top
    itself). That is needed because git gives all paths from the top. Each item is "XY path": X is the
    state in the index (what goes into the next commit), Y the state on the disk. With -z the items end
    with a zero byte and names are written as they are, without quotes.

    The marks: "·" ignored, "+" new, "M" changed (also renamed or deleted), "!" conflict.
    """
    # An iterator, so that the loop below can also take the next item itself.
    marks, items = {}, iter(out.split("\0"))
    for it in items:
        if len(it) < 4:
            continue
        xy, path = it[:2], it[3:]
        if "R" in xy or "C" in xy:
            next(items, None)  # a rename is followed by its old name
        # !! is ignored, ?? not known to git. U in either place, AA (added on both sides) and DD
        # (deleted on both sides) are the forms of a conflict.
        if xy == "!!":
            m = "·"
        elif "U" in xy or xy in ("AA", "DD"):
            m = "!"
        else:
            m = "+" if xy == "??" or "A" in xy else "M"
        # Git reports a new or ignored folder as one item, "build/", without what is in it. If the
        # present folder is that one or is inside it, the mark counts for everything here.
        if prefix.startswith(path):
            return {None: m}
        if not path.startswith(prefix):
            continue
        # name is the file or folder in this listing, sub what is changed inside it. A folder that is
        # new as a whole ends with "/", so has an empty sub, and keeps its own mark.
        name, _, sub = path[len(prefix) :].partition("/")
        if sub:  # something inside a folder: the folder has changed
            # Something ignored inside a folder does not change that folder.
            if m == "·":
                continue
            m = "!" if m == "!" else "M"
        # find gives -1 for the space, so a name without a mark always takes the new one.
        if RANK.index(m) > RANK.find(marks.get(name, " ")):
            marks[name] = m
    return marks


def run(path, *args, timeout=20):
    """Output of a git command that starts no other programs.

    path is the folder to run in, args the git command with its arguments. Raises OSError with git's
    message if it fails, or if it takes longer than timeout seconds. Bytes that are not UTF-8 are
    kept with surrogateescape, so such names can be given back to git unchanged.

    Filters in the settings of the repository are not covered by the options here; see check().
    """
    # Variables such as GIT_DIR would send git to another repository than that of path. They are set,
    # for example, when QC is started from a git hook.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"  # only look, never write the index
    # -C: work in that folder. -c: settings that go before those of the repository. fsmonitor would be a
    # program that reports changed files; hooks are programs that git starts at certain moments, and in
    # /dev/null it finds none. showSignature would start the program that checks signatures, which the
    # repository can choose too. --literal-pathspecs: take * and ? in a file name literally.
    safe = ("core.fsmonitor=false", "core.hooksPath=/dev/null", "log.showSignature=false")
    cmd = ["git", "-C", path, *(x for s in safe for x in ("-c", s)), "--literal-pathspecs", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    # Not an OSError by itself, and callers only expect that.
    except subprocess.TimeoutExpired:
        raise OSError(f"git {args[0]}: > {timeout} s")
    if r.returncode:
        raise OSError("git: " + r.stderr.decode("utf-8", "replace").strip()[-300:])
    return r.stdout.decode("utf-8", "surrogateescape")


def check(path):
    """Refuse a repository with its own filters: even a status would start them.

    A filter is a command that changes files on their way in or out of git. Such settings in the user's
    own configuration are fine, as the user made that choice. Only those that come with the repository
    are refused, with an OSError.
    """
    # A line is "<scope><tab><name>", where the scope tells which file a setting comes from: local is
    # .git/config, worktree the extra file of one working tree. The others (system, global) belong to
    # this computer.
    for line in run(path, "config", "--show-scope", "--name-only", "--list").split("\n"):
        scope, _, name = line.partition("\t")
        if scope in ("local", "worktree") and name.startswith("filter."):
            raise OSError(T("This repository brings its own programs (filters). Use git itself here."))


def _read(path):
    """Read the status of path and store it in _marks; runs in its own thread.

    If anything goes wrong there are simply no marks: this is only an extra in the panel, so it is not
    worth a message.
    """
    try:
        check(path)
        # Path of this folder from the top of the repository, for parse(). Only the line break goes: a
        # name can end with a space.
        prefix = run(path, "rev-parse", "--show-prefix").rstrip("\n")
        # --ignored=matching: also what is ignored, a folder that matches as one item.
        # --untracked-files=normal: a new folder as one item, not every file in it.
        # --ignore-submodules=all: do not look for changes in submodules. "-- ." limits it all to this
        # folder.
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
    except OSError:
        _marks.pop(path, None)
    finally:
        # Always, or this folder would never be read again.
        _busy.discard(path)


def refresh(path):
    """Read the status of path again, in the background.

    Returns at once; marks() gives the old marks until the new ones are there. A second request while
    the first is still running is dropped, so there is never more than one git for the same folder.
    """
    if not branch(path):
        _marks.pop(path, None)
    elif path not in _busy:
        _busy.add(path)
        # daemon: a git that is still busy does not keep the program from ending.
        threading.Thread(target=_read, args=(path,), daemon=True).start()


def marks(path):
    """{name: mark} for a folder as read last, or None if there is nothing (yet).

    The key can also be None, for a mark that counts for everything in the folder; see parse().
    """
    return _marks.get(path)
