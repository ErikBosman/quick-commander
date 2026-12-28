"""Texts QC writes to files or to the terminal: the first user menu, file associations, usage.

Texts between @ signs are translated when the file is created.
"""

MENU_DEFAULT = """\
# User menu of QuickCommander (F2).
# A line without indentation is an item: hotkey, space, title.
# The indented lines below it are run.
#   %f file under the cursor   %s selected files   %d this folder
#   %F and %D: the same in the other panel   %{question} asks for input
# Names are quoted automatically.

g  @Git status and latest commits@
    git status -sb && git log --oneline -10

m  @Run make@
    make

h  @Share folder at http://localhost:8000@
    python3 -m http.server --bind 127.0.0.1 8000

r  @Copy selection to the other panel with rsync@
    rsync -avh --progress %s %D/

w  @Count lines in selection@
    wc -l %s

z  @Find text in this folder@
    grep -rn --color=auto -- %{@Search for:@} .
"""
ASSOC_DEFAULT = """\
# File associations: mask = command. The first match wins on Enter.
# %f is the file. A & at the end starts the program without waiting for it.
# Examples:
# *.prg = x64sc %f &
# *.pdf = okular %f &
"""
SHELL_INIT = """\
# QuickCommander: stay in the last visited folder after quitting.
qc() {
    local t d
    t=$(mktemp) || return
    command qc --cwd-file "$t" "$@"
    d=$(cat -- "$t"); rm -f -- "$t"
    [ -d "$d" ] && [ "$d" != "$PWD" ] && cd -- "$d"
}
"""

USAGE = """QuickCommander {v}

  qc [LEFT] [RIGHT]       start with these folders
  qc -v FILE              view only
  qc -e FILE              edit only
  qc --saver              screensaver only
  qc --cwd-file FILE      write the last folder to FILE on exit
  qc --shell-init         shell function: stay in the last folder after quitting
  qc --version            version number
"""
