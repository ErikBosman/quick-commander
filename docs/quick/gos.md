# QuickCommander: korte handlaaiden

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · **Grunnegs** · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

De heufdzoaken op ain ziede. Ales aans staait in de [volledege handlaaiden](../nl/manual.md) (in t Nederlands).

![Twij panelen](../panels.png)

## Installeren en starten

Ie hebben Linux neudeg mit Python 3.12 of nijer, mor gain root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Mist der wat? Kiek din op de [installoatsieziede](../install.md) (in t Engels).

**Joen toal:** druk op F9 en kais *Options › Language…* (in t Grunnegs *Opties › Toal (Language)…*).

## Zo waarkt t

Ie zain twij panelen, elk mit n map. t Paneel mit de lichte baalk is aktief. Bestaanden goan van
t aktieve paneel noar t aandere.

1. Loop mit ↑ en ↓ deur de lieste. Enter opent n map, en Enter op `..` gaait weer omhoog.
2. Tab gaait noar t aandere paneel. Open de map woar de bestaanden hin mouten.
3. Druk nog ais op Tab, zet de baalk op n bestaand en druk op F5. Enter kopieert t.

## De belangriekste toetsen

| Toets | Wat e dut |
|---|---|
| F1 | ale toetsen zain loaten |
| F9 | t menu openen |
| Ctrl+K | elke functie op noam zuiken |
| Tab | noar t aandere paneel goan |
| Insert | n bestaand selecteren |
| F3 | n bestaand lezen |
| F4 | n bestaand bewaarken |
| F5 | kopiëren |
| F6 | verploatsen of hernuimen |
| F7 | n map moaken |
| F8 | noar de prullenbak verploatsen |
| Ctrl+Z | votsmieten, verploatsen of hernuimen ongedoan moaken |
| Alt+F7 | bestaanden zuiken |
| Alt+. | verborgen bestaanden zain loaten of verbaargen |
| F10 | ofsluten |

De moes waarkt ook: klik, dubbelklik om te openen, rechtsklik om te selecteren.

**Dut n toets niks?** Meschain bruukt joen buroblad hom zulf. Druk op Esc en din op n siefer: Esc 5 is F5,
en Esc 0 is F10.

## Goud om te waiten

- **Votsmieten:** F8 bruukt de prullenbak, en Alt+Del opent hom. Shift+F8 smit veurgoud vot. In
  archieven, op aandere computers en as root is der gain prullenbak.
- **Archieven:** Enter opent n zip, tar of 7z as n map. Alt+F5 pakt bestaanden in en Alt+F6 pakt ze oet.
- **USB-sticks:** Alt+F1 let de schieven zain. Enter opent n stick, en Del haalt hom der vaaileg oet.
- **Aandere computers:** kais *SSH-verbinding…* in dezulfde lieste.
- **Opdrachten:** typ gewoon, en Enter vouert de opdracht in dizze map oet. `? schief` zöcht veurbeelden.
- **Root:** Ctrl+X zet de rootmodus aan en oet. Wees doar veurzichteg: ie kinnen t systeem kepotmoaken.

## Instellingen

Druk op F9 en open *Opties*. Doar vinden ie de instellingen, de kleurenthema's (ook veur kleurenblinde
mensen), de toal en de screensaver.
