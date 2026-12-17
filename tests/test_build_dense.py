"""Test embed theo từng phần có chạy tiếp (build_dense), dùng encoder giả, không cần torch/faiss."""
from __future__ import annotations

import numpy as np
import pytest

from src.retrieval.build_dense import embed_in_shards, length_order

TEXTS = ["a" * n for n in (3, 10, 1, 7, 5, 2, 9)]


def fake_encode(calls):
    def enc(ts):
        calls.append(len(ts))
        return np.array([[len(t), 1.0] for t in ts], dtype=np.float32)
    return enc


def test_length_order_long_first():
    assert [len(TEXTS[i]) for i in length_order(TEXTS)] == [10, 9, 7, 5, 3, 2, 1]


def test_embed_in_shards_keeps_original_order(tmp_path):
    calls = []
    v = embed_in_shards(TEXTS, fake_encode(calls), tmp_path, 3, {"m": "x"}, log=lambda s: None)
    assert v[:, 0].tolist() == [len(t) for t in TEXTS] and calls == [3, 3, 1]
    assert sorted(p.name for p in tmp_path.glob("part_*.npy")) == [
        "part_00000.npy", "part_00001.npy", "part_00002.npy"]


def test_embed_in_shards_resumes(tmp_path):
    calls = []
    enc = fake_encode(calls)

    def boom_after_first(ts):
        if calls:
            raise KeyboardInterrupt
        return enc(ts)

    with pytest.raises(KeyboardInterrupt):
        embed_in_shards(TEXTS, boom_after_first, tmp_path, 3, {"m": "x"}, log=lambda s: None)
    assert calls == [3] and not list(tmp_path.glob("*.tmp.npy"))
    v = embed_in_shards(TEXTS, enc, tmp_path, 3, {"m": "x"}, log=lambda s: None)
    assert calls == [3, 3, 1]  # phần đầu không embed lại
    assert v[:, 0].tolist() == [len(t) for t in TEXTS]


def test_embed_in_shards_redoes_on_other_config(tmp_path):
    calls = []
    embed_in_shards(TEXTS, fake_encode(calls), tmp_path, 3, {"m": "x"}, log=lambda s: None)
    embed_in_shards(TEXTS, fake_encode(calls), tmp_path, 3, {"m": "y"}, log=lambda s: None)
    assert calls == [3, 3, 1, 3, 3, 1]
