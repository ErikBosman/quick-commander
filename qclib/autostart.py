"""Option: start QC when a terminal opens.

It is a small marked block at the end of ~/.bashrc or ~/.zshrc. The block itself is
the setting: nothing else has to be kept in step with it, and deleting it by hand is
just as good as switching the option off.

What the block does: start QC, let it write its last folder to a temporary file
(--cwd-file), and go to that folder, so that after F10 you have a normal shell there.
"""

import os
import re

from .editor import write_file
from .i18n import T

# The marks around the block. They have to stay the same for ever, or old blocks are not found.
BEGIN, END = "# >>> QuickCommander autostart >>>", "# <<< QuickCommander autostart <<<"
# Not over SSH, not for `bash -c`, and not in a shell that QC itself has started.
# In detail: $- contains i in an interactive shell; -t 0 and -t 1 check that keyboard and screen are
# a terminal; QC_RUNNING is set by QC for the programs it starts; SSH_CONNECTION by sshd; the two
# EXECUTION_STRINGs hold the command of `bash -c` and `zsh -c`. `command` skips the shell function
# from --shell-init, which would do the work twice. [[ ]] is fine, as only bash and zsh read this.
BLOCK = f"""{BEGIN}
if [[ $- == *i* && -t 0 && -t 1 && -z "$QC_RUNNING$SSH_CONNECTION$BASH_EXECUTION_STRING$ZSH_EXECUTION_STRING" ]] &&
   command -v qc >/dev/null; then
    _qc=$(mktemp) && command qc --cwd-file "$_qc" && [[ -s $_qc ]] && cd -- "$(cat -- "$_qc")"
    rm -f -- "$_qc"; unset _qc
fi
{END}
"""
# The block with its marks and one line break on each side. re.S lets the dot match line breaks;
# *? stops at the first end mark.
_PATTERN = re.compile(rf"\n?{re.escape(BEGIN)}\n.*?{re.escape(END)}\n?", re.S)


def rcfile():
    """Start-up file of the user's shell, or None for a shell we don't know."""
    name = {"bash": ".bashrc", "zsh": ".zshrc"}.get(os.path.basename(os.environ.get("SHELL") or ""))
    return os.path.join(os.path.expanduser("~"), name) if name else None


def _read():
    """The contents of the start-up file, or an empty text if there is none yet.

    surrogateescape keeps bytes that are not valid UTF-8, so that writing the text back does not
    change them. Other errors, such as no permission, go to the caller.
    """
    try:
        with open(rcfile(), encoding="utf-8", errors="surrogateescape") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def enabled():
    """Is the block there? A file that can't be read counts as no, so that the settings still open."""
    try:
        return bool(rcfile() and _PATTERN.search(_read()))
    except OSError:
        return False


def enable(on):
    """Add the block (on is True) or remove it.

    Nothing happens if it is already as wanted, so there is never more than one. A block made by an
    older version of QC is replaced; that happens when the settings are saved. Raises OSError when adding for an unknown shell, or when the file can't be
    read or written. write_file() writes to a temporary file first where it can: a half-written
    start-up file could leave the user without a working shell.
    """
    if not on and not enabled():
        return
    if not rcfile():
        raise OSError(T("This only works with bash and zsh."))
    text = _read()
    if on and BLOCK in text:
        return
    text = _PATTERN.sub("", text)
    if on:
        text += ("\n" if text else "") + BLOCK
    write_file(rcfile(), text.encode("utf-8", "surrogateescape"))
