"""Phương pháp truy xuất nào dùng được trên máy này, và chọn phương pháp mặc định có quay về BM25.

Dense, hybrid và hybrid_rerank cần indexes/faiss.index và thư viện sentence-transformers, faiss-cpu.
BM25 luôn dùng được (chỉ cần indexes/bm25.pkl). Dùng chung cho app.py (src/ui/logic.py),
answer() (src/generation/answer.py) và answer_eval (src/eval/answer_eval.py).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from src.config import load_config, resolve_path

__all__ = ["DENSE_METHODS", "DENSE_LIBS", "faiss_index_path", "missing_dense_libs",
           "dense_unavailable_reason", "resolve_default_method"]

DENSE_METHODS = ("dense", "hybrid", "hybrid_rerank")
DENSE_LIBS = ("sentence_transformers", "faiss")
_LIB_NAMES = {"sentence_transformers": "sentence-transformers", "faiss": "faiss-cpu"}


def faiss_index_path() -> Path:
    return resolve_path("indexes_dir") / load_config()["retrieval"]["dense"]["faiss_file"]


def missing_dense_libs() -> list[str]:
    return [m for m in DENSE_LIBS if importlib.util.find_spec(m) is None]


def dense_unavailable_reason(faiss_path: Path | None = None,
                             missing_libs: list[str] | None = None) -> str:
    """Chuỗi rỗng nếu dense/hybrid dùng được, không thì lý do (thiếu thư viện, thiếu faiss.index)."""
    if missing_libs is None:
        missing_libs = missing_dense_libs()
    faiss_path = Path(faiss_path or faiss_index_path())
    reasons: list[str] = []
    if missing_libs:
        reasons.append("Chưa cài " + ", ".join(_LIB_NAMES.get(m, m) for m in missing_libs) + ".")
    if not faiss_path.exists():
        reasons.append(f"Chưa có indexes/{faiss_path.name} (build trên GPU Colab bằng "
                       "notebooks/colab_embed.ipynb, hoặc lấy từ MyDrive/AI-PhapLuat-llm-eval/dense_index/ "
                       "sau khi chạy notebooks/colab_llm_eval.ipynb).")
    return " ".join(reasons)


def resolve_default_method(*, bm25_only: bool = False, faiss_path: Path | None = None,
                           missing_libs: list[str] | None = None) -> tuple[str, str]:
    """(phương pháp sẽ dùng, cảnh báo) cho generation.method trong config.yaml.

    Nếu generation.method cần dense mà máy chưa có faiss.index hoặc thư viện dense (hoặc retriever chỉ
    có BM25, như DỮ LIỆU MẪU), quay về bm25 và trả về cảnh báo nói rõ lý do. Chỉ dùng cho phương pháp
    MẶC ĐỊNH: phương pháp người dùng chọn rõ (--method) thì giữ nguyên, thiếu index sẽ báo lỗi.
    """
    method = load_config()["generation"]["method"]
    if method not in DENSE_METHODS:
        return method, ""
    reason = "Dữ liệu mẫu chỉ có BM25." if bm25_only else dense_unavailable_reason(faiss_path, missing_libs)
    if not reason:
        return method, ""
    return "bm25", (f"generation.method là '{method}' nhưng chưa dùng được: {reason} "
                    "Đang dùng 'bm25' thay thế.")
