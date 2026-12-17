"""Lưu và lấy lại index đã build (vd indexes/faiss.index) ở một thư mục khác, theo dấu vân tay nội dung.

Dùng trong notebooks/colab_llm_eval.ipynb: faiss.index được build trên GPU Colab rồi lưu lên Google Drive;
lần chạy sau (mất kết nối, commit mới) chỉ lấy lại nếu dấu vân tay trùng, tức cùng model dense,
cùng cấu hình và cùng nội dung chunk. Khác một chữ trong chunk là build lại, không dùng nhầm index cũ.

Dấu vân tay ghi sau cùng khi lưu, nên lần lưu bị ngắt giữa chừng không bao giờ được coi là dùng được.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Iterable

FINGERPRINT_FILE = "fingerprint.json"


def texts_sha256(texts: Iterable[str]) -> str:
    h = hashlib.sha256()
    for t in texts:
        h.update(str(t).encode("utf-8"))
        h.update(b"\0")  # để ["ab", "c"] khác ["a", "bc"]
    return h.hexdigest()


def dense_fingerprint(texts: list[str], dense_cfg: dict[str, Any], text_field: str) -> dict[str, Any]:
    """Những gì quyết định nội dung faiss.index: model, độ dài tối đa, cột văn bản và chính các chunk."""
    return {"model": dense_cfg["model"], "max_seq_length": dense_cfg["max_seq_length"],
            "text_field": text_field, "n_chunks": len(texts), "texts_sha256": texts_sha256(texts)}


def current_dense_fingerprint() -> dict[str, Any]:
    """Dấu vân tay của faiss.index ứng với data/processed/chunks.parquet và config.yaml hiện tại."""
    from src.config import load_config
    from src.retrieval.pipeline import load_chunks

    cfg = load_config()["retrieval"]
    return dense_fingerprint(load_chunks()[cfg["text_field"]].tolist(), cfg["dense"], cfg["text_field"])


def fingerprint_id(fp: dict[str, Any]) -> str:
    """Mã ngắn của dấu vân tay, dùng đặt tên thư mục."""
    return hashlib.sha256(json.dumps(fp, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _copy_atomic(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copy2(src, tmp)
    tmp.replace(dst)


def _read_fingerprint(cache_dir: Path) -> dict[str, Any] | None:
    try:
        return json.loads((cache_dir / FINGERPRINT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_files(cache_dir: Path, names: list[str], src_dir: Path, fp: dict[str, Any]) -> None:
    """Chép src_dir/<name> vào cache_dir/<name>, rồi mới ghi dấu vân tay."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / FINGERPRINT_FILE).unlink(missing_ok=True)  # đang ghi dở thì không ai dùng được
    for name in names:
        _copy_atomic(Path(src_dir) / name, cache_dir / name)
    (cache_dir / FINGERPRINT_FILE).write_text(json.dumps(fp, sort_keys=True, ensure_ascii=False, indent=1),
                                              encoding="utf-8")


def restore_files(cache_dir: Path, names: list[str], dst_dir: Path, fp: dict[str, Any]) -> bool:
    """Chép cache_dir/<name> về dst_dir/<name> nếu dấu vân tay trùng và đủ file. Trả về True nếu đã chép."""
    cache_dir = Path(cache_dir)
    if _read_fingerprint(cache_dir) != json.loads(json.dumps(fp)):
        return False
    if not all((cache_dir / n).is_file() for n in names):
        return False
    for name in names:
        _copy_atomic(cache_dir / name, Path(dst_dir) / name)
    return True
