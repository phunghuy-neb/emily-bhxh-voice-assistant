# Dịch vụ Emily

Các unit dành cho systemd user. Tệp trong `systemd/` ghi `@REPO@`; `install-services.sh` điền đường dẫn thật của repo khi chép vào `~/.config/systemd/user`.
Các cổng nội bộ dùng `127.0.0.1`:

```text
Qdrant 6333 → RAG 4040 → AI 8877 ← TTS 3636 (AI chờ TTS mở cổng rồi mới chạy)
gateway 8766 ← tunnel robot.ragbhxh.bond
web     5050 ← tunnel app.ragbhxh.bond
```

Qdrant cần chạy bằng Docker; RAG chờ cổng 6333 tối đa 180 giây rồi
systemd thử lại nếu lỗi. Các script hiện có tự đọc môi trường/chọn GPU hoặc CPU.
`After` chỉ đảm bảo thứ tự khởi động, không đảm bảo backend đã sẵn sàng.
Web là trang quản trị, dùng Gunicorn `gthread`, 2 worker, 8 thread, timeout 120 giây.
Access log có ghi từ khóa tìm kiếm trên địa chỉ trang, không ghi mật khẩu.
Tài khoản quản trị tạo bằng lệnh `python -m emily_web.tao_quan_tri <tên>` trong `web_demo`.

## Cài và kiểm tra

Chạy từ thư mục gốc của repo khi sẵn sàng triển khai:

```bash
deploy/install-services.sh --start
deploy/emily-status.sh
journalctl --user -u emily-web -f
```

Bỏ `--start` để chỉ chép unit, nạp lại cấu hình và enable 5 dịch vụ.
Script trạng thái trả mã 0 khi cả 5 dịch vụ active, health đạt và tunnel active;
trả mã 1 nếu có lỗi. Gateway trả HTTP 401/426 vẫn được coi là sống.

Cần `loginctl enable-linger $USER` để dịch vụ chạy khi chưa đăng nhập.

Kiểm tra file, không khởi động dịch vụ:

```bash
python3 -m unittest deploy/test_units.py -v
```
