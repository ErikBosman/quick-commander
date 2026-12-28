# Installer QuickCommander

[README](../../README.md) · **Installation** · [Manuel](manual.md)

[English](../install.md) · **Français** · [Deutsch](../de/install.md)

QC est un ensemble de simples fichiers Python. L'installation les copie dans votre dossier
personnel : pas besoin de root, et rien d'autre ne change sur votre ordinateur.

- [En bref](#en-bref)
- [Ce qu'il faut](#ce-quil-faut)
- [Votre distribution](#votre-distribution) :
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
  [Windows (WSL)](#windows-avec-wsl)
- [Si votre Python est trop ancien](#si-votre-python-est-trop-ancien)
- [Après l'installation](#après-linstallation)
- [Mettre à jour et désinstaller](#mettre-à-jour-et-désinstaller)
- [Problèmes](#problèmes)

## En bref

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Vous n'avez pas git ? Téléchargez les fichiers :

```sh
curl -L https://github.com/ErikBosman/quick-commander/archive/refs/heads/main.tar.gz | tar xz
cd quick-commander-main
./install.sh
```

Le script cherche lui-même un Python qui convient. S'il manque quelque chose, il affiche la
commande pour votre distribution ; il n'installe jamais de paquets tout seul. Ses messages sont
en anglais.

QC démarre en anglais. Pour passer au français : **F9**, *Options › Language…*, *Français*.

Vous voulez seulement l'essayer ? `./qc` dans le dossier téléchargé le lance sans l'installer.

## Ce qu'il faut

**Obligatoire :** Linux, et Python 3.12 ou plus récent avec son module `curses`. Rien de PyPI.

**Facultatif.** QC fonctionne sans ces programmes, et les utilise s'ils sont là :

| Programme | Ce qu'il apporte | Paquet habituel |
|---|---|---|
| `7z` | ouvrir 7z, rar, iso, rpm, deb, cab et d'autres, et créer des fichiers 7z | `7zip` |
| `git` | des marques pour les fichiers modifiés, et l'écran Git | `git` |
| `ssh` | les dossiers d'autres ordinateurs | `openssh-client` ou `openssh-clients` |
| `udisksctl` | monter et retirer les clés USB en sécurité | `udisks2` |
| `wl-copy` | le presse-papiers du système dans l'éditeur, sous Wayland | `wl-clipboard` |
| `xclip` | sous X11 : ce que vous copiez dans l'éditeur va dans le presse-papiers du système | `xclip` |
| `xdg-open` | ouvrir les fichiers avec les programmes de votre bureau | `xdg-utils` |
| `sudo` | continuer en root là où vous n'avez pas le droit d'écrire | `sudo` |

Sous X11, Ctrl+V dans l'éditeur ne colle que ce que vous avez copié dans QC. Pour du texte d'un autre
programme, utilisez la touche de votre terminal pour coller. La plupart des bureaux ont déjà `xdg-open` : il
n'est donc pas dans les commandes ci-dessous.

L'écran *Services et journal* a besoin de systemd. Les fichiers zip et tar fonctionnent sans autre
programme.

Wayland ou X11 ? `echo $XDG_SESSION_TYPE` vous le dit.

## Votre distribution

Chaque bloc installe Python et les programmes facultatifs. Retirez ce dont vous ne voulez pas, puis suivez
[En bref](#en-bref).

### Fedora

```sh
sudo dnf install python3 git 7zip openssh-clients udisks2 wl-clipboard xclip
```

Sur les éditions immuables (Silverblue, Kinoite), QC s'installe dans votre dossier personnel comme
partout ailleurs.

### Ubuntu, Linux Mint, Pop!_OS, Zorin

Pour Ubuntu 24.04 et plus récent, et tout ce qui en dérive, comme Mint 22 :

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Ubuntu 22.04 et Mint 21 ont Python 3.10, qui est trop ancien. Installez les programmes facultatifs avec
`p7zip-full` au lieu de `7zip`, et ajoutez un
[Python plus récent à côté](#si-votre-python-est-trop-ancien).

### Debian, Raspberry Pi OS, MX Linux

Pour Debian 13 (trixie) et plus récent, et tout ce qui en dérive :

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Les fichiers rar demandent un paquet de plus, `7zip-rar`, de la section *non-free* de Debian.

Debian 12 (bookworm) a Python 3.11, qui est trop ancien. Installez les programmes facultatifs avec
`p7zip-full` au lieu de `7zip`, et ajoutez un
[Python plus récent à côté](#si-votre-python-est-trop-ancien).

### Arch, Manjaro, EndeavourOS, CachyOS

```sh
sudo pacman -S --needed python git 7zip openssh udisks2 wl-clipboard xclip
```

### openSUSE

Pour Tumbleweed et Leap 16. Ici, `curses` est un paquet séparé :

```sh
sudo zypper install python3 python3-curses git 7zip openssh-clients udisks2 wl-clipboard xclip
```

Si Leap ne connaît pas `7zip`, laissez-le de côté : seuls les types d'archives du tableau ci-dessus en
ont besoin.

Le Python de Leap 15 est trop ancien : ajoutez-en un
[plus récent à côté](#si-votre-python-est-trop-ancien).

### RHEL, Rocky Linux, AlmaLinux, CentOS Stream

La version 10 a Python 3.12 :

```sh
sudo dnf install python3 git openssh-clients udisks2
```

La version 9 a Python 3.9, mais propose 3.12 à côté. Le script d'installation le trouve tout seul :

```sh
sudo dnf install python3.12 git openssh-clients udisks2
```

`7z` vient d'[EPEL](https://docs.fedoraproject.org/en-US/epel/). Le paquet s'appelle `7zip` ou
`p7zip-plugins`, selon la version.

### Alpine

Pour Alpine 3.20 et plus récent :

```sh
doas apk add python3 git 7zip openssh-client udisks2 lsblk wl-clipboard xclip findutils coreutils diffutils sudo
```

Les quatre derniers servent au mode root, qui a besoin de `sudo` et des versions complètes des outils
standard au lieu de BusyBox.

### Void

```sh
sudo xbps-install -S python3 git 7zip openssh udisks2 wl-clipboard xclip
```

### Gentoo

```sh
sudo emerge --ask dev-lang/python dev-vcs/git app-arch/7zip net-misc/openssh sys-fs/udisks gui-apps/wl-clipboard x11-misc/xclip
```

Python a besoin de l'option USE `ncurses`, activée par défaut.

### NixOS

Ajoutez les programmes à votre configuration et reconstruisez :

```nix
environment.systemPackages = with pkgs; [ python3 git p7zip wl-clipboard xclip ];
services.udisks2.enable = true;
```

Lancez ensuite `./install.sh` comme d'habitude, mais pas dans un `nix-shell` : le `qc` installé
utiliserait alors un Python que le ramasse-miettes peut supprimer.

### Windows, avec WSL

Installez une distribution comme Ubuntu avec `wsl --install`, ouvrez-la, et suivez les étapes de cette
distribution. Windows Terminal gère bien les couleurs et la souris. QC ne fonctionne pas directement
sous Windows.

### Une autre distribution

Il vous faut Python 3.12 ou plus récent avec `curses`. Cette commande vous dit si vous l'avez ; pas de
réponse signifie que tout va bien :

```sh
python3 -c 'import sys, curses; assert sys.version_info >= (3, 12)'
```

## Si votre Python est trop ancien

Ne remplacez pas le Python du système : d'autres programmes en dépendent. Mettez-en un plus récent à
côté. [uv](https://docs.astral.sh/uv/getting-started/installation/) le fait dans votre dossier
personnel, sans root :

```sh
uv python install 3.13
PYTHON="$(uv python find 3.13)" ./install.sh
```

`PYTHON=` accepte n'importe quel Python, par exemple un de pyenv. QC démarre ensuite toujours avec
celui-là.

## Après l'installation

**`qc: command not found` ?** Alors `~/.local/bin` n'est pas dans votre PATH. Ajoutez cette ligne à
`~/.bashrc` (ou `~/.zshrc`), et ouvrez un nouveau terminal :

```sh
export PATH="$HOME/.local/bin:$PATH"
```

Avec fish, lancez une fois `fish_add_path ~/.local/bin`. Debian et Ubuntu ajoutent eux-mêmes ce dossier
à votre prochaine connexion.

**Rester dans le dernier dossier après avoir quitté.** Normalement, le terminal revient où il était.
Pour bash et zsh, ajoutez cette ligne au même fichier :

```sh
eval "$(command qc --shell-init)"
```

**Lancer QC avec chaque terminal.** Activez-le sous **Options › Réglages** (bash et zsh). QC ajoute un bloc
marqué à `~/.bashrc` ou `~/.zshrc`, et le retire quand vous désactivez l'option. Il ne démarre ni par SSH
ni dans des scripts.

**Pour tous les utilisateurs d'un ordinateur :**

```sh
sudo PREFIX=/usr/local ./install.sh
```

Lisez maintenant [les cinq premières minutes](manual.md#les-cinq-premières-minutes) dans le manuel.

## Mettre à jour et désinstaller

Mettre à jour, dans le dossier que vous avez cloné. Vos réglages restent :

```sh
git pull
./install.sh
```

Le script ne retient ni `PREFIX` ni `PYTHON`. Vous avez installé avec l'un des deux ? Alors redonnez-le à
chaque mise à jour, par exemple `PYTHON="$(uv python find 3.13)" ./install.sh`.

Désinstaller :

```sh
./install.sh --remove
```

Utilisez le même `PREFIX` si vous en aviez choisi un. Désactivez d'abord *Lancer QC à l'ouverture d'un
terminal*, si vous l'utilisez. Vos réglages restent dans `~/.config/qc` ; supprimez ce dossier vous-même si
vous n'en voulez plus.

## Problèmes

**Le script dit que `curses` manque.** Sur openSUSE, c'est un paquet séparé, `python3-curses`. Si vous avez
compilé Python vous-même, installez d'abord les fichiers de développement de ncurses, puis recompilez-le.

**Les lignes ressemblent à des lettres ou à des points d'interrogation.** Le terminal n'utilise pas UTF-8.
`locale` devrait afficher quelque chose comme `fr_FR.UTF-8`.

**Les couleurs sont fausses.** `echo $TERM` devrait finir par `256color`, par exemple `xterm-256color`, ou
`tmux-256color` dans tmux.

**Une touche de fonction ne fait rien.** Le bureau ou le terminal la garde pour lui. Voir
[Quand une touche ne fait rien](manual.md#quand-une-touche-ne-fait-rien).

**« Fenêtre trop petite pour QC ».** Il faut au moins 40 colonnes et 10 lignes.

**Autre chose ?** [Ouvrez un ticket](https://github.com/ErikBosman/quick-commander/issues), avec votre
distribution, votre terminal et le résultat de `qc --version`.

## Ce qui a été testé

L'installation a été faite, et QC lancé, sur Fedora 45, Ubuntu 24.04 et 26.04, Rocky Linux 10, AlmaLinux 10,
Debian 12 avec le Python d'uv, les images Python officielles pour Debian 13 et Alpine, et avec le Python de
nixpkgs. Les commandes de paquets des autres distributions n'y ont pas été exécutées. Un nom est faux ?
Ouvrez un ticket.

Cette page est une traduction faite par une IA. En cas de doute, la [version anglaise](../install.md) fait foi.
