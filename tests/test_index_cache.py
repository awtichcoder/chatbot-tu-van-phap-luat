"""Test lưu/lấy lại index theo dấu vân tay (src/retrieval/index_cache.py), không cần faiss."""
from __future__ import annotations

import json

from src.retrieval.index_cache import (FINGERPRINT_FILE, dense_fingerprint, fingerprint_id, restore_files,
                                       save_files, texts_sha256)

CFG = {"model": "BAAI/bge-m3", "max_seq_length": 512}


def fp(texts):
    return dense_fingerprint(texts, CFG, "embed_text")


def make_src(tmp_path, data=b"index-v1"):
    src = tmp_path / "indexes"
    src.mkdir(parents=True)
    (src / "faiss.index").write_bytes(data)
    return src


def test_fingerprint_follows_content():
    a = fp(["Điều 1. Phạm vi", "Điều 2. Đối tượng"])
    assert a == fp(["Điều 1. Phạm vi", "Điều 2. Đối tượng"])
    assert a != fp(["Điều 1. Phạm vi", "Điều 2. Đối tượng áp dụng"])
    assert a != dense_fingerprint(["Điều 1. Phạm vi", "Điều 2. Đối tượng"], {**CFG, "max_seq_length": 256},
                                  "embed_text")
    assert texts_sha256(["ab", "c"]) != texts_sha256(["a", "bc"])
    assert fingerprint_id(a) == fingerprint_id(dict(reversed(list(a.items()))))
    assert len(fingerprint_id(a)) == 12


def test_save_then_restore(tmp_path):
    f = fp(["x", "y"])
    src = make_src(tmp_path)
    cache = tmp_path / "drive" / "dense_index"
    save_files(cache, ["faiss.index"], src, f)
    assert json.loads((cache / FINGERPRINT_FILE).read_text(encoding="utf-8")) == f

    dst = tmp_path / "may_moi" / "indexes"
    assert restore_files(cache, ["faiss.index"], dst, f)
    assert (dst / "faiss.index").read_bytes() == b"index-v1"
    assert not list(dst.glob("*.tmp"))


def test_restore_refuses_other_fingerprint(tmp_path):
    cache = tmp_path / "cache"
    save_files(cache, ["faiss.index"], make_src(tmp_path), fp(["x"]))
    dst = tmp_path / "dst"
    assert not restore_files(cache, ["faiss.index"], dst, fp(["x", "chunk mới"]))
    assert not (dst / "faiss.index").exists()


def test_restore_refuses_empty_or_partial_cache(tmp_path):
    f = fp(["x"])
    cache = tmp_path / "cache"
    assert not restore_files(cache, ["faiss.index"], tmp_path / "dst", f)  # chưa có gì

    # Lần lưu bị ngắt: file đã chép nhưng chưa có dấu vân tay.
    cache.mkdir()
    (cache / "faiss.index").write_bytes(b"do dang")
    assert not restore_files(cache, ["faiss.index"], tmp_path / "dst", f)

    # Có dấu vân tay nhưng thiếu file.
    (cache / "faiss.index").unlink()
    (cache / FINGERPRINT_FILE).write_text(json.dumps(f), encoding="utf-8")
    assert not restore_files(cache, ["faiss.index"], tmp_path / "dst", f)


def test_resave_overwrites_old_index(tmp_path):
    cache = tmp_path / "cache"
    save_files(cache, ["faiss.index"], make_src(tmp_path / "a", b"cu"), fp(["x"]))
    save_files(cache, ["faiss.index"], make_src(tmp_path / "b", b"moi"), fp(["x", "y"]))
    dst = tmp_path / "dst"
    assert not restore_files(cache, ["faiss.index"], dst, fp(["x"]))
    assert restore_files(cache, ["faiss.index"], dst, fp(["x", "y"]))
    assert (dst / "faiss.index").read_bytes() == b"moi"
