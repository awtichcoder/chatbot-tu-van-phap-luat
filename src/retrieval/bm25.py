"""BM25 (rank_bm25.BM25Okapi) trên chunk điều/khoản, tách từ bằng underthesea."""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import numpy as np

from src.retrieval.tokenize import tokenize_many, vi_tokenize


class BM25Retriever:
    def __init__(self, bm25: Any, n_docs: int, remove_punct: bool = True) -> None:
        self.bm25 = bm25
        self.n_docs = n_docs
        self.remove_punct = remove_punct
        self._W: Any = None          # ma trận thưa (vocab x docs) trọng số BM25
        self._vocab: dict[str, int] = {}

    def _build_matrix(self) -> None:
        """Tính sẵn w[t, d] = idf[t] * tf*(k1+1) / (tf + k1*(1 - b + b*dl/avgdl)) từ chính đối tượng
        rank_bm25 -> điểm giống hệt BM25Okapi.get_scores nhưng nhanh hơn hàng trăm lần."""
        from scipy.sparse import csr_matrix

        bm = self.bm25
        vocab: dict[str, int] = {}
        rows, cols, vals = [], [], []
        norm = bm.k1 * (1 - bm.b + bm.b * np.asarray(bm.doc_len, dtype=np.float64) / bm.avgdl)
        for d, freqs in enumerate(bm.doc_freqs):
            for t, tf in freqs.items():
                idf = bm.idf.get(t)
                if not idf:
                    continue
                rows.append(vocab.setdefault(t, len(vocab)))
                cols.append(d)
                vals.append(idf * tf * (bm.k1 + 1) / (tf + norm[d]))
        self._W = csr_matrix((np.asarray(vals), (rows, cols)), shape=(len(vocab), self.n_docs))
        self._vocab = vocab

    def get_scores(self, toks: list[str]) -> np.ndarray:
        if self._W is None:
            self._build_matrix()
        ids = [self._vocab[t] for t in toks if t in self._vocab]  # giữ trùng lặp như rank_bm25
        if not ids:
            return np.zeros(self.n_docs)
        counts = np.bincount(ids, minlength=len(self._vocab))
        nz = np.nonzero(counts)[0]
        return np.asarray(self._W[nz].T @ counts[nz], dtype=np.float64).ravel()

    @classmethod
    def build(cls, texts: list[str], k1: float, b: float, remove_punct: bool = True,
              n_jobs: int = -1) -> "BM25Retriever":
        from rank_bm25 import BM25Okapi

        corpus = tokenize_many(texts, remove_punct=remove_punct, n_jobs=n_jobs)
        return cls(BM25Okapi(corpus, k1=k1, b=b), len(texts), remove_punct)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({"bm25": self.bm25, "n_docs": self.n_docs,
                         "remove_punct": self.remove_punct}, f)

    @classmethod
    def load(cls, path: Path) -> "BM25Retriever":
        # Chỉ load file index do chính project này tạo ra (pickle).
        with open(path, "rb") as f:
            d = pickle.load(f)
        return cls(d["bm25"], d["n_docs"], d["remove_punct"])

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        """Trả về [(chỉ số chunk, điểm)] giảm dần."""
        toks = vi_tokenize(query, self.remove_punct)
        if not toks:
            return []
        scores = self.get_scores(toks)
        k = min(k, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top], kind="stable")]
        return [(int(i), float(scores[i])) for i in top if scores[i] > 0]
