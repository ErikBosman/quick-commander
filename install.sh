#!/bin/sh
# Installs QC for the current user (no root needed).
#   ./install.sh             into ~/.local
#   ./install.sh --remove    remove it again
#   ./install.sh --help      all options
#
# It never installs packages itself: it only says which command would do that here.
set -eu
cd -- "$(dirname -- "$0")"
P="${PREFIX:-$HOME/.local}"

have() { command -v "$1" >/dev/null 2>&1; }
good() { "$1" -c 'import sys, curses; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; }

# The package manager of this computer. Others are not known here; docs/install.md helps.
manager() {
    for m in pacman zypper apk xbps-install emerge dnf apt-get; do
        if have "$m"; then echo "$m"; return; fi
    done
}

# The command that installs these programs here. Package names differ per distribution.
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

case "${1:-}" in
    "") ;;
    --remove)
        rm -f -- "$P/bin/qc"
        rm -rf -- "$P/share/qc/qclib"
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
case "$py" in /*) ;; *) py="$PWD/$py" ;; esac

if [ -e "$P/bin/qc" ] && ! grep -q "QuickCommander" "$P/bin/qc"; then
    echo "$P/bin/qc already exists and does not belong to QC; nothing changed." >&2
    exit 1
fi
mkdir -p -- "$P/bin" "$P/share/qc/qclib"
rm -f -- "$P"/share/qc/qclib/*.py
cp -- qclib/*.py "$P/share/qc/qclib/"
rm -f -- "$P/bin/qc"
{ echo "#!$py"; tail -n +2 qc; } > "$P/bin/qc" # start with the Python found above
chmod 755 -- "$P/bin/qc"
"$py" -m compileall -q "$P/share/qc/qclib"
echo "QC is installed in $P/bin/qc, with $("$py" -V). Start it with: qc"

case ":$PATH:" in
    *":$P/bin:"*) ;;
    *) echo
       echo "$P/bin is not in your PATH. Add this line to ~/.bashrc or ~/.zshrc, and open a new terminal:"
       echo "  export PATH=\"$P/bin:\$PATH\"" ;;
esac

# Everything below is optional.
note() { printf '  %-10s %s\n' "$1" "$2"; }
clip=
if [ -n "${WAYLAND_DISPLAY:-}" ]; then clip=wl-copy; elif [ -n "${DISPLAY:-}" ]; then clip=xclip; fi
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
