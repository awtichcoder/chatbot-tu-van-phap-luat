# handoff.md: bàn giao giữa các phiên làm việc

> Người hoặc AI mở session sau: đọc file này trước để biết đang làm gì, làm đến đâu, và bước tiếp theo là gì.
> Lịch sử và lý do các quyết định nằm trong `nhat-ki.md`. File này chỉ giữ trạng thái hiện tại.

## Trạng thái hiện tại

- **Nhánh đang làm:** `main`. Từ 16/12/2026 Kiệt yêu cầu làm và push thẳng lên `main` (không qua nhánh `kiet` nữa). Nhánh của Khoa (`khoa`) chưa có trên remote.
- **Commit mới nhất đã push trên `main`:** `aa831a8` (17/12/2026) – "Thêm phần sinh câu trả lời có dry-run, kiểm tra trích dẫn và test", sau đó là commit cập nhật `handoff.md` và `nhat-ki.md`.
- **Tiến độ theo giai đoạn:**
  - Giai đoạn 1 (dữ liệu): XONG. Kho luật `undertheseanlp/UTS_VLC` split 2026, 305 văn bản dùng được, 19.880 điều, 71.276 chunk. Xem `reports/data_stats.md`.
  - Giai đoạn 2–3 (retrieval): BM25 đã đánh giá trên máy local (1.633 câu test: Recall@5 = 0.284, Recall@10 = 0.360, MRR@10 = 0.267). Dense (bge-m3 + FAISS), hybrid (RRF) và rerank đã có code nhưng CHƯA có số liệu, cần chạy `notebooks/colab_embed.ipynb` trên GPU Colab.
  - Giai đoạn sinh câu trả lời: ĐÃ CÓ CODE. `src/generation/answer.py` (ngữ cảnh cấp điều, gọi LLM, `--dry-run`) và `src/generation/citation_check.py` (bắt trích dẫn không khớp ngữ cảnh). `tests/test_generation.py` pass 12/12. CHƯA chạy thử với dữ liệu thật (máy chạy phiên này chưa build `chunks.parquet`/`bm25.pkl`) và CHƯA gọi LLM thật (chưa có `.env`).
  - Đánh giá câu trả lời (LLM-judge với `prompts/judge.txt`): CHƯA làm.
  - Giao diện: CHƯA làm (đã khai báo `streamlit` trong `requirements.txt`).

## Danh sách file hiện tại

| Đường dẫn | Vai trò |
|---|---|
| `config.yaml` | Cấu hình chung: đường dẫn, nhà cung cấp LLM, nguồn dữ liệu, văn bản bổ sung/sửa tiêu đề/loại, tham số retrieval, eval và generation |
| `requirements.txt` | Thư viện Python cần cài |
| `.env.example` | Mẫu biến môi trường cho LLM (`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`); file `.env` thật không commit |
| `src/config.py` | Đọc `config.yaml`, `load_config()`, `resolve_path()` |
| `src/data/load.py` | Tải kho luật và bộ hỏi–đáp từ Hugging Face |
| `src/data/chunking.py` | Tách văn bản luật thành Điều → Khoản, tạo cột `embed_text` |
| `src/data/citations.py` | Bóc trích dẫn điều luật trong câu trả lời gốc để làm nhãn gold |
| `src/data/validate.py` | Kiểm tra số hiệu/tiêu đề so với nội dung văn bản |
| `src/data/build.py` | Giai đoạn 1: chạy toàn bộ bước dữ liệu, ghi `data/processed/*.parquet` và `reports/data_stats.md` (`python -m src.data.build`) |
| `src/retrieval/tokenize.py` | Tách từ tiếng Việt bằng underthesea cho BM25 |
| `src/retrieval/bm25.py`, `build_bm25.py` | BM25 và lệnh build index `indexes/bm25.pkl` (`python -m src.retrieval.build_bm25`) |
| `src/retrieval/dense.py`, `build_dense.py` | Dense retrieval bge-m3 + FAISS, lệnh build `indexes/faiss.index` (cần GPU) |
| `src/retrieval/hybrid.py` | Gộp RRF và rerank bằng cross-encoder |
| `src/retrieval/rewrite.py` | Viết lại truy vấn bằng LLM (đang TẮT trong config) |
| `src/retrieval/pipeline.py` | Lớp `Retriever` dùng chung: `search_many()` cho bm25/dense/hybrid/hybrid_rerank, `search()` trả DataFrame chunk kèm điểm cho phần sinh câu trả lời |
| `src/eval/retrieval_eval.py` | Giai đoạn 3: đánh giá ở cấp điều luật, ghi `reports/retrieval.md` và `reports/runs/` (`python -m src.eval.retrieval_eval --methods bm25`) |
| `src/eval/compare_runs.py` | So sánh hai lần chạy trước/sau, ghi `reports/retrieval_before_after.md` |
| `src/llm/client.py` | `call_llm(prompt_file, user_input, effort, json_mode)`: gọi LLM có cache, retry, ghi log chi phí |
| `src/llm/providers.py` | Nhà cung cấp LLM: OpenAI-compatible (responses/chat) và Ollama |
| `src/generation/answer.py` | Sinh câu trả lời: ngữ cảnh cấp điều, gọi LLM, CLI `python -m src.generation.answer "câu hỏi" [--dry-run]` |
| `src/generation/citation_check.py` | Tách trích dẫn `[Điều X, Khoản Y, Tên văn bản]` và báo trích dẫn không khớp ngữ cảnh |
| `tests/test_generation.py` | Test phần sinh câu trả lời (`python -m pytest tests`), không gọi LLM |
| `scripts/test_api.py` | Kiểm tra kết nối LLM và tự đặt `api_mode` |
| `notebooks/colab_embed.ipynb` | Chạy dense, hybrid, rerank và đánh giá trên GPU Colab |
| `prompts/answer.txt` | Prompt trả lời có trích dẫn [Điều X, Khoản Y, Tên văn bản] |
| `prompts/rewrite_query.txt` | Prompt viết lại câu hỏi đời thường thành truy vấn pháp lý |
| `prompts/judge.txt` | Prompt LLM chấm câu trả lời (bám nguồn, trích dẫn đúng, đúng trọng tâm...) |
| `prompts/augment_questions.txt` | Prompt sinh thêm câu hỏi kiểu người dân cho mỗi điều luật |
| `prompts/compress_answer.txt` | Prompt nén câu trả lời gốc và rút trích dẫn |
| `reports/data_stats.md` | Thống kê dữ liệu Giai đoạn 1 |
| `reports/retrieval.md` | Kết quả đánh giá retrieval hiện tại (mới có BM25) |
| `reports/retrieval_before_after.md` | So sánh BM25 trước/sau khi sửa kho luật |
| `reports/runs/` | Xếp hạng từng câu hỏi (`*.parquet`) và `metrics.json` |
| `handoff.md` | File này: trạng thái hiện tại để bàn giao |
| `nhat-ki.md` | Nhật ký kỹ thuật, mỗi session thêm một mục ở cuối |

Thư mục `data/processed/`, `indexes/`, `logs/`, `data/cache/` bị `.gitignore` (chỉ giữ `.gitkeep`). Session mới cần chạy `python -m src.data.build` rồi `python -m src.retrieval.build_bm25` để có dữ liệu và index trên máy.

## File đã chỉnh sửa trong session này

- `src/generation/answer.py` (mới): `context_articles()`, `build_context()`, `format_context()`, `build_user_input()`, `answer()`, CLI `python -m src.generation.answer "câu hỏi" [--method] [--dry-run] [--json]`.
- `src/generation/citation_check.py` (mới): `extract_citations()`, `check_citations()`.
- `tests/__init__.py`, `tests/test_generation.py` (mới): 12 test, không gọi LLM, không cần dữ liệu đã build.
- `config.yaml`: thêm mục `generation` (method, k_chunks, max_articles, max_chars_per_article, expand_articles, prompt_file, effort).
- `handoff.md`, `nhat-ki.md`: cập nhật cuối session.

## Bước tiếp theo

Làm theo thứ tự, trên `main`:

1. **Chạy thử với dữ liệu thật** (máy có đủ thư viện trong `requirements.txt`): `python -m src.data.build`, `python -m src.retrieval.build_bm25`, rồi `python -m src.generation.answer "Người lao động nghỉ việc không báo trước có được trả lương không?" --dry-run`. Xem 5 điều lấy ra có hợp lý không; nếu prompt quá dài thì giảm `generation.max_chars_per_article` hoặc tắt `expand_articles`. Kiểm tra `law_title` thật có khớp được với cách LLM ghi tên văn bản không (hàm `_law_matches` trong `citation_check.py`).
2. **Viết `src/eval/answer_eval.py`** (không cần GPU): lấy N câu (mặc định 50) trong tập test, chạy `answer()`, ghi tỉ lệ câu có `invalid_citations` rỗng, tỉ lệ câu trích được ít nhất một điều gold, và điểm LLM-judge theo `prompts/judge.txt` (`json_mode=True`) vào `reports/answer_eval.md`. Có `--dry-run` chỉ tính phần retrieval/ngữ cảnh, không gọi LLM. Thêm test cho phần tính điểm (không gọi LLM).
3. **Giao diện `app.py` bằng Streamlit**: ô nhập câu hỏi, hiện câu trả lời, danh sách điều luật trong ngữ cảnh, và cảnh báo nếu có trích dẫn không khớp.
4. Khi có Colab (cần GPU): chạy `notebooks/colab_embed.ipynb`, đưa `reports/` về repo, cập nhật `reports/retrieval.md` với 4 dòng bm25/dense/hybrid/hybrid_rerank và đổi `generation.method` sang phương pháp tốt nhất.

## Đích đến của bước kế tiếp

- Lệnh `--dry-run` ở bước 1 chạy được trên dữ liệu thật và in `<ngu_canh>` có tối đa 5 điều luật.
- File mới `src/eval/answer_eval.py` và test của nó; `python -m pytest tests` pass toàn bộ.
- Khi có `.env` hợp lệ: `reports/answer_eval.md` có số liệu cho 50 câu test.

## Quy trình cuối mỗi session

1. Push code thẳng lên `main` (Kiệt yêu cầu ngày 16/12/2026), kiểm tra không có conflict. Không force-push, không động vào nhánh `khoa`.
2. Cập nhật `handoff.md` (ghi đè "Trạng thái hiện tại", "File đã chỉnh sửa trong session này", "Bước tiếp theo", "Đích đến của bước kế tiếp").
3. Thêm một mục mới vào cuối `nhat-ki.md`.
4. Khi người dùng nói "kết thúc session", làm bước 2 và 3 lần cuối rồi mới kết thúc.
