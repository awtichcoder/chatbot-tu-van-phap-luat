"""Embed chunk bằng model dense (mặc định bge-m3) và build FAISS -> indexes/embeddings.npy, indexes/faiss.index.

Chạy:  python -m src.retrieval.build_dense
- GPU (Colab): fp16, batch retrieval.dense.batch_size.
- CPU: bf16 nếu retrieval.dense.cpu_bf16 (CPU có AMX/AVX512-BF16 nhanh ~4-5 lần fp32), batch cpu_batch_size.
  71.276 chunk mất khoảng 1 giờ trên 4 nhân có AMX (17/12/2026).
Mỗi phần shard_size chunk được lưu vào indexes/dense_parts/; chạy lại lệnh thì bỏ qua phần đã có,
nên gián đoạn giữa chừng không mất việc. Xong thì xoá dense_parts/ (giữ lại bằng --keep-parts).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Callable

import numpy as np

from src.config import load_config, resolve_path

PARTS_DIR = "dense_parts"


def length_order(texts: list[str]) -> np.ndarray:
    """Thứ tự dài -> ngắn để mỗi batch có độ dài gần nhau (ít padding)."""
    return np.argsort([len(t) for t in texts], kind="stable")[::-1]


def embed_in_shards(texts: list[str], encode_fn: Callable[[list[str]], np.ndarray], parts_dir: Path,
                    shard_size: int, fingerprint: dict, log: Callable[[str], None] = print) -> np.ndarray:
    """Embed theo từng phần, lưu parts_dir/part_00000.npy...; trả về ma trận theo đúng thứ tự texts.

    fingerprint (model, số chunk, ...) được ghi vào parts_dir/meta.json; khác thì xoá phần cũ làm lại.
    """
    parts_dir.mkdir(parents=True, exist_ok=True)
    meta = parts_dir / "meta.json"
    fp = json.dumps(fingerprint, sort_keys=True, ensure_ascii=False)
    if meta.exists() and meta.read_text(encoding="utf-8") != fp:
        log("Các phần đã lưu thuộc cấu hình khác, làm lại từ đầu.")
        for f in parts_dir.glob("part_*.npy"):
            f.unlink()
    meta.write_text(fp, encoding="utf-8")

    order = length_order(texts)
    n_parts = (len(texts) + shard_size - 1) // shard_size
    t0, done_now = time.time(), 0
    for p in range(n_parts):
        f = parts_dir / f"part_{p:05d}.npy"
        if f.exists():
            continue
        idx = order[p * shard_size:(p + 1) * shard_size]
        vecs = np.asarray(encode_fn([texts[i] for i in idx]), dtype=np.float32)
        assert len(vecs) == len(idx)
        tmp = f.with_name(f.stem + ".tmp.npy")
        np.save(tmp, vecs)
        tmp.replace(f)  # ghi xong mới đổi tên, tránh phần hỏng khi bị ngắt
        done_now += len(idx)
        rate = done_now / max(time.time() - t0, 1e-9)
        left = sum(len(order[q * shard_size:(q + 1) * shard_size]) for q in range(p + 1, n_parts)
                   if not (parts_dir / f"part_{q:05d}.npy").exists())
        log(f"  phần {p + 1}/{n_parts} xong ({rate:.1f} chunk/s, còn khoảng {left / max(rate, 1e-9) / 60:.0f} phút)")

    sorted_vecs = np.concatenate([np.load(parts_dir / f"part_{p:05d}.npy") for p in range(n_parts)])
    vecs = np.empty_like(sorted_vecs)
    vecs[order] = sorted_vecs
    return vecs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Embed chunk + build FAISS")
    ap.add_argument("--keep-parts", action="store_true", help="giữ indexes/dense_parts/ sau khi xong")
    a = ap.parse_args(argv)

    from src.retrieval.dense import DenseRetriever, encode, load_encoder
    from src.retrieval.pipeline import load_chunks

    cfg = load_config()["retrieval"]
    d = cfg["dense"]
    chunks = load_chunks()
    model = load_encoder(d["model"], d["max_seq_length"], d["fp16"], d.get("cpu_bf16", False))
    on_gpu = str(model.device).startswith("cuda")
    bs = d["batch_size"] if on_gpu else d.get("cpu_batch_size", 16)
    dtype = str(next(model.parameters()).dtype)
    print(f"Model {d['model']} trên {model.device} ({dtype}), batch {bs}; embed {len(chunks):,} chunk...")
    texts = chunks[cfg["text_field"]].tolist()
    out = resolve_path("indexes_dir")
    parts = out / PARTS_DIR
    fingerprint = {"model": d["model"], "max_seq_length": d["max_seq_length"], "dtype": dtype,
                   "text_field": cfg["text_field"], "n_chunks": len(texts),
                   "shard_size": d.get("shard_size", 4096)}
    t0 = time.time()
    vecs = embed_in_shards(texts, lambda ts: encode(model, ts, bs, show_progress=False), parts,
                           d.get("shard_size", 4096), fingerprint)
    np.save(out / d["embeddings_file"], vecs)
    DenseRetriever.save_index(DenseRetriever.build_index(vecs), out / d["faiss_file"])
    if not a.keep_parts:
        shutil.rmtree(parts, ignore_errors=True)
    print(f"Xong sau {time.time() - t0:.0f}s: {vecs.shape} -> {out / d['embeddings_file']}, "
          f"{out / d['faiss_file']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
