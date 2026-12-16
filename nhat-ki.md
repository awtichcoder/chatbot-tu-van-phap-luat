# nhat-ki.md: nhật ký kỹ thuật

Ghi lại lịch sử làm việc để sau này biết vì sao có thay đổi nào đó.

Quy tắc:
- Mỗi session thêm MỘT mục mới ở CUỐI file theo mẫu bên dưới.
- Chỉ thêm, không sửa hoặc xóa các mục cũ.
- Ghi quyết định và lý do, không chỉ ghi việc đã làm.

Mẫu:

```
## [Ngày giờ] - [Tên người làm] - [Nhánh]
- Việc đã làm:
- Quyết định kỹ thuật và lý do:
- Vấn đề gặp phải và cách xử lý:
- Commit liên quan:
```

---

## [16/12/2026 18:50 (UTC+7)] - Kiệt (Claude làm hộ) - kiet
- Việc đã làm:
  - Đọc toàn bộ repo tại commit `4a36ad0` trên `main` để nắm trạng thái: Giai đoạn 1 (dữ liệu) xong, BM25 đã đánh giá local, dense/hybrid/rerank có code nhưng chưa chạy, phần sinh câu trả lời và giao diện chưa làm.
  - Tạo nhánh `kiet` từ `main`.
  - Tạo `handoff.md` (trạng thái hiện tại, danh sách file và vai trò, bước tiếp theo, đích đến) và `nhat-ki.md` (file này).
- Quyết định kỹ thuật và lý do:
  - Tạo nhánh `kiet` vì remote chỉ có `main`; quy trình mới yêu cầu mỗi người làm trên nhánh riêng (`khoa` hoặc `kiet`), không push thẳng lên `main`.
  - Đặt bước tiếp theo là viết `src/generation/answer.py` + kiểm tra trích dẫn + test, chứ chưa phải chạy Colab, vì bước này không cần GPU nên phiên làm việc tự động hằng ngày có thể làm ngay; phần dense/hybrid/rerank cần GPU Colab nên để sau.
  - Thêm chế độ `--dry-run` vào yêu cầu của `answer.py` để kiểm tra được pipeline khi chưa có API key LLM.
  - Không tạo README hay đổi code trong session này để giữ thay đổi chỉ gồm hai file quy trình.
- Vấn đề gặp phải và cách xử lý:
  - Repo chưa có README; vai trò từng file được tóm tắt trong `handoff.md` dựa trên docstring và `config.yaml`.
- Commit liên quan:
  - Commit thêm `handoff.md` và `nhat-ki.md` trên nhánh `kiet` (commit đầu tiên của nhánh, ngay sau `4a36ad0`).
