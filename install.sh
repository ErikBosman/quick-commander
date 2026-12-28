#!/bin/sh
# Installs QC for the current user (no root needed).
#   ./install.sh             into ~/.local
#   ./install.sh --remove    remove it again
set -eu
cd -- "$(dirname -- "$0")"
P="${PREFIX:-$HOME/.local}"
if [ "${1:-}" = "--remove" ]; then
    rm -f -- "$P/bin/qc"
    rm -rf -- "$P/share/qc/qclib"
    rmdir -- "$P/share/qc" 2>/dev/null || true
    echo "QC has been removed. Your settings are still in ~/.config/qc."
    exit 0
fi
python3 -c 'import sys, curses; sys.exit(sys.version_info < (3, 12))' || {
    echo "QC needs Python 3.12 or newer with curses." >&2; exit 1; }
if [ -e "$P/bin/qc" ] && ! grep -q "QuickCommander" "$P/bin/qc"; then
    echo "$P/bin/qc already exists and does not belong to QC; nothing changed." >&2; exit 1
fi
mkdir -p -- "$P/bin" "$P/share/qc/qclib"
rm -f -- "$P"/share/qc/qclib/*.py
cp -- qclib/*.py "$P/share/qc/qclib/"
install -m 755 -- qc "$P/bin/qc"
python3 -m compileall -q "$P/share/qc/qclib"
echo "QC is installed in $P/bin/qc. Start it with: qc"
case ":$PATH:" in *":$P/bin:"*) ;; *) echo "Note: $P/bin is not in your PATH." ;; esac
