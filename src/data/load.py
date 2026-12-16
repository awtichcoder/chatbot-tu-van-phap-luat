"""Tải 2 dataset từ Hugging Face theo config."""
from __future__ import annotations

import os
import re
import unicodedata
from typing import Any

import pandas as pd

from src.config import load_config

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def load_laws() -> pd.DataFrame:
    """Kho văn bản luật: cột id, filename, title, type, content, content_length."""
    from datasets import load_dataset

    c = load_config()["data"]
    ds = load_dataset(c["laws_dataset"], split=c["laws_split"], cache_dir=c["hf_cache_dir"])
    df = ds.to_pandas()
    df["source"] = f"{c['laws_dataset']}:{c['laws_split']}"
    df["title_original"] = df["title"]
    splits: dict[tuple[str, str], pd.DataFrame] = {}
    for sup in c.get("supplements") or []:
        df = _apply_supplement(df, sup, c["hf_cache_dir"], splits)
    df = apply_title_overrides(df, c.get("title_overrides") or {})
    year = df["id"].str.extract(r"/(\d{4})/")[0].fillna(df["id"].str.extract(r"((?:19|20)\d{2})")[0])
    df["year"] = pd.to_numeric(year, errors="coerce").astype("Int64")
    excluded = set(c.get("exclude_law_ids") or [])
    df["excluded"] = df["id"].isin(excluded)
    df["effective_date"] = [
        _effective_date(lid, content, year, c)
        for lid, content, year in zip(df["id"], df["content"], df["year"])
    ]
    return df


RE_ENACT = re.compile(r"ban hành\s+((?:Bộ\s+)?[Ll]uật\s+.+?)\.(?:\s|$)")


def _norm_title(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    return re.sub(r"\s+", " ", s).strip(" .,;:")


def enacted_title(content: str) -> str | None:
    """Tên luật trong câu 'Quốc hội ban hành Luật ...' ở phần đầu thân văn bản."""
    i = content.find("\n---\n")
    body = content[i + 5:] if 0 <= i < 1500 else content
    m = RE_ENACT.search(re.sub(r"\s+", " ", body[:8000].replace("\xa0", " ")))
    return m.group(1).strip() if m else None


def apply_title_overrides(df: pd.DataFrame, overrides: dict[str, str]) -> pd.DataFrame:
    """Sửa tiêu đề sai trong dataset. Tiêu đề mới bắt buộc là (phần đầu của) tên luật trong câu
    'Quốc hội ban hành ...' của chính văn bản — không khớp thì dừng build."""
    df = df.copy()
    for law_id, new_title in overrides.items():
        rows = df.index[df["id"] == law_id]
        if len(rows) != 1:
            raise ValueError(f"title_overrides: không có (hoặc trùng) id {law_id} trong kho")
        said = enacted_title(str(df.at[rows[0], "content"]))
        if not said or not _norm_title(said).startswith(_norm_title(new_title)):
            raise ValueError(f"title_overrides {law_id}: tiêu đề '{new_title}' không khớp câu ban hành "
                             f"trong thân văn bản: '{(said or '(không tìm thấy)')[:150]}'")
        df.at[rows[0], "title"] = new_title
    return df


def check_supplement(content: str, sup: dict[str, Any]) -> list[str]:
    """Kiểm tra bản bổ sung (đếm bằng chính bộ tách chunk). Trả về danh sách lỗi (rỗng = đạt)."""
    from src.data.chunking import _split_articles, normalize_content

    c = normalize_content(content)
    errs = []
    if sup["law_id"] not in c[:5000]:
        errs.append(f"không thấy số hiệu {sup['law_id']}")
    arts = {int(a.no) for a in _split_articles(content) if a.no.isdigit()}
    n = sup["expect_articles"]
    if arts != set(range(1, n + 1)):
        errs.append(f"số điều {len(arts)} (max {max(arts, default=0)}), cần đủ 1..{n}")
    chaps = set(re.findall(r"(?m)^\W*(?:Chương|CHƯƠNG)\s+([IVXLCDM]+)\b", c))
    if len(chaps) != sup["expect_chapters"]:
        errs.append(f"số chương {len(chaps)} != {sup['expect_chapters']}")
    m = re.search(r"(?m)^\W*Điều\s+1\s*[.:]\s*(.*)$", c)
    if not m or sup["expect_dieu1"].lower() not in m.group(1).lower():
        errs.append(f"Điều 1 không phải '{sup['expect_dieu1']}'")
    return errs


def _apply_supplement(df: pd.DataFrame, sup: dict[str, Any], cache_dir: str | None,
                      splits: dict[tuple[str, str], pd.DataFrame]) -> pd.DataFrame:
    from datasets import load_dataset

    key = (sup["dataset"], str(sup["split"]))
    if key not in splits:
        splits[key] = load_dataset(sup["dataset"], split=key[1], cache_dir=cache_dir).to_pandas()
    src = splits[key]
    hit = src[src["id"] == sup["source_id"]]
    if hit.empty:
        raise ValueError(f"Supplement {sup['law_id']}: không có id {sup['source_id']} trong "
                         f"{sup['dataset']}:{sup['split']}")
    content = str(hit.iloc[0]["content"])
    if errs := check_supplement(content, sup):
        raise ValueError(f"Supplement {sup['law_id']} không đạt: {'; '.join(errs)}")
    row = {"id": sup["law_id"], "title": sup["title"], "type": sup["type"], "content": content,
           "content_length": len(content), "filename": hit.iloc[0].get("filename", ""),
           "source": f"{sup['dataset']}:{sup['split']}/{sup['source_id']}",
           "title_original": sup["title"]}
    df = df[df["id"] != sup["law_id"]]
    return pd.concat([df, pd.DataFrame([row])], ignore_index=True)


RE_EFF_HEADER =re.compile(r"\*\*Ngày hiệu lực:\*\*\s*(\d{4}-\d{2}-\d{2})")
RE_EFF_TEXT = re.compile(
    r"(?:Bộ luật|Luật|Hiến pháp) này có hiệu lực(?: thi hành)?(?: kể)? từ ngày\s+(\d{1,2})\s+"
    r"tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.IGNORECASE)


def _effective_date(law_id: str, content: str, year: Any, c: dict[str, Any]) -> str | None:
    """Ngày hiệu lực dạng YYYY-MM-DD: override > header > câu hiệu lực trong văn bản > năm+lag."""
    overrides = c.get("effective_date_overrides") or {}
    if law_id in overrides:
        return str(overrides[law_id])
    if m := RE_EFF_HEADER.search(content[:1000]):
        return m.group(1)
    if m := RE_EFF_TEXT.search(content.replace("\xa0", " ")):
        d, mth, y = (int(x) for x in m.groups())
        return f"{y:04d}-{mth:02d}-{d:02d}"
    if pd.isna(year):
        return None
    return f"{int(year) + int(c['law_effective_lag_years']):04d}-01-01"


def load_hdpl() -> pd.DataFrame:
    """Bộ hỏi đáp pháp luật (chỉ lấy các cột cần dùng)."""
    from datasets import load_dataset

    c = load_config()["data"]
    ds = load_dataset(c["qa_dataset"], c["qa_config"], split=c["qa_split"],
                      cache_dir=c["hf_cache_dir"])
    df = ds.select_columns(c["qa_columns"]).to_pandas()
    df["published_year"] = pd.to_numeric(df["published_date"].str[:4], errors="coerce").astype("Int64")
    return df
