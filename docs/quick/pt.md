# QuickCommander: guia rápido

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · **Português** · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

O essencial numa página. Tudo o resto está no [manual completo](../manual.md) (em inglês).

![Dois painéis](../panels.png)

## Instalar e iniciar

Precisa de Linux com Python 3.12 ou mais recente, mas não precisa de ser root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Se faltar alguma coisa, consulte a [página de instalação](../install.md) (em inglês).

**O seu idioma:** prima F9 e escolha *Options › Language…*. Em português chama-se *Opções › Idioma
(Language)…*.

## Como funciona

Vê dois painéis, cada um com uma pasta. O painel com a barra clara é o ativo. Os ficheiros vão do
painel ativo para o outro.

1. Desloque-se com ↑ e ↓. Enter abre uma pasta, e Enter em `..` volta para cima.
2. Tab passa para o outro painel. Abra aí a pasta para onde os ficheiros devem ir.
3. Prima Tab outra vez, coloque a barra num ficheiro e prima F5. Enter copia-o.

## As teclas mais importantes

| Tecla | O que faz |
|---|---|
| F1 | mostrar todas as teclas |
| F9 | abrir o menu |
| Ctrl+K | procurar qualquer função pelo nome |
| Tab | passar para o outro painel |
| Insert | selecionar um ficheiro |
| F3 | ver um ficheiro |
| F4 | editar um ficheiro |
| F5 | copiar |
| F6 | mover ou mudar o nome |
| F7 | criar uma pasta |
| F8 | mover para o lixo |
| Ctrl+Z | desfazer eliminar, mover ou mudar o nome |
| Alt+F7 | procurar ficheiros |
| Alt+. | mostrar ou ocultar os ficheiros ocultos |
| F10 | sair |

O rato também funciona: clique, duplo clique para abrir, clique direito para selecionar.

**Uma tecla não faz nada?** Talvez o seu ambiente de trabalho a use. Prima Esc e depois um
algarismo: Esc 5 é F5, e Esc 0 é F10.

## Bom saber

- **Eliminar:** F8 usa o lixo, e Alt+Del abre-o. Shift+F8 elimina definitivamente. Em arquivos,
  noutros computadores e como root não há lixo.
- **Arquivos (zip, tar, 7z):** Enter abre-os como uma pasta. Alt+F5 comprime ficheiros e Alt+F6
  extrai-os.
- **Pens USB:** Alt+F1 mostra os discos. Enter abre uma pen, e Del remove-a com segurança.
- **Outros computadores:** escolha *Ligação SSH…* nessa mesma lista.
- **Comandos:** basta escrever, e Enter executa o comando nesta pasta. `? disco` procura exemplos.
- **Root:** Ctrl+X ativa e desativa o modo root. Tenha cuidado aí: pode danificar o sistema.

## Definições

Prima F9 e abra *Opções*. Aí encontra as definições, os temas de cores (também para daltónicos), o
idioma e a proteção de ecrã.
