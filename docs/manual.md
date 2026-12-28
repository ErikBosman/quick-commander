# QuickCommander manual

[README](../README.md) · [Install](install.md) · **Manual**

**English** · [Nederlands](nl/manual.md) · [Français](fr/manual.md) · [Deutsch](de/manual.md)

**Start here**
- [The first five minutes](#the-first-five-minutes)
- [The screen](#the-screen)
- [When a key does nothing](#when-a-key-does-nothing)

**Everyday work**
- [Moving around](#moving-around)
- [Selecting files](#selecting-files)
- [Copying, moving and deleting](#copying-moving-and-deleting)
- [Undo and the trash](#undo-and-the-trash)
- [Viewing and editing](#viewing-and-editing)
- [The command line](#the-command-line)

**More places**
- [Archives](#archives)
- [USB sticks and disks](#usb-sticks-and-disks)
- [Other computers over SSH](#other-computers-over-ssh)
- [Files that need root](#files-that-need-root)

**Tools**
- [Finding files](#finding-files)
- [Comparing and synchronizing folders](#comparing-and-synchronizing-folders)
- [Renaming many files](#renaming-many-files)
- [Git](#git)
- [Disk usage, duplicates and other tools](#disk-usage-duplicates-and-other-tools)
- [System, network and services](#system-network-and-services)

**Your own QC**
- [Settings, themes and languages](#settings-themes-and-languages)
- [The user menu](#the-user-menu)
- [File associations](#file-associations)
- [Files QC keeps](#files-qc-keeps)
- [Starting from the command line](#starting-from-the-command-line)

**Reference**
- [All keys](#all-keys)
- [Questions](#questions)

---

## The first five minutes

Start with `qc`. You see two panels, each showing a folder. Most work goes from one to the
other: the **active** panel, with the bright cursor bar, is where files come from, and the
other panel is where they go.

1. Walk with **↑** and **↓**. **Enter** opens a folder, and Enter on `..` goes back up.
2. **Tab** jumps to the other panel. Go there to the folder where you want your files.
3. Tab back, put the cursor on a file and press **F5**. The other folder is already filled in,
   so Enter copies the file.
4. Press **F3** to look inside a file and **Esc** to close it again.
5. **F10** quits.

Three keys to remember, because they lead to everything else:

| Key | What it does |
|---|---|
| **F1** | shows all keys |
| **F9** | opens the menu bar |
| **Ctrl+K** | finds any function by name: type `fold`, for example, for everything with folders |

![Finding a function with Ctrl+K](palette.png)

The mouse works too: click to move, double-click to open, right-click to select, scroll, and
click on the menu, the column headers and the key bar at the bottom.

## The screen

![Two panels with the copy dialog](panels.png)

From top to bottom: the menu bar with date and time, the two panels, the command line, and the
bar with the function keys. Every panel shows details of the file under the cursor and the
free space on the disk.

**Ways to show a panel**, in the *Left* and *Right* menus:

| View | Shows |
|---|---|
| Full | name, size, date and time |
| Brief | names only, in columns |
| Long | also the mode and the owner |
| Info | details about the disk and the file in the other panel (Ctrl+L) |
| Tree | the folders as a tree; Enter opens one in the other panel |
| Quick view | the contents of the file in the other panel, while you walk through the list (Ctrl+Q) |

*Full* leaves out the date and time when the terminal is less than 84 columns wide, and *Long* shows the
owner from 120 columns on. A panel on its own (Ctrl+P) has more room.

Choose *Info*, *Tree* or *Quick view* again to get the files back.

![Quick view](quickview.png)

**Sorting:** Ctrl+F3 to Ctrl+F7, or click on a column header. Choose the same order again to
reverse it. Numbers in names sort naturally: `9` comes before `10`.

**Filter:** *Left › Filter…* shows only some files, such as `*.py;*.md`. Leave it empty to see
everything again. Folders always stay visible.

**Hidden files:** Alt+. shows or hides them.

**Tabs:** Ctrl+T opens a tab in the active panel and Ctrl+W closes it. Alt+PgUp and Alt+PgDn
switch. QC remembers your tabs for the next time.

**One big panel:** Ctrl+P hides the other panel. Ctrl+U swaps the two, and Ctrl+E opens the
same folder in both.

## When a key does nothing

Desktops and terminals keep some keys for themselves. KDE uses Alt+F1 and Alt+F2, for example,
and some terminals open their own menu with F10. There is always another way:

- **Esc and then a digit** is a function key: Esc 1 is F1, and Esc 0 is F10.
- **Shift+F1** and **Shift+F2** open the disk list, like Alt+F1 and Alt+F2.
- **Ctrl+K** finds every function by name, without its key.
- **F9** opens the menu, where the key is written next to each function.

You can also switch the shortcut off in the settings of your desktop or terminal.

Alt with a letter not working? Some terminals use it for their menu, which you can usually
switch off. **Ctrl+S** starts the same quick search.

## Moving around

| Key | Goes to |
|---|---|
| Enter | the folder under the cursor; for files, see [File associations](#file-associations) |
| Ctrl+PgUp | one folder up, from anywhere in the list |
| Alt+← and Alt+→ | the previous and the next folder, like in a browser |
| Alt and a letter | quick search: keep typing the name; ↓ and ↑ go to the next and previous match |
| Alt+F8 or Ctrl+F | visited folders, the most used on top; type a few letters to search |
| Ctrl+D | your favourite folders; Ins adds the current one, Del removes one |
| Alt+F10 | the folder tree of the whole disk |
| Alt+F1 and Alt+F2 | disks, favourites, the trash and SSH, for the left or right panel |

The command line understands `cd` as well, with an extra: if the folder does not exist, QC
looks through the folders you visited. `cd proj` takes you to `~/work/2026/projects`, for
example. `cd -` goes back.

## Selecting files

Without a selection, everything works on the file under the cursor. To handle several files:

- **Insert** selects a file and moves down. **Space** selects it and stays there; on a folder it
  also shows the size.
- **+** selects a group by name, such as `*.jpg;*.png`. **-** deselects a group, and **\***
  turns the selection around. + and \* leave folders alone, but for + you can tick *Folders too*.
- The **right mouse button** and Ctrl+click select too.

Selected files get a √ and another colour, and the bottom of the panel shows how many there are
and how large. The keys Space, +, - and \* only do this while the command line is empty.

## Copying, moving and deleting

| Key | Action |
|---|---|
| F5 | copy to the other panel |
| F6 | move to the other panel; type a new name instead to rename |
| Shift+F5 | copy the file under the cursor within the same folder |
| Shift+F6 | rename the file under the cursor |
| F7 | make a folder; `a/b/c` makes three at once |
| F8 | move to the trash |
| Shift+F8 | delete for good |

You can change the destination before you press Enter; ↓ next to a field marks earlier answers,
which Ctrl+↓ shows.

**Options when copying**
- *Follow links* copies the file a link points to, instead of the link. You need it to copy a link from
  your disk into a zip, to another computer or to a panel in root mode, because QC can't make links there.
- *Check afterwards* reads the copy back and compares it with the source. It takes longer, and is
  worth it for a backup or an old USB stick.

**While it runs**

| Key | Action |
|---|---|
| P | pause and go on |
| B | go on in the background, so that you can keep working |
| N | start now, if the task is waiting for another one |
| Esc | abort |

**Ctrl+B** lists the tasks in the background. Copy tasks wait for each other, because one after
the other is faster on one disk. Do you prefer them all at once? Switch off *Copy tasks wait for
each other* in the settings.

**The file already exists?** QC shows the date and size of both, and tells which is newer. You can
overwrite, skip, rename, or decide for all files at once: *All*, *Skip all* or *Only newer*. On your own
computer, *Append* adds the new file to the end of the old one.

A file is first copied under a temporary name. Aborting halfway, or a full disk, therefore leaves
the old file as it was. Only *Append* writes in the old file itself. On btrfs and xfs a copy on the
same disk is ready at once and takes no extra space until you change it.

## Undo and the trash

**Ctrl+Z** takes back what you deleted with F8, moved or renamed, including a multi-rename. It
first shows what will go back. Press it again for the action before that. It works for actions on
your own computer, until you close QC. It does not take back copies: delete those yourself. A file that
was overwritten does not come back either.

**Alt+Del** opens the trash, with everything in it, also what other programs put there. It is the
same trash that your desktop uses.

| Key | Action |
|---|---|
| Enter | put it back |
| F8 | delete it for good |
| Shift+F8 | empty the whole trash |

There is no trash inside archives, on other computers and in root mode. There F8 deletes for good,
and QC says so before it does.

## Viewing and editing

**F3** opens the viewer. It also handles very large files, because it only reads the part you see.

- **F7** searches for text, hexadecimal bytes or a regular expression; **n** and **N** go on.
- **F4** switches between text and hexadecimal.
- **F5** goes to a line (`120`), an offset (`0x100`) or a percentage (`50%`).
- **F8** tries another text encoding, for old files with strange characters.
- **+** and **-** go to the next and the previous file in the folder.
- A Commodore 64 program in BASIC (`.prg`) opens as a listing. **F9** switches between that and the bytes.

F3 on a folder calculates its size.

**F4** opens the editor, and **Shift+F4** makes a new file. It has syntax colours, undo, search and
replace, and uses the system clipboard. The keys are the ones you know: Ctrl+C, Ctrl+X, Ctrl+V,
Ctrl+Z, and Ctrl+S or F2 to save. F1 shows the rest. It opens files up to 64 MB.

Copying and cutting reach the system clipboard on Wayland and X11, with the programs from the
[installation page](install.md#what-it-needs). On X11, Ctrl+V only pastes what you copied in QC itself. For
text from another program, use the paste key of your terminal, often Ctrl+Shift+V.

Do you prefer your own editor? *Options › Settings* has a switch to let F4 start `$EDITOR`. If `$VISUAL` is
set too, that one is used.

![Commodore 64 theme](c64.png)

## The command line

Just start typing: the text goes to the command line below the panels, and Enter runs it in the
folder of the active panel.

| Key | Action |
|---|---|
| Tab | complete a name or command |
| Alt+Enter or Ctrl+J | put the names of the selected files on the line |
| Ctrl+↑ and Ctrl+↓ | earlier commands; Alt+F9 lists them |
| Ctrl+O | look at the output of earlier commands |
| Ctrl+G | open a shell in this folder; `exit` brings you back |
| Ctrl+Y or Esc | clear the line |

**Help with commands.** Type `?` for a list with examples of terminal commands, or `? disk` to search
it. Enter puts one on the command line, with your selected files filled in, and does not run it.
You complete it first: words in capitals are for you to fill in. F1 opens the manual page.

![Help with terminal commands](commands.png)

When the active panel shows another computer, commands run there. In [root mode](#files-that-need-root)
they run as root.

## Archives

**Enter** on an archive opens it like a folder. Copy files out with F5, look at them with F3.

| Type | Read | Change |
|---|---|---|
| zip, jar, war, apk, cbz, whl, xpi | yes | yes: copy into it, make folders, delete, edit |
| tar, also with gz, bz2, xz or zst | yes | no |
| 7z, rar, cbr, iso, rpm, deb, cab, arj, lzh, lha, cpio, dmg, wim | with `7z` | no |
| d64, d71, d81 (Commodore disk images) | yes | no |

You can't rename or copy files inside a zip. A zip in another archive or on another computer is
read-only: copy it to your own disk first.

**Alt+F5** packs the selected files as zip, tar.gz, tar.xz, tar.zst, tar or 7z. **Alt+F6** unpacks
archives, each in its own folder unless you switch that off. For tar.zst you need Python 3.14 or newer,
and for 7z the program `7z`.

A zip gets the file that a link points to, not the link. Links to folders are left out, and QC tells you
which. A tar keeps links as they are.

Files such as `.docx` and `.epub` are zip files inside, but Enter opens them with their own program.

## USB sticks and disks

**Alt+F1** (or Shift+F1) opens the list for the left panel, and Alt+F2 for the right one. It shows
all disks with their free space, your favourites, the trash and SSH.

- A disk marked *(not mounted)* is connected but not in use yet. **Enter** mounts and opens it.
- A disk marked **⏏** can be taken out. **Del** removes it safely: QC writes everything that is still
  waiting, and tells you when you can take it out.

This uses `udisksctl`, like your desktop, so it normally needs no root. If a password is needed
after all, the system asks for it.

## Other computers over SSH

Choose *SSH connection…* in the disk list (Alt+F1). QC offers the computers from `~/.ssh/config` and
the ones you used before, or you type `user@computer`. A password or a question about the host key
appears on the normal screen.

After that, the panel works like any other: copy both ways, view, edit, rename and delete. A file
you edit is fetched, and written back when you save it. Deleting is for good, as there is no trash
on the other side. *Compare folders* works too, but [most tools need a local folder](#finding-files).

The connection uses your own `ssh` program with your own keys and settings, and stays open for
five minutes after the last use. For a computer on another port, or with its own key, add it to
`~/.ssh/config`:

```
Host nas
    HostName 192.168.1.20
    User me
    Port 2222
```

The other computer needs the GNU versions of `find`, `cp` and `sha256sum`, as every normal Linux has.
Small systems with BusyBox, and some NAS boxes, do not have them by default.

## Files that need root

May you not write somewhere? QC offers to go on as root, after a clear warning, and `sudo` asks for
your password. **Ctrl+X** switches root mode on and off by hand.

In root mode the title of the panel is red. QC itself never runs as root: only the separate
commands for that panel do, such as copying one file. **What you type on the command line there runs as
root too, and Ctrl+G opens a root shell.** The other panel stays yours. There is no trash and no undo in
root mode, so take your time.

You can copy, move, rename, delete, view, edit, make folders and compare in root mode.
[Most other tools](#finding-files) don't work there, such as *Attributes*. Use a command instead, for
example `chown`.

## Finding files

This tool and most others below only work in ordinary folders on your own computer: not in an archive, over
SSH or in root mode. *Compare folders* and *Compare files* do work there.

**Alt+F7** searches from the current folder down. You can combine:

- **Name:** `report` finds every name with that word in it; `*.jpg;*.png` finds these types.
- **Contents:** text or a regular expression.
- **Size:** at least `10M`, for example.
- **Date:** changed in the last so many days.
- Hidden files, folders, and whether to stay on one disk.

In the list of results, Enter goes to the file, F3 views it and F4 edits it. **F5 puts all results in a
panel**, where you can select, copy and delete them like in a folder.

## Comparing and synchronizing folders

Open one folder in each panel, and choose from the *Commands* menu.

**Compare folders** marks what differs, so that you can copy it with F5.

| Choice | Compares |
|---|---|
| Date and size | quick; selects the newest of each |
| Size only | useful when dates were lost |
| Full contents | reads every file in the two folders |
| Full contents, with all subfolders | the whole tree, and gives a list of the differences |

The last one is the way to check a backup. It also works over SSH: the other computer
calculates checksums itself, so the files do not travel. Enter in the list goes to the file.

**Synchronize folders** makes the files in two local folders the same, with all subfolders. Choose the
direction: both ways with the newest file winning, or a mirror from one side to the other. A mirror also
deletes what is only on the other side. You can also let it compare the contents instead of the dates,
and include hidden files. You then see the whole plan, and nothing happens until you agree:

| Key | Action |
|---|---|
| Space, ← or → | change the direction for this file |
| - | skip it |
| Del | delete it, if it is on one side only |
| F3 | show the difference |
| Enter | carry out the plan |

A file marked **≠** differs, but neither side is newer. Nothing happens to it until you choose a
direction.

Files that are deleted go to the trash, but files that are overwritten do not. Empty folders are not
copied, and folders are never deleted.

**Compare files** shows the difference between two selected files, or between the files under the
cursor in both panels. With very large files this can take long, and Esc does not stop it.

## Renaming many files

Select the files and press **Ctrl+N**. The *mask* describes the new name:

| In the mask | Becomes |
|---|---|
| `[N]` | the old name, without extension |
| `[N1-3]` | the first three characters of it |
| `[E]` | the extension |
| `[C]` | a counter; `001` as its start gives three digits |
| `[D]` | today's date |

Some examples:

| You want | Mask | Find → Replace |
|---|---|---|
| `IMG_4711.jpg` → `holiday 001.jpg` | `holiday [C].[E]`, counter `001` | |
| `my_old_song.mp3` → `my old song.mp3` | `[N].[E]` | `_` → a space |
| `notes.txt` → `2026-05-01 notes.txt` | `[D] [N].[E]` | |

You can also change the letters to lower case, upper case or a first capital. *Preview* shows every
old and new name first. Enter then renames, Esc goes back to change something, and Ctrl+Z takes it
all back afterwards. If one file can't be renamed, all of them keep their old names.

## Git

In a git repository every file shows its state next to its name:

| Mark | Meaning |
|---|---|
| M | changed |
| + | new |
| ! | in conflict |
| · | ignored |

**Ctrl+F8** opens the Git screen, with everything that changed.

![The Git screen](git.png)

| Key | Action |
|---|---|
| Enter | show the differences in this file |
| Space | choose this file for the commit, or take it out again (√) |
| A | choose everything |
| C | write a message and commit |
| L | history |

This screen has a few more signs: **-** is a deleted file, **R** a renamed one, and **±** a file that was
changed again after you chose it. With conflicts (**!**) you can't choose everything or commit: solve them
first, and then press Space on each file. A commit also runs the hooks of the repository.

QC never pushes or pulls: use the command line for that. In a repository that brings its own programs
along (*filters*), the screen stays closed for safety, because only looking would already run them.

## Disk usage, duplicates and other tools

In the *Commands* menu:

- **Disk usage** shows what takes up the space, the largest first. Enter goes deeper, and F5 opens
  the folder you are looking at in the panel.
- **Duplicate files** compares contents, not names. The result comes in a panel, with every copy
  except the first selected. Look at it before you press F8.

In the *Files* menu:

- **Attributes** (Ctrl+A): permissions, owner and time, also for everything in subfolders. With several
  files you see the values of the first one. Pressing OK without a change gives all of them the
  permissions of the first one. If you only change the owner or the time, the permissions stay as they are.
- **Create link**, symbolic or hard.
- **Split** and **Join**: cut a large file into parts, and put them together again.
- **Checksum**: SHA-256, SHA-1, MD5, SHA-512 or BLAKE2.

## System, network and services

**Ctrl+V** opens three screens. Tab goes to the next one and F10 closes them.

**System** shows the processor, memory, disks and programs. C, M, N and P sort the programs by
processor, memory, name or number. Del stops the chosen one, after a question.

![System information](system.png)

**Network** shows the speed, addresses and connections, and which ports are open. ← and → choose a
network connection.

**Services and log** lists the systemd services, with failed ones on top. The lower half shows the log
of the chosen service. Enter opens its log since the computer started, and E shows all errors since then.
Both show the last 5000 lines at most. Reading them can take a while, and Esc does not stop it. Some logs
are only visible for administrators.

![Services and log](services.png)

## Settings, themes and languages

Everything is in the *Options* menu.

**Settings** has switches for the trash, waiting copy tasks, waiting for a key after a command, hidden
files, folders first, the menu bar, your own editor, a question before quitting, and starting QC with
every terminal.

**Colour theme:** Norton blue, night, light, Commodore 64, black and white, a green or amber monitor,
high contrast on black, and two for colour-blind people: red-green and blue-yellow.

**Language:** English, Dutch, Frisian, Gronings, Spanish (also for Argentina), French, German, Italian,
Portuguese (also for Brazil), Polish, Turkish, Indonesian, Vietnamese, Russian, Ukrainian, Chinese,
Japanese, Korean, Hindi, Arabic and Klingon. After switching you can keep the new language or go
back. Arabic depends on how well your terminal supports text from right to left. Klingon has no words
for many computer terms, so some of those are described and others stay in English.

**Screensaver:** a starry sky, warp speed or both in turn. It starts after 5 minutes without a key; you can
change that or switch it off. Shift+F9 starts it right away.

![Screensaver](screensaver.png)

## The user menu

**F2** opens a menu with your own commands. Change it with *Options › Edit user menu*. A line without
indentation is an item, starting with its key; the indented lines below it are run:

```
b  Back up selection to the other panel
    rsync -avh --progress %s %D/

p  Make the picture smaller
    magick %f -resize %{Width in pixels:} small-%f
```

| Code | Becomes |
|---|---|
| `%f` | the file under the cursor |
| `%s` | all selected files |
| `%d` | this folder |
| `%F` | the file under the cursor in the other panel, with its whole path |
| `%D` | the folder of the other panel |
| `%{question}` | your answer to a question |
| `%%` | a percent sign |

Names are quoted automatically, so spaces are no problem. Don't put quotes around the codes yourself.
The commands only run when the active panel shows a folder on your own computer, and not in root mode.

## File associations

Enter opens a file with the program of your desktop, or in the viewer if it is text. **A program or script
that is executable is run**: use F3 if you only want to look at it. Archives open as a folder.

To choose another program for a type of file, use *Options › Edit file associations*:

```
*.pdf = okular %f &
*.mp3 = mpv %f
```

The first line that fits is used. `&` at the end starts the program without waiting for it. Leave it
out for programs that run in the terminal.

## Files QC keeps

| Where | What |
|---|---|
| `~/.config/qc/menu` | your user menu |
| `~/.config/qc/assoc` | file associations |
| `~/.config/qc/state.json` | settings, tabs, favourites, and the history of folders, commands and dialogs |

Command history is stored as plain text, so don't type passwords on the command line. Delete
`state.json` while QC is closed to start afresh. QC makes no connections of its own and sends
nothing to anyone.

## Starting from the command line

```
qc [LEFT] [RIGHT]       start with these folders
qc -v FILE              view only
qc -e FILE              edit only
qc --saver              screensaver only
qc --cwd-file FILE      write the last folder to FILE on exit
qc --shell-init         shell function: stay in the last folder after quitting
qc --version            version number
```

`qc -e` also works as your editor elsewhere, for example with
`git config --global core.editor "qc -e"`.

## All keys

These are the same lists that F1 shows.

<!-- keys: a test checks that these tables are the same as qclib/help.py -->

### Main screen

| Function keys | |
|---|---|
| F1 | Help |
| F2 | User menu |
| F3 | View; on a folder: its size |
| Shift+F3 | View as hex |
| F4 | Edit |
| Shift+F4 | New file |
| F5 | Copy |
| Shift+F5 | Copy within this folder |
| F6 | Move or rename |
| Shift+F6 | Rename |
| F7 | New folder |
| F8 | Move to trash |
| Shift+F8 | Delete permanently |
| F9 | Menu bar |
| Shift+F9 | Start screensaver now |
| F10 | Quit |
| Alt+F1/F2, Shift+F1/F2 | Disks, left or right panel |
| Alt+F5/F6 | Pack / unpack |
| Alt+F7 | Find files |
| Alt+F8, Ctrl+F | Visited folders |
| Alt+F9 | Command history |
| Alt+F10 | Folder tree |
| Ctrl+F1/F2 | Hide a panel |
| Ctrl+F3..F7 | Sort by name, extension, time, size, none |
| Ctrl+F8 | Git: changes, commit, history |

| Panels | |
|---|---|
| Tab | Other panel; completes text on the command line |
| Enter | Open folder, archive, disk image or file |
| Ctrl+PgUp/PgDn | Folder up / open |
| Alt+a..z, Ctrl+S | Quick search by name |
| Alt+←/→ | Previous / next folder |
| Ctrl+T/W | Open / close tab |
| Alt+PgUp/PgDn | Switch tabs |
| Ctrl+Q/L | Quick view / info in the other panel |
| Ctrl+U | Swap panels |
| Ctrl+E | Same folder in other panel |
| Ctrl+P | Hide the other panel |
| Ctrl+D | Favourite folders |
| Alt+. | Hidden files on/off |
| Ctrl+R | Refresh |

| Selecting | |
|---|---|
| Insert | Select and move down |
| Space | Select; also shows the size of a folder |
| + - \* | Select, deselect or invert a group |

| Files | |
|---|---|
| Ctrl+A | Attributes: mode, owner, time |
| Ctrl+N | Rename several files |
| Ctrl+Z | Undo deleting, moving or renaming |
| Alt+Del | Trash: look, restore or empty |
| Ctrl+B | Background tasks |
| Ctrl+X | Root mode on/off |
| Ctrl+V | System, network, services |
| M + ! · | Git: modified, new, conflict, ignored |

| Command line | |
|---|---|
| ? word | Search examples of terminal commands |
| cd word | Jump to a visited folder with this word |
| Ctrl+↑/↓ | Previous / next command |
| Alt+Enter, Ctrl+J | Insert file name |
| Ctrl+O | Show output of commands |
| Ctrl+G | Shell in this folder |
| Ctrl+Y | Clear the line |

### Viewer

| Function keys | |
|---|---|
| ↑ ↓ PgUp PgDn Home End | Scroll |
| F2 | Wrap lines on/off; when off, ← and → scroll |
| F4 | Hex / text |
| F5 | Go to a line, offset (0x100) or percentage (50%) |
| F6 | Edit |
| F7 | Search: text, hex or regex |
| n / N | Next / previous match |
| F8 | Text encoding |
| F9 | C64 BASIC listing of a PRG on/off |
| + / - | Next / previous file in the folder |
| F3, F10, Esc, q | Close |

### Editor

| Function keys | |
|---|---|
| F2, Ctrl+S | Save |
| Shift+F2 | Save as |
| Shift+←↑↓→ | Select |
| F3 | Marking on/off |
| Ctrl+A | Select all |
| Ctrl+C/X/V | Copy, cut, paste through the system clipboard |
| Ctrl+Z/R | Undo / redo |
| F7, Ctrl+F | Search |
| Shift+F7 | Find next |
| F4 | Find and replace |
| F8 | Delete selection or line |
| Ctrl+Y | Delete line |
| Tab, Shift+Tab | Indent; also works on selected lines |
| F9, Ctrl+G | Go to line |
| F10, Esc | Close |

<!-- /keys -->

## Questions

**Can it damage my files?** QC asks before it deletes or overwrites, uses the trash where it can, and
leaves the old file intact when a copy fails. Still, keep a backup of what matters, as with any program
that handles files.

**Does it run on macOS or BSD?** It was made for Linux and has not been tried elsewhere. The system
screens read Linux files, so at least those will not work.

**How does it compare to Midnight Commander?** Both have two panels and mostly the same keys. QC does
not run mc's scripts or read its settings.

**A translation is wrong. Where do I fix it?** In `qclib/lang_xx.py`, one line for each text. You can change it in
your own copy, or post an issue.

**I found a bug.** [Open an issue](https://github.com/ErikBosman/quick-commander/issues), and tell what you
did, what happened, and which distribution, terminal and `qc --version` you use. It may not be fixed:
this is a personal project.

**May I make my own version?** Yes. Fork it and turn it into whatever you like, as long as you keep the
[licence text](../LICENSE) with it.
