"""Texts QC writes to files or to the terminal: the first user menu, file associations, usage.

They are kept apart because they are long and hold no logic. The first two are only a start:
they are written to ~/.config/qc when the user opens them for the first time, and belong to the
user from then on. QC never changes them again.

Texts between @ signs are translated when the file is created.
"""

# ~/.config/qc/menu, read by user_menu() in app.py. The format is modelled on that of the Norton Commander: simple
# enough to edit without a manual, and the comments at the top explain it to the user.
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
# ~/.config/qc/assoc, read by assoc() in app.py. It has only examples, because QC can do without: for a
# file without an entry, enter() and open_default() in app.py choose. An archive opens as a folder, a
# program is run, text goes to the viewer, and anything else to the choice of the desktop, if there is one
# (xdg-open).
ASSOC_DEFAULT = """\
# File associations: mask = command. The first match wins on Enter.
# %f is the file. A & at the end starts the program without waiting for it.
# Examples:
# *.prg = x64sc %f &
# *.pdf = okular %f &
"""
# Printed by `qc --shell-init`, for `eval` in ~/.bashrc. A program cannot change the folder of the shell
# that started it; a function inside that shell can. So QC writes its last folder to a file, and the
# function reads it and does the cd. `command qc` runs the program instead of this function again.
SHELL_INIT = """\
# QuickCommander: stay in the last visited folder after quitting.
qc() {
    local t d
    t=$(mktemp) || return
    command qc --cwd-file "$t" "$@"
    d=$(cat -- "$t"); rm -f -- "$t"
    if [ -d "$d" ] && [ "$d" != "$PWD" ]; then cd -- "$d"; fi
}
"""

# Printed by `qc --help`; {v} is the version. Always English, as the settings are not read yet.
USAGE = """QuickCommander {v}

  qc [LEFT] [RIGHT]       start with these folders
  qc -v FILE              view only
  qc -e FILE              edit only
  qc --saver              screensaver only
  qc --cwd-file FILE      write the last folder to FILE on exit
  qc --shell-init         shell function: stay in the last folder after quitting
  qc --version            version number
"""
