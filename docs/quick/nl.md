# QuickCommander: korte handleiding

[English](en.md) · **Nederlands** · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

De hoofdzaken op één pagina. Al het andere staat in de [volledige handleiding](../manual.md) (in het
Engels).

![Twee panelen](../panels.png)

## Installeren en starten

Je hebt Linux met Python 3.12 of nieuwer nodig, maar geen root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Ontbreekt er iets? Kijk dan op de [installatiepagina](../install.md) (in het Engels).

**Je eigen taal:** druk op F9 en kies *Options › Language…*. In het Nederlands heet dat *Opties ›
Taal (Language)…*.

## Zo werkt het

Je ziet twee panelen, elk met een map. Het paneel met de heldere balk is actief. Bestanden gaan van
het actieve paneel naar het andere.

1. Loop met ↑ en ↓. Enter opent een map, en Enter op `..` gaat weer omhoog.
2. Tab gaat naar het andere paneel. Open daar de map waar de bestanden heen moeten.
3. Druk weer op Tab, zet de balk op een bestand en druk op F5. Enter kopieert het.

## De belangrijkste toetsen

| Toets | Wat hij doet |
|---|---|
| F1 | alle toetsen tonen |
| F9 | het menu openen |
| Ctrl+K | elke functie op naam vinden |
| Tab | naar het andere paneel gaan |
| Insert | een bestand selecteren |
| F3 | een bestand bekijken |
| F4 | een bestand bewerken |
| F5 | kopiëren |
| F6 | verplaatsen of hernoemen |
| F7 | een map maken |
| F8 | naar de prullenbak verplaatsen |
| Ctrl+Z | wissen, verplaatsen of hernoemen ongedaan maken |
| Alt+F7 | bestanden zoeken |
| Alt+. | verborgen bestanden tonen of verbergen |
| F10 | stoppen |

De muis werkt ook: klik, dubbelklik om te openen, rechtsklik om te selecteren.

**Doet een toets niets?** Misschien gebruikt je bureaublad hem zelf. Druk op Esc en dan op een
cijfer: Esc 5 is F5, en Esc 0 is F10.

## Goed om te weten

- **Wissen:** F8 gebruikt de prullenbak, en Alt+Del opent die. Shift+F8 wist definitief. In
  archieven, op andere computers en als root is er geen prullenbak.
- **Archieven:** Enter opent een zip, tar of 7z als een map. Alt+F5 pakt bestanden in en Alt+F6 pakt
  ze uit.
- **USB-sticks:** Alt+F1 toont de schijven. Enter opent een stick, en Del verwijdert hem veilig.
- **Andere computers:** kies *SSH-verbinding…* in diezelfde lijst.
- **Opdrachten:** typ gewoon, en Enter voert de opdracht uit in deze map. `? disk` zoekt
  voorbeelden.
- **Root:** Ctrl+X zet de rootmodus aan en uit. Wees daar voorzichtig: je kunt het systeem
  beschadigen.

## Instellingen

Druk op F9 en open *Opties*. Daar vind je de instellingen, de kleurenthema's (ook voor
kleurenblinden), de taal en de screensaver.
