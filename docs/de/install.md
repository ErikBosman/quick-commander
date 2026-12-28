# QuickCommander installieren

[README](../../README.md) · **Installation** · [Handbuch](manual.md)

[English](../install.md) · [Français](../fr/install.md) · **Deutsch**

QC besteht aus einfachen Python-Dateien. Die Installation kopiert sie in deinen persönlichen Ordner.
Root ist nicht nötig, und sonst ändert sich nichts an deinem Computer.

- [Kurz gesagt](#kurz-gesagt)
- [Was du brauchst](#was-du-brauchst)
- [Deine Distribution](#deine-distribution):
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
  [Windows (WSL)](#windows-mit-wsl)
- [Wenn dein Python zu alt ist](#wenn-dein-python-zu-alt-ist)
- [Nach der Installation](#nach-der-installation)
- [Aktualisieren und entfernen](#aktualisieren-und-entfernen)
- [Probleme](#probleme)

## Kurz gesagt

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Kein git? Dann lade die Dateien so herunter:

```sh
curl -L https://github.com/ErikBosman/quick-commander/archive/refs/heads/main.tar.gz | tar xz
cd quick-commander-main
./install.sh
```

Das Skript sucht selbst nach einem passenden Python. Wenn etwas fehlt, zeigt es den Befehl für deine
Distribution; von sich aus installiert es keine Pakete. Seine Meldungen sind auf Englisch.

QC startet auf Englisch. So wechselst du zu Deutsch: **F9**, *Options › Language…*, *Deutsch*.

Nur ausprobieren? `./qc` im heruntergeladenen Ordner startet es ohne Installation.

## Was du brauchst

**Nötig:** Linux und Python 3.12 oder neuer mit dem Modul `curses`. Nichts von PyPI.

**Optional.** QC läuft ohne diese Programme und benutzt sie, wenn sie da sind:

| Programm | Was es bringt | Übliches Paket |
|---|---|---|
| `7z` | 7z, rar, iso, rpm, deb, cab und mehr öffnen, und 7z-Dateien erstellen | `7zip` |
| `git` | Zeichen bei geänderten Dateien und der Git-Bildschirm | `git` |
| `ssh` | Ordner auf anderen Computern | `openssh-client` oder `openssh-clients` |
| `udisksctl` | USB-Sticks einhängen und sicher entfernen | `udisks2` |
| `wl-copy` | die Zwischenablage des Systems im Editor, unter Wayland | `wl-clipboard` |
| `xclip` | unter X11: Was du im Editor kopierst, kommt in die Zwischenablage des Systems | `xclip` |
| `xdg-open` | Dateien mit den Programmen deines Desktops öffnen | `xdg-utils` |
| `sudo` | als root weitermachen, wo du nicht schreiben darfst | `sudo` |

Unter X11 fügt Ctrl+V im Editor nur ein, was du in QC kopiert hast. Für Text aus einem anderen Programm nimmst
du die Taste, mit der dein Terminal einfügt. Die meisten Desktops haben `xdg-open` schon, darum steht es nicht
in den Befehlen unten.

Der Bildschirm *Dienste und Protokoll* braucht systemd. Zip- und tar-Dateien gehen ohne weiteres Programm.

Wayland oder X11? `echo $XDG_SESSION_TYPE` sagt es dir.

## Deine Distribution

Jeder Block installiert Python und die optionalen Programme. Lass weg, was du nicht willst, und mache dann bei
[Kurz gesagt](#kurz-gesagt) weiter.

### Fedora

```sh
sudo dnf install python3 git 7zip openssh-clients udisks2 wl-clipboard xclip
```

In den unveränderlichen Ausgaben (Silverblue, Kinoite) landet QC wie überall in deinem persönlichen Ordner.

### Ubuntu, Linux Mint, Pop!_OS, Zorin

Für Ubuntu 24.04 und neuer und alles, was darauf aufbaut, zum Beispiel Mint 22:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Ubuntu 22.04 und Mint 21 haben Python 3.10, das ist zu alt. Installiere die optionalen Programme mit
`p7zip-full` statt `7zip`, und hole dir ein
[neueres Python daneben](#wenn-dein-python-zu-alt-ist).

### Debian, Raspberry Pi OS, MX Linux

Für Debian 13 (trixie) und neuer und alles, was darauf aufbaut:

```sh
sudo apt install python3 git 7zip openssh-client udisks2 wl-clipboard xclip
```

Rar-Dateien brauchen ein weiteres Paket, `7zip-rar`, aus Debians Bereich *non-free*.

Debian 12 (bookworm) hat Python 3.11, das ist zu alt. Installiere die optionalen Programme mit
`p7zip-full` statt `7zip`, und hole dir ein
[neueres Python daneben](#wenn-dein-python-zu-alt-ist).

### Arch, Manjaro, EndeavourOS, CachyOS

```sh
sudo pacman -S --needed python git 7zip openssh udisks2 wl-clipboard xclip
```

### openSUSE

Für Tumbleweed und Leap 16. Hier ist `curses` ein eigenes Paket:

```sh
sudo zypper install python3 python3-curses git 7zip openssh-clients udisks2 wl-clipboard xclip
```

Wenn Leap `7zip` nicht kennt, lass es weg: Nur die Archivtypen in der Tabelle oben brauchen es.

Das Python von Leap 15 ist zu alt: Hole dir ein [neueres daneben](#wenn-dein-python-zu-alt-ist).

### RHEL, Rocky Linux, AlmaLinux, CentOS Stream

Version 10 hat Python 3.12:

```sh
sudo dnf install python3 git openssh-clients udisks2
```

Version 9 hat Python 3.9, bietet aber 3.12 daneben an. Das Skript findet es von selbst:

```sh
sudo dnf install python3.12 git openssh-clients udisks2
```

`7z` kommt aus [EPEL](https://docs.fedoraproject.org/en-US/epel/). Das Paket heißt je nach Version `7zip`
oder `p7zip-plugins`.

### Alpine

Für Alpine 3.20 und neuer:

```sh
doas apk add python3 git 7zip openssh-client udisks2 lsblk wl-clipboard xclip findutils coreutils diffutils sudo
```

Die letzten vier sind für den Root-Modus. Er braucht `sudo` und die vollständigen Standardwerkzeuge statt
BusyBox.

### Void

```sh
sudo xbps-install -S python3 git 7zip openssh udisks2 wl-clipboard xclip
```

### Gentoo

```sh
sudo emerge --ask dev-lang/python dev-vcs/git app-arch/7zip net-misc/openssh sys-fs/udisks gui-apps/wl-clipboard x11-misc/xclip
```

Python braucht das USE-Flag `ncurses`; es ist normalerweise an.

### NixOS

Nimm die Programme in deine Konfiguration auf und baue sie neu:

```nix
environment.systemPackages = with pkgs; [ python3 git p7zip wl-clipboard xclip ];
services.udisks2.enable = true;
```

Starte danach wie üblich `./install.sh`, aber nicht in einer `nix-shell`: Das installierte `qc` würde dann ein
Python benutzen, das die automatische Bereinigung löschen kann.

### Windows, mit WSL

Installiere mit `wsl --install` eine Distribution wie Ubuntu, öffne sie und folge den Schritten für diese
Distribution. Windows Terminal kommt mit den Farben und der Maus gut zurecht. Direkt unter Windows läuft QC
nicht.

### Eine andere Distribution

Du brauchst Python 3.12 oder neuer mit `curses`. Dieser Befehl zeigt, ob du es hast; keine Antwort heißt,
dass alles in Ordnung ist:

```sh
python3 -c 'import sys, curses; assert sys.version_info >= (3, 12)'
```

## Wenn dein Python zu alt ist

Ersetze nicht das Python des Systems: Andere Programme sind darauf angewiesen. Lege ein neueres daneben.
[uv](https://docs.astral.sh/uv/getting-started/installation/) macht das in deinem persönlichen Ordner, ohne
root:

```sh
uv python install 3.13
PYTHON="$(uv python find 3.13)" ./install.sh
```

`PYTHON=` geht mit jedem Python, zum Beispiel einem von pyenv. QC startet danach immer damit.

## Nach der Installation

**`qc: command not found`?** Dann steht `~/.local/bin` nicht in deinem PATH. Füge diese Zeile in `~/.bashrc`
(oder `~/.zshrc`) ein und öffne ein neues Terminal:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

In fish führst du einmal `fish_add_path ~/.local/bin` aus. Debian und Ubuntu nehmen den Ordner bei der
nächsten Anmeldung selbst auf.

**Nach dem Beenden im letzten Ordner bleiben.** Normalerweise ist das Terminal wieder dort, wo es war. Für
bash und zsh kommt diese Zeile in dieselbe Datei:

```sh
eval "$(command qc --shell-init)"
```

**QC mit jedem Terminal starten.** Das schaltest du unter **Optionen › Einstellungen** ein (bash und zsh). QC
schreibt einen markierten Block in `~/.bashrc` oder `~/.zshrc` und entfernt ihn, wenn du die Option
ausschaltest. Über SSH und in Skripten startet es nicht.

**Für alle Benutzer eines Computers:**

```sh
sudo PREFIX=/usr/local ./install.sh
```

Lies jetzt [die ersten fünf Minuten](manual.md#die-ersten-fünf-minuten) im Handbuch.

## Aktualisieren und entfernen

Aktualisieren, im geklonten Ordner. Deine Einstellungen bleiben:

```sh
git pull
./install.sh
```

Das Skript merkt sich `PREFIX` und `PYTHON` nicht. Hast du mit einem davon installiert? Dann gib es beim
Aktualisieren wieder an, zum Beispiel `PYTHON="$(uv python find 3.13)" ./install.sh`.

Entfernen:

```sh
./install.sh --remove
```

Benutze dasselbe `PREFIX`, wenn du mit einem installiert hast. Schalte vorher *QC starten, wenn ein Terminal
geöffnet wird* aus, falls du es benutzt. Deine Einstellungen bleiben in `~/.config/qc`; lösche den Ordner
selbst, wenn du sie nicht mehr willst.

## Probleme

**Das Skript meldet, dass `curses` fehlt.** Bei openSUSE ist es ein eigenes Paket, `python3-curses`. Wenn du
Python selbst gebaut hast, installiere zuerst die Entwicklungsdateien von ncurses und baue es dann neu.

**Linien sehen aus wie Buchstaben oder Fragezeichen.** Das Terminal benutzt kein UTF-8. `locale` sollte etwas
wie `de_DE.UTF-8` zeigen.

**Die Farben stimmen nicht.** `echo $TERM` sollte auf `256color` enden, zum Beispiel `xterm-256color`, oder
`tmux-256color` in tmux.

**Eine Funktionstaste tut nichts.** Der Desktop oder das Terminal behält sie für sich. Siehe
[Wenn eine Taste nichts tut](manual.md#wenn-eine-taste-nichts-tut).

**„Fenster zu klein für QC“.** Es braucht mindestens 40 Spalten und 10 Zeilen.

**Etwas anderes?** [Öffne ein Issue](https://github.com/ErikBosman/quick-commander/issues), mit deiner
Distribution, deinem Terminal und der Ausgabe von `qc --version`.

## Was getestet wurde

Installiert und gestartet wurde QC auf Fedora 45, Ubuntu 24.04 und 26.04, Rocky Linux 10, AlmaLinux 10,
Debian 12 mit Python von uv, den offiziellen Python-Images für Debian 13 und Alpine sowie mit Python aus
nixpkgs. Die Paketbefehle der anderen Distributionen wurden dort nicht ausgeführt. Stimmt ein Name nicht?
Dann öffne ein Issue.

Diese Seite wurde von einer KI übersetzt. Im Zweifel gilt die [englische Fassung](../install.md).
