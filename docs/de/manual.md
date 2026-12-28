# QuickCommander-Handbuch

[README](../../README.md) · [Installation](install.md) · **Handbuch**

[English](../manual.md) · [Nederlands](../nl/manual.md) · [Français](../fr/manual.md) · **Deutsch**

**Zum Einstieg**
- [Die ersten fünf Minuten](#die-ersten-fünf-minuten)
- [Die Namen der Tasten](#die-namen-der-tasten)
- [Der Bildschirm](#der-bildschirm)
- [Wenn eine Taste nichts tut](#wenn-eine-taste-nichts-tut)

**Alltag**
- [Sich bewegen](#sich-bewegen)
- [Dateien markieren](#dateien-markieren)
- [Kopieren, verschieben und löschen](#kopieren-verschieben-und-löschen)
- [Rückgängig und der Papierkorb](#rückgängig-und-der-papierkorb)
- [Ansehen und bearbeiten](#ansehen-und-bearbeiten)
- [Die Befehlszeile](#die-befehlszeile)

**Weitere Orte**
- [Archive](#archive)
- [USB-Sticks und Laufwerke](#usb-sticks-und-laufwerke)
- [Andere Computer über SSH](#andere-computer-über-ssh)
- [Dateien, die root brauchen](#dateien-die-root-brauchen)

**Werkzeuge**
- [Dateien suchen](#dateien-suchen)
- [Ordner vergleichen und synchronisieren](#ordner-vergleichen-und-synchronisieren)
- [Viele Dateien umbenennen](#viele-dateien-umbenennen)
- [Git](#git)
- [Speicherbelegung, doppelte Dateien und mehr](#speicherbelegung-doppelte-dateien-und-mehr)
- [System, Netzwerk und Dienste](#system-netzwerk-und-dienste)

**Dein eigenes QC**
- [Einstellungen, Farben und Sprachen](#einstellungen-farben-und-sprachen)
- [Das Benutzermenü](#das-benutzermenü)
- [Dateizuordnungen](#dateizuordnungen)
- [Dateien, die QC speichert](#dateien-die-qc-speichert)
- [Von der Befehlszeile starten](#von-der-befehlszeile-starten)

**Zum Nachschlagen**
- [Alle Tasten](#alle-tasten)
- [Fragen](#fragen)

---

## Die ersten fünf Minuten

Starte mit `qc`. QC beginnt auf Englisch; für Deutsch drückst du **F9** und wählst *Options › Language…* und dann
*Deutsch*. Dieses Handbuch benutzt die Namen aus den deutschen Menüs.

Du siehst zwei Fenster nebeneinander, jedes mit einem Ordner. Die meiste Arbeit geht vom einen zum anderen: Aus dem
**aktiven** Fenster, dem mit dem hellen Cursorbalken, kommen die Dateien, und ins andere gehen sie.

1. Bewege dich mit **↑** und **↓**. **Enter** öffnet einen Ordner, und Enter auf `..` geht wieder nach oben.
2. **Tab** springt ins andere Fenster. Gehe dort in den Ordner, in den deine Dateien sollen.
3. Mit Tab zurück, den Cursor auf eine Datei setzen und **F5** drücken. Der andere Ordner steht schon da, Enter
   kopiert also die Datei.
4. **F3** zeigt, was in einer Datei steht, und **Esc** schließt sie wieder.
5. **F10** beendet QC.

Drei Tasten zum Merken, denn sie führen zu allem anderen:

| Taste | Was sie tut |
|---|---|
| **F1** | zeigt alle Tasten |
| **F9** | öffnet die Menüleiste |
| **Ctrl+K** | findet jede Funktion nach ihrem Namen: Tippe zum Beispiel `ordn` für alles mit Ordnern |

![Eine Funktion finden mit Ctrl+K](../palette.png)

Die Maus geht auch: klicken zum Bewegen, doppelklicken zum Öffnen, rechts klicken zum Markieren, scrollen, und auf das
Menü, die Spaltentitel und die Tastenleiste unten klicken.

Die Bilder in diesem Handbuch zeigen die englische Fassung.

## Die Namen der Tasten

QC und dieses Handbuch schreiben die Tasten wie auf einer englischen Tastatur. Auf einer deutschen heißen sie:

| Hier | Auf deiner Tastatur |
|---|---|
| Ctrl | Strg |
| Enter | Eingabetaste (↵) |
| Shift | Umschalttaste (⇧) |
| Del, Ins | Entf, Einfg |
| PgUp, PgDn | Bild ↑, Bild ↓ |
| Home, End | Pos1, Ende |
| Space | Leertaste |

## Der Bildschirm

![Zwei Fenster mit dem Kopierdialog](../panels.png)

Von oben nach unten: die Menüleiste mit Datum und Uhrzeit, die beiden Fenster, die Befehlszeile und die Leiste mit den
Funktionstasten. Jedes Fenster zeigt Einzelheiten zur Datei unter dem Cursor und den freien Platz auf dem Laufwerk.

**Ansichten eines Fensters**, in den Menüs *Links* und *Rechts*:

| Ansicht | Zeigt |
|---|---|
| Voll | Name, Größe, Datum und Uhrzeit |
| Kurz | nur Namen, in Spalten |
| Ausführlich | auch die Rechte und den Besitzer |
| Info | Einzelheiten zum Laufwerk und zur Datei im anderen Fenster (Ctrl+L) |
| Baum | die Ordner als Baum; Enter öffnet einen im anderen Fenster |
| Schnellansicht | den Inhalt der Datei im anderen Fenster, während du durch die Liste gehst (Ctrl+Q) |

*Voll* lässt Datum und Uhrzeit weg, wenn das Terminal weniger als 84 Spalten breit ist, und *Ausführlich* zeigt den Besitzer ab
120 Spalten. Ein einzelnes Fenster (Ctrl+P) hat mehr Platz.

Wähle *Info*, *Baum* oder *Schnellansicht* noch einmal, um wieder die Dateien zu sehen.

![Schnellansicht](../quickview.png)

**Sortieren:** Ctrl+F3 bis Ctrl+F7 oder ein Klick auf einen Spaltentitel. Dieselbe Reihenfolge noch einmal gewählt kehrt
sie um. Zahlen in Namen werden natürlich sortiert: `9` kommt vor `10`.

**Filter:** *Links › Filter…* zeigt nur bestimmte Dateien, etwa `*.py;*.md`. Leer gelassen zeigt es wieder alles. Ordner bleiben
immer sichtbar.

**Versteckte Dateien:** Alt+. zeigt oder verbirgt sie.

**Tabs:** Ctrl+T öffnet einen Tab im aktiven Fenster und Ctrl+W schließt ihn. Alt+PgUp und Alt+PgDn wechseln. QC merkt sich
deine Tabs für das nächste Mal.

**Ein großes Fenster:** Ctrl+P blendet das andere Fenster aus. Ctrl+U tauscht die beiden, und Ctrl+E öffnet denselben
Ordner in beiden.

## Wenn eine Taste nichts tut

Desktops und Terminals behalten manche Tasten für sich. KDE benutzt zum Beispiel Alt+F1 und Alt+F2, und manche Terminals
öffnen mit F10 ihr eigenes Menü. Es gibt immer einen anderen Weg:

- **Esc und dann eine Ziffer** ist eine Funktionstaste: Esc 1 ist F1, und Esc 0 ist F10.
- **Shift+F1** und **Shift+F2** öffnen die Laufwerksliste, wie Alt+F1 und Alt+F2.
- **Ctrl+K** findet jede Funktion nach ihrem Namen, ohne ihre Taste.
- **F9** öffnet das Menü, in dem die Taste neben jeder Funktion steht.

Du kannst das Tastenkürzel auch in den Einstellungen deines Desktops oder Terminals ausschalten.

Alt mit einem Buchstaben geht nicht? Manche Terminals benutzen das für ihr Menü, was sich meistens ausschalten lässt.
**Ctrl+S** startet dieselbe Schnellsuche.

## Sich bewegen

| Taste | Geht zu |
|---|---|
| Enter | dem Ordner unter dem Cursor; für Dateien siehe [Dateizuordnungen](#dateizuordnungen) |
| Ctrl+PgUp | dem übergeordneten Ordner, von überall in der Liste |
| Alt+← und Alt+→ | dem vorigen und dem nächsten Ordner, wie in einem Browser |
| Alt und ein Buchstabe | Schnellsuche: Tippe den Namen weiter; ↓ und ↑ gehen zum nächsten und vorigen Treffer |
| Alt+F8 oder Ctrl+F | besuchten Ordnern, die meistbenutzten oben; ein paar Buchstaben tippen sucht |
| Ctrl+D | deinen Lieblingsordnern; Ins fügt den aktuellen hinzu, Del entfernt einen |
| Alt+F10 | dem Ordnerbaum des ganzen Laufwerks |
| Alt+F1 und Alt+F2 | Laufwerken, Lieblingsordnern, dem Papierkorb und SSH, für das linke oder rechte Fenster |

Auch die Befehlszeile versteht `cd`, mit einem Extra: Wenn es den Ordner nicht gibt, sucht QC in den Ordnern, die du besucht
hast. `cd proj` bringt dich zum Beispiel nach `~/work/2026/projects`. `cd -` geht zurück.

## Dateien markieren

Ohne Markierung gilt alles für die Datei unter dem Cursor. Für mehrere Dateien:

- **Ins** markiert eine Datei und geht eine Zeile weiter. **Space** markiert sie und bleibt stehen; bei einem Ordner
  erscheint auch die Größe.
- **+** markiert eine Gruppe nach Namen, etwa `*.jpg;*.png`. **-** wählt eine Gruppe ab, und **\*** kehrt die Markierung um. + und
  \* lassen Ordner in Ruhe, aber bei + kannst du *Auch Ordner* ankreuzen.
- Die **rechte Maustaste** und Ctrl+Klick markieren auch.

Markierte Dateien bekommen ein √ und eine andere Farbe, und unten im Fenster steht, wie viele es sind und wie groß. Die Tasten
Space, +, - und \* tun das nur, solange die Befehlszeile leer ist.

## Kopieren, verschieben und löschen

| Taste | Aktion |
|---|---|
| F5 | ins andere Fenster kopieren |
| F6 | ins andere Fenster verschieben; mit einem neuen Namen stattdessen umbenennen |
| Shift+F5 | die Datei unter dem Cursor im selben Ordner kopieren |
| Shift+F6 | die Datei unter dem Cursor umbenennen |
| F7 | einen Ordner anlegen; `a/b/c` legt gleich drei an |
| F8 | in den Papierkorb |
| Shift+F8 | endgültig löschen |

Du kannst das Ziel ändern, bevor du Enter drückst; ein ↓ neben einem Feld weist auf frühere Antworten hin, die Ctrl+↓ zeigt.

**Optionen beim Kopieren**
- *Links folgen* kopiert die Datei, auf die ein Link zeigt, statt des Links. Das brauchst du, um einen Link von deinem Laufwerk in
  eine Zip-Datei, auf einen anderen Computer oder in ein Fenster im Root-Modus zu kopieren, denn dort kann QC keine Links anlegen.
- *Danach prüfen* liest die Kopie noch einmal und vergleicht sie mit der Quelle. Das dauert länger und lohnt sich bei einer
  Sicherung oder einem alten USB-Stick.

**Während es läuft**

| Taste | Aktion |
|---|---|
| P | anhalten und weitermachen |
| B | im Hintergrund weitermachen, damit du arbeiten kannst |
| N | jetzt starten, wenn die Aufgabe auf eine andere wartet |
| Esc | abbrechen |

**Ctrl+B** zeigt die Aufgaben im Hintergrund. Kopieraufgaben warten aufeinander, weil nacheinander auf einem Laufwerk schneller
geht. Lieber alle gleichzeitig? Schalte *Kopieraufgaben warten aufeinander* in den Einstellungen aus.

**Die Datei gibt es schon?** QC zeigt Datum und Größe von beiden und sagt, welche neuer ist. Du kannst überschreiben,
überspringen, umbenennen oder für alle Dateien auf einmal entscheiden: *Alle*, *Alle überspringen* oder *Nur neuere*. Auf deinem
eigenen Computer hängt *Anhängen* die neue Datei an das Ende der alten.

Eine Datei wird zuerst unter einem vorläufigen Namen kopiert. Wenn du mittendrin abbrichst oder das Laufwerk voll ist, bleibt die
alte Datei deshalb, wie sie war. Nur *Anhängen* schreibt in die alte Datei selbst. Auf btrfs und xfs ist eine Kopie auf demselben
Laufwerk sofort fertig und braucht keinen zusätzlichen Platz, bis du sie änderst.

## Rückgängig und der Papierkorb

**Ctrl+Z** nimmt zurück, was du mit F8 gelöscht, verschoben oder umbenannt hast, auch beim Umbenennen vieler Dateien. Es zeigt
zuerst, was zurückkommt. Drücke es noch einmal für die Aktion davor. Es gilt für Aktionen auf deinem eigenen Computer, bis du QC
beendest. Kopien nimmt es nicht zurück: Die löschst du selbst. Auch eine überschriebene Datei kommt nicht wieder.

**Alt+Del** öffnet den Papierkorb mit allem, was darin ist, auch von anderen Programmen. Es ist derselbe Papierkorb, den dein
Desktop benutzt.

| Taste | Aktion |
|---|---|
| Enter | zurücklegen |
| F8 | endgültig löschen |
| Shift+F8 | den ganzen Papierkorb leeren |

In Archiven, auf anderen Computern und im Root-Modus gibt es keinen Papierkorb. Dort löscht F8 endgültig, und QC sagt das
vorher.

## Ansehen und bearbeiten

**F3** öffnet den Betrachter. Er kommt auch mit sehr großen Dateien zurecht, weil er nur den Teil liest, den du siehst.

- **F7** sucht nach Text, Hex-Bytes oder einem regulären Ausdruck; **n** und **N** suchen weiter.
- **F4** wechselt zwischen Text und hexadezimal.
- **F5** geht zu einer Zeile (`120`), einer Position (`0x100`) oder einem Prozentwert (`50%`).
- **F8** probiert eine andere Kodierung, für alte Dateien mit seltsamen Zeichen.
- **+** und **-** gehen zur nächsten und vorigen Datei im Ordner.
- Ein Commodore-64-Programm in BASIC (`.prg`) öffnet sich als Listing. **F9** wechselt zwischen Listing und Bytes.

F3 auf einem Ordner berechnet seine Größe.

**F4** öffnet den Editor, und **Shift+F4** legt eine neue Datei an. Er hat Syntaxfarben, Rückgängig, Suchen und Ersetzen und
benutzt die Zwischenablage des Systems. Die Tasten kennst du: Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z und Ctrl+S oder F2 zum Speichern. F1
zeigt den Rest. Der Editor öffnet Dateien bis 64 MB.

Was du kopierst oder ausschneidest, landet unter Wayland und X11 in der Zwischenablage des Systems, mit den Programmen von der
[Installationsseite](install.md#was-du-brauchst). Unter X11 fügt Ctrl+V nur ein, was du in QC selbst kopiert hast. Für Text aus
einem anderen Programm nimmst du die Taste, mit der dein Terminal einfügt, oft Ctrl+Shift+V.

Lieber dein eigener Editor? Unter *Optionen › Einstellungen…* kannst du F4 `$EDITOR` starten lassen. Ist auch `$VISUAL` gesetzt,
wird dieser benutzt.

![Farbschema Commodore 64](../c64.png)

## Die Befehlszeile

Tippe einfach los: Der Text landet in der Befehlszeile unter den Fenstern, und Enter führt ihn im Ordner des aktiven Fensters
aus.

| Taste | Aktion |
|---|---|
| Tab | einen Namen oder Befehl vervollständigen |
| Alt+Enter oder Ctrl+J | die Namen der markierten Dateien in die Zeile setzen |
| Ctrl+↑ und Ctrl+↓ | frühere Befehle; Alt+F9 zeigt sie als Liste |
| Ctrl+O | die Ausgabe früherer Befehle ansehen |
| Ctrl+G | eine Shell in diesem Ordner öffnen; `exit` bringt dich zurück |
| Ctrl+Y oder Esc | die Zeile leeren |

**Hilfe bei Befehlen.** Tippe `?` für eine Liste mit Beispielen für Terminalbefehle, oder `? laufwerk`, um darin zu suchen.
Enter setzt einen in die Befehlszeile, deine markierten Dateien schon eingetragen, und führt ihn nicht aus. Ergänze ihn zuerst:
Wörter in Großbuchstaben füllst du selbst aus. F1 öffnet die Handbuchseite.

![Hilfe zu Terminalbefehlen](../commands.png)

Wenn das aktive Fenster einen anderen Computer zeigt, laufen die Befehle dort. Im [Root-Modus](#dateien-die-root-brauchen) laufen
sie als root.

## Archive

**Enter** auf einem Archiv öffnet es wie einen Ordner. Kopiere Dateien mit F5 heraus, sieh sie dir mit F3 an.

| Typ | Lesen | Ändern |
|---|---|---|
| zip, jar, war, apk, cbz, whl, xpi | ja | ja: hineinkopieren, Ordner anlegen, löschen, bearbeiten |
| tar, auch mit gz, bz2, xz oder zst | ja | nein |
| 7z, rar, cbr, iso, rpm, deb, cab, arj, lzh, lha, cpio, dmg, wim | mit `7z` | nein |
| d64, d71, d81 (Commodore-Diskimages) | ja | nein |

Innerhalb einer Zip-Datei kannst du nichts umbenennen oder kopieren. Eine Zip-Datei in einem anderen Archiv oder auf einem anderen
Computer kannst du nur lesen: Kopiere sie zuerst auf dein eigenes Laufwerk.

**Alt+F5** packt die markierten Dateien als zip, tar.gz, tar.xz, tar.zst, tar oder 7z. **Alt+F6** entpackt Archive, jedes in einen
eigenen Ordner, außer du schaltest das aus. Für tar.zst brauchst du Python 3.14 oder neuer und für 7z das Programm `7z`.

In eine Zip-Datei kommt die Datei, auf die ein Link zeigt, nicht der Link. Links auf Ordner werden weggelassen, und QC sagt dir,
welche. Ein tar behält Links, wie sie sind.

Dateien wie `.docx` und `.epub` sind innen Zip-Dateien, aber Enter öffnet sie mit ihrem eigenen Programm.

## USB-Sticks und Laufwerke

**Alt+F1** (oder Shift+F1) öffnet die Liste für das linke Fenster, Alt+F2 die für das rechte. Sie zeigt alle Laufwerke mit
ihrem freien Platz, deine Lieblingsordner, den Papierkorb und SSH.

- Ein Laufwerk mit *(nicht eingehängt)* ist angeschlossen, aber noch nicht in Gebrauch. **Enter** hängt es ein und öffnet es.
- Ein Laufwerk mit **⏏** kann entfernt werden. **Del** entfernt es sicher: QC schreibt alles, was noch wartet, und sagt dir, wann
  du es abziehen kannst.

Dafür benutzt QC `udisksctl`, wie dein Desktop, also normalerweise ohne root. Wenn doch ein Passwort nötig ist, fragt das System
danach.

## Andere Computer über SSH

Wähle *SSH-Verbindung…* in der Laufwerksliste (Alt+F1). QC bietet die Computer aus `~/.ssh/config` an und die, die du schon
benutzt hast, oder du tippst `benutzer@computer`. Ein Passwort oder eine Frage zum Host-Schlüssel erscheint auf dem normalen
Bildschirm.

Danach arbeitet das Fenster wie jedes andere: in beide Richtungen kopieren, ansehen, bearbeiten, umbenennen und löschen. Eine
Datei, die du bearbeitest, wird geholt und beim Speichern zurückgeschrieben. Löschen ist endgültig, denn auf der anderen Seite
gibt es keinen Papierkorb. *Ordner vergleichen* geht auch, aber [die meisten Werkzeuge brauchen einen lokalen
Ordner](#dateien-suchen).

Die Verbindung benutzt dein eigenes Programm `ssh` mit deinen Schlüsseln und Einstellungen und bleibt nach der letzten Benutzung
fünf Minuten offen. Einen Computer mit einem anderen Port oder eigenem Schlüssel trägst du in `~/.ssh/config` ein:

```
Host nas
    HostName 192.168.1.20
    User ich
    Port 2222
```

Der andere Computer braucht die GNU-Fassungen von `find`, `cp` und `sha256sum`, wie jedes normale Linux sie hat. Kleine Systeme mit
BusyBox und manche NAS-Geräte haben sie nicht von Haus aus.

## Dateien, die root brauchen

Du darfst irgendwo nicht schreiben? QC bietet nach einer deutlichen Warnung an, als root weiterzumachen, und `sudo` fragt nach
deinem Passwort. **Ctrl+X** schaltet den Root-Modus von Hand ein und aus.

Im Root-Modus ist der Titel des Fensters rot. QC selbst läuft nie als root: nur die einzelnen Befehle für dieses Fenster, etwa das
Kopieren einer Datei. **Was du dort in die Befehlszeile tippst, läuft auch als root, und Ctrl+G öffnet eine Root-Shell.** Das
andere Fenster bleibt deins. Im Root-Modus gibt es keinen Papierkorb und kein Rückgängig, also lass dir Zeit.

Im Root-Modus kannst du kopieren, verschieben, umbenennen, löschen, ansehen, bearbeiten, Ordner anlegen und vergleichen. [Die
meisten anderen Werkzeuge](#dateien-suchen) gehen dort nicht, zum Beispiel *Attribute*. Nimm dann einen Befehl, etwa `chown`.

## Dateien suchen

Dieses Werkzeug und die meisten folgenden gehen nur in gewöhnlichen Ordnern auf deinem eigenen Computer: weder in einem Archiv
noch über SSH noch im Root-Modus. *Ordner vergleichen* und *Dateien vergleichen* gehen auch dort.

**Alt+F7** sucht ab dem aktuellen Ordner abwärts. Das kannst du kombinieren:

- **Name:** `bericht` findet jeden Namen mit diesem Wort; `*.jpg;*.png` findet diese Typen.
- **Inhalt:** Text oder ein regulärer Ausdruck.
- **Größe:** zum Beispiel mindestens `10M`.
- **Datum:** in den letzten Tagen geändert; wie viele, bestimmst du.
- Versteckte Dateien, Ordner, und ob die Suche auf einem Laufwerk bleibt.

In der Ergebnisliste geht Enter zur Datei, F3 zeigt sie und F4 bearbeitet sie. **F5 legt alle Ergebnisse in ein Fenster**, wo du
sie wie in einem Ordner markieren, kopieren und löschen kannst.

## Ordner vergleichen und synchronisieren

Öffne in jedem Fenster einen Ordner und wähle im Menü *Befehle*.

**Ordner vergleichen** markiert, was sich unterscheidet, damit du es mit F5 kopieren kannst.

| Auswahl | Vergleicht |
|---|---|
| Datum und Größe | schnell; markiert jeweils die neueste |
| Nur Größe | nützlich, wenn das Datum verloren ging |
| Vollständiger Inhalt | liest jede Datei in den beiden Ordnern |
| Vollständiger Inhalt, mit allen Unterordnern | den ganzen Baum und zeigt eine Liste der Unterschiede |

Mit dem letzten prüfst du eine Sicherung. Das geht auch über SSH: Der andere Computer berechnet die Prüfsummen selbst, die Dateien
müssen also nicht übertragen werden. Enter in der Liste geht zur Datei.

**Ordner synchronisieren** macht die Dateien in zwei lokalen Ordnern gleich, mit allen Unterordnern. Wähle die Richtung: beide,
wobei die neueste Datei gewinnt, oder eine Spiegelung von einer Seite auf die andere. Eine Spiegelung löscht auch, was es nur auf
der anderen Seite gibt. QC kann auch den Inhalt statt des Datums vergleichen und versteckte Dateien einbeziehen. Danach siehst du
den ganzen Plan, und nichts passiert, bevor du zustimmst:

| Taste | Aktion |
|---|---|
| Space, ← oder → | die Richtung für diese Datei ändern |
| - | sie überspringen |
| Del | sie löschen, wenn es sie nur auf einer Seite gibt |
| F3 | den Unterschied zeigen |
| Enter | den Plan ausführen |

Eine Datei mit **≠** ist verschieden, aber keine Seite ist neuer. Mit ihr passiert nichts, bis du eine Richtung wählst.

Gelöschte Dateien kommen in den Papierkorb, überschriebene nicht. Leere Ordner werden nicht kopiert, und Ordner werden nie
gelöscht.

**Dateien vergleichen** zeigt den Unterschied zwischen zwei markierten Dateien oder zwischen den Dateien unter dem Cursor in
beiden Fenstern. Bei sehr großen Dateien kann das lange dauern, und Esc hält es nicht an.

## Viele Dateien umbenennen

Markiere die Dateien und drücke **Ctrl+N**. Die *Maske* beschreibt den neuen Namen:

| In der Maske | Wird zu |
|---|---|
| `[N]` | dem alten Namen, ohne Erweiterung |
| `[N1-3]` | dessen ersten drei Zeichen |
| `[E]` | der Erweiterung |
| `[C]` | einem Zähler; `001` als Anfang ergibt drei Stellen |
| `[D]` | dem heutigen Datum |

Einige Beispiele:

| Du willst | Maske | Suchen → Ersetzen |
|---|---|---|
| `IMG_4711.jpg` → `urlaub 001.jpg` | `urlaub [C].[E]`, Zähler `001` | |
| `mein_altes_lied.mp3` → `mein altes lied.mp3` | `[N].[E]` | `_` → ein Leerzeichen |
| `notizen.txt` → `2026-05-01 notizen.txt` | `[D] [N].[E]` | |

Du kannst auch alles in Kleinbuchstaben, in Großbuchstaben oder mit großem Anfangsbuchstaben schreiben lassen. *Vorschau* zeigt
zuerst jeden alten und neuen Namen. Enter benennt dann um, Esc geht zurück zum Ändern, und Ctrl+Z nimmt danach alles wieder
zurück. Wenn sich eine Datei nicht umbenennen lässt, behalten alle ihren alten Namen.

## Git

In einem Git-Repository steht bei jeder Datei ihr Zustand neben dem Namen:

| Zeichen | Bedeutung |
|---|---|
| M | geändert |
| + | neu |
| ! | im Konflikt |
| · | ignoriert |

**Ctrl+F8** öffnet den Git-Bildschirm mit allem, was sich geändert hat.

![Der Git-Bildschirm](../git.png)

| Taste | Aktion |
|---|---|
| Enter | die Unterschiede in dieser Datei zeigen |
| Space | diese Datei für den Commit auswählen oder wieder herausnehmen (√) |
| A | alles auswählen |
| C | eine Nachricht schreiben und committen |
| L | Verlauf |

Dieser Bildschirm hat noch ein paar Zeichen: **-** ist eine gelöschte Datei, **R** eine umbenannte und **±** eine, die nach dem
Auswählen noch einmal geändert wurde. Bei Konflikten (**!**) kannst du weder alles auswählen noch committen: Löse sie zuerst und
drücke dann bei jeder Datei Space. Ein Commit führt auch die Hooks des Repositorys aus.

QC macht nie einen Push oder Pull: Dafür ist die Befehlszeile da. In einem Repository, das eigene Programme mitbringt (*filters*),
bleibt der Bildschirm aus Sicherheitsgründen zu, denn schon das Ansehen würde sie ausführen.

## Speicherbelegung, doppelte Dateien und mehr

Im Menü *Befehle*:

- **Speicherbelegung** zeigt, was den Platz braucht, das Größte zuerst. Enter geht tiefer, und F5 öffnet den Ordner, dessen Inhalt
  du gerade siehst, im Fenster.
- **Doppelte Dateien** vergleicht den Inhalt, nicht die Namen. Das Ergebnis kommt in ein Fenster, in dem jede Kopie außer der
  ersten markiert ist. Sieh es dir an, bevor du F8 drückst.

Im Menü *Dateien*:

- **Attribute** (Ctrl+A): Rechte, Besitzer und Zeit, auch für alles in Unterordnern. Bei mehreren Dateien siehst du die Werte der
  ersten. Mit OK ohne Änderung bekommen alle deren Rechte. Änderst du nur den Besitzer oder die Zeit, bleiben die Rechte, wie sie
  sind.
- **Link erstellen**, symbolisch oder hart.
- **Teilen** und **Zusammenfügen**: eine große Datei in Teile schneiden und wieder zusammensetzen.
- **Prüfsumme**: SHA-256, SHA-1, MD5, SHA-512 oder BLAKE2.

## System, Netzwerk und Dienste

**Ctrl+V** öffnet drei Bildschirme. Tab geht zum nächsten und F10 schließt sie.

**System** zeigt Prozessor, Speicher, Laufwerke und Programme. C, M, N und P sortieren die Programme nach Prozessor, Speicher, Name
oder Nummer. Del beendet das gewählte, nach einer Rückfrage.

![Systeminformationen](../system.png)

**Netzwerk** zeigt Geschwindigkeit, Adressen und Verbindungen und welche Ports offen sind. ← und → wählen eine Netzwerkverbindung.

**Dienste und Protokoll** zeigt die systemd-Dienste, fehlgeschlagene oben. Die untere Hälfte zeigt das Protokoll des gewählten
Dienstes. Enter öffnet sein Protokoll seit dem Start des Computers, und E zeigt alle Fehler seitdem. Beide zeigen höchstens die
letzten 5000 Zeilen. Das Lesen kann eine Weile dauern, und Esc hält es nicht an. Manche Protokolle können nur Administratoren
sehen.

![Dienste und Protokoll](../services.png)

## Einstellungen, Farben und Sprachen

Alles steht im Menü *Optionen*.

**Einstellungen** hat Schalter für den Papierkorb, wartende Kopieraufgaben, das Warten auf eine Taste nach einem Befehl, versteckte
Dateien, Ordner zuerst, die Menüleiste, deinen eigenen Editor, eine Frage vor dem Beenden und den Start von QC mit jedem Terminal.

**Farbschema:** Norton-Blau, Nacht, Hell, Commodore 64, Schwarz-Weiß, ein grüner oder Bernsteinmonitor, hoher Kontrast auf Schwarz
und zwei für Farbenblinde: Rot-Grün und Blau-Gelb.

**Sprache:** Englisch, Niederländisch, Friesisch, Gronings, Spanisch (auch für Argentinien), Französisch, Deutsch, Italienisch,
Portugiesisch (auch für Brasilien), Polnisch, Türkisch, Indonesisch, Vietnamesisch, Russisch, Ukrainisch, Chinesisch, Japanisch,
Koreanisch, Hindi, Arabisch und Klingonisch. Nach dem Wechsel kannst du die neue Sprache behalten oder
zurückgehen. Arabisch hängt davon ab, wie gut dein Terminal Text von rechts nach links unterstützt. Klingonisch hat für viele
Computerbegriffe keine Wörter, darum sind manche davon umschrieben und andere bleiben englisch.

**Bildschirmschoner:** ein Sternenhimmel, Warpgeschwindigkeit oder beides abwechselnd. Er startet nach 5 Minuten ohne Tastendruck;
das kannst du ändern oder ausschalten. Shift+F9 startet ihn sofort.

![Bildschirmschoner](../screensaver.png)

## Das Benutzermenü

**F2** öffnet ein Menü mit deinen eigenen Befehlen. Du änderst es mit *Optionen › Benutzermenü bearbeiten*. Eine Zeile ohne Einrückung
ist ein Eintrag und beginnt mit seiner Taste; die eingerückten Zeilen darunter werden ausgeführt:

```
b  Auswahl im anderen Fenster sichern
    rsync -avh --progress %s %D/

p  Bild verkleinern
    magick %f -resize %{Breite in Pixeln:} klein-%f
```

| Code | Wird zu |
|---|---|
| `%f` | der Datei unter dem Cursor |
| `%s` | allen markierten Dateien |
| `%d` | diesem Ordner |
| `%F` | der Datei unter dem Cursor im anderen Fenster, mit ihrem ganzen Pfad |
| `%D` | dem Ordner des anderen Fensters |
| `%{frage}` | deiner Antwort auf eine Frage |
| `%%` | einem Prozentzeichen |

Namen werden automatisch in Anführungszeichen gesetzt, Leerzeichen sind also kein Problem. Setze selbst keine um die Codes. Die
Befehle laufen nur, wenn das aktive Fenster einen Ordner auf deinem eigenen Computer zeigt, und nicht im Root-Modus.

## Dateizuordnungen

Enter öffnet eine Datei mit dem Programm deines Desktops, oder im Betrachter, wenn sie Text enthält. **Ein ausführbares Programm
oder Skript wird gestartet**: Nimm F3, wenn du es nur ansehen willst. Archive öffnen sich wie ein Ordner.

Ein anderes Programm für einen Dateityp wählst du mit *Optionen › Dateizuordnungen bearbeiten*:

```
*.pdf = okular %f &
*.mp3 = mpv %f
```

Die erste passende Zeile gilt. `&` am Ende startet das Programm, ohne darauf zu warten. Lass es bei Programmen weg, die im Terminal
laufen.

## Dateien, die QC speichert

| Wo | Was |
|---|---|
| `~/.config/qc/menu` | dein Benutzermenü |
| `~/.config/qc/assoc` | die Dateizuordnungen |
| `~/.config/qc/state.json` | Einstellungen, Tabs, Lieblingsordner und der Verlauf von Ordnern, Befehlen und Dialogen |

Der Befehlsverlauf wird unverschlüsselt gespeichert, tippe also keine Passwörter in die Befehlszeile. Lösche `state.json`, während QC
geschlossen ist, um neu anzufangen. QC stellt von sich aus keine Verbindungen her und sendet niemandem etwas.

## Von der Befehlszeile starten

```
qc [LINKS] [RECHTS]     mit diesen Ordnern starten
qc -v DATEI             nur ansehen
qc -e DATEI             nur bearbeiten
qc --saver              nur der Bildschirmschoner
qc --cwd-file DATEI     beim Beenden den letzten Ordner in DATEI schreiben
qc --shell-init         Shell-Funktion: nach dem Beenden im letzten Ordner bleiben
qc --version            Versionsnummer
```

`qc -e` kann auch anderswo dein Editor sein, zum Beispiel mit `git config --global core.editor "qc -e"`.

## Alle Tasten

Das sind dieselben Listen, die F1 zeigt.

<!-- keys: a test checks that these tables are the same as qclib/help.py -->

### Hauptbildschirm

| Funktionstasten | |
|---|---|
| F1 | Hilfe |
| F2 | Benutzermenü |
| F3 | Ansehen; bei Ordnern: Größe |
| Shift+F3 | Hex-Ansicht |
| F4 | Bearbeiten |
| Shift+F4 | Neue Datei |
| F5 | Kopieren |
| Shift+F5 | Kopie im selben Ordner |
| F6 | Verschieben oder umbenennen |
| Shift+F6 | Umbenennen |
| F7 | Neuer Ordner |
| F8 | In den Papierkorb |
| Shift+F8 | Endgültig löschen |
| F9 | Menüleiste |
| Shift+F9 | Bildschirmschoner jetzt starten |
| F10 | Beenden |
| Alt+F1/F2, Shift+F1/F2 | Laufwerke, linkes oder rechtes Fenster |
| Alt+F5/F6 | Packen / entpacken |
| Alt+F7 | Dateien suchen |
| Alt+F8, Ctrl+F | Besuchte Ordner |
| Alt+F9 | Befehlsverlauf |
| Alt+F10 | Ordnerbaum |
| Ctrl+F1/F2 | Fenster ausblenden |
| Ctrl+F3..F7 | Sortieren nach Name, Erweiterung, Zeit, Größe, gar nicht |
| Ctrl+F8 | Git: Änderungen, Commit, Verlauf |

| Fenster | |
|---|---|
| Tab | Anderes Fenster; ergänzt Text in der Befehlszeile |
| Enter | Ordner, Archiv, Diskimage oder Datei öffnen |
| Ctrl+PgUp/PgDn | Ordner hoch / öffnen |
| Alt+a..z, Ctrl+S | Schnellsuche nach Name |
| Alt+←/→ | Voriger / nächster Ordner |
| Ctrl+T/W | Tab öffnen / schließen |
| Alt+PgUp/PgDn | Tab wechseln |
| Ctrl+Q/L | Schnellansicht / Info im anderen Fenster |
| Ctrl+U | Fenster tauschen |
| Ctrl+E | Gleicher Ordner im anderen Fenster |
| Ctrl+P | Anderes Fenster ausblenden |
| Ctrl+D | Lieblingsordner |
| Alt+. | Versteckte Dateien an/aus |
| Ctrl+R | Aktualisieren |

| Markieren | |
|---|---|
| Insert | Markieren und weiter |
| Space | Markieren; zeigt bei Ordnern auch die Größe |
| + - \* | Gruppe markieren, abwählen oder umkehren |

| Dateien | |
|---|---|
| Ctrl+A | Attribute: Rechte, Besitzer, Zeit |
| Ctrl+N | Mehrere Dateien umbenennen |
| Ctrl+Z | Löschen, Verschieben oder Umbenennen rückgängig machen |
| Alt+Del | Papierkorb: ansehen, zurückholen oder leeren |
| Ctrl+B | Hintergrundaufgaben |
| Ctrl+X | Root-Modus an/aus |
| Ctrl+V | System, Netzwerk, Dienste |
| M + ! · | Git: geändert, neu, Konflikt, ignoriert |

| Befehlszeile | |
|---|---|
| ? word | Beispiele für Terminalbefehle suchen |
| cd word | Zu einem besuchten Ordner mit diesem Wort springen |
| Ctrl+↑/↓ | Voriger / nächster Befehl |
| Alt+Enter, Ctrl+J | Dateinamen einfügen |
| Ctrl+O | Ausgabe der Befehle zeigen |
| Ctrl+G | Shell in diesem Ordner |
| Ctrl+Y | Zeile leeren |

### Betrachter

| Funktionstasten | |
|---|---|
| ↑ ↓ PgUp PgDn Home End | Blättern |
| F2 | Zeilenumbruch an/aus; ohne schieben ← und → |
| F4 | Hex / Text |
| F5 | Gehe zu Zeile, Offset (0x100) oder Prozent (50%) |
| F6 | Bearbeiten |
| F7 | Suchen: Text, Hex oder Regex |
| n / N | Nächster / voriger Treffer |
| F8 | Textkodierung |
| F9 | C64-BASIC-Listing eines PRG an/aus |
| + / - | Nächste / vorige Datei im Ordner |
| F3, F10, Esc, q | Schließen |

### Editor

| Funktionstasten | |
|---|---|
| F2, Ctrl+S | Speichern |
| Shift+F2 | Speichern unter |
| Shift+←↑↓→ | Markieren |
| F3 | Markieren an/aus |
| Ctrl+A | Alles markieren |
| Ctrl+C/X/V | Kopieren, Ausschneiden, Einfügen über die Zwischenablage |
| Ctrl+Z/R | Rückgängig / wiederholen |
| F7, Ctrl+F | Suchen |
| Shift+F7 | Weitersuchen |
| F4 | Suchen und ersetzen |
| F8 | Markierung oder Zeile löschen |
| Ctrl+Y | Zeile löschen |
| Tab, Shift+Tab | Einrücken; auch bei markierten Zeilen |
| F9, Ctrl+G | Gehe zu Zeile |
| F10, Esc | Schließen |

<!-- /keys -->

## Fragen

**Kann es meine Dateien beschädigen?** QC fragt vor dem Löschen und Überschreiben, benutzt wo möglich den Papierkorb und lässt die
alte Datei unversehrt, wenn eine Kopie misslingt. Behalte trotzdem eine Sicherung von allem, was wichtig ist, wie bei jedem
Programm, das mit Dateien umgeht.

**Läuft es unter macOS oder BSD?** Es wurde für Linux gemacht und anderswo nicht ausprobiert. Die Systembildschirme lesen Dateien, die es
nur unter Linux gibt; zumindest die werden nicht funktionieren.

**Und verglichen mit Midnight Commander?** Beide haben zwei Fenster und weitgehend dieselben Tasten. QC führt keine Skripte von mc aus und
liest seine Einstellungen nicht.

**Eine Übersetzung ist falsch. Wo kann ich sie ändern?** In `qclib/lang_xx.py`, eine Zeile pro Text; für Deutsch `qclib/lang_de.py`. Du
kannst sie in deiner eigenen Kopie ändern oder ein Issue öffnen.

**Ich habe einen Fehler gefunden.** [Öffne ein Issue](https://github.com/ErikBosman/quick-commander/issues) und schreibe, was du getan
hast, was passiert ist und welche Distribution, welches Terminal und welche Version (`qc --version`) du benutzt. Vielleicht wird er nicht
behoben: Das ist ein persönliches Projekt.

**Darf ich meine eigene Version machen?** Ja. Mache einen Fork und daraus, was du willst, solange der [Lizenztext](../../LICENSE) dabei
bleibt.

Diese Seite wurde von einer KI übersetzt. Im Zweifel gilt die [englische Fassung](../manual.md).
