"""QuickCommander: a two-panel file manager for the terminal.

How the modules fit together, from the bottom up:

  i18n, lang_*        translations; English is the source language
  term                keyboard, mouse, colours and drawing on the screen
  widgets             dialogs, input fields, lists and the menu bar
  vfs                 one interface for local folders, archives, disk images, SSH and root
  ops                 copying, moving and deleting in the background
  viewer, editor      F3 and F4
  panel               the file panels; git adds marks to them
  tools               find, compare, synchronize, rename, pack and so on
  trashbin, undo      the desktop trash, and what Ctrl+Z can take back
  drives, gitview     mounting USB sticks; the Git screen
  monitor, saver      system, network and services; screensaver
  commands, visits, autostart, help, defaults    small helpers
  app                 the main screen: ties everything to keys and menus

Only Python's standard library is used, so installing is copying files.

What happens when you press a key, for example F5:

  1. term reads the bytes from the terminal and makes the name "f5" of them.
  2. app.run() gives that name to app.key(), which looks it up in the key map: copy().
  3. copy() asks where to, with a dialog from widgets, and makes a Job from ops.
  4. The job copies in its own thread: from disk to disk directly, and through the vfs
     objects of both panels if an archive, SSH or root is involved. It never draws or asks
     anything itself: it leaves a question, and the main thread asks it.
  5. When the job is done, the panels read their folders again.

A few rules hold everywhere:

  - Only the main thread draws and reads the keyboard, because curses can't be shared.
    Slow work runs in another thread, while the main thread shows progress.
  - File names are never put in a command without quoting, and options end with --, so that
    a strange name can't be taken for something else. Text from files and programs passes
    clean() before it reaches the screen, because it could hold commands for the terminal.
  - Where an existing file can be replaced (copying, saving, packing), the new one is written
    under a temporary name and then renamed. After an error there is the old file or the new
    one, never half of one. Two exceptions change the file itself: appending, and saving in
    the editor when a new file would lose the owner or the hard links (see write_file()).
    Unpacking, splitting and joining in tools write under the final name at once, but refuse
    or skip a name that is already in use.
  - All texts for the user go through T() from i18n.

Good places to start reading: vfs.FS, the interface all file systems share; ops.Job; and
app.App.key().

Short names that return everywhere: c and o are the active panel (current) and the other
one, e an entry in a panel, fs a file system from vfs, k a key, st the result of stat() or
a style, h and w a height and width, y and x a row and column on the screen, v the values
that were filled in in a dialog.
"""

# Shown by `qc --version` and in the About window.
__version__ = "1.6.0"
