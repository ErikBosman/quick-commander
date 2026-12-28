"""What Ctrl+Z can take back in this session: deleting to the trash, moving and renaming.

All three are the same thing, a file that now lives somewhere else, so one stack will do.
Each entry of STACK is a batch: everything that one action did, because that is what a
user expects to take back in one go. A batch is a list of tuples of three:

  now    path where the file is at this moment
  info   path of its .trashinfo file, or None if it was not deleted but moved
  was    path where it was before

The way back runs as a normal job (kind "undo" in ops.py), because a file may have to be
copied back to another disk, which takes time and can fail. What could not go back is
put on the stack again by that job.

A file that was overwritten does not come back: nothing is kept of it. The stack lives in
memory only. After a restart too much may have changed on the disk to trust it.
"""

# The newest batch is at the end.
STACK = []


def add(batch):
    """Remember a finished action. An empty batch, from an action that did nothing, is left out: Ctrl+Z
    would do nothing.
    """
    if batch:
        STACK.append(batch)


def forget(file):
    """Something left the trash in another way, so Ctrl+Z must not look for it.

    file: its path inside the trash. It is removed from every batch, and batches that become
    empty disappear. STACK[:] changes the list itself instead of making a new one, so that it
    stays the same list for everybody who uses it.
    """
    STACK[:] = [b for b in ([i for i in batch if i[0] != file] for batch in STACK) if b]
