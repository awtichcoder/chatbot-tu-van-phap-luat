# handoff.md: bàn giao giữa các phiên làm việc

> Người hoặc AI mở session sau: đọc file này trước để biết đang làm gì, làm đến đâu, và bước tiếp theo là gì.
> Lịch sử và lý do các quyết định nằm trong `nhat-ki.md`. File này chỉ giữ trạng thái hiện tại.

## Trạng thái hiện tại

- **Nhánh đang làm:** `kiet` (tách từ `main`). Nhánh của Khoa (`khoa`) chưa có trên remote.
- **Commit mới nhất đã push trên `main`:** `4a36ad0` (16/12/2026) – "Khởi tạo chatbot tư vấn pháp luật RAG: dữ liệu, BM25, lớp LLM".
- **Commit của session này:** commit thêm `handoff.md` và `nhat-ki.md` trên nhánh `kiet` (xem mục mới nhất trong `nhat-ki.md`).
- **Tiến độ theo giai đoạn:**
  - Giai đoạn 1 (dữ liệu): XONG. Kho luật `undertheseanlp/UTS_VLC` split 2026, 305 văn bản dùng được, 19.880 điều, 71.276 chunk; đã bổ sung 7 văn bản bị lỗi, sửa 13 tiêu đề, loại 2 văn bản. Xem `reports/data_stats.md`.
  - Giai đoạn 2–3 (retrieval): BM25 đã đánh giá trên máy local (1.633 câu test: Recall@5 = 0.284, Recall@10 = 0.360, MRR@10 = 0.267). Code dense (bge-m3 + FAISS), hybrid (RRF) và rerank (bge-reranker-v2-m3) đã viết nhưng CHƯA có số liệu, vì cần chạy `notebooks/colab_embed.ipynb` trên GPU Colab.
  - Giai đoạn sinh câu trả lời: CHƯA làm. `src/generation/` và `src/augment/` mới chỉ có `__init__.py`. Prompt đã có sẵn trong `prompts/`.
  - Giao diện: CHƯA làm (đã khai báo `streamlit` trong `requirements.txt`).

## Danh sách file hiện tại

| Đường dẫn | Vai trò |
|---|---|
| `config.yaml` | Cấu hình chung: đường dẫn, nhà cung cấp LLM, nguồn dữ liệu, văn bản bổ sung/sửa tiêu đề/loại, tham số retrieval và eval |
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

- `handoff.md` (mới): tạo file bàn giao theo cấu trúc bắt buộc.
- `nhat-ki.md` (mới): tạo nhật ký kỹ thuật và mục đầu tiên.
- Không đổi code.

## Bước tiếp theo

Làm theo thứ tự, mỗi mục có thể bắt đầu ngay trên nhánh `kiet`:

1. **Viết `src/generation/answer.py`** (không cần GPU):
   - Hàm `build_context(rows: pd.DataFrame, max_articles: int = 5) -> str`: gộp các chunk từ `Retriever().search(question, method="bm25", k=30)` về cấp điều (theo `article_key`), lấy tối đa 5 điều, mỗi điều ghi `law_title (law_id) – Điều article_no. article_title` rồi `text` các khoản theo `clause_no`, bọc trong `<ngu_canh>...</ngu_canh>`.
   - Hàm `answer(question: str, method: str = "bm25") -> dict`: gọi `call_llm("answer.txt", question + context, effort="low")`, trả về `{"answer", "articles", "usage"}`.
   - CLI: `python -m src.generation.answer "câu hỏi" [--method bm25] [--dry-run]`. `--dry-run` chỉ in prompt và danh sách điều đã lấy, không gọi LLM (để chạy được khi chưa có API key).
2. **Viết `src/generation/citation_check.py`**: tách các trích dẫn `[Điều X, Khoản Y, Tên văn bản]` trong câu trả lời và kiểm tra từng cái có nằm trong các điều đã đưa vào ngữ cảnh không; trả về danh sách trích dẫn không khớp. Gọi hàm này cuối `answer()` và thêm trường `"invalid_citations"`.
3. **Thêm `tests/test_generation.py`** (pytest, không gọi LLM): test `build_context` với DataFrame giả 2 điều × 2 khoản, và test `citation_check` với một câu trả lời có 1 trích dẫn đúng, 1 trích dẫn sai.
4. Sau đó (cần GPU, làm khi có Colab): chạy `notebooks/colab_embed.ipynb`, đưa `indexes/embeddings.npy`, `indexes/faiss.index`, `reports/` về repo, cập nhật `reports/retrieval.md` với 4 dòng bm25/dense/hybrid/hybrid_rerank và chọn phương pháp mặc định cho `answer()`.

## Đích đến của bước kế tiếp

- File mới: `src/generation/answer.py`, `src/generation/citation_check.py`, `tests/test_generation.py`.
- `python -m src.generation.answer "Người lao động nghỉ việc không báo trước có được trả lương không?" --dry-run` chạy được và in ra prompt có `<ngu_canh>` chứa tối đa 5 điều luật (khi đã có `data/processed/chunks.parquet` và `indexes/bm25.pkl`).
- `python -m pytest tests/test_generation.py` pass toàn bộ.
- Khi có `.env` hợp lệ: chạy không có `--dry-run` trả về câu trả lời đúng định dạng của `prompts/answer.txt` và `invalid_citations` rỗng.

## Quy trình cuối mỗi session

1. Push code lên nhánh của mình (`kiet` hoặc `khoa`), kiểm tra không có conflict.
2. Cập nhật `handoff.md` (ghi đè "Trạng thái hiện tại", "File đã chỉnh sửa trong session này", "Bước tiếp theo", "Đích đến của bước kế tiếp").
3. Thêm một mục mới vào cuối `nhat-ki.md`.
4. Khi người dùng nói "kết thúc session", làm bước 2 và 3 lần cuối rồi mới kết thúc.
