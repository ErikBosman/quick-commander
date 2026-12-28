#!/bin/sh
# Installs QC for the current user (no root needed).
#   ./install.sh             into ~/.local
#   ./install.sh --remove    remove it again
#   ./install.sh --help      all options
#
# It never installs packages itself: it only says which command would do that here. That way the
# user decides what changes on the system, and the script never needs a password.
#
# The steps: find a Python that is new enough, copy the files, and tell what is missing. It is
# written for plain sh, not bash, because Alpine and Debian have a smaller shell as /bin/sh.

# -e: stop at the first command that fails. -u: an unset variable is an error, so a typing
# mistake can't turn a path into something else.
set -eu
# Work in the folder of this script, wherever it was started from. The -- after many commands
# below means "no more options", for names that start with a dash.
cd -- "$(dirname -- "$0")"
# Files go to $P/bin/qc and $P/share/qc/qclib, the usual places for programs of one user.
P="${PREFIX:-$HOME/.local}"

# have NAME: does this program exist?
have() { command -v "$1" >/dev/null 2>&1; }
# good PYTHON: is it new enough, and does it have curses? Python itself answers with its exit code:
# sys.exit(False) is 0, which means yes. Errors (no such program, no curses) also give no.
good() { "$1" -c 'import sys, curses; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; }

# The package manager of this computer. Others are not known here; docs/install.md helps.
# apt-get comes last, because it can also be installed on other distributions as an extra. Looking
# for the program works for every derived distribution, without a list of all their names.
manager() {
    for m in pacman zypper apk xbps-install emerge dnf apt-get; do
        if have "$m"; then echo "$m"; return; fi
    done
}

# The command that installs these programs here. Package names differ per distribution.
# Arguments: names of programs, as they are typed (7z, ssh), or "python". Prints nothing if the
# package manager is not known.
advice() {
    m=$(manager)
    case "$m" in
        pacman)       cmd="sudo pacman -S --needed" ;;
        zypper)       cmd="sudo zypper install" ;;
        apk)          cmd="doas apk add" ;;
        xbps-install) cmd="sudo xbps-install -S" ;;
        emerge)       cmd="sudo emerge --ask" ;;
        dnf)          cmd="sudo dnf install" ;;
        apt-get)      cmd="sudo apt install" ;;
        *)            return 0 ;;
    esac
    # `for tool` without a list goes through the arguments. The case looks at both things together,
    # "manager:tool". The first line that fits counts, so exceptions come before the general *:tool.
    for tool; do
        case "$m:$tool" in
            pacman:python)   pkg="python" ;;
            zypper:python)   pkg="python3 python3-curses" ;;
            emerge:python)   pkg="dev-lang/python" ;;
            *:python)        pkg="python3" ;;
            emerge:7z)       pkg="app-arch/7zip" ;;
            *:7z)            pkg="7zip" ;;
            emerge:git)      pkg="dev-vcs/git" ;;
            emerge:ssh)      pkg="net-misc/openssh" ;;
            apt-get:ssh | apk:ssh) pkg="openssh-client" ;;
            dnf:ssh | zypper:ssh)  pkg="openssh-clients" ;;
            *:ssh)           pkg="openssh" ;;
            emerge:udisksctl) pkg="sys-fs/udisks" ;;
            *:udisksctl)     pkg="udisks2" ;;
            emerge:wl-copy)  pkg="gui-apps/wl-clipboard" ;;
            *:wl-copy)       pkg="wl-clipboard" ;;
            emerge:xclip)    pkg="x11-misc/xclip" ;;
            *)               pkg="$tool" ;;
        esac
        cmd="$cmd $pkg"
    done
    echo "$cmd"
}

# The options. ${1:-} is empty instead of an error when there is no argument.
case "${1:-}" in
    "") ;;
    --remove)
        rm -f -- "$P/bin/qc"
        rm -rf -- "$P/share/qc/qclib"
        # rmdir only removes an empty folder: anything the user has put there stays.
        rmdir -- "$P/share/qc" 2>/dev/null || true
        echo "QC has been removed. Your settings are still in ~/.config/qc."
        exit 0 ;;
    -h | --help)
        echo "Usage: ./install.sh [--remove]"
        echo "  PREFIX=/some/folder   install there instead of in ~/.local"
        echo "  PYTHON=/some/python3  use this Python (3.12 or newer, with curses)"
        exit 0 ;;
    *)
        echo "Unknown option: $1 (try --help)" >&2
        exit 2 ;;
esac

# The system's own Python comes first: it is still there when a virtual environment is gone.
# After that whatever `python3` is in the PATH (NixOS, own builds), and then versions that some
# distributions offer next to an older python3. ${PYTHON:+"$PYTHON"} is $PYTHON if set, or nothing.
py=
for c in ${PYTHON:+"$PYTHON"} /usr/bin/python3 python3 python3.15 python3.14 python3.13 python3.12; do
    if good "$c"; then py=$(command -v "$c"); break; fi
    if [ -n "${PYTHON:-}" ]; then break; fi # asked for this one, so don't silently take another
done
if [ -z "$py" ]; then
    echo "QC needs Python 3.12 or newer with curses, and ${PYTHON:-this computer} does not have it." >&2
    if [ -z "${PYTHON:-}" ]; then
        try=
        if ! have python3; then
            try=$(advice python)
        else # installing python3 again would not help
            echo "Found: $(python3 -V 2>&1). It is too old, or its curses module is missing." >&2
            case $(manager) in
                dnf)    try="sudo dnf install python3.12" ;;
                zypper) try=$(advice python) ;;
            esac
        fi
        if [ -n "$try" ]; then echo "Try: $try" >&2; fi
    fi
    echo "Help for each distribution: https://github.com/ErikBosman/quick-commander/blob/main/docs/install.md" >&2
    exit 1
fi
# The first line of a script needs a full path.
case "$py" in /*) ;; *) py="$PWD/$py" ;; esac

# There may be another program called qc. Ours has its name in the text at the top.
if [ -e "$P/bin/qc" ] && ! grep -q "QuickCommander" "$P/bin/qc"; then
    echo "$P/bin/qc already exists and does not belong to QC; nothing changed." >&2
    exit 1
fi
mkdir -p -- "$P/bin" "$P/share/qc/qclib"
# Remove the old modules first, so that one that no longer exists does not stay behind.
rm -f -- "$P"/share/qc/qclib/*.py
cp -- qclib/*.py "$P/share/qc/qclib/"
# The launcher gets a new first line, with the Python found above; tail copies the rest from line 2.
# Removing it first matters if it is a link: writing would change the file it points to.
rm -f -- "$P/bin/qc"
{ echo "#!$py"; tail -n +2 qc; } > "$P/bin/qc"
chmod 755 -- "$P/bin/qc"
# Translate the modules to bytecode now, so that the first start is as fast as the next ones, also
# when others use this installation and may not write in it.
"$py" -m compileall -q "$P/share/qc/qclib"
echo "QC is installed in $P/bin/qc, with $("$py" -V). Start it with: qc"

# With a colon added at both ends, every folder in the PATH has one on each side, so this finds the
# whole name only and not a part of a longer one.
case ":$PATH:" in
    *":$P/bin:"*) ;;
    *) echo
       echo "$P/bin is not in your PATH. Add this line to ~/.bashrc or ~/.zshrc, and open a new terminal:"
       echo "  export PATH=\"$P/bin:\$PATH\"" ;;
esac

# Everything below is optional: QC works without it. note NAME WHY prints one line of the list.
note() { printf '  %-10s %s\n' "$1" "$2"; }
# Which clipboard program fits depends on the desktop; without a desktop none is needed.
clip=
if [ -n "${WAYLAND_DISPLAY:-}" ]; then clip=wl-copy; elif [ -n "${DISPLAY:-}" ]; then clip=xclip; fi
# The output of all notes together is the list. The names in its first column are then used again to
# make the command that installs them.
list=$(
    have 7z || note 7z "open 7z, rar, iso, rpm and deb files"
    have git || note git "marks for changed files, and the Git screen"
    have ssh || note ssh "folders on other computers"
    have udisksctl || note udisksctl "mount and safely remove USB sticks"
    if [ -n "$clip" ] && ! have "$clip"; then note "$clip" "the system clipboard in the editor"; fi
)
if [ -n "$list" ]; then
    echo
    echo "Optional programs that are not here:"
    echo "$list"
    # shellcheck disable=SC2046 # one word for each program
    try=$(advice $(echo "$list" | awk '{print $1}'))
    if [ -n "$try" ]; then echo "To add them: $try"; fi
fi
