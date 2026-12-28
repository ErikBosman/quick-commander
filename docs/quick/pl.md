# QuickCommander: krótki przewodnik

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · **Polski** · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Najważniejsze rzeczy na jednej stronie. Cała reszta jest w [pełnym podręczniku](../manual.md) (po
angielsku).

![Dwa panele](../panels.png)

## Instalacja i uruchomienie

Potrzebujesz Linuksa z Pythonem 3.12 lub nowszym, ale nie musisz mieć uprawnień roota.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Jeśli czegoś brakuje, zajrzyj na [stronę o instalacji](../install.md) (po angielsku).

**Twój język:** naciśnij F9 i wybierz *Options › Language…*. Po polsku nazywa się to *Opcje › Język
(Language)…*.

## Jak to działa

Widzisz dwa panele, każdy z jednym katalogiem. Panel z jasnym paskiem jest aktywny. Pliki trafiają z
aktywnego panelu do drugiego.

1. Poruszaj się klawiszami ↑ i ↓. Enter otwiera katalog, a Enter na `..` wraca wyżej.
2. Tab przechodzi do drugiego panelu. Otwórz tam katalog, do którego mają trafić pliki.
3. Naciśnij Tab jeszcze raz, ustaw pasek na pliku i naciśnij F5. Enter go skopiuje.

## Najważniejsze klawisze

| Klawisz | Co robi |
|---|---|
| F1 | pokazuje wszystkie klawisze |
| F9 | otwiera menu |
| Ctrl+K | znajduje dowolną funkcję po nazwie |
| Tab | przechodzi do drugiego panelu |
| Insert | zaznacza plik |
| F3 | pokazuje zawartość pliku |
| F4 | edytuje plik |
| F5 | kopiuje |
| F6 | przenosi lub zmienia nazwę |
| F7 | tworzy katalog |
| F8 | przenosi do kosza |
| Ctrl+Z | cofa usunięcie, przeniesienie lub zmianę nazwy |
| Alt+F7 | szuka plików |
| Alt+. | pokazuje lub chowa ukryte pliki |
| F10 | kończy program |

Mysz też działa: kliknięcie, podwójne kliknięcie, aby otworzyć, prawy przycisk, aby zaznaczyć.

**Klawisz nic nie robi?** Może używa go Twoje środowisko graficzne. Naciśnij Esc, a potem cyfrę: Esc
5 to F5, a Esc 0 to F10.

## Warto wiedzieć

- **Usuwanie:** F8 używa kosza, a Alt+Del go otwiera. Shift+F8 usuwa trwale. W archiwach, na innych
  komputerach i w trybie root nie ma kosza.
- **Archiwa:** Enter otwiera zip, tar lub 7z jak katalog. Alt+F5 pakuje pliki, a Alt+F6 je
  rozpakowuje.
- **Pendrive'y:** Alt+F1 pokazuje dyski. Enter otwiera pendrive, a Del bezpiecznie go usuwa.
- **Inne komputery:** wybierz *Połączenie SSH…* na tej samej liście.
- **Polecenia:** po prostu pisz, a Enter wykona polecenie w tym katalogu. `? dysk` szuka przykładów.
- **Root:** Ctrl+X włącza i wyłącza tryb root. Uważaj w nim: możesz uszkodzić system.

## Ustawienia

Naciśnij F9 i otwórz *Opcje*. Znajdziesz tam ustawienia, motywy kolorów (także dla daltonistów),
język i wygaszacz ekranu.
