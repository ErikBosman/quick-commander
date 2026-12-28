# QuickCommander: guía rápida

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · **Español (Argentina)** · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Lo principal en una página. Todo lo demás está en el [manual completo](../manual.md) (en inglés).

![Dos paneles](../panels.png)

## Instalar e iniciar

Necesitás Linux con Python 3.12 o posterior, pero no hace falta ser root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Si falta algo, consultá la [página de instalación](../install.md) (en inglés).

**Tu idioma:** presioná F9 y elegí *Options › Language…*. En español se llama *Opciones › Idioma
(Language)…*.

## Cómo funciona

Ves dos paneles, cada uno con una carpeta. El panel con la barra brillante es el activo. Los
archivos van del panel activo al otro.

1. Movete con ↑ y ↓. Enter abre una carpeta, y Enter sobre `..` vuelve a subir.
2. Tab pasa al otro panel. Abrí ahí la carpeta a la que deben ir los archivos.
3. Presioná Tab otra vez, poné la barra sobre un archivo y presioná F5. Enter lo copia.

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

El mouse también funciona: clic, doble clic para abrir y clic derecho para seleccionar.

**¿Una tecla no hace nada?** Puede que la use tu escritorio. Presioná Esc y después un dígito:
Esc 5 es F5, y Esc 0 es F10.

## Conviene saber

- **Eliminar:** F8 usa la papelera, y Alt+Supr la abre. Shift+F8 elimina definitivamente. En
  archivos comprimidos, en otras computadoras y como root no hay papelera.
- **Archivos comprimidos:** Enter abre un zip, tar o 7z como si fuera una carpeta. Alt+F5 comprime
  archivos y Alt+F6 los extrae.
- **Pendrives:** Alt+F1 muestra los discos. Enter abre un pendrive, y Supr lo quita de forma segura.
- **Otras computadoras:** elegí *Conexión SSH…* en esa misma lista.
- **Comandos:** simplemente escribí, y Enter ejecuta el comando en esta carpeta. `? disco` busca
  ejemplos.
- **Root:** Ctrl+X activa y desactiva el modo root. Tené cuidado ahí: podés dañar el sistema.

## Configuración

Presioná F9 y abrí *Opciones*. Ahí encontrás la configuración, los temas de colores (también para
personas daltónicas), el idioma y el protector de pantalla.
