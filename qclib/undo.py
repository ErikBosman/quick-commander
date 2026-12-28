"""What Ctrl+Z can take back in this session: deleting to the trash, moving and renaming.

All three are the same thing, a file that now lives somewhere else, so one stack will do.
Each entry is a batch from one action: a list of (where it is now, trash info file or
None, where it was). The way back runs as a normal job (ops.py), because a file may have
to be copied back to another disk. A file that was overwritten does not come back.
"""

STACK = []


def add(batch):
    if batch:
        STACK.append(batch)


def forget(file):
    """Something left the trash in another way, so Ctrl+Z must not look for it."""
    STACK[:] = [b for b in ([i for i in batch if i[0] != file] for batch in STACK) if b]
