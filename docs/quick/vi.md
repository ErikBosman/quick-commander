# QuickCommander: hướng dẫn nhanh

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · **Tiếng Việt** · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

Những điều chính trên một trang. Mọi thứ khác có trong [hướng dẫn đầy đủ](../manual.md) (bằng tiếng
Anh).

![Hai khung](../panels.png)

## Cài đặt và khởi động

Bạn cần Linux với Python 3.12 trở lên, nhưng không cần quyền root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

Nếu thiếu gì đó, hãy xem [trang cài đặt](../install.md) (bằng tiếng Anh).

**Ngôn ngữ của bạn:** nhấn F9 và chọn *Options › Language…*. Trong tiếng Việt, mục này là *Tùy chọn
› Ngôn ngữ (Language)…*.

## Cách hoạt động

Bạn thấy hai khung, mỗi khung có một thư mục. Khung có thanh sáng là khung đang hoạt động. Tệp đi từ
khung đang hoạt động sang khung kia.

1. Di chuyển bằng ↑ và ↓. Enter mở một thư mục, còn Enter trên `..` quay lên thư mục trên.
2. Tab chuyển sang khung kia. Ở đó, hãy mở thư mục mà bạn muốn đưa tệp đến.
3. Nhấn Tab lần nữa, đặt thanh vào một tệp và nhấn F5. Enter sao chép tệp đó.

## Các phím quan trọng nhất

| Phím | Tác dụng |
|---|---|
| F1 | hiện tất cả các phím |
| F9 | mở menu |
| Ctrl+K | tìm chức năng bất kỳ theo tên |
| Tab | chuyển sang khung kia |
| Insert | chọn một tệp |
| F3 | xem một tệp |
| F4 | sửa một tệp |
| F5 | sao chép |
| F6 | di chuyển hoặc đổi tên |
| F7 | tạo thư mục |
| F8 | chuyển vào thùng rác |
| Ctrl+Z | hoàn tác việc xóa, di chuyển hoặc đổi tên |
| Alt+F7 | tìm tệp |
| Alt+. | hiện hoặc giấu các tệp ẩn |
| F10 | thoát |

Chuột cũng dùng được: nhấp, nhấp đúp để mở, nhấp chuột phải để chọn.

**Một phím không có tác dụng?** Có thể môi trường desktop của bạn đang dùng phím đó. Nhấn Esc rồi
nhấn một chữ số: Esc 5 là F5, và Esc 0 là F10.

## Nên biết

- **Xóa:** F8 dùng thùng rác, và Alt+Del mở thùng rác. Shift+F8 xóa vĩnh viễn. Trong kho nén, trên
  máy tính khác và khi dùng quyền root thì không có thùng rác.
- **Kho nén:** Enter mở tệp zip, tar hoặc 7z như một thư mục. Alt+F5 nén tệp và Alt+F6 giải nén.
- **USB:** Alt+F1 hiện các đĩa. Enter mở một USB, và Del gỡ nó an toàn.
- **Máy tính khác:** chọn *Kết nối SSH…* trong cùng danh sách đó.
- **Lệnh:** cứ gõ, và Enter chạy lệnh trong thư mục này. `? disk` tìm ví dụ.
- **Root:** Ctrl+X bật và tắt chế độ root. Hãy cẩn thận khi ở đó: bạn có thể làm hỏng hệ thống.

## Tùy chỉnh

Nhấn F9 và mở *Tùy chọn*. Ở đó có phần cài đặt, các chủ đề màu (cả cho người mù màu), ngôn ngữ và
trình bảo vệ màn hình.
