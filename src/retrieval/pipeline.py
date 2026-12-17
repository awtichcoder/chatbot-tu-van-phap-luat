"""Facade truy xuất dùng chung cho local và Colab: bm25 | dense | hybrid | hybrid_rerank.

Kết quả ở cấp chunk: list[(chỉ số dòng trong chunks.parquet, điểm)].
Gộp về cấp điều bằng articles_from_chunks (giữ thứ tự lần xuất hiện đầu tiên).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from src.config import load_config, resolve_path
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.hybrid import rrf

METHODS = ("bm25", "dense", "hybrid", "hybrid_rerank")


def load_chunks() -> pd.DataFrame:
    c = load_config()
    df = pd.read_parquet(resolve_path("processed_dir") / c["data"]["outputs"]["chunks"])
    df["article_key"] = df["law_id"] + "#" + df["article_no"]
    return df.reset_index(drop=True)


def articles_from_chunks(ranking: list[tuple[int, float]], chunk_article: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for i, _ in ranking:
        seen.setdefault(chunk_article[i], None)
    return list(seen)


class Retriever:
    def __init__(self, chunks: pd.DataFrame | None = None) -> None:
        self.cfg = load_config()["retrieval"]
        self.chunks = chunks if chunks is not None else load_chunks()
        self.texts: list[str] = self.chunks[self.cfg["text_field"]].tolist()
        self.chunk_article: list[str] = self.chunks["article_key"].tolist()
        self._bm25: BM25Retriever | None = None
        self._dense: Any = None
        self._reranker: Any = None

    # ------------------------------------------------------------ lazy components
    @property
    def bm25(self) -> BM25Retriever:
        if self._bm25 is None:
            path = resolve_path("indexes_dir") / self.cfg["bm25"]["index_file"]
            self._bm25 = BM25Retriever.load(path)
            assert self._bm25.n_docs == len(self.chunks), (
                f"BM25 index có {self._bm25.n_docs} chunk, chunks.parquet có {len(self.chunks)}: build lại index")
        return self._bm25

    @property
    def dense(self) -> Any:
        if self._dense is None:
            from src.retrieval.dense import DenseRetriever, load_encoder

            d = self.cfg["dense"]
            index = DenseRetriever.load_index(resolve_path("indexes_dir") / d["faiss_file"])
            assert index.ntotal == len(self.chunks), "FAISS index lệch với chunks.parquet: build lại"
            model = load_encoder(d["model"], d["max_seq_length"], d["fp16"], d.get("cpu_bf16", False))
            bs = d["batch_size"] if str(model.device).startswith("cuda") else d.get("cpu_batch_size", 16)
            self._dense = DenseRetriever(index, model, bs, d["query_prefix"])
        return self._dense

    @property
    def reranker(self) -> Any:
        if self._reranker is None:
            from src.retrieval.hybrid import load_reranker

            r = self.cfg["rerank"]
            self._reranker = load_reranker(r["model"], r["max_length"], r["fp16"], r.get("cpu_bf16", False))
        return self._reranker

    # ------------------------------------------------------------ search
    def search_many(self, queries: list[str], method: str,
                    k: int | None = None) -> list[list[tuple[int, float]]]:
        if method not in METHODS:
            raise ValueError(f"method phải thuộc {METHODS}")
        from src.retrieval.rewrite import rewrite_query

        k = k or self.cfg["top_k_chunks"]
        queries = [rewrite_query(q) for q in queries]
        if method == "bm25":
            return [self.bm25.search(q, k) for q in queries]
        if method == "dense":
            return self.dense.search_many(queries, k)
        h = self.cfg["hybrid"]
        sparse = [self.bm25.search(q, h["candidates"]) for q in queries]
        dense = self.dense.search_many(queries, h["candidates"])
        fused = [rrf([s, d], k=h["rrf_k"], limit=k) for s, d in zip(sparse, dense)]
        if method == "hybrid":
            return fused
        from src.retrieval.hybrid import rerank

        r = self.cfg["rerank"]
        out = []
        for q, f in zip(queries, fused):
            head = [i for i, _ in f[:r["top_n"]]]
            reranked = rerank(self.reranker, q, head, self.texts, r["batch_size"])
            tail = [(i, s) for i, s in f[r["top_n"]:]]  # phần sau top_n giữ thứ tự hybrid
            out.append(reranked + tail)
        return out

    def search(self, query: str, method: str = "bm25", k: int = 10) -> pd.DataFrame:
        """Tiện cho app/generation: trả về DataFrame các chunk kèm điểm."""
        ranking = self.search_many([query], method, k)[0]
        rows = self.chunks.iloc[[i for i, _ in ranking]].copy()
        rows["score"] = [s for _, s in ranking]
        return rows
