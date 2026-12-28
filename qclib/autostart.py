"""Option: start QC when a terminal opens.

It is a small marked block at the end of ~/.bashrc or ~/.zshrc. The block itself is
the setting: nothing else has to be kept in step with it, and deleting it by hand is
just as good as switching the option off.
"""

import os
import re

from .editor import write_file
from .i18n import T

BEGIN, END = "# >>> QuickCommander autostart >>>", "# <<< QuickCommander autostart <<<"
# Not over SSH, not for `bash -c`, and not in a shell that QC itself has started.
BLOCK = f"""{BEGIN}
if [[ $- == *i* && -t 0 && -t 1 && -z "$QC_RUNNING$SSH_CONNECTION$BASH_EXECUTION_STRING$ZSH_EXECUTION_STRING" ]] &&
   command -v qc >/dev/null; then
    _qc=$(mktemp) && command qc --cwd-file "$_qc" && [[ -s $_qc ]] && cd -- "$(cat -- "$_qc")"
    rm -f -- "$_qc"; unset _qc
fi
{END}
"""
_PATTERN = re.compile(rf"\n?{re.escape(BEGIN)}\n.*?{re.escape(END)}\n?", re.S)


def rcfile():
    """Start-up file of the user's shell, or None for a shell we don't know."""
    name = {"bash": ".bashrc", "zsh": ".zshrc"}.get(os.path.basename(os.environ.get("SHELL") or ""))
    return os.path.join(os.path.expanduser("~"), name) if name else None


def _read():
    try:
        with open(rcfile(), encoding="utf-8", errors="surrogateescape") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def enabled():
    try:
        return bool(rcfile() and _PATTERN.search(_read()))
    except OSError:
        return False


def enable(on):
    if on == enabled():
        return
    if not rcfile():
        raise OSError(T("This only works with bash and zsh."))
    text = _PATTERN.sub("", _read())
    if on:
        text += ("\n" if text else "") + BLOCK
    write_file(rcfile(), text.encode("utf-8", "surrogateescape"))
