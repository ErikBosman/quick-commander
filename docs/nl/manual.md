# Handleiding van QuickCommander

[README](../../README.md) · [Installeren](../install.md) (in het Engels) · **Handleiding**

[English](../manual.md) · **Nederlands** · [Français](../fr/manual.md) · [Deutsch](../de/manual.md)

**Begin hier**
- [De eerste vijf minuten](#de-eerste-vijf-minuten)
- [Het scherm](#het-scherm)
- [Als een toets niets doet](#als-een-toets-niets-doet)

**Dagelijks werk**
- [Door je mappen lopen](#door-je-mappen-lopen)
- [Bestanden selecteren](#bestanden-selecteren)
- [Kopiëren, verplaatsen en wissen](#kopiëren-verplaatsen-en-wissen)
- [Ongedaan maken en de prullenbak](#ongedaan-maken-en-de-prullenbak)
- [Bekijken en bewerken](#bekijken-en-bewerken)
- [De opdrachtregel](#de-opdrachtregel)

**Meer plaatsen**
- [Archieven](#archieven)
- [USB-sticks en schijven](#usb-sticks-en-schijven)
- [Andere computers via SSH](#andere-computers-via-ssh)
- [Bestanden waarvoor je root nodig hebt](#bestanden-waarvoor-je-root-nodig-hebt)

**Gereedschap**
- [Bestanden zoeken](#bestanden-zoeken)
- [Mappen vergelijken en synchroniseren](#mappen-vergelijken-en-synchroniseren)
- [Veel bestanden hernoemen](#veel-bestanden-hernoemen)
- [Git](#git)
- [Schijfgebruik, dubbele bestanden en ander gereedschap](#schijfgebruik-dubbele-bestanden-en-ander-gereedschap)
- [Systeem, netwerk en diensten](#systeem-netwerk-en-diensten)

**Je eigen QC**
- [Instellingen, thema's en talen](#instellingen-themas-en-talen)
- [Het gebruikersmenu](#het-gebruikersmenu)
- [Bestandskoppelingen](#bestandskoppelingen)
- [Bestanden die QC bewaart](#bestanden-die-qc-bewaart)
- [Starten vanaf de opdrachtregel](#starten-vanaf-de-opdrachtregel)

**Om op te zoeken**
- [Alle toetsen](#alle-toetsen)
- [Vragen](#vragen)

---

## De eerste vijf minuten

Start met `qc`. QC begint in het Engels. Voor Nederlands druk je op **F9** en kies je
*Options › Language…* en dan *Nederlands*. Later vind je dit onder *Opties › Taal (Language)…*. Deze
handleiding gebruikt de namen uit de Nederlandse menu's; de plaatjes tonen de Engelse versie.

Je ziet twee panelen, elk met een map. Het meeste werk gaat van het ene naar het andere: uit het
**actieve** paneel, dat met de heldere cursorbalk, komen de bestanden, en naar het andere paneel
gaan ze toe.

1. Loop met **↑** en **↓**. **Enter** opent een map, en Enter op `..` gaat weer omhoog.
2. **Tab** springt naar het andere paneel. Ga daar naar de map waar je bestanden heen moeten.
3. Ga met Tab terug, zet de cursor op een bestand en druk op **F5**. De andere map is al ingevuld,
   dus Enter kopieert het bestand.
4. Druk op **F3** om in een bestand te kijken en op **Esc** om het weer te sluiten.
5. Met **F10** stop je.

Drie toetsen om te onthouden, want ze brengen je bij al het andere:

| Toets | Wat hij doet |
|---|---|
| **F1** | toont alle toetsen |
| **F9** | opent de menubalk |
| **Ctrl+K** | vindt elke functie op naam: typ bijvoorbeeld `map` voor alles met mappen |

![Een functie vinden met Ctrl+K](../palette.png)

De muis werkt ook: klik om ergens heen te gaan, dubbelklik om te openen, rechtsklik om te
selecteren, scrol, en klik op het menu, de kolomkoppen en de toetsenbalk onderaan.

## Het scherm

![Twee panelen met het kopieervenster](../panels.png)

Van boven naar beneden: de menubalk met datum en tijd, de twee panelen, de opdrachtregel, en de
balk met de functietoetsen. Elk paneel toont gegevens van het bestand onder de cursor en de vrije
ruimte op de schijf.

**Weergaven van een paneel**, in de menu's *Links* en *Rechts*:

| Weergave | Toont |
|---|---|
| Volledig | naam, grootte, datum en tijd |
| Kort | alleen namen, in kolommen |
| Uitgebreid | ook de rechten en de eigenaar |
| Info | gegevens van de schijf en van het bestand in het andere paneel (Ctrl+L) |
| Boom | de mappen als boom; Enter opent er een in het andere paneel |
| Snel bekijken | de inhoud van het bestand in het andere paneel, terwijl je door de lijst loopt (Ctrl+Q) |

*Volledig* laat de datum en tijd weg als de terminal smaller is dan 84 kolommen, en *Uitgebreid*
toont de eigenaar vanaf 120 kolommen. Een paneel alleen (Ctrl+P) heeft meer ruimte.

Kies *Info*, *Boom* of *Snel bekijken* nog een keer om de bestanden terug te krijgen.

![Snel bekijken](../quickview.png)

**Sorteren:** Ctrl+F3 tot en met Ctrl+F7, of klik op een kolomkop. Kies dezelfde volgorde nog een
keer om hem om te keren. Getallen in namen staan in de gewone volgorde: `9` komt vóór `10`.

**Filter:** *Links › Filter…* toont alleen bepaalde bestanden, zoals `*.py;*.md`. Laat het leeg om
alles weer te zien. Mappen blijven altijd zichtbaar.

**Verborgen bestanden:** Alt+. toont of verbergt ze.

**Tabbladen:** Ctrl+T opent een tabblad in het actieve paneel en Ctrl+W sluit het. Met Alt+PgUp en
Alt+PgDn wissel je. QC onthoudt je tabbladen voor de volgende keer.

**Eén groot paneel:** Ctrl+P verbergt het andere paneel. Ctrl+U wisselt de twee om, en Ctrl+E opent
dezelfde map in allebei.

## Als een toets niets doet

Bureaubladen en terminals houden sommige toetsen voor zichzelf. KDE gebruikt bijvoorbeeld Alt+F1 en
Alt+F2, en sommige terminals openen hun eigen menu met F10. Er is altijd een andere manier:

- **Esc en dan een cijfer** is een functietoets: Esc 1 is F1, en Esc 0 is F10.
- **Shift+F1** en **Shift+F2** openen de schijvenlijst, net als Alt+F1 en Alt+F2.
- **Ctrl+K** vindt elke functie op naam, zonder de toets.
- **F9** opent het menu, waar de toets naast elke functie staat.

Je kunt de sneltoets ook uitzetten in de instellingen van je bureaublad of terminal.

Werkt Alt met een letter niet? Sommige terminals gebruiken dat voor hun menu, en meestal kun je dat
uitzetten. **Ctrl+S** start hetzelfde snelle zoeken.

## Door je mappen lopen

| Toets | Gaat naar |
|---|---|
| Enter | de map onder de cursor; voor bestanden, zie [Bestandskoppelingen](#bestandskoppelingen) |
| Ctrl+PgUp | een map omhoog, vanaf elke plek in de lijst |
| Alt+← en Alt+→ | de vorige en de volgende map, zoals in een browser |
| Alt en een letter | snel zoeken: typ de naam verder; ↓ en ↑ gaan naar de volgende en vorige treffer |
| Alt+F8 of Ctrl+F | bezochte mappen, de meest gebruikte bovenaan; typ een paar letters om te zoeken |
| Ctrl+D | je favoriete mappen; Ins voegt de huidige toe, Del verwijdert er een |
| Alt+F10 | de mappenboom van de hele schijf |
| Alt+F1 en Alt+F2 | schijven, favorieten, de prullenbak en SSH, voor het linker- of rechterpaneel |

Ook de opdrachtregel begrijpt `cd`, met iets extra's: als de map niet bestaat, zoekt QC in de mappen
die je hebt bezocht. Zo brengt `cd proj` je bijvoorbeeld naar `~/work/2026/projects`. `cd -` gaat
terug.

## Bestanden selecteren

Zonder selectie werkt alles op het bestand onder de cursor. Zo kies je er meerdere:

- **Insert** selecteert een bestand en gaat omlaag. De **spatiebalk** selecteert het en blijft staan;
  bij een map zie je dan ook de grootte.
- **+** selecteert een groep op naam, zoals `*.jpg;*.png`. **-** deselecteert een groep, en **\***
  keert de selectie om. + en \* slaan mappen over, maar bij + kun je *Ook mappen* aanvinken.
- De **rechtermuisknop** en Ctrl+klik selecteren ook.

Geselecteerde bestanden krijgen een √ en een andere kleur. Onder in het paneel staat hoeveel het er
zijn en hoe groot ze samen zijn. De spatiebalk, +, - en \* doen dit alleen zolang de opdrachtregel
leeg is.

## Kopiëren, verplaatsen en wissen

| Toets | Actie |
|---|---|
| F5 | naar het andere paneel kopiëren |
| F6 | naar het andere paneel verplaatsen; typ in plaats daarvan een nieuwe naam om te hernoemen |
| Shift+F5 | het bestand onder de cursor kopiëren binnen dezelfde map |
| Shift+F6 | het bestand onder de cursor hernoemen |
| F7 | een map maken; `a/b/c` maakt er drie tegelijk |
| F8 | naar de prullenbak verplaatsen |
| Shift+F8 | definitief wissen |

Je kunt het doel nog veranderen voordat je op Enter drukt. Een ↓ naast een veld betekent dat er
eerdere antwoorden zijn; Ctrl+↓ toont ze.

**Opties bij het kopiëren**
- *Links volgen* kopieert het bestand waar een link naar wijst, in plaats van de link. Dit heb je
  nodig om een link van je schijf te kopiëren naar een zip, een andere computer of een paneel in
  rootmodus, want daar kan QC geen links maken.
- *Achteraf controleren* leest de kopie terug en vergelijkt die met de bron. Dat duurt langer, maar
  is de moeite waard bij een back-up of een oude USB-stick.

**Terwijl het loopt**

| Toets | Actie |
|---|---|
| P | pauzeren en weer doorgaan |
| B | op de achtergrond doorgaan, zodat je verder kunt werken |
| N | nu starten, als de taak op een andere wacht |
| Esc | afbreken |

**Ctrl+B** toont de taken op de achtergrond. Kopieertaken wachten op elkaar, want op één schijf gaat
het na elkaar sneller. Heb je ze liever allemaal tegelijk? Zet dan *Kopieertaken wachten op elkaar*
uit in de instellingen.

**Bestaat het bestand al?** QC toont de datum en grootte van beide, en vertelt welke nieuwer is. Je
kunt overschrijven, overslaan, hernoemen, of in één keer voor alle bestanden beslissen: *Alles*,
*Alle overslaan* of *Alleen nieuwere*. Op je eigen computer kun je ook *Toevoegen* kiezen: dat zet
het nieuwe bestand achter het oude.

Een bestand wordt eerst onder een tijdelijke naam gekopieerd. Breek je halverwege af of is de schijf
vol, dan blijft het oude bestand dus zoals het was. Alleen *Toevoegen* schrijft in het oude bestand
zelf. Op btrfs en xfs is een kopie op dezelfde schijf meteen klaar, en die kost geen extra ruimte tot
je hem verandert.

## Ongedaan maken en de prullenbak

**Ctrl+Z** draait terug wat je met F8 hebt gewist, of hebt verplaatst of hernoemd, ook als je veel
bestanden tegelijk hebt hernoemd. Je ziet eerst wat er teruggaat. Druk nog een keer voor de actie
daarvoor. Het werkt voor acties op je eigen computer, tot je QC afsluit. Kopieën worden niet
teruggedraaid: die wis je zelf. Ook een bestand dat is overschreven, komt niet terug.

**Alt+Del** opent de prullenbak met alles wat erin zit, ook wat andere programma's erin hebben gedaan.
Het is dezelfde prullenbak die je bureaublad gebruikt.

| Toets | Actie |
|---|---|
| Enter | terugzetten |
| F8 | definitief wissen |
| Shift+F8 | de hele prullenbak legen |

In archieven, op andere computers en in rootmodus is er geen prullenbak. Daar wist F8 definitief, en
dat zegt QC van tevoren.

## Bekijken en bewerken

**F3** opent de viewer. Die kan ook heel grote bestanden aan, omdat hij alleen het stuk leest dat je
ziet.

- **F7** zoekt naar tekst, hexadecimale bytes of een reguliere expressie; **n** en **N** zoeken
  verder.
- **F4** wisselt tussen tekst en hexadecimaal.
- **F5** gaat naar een regel (`120`), een offset (`0x100`) of een percentage (`50%`).
- **F8** probeert een andere tekencodering, voor oude bestanden met vreemde tekens.
- **+** en **-** gaan naar het volgende en het vorige bestand in de map.
- Een Commodore 64-programma in BASIC (`.prg`) opent als listing. **F9** wisselt tussen de listing en
  de bytes.

F3 op een map berekent de grootte ervan.

**F4** opent de editor, en **Shift+F4** maakt een nieuw bestand. De editor heeft syntaxkleuren,
ongedaan maken, zoeken en vervangen, en gebruikt het klembord van het systeem. De toetsen ken je al:
Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z, en Ctrl+S of F2 om op te slaan. F1 toont de rest. De editor opent
bestanden tot 64 MB.

Wat je kopieert of knipt, komt op Wayland en X11 op het klembord van het systeem, met de programma's
van de [installatiepagina](../install.md#what-it-needs) (in het Engels). Op X11 plakt Ctrl+V alleen
wat je in QC zelf hebt gekopieerd. Gebruik voor tekst uit een ander programma de plaktoets van je
terminal, vaak Ctrl+Shift+V.

Heb je liever je eigen editor? Onder *Opties › Instellingen…* kun je F4 `$EDITOR` laten starten. Is
`$VISUAL` ook ingesteld, dan wordt die gebruikt.

![Het thema Commodore 64](../c64.png)

## De opdrachtregel

Begin gewoon te typen: de tekst komt op de opdrachtregel onder de panelen, en Enter voert hem uit in
de map van het actieve paneel.

| Toets | Actie |
|---|---|
| Tab | een naam of opdracht aanvullen |
| Alt+Enter of Ctrl+J | de namen van de geselecteerde bestanden op de regel zetten |
| Ctrl+↑ en Ctrl+↓ | eerdere opdrachten; Alt+F9 toont ze in een lijst |
| Ctrl+O | de uitvoer van eerdere opdrachten bekijken |
| Ctrl+G | een shell openen in deze map; `exit` brengt je terug |
| Ctrl+Y of Esc | de regel leegmaken |

**Hulp bij opdrachten.** Typ `?` voor een lijst met voorbeelden van terminalopdrachten, of `? schijf`
om erin te zoeken. Enter zet er een op de opdrachtregel, met je geselecteerde bestanden al ingevuld,
en voert hem niet uit. Je maakt hem eerst zelf af: woorden in hoofdletters moet je nog invullen. F1
opent de handleiding van de opdracht.

![Hulp bij terminalopdrachten](../commands.png)

Toont het actieve paneel een andere computer, dan worden opdrachten daar uitgevoerd. In
[rootmodus](#bestanden-waarvoor-je-root-nodig-hebt) worden ze als root uitgevoerd.

## Archieven

**Enter** op een archief opent het als een map. Kopieer bestanden eruit met F5, bekijk ze met F3.

| Soort | Lezen | Wijzigen |
|---|---|---|
| zip, jar, war, apk, cbz, whl, xpi | ja | ja: erin kopiëren, mappen maken, wissen, bewerken |
| tar, ook met gz, bz2, xz of zst | ja | nee |
| 7z, rar, cbr, iso, rpm, deb, cab, arj, lzh, lha, cpio, dmg, wim | met `7z` | nee |
| d64, d71, d81 (diskimages van de Commodore) | ja | nee |

Binnen een zip kun je geen bestanden hernoemen of kopiëren. Een zip in een ander archief of op een
andere computer is alleen-lezen: kopieer hem eerst naar je eigen schijf.

**Alt+F5** pakt de geselecteerde bestanden in als zip, tar.gz, tar.xz, tar.zst, tar of 7z. **Alt+F6**
pakt archieven uit, elk in een eigen map, tenzij je dat uitzet. Voor tar.zst heb je Python 3.14 of
nieuwer nodig, en voor 7z het programma `7z`.

In een zip komt het bestand waar een link naar wijst, niet de link zelf. Links naar mappen worden
weggelaten, en QC vertelt je welke. In een tar blijven links gewoon links.

Bestanden zoals `.docx` en `.epub` zijn vanbinnen zipbestanden, maar Enter opent ze met hun eigen
programma.

## USB-sticks en schijven

**Alt+F1** (of Shift+F1) opent de lijst voor het linkerpaneel, en Alt+F2 die voor het rechterpaneel.
Je ziet alle schijven met hun vrije ruimte, je favorieten, de prullenbak en SSH.

- Een schijf met *(niet gekoppeld)* is aangesloten, maar nog niet in gebruik. **Enter** koppelt en
  opent hem.
- Een schijf met **⏏** kun je loshalen. **Del** verwijdert hem veilig: QC schrijft alles weg wat nog
  wacht, en vertelt je wanneer je hem kunt loshalen.

QC gebruikt hiervoor `udisksctl`, net als je bureaublad, dus normaal is root niet nodig. Is er toch
een wachtwoord nodig, dan vraagt het systeem erom.

## Andere computers via SSH

Kies *SSH-verbinding…* in de schijvenlijst (Alt+F1). QC biedt de computers uit `~/.ssh/config` aan en
die je eerder hebt gebruikt, of je typt `gebruiker@computer`. Een wachtwoord of een vraag over de
hostsleutel verschijnt op het gewone scherm.

Daarna werkt het paneel als elk ander: kopiëren in beide richtingen, bekijken, bewerken, hernoemen en
wissen. Een bestand dat je bewerkt, wordt opgehaald en bij het opslaan teruggeschreven. Wissen is
definitief, want aan de andere kant is er geen prullenbak. *Mappen vergelijken* werkt ook, maar
[het meeste gereedschap heeft een lokale map nodig](#bestanden-zoeken).

De verbinding gebruikt je eigen programma `ssh`, met je eigen sleutels en instellingen, en blijft open
tot vijf minuten na het laatste gebruik. Heeft een computer een andere poort of een eigen sleutel, zet
hem dan in `~/.ssh/config`:

```
Host nas
    HostName 192.168.1.20
    User ik
    Port 2222
```

De andere computer heeft de GNU-versies van `find`, `cp` en `sha256sum` nodig, zoals elke normale Linux
die heeft. Kleine systemen met BusyBox, en sommige NAS-apparaten, hebben die niet standaard.

## Bestanden waarvoor je root nodig hebt

Mag je ergens niet schrijven? Dan biedt QC na een duidelijke waarschuwing aan om door te gaan als
root, en `sudo` vraagt om je wachtwoord. **Ctrl+X** zet de rootmodus met de hand aan en uit.

In rootmodus is de titel van het paneel rood. QC zelf draait nooit als root: alleen de losse
opdrachten voor dat paneel doen dat, zoals het kopiëren van een bestand. **Wat je daar op de
opdrachtregel typt, wordt ook als root uitgevoerd, en Ctrl+G opent een shell als root.** Het andere
paneel blijft van jou. In rootmodus is er geen prullenbak en kun je niets ongedaan maken, dus neem de
tijd.

In rootmodus kun je kopiëren, verplaatsen, hernoemen, wissen, bekijken, bewerken, mappen maken en
vergelijken. [Het meeste andere gereedschap](#bestanden-zoeken) werkt daar niet, zoals *Kenmerken*.
Gebruik dan een opdracht, bijvoorbeeld `chown`.

## Bestanden zoeken

Dit gereedschap en het meeste hieronder werkt alleen in gewone mappen op je eigen computer: niet in
een archief, via SSH of in rootmodus. *Mappen vergelijken* en *Bestanden vergelijken* werken daar wel.

**Alt+F7** zoekt in de huidige map en alles daaronder. Je kunt combineren:

- **Naam:** `verslag` vindt elke naam met dat woord erin; `*.jpg;*.png` vindt deze soorten.
- **Inhoud:** tekst of een reguliere expressie.
- **Grootte:** bijvoorbeeld minstens `10M`.
- **Datum:** gewijzigd in de laatste zoveel dagen.
- Verborgen bestanden, mappen, en of het zoeken op één schijf moet blijven.

In de lijst met resultaten gaat Enter naar het bestand, F3 bekijkt het en F4 bewerkt het. **F5 zet
alle resultaten in een paneel**, waar je ze kunt selecteren, kopiëren en wissen zoals in een map.

## Mappen vergelijken en synchroniseren

Open in elk paneel een map, en kies uit het menu *Opdrachten*.

**Mappen vergelijken** selecteert wat verschilt, zodat je het met F5 kunt kopiëren.

| Keuze | Vergelijkt |
|---|---|
| Datum en grootte | snel; selecteert van elk bestand het nieuwste |
| Alleen grootte | handig als de datums verloren zijn gegaan |
| Volledige inhoud | leest elk bestand in de twee mappen |
| Volledige inhoud, met alle submappen | de hele boom, en geeft een lijst van de verschillen |

Met de laatste controleer je een back-up. Dat werkt ook via SSH: de andere computer berekent zelf de
checksums, dus de bestanden hoeven niet over het netwerk. Enter in de lijst gaat naar het bestand.

**Mappen synchroniseren** maakt de bestanden in twee lokale mappen gelijk, met alle submappen. Kies de
richting: beide kanten op, waarbij het nieuwste bestand wint, of spiegelen van de ene kant naar de
andere. Spiegelen wist ook wat alleen aan de andere kant staat. Je kunt ook de inhoud laten
vergelijken in plaats van de datum, en verborgen bestanden meenemen. Daarna zie je het hele plan, en
er gebeurt niets tot je akkoord gaat:

| Toets | Actie |
|---|---|
| Spatie, ← of → | de richting voor dit bestand veranderen |
| - | het overslaan |
| Del | het wissen, als het maar aan één kant staat |
| F3 | het verschil tonen |
| Enter | het plan uitvoeren |

Een bestand met **≠** verschilt, maar geen van beide kanten is nieuwer. Er gebeurt niets mee tot je
een richting kiest.

Bestanden die worden gewist, gaan naar de prullenbak, maar bestanden die worden overschreven niet. Lege
mappen worden niet gekopieerd, en mappen worden nooit gewist.

**Bestanden vergelijken** toont het verschil tussen twee geselecteerde bestanden, of tussen de
bestanden onder de cursor in beide panelen. Bij heel grote bestanden kan dat lang duren, en Esc stopt
het niet.

## Veel bestanden hernoemen

Selecteer de bestanden en druk op **Ctrl+N**. Het *masker* beschrijft de nieuwe naam:

| In het masker | Wordt |
|---|---|
| `[N]` | de oude naam, zonder extensie |
| `[N1-3]` | de eerste drie tekens daarvan |
| `[E]` | de extensie |
| `[C]` | een teller; begint hij bij `001`, dan krijg je drie cijfers |
| `[D]` | de datum van vandaag |

Een paar voorbeelden:

| Je wilt | Masker | Zoeken → Vervangen |
|---|---|---|
| `IMG_4711.jpg` → `vakantie 001.jpg` | `vakantie [C].[E]`, teller `001` | |
| `mijn_oude_lied.mp3` → `mijn oude lied.mp3` | `[N].[E]` | `_` → een spatie |
| `notities.txt` → `2026-05-01 notities.txt` | `[D] [N].[E]` | |

Je kunt de letters ook veranderen in kleine letters, hoofdletters of alleen een eerste hoofdletter.
*Voorbeeld* toont eerst elke oude en nieuwe naam. Enter hernoemt daarna, Esc gaat terug om iets aan te
passen, en met Ctrl+Z draai je achteraf alles terug. Kan één bestand niet worden hernoemd, dan houden
ze allemaal hun oude naam.

## Git

In een git-repository staat bij elk bestand naast de naam hoe het ervoor staat:

| Teken | Betekenis |
|---|---|
| M | gewijzigd |
| + | nieuw |
| ! | in conflict |
| · | genegeerd |

**Ctrl+F8** opent het Git-scherm, met alles wat er is gewijzigd.

![Het Git-scherm](../git.png)

| Toets | Actie |
|---|---|
| Enter | de verschillen in dit bestand tonen |
| Spatie | dit bestand kiezen voor de commit, of het er weer uit halen (√) |
| A | alles kiezen |
| C | een bericht schrijven en de commit maken |
| L | historie |

Dit scherm heeft nog een paar tekens: **-** is een gewist bestand, **R** een hernoemd bestand, en **±**
een bestand dat opnieuw is gewijzigd nadat je het had gekozen. Bij conflicten (**!**) kun je niet alles
kiezen en geen commit maken: los ze eerst op, en druk dan bij elk van die bestanden op de spatiebalk.
Een commit voert ook de hooks van de repository uit.

QC doet nooit een push of pull: gebruik daarvoor de opdrachtregel. Brengt een repository eigen
programma's mee (*filters*), dan blijft het scherm voor de veiligheid dicht, want alleen kijken zou ze
al starten.

## Schijfgebruik, dubbele bestanden en ander gereedschap

In het menu *Opdrachten*:

- **Schijfgebruik** toont wat de ruimte inneemt, het grootste eerst. Enter gaat dieper, en F5 opent de
  map die je bekijkt in het paneel.
- **Dubbele bestanden** vergelijkt de inhoud, niet de namen. Het resultaat komt in een paneel, waarin
  alle exemplaren behalve het eerste zijn geselecteerd. Kijk het na voordat je op F8 drukt.

In het menu *Bestanden*:

- **Kenmerken** (Ctrl+A): rechten, eigenaar en tijd, ook voor alles in submappen. Bij meerdere bestanden
  zie je de waarden van het eerste. Druk je op OK zonder iets te veranderen, dan krijgen ze allemaal de
  rechten van dat eerste bestand. Verander je alleen de eigenaar of de tijd, dan blijven de rechten
  zoals ze zijn.
- **Link maken**, symbolisch of hard.
- **Splitsen** en **Samenvoegen**: een groot bestand in delen knippen, en ze weer aan elkaar zetten.
- **Checksum**: SHA-256, SHA-1, MD5, SHA-512 of BLAKE2.

## Systeem, netwerk en diensten

**Ctrl+V** opent drie schermen. Tab gaat naar het volgende en F10 sluit ze.

**Systeem** toont de processor, het geheugen, de schijven en de programma's. C, M, N en P sorteren de
programma's op processor, geheugen, naam of nummer. Del stopt het gekozen programma, na een vraag.

![Systeeminformatie](../system.png)

**Netwerk** toont de snelheid, adressen en verbindingen, en welke poorten open zijn. Met ← en → kies je
een netwerkverbinding.

**Diensten en logboek** toont de systemd-diensten, met de mislukte bovenaan. De onderste helft toont het
logboek van de gekozen dienst. Enter opent het logboek van die dienst sinds het opstarten van de
computer, en E toont alle fouten sinds dat moment. Beide tonen hooguit de laatste 5000 regels. Het lezen
kan even duren, en Esc stopt het niet. Sommige logboeken zijn alleen zichtbaar voor beheerders.

![Diensten en logboek](../services.png)

## Instellingen, thema's en talen

Alles staat in het menu *Opties*.

**Instellingen** heeft schakelaars voor de prullenbak, wachtende kopieertaken, wachten op een toets na
een opdracht, verborgen bestanden, mappen bovenaan, de menubalk, je eigen editor, een vraag bij het
afsluiten, en het starten van QC bij elke terminal.

**Kleurenthema:** Norton-blauw, nacht, licht, Commodore 64, zwart-wit, een groen scherm of amberscherm,
hoog contrast op zwart, en twee voor kleurenblinden: rood-groen en blauw-geel.

**Taal:** Engels, Nederlands, Fries, Gronings, Spaans (ook voor Argentinië), Frans, Duits, Italiaans,
Portugees (ook voor Brazilië), Pools, Turks, Indonesisch, Vietnamees, Russisch, Oekraïens, Chinees,
Japans, Koreaans, Hindi, Arabisch en Klingon. Na het overschakelen kun je de nieuwe taal houden of
teruggaan. Hoe goed Arabisch eruitziet, hangt af van hoe goed je terminal tekst van rechts naar links
ondersteunt. Klingon heeft voor veel computertermen geen woord. Sommige zijn daarom omschreven, en
andere blijven in het Engels.

**Screensaver:** een sterrenhemel, warpsnelheid of beide om de beurt. Hij start na 5 minuten zonder
toets; dat kun je veranderen of uitzetten. Shift+F9 start hem meteen.

![Screensaver](../screensaver.png)

## Het gebruikersmenu

**F2** opent een menu met je eigen opdrachten. Je past het aan met *Opties › Gebruikersmenu bewerken*.
Een regel die niet inspringt is een keuze in het menu, en begint met zijn toets; de ingesprongen
regels eronder worden uitgevoerd:

```
b  Back-up van de selectie naar het andere paneel
    rsync -avh --progress %s %D/

p  De foto kleiner maken
    magick %f -resize %{Breedte in pixels:} klein-%f
```

| Code | Wordt |
|---|---|
| `%f` | het bestand onder de cursor |
| `%s` | alle geselecteerde bestanden |
| `%d` | deze map |
| `%F` | het bestand onder de cursor in het andere paneel, met het hele pad |
| `%D` | de map van het andere paneel |
| `%{vraag}` | je antwoord op een vraag |
| `%%` | een procentteken |

Namen komen vanzelf tussen aanhalingstekens, dus spaties zijn geen probleem. Zet zelf geen
aanhalingstekens om de codes. De opdrachten werken alleen als het actieve paneel een map op je eigen
computer toont, en niet in rootmodus.

## Bestandskoppelingen

Enter opent een bestand met het programma van je bureaublad, of in de viewer als het tekst is. **Een
programma of script dat uitvoerbaar is, wordt gestart**: gebruik F3 als je het alleen wilt bekijken.
Archieven openen als een map.

Wil je een ander programma voor een soort bestand, gebruik dan *Opties › Koppelingen bewerken*:

```
*.pdf = okular %f &
*.mp3 = mpv %f
```

De eerste regel die past, wordt gebruikt. Met `&` aan het eind start het programma zonder dat QC erop
wacht. Laat het weg bij programma's die in de terminal draaien.

## Bestanden die QC bewaart

| Waar | Wat |
|---|---|
| `~/.config/qc/menu` | je gebruikersmenu |
| `~/.config/qc/assoc` | bestandskoppelingen |
| `~/.config/qc/state.json` | instellingen, tabbladen, favorieten, en de geschiedenis van mappen, opdrachten en vensters |

De opdrachtgeschiedenis wordt als gewone, leesbare tekst bewaard, dus typ geen wachtwoorden op de
opdrachtregel. Wis `state.json` terwijl QC gesloten is om opnieuw te beginnen. QC maakt uit zichzelf
geen verbindingen en stuurt niemand iets.

## Starten vanaf de opdrachtregel

```
qc [LINKS] [RECHTS]     starten met deze mappen
qc -v BESTAND           alleen bekijken
qc -e BESTAND           alleen bewerken
qc --saver              alleen de screensaver
qc --cwd-file BESTAND   bij het afsluiten de laatste map in BESTAND schrijven
qc --shell-init         shellfunctie: na het afsluiten in de laatste map blijven
qc --version            versienummer
```

`qc -e` werkt ook als je editor in andere programma's, bijvoorbeeld met
`git config --global core.editor "qc -e"`.

## Alle toetsen

Dit zijn dezelfde lijsten die F1 toont.

<!-- keys: a test checks that these tables are the same as qclib/help.py -->

### Hoofdscherm

| Functietoetsen | |
|---|---|
| F1 | Help |
| F2 | Gebruikersmenu |
| F3 | Lezen; op een map: de grootte |
| Shift+F3 | Lezen als hex |
| F4 | Bewerken |
| Shift+F4 | Nieuw bestand |
| F5 | Kopiëren |
| Shift+F5 | Kopie in dezelfde map |
| F6 | Verplaatsen of hernoemen |
| Shift+F6 | Hernoemen |
| F7 | Nieuwe map |
| F8 | Naar prullenbak |
| Shift+F8 | Definitief wissen |
| F9 | Menubalk |
| Shift+F9 | Screensaver nu starten |
| F10 | Stoppen |
| Alt+F1/F2, Shift+F1/F2 | Schijven, linker- of rechterpaneel |
| Alt+F5/F6 | Inpakken / uitpakken |
| Alt+F7 | Bestanden zoeken |
| Alt+F8, Ctrl+F | Bezochte mappen |
| Alt+F9 | Opdrachtgeschiedenis |
| Alt+F10 | Mappenboom |
| Ctrl+F1/F2 | Paneel verbergen |
| Ctrl+F3..F7 | Sorteren op naam, extensie, tijd, grootte, niet |
| Ctrl+F8 | Git: wijzigingen, commit, historie |

| Panelen | |
|---|---|
| Tab | Ander paneel; vult tekst op de opdrachtregel aan |
| Enter | Map, archief, diskimage of bestand openen |
| Ctrl+PgUp/PgDn | Map omhoog / openen |
| Alt+a..z, Ctrl+S | Snel zoeken op naam |
| Alt+←/→ | Vorige / volgende map |
| Ctrl+T/W | Tabblad openen / sluiten |
| Alt+PgUp/PgDn | Van tabblad wisselen |
| Ctrl+Q/L | Snel bekijken / info in het andere paneel |
| Ctrl+U | Panelen omwisselen |
| Ctrl+E | Zelfde map in ander paneel |
| Ctrl+P | Ander paneel verbergen |
| Ctrl+D | Favoriete mappen |
| Alt+. | Verborgen bestanden aan/uit |
| Ctrl+R | Verversen |

| Selecteren | |
|---|---|
| Insert | Selecteer en ga omlaag |
| Space | Selecteer; toont bij mappen ook de grootte |
| + - \* | Groep selecteren, deselecteren of omkeren |

| Bestanden | |
|---|---|
| Ctrl+A | Kenmerken: rechten, eigenaar, tijd |
| Ctrl+N | Meerdere bestanden hernoemen |
| Ctrl+Z | Wissen, verplaatsen of hernoemen ongedaan maken |
| Alt+Del | Prullenbak: bekijken, terugzetten of legen |
| Ctrl+B | Achtergrondtaken |
| Ctrl+X | Rootmodus aan/uit |
| Ctrl+V | Systeem, netwerk, diensten |
| M + ! · | Git: gewijzigd, nieuw, conflict, genegeerd |

| Opdrachtregel | |
|---|---|
| ? word | Voorbeelden van terminalopdrachten zoeken |
| cd word | Spring naar een bezochte map met dit woord |
| Ctrl+↑/↓ | Vorige / volgende opdracht |
| Alt+Enter, Ctrl+J | Bestandsnaam invoegen |
| Ctrl+O | Uitvoer van opdrachten tonen |
| Ctrl+G | Shell in deze map |
| Ctrl+Y | Regel leegmaken |

### Viewer

| Functietoetsen | |
|---|---|
| ↑ ↓ PgUp PgDn Home End | Bladeren |
| F2 | Regels afbreken aan/uit; bij uit schuiven ← en → |
| F4 | Hex / tekst |
| F5 | Ga naar regel, offset (0x100) of percentage (50%) |
| F6 | Bewerken |
| F7 | Zoeken: tekst, hex of regex |
| n / N | Volgende / vorige treffer |
| F8 | Tekencodering |
| F9 | C64-BASIC-listing van een PRG aan/uit |
| + / - | Volgend / vorig bestand in de map |
| F3, F10, Esc, q | Sluiten |

### Editor

| Functietoetsen | |
|---|---|
| F2, Ctrl+S | Opslaan |
| Shift+F2 | Opslaan als |
| Shift+←↑↓→ | Selecteren |
| F3 | Markeren aan/uit |
| Ctrl+A | Alles selecteren |
| Ctrl+C/X/V | Kopiëren, knippen, plakken via het systeemklembord |
| Ctrl+Z/R | Ongedaan maken / opnieuw |
| F7, Ctrl+F | Zoeken |
| Shift+F7 | Volgende zoeken |
| F4 | Zoeken en vervangen |
| F8 | Selectie of regel wissen |
| Ctrl+Y | Regel wissen |
| Tab, Shift+Tab | Inspringen; werkt ook op geselecteerde regels |
| F9, Ctrl+G | Ga naar regel |
| F10, Esc | Sluiten |

<!-- /keys -->

## Vragen

**Kan het mijn bestanden beschadigen?** QC vraagt het je voordat het iets wist of overschrijft, gebruikt
waar het kan de prullenbak, en laat het oude bestand heel als een kopie mislukt. Houd toch een back-up
van wat belangrijk is, zoals bij elk programma dat met bestanden werkt.

**Werkt het op macOS of BSD?** Het is gemaakt voor Linux en nergens anders geprobeerd. De
systeemschermen lezen bestanden die alleen Linux heeft, dus in elk geval die zullen niet werken.

**Wat is het verschil met Midnight Commander?** Beide hebben twee panelen en grotendeels dezelfde
toetsen. QC voert geen scripts van mc uit en leest de instellingen van mc niet.

**Een vertaling klopt niet. Waar verbeter ik die?** In `qclib/lang_xx.py`, met één regel per tekst. Je kunt
het in je eigen kopie aanpassen, of een issue openen.

**Ik heb een fout gevonden.** [Open een issue](https://github.com/ErikBosman/quick-commander/issues), en
vertel wat je deed, wat er gebeurde, en welke distributie, welke terminal en welke versie
(`qc --version`) je gebruikt. Misschien wordt de fout niet opgelost: dit is een persoonlijk project.

**Mag ik mijn eigen versie maken?** Ja. Maak een fork en verander die in wat je maar wilt, zolang je de
[licentietekst](../../LICENSE) erbij houdt.

Deze pagina is vertaald door een AI. Bij twijfel geldt de [Engelse versie](../manual.md).
