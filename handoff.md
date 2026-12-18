# handoff.md: bàn giao giữa các phiên làm việc

> Người hoặc AI mở session sau: đọc file này trước để biết đang làm gì, làm đến đâu, và bước tiếp theo là gì.
> Lịch sử và lý do các quyết định nằm trong `nhat-ki.md`. File này chỉ giữ trạng thái hiện tại.

## Trạng thái hiện tại

- **Nhánh đang làm:** `main`. Từ 16/12/2026 Kiệt yêu cầu làm và push thẳng lên `main` (không qua nhánh `kiet` nữa). Nhánh của Khoa (`khoa`) chưa có trên remote.
- **Commit code mới nhất trên `main`:** `969a6de` (19/12/2026 rạng sáng) – `generation.method` mặc định `hybrid`, tự quay về BM25 kèm cảnh báo khi máy thiếu `faiss.index` hoặc thư viện dense. Trước đó: `70ef756` (notebook `colab_llm_eval.ipynb` chấm với hybrid, 18/12), `9f4e3ba` (README, 17/12 tối), `8d85ab0` (retrieval_eval chạy tiếp được). Commit sau `969a6de` chỉ cập nhật `handoff.md` và `nhat-ki.md`.
- **Tiến độ theo giai đoạn:**
  - Giai đoạn 1 (dữ liệu): XONG. Kho luật `undertheseanlp/UTS_VLC` split 2026, 305 văn bản dùng được, 19.880 điều, 71.276 chunk. Xem `reports/data_stats.md`.
  - Giai đoạn 2–3 (retrieval): XONG đủ bốn phương pháp trên 1.633 câu test (`reports/retrieval.md`). Recall@5 BM25 / dense / hybrid / hybrid + rerank = 0.284 / 0.336 / 0.342 / 0.356; Recall@10 0.360 / 0.417 / 0.436 / 0.444; MRR@10 0.267 / 0.321 / 0.333 / 0.343. Dense, hybrid và rerank chạy trên CPU máy cloud (bf16). Rerank chỉ hơn hybrid khoảng 1–2 điểm mà mất khoảng 8 giây/câu trên CPU (hybrid 23 ms), đo trong hai lượt (950 + 683 câu) nhờ `retrieval_eval` giờ lưu tiến độ theo nhóm câu và có `--max-minutes`. Từ 19/12/2026 `generation.method` là `hybrid` cho cả `answer()`, `answer_eval` và app; máy chưa có `indexes/faiss.index` hoặc `sentence-transformers`, `faiss-cpu` (hoặc đang dùng DỮ LIỆU MẪU) thì tự dùng BM25, in cảnh báo, và báo cáo `answer_eval` ghi phương pháp thật kèm dòng "Lưu ý phương pháp". Truyền rõ `--method hybrid` mà máy chưa đủ thì `answer_eval` dừng ngay (mã 2) và nói thiếu gì. Logic dùng chung ở `src/retrieval/availability.py`. Rerank vẫn chọn được ở thanh bên, không làm mặc định.
  - Sinh câu trả lời: ĐÃ CÓ CODE (`src/generation/answer.py`, `src/generation/citation_check.py`). ĐÃ chạy `--dry-run` trên dữ liệu thật (ngữ cảnh đúng Bộ luật Lao động cho câu hỏi mẫu). CHƯA gọi được LLM thật: máy Kiệt đã có `.env` (cùng endpoint với ViSign) nhưng endpoint từ chối mọi lượt gọi (xem dưới). Tên văn bản thật đã kiểm tra: 305/305 văn bản khớp trích dẫn theo 4 cách ghi (tên, tên + năm, tên + số hiệu, chữ thường).
  - Đánh giá câu trả lời: ĐÃ chạy dry-run trên TẬP TEST THẬT (`reports/answer_eval.md`, 1.633 câu, BM25): 37,1% câu có ít nhất 1 điều gold trong ngữ cảnh, 28,4% điều gold nằm trong ngữ cảnh, trùng Hit@5 = 0.371 và Recall@5 = 0.284 trong `reports/retrieval.md`. Phần chấm câu trả lời và LLM-judge CHƯA có số vì chưa có khoá LLM. Kết quả mẫu vẫn ở `reports/sample/`.
  - Chấm bằng model mở trên Colab: ĐÃ CÓ CODE, CHƯA CHẠY TRÊN COLAB. Từ 18/12/2026 notebook mặc định `METHOD = "hybrid"` (cùng phương pháp với app): cài thêm `sentence-transformers`, `faiss-cpu`, embed bge-m3 fp16 trên GPU bằng `build_dense` (ước tính 15–30 phút, chưa đo), các phần embed lưu trên Drive nên mất kết nối thì chạy tiếp, xong thì lưu `faiss.index` lên `MyDrive/AI-PhapLuat-llm-eval/dense_index/` kèm dấu vân tay nội dung chunk (`src/retrieval/index_cache.py`), lần sau lấy lại nếu chunk và model không đổi. Kết quả ghi vào `reports/local_llm/<model>_<METHOD>/` (vd `qwen2.5-7b-instruct_hybrid/`). Đổi `METHOD = "bm25"` để chạy như cũ. Provider `hf_local` (transformers, 4-bit NF4 khi có GPU, mặc định `Qwen/Qwen2.5-7B-Instruct`, sinh greedy) và `notebooks/colab_llm_eval.ipynb` (Run all trên T4: clone `main`, cài thư viện, build dữ liệu + BM25, nạp model, thử 1 câu, chấm 50 câu đầu tập test bằng chính model đó làm cả judge, lưu tiến độ lên Drive, tải zip kết quả). Link mở thẳng: https://colab.research.google.com/github/awtichcoder/chatbot-tu-van-phap-luat/blob/main/notebooks/colab_llm_eval.ipynb. Đã chạy thử đường code trên CPU máy cloud với `Qwen/Qwen2.5-0.5B-Instruct` trên DỮ LIỆU MẪU (retriever giả): sinh câu trả lời, chấm judge, ghi tiến độ, dừng giữa chừng rồi chạy tiếp bỏ qua đúng câu đã xong. Model 0.5B không theo được định dạng trích dẫn và trả JSON judge rỗng, nên số của nó không có ý nghĩa; phần GPU (4-bit, 7B) chưa chạy được ở đây.
  - Test: 80 test (19/12 thêm 10 test trong `tests/test_method_fallback.py`; 18/12 thêm 5 test `index_cache` và 3 test notebook). Phiên 19/12 rạng sáng trên máy cloud mới chưa cài `requirements.txt` (lượt chạy tự động, không cài): 67 pass, 7 bỏ qua (test cần `underthesea`, `rank_bm25`, `pyarrow`, `httpx`/`openai`), 0 lỗi, kể cả khi bật `-W error::RuntimeWarning`. Trên máy đủ thư viện cần thấy 80/80 (con số dự tính, chưa chạy trên máy đủ thư viện). Phiên 17/12 chiều đủ thư viện: 62/62 pass. Ghi chú của phiên 08:20: Máy cloud phiên 17/12/2026 08:20 là máy mới, chưa cài `requirements.txt` (cài cần Kiệt đồng ý lại): `python -m pytest tests` 44 pass, 6 bỏ qua (các test cần `underthesea`, `pyarrow`, `httpx`/`openai`/`python-dotenv`). Chạy thêm với module giả thay `httpx`/`openai`/`dotenv` (không commit): 7 test `hf_local` pass; 1 test `test_ui_logic` hỏng chỉ vì `load_dotenv` giả không đọc `.env`. Trên máy đủ thư viện cần thấy 56/56.
  - Giao diện: XONG ở chế độ ngữ cảnh. `app.py` (Streamlit) + logic `src/ui/logic.py` có test. Tự chọn dữ liệu thật khi đã build `data/processed/chunks.parquet` và `indexes/bm25.pkl`, chưa có thì dùng DỮ LIỆU MẪU; chưa có khoá LLM thì chỉ hiện ngữ cảnh như `--dry-run`. Đã chạy thử trên máy cloud: `streamlit run app.py --server.headless true` mở được (health `ok`), hỏi trên cả dữ liệu mẫu và dữ liệu thật ra 5 điều luật, không lỗi; nút câu hỏi mẫu điền đúng câu hỏi. Thanh bên có ô chọn phương pháp truy xuất (bm25/dense/hybrid/hybrid_rerank): máy thiếu `sentence-transformers`, `faiss-cpu` hoặc `indexes/faiss.index` (hoặc đang ở dữ liệu mẫu) thì ba phương pháp dense ghi "(chưa dùng được)" kèm lý do và app quay về BM25; máy đủ thì mặc định là hybrid (đã chạy thử trên máy cloud: câu đầu mất khoảng 14 giây vì nạp bge-m3, các câu sau nhanh). CHƯA thử phần gọi LLM thật (chưa có `.env`).
- **Máy Kiệt (17/12/2026 08:00):** repo ở `C:\CNPM\AI-PhapLuat`, `.venv` Python 3.12.10 đã cài `requirements.txt` (trừ `sentence-transformers`, `faiss-cpu`), đã build `data/processed/` và `indexes/bm25.pkl` (số liệu trùng `reports/data_stats.md`). `python scripts/test_api.py` THẤT BẠI cả 4 lượt, không tốn token: chế độ `responses` bị `403` (endpoint trung gian báo chỉ cho phiên bản mới nhất của client lập trình chính thức gọi model OpenAI), chế độ `chat` bị `400` (endpoint đã tắt `/v1/chat/completions`, chỉ nhận `/v1/responses`). `config.yaml` giữ `api_mode: responses`. Chưa chạy `answer_eval` bằng LLM thật.
- **Máy cloud:** `indexes/faiss.index` và `embeddings.npy` (mỗi file 292 MB) KHÔNG commit (`.gitignore`); phiên mới muốn dùng dense/hybrid phải chạy lại `python -m src.retrieval.build_dense` (khoảng 50 phút trên 4 nhân CPU có AMX, chạy tiếp được nếu bị ngắt) sau khi cài `sentence-transformers`, `faiss-cpu`. Từ 17/12/2026 đã tải được dữ liệu từ Hugging Face (Kiệt đã mở các tên miền huggingface.co, hf.co và các tên miền tải file của HF trong cài đặt mạng). Mỗi phiên mới trên máy cloud vẫn phải chạy lại `python -m src.data.build` (khoảng 1–2 phút) và `python -m src.retrieval.build_bm25` (khoảng 1 phút) vì `data/processed/` và `indexes/` không commit. Chưa có `.env` nên chưa gọi được LLM.

## Danh sách file hiện tại

| Đường dẫn | Vai trò |
|---|---|
| `README.md` | Hướng dẫn cài, chạy (local và Colab), cấu hình LLM, kết quả truy xuất |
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
| `src/retrieval/dense.py`, `build_dense.py` | Dense retrieval bge-m3 + FAISS, lệnh build `indexes/faiss.index` (`python -m src.retrieval.build_dense`): GPU fp16, CPU bf16 (`dense.cpu_bf16`), lưu từng phần vào `indexes/dense_parts/` để chạy tiếp |
| `tests/test_build_dense.py` | Test embed theo từng phần và chạy tiếp, encoder giả |
| `src/retrieval/hybrid.py` | Gộp RRF và rerank bằng cross-encoder |
| `src/retrieval/index_cache.py` | Lưu/lấy lại `faiss.index` ở thư mục khác (Drive trên Colab) theo dấu vân tay: model dense, cấu hình và SHA-256 nội dung chunk |
| `tests/test_index_cache.py` | Test lưu/lấy lại index, từ chối khi dấu vân tay khác hoặc lần lưu bị ngắt |
| `src/retrieval/availability.py` | Dense/hybrid dùng được không (`dense_unavailable_reason`), chọn phương pháp mặc định có quay về BM25 (`resolve_default_method`); dùng chung cho app, `answer()`, `answer_eval` |
| `tests/test_method_fallback.py` | Test quay về BM25 khi thiếu `faiss.index`/thư viện/dữ liệu mẫu, `answer_eval` dừng sớm với `--method` dense chưa dùng được, báo cáo ghi phương pháp thật |
| `tests/test_notebooks.py` | Test hai notebook: JSON đọc được, ô code là Python hợp lệ, notebook chấm tách kết quả theo `METHOD` |
| `src/retrieval/rewrite.py` | Viết lại truy vấn bằng LLM (đang TẮT trong config) |
| `src/retrieval/pipeline.py` | Lớp `Retriever` dùng chung: `search_many()` cho bm25/dense/hybrid/hybrid_rerank, `search()` trả DataFrame chunk kèm điểm cho phần sinh câu trả lời |
| `src/eval/retrieval_eval.py` | Giai đoạn 3: đánh giá ở cấp điều luật, ghi `reports/retrieval.md` và `reports/runs/` (`python -m src.eval.retrieval_eval --methods bm25`) |
| `src/eval/answer_eval.py` | Đánh giá câu trả lời: ngữ cảnh, trích dẫn, LLM-judge; `--dry-run`, `--no-judge`, `--sample` (DỮ LIỆU MẪU), `--provider`, `--progress` (ghi từng câu ra JSONL, chạy lại thì chạy tiếp), `--out-dir`; không truyền `--method` thì dùng `generation.method` và quay về BM25 khi máy chưa đủ (`choose_method`); ghi `reports/answer_eval.md` |
| `src/eval/compare_runs.py` | So sánh hai lần chạy trước/sau, ghi `reports/retrieval_before_after.md` |
| `src/llm/client.py` | `call_llm(prompt_file, user_input, effort, json_mode)`: gọi LLM có cache, retry, ghi log chi phí; biến môi trường `LLM_PROVIDER` chọn provider không cần sửa config |
| `src/llm/providers.py` | Nhà cung cấp LLM: OpenAI-compatible (responses/chat), Ollama và `hf_local` (model mở chạy trong tiến trình bằng transformers, 4-bit trên GPU) |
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
| `notebooks/colab_llm_eval.ipynb` | Chấm 50 câu bằng model mở (mặc định Qwen2.5-7B-Instruct 4-bit) trên GPU T4 Colab, ngữ cảnh bằng hybrid (tự build hoặc lấy lại `faiss.index` từ Drive), chạy tiếp được khi mất kết nối, kết quả là số THAM KHẢO |
| `tests/test_hf_local.py` | Test provider `hf_local` với tokenizer/model giả (không cần GPU, torch) |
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

- Phiên 19/12/2026 rạng sáng (lượt chạy tự động trên máy cloud): `config.yaml` (`generation.method: hybrid`), `src/retrieval/availability.py` (mới), `src/generation/answer.py` (quay về BM25 khi `method=None`, thêm `method_note`), `src/eval/answer_eval.py` (`choose_method`, dừng sớm, dòng "Lưu ý phương pháp" trong báo cáo), `src/ui/logic.py` (dùng `availability`), `tests/test_method_fallback.py` (mới), `tests/test_generation.py`, `tests/test_ui_logic.py`, `README.md`, `handoff.md`, `nhat-ki.md`.
- Phiên 18/12/2026 rạng sáng (lượt chạy tự động trên máy cloud): `notebooks/colab_llm_eval.ipynb` (mặc định `METHOD = "hybrid"`, ô mới số 7 build/lấy lại `faiss.index`, `sh_live` in tiến độ ngay, thư mục kết quả `reports/local_llm/<model>_<METHOD>/`, giải phóng retriever của ô thử câu hỏi trước khi chấm), `src/retrieval/index_cache.py` (mới), `tests/test_index_cache.py` (mới), `tests/test_notebooks.py` (mới), `README.md` (mục Colab), `handoff.md`, `nhat-ki.md`.

## Bước tiếp theo

Làm theo thứ tự, trên `main`:

1. **Kiệt chạy `notebooks/colab_llm_eval.ipynb` trên Colab:** mở https://colab.research.google.com/github/awtichcoder/chatbot-tu-van-phap-luat/blob/main/notebooks/colab_llm_eval.ipynb, Runtime → Change runtime type → T4 GPU, Runtime → Run all, cho phép Google Drive. Lần đầu khoảng 15–20 phút chuẩn bị rồi khoảng 50–70 phút cho 50 câu (ước tính, chưa đo). Mất kết nối thì Run all lại. Xong thì file zip tự tải về (bản sao trong `MyDrive/AI-PhapLuat-llm-eval/`). Lần đầu thêm khoảng 15–30 phút embed bge-m3 để có `faiss.index` (ước tính). Đưa zip vào repo: giải nén vào `reports/` (zip đã có thư mục `local_llm/qwen2.5-7b-instruct_hybrid/`), commit, ghi số vào `nhat-ki.md` và ghi rõ là số THAM KHẢO của model 7B tự chấm. Không ghi đè `reports/answer_eval.md`. Nếu ô 7 (dense index) lỗi: đổi `METHOD = "bm25"` rồi Run all lại (kết quả sẽ ở `qwen2.5-7b-instruct_bm25/`). Nếu ô "Thử một câu hỏi" ra chữ lỗi (vd toàn dấu "!") hoặc hết VRAM: đổi `MODEL_ID` sang `Qwen/Qwen2.5-3B-Instruct` rồi Run all lại.
2. **Khi có endpoint LLM nhận lượt gọi từ chương trình thường** (endpoint hiện tại chỉ nhận client lập trình chính thức: cần Kiệt hỏi nhà cung cấp hoặc đổi sang khoá/endpoint khác, sửa `.env`, không commit): `python scripts/test_api.py`, rồi `python -m src.eval.answer_eval` (50 câu, gọi LLM + judge; không có `faiss.index` trên máy thì tự chạy BM25 và báo cáo ghi rõ, muốn chấm hybrid thì chép `faiss.index` từ `MyDrive/AI-PhapLuat-llm-eval/dense_index/` vào `indexes/` và cài `sentence-transformers`, `faiss-cpu` trước), commit `reports/answer_eval.md` (sẽ ghi đè bản dry-run hiện tại; giữ số dry-run trong `nhat-ki.md`). Sau đó hỏi thử trên `app.py` với công tắc "Gọi LLM" bật.
3. (Xong 19/12/2026) `generation.method` đổi sang `hybrid`, có quay về BM25 kèm cảnh báo. Còn lại cho máy Kiệt: muốn dùng hybrid thì lấy `faiss.index` từ `MyDrive/AI-PhapLuat-llm-eval/dense_index/` sau khi chạy notebook (chỉ dùng được nếu chunk trên máy giống chunk trên Colab: cùng commit `src/data/` và cùng dữ liệu HF; `Retriever` báo lỗi nếu số chunk lệch). Rerank chỉ nên làm mặc định khi chạy trên GPU (trên CPU khoảng 8 giây/câu).
4. (Xong 17/12/2026) `README.md` hướng dẫn cài và chạy. Khi có số liệu LLM hoặc đổi lệnh/tham số thì cập nhật bảng trạng thái và kết quả trong đó.

## Đích đến của bước kế tiếp

- Có `reports/local_llm/qwen2.5-7b-instruct_hybrid/answer_eval.md` với số chấm 50 câu của model mở (tham khảo), và về sau `reports/answer_eval.md` với số của LLM thật; `python -m pytest tests` pass 80/80 trên máy đủ thư viện.

## Quy trình cuối mỗi session

1. Push code thẳng lên `main` (Kiệt yêu cầu ngày 16/12/2026), kiểm tra không có conflict. Không force-push, không động vào nhánh `khoa`.
2. Cập nhật `handoff.md` (ghi đè "Trạng thái hiện tại", "File đã chỉnh sửa trong session này", "Bước tiếp theo", "Đích đến của bước kế tiếp").
3. Thêm một mục mới vào cuối `nhat-ki.md`.
4. Khi người dùng nói "kết thúc session", làm bước 2 và 3 lần cuối rồi mới kết thúc.
