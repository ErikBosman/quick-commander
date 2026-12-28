# Installing QuickCommander

[README](../README.md) · **Install** · [Manual](manual.md)

**English** · [Français](fr/install.md) · [Deutsch](de/install.md)

QC is a set of plain Python files. Installing copies them into your home folder, so no
root is needed and nothing else on your computer changes.

- [In short](#in-short)
- [What it needs](#what-it-needs)
- [Your distribution](#your-distribution):
  [Fedora](#fedora) ·
  [Ubuntu, Mint, Pop!_OS](#ubuntu-linux-mint-pop_os-zorin) ·
  [Debian, Raspberry Pi OS](#debian-raspberry-pi-os-mx-linux) ·
  [Arch, Manjaro](#arch-manjaro-endeavouros-cachyos) ·
  [openSUSE](#opensuse) ·
  [RHEL, Rocky, Alma](#rhel-rocky-linux-almalinux-centos-stream) ·
  [Alpine](#alpine) ·
  [Void](#void) ·
  [Gentoo](#gentoo) ·
  [NixOS](#nixos) ·
  [Windows (WSL)](#windows-through-wsl)
- [When your Python is too old](#when-your-python-is-too-old)
- [After installing](#after-installing)
- [Updating and removing](#updating-and-removing)
- [Problems](#problems)

## In short

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

No git? Download the files instead:

```sh
curl -L https://github.com/ErikBosman/quick-commander/archive/refs/heads/main.tar.gz | tar xz
cd quick-commander-main
./install.sh
```

The installer looks for a suitable Python by itself. If something is missing, it shows the
command for your distribution; it never installs packages on its own.

Just trying it out? `./qc` in the downloaded folder starts it without installing.

## What it needs

**Required:** Linux, and Python 3.12 or newer with its `curses` module. Nothing from PyPI.

**Optional.** QC works without these, and uses them when they are there:

| Program | What it adds | Usual package |
|---|---|---|
| `7z` | open 7z, rar, iso, rpm, deb, cab and more, and make 7z files | `7zip` |
| `git` | marks for changed files, and the Git screen | `git` |
| `ssh` | folders on other computers | `openssh-client` or `openssh-clients` |
| `udisksctl` | mount and safely remove USB sticks | `udisks2` |
| `wl-copy` | the system clipboard in the editor, on Wayland | `wl-clipboard` |
| `xclip` | on X11: what you copy in the editor goes to the system clipboard | `xclip` |
| `xdg-open` | open files with the programs of your desktop | `xdg-utils` |
| `sudo` | go on as root where you may not write | `sudo` |

On X11, Ctrl+V in the editor only pastes what you copied in QC. For text from another program, use the
paste key of your terminal. Most desktops already have `xdg-open`, so it is not in the commands below.

The *Services and log* screen needs systemd. Zip and tar files work without any extra
program.

Is it Wayland or X11? `echo $XDG_SESSION_TYPE` tells you.

## Your distribution

Each block installs Python and the optional programs. Leave out what you don't want, then
follow [In short](#in-short).

### Fedora

```sh
sudo dnf install python3 git 7zip openssh-clients udisks2 wl-clipboard xclip
```

On the immutable editions (Silverblue, Kinoite) QC installs in your home folder like
anywhere else.

### Ubuntu, Linux Mint, Pop!_OS, Zorin

For Ubuntu 24.04 and newer, and everything based on it, such as Mint 22:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Ubuntu 22.04 and Mint 21 have Python 3.10, which is too old. Install the optional programs
with `p7zip-full` instead of `7zip`, and get a
[newer Python next to it](#when-your-python-is-too-old).

### Debian, Raspberry Pi OS, MX Linux

For Debian 13 (trixie) and newer, and everything based on it:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Rar files need one more package, `7zip-rar`, from Debian's *non-free* section.

Debian 12 (bookworm) has Python 3.11, which is too old. Install the optional programs with
`p7zip-full` instead of `7zip`, and get a
[newer Python next to it](#when-your-python-is-too-old).

### Arch, Manjaro, EndeavourOS, CachyOS

```sh
sudo pacman -S --needed python git 7zip openssh udisks2 wl-clipboard xclip
```

### openSUSE

For Tumbleweed and Leap 16. Here `curses` is a separate package:

```sh
sudo zypper install python3 python3-curses git 7zip openssh-clients udisks2 wl-clipboard xclip
```

If Leap does not know `7zip`, leave it out: only the archive types in the table above need it.

The Python of Leap 15 is too old: get a [newer one next to it](#when-your-python-is-too-old).

### RHEL, Rocky Linux, AlmaLinux, CentOS Stream

Version 10 has Python 3.12:

```sh
sudo dnf install python3 git openssh-clients udisks2
```

Version 9 has Python 3.9, but offers 3.12 next to it. The installer finds that by itself:

```sh
sudo dnf install python3.12 git openssh-clients udisks2
```

`7z` comes from [EPEL](https://docs.fedoraproject.org/en-US/epel/). The package is called
`7zip` or `p7zip-plugins`, depending on the version.

### Alpine

For Alpine 3.20 and newer:

```sh
doas apk add python3 git 7zip openssh-client udisks2 lsblk wl-clipboard xclip findutils coreutils diffutils sudo
```

The last four are for root mode, which needs `sudo` and the full versions of the standard
tools instead of BusyBox.

### Void

```sh
sudo xbps-install -S python3 git 7zip openssh udisks2 wl-clipboard xclip
```

### Gentoo

```sh
sudo emerge --ask dev-lang/python dev-vcs/git app-arch/7zip net-misc/openssh sys-fs/udisks gui-apps/wl-clipboard x11-misc/xclip
```

Python needs the USE flag `ncurses`, which is on by default.

### NixOS

Add the programs to your configuration and rebuild:

```nix
environment.systemPackages = with pkgs; [ python3 git p7zip wl-clipboard xclip ];
services.udisks2.enable = true;
```

Then run `./install.sh` as usual. Don't run it inside `nix-shell`: the installed `qc` would
then point to a Python that the garbage collector may remove.

### Windows, through WSL

Install a distribution such as Ubuntu with `wsl --install`, open it, and follow the steps for
that distribution. Windows Terminal works well with the colours and the mouse. QC does not
run on Windows itself.

### Another distribution

You need Python 3.12 or newer with `curses`. This command tells whether you have it; no
answer means that all is well:

```sh
python3 -c 'import sys, curses; assert sys.version_info >= (3, 12)'
```

## When your Python is too old

Don't replace the system's Python: other programs depend on it. Put a newer one next to it.
[uv](https://docs.astral.sh/uv/getting-started/installation/) does that in your home folder,
without root:

```sh
uv python install 3.13
PYTHON="$(uv python find 3.13)" ./install.sh
```

`PYTHON=` works with any Python, for example one from pyenv. QC then always starts with it.

## After installing

**`qc: command not found`?** Then `~/.local/bin` is not in your PATH. Add this line to
`~/.bashrc` (or `~/.zshrc`), and open a new terminal:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

In fish, run `fish_add_path ~/.local/bin` once. Debian and Ubuntu add the folder by
themselves the next time you log in.

**Stay in the last folder after quitting.** Normally the terminal is back where it was. For
bash and zsh, add this line to the same file:

```sh
eval "$(command qc --shell-init)"
```

**Start QC with every terminal.** Switch it on under **Options › Settings** (bash and zsh). It
adds a marked block to `~/.bashrc` or `~/.zshrc`, and removes it when you switch it off. It
does not start over SSH or in scripts.

**For all users of a computer:**

```sh
sudo PREFIX=/usr/local ./install.sh
```

Now read [the first five minutes](manual.md#the-first-five-minutes) in the manual.

## Updating and removing

Update, in the folder you cloned. Your settings stay:

```sh
git pull
./install.sh
```

The installer does not remember `PREFIX` or `PYTHON`. Did you install with one of them? Then give it again
when you update, for example `PYTHON="$(uv python find 3.13)" ./install.sh`.

Remove:

```sh
./install.sh --remove
```

Use the same `PREFIX` if you installed with one. First switch off *Start QC when a terminal
opens*, if you use it. Your settings stay in `~/.config/qc`; delete that folder yourself if
you don't want them any more.

## Problems

**The installer says that `curses` is missing.** On openSUSE it is a separate package,
`python3-curses`. If you built Python yourself, install the development files of ncurses
first and build it again.

**Lines look like letters or question marks.** The terminal does not use UTF-8. `locale` should
show something like `en_US.UTF-8`.

**The colours are wrong.** `echo $TERM` should end in `256color`, for example
`xterm-256color`, or `tmux-256color` inside tmux.

**A function key does nothing.** The desktop or the terminal keeps it for itself. See
[When a key does nothing](manual.md#when-a-key-does-nothing).

**“Window too small for QC”.** It needs at least 40 columns and 10 lines.

**Something else?** [Open an issue](https://github.com/ErikBosman/quick-commander/issues), with
your distribution, your terminal and the output of `qc --version`.

## What was tested

The installer was run, and QC started, on Fedora 45, Ubuntu 24.04 and 26.04, Rocky Linux 10,
AlmaLinux 10, Debian 12 with Python from uv, the official Python images for Debian 13 and Alpine,
and with Python from nixpkgs. The package commands for the other distributions have not been
run there. Is a name wrong? Please open an issue.
