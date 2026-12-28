# QuickCommander yIjom!

[README](../../README.md) · **jom** · [paq](manual.md)

[English](../install.md) · [Français](../fr/install.md) · [Deutsch](../de/install.md) · **tlhIngan Hol**

> *Klingon has no official words for many computer terms. Those are described with other words
> or left in English; the [word list](manual.md#mumey) explains them. This page was
> translated by an AI and no Klingon speaker has checked it. If you need to be certain, read the
> [English page](../install.md).*

Python ta'mey neH 'oH QC'e'. juHlIj ngaSwI'Daq ta'mey lan jomwI'. root DapoQbe'. De'wI'lIj choHbe'.

- [nom](#nom)
- [nuq DapoQ?](#nuq-dapoq)
- [Linux SeghlIj](#linux-seghlij)
- [ngo'qu'chugh PythonlIj](#ngoquchugh-pythonlij)
- [jompu'DI'](#jompudi)
- [chu'moH; teq](#chumoh-teq)
- [Qagh](#qagh)

## nom

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

git Daghajbe'chugh, ta'mey yIlI':

```sh
curl -L https://github.com/ErikBosman/quick-commander/archive/refs/heads/main.tar.gz | tar xz
cd quick-commander-main
./install.sh
```

Python nej jomwI'. Dach vay'chugh, ra'meH mu'mey 'ang. latlh ngoqmey jombe'. DIvI' Hol jatlh jomwI'.

bIjom DaneHbe'chugh 'ach DawaH DaneHchugh, `./qc` yIlo'.

## nuq DapoQ?

**'ut:** Linux; Python 3.12 (pagh chu' law'); `curses`.

**'utbe'.** ngoqmeyvam Hutlhchugh QC, vaj Qap. ngoqmeyvam ghajchugh QC, vaj lo':

| ngoq | nuq chaw'? | package |
|---|---|---|
| `7z` | 7z, rar, iso, rpm, deb, cab je poSmoH | `7zip` |
| `git` | ta'mey choHlu'pu'bogh 'ang | `git` |
| `ssh` | latlh De'wI' ngaSwI'mey legh | `openssh-client`, `openssh-clients` |
| `udisksctl` | USB jengva' rar 'ej teq | `udisks2` |
| `wl-copy` | clipboard lo' (Wayland) | `wl-clipboard` |
| `xclip` | clipboard lo' (X11) | `xclip` |
| `sudo` | root mojlaH | `sudo` |

toy'wI'mey QonoS je Dalegh DaneHchugh, systemd DapoQ.

Wayland pagh X11? `echo $XDG_SESSION_TYPE` yIlo'.

## Linux SeghlIj

Python latlh ngoqmey je jom ra'meH mu'meyvam. ngoq DaneHbe'chugh, pongDaj yIteq. ghIq [nom](#nom) yIlaD.

### Fedora

```sh
sudo dnf install python3 git 7zip openssh-clients udisks2 wl-clipboard xclip
```

### Ubuntu, Linux Mint, Pop!_OS, Zorin

Ubuntu 24.04, Mint 22, chu' law' je:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

ngo'qu' Ubuntu 22.04 Mint 21 je Python. `p7zip-full` yIjom, `7zip` yIjomQo'. ghIq
[Python chu'](#ngoquchugh-pythonlij) yISuq.

### Debian, Raspberry Pi OS, MX Linux

Debian 13, chu' law' je:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

rar DapoSmoH DaneHchugh, `7zip-rar` yIjom (*non-free*).

ngo'qu' Debian 12 Python. `p7zip-full` yIjom, `7zip` yIjomQo'. ghIq [Python chu'](#ngoquchugh-pythonlij) yISuq.

### Arch, Manjaro, EndeavourOS, CachyOS

```sh
sudo pacman -S --needed python git 7zip openssh udisks2 wl-clipboard xclip
```

### openSUSE

Tumbleweed, Leap 16 je:

```sh
sudo zypper install python3 python3-curses git 7zip openssh-clients udisks2 wl-clipboard xclip
```

`7zip` Sovbe'chugh Leap, pongvam yIteq. ngo'qu' Leap 15 Python: [Python chu'](#ngoquchugh-pythonlij) yISuq.

### RHEL, Rocky Linux, AlmaLinux, CentOS Stream

10:

```sh
sudo dnf install python3 git openssh-clients udisks2
```

9:

```sh
sudo dnf install python3.12 git openssh-clients udisks2
```

`7z` ghaj [EPEL](https://docs.fedoraproject.org/en-US/epel/). `7zip` pagh `p7zip-plugins` 'oH pongDaj'e'.

### Alpine

Alpine 3.20, chu' law' je:

```sh
doas apk add python3 git 7zip openssh-client udisks2 wl-clipboard xclip findutils coreutils diffutils sudo
```

### Void

```sh
sudo xbps-install -S python3 git 7zip openssh udisks2 wl-clipboard xclip
```

### Gentoo

```sh
sudo emerge --ask dev-lang/python dev-vcs/git app-arch/7zip net-misc/openssh sys-fs/udisks gui-apps/wl-clipboard x11-misc/xclip
```

### NixOS

```nix
environment.systemPackages = with pkgs; [ python3 git p7zip wl-clipboard xclip ];
services.udisks2.enable = true;
```

ghIq `./install.sh` yIlo'. `nix-shell`Daq yIlo'Qo'!

### Windows (WSL)

`wsl --install` yIlo'. Ubuntu yIwIv. ghIq Ubuntu ra'meH mu'mey yIlo'. WindowsDaq Qapbe' QC; WSLDaq Qap.

### latlh Segh

Python 3.12 `curses` je DapoQ. Daghaj'a'? ra'meH mu'meyvam yIlo'. jangbe'chugh De'wI', vaj maj:

```sh
python3 -c 'import sys, curses; assert sys.version_info >= (3, 12)'
```

## ngo'qu'chugh PythonlIj

De'wI' Python yIteqQo'! latlh ngoqmey lutoy'. Python chu' yIchel.
[uv](https://docs.astral.sh/uv/getting-started/installation/) yIlo'; root poQbe':

```sh
uv python install 3.13
PYTHON="$(uv python find 3.13)" ./install.sh
```

## jompu'DI'

**`qc: command not found`?** `~/.bashrc`Daq (pagh `~/.zshrc`Daq) mu'meyvam yIghItlh. ghIq terminal chu' yIpoSmoH:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

**QC DamejDI', ngaSwI' DaleghtaHbogh DaratlhtaH DaneH'a'?** ta'vetlhDaq mu'meyvam yIghItlh:

```sh
eval "$(command qc --shell-init)"
```

**De'wI' lo'wI'pu' Hoch lutoy' DaneH'a'?**

```sh
sudo PREFIX=/usr/local ./install.sh
```

DaH [paq](manual.md) yIlaD.

## chu'moH; teq

QC chu' yISuq. DuHmeylIj choHbe':

```sh
git pull
./install.sh
```

QC yIteq:

```sh
./install.sh --remove
```

`~/.config/qc`Daq ratlh DuHmeylIj.

## Qagh

**ghItlh taQ DaleghtaH'a'?** UTF-8 poQ terminal. `locale` yIlo'.

**nguv Qagh'a'?** `echo $TERM` yIlo'. `256color` yInej.

**Qapbe''a' leQ?** [leQ Qapbe'bogh](manual.md#leq-qapbebogh) yIlaD.

**machqu' Qorwagh'a'?** 40 tut, 10 tlhegh je poQ QC.

**latlh Qagh?** [HIja', yIja'!](https://github.com/ErikBosman/quick-commander/issues) Linux SeghlIj, terminallIj, `qc --version` je
yIja'.

Qapla'!
