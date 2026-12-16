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

## [17/12/2026 05:05 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Làm lại lượt đêm 16→17/12 bị lỗi (lượt tự động không push được). Làm thẳng trên `main` theo yêu cầu của Kiệt.
  - Viết `src/generation/answer.py`: gộp chunk đã xếp hạng về cấp điều (tối đa 5 điều, giữ thứ tự xuất hiện đầu tiên), dựng `<ngu_canh>`, gọi `call_llm("answer.txt", ...)`, trả về `answer`, `articles`, `usage`, `invalid_citations`; CLI có `--dry-run` và `--json`.
  - Viết `src/generation/citation_check.py`: tách trích dẫn `[Điều X, Khoản Y, Tên văn bản]` và báo trích dẫn không khớp ngữ cảnh kèm lý do (sai văn bản, sai năm, sai điều, sai khoản).
  - Thêm `tests/test_generation.py` (12 test) và mục `generation` trong `config.yaml`.
- Quyết định kỹ thuật và lý do:
  - Mặc định đưa cả điều (mọi khoản) vào ngữ cảnh (`expand_articles: true`), không chỉ khoản BM25 tìm thấy, vì LLM cần đủ điều kiện và ngoại lệ trong cùng điều để trả lời đúng; có giới hạn `max_chars_per_article: 3000` để prompt không phình.
  - Khoản trong mỗi điều xếp theo số khoản, đoạn mở đầu (clause_no rỗng) đứng trước khoản 1, để ngữ cảnh đọc giống văn bản gốc.
  - Trong `<ngu_canh>` ghi kèm số hiệu văn bản (law_id) để LLM trích đúng văn bản; `check_citations` chấp nhận trích dẫn theo tên (bỏ "Luật/Bộ luật", năm, dấu câu, mở rộng viết tắt trong `data.name_aliases`) hoặc theo số hiệu.
  - Chấp nhận các biến thể trích dẫn hay gặp: thiếu Khoản, có Điểm, nhiều trích dẫn trong một ngoặc ngăn bởi ";". Trích dẫn ghi năm khác năm của văn bản trong ngữ cảnh bị coi là sai (bắt lỗi trích luật cũ, vd Bộ luật Lao động 2012).
  - Tham số để trong `config.yaml` (mục `generation`) thay vì cứng trong code, để đổi phương pháp truy xuất mặc định sau khi có số liệu dense/hybrid mà không sửa code.
  - Test thay module `src.llm.client` bằng module giả, nên chạy được khi chưa cài `openai`/`httpx` và chưa có API key.
- Vấn đề gặp phải và cách xử lý:
  - Máy chạy phiên này chưa cài đủ thư viện (thiếu `pyarrow`, `httpx`, ...) và chưa build `chunks.parquet`/`bm25.pkl`, nên chưa chạy được `--dry-run` trên dữ liệu thật. Không tự cài thư viện; để thành bước 1 của phiên sau.
  - Khoá viết tắt trong config là `blld` (chữ d) còn LLM thường viết "BLLĐ" (chữ đ): so khớp viết tắt không phân biệt "đ"/"d".
- Commit liên quan:
  - `aa831a8` – Thêm phần sinh câu trả lời có dry-run, kiểm tra trích dẫn và test.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.
