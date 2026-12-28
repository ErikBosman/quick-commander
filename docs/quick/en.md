# QuickCommander: quick guide

**English** · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

The main things on one page. Everything else is in the [full manual](../manual.md).

![Two panels](../panels.png)

## Install and start

You need Linux with Python 3.12 or newer, but no root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

If something is missing, see the [installation page](../install.md).

**Your language:** press F9 and choose *Options › Language…*.

## How it works

You see two panels, each with a folder. The panel with the bright bar is active. Files go from
the active panel to the other one.

1. Walk with ↑ and ↓. Enter opens a folder, and Enter on `..` goes back up.
2. Tab goes to the other panel. Open the folder where the files must go.
3. Press Tab again, put the bar on a file and press F5. Enter copies it.

## The most important keys

| Key | What it does |
|---|---|
| F1 | show all keys |
| F9 | open the menu |
| Ctrl+K | find any function by name |
| Tab | go to the other panel |
| Insert | select a file |
| F3 | view a file |
| F4 | edit a file |
| F5 | copy |
| F6 | move or rename |
| F7 | make a folder |
| F8 | move to the trash |
| Ctrl+Z | undo deleting, moving or renaming |
| Alt+F7 | find files |
| Alt+. | show or hide hidden files |
| F10 | quit |

The mouse works too: click, double-click to open, right-click to select.

**A key does nothing?** Your desktop may use it itself. Press Esc and then a digit: Esc 5 is F5,
and Esc 0 is F10.

## Good to know

- **Deleting:** F8 uses the trash, and Alt+Del opens it. Shift+F8 deletes for good. In archives, on
  other computers and as root there is no trash.
- **Archives:** Enter opens a zip, tar or 7z like a folder. Alt+F5 packs files and Alt+F6 unpacks them.
- **USB sticks:** Alt+F1 shows the disks. Enter opens a stick, and Del removes it safely.
- **Other computers:** choose *SSH connection…* in that same list.
- **Commands:** just type, and Enter runs the command in this folder. `? disk` looks for examples.
- **Root:** Ctrl+X switches root mode on and off. Be careful there: you can damage the system.

## Settings

Press F9 and open *Options*. There you find the settings, the colour themes (also for colour-blind
people), the language and the screensaver.
