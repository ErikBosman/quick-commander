# QuickCommander: guida rapida

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · **Italiano** · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Le cose principali in una pagina. Tutto il resto è nel [manuale completo](../manual.md) (in
inglese).

![Due pannelli](../panels.png)

## Installare e avviare

Ti serve Linux con Python 3.12 o più recente, ma non serve essere root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Se manca qualcosa, vedi la [pagina di installazione](../install.md) (in inglese).

**La tua lingua:** premi F9 e scegli *Options › Language…*. In italiano si chiama *Opzioni › Lingua
(Language)…*.

## Come funziona

Vedi due pannelli, ognuno con una cartella. Il pannello con la barra luminosa è quello attivo. I
file vanno dal pannello attivo all'altro.

1. Spostati con ↑ e ↓. Enter apre una cartella, ed Enter su `..` torna su.
2. Tab passa all'altro pannello. Apri lì la cartella in cui devono andare i file.
3. Premi di nuovo Tab, metti la barra su un file e premi F5. Enter lo copia.

## I tasti più importanti

| Tasto | Che cosa fa |
|---|---|
| F1 | mostra tutti i tasti |
| F9 | apre il menu |
| Ctrl+K | trova qualsiasi funzione per nome |
| Tab | passa all'altro pannello |
| Insert | seleziona un file |
| F3 | visualizza un file |
| F4 | modifica un file |
| F5 | copia |
| F6 | sposta o rinomina |
| F7 | crea una cartella |
| F8 | sposta nel cestino |
| Ctrl+Z | annulla un'eliminazione, uno spostamento o una rinomina |
| Alt+F7 | trova file |
| Alt+. | mostra o nasconde i file nascosti |
| F10 | esce dal programma |

Funziona anche il mouse: clic, doppio clic per aprire, clic destro per selezionare.

**Un tasto non fa niente?** Forse lo usa il tuo desktop. Premi Esc e poi una cifra: Esc 5 è F5, ed
Esc 0 è F10.

## Buono a sapersi

- **Eliminare:** F8 usa il cestino, e Alt+Del lo apre. Shift+F8 elimina definitivamente. Negli
  archivi, su altri computer e come root non c'è il cestino.
- **Archivi:** Enter apre uno zip, tar o 7z come una cartella. Alt+F5 comprime i file e Alt+F6 li
  estrae.
- **Chiavette USB:** Alt+F1 mostra i dischi. Enter apre una chiavetta, e Del la rimuove in
  sicurezza.
- **Altri computer:** scegli *Connessione SSH…* nello stesso elenco.
- **Comandi:** basta digitare, ed Enter esegue il comando in questa cartella. `? disco` cerca esempi.
- **Root:** Ctrl+X attiva e disattiva la modalità root. Lì fai attenzione: puoi danneggiare il
  sistema.

## Impostazioni

Premi F9 e apri *Opzioni*. Lì trovi le impostazioni, i temi colori (anche per chi è daltonico), la
lingua e il salvaschermo.
