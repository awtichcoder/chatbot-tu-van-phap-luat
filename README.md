# Chatbot tư vấn pháp luật Việt Nam (RAG)

Chatbot nhận câu hỏi pháp luật bằng tiếng Việt, tìm các điều luật liên quan trong kho 305 văn bản, rồi dùng **Qwen2.5-7B-Instruct** chạy trên máy qua Ollama để soạn câu trả lời có trích dẫn dạng `[Điều X, Khoản Y, Tên văn bản]`.

> Đây là đồ án học tập. Câu trả lời chỉ để tham khảo, không thay thế tư vấn của luật sư hay văn bản pháp luật chính thức.

## Trạng thái

| Phần | Tình trạng |
|---|---|
| Kho luật, bộ câu hỏi đánh giá | Xong |
| Truy xuất: BM25, dense, hybrid, hybrid + rerank | Xong, đã đánh giá trên 1.633 câu test |
| Giao diện Streamlit | Xong, dùng được cả khi chưa có LLM (chỉ hiện điều luật tìm được) |
| Sinh câu trả lời bằng LLM | Có code, **chưa có số liệu chất lượng** |
| Notebook chấm câu trả lời trên Colab | Có code, chưa chạy thử trên Colab |
| Tăng cường dữ liệu (sinh thêm câu hỏi) | Chưa làm |

## Chạy thử nhanh

Cần Python 3.11 hoặc 3.12 và Git.

```bash
git clone https://github.com/awtichcoder/chatbot-tu-van-phap-luat.git
cd chatbot-tu-van-phap-luat
python -m venv .venv
```

Kích hoạt môi trường ảo:

```bash
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux, macOS
```

Cài thư viện và mở app với dữ liệu mẫu (8 điều luật rút gọn, không cần build dữ liệu hay khoá API):

```bash
pip install -r requirements.txt
streamlit run app.py -- --sample
```

`sentence-transformers` kéo theo PyTorch nên khá nặng. Nếu chỉ dùng BM25, có thể bỏ `sentence-transformers` và `faiss-cpu` khỏi lệnh cài.

## Chạy với dữ liệu thật

**1. Tạo kho luật và chỉ mục BM25.** Dữ liệu được tải từ Hugging Face (riêng bộ hỏi đáp khoảng 350 MB); mỗi lệnh mất vài phút.

```bash
python -m src.data.build
python -m src.retrieval.build_bm25
```

**2. Tạo chỉ mục dense (không bắt buộc).** Bước này cần cho `dense`, `hybrid` và `hybrid_rerank`. Nên chạy trên GPU; trên CPU 4 nhân có AMX mất khoảng 50 phút, CPU thường chậm hơn nhiều. Nếu bị ngắt, chạy lại cùng lệnh để làm tiếp.

```bash
python -m src.retrieval.build_dense
```

Không có GPU thì dùng [notebook Colab](#chạy-trên-google-colab) để tạo `indexes/faiss.index` rồi chép về máy.

**3. Mở app.**

```bash
streamlit run app.py
```

App tự chọn dữ liệu thật nếu đã build, và tự chọn `hybrid` nếu có `indexes/faiss.index`, không thì dùng BM25. Tuỳ chọn thêm (đặt sau `--`):

| Tuỳ chọn | Tác dụng |
|---|---|
| `--sample` | Luôn dùng dữ liệu mẫu |
| `--dry-run` | Không gọi LLM, chỉ hiện điều luật tìm được |
| `--method bm25\|dense\|hybrid\|hybrid_rerank` | Chọn sẵn phương pháp truy xuất |

Hỏi trực tiếp từ dòng lệnh:

```bash
python -m src.generation.answer --dry-run "Người lao động được nghỉ hằng năm bao nhiêu ngày?"
```

Không truyền `--method` thì `answer` và `answer_eval` dùng `generation.method` trong `config.yaml` (hiện là `hybrid`). Máy chưa có `indexes/faiss.index` hoặc chưa cài `sentence-transformers`, `faiss-cpu` thì tự dùng BM25, in cảnh báo, và báo cáo `answer_eval` ghi phương pháp thật đã dùng. Truyền rõ `--method hybrid` mà máy chưa đủ thì `answer_eval` dừng ngay và nói thiếu gì.

Bỏ `--dry-run` khi đã cấu hình LLM.

## Cấu hình LLM

Mặc định app và dòng lệnh dùng Qwen qua [Ollama](https://ollama.com/download), không cần khoá API. Sau khi cài và mở Ollama, chạy các lệnh sau từ thư mục dự án trong môi trường Python đã cài thư viện.

```bash
ollama pull qwen2.5:7b-instruct
python scripts/test_api.py --provider ollama
streamlit run app.py
```

Chỉ cần tải model một lần. Nếu Ollama chưa chạy hoặc chưa có model, app vẫn hiển thị điều luật và hướng dẫn khắc phục. Khi đó hãy mở Ollama hoặc chạy `ollama serve`, kiểm tra `ollama list` rồi tải lại trang. App không tự chuyển sang GPT.

Để đổi nhà cung cấp, sửa `llm.provider` trong [config.yaml](config.yaml) rồi khởi động lại app. Biến `LLM_PROVIDER` trong môi trường hoặc `.env` được ưu tiên khi app và lệnh trả lời chọn model.

| Provider | Dùng khi | Cần chuẩn bị |
|---|---|---|
| `ollama` (mặc định) | Chạy Qwen trên máy mình, không cần khoá | Ollama và `qwen2.5:7b-instruct` |
| `openai_compatible` | Có khoá OpenAI hoặc API tương thích | File `.env` |
| `hf_local` | Có GPU, chạy model Hugging Face 4-bit | Cài thêm `torch transformers accelerate bitsandbytes` |

Với `openai_compatible`, chép `.env.example` thành `.env` rồi điền:

```
OPENAI_API_KEY=...
OPENAI_BASE_URL=
OPENAI_MODEL=
```

Để trống `OPENAI_BASE_URL` thì dùng `https://api.openai.com/v1`; để trống `OPENAI_MODEL` thì dùng `default_model` trong `config.yaml`.

Không commit `.env` (đã có trong `.gitignore`).

Kiểm tra kết nối (với `openai_compatible`, lệnh này gọi API thật và tự ghi chế độ chạy được vào `config.yaml`):

```bash
python scripts/test_api.py
```

## Chạy trên Google Colab

Cả hai notebook cần GPU: **Runtime → Change runtime type → T4 GPU**. Không upload `.env`.

### Chấm câu trả lời bằng model mở

[![Mở trong Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/awtichcoder/chatbot-tu-van-phap-luat/blob/main/notebooks/colab_llm_eval.ipynb)

Chọn **Run all** và cho phép truy cập Google Drive. Notebook tự clone repo, build dữ liệu, BM25 và chỉ mục dense (`faiss.index`, embed bằng bge-m3 trên GPU), rồi dùng Qwen2.5-7B-Instruct (4-bit) trả lời và chấm 50 câu test với ngữ cảnh lấy bằng `hybrid`, như app. Ước tính 30–50 phút chuẩn bị lần đầu (chưa đo trên Colab) và 50–70 phút chạy. Nếu mất kết nối, chọn Run all lần nữa để chạy tiếp từ Drive; `faiss.index` đã build được lưu trên Drive và dùng lại khi dữ liệu không đổi.

Muốn chấm với BM25 (nhanh hơn, không cần chỉ mục dense), đổi `METHOD = "bm25"` ở ô cấu hình. Kết quả mỗi phương pháp nằm ở thư mục riêng, ví dụ `reports/local_llm/qwen2.5-7b-instruct_hybrid/`.

Model tự chấm câu trả lời của chính nó, nên điểm chỉ để tham khảo.

### Tạo chỉ mục dense và đánh giá truy xuất

[![Mở trong Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/awtichcoder/chatbot-tu-van-phap-luat/blob/main/notebooks/colab_embed.ipynb)

1. Chạy `python -m src.data.build` trên máy mình.
2. Upload vào `MyDrive/AI-PhapLuat`, giữ nguyên cấu trúc thư mục: `config.yaml`, `src/`, `prompts/`, `data/processed/chunks.parquet`, `data/processed/eval_pairs.parquet`. Có thể thêm `indexes/bm25.pkl` và `reports/runs/metrics.json`.
3. Chọn **Run all**.
4. Tải `indexes/faiss.index` từ Drive về thư mục `indexes/` trên máy để app dùng được `hybrid`.

## Kết quả truy xuất

Đo trên 1.633 câu test, tính theo điều luật:

| Phương pháp | Recall@1 | Recall@5 | Recall@10 | MRR@10 | Hit@10 | Thời gian/câu |
|---|---|---|---|---|---|---|
| BM25 | 0.136 | 0.284 | 0.360 | 0.267 | 0.449 | 14 ms |
| Dense (`BAAI/bge-m3`) | 0.165 | 0.336 | 0.417 | 0.321 | 0.519 | 27 ms |
| Hybrid (RRF) | 0.173 | 0.342 | 0.436 | 0.333 | 0.538 | 23 ms |
| Hybrid + rerank (`BAAI/bge-reranker-v2-m3`) | **0.174** | **0.356** | **0.444** | **0.343** | **0.544** | 8147 ms |

- BM25 đo trên máy cá nhân, ba phương pháp còn lại trên CPU máy cloud, nên thời gian không so sánh trực tiếp được với BM25.
- Nhãn đúng được bóc tự động từ trích dẫn trong câu trả lời gốc nên có nhiễu; nên coi các số này là cận dưới.
- Rerank chỉ hơn hybrid khoảng 1 điểm phần trăm nhưng chậm hơn nhiều trên CPU, vì vậy app mặc định dùng hybrid.

Chi tiết: [reports/retrieval.md](reports/retrieval.md), [reports/answer_eval.md](reports/answer_eval.md), [reports/data_stats.md](reports/data_stats.md).

### Chạy lại đánh giá

```bash
python -m src.eval.retrieval_eval --methods bm25                  # thêm dense hybrid hybrid_rerank nếu có faiss.index
python -m src.eval.answer_eval --dry-run                          # chỉ chấm ngữ cảnh, không gọi LLM
python -m src.eval.answer_eval --max-questions 50                 # gọi LLM để trả lời và chấm, có thể tốn phí
```

Các lệnh này ghi đè báo cáo trong `reports/`. Đừng commit báo cáo của lượt chạy thử ít câu.

## Dữ liệu

| Nguồn (Hugging Face) | Dùng làm |
|---|---|
| [`undertheseanlp/UTS_VLC`](https://huggingface.co/datasets/undertheseanlp/UTS_VLC) | Kho luật: 19.880 điều, chia thành 71.276 đoạn theo khoản |
| [`tmquan/thuvienphapluat-vn-hdpl`](https://huggingface.co/datasets/tmquan/thuvienphapluat-vn-hdpl) | Câu hỏi đánh giá: 10.941 câu (9.308 train, 1.633 test) |

Một số văn bản trong nguồn bị sai nội dung hoặc tiêu đề. Bước build thay bằng bản đúng từ nguồn khác hoặc sửa tiêu đề theo `config.yaml`. Hai văn bản 67/2020/QH14 và 21/2023/QH15 bị loại, nên chatbot không trả lời được dựa trên hai văn bản này.

Kho chỉ gồm Hiến pháp, bộ luật và luật, không có nghị định hay thông tư. Những câu hỏi về mức phạt hay thủ tục chi tiết vì thế có thể không tìm được căn cứ.

## Cấu trúc thư mục

```
app.py              Giao diện Streamlit
config.yaml         Toàn bộ tham số
prompts/            Prompt trả lời, chấm điểm, viết lại câu hỏi
src/data/           Tải, làm sạch, tách điều/khoản, tạo bộ đánh giá
src/retrieval/      BM25, dense, hybrid, rerank
src/generation/     Sinh câu trả lời, kiểm tra trích dẫn
src/llm/            Gọi LLM (cache, thử lại, ghi chi phí)
src/eval/           Đánh giá truy xuất và câu trả lời
src/ui/             Logic của giao diện
notebooks/          Hai notebook Colab
reports/            Báo cáo kết quả
tests/              Test tự động
```

`data/processed/`, `indexes/`, `logs/` và `data/cache/` không có trong Git; các lệnh ở trên sẽ tạo ra chúng.

## Phát triển

```bash
pip install pytest
python -m pytest tests
```

Test không gọi LLM. Trước khi sửa code, đọc [handoff.md](handoff.md) (trạng thái và việc tiếp theo); lịch sử quyết định nằm trong [nhat-ki.md](nhat-ki.md).
