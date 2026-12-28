# QuickCommander: guía rápida

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · **Español** · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Lo principal en una página. Todo lo demás está en el [manual completo](../manual.md) (en inglés).

![Dos paneles](../panels.png)

## Instalar e iniciar

Necesitas Linux con Python 3.12 o posterior, pero no hace falta ser root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Si falta algo, consulta la [página de instalación](../install.md) (en inglés).

**Tu idioma:** pulsa F9 y elige *Options › Language…*. En español se llama *Opciones › Idioma
(Language)…*.

## Cómo funciona

Ves dos paneles, cada uno con una carpeta. El panel con la barra brillante es el activo. Los
archivos van del panel activo al otro.

1. Muévete con ↑ y ↓. Intro abre una carpeta, e Intro sobre `..` vuelve a subir.
2. Tab pasa al otro panel. Abre allí la carpeta a la que deben ir los archivos.
3. Pulsa Tab otra vez, pon la barra sobre un archivo y pulsa F5. Intro lo copia.

## Las teclas más importantes

| Tecla | Qué hace |
|---|---|
| F1 | mostrar todas las teclas |
| F9 | abrir el menú |
| Ctrl+K | buscar cualquier función por su nombre |
| Tab | pasar al otro panel |
| Insert | seleccionar un archivo |
| F3 | ver un archivo |
| F4 | editar un archivo |
| F5 | copiar |
| F6 | mover o renombrar |
| F7 | crear una carpeta |
| F8 | mover a la papelera |
| Ctrl+Z | deshacer lo eliminado, movido o renombrado |
| Alt+F7 | buscar archivos |
| Alt+. | mostrar u ocultar los archivos ocultos |
| F10 | salir |

El ratón también funciona: clic, doble clic para abrir y clic derecho para seleccionar.

**¿Una tecla no hace nada?** Puede que la use tu escritorio. Pulsa Esc y luego una cifra: Esc 5 es
F5, y Esc 0 es F10.

## Conviene saber

- **Eliminar:** F8 usa la papelera, y Alt+Supr la abre. Mayús+F8 elimina definitivamente. En
  archivos comprimidos, en otros equipos y como root no hay papelera.
- **Archivos comprimidos:** Intro abre un zip, tar o 7z como si fuera una carpeta. Alt+F5 comprime
  archivos y Alt+F6 los extrae.
- **Memorias USB:** Alt+F1 muestra los discos. Intro abre una memoria, y Supr la extrae con
  seguridad.
- **Otros equipos:** elige *Conexión SSH…* en esa misma lista.
- **Órdenes:** simplemente escribe, e Intro ejecuta la orden en esta carpeta. `? disco` busca
  ejemplos.
- **Root:** Ctrl+X activa y desactiva el modo root. Ten cuidado ahí: puedes dañar el sistema.

## Ajustes

Pulsa F9 y abre *Opciones*. Ahí encuentras los ajustes, los temas de colores (también para personas
daltónicas), el idioma y el salvapantallas.
