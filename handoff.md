# handoff.md: bàn giao giữa các phiên làm việc

> Người hoặc AI mở session sau: đọc file này trước để biết đang làm gì, làm đến đâu, và bước tiếp theo là gì.
> Lịch sử và lý do các quyết định nằm trong `nhat-ki.md`. File này chỉ giữ trạng thái hiện tại.

## Trạng thái hiện tại

- **Nhánh đang làm:** `main`. Từ 16/12/2026 Kiệt yêu cầu làm và push thẳng lên `main` (không qua nhánh `kiet` nữa). Nhánh của Khoa (`khoa`) chưa có trên remote.
- **Commit code mới nhất trên `main`:** `bc04173` (17/12/2026) – "app.py: thêm chọn phương pháp truy xuất...". Các commit sau đó chỉ cập nhật `handoff.md` và `nhat-ki.md`.
- **Tiến độ theo giai đoạn:**
  - Giai đoạn 1 (dữ liệu): XONG. Kho luật `undertheseanlp/UTS_VLC` split 2026, 305 văn bản dùng được, 19.880 điều, 71.276 chunk. Xem `reports/data_stats.md`.
  - Giai đoạn 2–3 (retrieval): BM25 đã đánh giá trên máy local (1.633 câu test: Recall@5 = 0.284, Recall@10 = 0.360, MRR@10 = 0.267). Dense (bge-m3 + FAISS), hybrid (RRF) và rerank đã có code nhưng CHƯA có số liệu, cần chạy `notebooks/colab_embed.ipynb` trên GPU Colab.
  - Sinh câu trả lời: ĐÃ CÓ CODE (`src/generation/answer.py`, `src/generation/citation_check.py`). ĐÃ chạy `--dry-run` trên dữ liệu thật (ngữ cảnh đúng Bộ luật Lao động cho câu hỏi mẫu). CHƯA gọi được LLM thật: máy Kiệt đã có `.env` (cùng endpoint với ViSign) nhưng endpoint từ chối mọi lượt gọi (xem dưới). Tên văn bản thật đã kiểm tra: 305/305 văn bản khớp trích dẫn theo 4 cách ghi (tên, tên + năm, tên + số hiệu, chữ thường).
  - Đánh giá câu trả lời: ĐÃ chạy dry-run trên TẬP TEST THẬT (`reports/answer_eval.md`, 1.633 câu, BM25): 37,1% câu có ít nhất 1 điều gold trong ngữ cảnh, 28,4% điều gold nằm trong ngữ cảnh, trùng Hit@5 = 0.371 và Recall@5 = 0.284 trong `reports/retrieval.md`. Phần chấm câu trả lời và LLM-judge CHƯA có số vì chưa có khoá LLM. Kết quả mẫu vẫn ở `reports/sample/`.
  - Test: `python -m pytest tests` pass 41/41 (máy cloud đã cài `requirements.txt`, trừ `sentence-transformers` và `faiss-cpu`, Kiệt đồng ý ngày 17/12/2026).
  - Giao diện: XONG ở chế độ ngữ cảnh. `app.py` (Streamlit) + logic `src/ui/logic.py` có test. Tự chọn dữ liệu thật khi đã build `data/processed/chunks.parquet` và `indexes/bm25.pkl`, chưa có thì dùng DỮ LIỆU MẪU; chưa có khoá LLM thì chỉ hiện ngữ cảnh như `--dry-run`. Đã chạy thử trên máy cloud: `streamlit run app.py --server.headless true` mở được (health `ok`), hỏi trên cả dữ liệu mẫu và dữ liệu thật ra 5 điều luật, không lỗi; nút câu hỏi mẫu điền đúng câu hỏi. Thanh bên có ô chọn phương pháp truy xuất (bm25/dense/hybrid/hybrid_rerank): hiện chỉ BM25 dùng được, ba phương pháp còn lại ghi "(chưa dùng được)" kèm lý do (chưa cài `sentence-transformers`, `faiss-cpu`, chưa có `indexes/faiss.index`; dữ liệu mẫu chỉ có BM25) và app quay về BM25. CHƯA thử phần gọi LLM thật (chưa có `.env`).
- **Máy Kiệt (17/12/2026 08:00):** repo ở `C:\CNPM\AI-PhapLuat`, `.venv` Python 3.12.10 đã cài `requirements.txt` (trừ `sentence-transformers`, `faiss-cpu`), đã build `data/processed/` và `indexes/bm25.pkl` (số liệu trùng `reports/data_stats.md`). `python scripts/test_api.py` THẤT BẠI cả 4 lượt, không tốn token: chế độ `responses` bị `403` (endpoint trung gian báo chỉ cho phiên bản mới nhất của client lập trình chính thức gọi model OpenAI), chế độ `chat` bị `400` (endpoint đã tắt `/v1/chat/completions`, chỉ nhận `/v1/responses`). `config.yaml` giữ `api_mode: responses`. Chưa chạy `answer_eval` bằng LLM thật.
- **Máy cloud:** từ 17/12/2026 đã tải được dữ liệu từ Hugging Face (Kiệt đã mở các tên miền huggingface.co, hf.co và các tên miền tải file của HF trong cài đặt mạng). Mỗi phiên mới trên máy cloud vẫn phải chạy lại `python -m src.data.build` (khoảng 1–2 phút) và `python -m src.retrieval.build_bm25` (khoảng 1 phút) vì `data/processed/` và `indexes/` không commit. Chưa có `.env` nên chưa gọi được LLM.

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
| `src/eval/answer_eval.py` | Đánh giá câu trả lời: ngữ cảnh, trích dẫn, LLM-judge; `--dry-run`, `--no-judge`, `--sample` (DỮ LIỆU MẪU); ghi `reports/answer_eval.md` |
| `src/eval/compare_runs.py` | So sánh hai lần chạy trước/sau, ghi `reports/retrieval_before_after.md` |
| `src/llm/client.py` | `call_llm(prompt_file, user_input, effort, json_mode)`: gọi LLM có cache, retry, ghi log chi phí |
| `src/llm/providers.py` | Nhà cung cấp LLM: OpenAI-compatible (responses/chat) và Ollama |
| `src/generation/answer.py` | Sinh câu trả lời: ngữ cảnh cấp điều, gọi LLM, CLI `python -m src.generation.answer "câu hỏi" [--dry-run]` |
| `src/generation/citation_check.py` | Tách trích dẫn `[Điều X, Khoản Y, Tên văn bản]` và báo trích dẫn không khớp ngữ cảnh |
| `app.py` | Giao diện Streamlit: `streamlit run app.py` (thêm `-- --sample` để luôn dùng dữ liệu mẫu, `-- --dry-run` để không gọi LLM, `-- --method hybrid` để chọn sẵn phương pháp truy xuất) |
| `src/ui/logic.py` | Logic của giao diện: chọn dữ liệu thật/mẫu (`detect_mode`), phương pháp truy xuất dùng được (`method_options`, `resolve_method` quay về BM25 khi thiếu index/thư viện), kiểm tra có khoá LLM (`llm_status`, không đọc ra khoá), `load_retriever`, `ask` (lỗi trả về trong kết quả, không ném ra), `article_label`, `citation_warnings` |
| `tests/test_ui_logic.py` | Test logic giao diện trên dữ liệu mẫu, LLM giả, không cần streamlit |
| `tests/test_answer_eval.py` | Test đánh giá câu trả lời trên dữ liệu mẫu, LLM giả |
| `data/sample/answer_eval_sample.json` | DỮ LIỆU MẪU: 8 câu hỏi, 8 điều luật rút gọn (không phải văn bản chính thức), chỉ để chạy thử |
| `reports/sample/answer_eval.md` | Báo cáo của lượt chạy mẫu (không phải kết quả thật) |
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

- `handoff.md`, `nhat-ki.md`: ghi kết quả `scripts/test_api.py` trên máy Kiệt (endpoint từ chối). Không đổi code, không đổi `reports/answer_eval.md` (vẫn là bản dry-run).

## Bước tiếp theo

Làm theo thứ tự, trên `main`:

1. **Khi có endpoint LLM nhận lượt gọi từ chương trình thường** (endpoint hiện tại chỉ nhận client lập trình chính thức: cần Kiệt hỏi nhà cung cấp hoặc đổi sang khoá/endpoint khác, sửa `.env`, không commit): `python scripts/test_api.py`, rồi `python -m src.eval.answer_eval` (50 câu, gọi LLM + judge), commit `reports/answer_eval.md` (sẽ ghi đè bản dry-run hiện tại; giữ số dry-run trong `nhat-ki.md`). Sau đó hỏi thử trên `app.py` với công tắc "Gọi LLM" bật, kiểm tra câu trả lời và cảnh báo trích dẫn hiện đúng.
2. Khi có Colab (cần GPU): chạy `notebooks/colab_embed.ipynb`, đưa `reports/` và `indexes/faiss.index` về máy chạy app (cài thêm `sentence-transformers`, `faiss-cpu`; app tự mở khoá dense/hybrid/rerank khi có index), đưa `reports/` về repo, cập nhật `reports/retrieval.md` với 4 dòng bm25/dense/hybrid/hybrid_rerank và đổi `generation.method` sang phương pháp tốt nhất. BM25 chỉ đưa được điều đúng vào ngữ cảnh ở 37% câu, nên đây là chỗ cải thiện lớn nhất cho chất lượng câu trả lời (vd câu "mức phạt vượt đèn đỏ xe máy" BM25 lấy cả điều Bộ luật Hình sự không liên quan).
3. Làm được ngay nếu chưa có khoá LLM lẫn Colab: README ngắn hướng dẫn cài và chạy (dữ liệu, BM25, app, đánh giá).

## Đích đến của bước kế tiếp

- Có `reports/answer_eval.md` với số chấm câu trả lời thật (LLM + judge) trên 50 câu test, và `app.py` trả lời được bằng LLM thật; `python -m pytest tests` vẫn pass 41/41.

## Quy trình cuối mỗi session

1. Push code thẳng lên `main` (Kiệt yêu cầu ngày 16/12/2026), kiểm tra không có conflict. Không force-push, không động vào nhánh `khoa`.
2. Cập nhật `handoff.md` (ghi đè "Trạng thái hiện tại", "File đã chỉnh sửa trong session này", "Bước tiếp theo", "Đích đến của bước kế tiếp").
3. Thêm một mục mới vào cuối `nhat-ki.md`.
4. Khi người dùng nói "kết thúc session", làm bước 2 và 3 lần cuối rồi mới kết thúc.
