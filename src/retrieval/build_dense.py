"""Embed chunk bằng model dense (mặc định bge-m3) và build FAISS -> indexes/embeddings.npy, indexes/faiss.index.

Chạy trên GPU (Colab):  python -m src.retrieval.build_dense
"""
from __future__ import annotations

import sys
import time

import numpy as np

from src.config import load_config, resolve_path
from src.retrieval.dense import DenseRetriever, encode, load_encoder
from src.retrieval.pipeline import load_chunks


def main() -> int:
    cfg = load_config()["retrieval"]
    d = cfg["dense"]
    chunks = load_chunks()
    model = load_encoder(d["model"], d["max_seq_length"], d["fp16"])
    print(f"Model {d['model']} trên {model.device}; embed {len(chunks):,} chunk...")
    t0 = time.time()
    # Sắp theo độ dài để batch đều -> nhanh hơn nhiều trên GPU; sau đó trả về đúng thứ tự.
    texts = chunks[cfg["text_field"]].tolist()
    order = np.argsort([len(t) for t in texts])[::-1]
    vecs_sorted = encode(model, [texts[i] for i in order], d["batch_size"])
    vecs = np.empty_like(vecs_sorted)
    vecs[order] = vecs_sorted
    out = resolve_path("indexes_dir")
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / d["embeddings_file"], vecs)
    DenseRetriever.save_index(DenseRetriever.build_index(vecs), out / d["faiss_file"])
    print(f"Xong sau {time.time() - t0:.0f}s: {vecs.shape} -> {out / d['embeddings_file']}, "
          f"{out / d['faiss_file']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
