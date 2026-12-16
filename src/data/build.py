"""Giai đoạn 1: tải dữ liệu, thống kê, tách chunk, tạo bộ đánh giá train/test.

Chạy:  python -m src.data.build
Đầu ra (data/processed/): laws.parquet, chunks.parquet, qa.parquet, eval_pairs.parquet
Báo cáo: reports/data_stats.md
"""
from __future__ import annotations

import re
import sys
import unicodedata
from typing import Any

import numpy as np
import pandas as pd

from src.config import load_config, resolve_path
from src.data.chunking import chunk_law, chunks_to_records
from src.data.citations import LawIndex, extract_pairs
from src.data.load import load_hdpl, load_laws
from src.data.validate import count_declaring, duplicate_groups, validate_laws


# ---------------------------------------------------------------- laws
def build_chunks(laws: pd.DataFrame, max_intro: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, Any]] = []
    for r in laws[~laws["excluded"]].itertuples():
        year = None if pd.isna(r.year) else int(r.year)
        rows += chunks_to_records(chunk_law(r.id, r.title, r.type, year, r.content, max_intro))
    chunks = pd.DataFrame(rows)
    chunks["clause_no"] = chunks["clause_no"].astype("Int64")
    chunks["law_year"] = chunks["law_year"].astype("Int64")

    per_doc = chunks.groupby("law_id").agg(n_articles=("article_no", "nunique"),
                                           n_chunks=("chunk_id", "size"))
    laws = laws.drop(columns=["content"]).merge(per_doc, left_on="id", right_index=True, how="left")
    return chunks, laws


def article_coverage(laws: pd.DataFrame) -> pd.Series:
    """Số điều lớn nhất xuất hiện ở đầu dòng trong văn bản gốc (để ước lượng độ phủ khi tách)."""
    def mx(c: str) -> int:
        nums = [int(n) for n in re.findall(r"(?m)^\s*\W?Điều\s+(\d+)\s*[.:]?", c)]
        return max(nums) if nums else 0
    return laws["content"].map(mx)


# ---------------------------------------------------------------- eval set
def build_eval(qa: pd.DataFrame, pairs: pd.DataFrame, chunks: pd.DataFrame,
               laws: pd.DataFrame, cfg: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    st: dict[str, Any] = {"pairs_matched": len(pairs)}
    arts = set(zip(chunks["law_id"], chunks["article_no"]))
    clauses = set(zip(chunks["law_id"], chunks["article_no"], chunks["clause_no"].astype("float")))
    ok = [(a, b) in arts for a, b in zip(pairs["law_id"], pairs["article_no"])]
    pairs = pairs[ok].copy()
    st["pairs_article_exists"] = len(pairs)
    bad_clause = [c is not None and not pd.isna(c) and (a, b, float(c)) not in clauses
                  for a, b, c in zip(pairs["law_id"], pairs["article_no"], pairs["clause_no"])]
    pairs.loc[bad_clause, "clause_no"] = None
    st["clause_not_found_set_null"] = int(sum(bad_clause))

    pairs = (pairs.sort_values("clause_no", na_position="last")
             .drop_duplicates(["qa_id", "law_id", "article_no"]))
    q = qa[["id", "question", "area", "published_date", "published_year"]].rename(columns={"id": "qa_id"})
    df = pairs.merge(q, on="qa_id", how="inner")
    df = df[df["question"].fillna("").str.strip().str.len() >= cfg["min_question_chars"]]

    # Trùng câu hỏi (cùng nội dung) -> giữ bản đăng mới nhất
    df["_qnorm"] = df["question"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
    keep = (df[["qa_id", "_qnorm", "published_date"]].drop_duplicates("qa_id")
            .sort_values("published_date").drop_duplicates("_qnorm", keep="last")["qa_id"])
    st["questions_before_dedup"] = df["qa_id"].nunique()
    df = df[df["qa_id"].isin(set(keep))].drop(columns="_qnorm")
    st["questions_after_dedup"] = df["qa_id"].nunique()

    titles = laws.set_index("id")["title"]
    df["law_title"] = df["law_id"].map(titles)
    df["article_key"] = df["law_id"] + "#" + df["article_no"]

    # Tách test theo điều luật: frac điều luật chỉ xuất hiện ở test
    rng = np.random.default_rng(cfg["seed"])
    all_arts = np.array(sorted(df["article_key"].unique()))
    n_test = int(round(len(all_arts) * cfg["test_article_frac"]))
    test_arts = set(rng.choice(all_arts, size=n_test, replace=False))
    q_test = set(df.loc[df["article_key"].isin(test_arts), "qa_id"])
    df["split"] = np.where(df["qa_id"].isin(q_test), "test", "train")

    train_arts = set(df.loc[df["split"] == "train", "article_key"])
    assert not (test_arts & train_arts), "rò rỉ: điều luật test xuất hiện trong train"
    st.update({
        "articles_total": len(all_arts), "articles_test_only": len(test_arts),
        "articles_test_only_frac": round(len(test_arts) / max(len(all_arts), 1), 4),
        "articles_in_test_total": df.loc[df["split"] == "test", "article_key"].nunique(),
        "questions_train": df.loc[df["split"] == "train", "qa_id"].nunique(),
        "questions_test": df.loc[df["split"] == "test", "qa_id"].nunique(),
        "pairs_train": int((df["split"] == "train").sum()),
        "pairs_test": int((df["split"] == "test").sum()),
        "laws_in_eval": df["law_id"].nunique(),
    })
    cols = ["qa_id", "question", "law_id", "law_title", "article_no", "clause_no", "article_key",
            "cited_name", "cited_year", "ref", "area", "published_date", "split"]
    return df[cols].reset_index(drop=True), st


# ---------------------------------------------------------------- integrity
def _core(title: str) -> str:
    t = unicodedata.normalize("NFC", title).lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"[^\w\s]", " ", t)
    t = re.sub(r"^\s*(?:bộ luật|luật)\s+", "", re.sub(r"\s+", " ", t).strip())
    return t.strip()


def title_override_report(active: pd.DataFrame, overrides: dict[str, str]) -> pd.DataFrame:
    """Với mỗi tiêu đề sai đã sửa: tiêu đề cũ là luật nào, kho đã có bản đúng của luật đó chưa."""
    rows = []
    for law_id in overrides:
        r = active[active["id"] == law_id]
        if r.empty:
            continue
        r = r.iloc[0]
        old, year = str(r["title_original"]), r["year"]
        same = active[(active["title"].map(_core) == _core(old)) & (active["id"] != law_id)]
        found = ", ".join(f"{i} ({y})" for i, y in zip(same["id"], same["year"]))
        if same.empty:
            status = "THIẾU — kho không có văn bản nào tên này"
        elif "sửa đổi" in old.lower() and not (same["year"] >= year).any():
            status = f"THIẾU bản sửa đổi {year} — kho chỉ có: {found}"
        else:
            status = f"đã có: {found}"
        rows.append({"id": law_id, "tiêu đề cũ (sai)": old, "tiêu đề mới (từ thân văn bản)": r["title"],
                     "luật mang tiêu đề cũ trong kho": status})
    return pd.DataFrame(rows)


def check_integrity(active: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    """Dừng build nếu còn văn bản đang dùng trùng nội dung, hoặc Luật Dân số không đúng 1 bản."""
    dups = duplicate_groups(active)
    if dups:
        raise ValueError(f"Văn bản đang dùng có nội dung trùng nhau: {dups}")
    n_danso = count_declaring(active, "113/2025/QH15")
    if n_danso != 1:
        raise ValueError(f"Luật Dân số 113/2025/QH15 xuất hiện {n_danso} lần trong kho (cần đúng 1)")
    tor = title_override_report(active, cfg.get("title_overrides") or {})
    missing = tor[tor["luật mang tiêu đề cũ trong kho"].str.startswith("THIẾU")] if len(tor) else tor
    return {"title_overrides": tor, "n_danso": n_danso, "dup_groups": dups,
            "summary": f"không có văn bản trùng nội dung; Luật Dân số 113/2025/QH15: {n_danso} bản; "
                       f"{len(tor)} tiêu đề đã sửa, {len(missing)} luật mang tiêu đề cũ đang thiếu"}


# ---------------------------------------------------------------- report
def _md_table(s: pd.Series | pd.DataFrame, name: str = "", value: str = "count") -> str:
    df = s.to_frame(value) if isinstance(s, pd.Series) else s
    cols = [name or (df.index.name or "")] + list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for idx, row in df.iterrows():
        lines.append("| " + " | ".join([str(idx)] + [str(v) for v in row.values]) + " |")
    return "\n".join(lines)


def _pct(s: pd.Series) -> pd.Series:
    q = s.quantile([0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).round(0).astype(int)
    q.index = ["p5", "p25", "p50", "p75", "p95", "p99"]
    return pd.concat([q, pd.Series({"mean": int(round(s.mean())), "max": int(s.max())})])


def write_report(laws: pd.DataFrame, chunks: pd.DataFrame, qa: pd.DataFrame,
                 cit_stats: dict[str, int], eval_df: pd.DataFrame, eval_stats: dict[str, Any],
                 integrity: dict[str, Any]) -> str:
    c = load_config()["data"]
    ans_chars = qa["answer"].fillna("").str.len()
    ans_words = qa["answer"].fillna("").str.split().str.len()
    q_words = qa["question"].fillna("").str.split().str.len()
    low_cov = laws[(laws["max_article_in_text"] > 0)
                   & (laws["n_articles"].fillna(0) < 0.9 * laws["max_article_in_text"])]
    ads = qa["content_flag_summary"].map(lambda d: bool(d and d.get("has_ad")))
    mism = laws[laws["status"] == "mismatch"].set_index("id")
    mism = mism.assign(loai_qua_config=mism["excluded"].map({True: "có", False: "KHÔNG"}))
    sups = laws[laws["source"] != f"{c['laws_dataset']}:{c['laws_split']}"].set_index("id")
    excl = laws[laws["excluded"]].set_index("id")
    tor = integrity["title_overrides"]
    parts = [
        "# Thống kê dữ liệu (Giai đoạn 1)\n",
        f"## 1. Kho luật `{c['laws_dataset']}` split `{c['laws_split']}`\n",
        f"- Số văn bản: **{len(laws)}** — dùng: {int((~laws['excluded']).sum())} — "
        f"loại qua config: {int(laws['excluded'].sum())}",
        f"- Số điều: **{chunks.groupby(['law_id', 'article_no']).ngroups:,}** — "
        f"số chunk (khoản): **{len(chunks):,}** — chunk không có khoản: {chunks['clause_no'].isna().mean():.1%}",
        f"- Kiểm tra toàn vẹn: {integrity['summary']}",
        "\n### Văn bản bổ sung/thay thế từ nguồn khác\n",
        "Thứ tự nguồn đã thử: UTS_VLC split 2021 → 2023 → `tmquan/thuvienphapluat-vn-vbpl`. Điều kiện đạt "
        "(build kiểm tra lại mỗi lần): có số hiệu trong nội dung, đủ Điều 1..N liên tục, đủ số chương, "
        "Điều 1 đúng tiêu đề.\n",
        _md_table(sups[["title", "source", "n_articles", "n_chunks", "effective_date"]], "id")
        if len(sups) else "(không có)",
        "\n### Tiêu đề sai đã sửa (title_overrides)\n",
        "Số hiệu khớp nội dung nhưng tiêu đề trong dataset là tên luật khác. Tiêu đề mới lấy từ câu "
        "\"Quốc hội ban hành ...\" trong chính văn bản (build kiểm tra lại). Cột cuối: luật mang tiêu đề cũ "
        "đã có bản đúng trong kho chưa.\n",
        _md_table(tor.set_index("id")) if len(tor) else "(không có)",
        "\n### Văn bản bị loại vì chưa tìm được bản đúng\n",
        _md_table(excl[["title", "reason"]], "id") if len(excl) else "(không có)",
        "\n### Kiểm tra số hiệu / tiêu đề so với nội dung\n",
        "So số hiệu và tên ở tiêu đề/metadata với ~2.000 ký tự đầu của phần thân văn bản "
        "(bỏ khối metadata `**Số hiệu:**`). Tiêu chí: số hiệu tự khai (`Luật số:`, `Số:`) khác id; "
        "không thấy cả số hiệu lẫn tên luật; tiêu đề khác tên luật trong câu \"ban hành\"; "
        "nội dung trùng hệt văn bản khác đang dùng. (Kiểm tra sau khi đã áp dụng bổ sung và sửa tiêu đề.)\n",
        f"Kết quả: **{len(laws) - len(mism)} khớp**, **{len(mism)} không khớp**.\n",
        _md_table(mism[["title", "body_says", "reason", "loai_qua_config"]], "id")
        if len(mism) else "(không có)",
        "\n### Theo loại văn bản\n", _md_table(laws["type"].value_counts(), "type"),
        "\n### Theo năm ban hành\n", _md_table(laws["year"].value_counts().sort_index(), "năm"),
        "\n### Độ dài chunk (ký tự)\n", _md_table(_pct(chunks["text"].str.len()), "thống kê", "ký tự"),
        f"\n### Văn bản tách được < 90% số điều ({len(low_cov)})\n",
        "Phần lớn là luật sửa đổi (các điều nằm trong phần trích dẫn) hoặc văn bản bị mất chữ trong dataset.\n",
        _md_table(low_cov.set_index("id")[["title", "max_article_in_text", "n_articles"]], "id"),
        f"\n## 2. Hỏi đáp `{c['qa_dataset']}` config `{c['qa_config']}`\n",
        f"- Số dòng: **{len(qa):,}** — câu hỏi khác nhau: {qa['question'].str.lower().str.strip().nunique():,}",
        f"- Dòng bị gắn cờ quảng cáo (has_ad): {ads.mean():.1%}",
        f"- Dòng không có trích dẫn nào: {(qa['num_citations'] == 0).mean():.1%}",
        "\n### Theo lĩnh vực (area)\n",
        _md_table(qa["area"].fillna("(trống)").value_counts(), "area"),
        "\n### Theo năm đăng\n", _md_table(qa["published_year"].value_counts().sort_index(), "năm"),
        "\n### Độ dài câu trả lời\n",
        _md_table(pd.DataFrame({"ký tự": _pct(ans_chars), "từ": _pct(ans_words),
                                "từ (câu hỏi)": _pct(q_words)}), "thống kê"),
        "\n## 3. Bộ đánh giá (question → điều luật)\n",
        "### Phễu ghép trích dẫn\n",
        _md_table(pd.Series({**cit_stats, **{k: v for k, v in eval_stats.items()
                                             if k.startswith(("pairs_", "clause_", "questions_b",
                                                              "questions_a"))}}), "bước", "số lượng"),
        "\n### Tách train/test theo điều luật\n",
        _md_table(pd.Series({k: v for k, v in eval_stats.items() if k.startswith(
            ("articles_", "questions_train", "questions_test", "pairs_train", "pairs_test", "laws_"))}),
            "chỉ số", "giá trị"),
        "\n### Câu hỏi theo lĩnh vực trong bộ đánh giá (train + test)\n",
        _md_table(eval_df.drop_duplicates("qa_id")["area"].value_counts().head(15),
                  "area", "số câu hỏi"),
        "\n### Văn bản được trích nhiều nhất trong bộ đánh giá\n",
        _md_table(eval_df.drop_duplicates(["qa_id", "law_id"])["law_title"].value_counts().head(20),
                  "văn bản", "số câu hỏi"),
        "\n### Lĩnh vực trong tập test\n",
        _md_table(eval_df[eval_df["split"] == "test"].drop_duplicates("qa_id")["area"]
                  .value_counts().head(15), "area", "số câu hỏi"),
        "",
    ]
    return "\n".join(parts)


# ---------------------------------------------------------------- main
def main() -> int:
    cfg = load_config()["data"]
    out_dir = resolve_path("processed_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    outs = cfg["outputs"]

    print("[1/5] Tải kho luật + kiểm tra số hiệu/tiêu đề...")
    laws_raw = load_laws()
    laws_raw["max_article_in_text"] = article_coverage(laws_raw)
    val = validate_laws(laws_raw)
    laws_raw = laws_raw.merge(val[["id", "status", "reason", "body_says"]], on="id", how="left")
    unhandled = laws_raw[(laws_raw["status"] == "mismatch") & ~laws_raw["excluded"]]
    print(f"      {len(laws_raw)} văn bản, {int((val['status'] == 'mismatch').sum())} không khớp, "
          f"{int(laws_raw['excluded'].sum())} bị loại qua config")
    if len(unhandled):
        print(f"      CẢNH BÁO: {len(unhandled)} văn bản không khớp nhưng CHƯA loại trong config: "
              f"{unhandled['id'].tolist()}")
    integrity = check_integrity(laws_raw[~laws_raw["excluded"]], cfg)
    print(f"      {integrity['summary']}")

    print("[2/5] Tách chunk Chương > Điều > Khoản...")
    chunks, laws = build_chunks(laws_raw, cfg["max_intro_chars"])
    print(f"      {len(chunks):,} chunk, {chunks.groupby(['law_id', 'article_no']).ngroups:,} điều")

    print("[3/5] Tải bộ hỏi đáp...")
    qa = load_hdpl()
    print(f"      {len(qa):,} dòng")

    print("[4/5] Ghép trích dẫn với kho luật...")
    index = LawIndex.build(laws_raw[~laws_raw["excluded"]], cfg["name_aliases"])
    pairs, cit_stats = extract_pairs(qa, index, cfg["name_aliases"])
    eval_df, eval_stats = build_eval(qa, pairs, chunks, laws, cfg)
    print(f"      {cit_stats}\n      {eval_stats}")

    print("[5/5] Ghi file...")
    laws.to_parquet(out_dir / outs["laws"], index=False)
    chunks.to_parquet(out_dir / outs["chunks"], index=False)
    qa.to_parquet(out_dir / outs["qa"], index=False)
    eval_df.to_parquet(out_dir / outs["eval_pairs"], index=False)
    rep_dir = resolve_path("reports_dir")
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / outs["stats_report"]).write_text(
        write_report(laws, chunks, qa, cit_stats, eval_df, eval_stats, integrity), encoding="utf-8")
    for k in ("laws", "chunks", "qa", "eval_pairs"):
        p = out_dir / outs[k]
        print(f"      {p.relative_to(out_dir.parents[1])}  {p.stat().st_size / 1e6:.1f} MB")
    print(f"      reports/{outs['stats_report']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
