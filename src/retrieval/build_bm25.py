"""Build BM25 index từ data/processed/chunks.parquet -> indexes/bm25.pkl.

Chạy:  python -m src.retrieval.build_bm25
"""
from __future__ import annotations

import sys
import time

from src.config import load_config, resolve_path
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.pipeline import load_chunks


def main() -> int:
    cfg = load_config()["retrieval"]
    chunks = load_chunks()
    t0 = time.time()
    print(f"Tách từ + build BM25 cho {len(chunks):,} chunk (n_jobs={cfg['n_jobs']})...")
    bm = BM25Retriever.build(chunks[cfg["text_field"]].tolist(), cfg["bm25"]["k1"], cfg["bm25"]["b"],
                             cfg["bm25"]["remove_punct"], cfg["n_jobs"])
    path = resolve_path("indexes_dir") / cfg["bm25"]["index_file"]
    bm.save(path)
    print(f"Xong sau {time.time() - t0:.0f}s -> {path} ({path.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
