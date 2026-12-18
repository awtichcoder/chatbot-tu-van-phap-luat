"""Sinh câu trả lời có trích dẫn: truy xuất -> gộp về cấp điều -> <ngu_canh> -> LLM -> kiểm tra trích dẫn.

Dùng:
    python -m src.generation.answer "câu hỏi" [--method bm25] [--dry-run]

--dry-run chỉ in prompt và danh sách điều đã lấy, không gọi LLM (chạy được khi chưa có API key).
Tham số mặc định nằm trong config.yaml, mục generation.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from typing import Any

import pandas as pd

from src.config import load_config
from src.generation.citation_check import check_citations

__all__ = ["build_context", "context_articles", "build_user_input", "answer"]


def _clause_sort_key(v: Any) -> int:
    # Đoạn mở đầu của điều (clause_no rỗng) đứng trước khoản 1.
    return -1 if v is None or pd.isna(v) else int(v)


def _article_key(r: pd.Series) -> str:
    return r["article_key"] if "article_key" in r and pd.notna(r["article_key"]) \
        else f"{r['law_id']}#{r['article_no']}"


def context_articles(rows: pd.DataFrame, max_articles: int = 5,
                     all_chunks: pd.DataFrame | None = None,
                     max_chars_per_article: int | None = None) -> list[dict[str, Any]]:
    """Gộp các chunk đã xếp hạng về cấp điều (giữ thứ tự xuất hiện đầu tiên), lấy tối đa max_articles điều.

    all_chunks: nếu truyền vào, mỗi điều lấy đủ mọi khoản từ bảng này thay vì chỉ các khoản được tìm thấy.
    Mỗi phần tử: article_key, law_id, law_title, law_year, article_no, article_title, clauses, text.
    """
    if rows.empty:
        return []
    rows = rows.copy()
    rows["_key"] = rows.apply(_article_key, axis=1)
    order = list(dict.fromkeys(rows["_key"]))[:max_articles]
    source = rows
    if all_chunks is not None:
        source = all_chunks.copy()
        source["_key"] = source.apply(_article_key, axis=1) if "article_key" not in source \
            else source["article_key"]
        source = source[source["_key"].isin(order)]
    out: list[dict[str, Any]] = []
    for key in order:
        part = source[source["_key"] == key].drop_duplicates(subset=["clause_no", "text"])
        if part.empty:  # all_chunks không chứa điều này -> dùng lại chunk đã tìm thấy
            part = rows[rows["_key"] == key]
        part = part.assign(_o=part["clause_no"].map(_clause_sort_key)).sort_values("_o")
        first = part.iloc[0]
        lines: list[str] = []
        for r in part.itertuples(index=False):
            no = _clause_sort_key(r.clause_no)
            lines.append(r.text if no < 0 else f"Khoản {no}. {r.text}")
        text = "\n".join(lines)
        if max_chars_per_article and len(text) > max_chars_per_article:
            text = text[:max_chars_per_article].rstrip() + " […]"
        year = first.get("law_year")
        out.append({
            "article_key": f"{first['law_id']}#{first['article_no']}",
            "law_id": str(first["law_id"]), "law_title": " ".join(str(first["law_title"]).split()),
            "law_year": int(year) if year is not None and pd.notna(year) else None,
            "article_no": str(first["article_no"]), "article_title": str(first.get("article_title") or ""),
            "clauses": [int(c) for c in part["clause_no"] if c is not None and pd.notna(c)],
            "text": text,
        })
    return out


def format_context(articles: list[dict[str, Any]]) -> str:
    blocks = []
    for a in articles:
        head = f"{a['law_title']} ({a['law_id']}) – Điều {a['article_no']}. {a['article_title']}".rstrip(". ")
        blocks.append(f"{head}\n{a['text']}")
    return "<ngu_canh>\n" + "\n\n".join(blocks) + "\n</ngu_canh>"


def build_context(rows: pd.DataFrame, max_articles: int = 5,
                  all_chunks: pd.DataFrame | None = None,
                  max_chars_per_article: int | None = None) -> str:
    """Chuỗi <ngu_canh>...</ngu_canh> gồm tối đa max_articles điều luật lấy từ các chunk đã xếp hạng."""
    return format_context(context_articles(rows, max_articles, all_chunks, max_chars_per_article))


def build_user_input(question: str, context: str) -> str:
    return f"Câu hỏi: {question.strip()}\n\n{context}"


def answer(question: str, method: str | None = None, *, dry_run: bool = False,
           retriever: Any = None) -> dict[str, Any]:
    """Trả lời câu hỏi. Trả về dict(answer, articles, usage, invalid_citations, user_input).

    dry_run=True: không gọi LLM, answer = None (dùng để xem prompt và ngữ cảnh).
    method=None: dùng generation.method; nếu đó là dense/hybrid mà máy chưa có faiss.index hoặc thư viện
    dense (hoặc retriever chỉ có BM25), quay về bm25, cảnh báo và ghi lý do vào result["method_note"].
    """
    g = load_config()["generation"]
    note = ""
    if not method:
        from src.retrieval.availability import resolve_default_method

        method, note = resolve_default_method(bm25_only=getattr(retriever, "bm25_only", False))
        if note:
            warnings.warn(note, RuntimeWarning, stacklevel=2)
    if retriever is None:
        from src.retrieval.pipeline import Retriever

        retriever = Retriever()
    rows = retriever.search(question, method=method, k=g["k_chunks"])
    articles = context_articles(rows, g["max_articles"],
                                retriever.chunks if g.get("expand_articles") else None,
                                g.get("max_chars_per_article"))
    user_input = build_user_input(question, format_context(articles))
    result: dict[str, Any] = {"question": question, "method": method, "method_note": note, "articles": articles,
                              "user_input": user_input, "answer": None, "usage": None,
                              "invalid_citations": []}
    if dry_run:
        return result
    from src.llm.client import call_llm

    r = call_llm(g["prompt_file"], user_input, effort=g["effort"])
    result.update(answer=r["text"], usage={**r["usage"], "model": r["model"],
                                           "cost_usd": r["cost_usd"], "cached": r["cached"]},
                  invalid_citations=check_citations(r["text"], articles))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Trả lời câu hỏi pháp luật có trích dẫn.")
    ap.add_argument("question")
    ap.add_argument("--method", default=None, help="bm25 | dense | hybrid | hybrid_rerank")
    ap.add_argument("--dry-run", action="store_true", help="chỉ in prompt và các điều đã lấy, không gọi LLM")
    ap.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    a = ap.parse_args(argv)
    res = answer(a.question, a.method, dry_run=a.dry_run)
    if a.json:
        print(json.dumps({k: v for k, v in res.items() if k != "user_input" or a.dry_run},
                         ensure_ascii=False, indent=2))
        return 0
    if res["method_note"]:
        print("CẢNH BÁO: " + res["method_note"], file=sys.stderr)
    print(f"Phương pháp: {res['method']}. Điều luật đưa vào ngữ cảnh:")
    for i, art in enumerate(res["articles"], 1):
        print(f"  {i}. {art['law_title']} – Điều {art['article_no']}. {art['article_title']}")
    if a.dry_run:
        print("\n===== PROMPT (user input) =====\n" + res["user_input"])
        return 0
    print("\n===== TRẢ LỜI =====\n" + res["answer"])
    if res["invalid_citations"]:
        print("\nCẢNH BÁO: trích dẫn không khớp ngữ cảnh:")
        for c in res["invalid_citations"]:
            print(f"  {c['raw']}: {c['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
