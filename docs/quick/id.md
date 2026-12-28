# QuickCommander: panduan singkat

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · **Bahasa Indonesia** · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Hal-hal utama dalam satu halaman. Selebihnya ada di [manual lengkap](../manual.md) (dalam bahasa
Inggris).

![Dua panel](../panels.png)

## Memasang dan memulai

Anda memerlukan Linux dengan Python 3.12 atau yang lebih baru, tetapi tidak perlu root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Jika ada yang kurang, lihat [halaman pemasangan](../install.md) (dalam bahasa Inggris).

**Bahasa Anda:** tekan F9 dan pilih *Options › Language…*. Dalam bahasa Indonesia namanya *Opsi ›
Bahasa (Language)…*.

## Cara kerjanya

Anda melihat dua panel, masing-masing dengan satu folder. Panel dengan bilah terang adalah panel
aktif. File berpindah dari panel aktif ke panel lain.

1. Bergeraklah dengan ↑ dan ↓. Enter membuka folder, dan Enter pada `..` kembali ke atas.
2. Tab pindah ke panel lain. Di sana, buka folder tujuan file Anda.
3. Tekan Tab lagi, letakkan bilah pada sebuah file, lalu tekan F5. Enter menyalinnya.

## Tombol terpenting

| Tombol | Fungsinya |
|---|---|
| F1 | menampilkan semua tombol |
| F9 | membuka menu |
| Ctrl+K | mencari fungsi apa pun menurut namanya |
| Tab | pindah ke panel lain |
| Insert | memilih file |
| F3 | melihat file |
| F4 | mengedit file |
| F5 | menyalin |
| F6 | memindahkan atau mengganti nama |
| F7 | membuat folder |
| F8 | memindahkan ke tong sampah |
| Ctrl+Z | mengurungkan penghapusan, pemindahan, atau penggantian nama |
| Alt+F7 | mencari file |
| Alt+. | menampilkan atau menyembunyikan file tersembunyi |
| F10 | keluar |

Mouse juga bisa dipakai: klik, klik dua kali untuk membuka, klik kanan untuk memilih.

**Sebuah tombol tidak berfungsi?** Mungkin desktop Anda sendiri memakainya. Tekan Esc, lalu sebuah
angka: Esc 5 adalah F5, dan Esc 0 adalah F10.

## Perlu diketahui

- **Menghapus:** F8 menggunakan tong sampah, dan Alt+Del membukanya. Shift+F8 menghapus permanen. Di
  dalam arsip, di komputer lain, dan sebagai root tidak ada tong sampah.
- **Arsip:** Enter membuka zip, tar, atau 7z seperti folder. Alt+F5 mengompres file dan Alt+F6
  mengekstraknya.
- **Flashdisk USB:** Alt+F1 menampilkan disk. Enter membuka flashdisk, dan Del melepasnya dengan
  aman.
- **Komputer lain:** pilih *Koneksi SSH…* di daftar yang sama.
- **Perintah:** ketik saja, dan Enter menjalankan perintah di folder ini. `? disk` mencari contoh.
- **Root:** Ctrl+X menyalakan dan mematikan mode root. Berhati-hatilah di sana: Anda bisa merusak
  sistem.

## Pengaturan

Tekan F9 dan buka *Opsi*. Di sana ada pengaturan, tema warna (juga untuk orang buta warna), bahasa,
dan screensaver.
