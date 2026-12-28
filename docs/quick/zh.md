# QuickCommander：快速指南

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · **中文** · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

一页看懂要点。其他内容请看[完整手册](../manual.md)（英文）。

![两个面板](../panels.png)

## 安装和启动

需要装有 Python 3.12 或更新版本的 Linux，但不需要 root 权限。

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

如果缺少什么，请看[安装页面](../install.md)（英文）。

**切换语言**：按 F9，选择 *Options › Language…*。中文界面中的名称是 *选项 › 语言 (Language)…*。

## 使用方法

屏幕上有两个面板，各显示一个文件夹。带亮条的面板是活动面板。文件从活动面板传到另一个面板。

1. 用 ↑ 和 ↓ 移动。按 Enter 打开文件夹，在 `..` 上按 Enter 返回上一级。
2. 按 Tab 转到另一个面板，在那里打开要存放文件的文件夹。
3. 再按一次 Tab，把亮条移到一个文件上，然后按 F5。按 Enter 即可复制。

## 最重要的按键

| 按键 | 作用 |
|---|---|
| F1 | 显示所有按键 |
| F9 | 打开菜单 |
| Ctrl+K | 按名称查找任何功能 |
| Tab | 转到另一个面板 |
| Insert | 选择文件 |
| F3 | 查看文件 |
| F4 | 编辑文件 |
| F5 | 复制 |
| F6 | 移动或重命名 |
| F7 | 新建文件夹 |
| F8 | 移到回收站 |
| Ctrl+Z | 撤销删除、移动或重命名 |
| Alt+F7 | 查找文件 |
| Alt+. | 显示或不显示隐藏文件 |
| F10 | 退出 |

也可以用鼠标：单击，双击打开，右键单击选择。

**按键没有反应？** 可能是桌面环境占用了它。先按 Esc，再按一个数字：Esc 5 就是 F5，Esc 0 就是 F10。

## 实用提示

- **删除**：F8 使用回收站，Alt+Del 打开回收站。Shift+F8 永久删除。在压缩文件中、其他计算机上以及 root 模式下没有回收站。
- **压缩文件**：按 Enter 可以像文件夹一样打开 zip、tar 或 7z。Alt+F5 压缩文件，Alt+F6 解压。
- **U 盘**：Alt+F1 显示磁盘。按 Enter 打开 U 盘，按 Del 安全移除。
- **其他计算机**：在同一个列表中选择 *SSH 连接…*。
- **命令**：直接键入，按 Enter 就会在当前文件夹中执行命令。`? disk` 用来查找示例。
- **Root**：Ctrl+X 开启或关闭 root 模式。请小心使用：可能会损坏系统。

## 设置

按 F9，打开 *选项* 菜单。那里有设置、颜色主题（也有适合色盲用户的主题）、语言和屏幕保护程序。
