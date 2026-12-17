"""Dense retrieval: sentence-transformers (mặc định BAAI/bge-m3) + FAISS (inner product trên vector đã chuẩn hoá).

Import torch/sentence-transformers/faiss trễ (lazy) để máy chỉ chạy BM25 không cần cài.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np


def load_encoder(model_name: str, max_seq_length: int, fp16: bool, cpu_bf16: bool = False) -> Any:
    """fp16 dùng trên GPU; cpu_bf16 dùng trên CPU (nhanh hơn nhiều khi CPU có AMX/AVX512-BF16)."""
    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(model_name, device=device)
    model.max_seq_length = max_seq_length
    if fp16 and device == "cuda":
        model.half()
    elif cpu_bf16 and device == "cpu":
        model.to(torch.bfloat16)
    return model


def encode(model: Any, texts: list[str], batch_size: int, prefix: str = "",
           show_progress: bool = True) -> np.ndarray:
    vecs = model.encode([prefix + t for t in texts], batch_size=batch_size,
                        normalize_embeddings=True, convert_to_numpy=True,
                        show_progress_bar=show_progress)
    return vecs.astype(np.float32)


class DenseRetriever:
    def __init__(self, index: Any, model: Any | None = None, batch_size: int = 64,
                 prefix: str = "") -> None:
        self.index = index
        self.model = model
        self.batch_size = batch_size
        self.prefix = prefix

    @staticmethod
    def build_index(embeddings: np.ndarray) -> Any:
        import faiss

        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(np.ascontiguousarray(embeddings, dtype=np.float32))
        return index

    @staticmethod
    def save_index(index: Any, path: Path) -> None:
        import faiss

        path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(path))

    @staticmethod
    def load_index(path: Path) -> Any:
        import faiss

        return faiss.read_index(str(path))

    def search_many(self, queries: list[str], k: int) -> list[list[tuple[int, float]]]:
        assert self.model is not None, "cần encoder để mã hoá truy vấn"
        q = encode(self.model, queries, self.batch_size, self.prefix, show_progress=False)
        scores, ids = self.index.search(q, k)
        return [[(int(i), float(s)) for i, s in zip(row_i, row_s) if i >= 0]
                for row_i, row_s in zip(ids, scores)]

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        return self.search_many([query], k)[0]
