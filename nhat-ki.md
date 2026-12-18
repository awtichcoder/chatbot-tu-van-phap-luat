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

## [17/12/2026 05:25 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Cài thư viện của project lên máy cloud (Kiệt đồng ý), trừ `sentence-transformers` và `faiss-cpu`.
  - Thử chạy trên dữ liệu thật nhưng không tải được kho luật (máy cloud không vào được `huggingface.co`). Kiệt chọn viết phần đánh giá với dữ liệu mẫu trước.
  - Viết `src/eval/answer_eval.py`, file dữ liệu mẫu `data/sample/answer_eval_sample.json`, `tests/test_answer_eval.py`; chạy `python -m src.eval.answer_eval --sample --dry-run` ra `reports/sample/answer_eval.md`.
- Quyết định kỹ thuật và lý do:
  - Tách chỉ số thành hai nhóm: phần ngữ cảnh (không cần LLM, chạy được với `--dry-run`) và phần câu trả lời (cần LLM), để đo được chất lượng truy xuất ngay cả khi chưa có API key.
  - Chỉ số câu trả lời đo bằng code (có trích dẫn, mọi trích dẫn khớp ngữ cảnh, trích trúng điều gold, từ chối) bên cạnh LLM-judge, vì judge tốn tiền và có thể chấm lệch; số đo bằng code rẻ và lặp lại được.
  - Thêm `match_citations()` trả về điều khớp của từng trích dẫn để biết câu trả lời có trích trúng điều gold không; `check_citations()` dùng lại nên hành vi cũ giữ nguyên.
  - Dữ liệu mẫu để trong `data/sample/` (được commit) và ghi rõ là DỮ LIỆU MẪU, nội dung rút gọn, không phải văn bản chính thức. Lượt chạy `--sample` ghi vào `reports/sample/`, có dòng cảnh báo đầu báo cáo, để không lẫn với kết quả thật trong `reports/`.
  - Lỗi ở một câu (truy xuất hoặc gọi LLM) được ghi vào cột `error` và lượt chạy tiếp tục, để một lỗi mạng không làm mất cả 50 câu đã trả tiền.
  - Mặc định 50 câu mỗi lượt có gọi LLM (`eval.answer.max_questions`) để giữ chi phí nhỏ.
- Vấn đề gặp phải và cách xử lý:
  - Máy cloud không vào được `huggingface.co` (bị chặn bởi cài đặt mạng): chưa chạy được bước dữ liệu thật; ghi thành bước đang chờ trong `handoff.md`.
  - Kết quả mẫu 100% điều gold có trong ngữ cảnh là do kho mẫu chỉ có 8 điều và ngữ cảnh lấy 5 điều; không có ý nghĩa đánh giá, chỉ chứng tỏ pipeline chạy đúng.
  - Test bắt được lỗi tiêu đề chunk mẫu ghi "Khoản 2.0" do cột số khoản kiểu Int64; đã ép về `int`.
- Commit liên quan:
  - `14b0a3e` – Thêm đánh giá câu trả lời (answer_eval) chạy được trên dữ liệu mẫu.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 05:55 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Máy cloud đã tải được kho luật `undertheseanlp/UTS_VLC` và bộ hỏi–đáp từ Hugging Face sau khi Kiệt mở các tên miền HF trong cài đặt mạng. `python -m src.data.build` ra đúng số cũ: 305 văn bản, 19.880 điều, 71.276 chunk, 1.633 câu test.
  - `python -m src.retrieval.build_bm25` (65 giây), chạy thử `python -m src.generation.answer "Người lao động nghỉ việc không báo trước có được trả lương không?" --dry-run`: ngữ cảnh lấy 5 điều của Bộ luật Lao động (Điều 168, 115, 35, 99, 100).
  - `python -m src.eval.answer_eval --dry-run` trên toàn bộ 1.633 câu test: 37,1% câu có ít nhất 1 điều gold trong ngữ cảnh, 28,4% điều gold nằm trong ngữ cảnh, 5 điều mỗi câu. Hai số này trùng Hit@5 = 0.371 và Recall@5 = 0.284 của BM25 trong `reports/retrieval.md`, nghĩa là bước gộp về cấp điều của phần sinh câu trả lời không làm mất điều nào. Lượt 200 câu đầu cho 32,5% / 25,2%.
  - Kiểm tra tên văn bản thật với `match_citations()`: lấy một điều của mỗi văn bản, ghi trích dẫn theo 4 cách (tên, tên + năm, tên + số hiệu, chữ thường). Ban đầu 4/305 văn bản không khớp; sau khi sửa thì 305/305 khớp.
- Quyết định kỹ thuật và lý do:
  - Năm ban hành trong trích dẫn chỉ lấy năm đứng riêng, không lấy năm nằm trong số hiệu: tên luật sửa đổi hay chứa số hiệu của luật được sửa (vd "Luật Sửa đổi, bổ sung một số điều của Bộ luật Hình sự số 100/2015/QH13", ban hành 2017), trước đây bị coi là "sai năm ban hành".
  - Gộp khoảng trắng và xuống dòng ở tên văn bản (cả trong ngữ cảnh lẫn khi tách trích dẫn): hai tiêu đề trong kho luật viết hoa và có xuống dòng, làm regex trích dẫn không bắt được.
  - Chỉ chạy dry-run vì chưa có `.env`; không thêm khoá nào vào repo. Báo cáo thật ở `reports/answer_eval.md`, báo cáo mẫu vẫn ở `reports/sample/`.
  - Không commit `data/processed/` và `indexes/` (đã `.gitignore`); chỉ commit `reports/runs/answer_eval.parquet` (212 KB) giống `bm25.parquet` đã có.
- Vấn đề gặp phải và cách xử lý:
  - Lần chạy lại `src.data.build` đổi thứ tự hai dòng có cùng số câu trong bảng lĩnh vực của `reports/data_stats.md`; không có thay đổi thật nên giữ nguyên file cũ.
- Commit liên quan:
  - `74cdd73` – Chạy answer_eval dry-run trên tập test thật; sửa khớp trích dẫn với tên văn bản thật.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 07:30 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Làm bước 1 của `handoff.md`: giao diện Streamlit `app.py` (ô nhập câu hỏi, câu trả lời, danh sách điều luật trong ngữ cảnh, cảnh báo trích dẫn không khớp, nút câu hỏi mẫu khi ở chế độ mẫu, xem prompt khi chưa gọi LLM).
  - Tách logic sang `src/ui/logic.py` và viết `tests/test_ui_logic.py` (14 test). `python -m pytest tests`: 32 pass, 4 bỏ qua.
- Quyết định kỹ thuật và lý do:
  - Tự chọn chế độ: dữ liệu thật chỉ khi có đủ `chunks.parquet` và `bm25.pkl`, thiếu thì dùng DỮ LIỆU MẪU và nói rõ file nào thiếu, để `streamlit run app.py` luôn mở được ngay cả trên máy chưa build. Có công tắc ở thanh bên và cờ `-- --sample`, `-- --dry-run`.
  - `llm_status()` chỉ kiểm tra có biến `OPENAI_API_KEY` (sau khi đọc `.env`) và có thư viện `openai`, không bao giờ trả về giá trị khoá. Không có thì công tắc "Gọi LLM" bị khoá và app chỉ hiện ngữ cảnh.
  - `ask()` không ném lỗi ra giao diện: lỗi truy xuất hoặc lỗi LLM được ghi vào `AppResult.error`; lỗi LLM vẫn giữ danh sách điều luật đã tìm, thông báo lỗi đi qua `redact()` để không lộ khoá.
  - Khi gọi LLM, `answer()` được gọi hai lần (lần dry-run để có ngữ cảnh trước, lần thật để có câu trả lời) nhưng retriever được bọc để lần hai dùng lại kết quả tìm kiếm, không tìm lại.
  - Retriever được giữ bằng `st.cache_resource` theo chế độ, vì nạp `chunks.parquet` và `bm25.pkl` mất vài giây.
- Vấn đề gặp phải và cách xử lý:
  - Máy cloud phiên này mới, chưa cài thư viện nào của project (thiếu `streamlit`, `pyarrow`, `underthesea`, `rank_bm25`, `openai`, ...). Không tự cài vì cài theo `requirements.txt` cần Kiệt đồng ý, nên chưa chạy thử `streamlit run` và 4 test cần `underthesea`/`pyarrow` bị bỏ qua. Test logic không cần streamlit nên vẫn chạy được. Ghi thành bước 1 trong `handoff.md`.
- Commit liên quan:
  - `2954bf3` – Thêm giao diện Streamlit app.py, tách logic vào src/ui/logic.py kèm test.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 07:45 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Kiệt đồng ý cài thư viện: cài `requirements.txt` lên máy cloud, trừ `sentence-transformers` và `faiss-cpu`. `python -m pytest tests` pass 36/36 (4 test trước bị bỏ qua nay chạy được).
  - Chạy thử `app.py` trên dữ liệu mẫu: `streamlit run app.py --server.headless true -- --sample` trả trang 200 và health `ok`; dùng `streamlit.testing` gửi câu hỏi qua form: ra 5 điều Bộ luật Lao động, không lỗi; nút câu hỏi mẫu điền đúng vào ô hỏi.
  - Build lại dữ liệu thật (`src.data.build` + `src.retrieval.build_bm25`, tổng khoảng 3 phút) rồi chạy thử app không có `--sample`: câu "Người lao động nghỉ việc không báo trước có được trả lương không?" ra đúng 5 điều như lần dry-run bằng CLI (Điều 168, 115, 35, 99, 100 Bộ luật Lao động). Một lượt hỏi kể cả nạp kho luật mất khoảng 4 giây.
- Quyết định kỹ thuật và lý do:
  - Không cần sửa code app sau khi chạy thử, nên phiên này chỉ cập nhật `handoff.md` và `nhat-ki.md`.
  - Bước 1 cũ (chạy thử giao diện) đã xong; bước tiếp theo quay về chấm câu trả lời bằng LLM thật khi có `.env`.
- Vấn đề gặp phải và cách xử lý:
  - Build lại dữ liệu lại đổi thứ tự hai dòng cùng số câu trong `reports/data_stats.md` như lần trước; không có thay đổi thật nên giữ file cũ.
  - Câu "Mức phạt khi vượt đèn đỏ đối với xe máy là bao nhiêu?" BM25 lấy cả hai điều Bộ luật Hình sự về vượt quá giới hạn phòng vệ (trùng chữ "vượt"); mức phạt cụ thể nằm ở nghị định, không có trong kho luật. Đây là giới hạn của BM25 và của kho, không phải lỗi app.
- Commit liên quan:
  - Commit cập nhật `handoff.md` và `nhat-ki.md` này (không có thay đổi code).

## [17/12/2026 07:55 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Kiệt chọn làm tiếp phần chọn phương pháp truy xuất trên app. Thêm ô chọn bm25/dense/hybrid/hybrid_rerank ở thanh bên `app.py`, cờ `-- --method`, và dòng "Phương pháp truy xuất" dưới danh sách điều luật.
  - `src/ui/logic.py`: thêm `method_options()` (phương pháp nào dùng được và vì sao) và `resolve_method()` (phương pháp chưa dùng được thì quay về BM25 kèm ghi chú). Thêm 5 test, `python -m pytest tests` pass 41/41.
  - Chạy thử bằng `streamlit.testing` trên dữ liệu thật và dữ liệu mẫu: chọn "Hybrid + rerank" thì app báo chưa dùng được, nêu lý do và vẫn trả 5 điều luật bằng BM25, không lỗi.
- Quyết định kỹ thuật và lý do:
  - Vẫn liệt kê cả bốn phương pháp (ghi "(chưa dùng được)") thay vì ẩn, để người dùng biết app hỗ trợ và biết thiếu gì; Streamlit không khoá được từng lựa chọn trong selectbox nên khoá bằng cách quay về BM25.
  - Điều kiện dùng được dense/hybrid/rerank: dữ liệu thật, có thư viện `sentence_transformers` và `faiss`, có `indexes/faiss.index`. Model rerank và bge-m3 tải lần đầu khi dùng nên không kiểm tra trước; nếu tải lỗi thì `ask()` trả lỗi "Lỗi khi tìm điều luật" lên giao diện thay vì làm sập app.
  - Dữ liệu mẫu chỉ có BM25 vì `sample_retriever()` dựng BM25 trong bộ nhớ, không có FAISS.
  - Mặc định lấy `generation.method` trong `config.yaml`, nên đổi config sau khi có số liệu Colab là app đổi theo.
- Vấn đề gặp phải và cách xử lý:
  - Không có.
- Commit liên quan:
  - `bc04173` – app.py: thêm chọn phương pháp truy xuất, dense/hybrid/rerank báo chưa dùng được và quay về BM25 khi thiếu index hoặc thư viện.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 08:00 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Kiệt đồng ý chấm câu trả lời bằng LLM thật. Trên máy Kiệt, dùng bản clone có sẵn ở `C:\CNPM\AI-PhapLuat` (đang ở commit đầu `4a36ad0`), `git pull` lên `07b0588`.
  - `.env` có sẵn trong bản clone đó, cùng `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` với `.env` của ViSign (so từng biến, không in giá trị); `.gitignore` chặn `.env`.
  - Cài `requirements.txt` vào `.venv` (trừ `sentence-transformers`, `faiss-cpu`) và `pytest`; `python -m src.data.build` (305 văn bản dùng được, 71.276 chunk, 19.880 điều, 1.633 câu test, trùng `reports/data_stats.md`), `python -m src.retrieval.build_bm25` (124 giây, 35,9 MB).
  - `python scripts/test_api.py`: cả 4 lượt lỗi, nên dừng, không chạy `python -m src.eval.answer_eval`.
- Quyết định kỹ thuật và lý do:
  - Không tìm cách vượt chặn (ví dụ giả làm client chính thức): endpoint chủ ý giới hạn loại client được dùng, việc này cần Kiệt hỏi nhà cung cấp hoặc đổi endpoint.
  - Giữ `reports/answer_eval.md` bản dry-run (1.633 câu, BM25: 37,1% câu có ít nhất 1 điều gold trong ngữ cảnh, 28,4% điều gold nằm trong ngữ cảnh), vì chưa có số thật để thay.
- Vấn đề gặp phải và cách xử lý:
  - Chế độ `responses`: `403 PermissionDeniedError`. Endpoint trung gian báo (tiếng Trung) chỉ cho phiên bản mới nhất của client lập trình tương tác chính thức gọi model OpenAI.
  - Chế độ `chat`: `400 BadRequestError`. Endpoint đã tắt `/v1/chat/completions`, chỉ nhận `/v1/responses`.
  - `logs/usage.csv` ghi 4 lượt lỗi, không có token và chi phí. `config.yaml` không đổi.
  - Hai biến `OPENAI_ACTOR_AUTHORIZATION`, `OPENAI_TRANSPORT` trong `.env` không được code dùng; chưa rõ nhà cung cấp muốn dùng chúng thế nào, nên không thử.
- Commit liên quan:
  - Commit cập nhật `handoff.md` và `nhat-ki.md` này (không có thay đổi code).

## [17/12/2026 08:25 (UTC+7)] - Kiệt (Claude làm hộ) - main
- Việc đã làm:
  - Kiệt nhắn "Viết notebook đi": viết notebook Colab chấm câu trả lời bằng model mở thay cho endpoint LLM đang từ chối lượt gọi.
  - Thêm provider `hf_local` (`src/llm/providers.py`): nạp model bằng transformers một lần, có GPU thì lượng tử hoá 4-bit NF4 (bitsandbytes, tính fp16), sinh greedy; `json_mode` thêm một câu nhắc chỉ trả JSON vào system prompt. Chọn bằng biến môi trường `LLM_PROVIDER=hf_local` (`src/llm/client.py`) hoặc `--provider hf_local`, đổi model bằng `HF_LOCAL_MODEL`.
  - `answer_eval`: `--progress FILE` ghi từng câu ra JSONL ngay khi xong; chạy lại với cùng file thì lấy lại câu đã xong, chạy lại câu bị lỗi hoặc judge lỗi. Thêm `--out-dir`, báo cáo ghi LLM đã dùng.
  - `notebooks/colab_llm_eval.ipynb`: Run all trên T4; lưu tiến độ, cache lượt gọi LLM, dữ liệu + BM25 đã build lên Drive (`MyDrive/AI-PhapLuat-llm-eval/`) để chạy tiếp khi mất kết nối; cuối notebook xuất CSV từng câu và zip kết quả tự tải về.
  - Kiểm tra trên CPU máy cloud: notebook hợp lệ (nbformat), mọi ô code parse được; chạy `Qwen/Qwen2.5-0.5B-Instruct` thật qua `hf_local` trên DỮ LIỆU MẪU: lượt 1 chấm 2 câu (khoảng 16 giây mỗi câu trên CPU), lượt 2 với 3 câu bỏ qua 2 câu đã có và chỉ chạy câu 3.
- Quyết định kỹ thuật và lý do:
  - Chạy model trong tiến trình bằng transformers thay vì cài Ollama hay vLLM trên Colab: ít thứ phải cài, test được bằng model giả, và notebook gọi `answer_eval.main()` trong cùng tiến trình nên model chỉ nạp một lần kể cả khi chạy lại ô chấm.
  - Qwen2.5-7B-Instruct bản gốc, lượng tử hoá lúc nạp (không dùng bản lượng tử hoá sẵn của bên thứ ba): khoảng 5,5–6 GB VRAM, vừa T4 15 GB; tải 15 GB lần đầu. T4 không chạy bf16 tốt nên tính bằng fp16.
  - Cùng một model vừa trả lời vừa làm judge vì T4 không đủ chỗ cho hai model 7B; báo cáo gắn nhãn THAM KHẢO và ghi rõ judge tự chấm nên dễ chấm lỏng. Notebook ghi vào `reports/local_llm/<model>/` để không đè `reports/answer_eval.md`.
  - Prompt dài quá `max_input_tokens` (12.000) thì báo lỗi câu đó thay vì cắt ngữ cảnh, để không âm thầm đổi cái đang được chấm.
- Vấn đề gặp phải và cách xử lý:
  - Khi viết test chạy tiếp: dòng tiến độ ghi dở (mất kết nối) không có xuống dòng nên dòng ghi sau dính vào và mất. Sửa: trước khi ghi, nếu file không kết thúc bằng xuống dòng thì thêm xuống dòng.
  - Đáp án tham chiếu thiếu (NaN sau khi ghép `qa.parquet`) từng được đưa vào input judge thành chữ "nan"; nay bỏ qua.
  - Máy cloud phiên này mới, chưa cài `requirements.txt`; không tự cài vì cần Kiệt đồng ý lại. Cài riêng `torch`, `transformers`, `accelerate` (không có trong `requirements.txt`) để chạy thử model nhỏ trên CPU. Test: 44 pass, 6 bỏ qua; các test `hf_local` pass khi chạy với module giả thay `httpx`/`openai`/`dotenv` (không commit).
  - Chưa chạy được phần GPU nên thời gian 50–70 phút cho 50 câu là ước tính.
- Commit liên quan:
  - `a470a5c` – Chấm câu trả lời bằng model mở trên Colab: provider hf_local, notebook colab_llm_eval, chạy tiếp khi mất kết nối.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 10:45 (UTC+7)] - Kiệt (Claude làm hộ, máy cloud) - main
- Việc đã làm:
  - Kiệt không có GPU và đồng ý build dense trên CPU máy cloud. Cài `sentence-transformers`, `faiss-cpu` (torch bản PyPI, `download.pytorch.org` bị chặn nên không lấy được bản CPU riêng).
  - Đo tốc độ bge-m3 trên 4 nhân: fp32 4,3 chunk/s (≈ 4,5 giờ cho 71.276 chunk); bf16 20 chunk/s (CPU có AMX-BF16), cosine với fp32 ≥ 0,998 trên 192 chunk mẫu. Chọn bf16.
  - `build_dense` lưu từng phần 4.096 chunk vào `indexes/dense_parts/` và chạy tiếp khi bị ngắt; thêm `tests/test_build_dense.py`. Embed toàn bộ mất 48 phút, ra `faiss.index` 292 MB (không commit).
  - `retrieval_eval` trên 1.633 câu test: dense Recall@5 0.336, hybrid 0.342 (BM25 0.284); MRR@10 0.321 và 0.333 (BM25 0.267). Mỗi câu 23–27 ms sau khi nạp model.
  - Hybrid + rerank: khoảng 4 giây/câu trên CPU (rerank 50 cặp mỗi câu). Lượt chạy bị máy dừng ở câu 1.015/1.633 sau 2 giờ (giới hạn một lệnh chạy nền); `retrieval_eval` chỉ ghi kết quả khi xong cả phương pháp nên không còn gì. Không chạy lại, chờ Kiệt chọn cách (xem `handoff.md`).
  - App: thêm `generation.app_method: hybrid` và `default_method()`; chạy thử app trên dữ liệu thật: mặc định hybrid, câu đầu 14 giây (nạp bge-m3), không lỗi.
- Quyết định kỹ thuật và lý do:
  - Giữ `generation.method: bm25` dù hybrid tốt hơn: `answer()`, `answer_eval` và `notebooks/colab_llm_eval.ipynb` dùng giá trị này, mà notebook và máy Kiệt chưa có `faiss.index`, đổi sang hybrid sẽ làm chúng lỗi. App thì tự kiểm tra có index mới dùng hybrid.
  - bf16 thay fp32 trên CPU: nhanh gần 5 lần, sai khác vector rất nhỏ; trên GPU vẫn fp16 như cũ.
  - Phần embed ghi vào file tạm rồi mới đổi tên để không có phần hỏng khi bị ngắt; `meta.json` ghi model, kiểu số, số chunk để không ghép nhầm phần của cấu hình khác.
- Vấn đề gặp phải và cách xử lý:
  - Lượt rerank bị dừng giữa chừng như trên. Số dense/hybrid đã đẩy lên trước đó (`67a308b`) nên không mất.
  - Có phiên khác đẩy lên `main` cùng lúc (`a470a5c`, `c98f513`); gộp bằng merge không conflict (`f94a545`).
- Commit liên quan:
  - `150587c` – Dense trên CPU: chạy bf16, build_dense lưu từng phần để chạy tiếp khi gián đoạn, kèm test.
  - `67a308b` – Đánh giá retrieval dense và hybrid trên CPU máy cloud.
  - `97e37b7` – app.py mặc định dùng hybrid khi máy có faiss.index.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [17/12/2026 15:15 (UTC+7)] - Kiệt (Claude làm hộ, máy cloud) - main

- Mục tiêu: đo hybrid + rerank trên 1.633 câu test bằng CPU máy cloud (Kiệt chọn chạy lại trên cloud), dù một lệnh chạy nền chỉ được tối đa 2 giờ.
- Việc đã làm:
  - `retrieval_eval` lưu xếp hạng theo từng nhóm câu (`--batch`, mặc định 50) vào `reports/runs/_progress/<method>.jsonl`; chạy lại cùng lệnh thì bỏ qua câu đã xong; `--max-minutes` dừng gọn và thoát mã 3. Thời gian/câu cộng dồn qua các lượt. Thêm 5 test (`tests/test_retrieval_eval_progress.py`).
  - Chạy rerank hai lượt (110 phút dừng ở 950 câu, lượt hai xong 683 câu còn lại).
  - Kết quả hybrid + rerank: Recall@1 0.174, Recall@5 0.356, Recall@10 0.444, MRR@10 0.343, Hit@1 0.254, Hit@5 0.457, Hit@10 0.544; khoảng 8,1 giây/câu trên CPU (bf16, rerank top-50).
  - So với hybrid (Recall@5 0.342, MRR@10 0.333, Hit@10 0.538, 23 ms/câu): hơn khoảng 1–2 điểm.
- Quyết định kỹ thuật và lý do:
  - Giữ `generation.app_method: hybrid`: rerank chỉ hơn chút mà mỗi câu hỏi trên app chậm thêm vài giây trên CPU. Rerank vẫn chọn được ở thanh bên; nên làm mặc định khi chạy trên GPU.
  - File tiến độ gắn với dấu vân tay (phương pháp, danh sách câu, cấu hình retrieval) để không ghép nhầm kết quả của cấu hình khác; dòng ghi dở khi bị ngắt thì bỏ qua.
- Vấn đề gặp phải và cách xử lý:
  - Tốc độ rerank dao động 6–9 câu/phút (máy dùng chung), nên cần hai lượt thay vì ước tính 3,5 giờ liền.
  - Thử nhanh BM25 30 câu để kiểm tra lệnh đã ghi đè số BM25 trong báo cáo; đã khôi phục bằng `git checkout` trước khi commit.
- Commit liên quan:
  - `8d85ab0` – retrieval_eval lưu tiến độ, chạy tiếp được, `--max-minutes`.
  - Commit số liệu hybrid + rerank và cập nhật `handoff.md`, `nhat-ki.md` ngay sau đó.

## [17/12/2026 21:05 (UTC+7)] - Kiệt (Claude làm hộ, máy Kiệt) - main

- Việc đã làm:
  - Viết `README.md`: chạy thử với dữ liệu mẫu, build dữ liệu thật, cấu hình LLM, hai notebook Colab, kết quả truy xuất, giới hạn của kho luật.
  - Kiểm tra trên máy Kiệt: `streamlit run app.py -- --sample` khởi động không lỗi; `answer --dry-run` trả đúng Điều 113 Bộ luật Lao động. Chưa chạy lại từ đầu trên máy mới, chưa chạy hai notebook.
- Commit liên quan:
  - Commit thêm `README.md`, cập nhật `handoff.md` và `nhat-ki.md`.

## [18/12/2026 01:10 (UTC+7)] - Kiệt (Claude làm hộ, lượt chạy đêm tự động, máy cloud) - main

- Mục tiêu: bước 3 của `handoff.md`, đưa dense/hybrid vào `notebooks/colab_llm_eval.ipynb` (không cần khoá LLM).
- Việc đã làm:
  - Notebook mặc định `METHOD = "hybrid"`. Ô cài thư viện giữ `sentence-transformers`, `faiss-cpu` khi `METHOD` khác `bm25`.
  - Ô mới "7. Dense index": lấy lại `faiss.index` từ Drive nếu dấu vân tay trùng, không thì chạy `python -m src.retrieval.build_dense --keep-parts` với `indexes/dense_parts` trỏ (symlink) lên Drive để mất kết nối thì chạy tiếp, xong thì lưu `faiss.index` lên Drive và xoá các phần.
  - `src/retrieval/index_cache.py`: dấu vân tay gồm model, `max_seq_length`, cột văn bản, số chunk và SHA-256 nội dung chunk; lưu file trước, ghi dấu vân tay sau cùng.
  - Thư mục kết quả đổi thành `reports/local_llm/<model>_<METHOD>/` để chạy bm25 và hybrid không ghi đè nhau. Ô thử câu hỏi giải phóng retriever (bge-m3 trên GPU) trước khi chấm.
  - Thêm 8 test (`tests/test_index_cache.py`, `tests/test_notebooks.py`). README mục Colab cập nhật.
- Quyết định kỹ thuật và lý do:
  - Lấy lại `faiss.index` theo nội dung chunk thay vì theo commit (như dữ liệu/BM25): commit mới mà dữ liệu không đổi thì khỏi embed lại 15–30 phút; chunk đổi một chữ thì build lại, không dùng nhầm index cũ.
  - Build dense chạy ở tiến trình con trước khi nạp Qwen, nên VRAM của lúc embed được trả lại hết. Khi chấm, bge-m3 (khoảng 1 GB fp16) và Qwen 7B 4-bit (khoảng 5,5–6 GB) cùng nằm trên T4 15 GB.
  - Ô dense lỗi thì không tự quay về BM25: báo lỗi và hướng dẫn đổi `METHOD = "bm25"`, để số chấm luôn đúng phương pháp ghi trên thư mục.
  - Chưa đổi `generation.method` sang hybrid (xem bước 3 trong `handoff.md`).
- Vấn đề gặp phải và cách xử lý:
  - Không có GPU nên chưa chạy notebook. Đã chạy thử ô dense bằng một script ngoài repo với `build_dense` giả: build mới, máy mới lấy lại từ "Drive", chunk đổi thì build lại, `METHOD = "bm25"` thì bỏ qua; `sh_live` in đúng và báo lỗi khi lệnh hỏng.
  - Máy cloud mới chưa cài `requirements.txt`, lượt chạy tự động không cài: 58 pass, 6 bỏ qua. Trên máy đủ thư viện cần thấy 70/70.
- Commit liên quan:
  - `70ef756` – Notebook colab_llm_eval chấm với hybrid, `index_cache`, test.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.

## [19/12/2026 01:10 (UTC+7)] - Kiệt (Claude làm hộ, lượt chạy đêm tự động, máy cloud) - main

- Mục tiêu: phần còn lại của bước 3 trong `handoff.md`: đổi `generation.method` sang `hybrid` mà máy chưa có `faiss.index` vẫn chạy được (không cần khoá LLM, không gọi LLM).
- Việc đã làm:
  - `src/retrieval/availability.py` (mới): `dense_unavailable_reason` (thiếu `sentence-transformers`, `faiss-cpu`, `indexes/faiss.index`) và `resolve_default_method` (quay về `bm25` kèm cảnh báo). `src/ui/logic.py` dùng lại hàm này thay cho bản riêng.
  - `answer()`: không truyền `method` thì chọn qua `resolve_default_method`, cảnh báo `RuntimeWarning` và ghi lý do vào `method_note`; CLI in "CẢNH BÁO" ra stderr. `method` truyền rõ thì giữ nguyên.
  - `answer_eval`: `choose_method` chọn một lần trước khi nạp dữ liệu. Không có `--method` thì quay về BM25 kèm cảnh báo, báo cáo có dòng "Lưu ý phương pháp" và ghi phương pháp thật. `--method` dense/hybrid/hybrid_rerank mà chưa dùng được (hoặc dùng `--sample`) thì dừng ngay với mã 2.
  - Retriever của DỮ LIỆU MẪU có `bm25_only = True`, nên dữ liệu mẫu luôn dùng BM25 kể cả khi máy có `faiss.index` thật.
  - `config.yaml`: `generation.method: hybrid`. README thêm một đoạn về phương pháp mặc định.
  - Thêm 10 test (`tests/test_method_fallback.py`); hai test sinh câu trả lời cũ truyền rõ `bm25`.
- Quyết định kỹ thuật và lý do:
  - Chỉ quay về BM25 khi dùng phương pháp mặc định. Khi người chạy gõ rõ `--method hybrid` thì báo lỗi, để số chấm không bao giờ mang nhãn hybrid mà thực ra là BM25 (giống lý do notebook không tự quay về BM25).
  - Dừng sớm thay vì để cả 50 câu cùng lỗi trong vòng lặp.
- Vấn đề gặp phải và cách xử lý:
  - Máy cloud mới chưa cài `requirements.txt`, lượt chạy tự động không cài: 67 pass, 7 bỏ qua (thêm `test_main_sample_records_real_method` cần `underthesea`, `rank_bm25`), 0 lỗi, kể cả với `-W error::RuntimeWarning`. Phần ghi báo cáo đã có test riêng không cần thư viện. Trên máy đủ thư viện cần thấy 80/80 (chưa chạy).
- Commit liên quan:
  - `969a6de` – `generation.method` mặc định hybrid, quay về BM25 kèm cảnh báo, test.
  - Commit cập nhật `handoff.md` và `nhat-ki.md` ngay sau đó.
