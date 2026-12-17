# Đánh giá retrieval (Giai đoạn 3)

Đánh giá ở **cấp điều luật** trên tập test (điều luật trong test không xuất hiện trong train). Gold = các điều được trích trong câu trả lời gốc của thuvienphapluat — nhãn có nhiễu (nhiều câu trả lời viện dẫn cả điều liên quan gián tiếp), nên số liệu là cận dưới.

- Recall@k: tỷ lệ điều gold nằm trong top-k điều (trung bình theo câu hỏi)
- Hit@k: tỷ lệ câu hỏi có ít nhất 1 điều gold trong top-k
- MRR@10: nghịch đảo hạng của điều gold đầu tiên trong top-10
- Chunk -> điều: lấy 100 chunk, gộp theo thứ tự xuất hiện đầu tiên

| Phương pháp | Recall@1 | Recall@5 | Recall@10 | MRR@10 | Hit@1 | Hit@5 | Hit@10 | Số câu | Chạy trên | Thời gian/câu |
|---|---|---|---|---|---|---|---|---|---|---|
| BM25 | 0.136 | 0.284 | 0.360 | 0.267 | 0.194 | 0.371 | 0.449 | 1633 | local | 14 ms |
| Dense | 0.165 | 0.336 | 0.417 | 0.321 | 0.235 | 0.432 | 0.519 | 1633 | cloud CPU (bf16) | 27 ms |
| Hybrid (RRF) | 0.173 | 0.342 | 0.436 | 0.333 | 0.249 | 0.438 | 0.538 | 1633 | cloud CPU (bf16) | 23 ms |
| Hybrid + rerank | 0.174 | 0.356 | 0.444 | 0.343 | 0.254 | 0.457 | 0.544 | 1633 | cloud CPU (bf16) | 8147 ms |

## Cấu hình

- BM25: rank_bm25 BM25Okapi k1=1.5, b=0.75, tách từ underthesea, index cột `embed_text`
- Dense: `BAAI/bge-m3` (max_seq_length=512), FAISS IndexFlatIP
- Hybrid: RRF k=60, mỗi nguồn 100 chunk
- Rerank: `BAAI/bge-reranker-v2-m3` trên top-50 chunk của hybrid
- Viết lại truy vấn bằng LLM: TẮT

## Recall@5 theo lĩnh vực — BM25 (top 12 lĩnh vực nhiều câu nhất)

| area | số câu | Recall@5 | Hit@10 |
|---|---|---|---|
| Lao động - Tiền lương | 156 | 0.191 | 0.333 |
| Đầu tư | 155 | 0.284 | 0.400 |
| Bộ máy hành chính | 139 | 0.332 | 0.532 |
| Thuế - Phí - Lệ phí | 128 | 0.220 | 0.469 |
| Doanh nghiệp | 118 | 0.223 | 0.398 |
| Bất động sản | 115 | 0.319 | 0.530 |
| Quyền dân sự | 108 | 0.403 | 0.611 |
| Trách nhiệm hình sự | 104 | 0.417 | 0.558 |
| Thương mại | 88 | 0.308 | 0.511 |
| Vi phạm hành chính | 83 | 0.201 | 0.277 |
| Thủ tục tố tụng | 80 | 0.152 | 0.312 |
| Văn hóa - Xã hội | 38 | 0.303 | 0.368 |

## Recall@5 theo lĩnh vực — Dense (top 12 lĩnh vực nhiều câu nhất)

| area | số câu | Recall@5 | Hit@10 |
|---|---|---|---|
| Lao động - Tiền lương | 156 | 0.234 | 0.462 |
| Đầu tư | 155 | 0.372 | 0.529 |
| Bộ máy hành chính | 139 | 0.390 | 0.597 |
| Thuế - Phí - Lệ phí | 128 | 0.273 | 0.469 |
| Doanh nghiệp | 118 | 0.319 | 0.449 |
| Bất động sản | 115 | 0.310 | 0.530 |
| Quyền dân sự | 108 | 0.457 | 0.657 |
| Trách nhiệm hình sự | 104 | 0.442 | 0.577 |
| Thương mại | 88 | 0.465 | 0.716 |
| Vi phạm hành chính | 83 | 0.223 | 0.301 |
| Thủ tục tố tụng | 80 | 0.294 | 0.475 |
| Văn hóa - Xã hội | 38 | 0.311 | 0.500 |

## Recall@5 theo lĩnh vực — Hybrid (RRF) (top 12 lĩnh vực nhiều câu nhất)

| area | số câu | Recall@5 | Hit@10 |
|---|---|---|---|
| Lao động - Tiền lương | 156 | 0.237 | 0.436 |
| Đầu tư | 155 | 0.361 | 0.542 |
| Bộ máy hành chính | 139 | 0.416 | 0.619 |
| Thuế - Phí - Lệ phí | 128 | 0.295 | 0.523 |
| Doanh nghiệp | 118 | 0.315 | 0.517 |
| Bất động sản | 115 | 0.344 | 0.591 |
| Quyền dân sự | 108 | 0.503 | 0.722 |
| Trách nhiệm hình sự | 104 | 0.466 | 0.606 |
| Thương mại | 88 | 0.427 | 0.750 |
| Vi phạm hành chính | 83 | 0.217 | 0.325 |
| Thủ tục tố tụng | 80 | 0.220 | 0.400 |
| Văn hóa - Xã hội | 38 | 0.355 | 0.421 |

## Recall@5 theo lĩnh vực — Hybrid + rerank (top 12 lĩnh vực nhiều câu nhất)

| area | số câu | Recall@5 | Hit@10 |
|---|---|---|---|
| Lao động - Tiền lương | 156 | 0.249 | 0.423 |
| Đầu tư | 155 | 0.399 | 0.568 |
| Bộ máy hành chính | 139 | 0.404 | 0.626 |
| Thuế - Phí - Lệ phí | 128 | 0.299 | 0.484 |
| Doanh nghiệp | 118 | 0.290 | 0.525 |
| Bất động sản | 115 | 0.338 | 0.583 |
| Quyền dân sự | 108 | 0.513 | 0.713 |
| Trách nhiệm hình sự | 104 | 0.483 | 0.606 |
| Thương mại | 88 | 0.535 | 0.784 |
| Vi phạm hành chính | 83 | 0.217 | 0.325 |
| Thủ tục tố tụng | 80 | 0.308 | 0.475 |
| Văn hóa - Xã hội | 38 | 0.338 | 0.447 |
