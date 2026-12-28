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
  monitor, saver      system and network overview; screensaver
  commands, visits, autostart, help, defaults    small helpers
  app                 the main screen: ties everything to keys and menus

Only Python's standard library is used, so installing is copying files.
"""

__version__ = "1.3.0"
