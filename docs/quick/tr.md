# QuickCommander: kısa kılavuz

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · **Türkçe** · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

En önemli şeyler tek sayfada. Geri kalan her şey [tam kılavuzda](../manual.md) (İngilizce).

![İki panel](../panels.png)

## Kurma ve başlatma

Python 3.12 veya daha yenisi olan bir Linux gerekir, ama root gerekmez.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Bir şey eksikse [kurulum sayfasına](../install.md) (İngilizce) bakın.

**Diliniz:** F9 tuşuna basın ve *Options › Language…* öğesini seçin. Türkçede bunun adı *Seçenekler
› Dil (Language)…* olur.

## Nasıl çalışır

Her birinde bir klasör olan iki panel görürsünüz. Parlak çubuğun olduğu panel etkindir. Dosyalar
etkin panelden diğerine gider.

1. ↑ ve ↓ ile gezinin. Enter bir klasörü açar, `..` üzerinde Enter ise yukarı döner.
2. Tab diğer panele geçer. Orada dosyaların gideceği klasörü açın.
3. Yeniden Tab tuşuna basın, çubuğu bir dosyanın üzerine getirin ve F5 tuşuna basın. Enter dosyayı
   kopyalar.

## En önemli tuşlar

| Tuş | Ne yapar |
|---|---|
| F1 | tüm tuşları gösterir |
| F9 | menüyü açar |
| Ctrl+K | herhangi bir işlevi adıyla bulur |
| Tab | diğer panele geçer |
| Insert | bir dosyayı seçer |
| F3 | bir dosyayı görüntüler |
| F4 | bir dosyayı düzenler |
| F5 | kopyalar |
| F6 | taşır veya yeniden adlandırır |
| F7 | klasör oluşturur |
| F8 | çöpe taşır |
| Ctrl+Z | silme, taşıma veya yeniden adlandırmayı geri alır |
| Alt+F7 | dosya bulur |
| Alt+. | gizli dosyaları gösterir veya gizler |
| F10 | programdan çıkar |

Fare de çalışır: tıklayın, açmak için çift tıklayın, seçmek için sağ tıklayın.

**Bir tuş hiçbir şey yapmıyor mu?** Masaüstünüz onu kendisi kullanıyor olabilir. Esc tuşuna, sonra
bir rakama basın: Esc 5, F5 yerine; Esc 0 ise F10 yerine geçer.

## Bilmekte fayda var

- **Silme:** F8 çöpü kullanır, Alt+Del çöpü açar. Shift+F8 kalıcı olarak siler. Arşivlerde, başka
  bilgisayarlarda ve root olarak çalışırken çöp yoktur.
- **Arşivler:** Enter bir zip, tar veya 7z dosyasını klasör gibi açar. Alt+F5 dosyaları paketler,
  Alt+F6 paketi açar.
- **USB bellekler:** Alt+F1 diskleri gösterir. Enter bir belleği açar, Del onu güvenle kaldırır.
- **Başka bilgisayarlar:** aynı listede *SSH bağlantısı…* öğesini seçin.
- **Komutlar:** yazmaya başlamanız yeter, Enter komutu bu klasörde çalıştırır. `? disk` örnek arar.
- **Root:** Ctrl+X root modunu açar ve kapatır. Orada dikkatli olun: sisteme zarar verebilirsiniz.

## Ayarlar

F9 tuşuna basın ve *Seçenekler* menüsünü açın. Orada ayarları, renk temalarını (renk körleri için
de), dili ve ekran koruyucuyu bulursunuz.
