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
"""

__version__ = "1.4.0"
