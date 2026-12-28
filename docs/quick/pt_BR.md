# QuickCommander: guia rápido

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · **Português (Brasil)** · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

O essencial em uma página. Todo o resto está no [manual completo](../manual.md) (em inglês).

![Dois painéis](../panels.png)

## Instalar e iniciar

Você precisa do Linux com Python 3.12 ou mais recente, mas não precisa ser root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Se faltar alguma coisa, veja a [página de instalação](../install.md) (em inglês).

**Seu idioma:** pressione F9 e escolha *Options › Language…*. Em português, isso se chama *Opções ›
Idioma (Language)…*.

## Como funciona

Você vê dois painéis, cada um com uma pasta. O painel com a barra clara é o ativo. Os arquivos vão
do painel ativo para o outro.

1. Mova-se com ↑ e ↓. Enter abre uma pasta, e Enter em `..` volta para cima.
2. Tab vai para o outro painel. Abra ali a pasta para onde os arquivos devem ir.
3. Pressione Tab de novo, coloque a barra em um arquivo e pressione F5. Enter copia o arquivo.

## As teclas mais importantes

| Tecla | O que faz |
|---|---|
| F1 | mostrar todas as teclas |
| F9 | abrir o menu |
| Ctrl+K | buscar qualquer função pelo nome |
| Tab | ir para o outro painel |
| Insert | selecionar um arquivo |
| F3 | ver um arquivo |
| F4 | editar um arquivo |
| F5 | copiar |
| F6 | mover ou renomear |
| F7 | criar uma pasta |
| F8 | mover para a lixeira |
| Ctrl+Z | desfazer o que foi excluído, movido ou renomeado |
| Alt+F7 | buscar arquivos |
| Alt+. | mostrar ou ocultar os arquivos ocultos |
| F10 | sair |

O mouse também funciona: clique, clique duplo para abrir, clique direito para selecionar.

**Uma tecla não faz nada?** Talvez a sua área de trabalho use essa tecla. Pressione Esc e depois um
dígito: Esc 5 é F5, e Esc 0 é F10.

## Bom saber

- **Excluir:** F8 usa a lixeira, e Alt+Del abre a lixeira. Shift+F8 exclui permanentemente. Em
  arquivos compactados, em outros computadores e como root não há lixeira.
- **Arquivos compactados:** Enter abre um zip, tar ou 7z como uma pasta. Alt+F5 compacta arquivos e
  Alt+F6 os descompacta.
- **Pendrives:** Alt+F1 mostra os discos. Enter abre um pendrive, e Del o remove com segurança.
- **Outros computadores:** escolha *Conexão SSH…* nessa mesma lista.
- **Comandos:** basta digitar, e Enter executa o comando nesta pasta. `? disco` busca exemplos.
- **Root:** Ctrl+X ativa e desativa o modo root. Tenha cuidado ali: você pode danificar o sistema.

## Configurações

Pressione F9 e abra *Opções*. Ali você encontra as configurações, os temas de cores (também para
daltônicos), o idioma e o protetor de tela.
