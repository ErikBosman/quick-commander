# QuickCommander (QC)

A two-panel file manager for the terminal, in the spirit of the later Norton
Commanders, with today's extras. It only needs Python 3.12+; there are no other
dependencies (`7z` and `ssh` are used when available).

> **Made with AI, open to all.** The code, texts and translations were written by
> Claude, an AI model by Anthropic, at the request and under the direction of
> [ErikBosman](https://github.com/ErikBosman). Everyone may read, use, change and share
> it under the [MIT licence](LICENSE).

![Panels](docs/panels.png)

## Install

```sh
./install.sh            # into ~/.local/bin, no root needed
qc                      # start
./install.sh --remove   # uninstall
```

**Options › Settings** has a switch to start QC whenever a terminal opens. It adds a
marked block to `~/.bashrc` or `~/.zshrc`, and removes it when you switch it off.

To stay in the last visited folder after quitting, add this to `~/.bashrc`:

```sh
eval "$(command qc --shell-init)"
```

## Features

**Panels** — full, brief, long, info, folder tree and quick view; tabs, filters,
natural sorting (`9` before `10`), quick search with Alt+letter, favourites,
mouse support. In a git repository each file shows whether it is modified, new,
ignored or in conflict. Visited folders are ranked by use: a few letters after Alt+F8,
or `cd word`, take you back.

**Files** — copy and move with progress, pause and background mode; instant on
btrfs/xfs thanks to reflinks; an aborted copy leaves the old file intact. F8 uses
the desktop trash, Ctrl+Z takes back deleting, moving and renaming, and Alt+Del shows
the whole trash, to restore, delete or empty. Copies can be checked afterwards: QC reads
them back and compares them with the source. Copies in the background wait for each
other, which is faster on one disk; N starts one right away.

**USB sticks** — Alt+F1 also lists disks that are not mounted: Enter mounts one, Del
removes it safely. This uses `udisksctl`, like the desktop, so no root is needed.

**Git** — Ctrl+F8 lists what changed: look at the differences, choose files with Space,
commit, and browse the history.

**Archives as folders** — zip (writable too), tar.*, and through 7z also 7z, rar,
iso, rpm, deb and more. **C64**: open d64, d71 and d81 images, and read BASIC
listings of `.prg` files with F3.

**SSH** — browse other computers and copy both ways. The other side needs GNU
`find` (so Linux). *Compare folders* can check a whole backup by contents: the other
computer calculates its own checksums, so no files travel.

**Root when needed** — may you not write somewhere? QC offers to go on as root through
`sudo`, after a clear warning; Ctrl+X switches by hand. The panel title turns red, and QC itself never runs
as root: only the separate commands do.

**System and network** — Ctrl+V shows processor, memory, disks and programs live; Tab
goes to the network, with speeds, addresses, connections and listening ports, and then
to the systemd services: failed ones first, each with its log. C, M, N
and P sort the programs by processor, memory, name or number.

**Help with commands** — `?` on the command line lists examples of terminal commands,
`? disk` searches them, and Enter puts one on the command line to complete.

**Tools** — find by name, contents, size and date; compare and synchronize
folders; multi-rename with preview; file differences; disk usage; duplicate
files; checksums; split and join; mode, owner and time.

**Viewer and editor** — hex, regex search, text encodings, large files; an editor
with syntax colours, undo, find and replace, and the system clipboard.

**Screensaver** — starry sky or warp speed, after a number of minutes you
choose.

![Commodore 64 theme](docs/c64.png)
![Quick view](docs/quickview.png)
![System information](docs/system.png)
![Screensaver](docs/screensaver.png)

## Themes

**Options › Colour theme**: Norton blue, night, light, Commodore 64, black and white, a
green or amber monitor, high contrast on black, and two for colour-blind people:
red-green (blue against orange) and blue-yellow (blue-green against red). The tests
calculate the contrast and simulate what a colour-blind person sees.

## Languages

English is the default. Choose another one with **Options › Language**: Dutch,
Spanish, French, German, Italian, Portuguese, Polish, Turkish, Indonesian,
Vietnamese, Russian, Ukrainian, Chinese, Japanese, Korean, Hindi or Arabic. Arabic depends on your terminal's support for right-to-left
text. Translations live in `qclib/lang_xx.py`; corrections are welcome.

## Keys

F1 lists them all; **Ctrl+K** finds every function by name. Does your desktop
catch a key (KDE takes Alt+F1 and Alt+F2, for example)? Press Esc and then a digit
(Esc 0 = F10), or use Shift+F1/F2 for the disk list.

## Configuration

In `~/.config/qc`: `menu` (user menu, F2), `assoc` (which program opens which
file) and `state.json`. Edit the first two from the Options menu.

## Tests

```sh
python3 -m unittest discover -s tests
```

## The code

Plain Python without dependencies, meant to be read. Start with the overview in
[`qclib/__init__.py`](qclib/__init__.py); each module explains at the top what it does and
why it works that way. `ruff check` and `ruff format` keep the style the same. Bug
reports, translations and pull requests are welcome.
