# QuickCommander (QC)

**A fast two-panel file manager for the terminal**, in the spirit of the later Norton
Commanders, with today's extras: archives and other computers as folders, undo, Git, USB
sticks, and live system screens. In 23 languages, with only Python as a requirement.

**[Install](docs/install.md)** · **[Manual](docs/manual.md)** ·
[All keys](docs/manual.md#all-keys) · [Report a problem](https://github.com/ErikBosman/quick-commander/issues)

Nederlands: [handleiding](docs/nl/manual.md) ·
Français : [installation](docs/fr/install.md), [manuel](docs/fr/manual.md) ·
Deutsch: [Installation](docs/de/install.md), [Handbuch](docs/de/manual.md)

**Quick guide on one page:** [English](docs/quick/en.md) · [Nederlands](docs/quick/nl.md) · [Frysk](docs/quick/fy.md) · [Grunnegs](docs/quick/gos.md) · [Español](docs/quick/es.md) · [Español (Argentina)](docs/quick/es_AR.md) · [Français](docs/quick/fr.md) · [Deutsch](docs/quick/de.md) · [Italiano](docs/quick/it.md) · [Português](docs/quick/pt.md) · [Português (Brasil)](docs/quick/pt_BR.md) · [Polski](docs/quick/pl.md) · [Türkçe](docs/quick/tr.md) · [Bahasa Indonesia](docs/quick/id.md) · [Tiếng Việt](docs/quick/vi.md) · [Русский](docs/quick/ru.md) · [Українська](docs/quick/uk.md) · [中文](docs/quick/zh.md) · [日本語](docs/quick/ja.md) · [한국어](docs/quick/ko.md) · [हिन्दी](docs/quick/hi.md) · [العربية](docs/quick/ar.md)

![Panels](docs/panels.png)

> **Made with AI, open to all.** The code, texts and translations were written by
> Claude, an AI model by Anthropic, at the request and under the direction of
> [ErikBosman](https://github.com/ErikBosman). Everyone may read, use, change and share
> it under the [MIT licence](LICENSE).

## Install

For Linux with Python 3.12 or newer. No root needed:

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

The [installation page](docs/install.md) has the commands for Fedora, Ubuntu, Mint, Debian,
Arch, openSUSE, RHEL, Rocky, Alma, Alpine, Void, Gentoo, NixOS and WSL, and helps when your
Python is too old. Update with `git pull && ./install.sh`; remove with `./install.sh --remove`.

## Three keys to start with

| Key | What it does |
|---|---|
| **F1** | shows all keys |
| **F9** | opens the menu |
| **Ctrl+K** | finds any function by name |

Tab switches between the panels, Enter opens, F5 copies to the other side and F10 quits. New to
two panels? Follow [the first five minutes](docs/manual.md#the-first-five-minutes).

Does your desktop catch a key? Press Esc and then a digit: Esc 0 is F10.
[More about that](docs/manual.md#when-a-key-does-nothing).

## What it can do

| | |
|---|---|
| **[Panels](docs/manual.md#the-screen)** | six views, tabs, filters, natural sorting, quick search, mouse |
| **[Files](docs/manual.md#copying-moving-and-deleting)** | background copying with pause and a queue, checking afterwards, instant copies on btrfs and xfs |
| **[Undo and trash](docs/manual.md#undo-and-the-trash)** | Ctrl+Z for deleting, moving and renaming; the trash of your desktop |
| **[Archives](docs/manual.md#archives)** | zip, tar, 7z, rar, iso, rpm, deb and Commodore disk images, opened as folders |
| **[USB sticks](docs/manual.md#usb-sticks-and-disks)** | mount with Enter, remove safely with Del |
| **[SSH](docs/manual.md#other-computers-over-ssh)** | browse other computers, copy both ways, check a backup by contents |
| **[Root when needed](docs/manual.md#files-that-need-root)** | only for the separate commands, after a warning |
| **[Viewer and editor](docs/manual.md#viewing-and-editing)** | hex, regex, encodings, large files, syntax colours |
| **[Tools](docs/manual.md#finding-files)** | find, compare, synchronize, multi-rename, duplicates, disk usage |
| **[Git](docs/manual.md#git)** | marks in the panels; differences, commit and history |
| **[System](docs/manual.md#system-network-and-services)** | live processor, memory, network and systemd services |
| **[Command help](docs/manual.md#the-command-line)** | `? disk` finds examples of terminal commands |

![The Git screen](docs/git.png)
![System information](docs/system.png)

## Themes and languages

Ten colour themes, including high contrast and two for colour-blind people. The tests
calculate the contrast and simulate what a colour-blind person sees.

![Commodore 64 theme](docs/c64.png)

English, Dutch, Frisian, Gronings, Spanish (also for Argentina), French, German, Italian,
Portuguese (also for Brazil), Polish, Turkish, Indonesian, Vietnamese, Russian, Ukrainian, Chinese,
Japanese, Korean, Hindi, Arabic and Klingon. The translations were made by AI too, so they may
contain mistakes.

## The code

Plain Python without dependencies, meant to be read. Start with the overview in
[`qclib/__init__.py`](qclib/__init__.py); each module explains at the top what it does and why it
works that way.

```sh
./qc                                    # try it without installing
python3 -m unittest discover -s tests   # run the tests
ruff check && ruff format               # keep the style the same
```

## Issues and forks

You are welcome to [post an issue](https://github.com/ErikBosman/quick-commander/issues): a bug, an
idea or a better translation. Please don't count on a change, though. This is a personal
project, and I might not change the tool.

Want to turn it into something else? Fork it and make it your own. That is fine, and the
[MIT licence](LICENSE) allows it: just keep the licence text with it.
