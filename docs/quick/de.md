# QuickCommander: Kurzanleitung

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · **Deutsch** · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Das Wichtigste auf einer Seite. Alles andere steht im [vollständigen Handbuch](../de/manual.md).

![Zwei Fenster](../panels.png)

## Installieren und starten

Du brauchst Linux mit Python 3.12 oder neuer, aber kein root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Wenn etwas fehlt, hilft die [Installationsseite](../de/install.md).

**Deine Sprache:** Drücke F9 und wähle *Options › Language…*. Auf Deutsch heißt das *Optionen ›
Sprache (Language)…*.

## So funktioniert es

Du siehst zwei Fenster, jedes mit einem Ordner. Das Fenster mit dem hellen Balken ist aktiv. Dateien
gehen vom aktiven Fenster ins andere.

1. Bewege dich mit ↑ und ↓. Enter öffnet einen Ordner, und Enter auf `..` geht wieder nach oben.
2. Tab springt ins andere Fenster. Öffne dort den Ordner, in den die Dateien sollen.
3. Drücke wieder Tab, setze den Balken auf eine Datei und drücke F5. Enter kopiert sie.

## Die wichtigsten Tasten

| Taste | Was sie tut |
|---|---|
| F1 | alle Tasten zeigen |
| F9 | das Menü öffnen |
| Ctrl+K | jede Funktion nach ihrem Namen finden |
| Tab | ins andere Fenster springen |
| Insert | eine Datei markieren |
| F3 | eine Datei ansehen |
| F4 | eine Datei bearbeiten |
| F5 | kopieren |
| F6 | verschieben oder umbenennen |
| F7 | einen Ordner anlegen |
| F8 | in den Papierkorb verschieben |
| Ctrl+Z | Löschen, Verschieben oder Umbenennen rückgängig machen |
| Alt+F7 | Dateien suchen |
| Alt+. | versteckte Dateien zeigen oder verbergen |
| F10 | beenden |

Die Maus geht auch: Klick, Doppelklick zum Öffnen, Rechtsklick zum Markieren.

**Eine Taste tut nichts?** Vielleicht benutzt dein Desktop sie selbst. Drücke Esc und dann eine
Ziffer: Esc 5 ist F5, und Esc 0 ist F10.

## Gut zu wissen

- **Löschen:** F8 benutzt den Papierkorb, und Alt+Del öffnet ihn. Shift+F8 löscht endgültig. In
  Archiven, auf anderen Computern und als root gibt es keinen Papierkorb.
- **Archive:** Enter öffnet ein zip, tar oder 7z wie einen Ordner. Alt+F5 packt Dateien und Alt+F6
  entpackt sie.
- **USB-Sticks:** Alt+F1 zeigt die Laufwerke. Enter öffnet einen Stick, und Del entfernt ihn sicher.
- **Andere Computer:** Wähle *SSH-Verbindung…* in derselben Liste.
- **Befehle:** Tippe einfach los, und Enter führt den Befehl in diesem Ordner aus. `? laufwerk` sucht
  Beispiele.
- **Root:** Ctrl+X schaltet den Root-Modus ein und aus. Sei dort vorsichtig: Du kannst das System
  beschädigen.

## Einstellungen

Drücke F9 und öffne *Optionen*. Dort findest du die Einstellungen, die Farbschemas (auch für
Farbenblinde), die Sprache und den Bildschirmschoner.
