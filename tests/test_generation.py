"""Test phần sinh câu trả lời (không gọi LLM, không cần dữ liệu đã build)."""
from __future__ import annotations

import sys
import types

import pandas as pd
import pytest

from src.generation.answer import answer, build_context, context_articles
from src.generation.citation_check import check_citations, extract_citations

BLLD = "Bộ luật Lao động"


def _row(law_id, title, year, art, art_title, clause, text):
    return {"law_id": law_id, "law_title": title, "law_year": year, "article_no": art,
            "article_title": art_title, "clause_no": clause, "text": text,
            "article_key": f"{law_id}#{art}"}


@pytest.fixture()
def chunks() -> pd.DataFrame:
    # 2 điều × 2 khoản, xếp theo thứ tự "được tìm thấy" (khoản 2 của Điều 35 đứng trước khoản 1).
    return pd.DataFrame([
        _row("45/2019/QH14", BLLD, 2019, "35", "Quyền đơn phương chấm dứt hợp đồng lao động của người lao động",
             2, "Người lao động có quyền đơn phương chấm dứt hợp đồng lao động không cần báo trước..."),
        _row("45/2019/QH14", BLLD, 2019, "40", "Nghĩa vụ của người lao động khi đơn phương chấm dứt hợp đồng lao động trái pháp luật",
             1, "Không được trợ cấp thôi việc."),
        _row("45/2019/QH14", BLLD, 2019, "35", "Quyền đơn phương chấm dứt hợp đồng lao động của người lao động",
             1, "Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước..."),
        _row("45/2019/QH14", BLLD, 2019, "40", "Nghĩa vụ của người lao động khi đơn phương chấm dứt hợp đồng lao động trái pháp luật",
             2, "Phải bồi thường cho người sử dụng lao động nửa tháng tiền lương..."),
    ])


def test_build_context_groups_by_article(chunks):
    ctx = build_context(chunks)
    assert ctx.startswith("<ngu_canh>") and ctx.endswith("</ngu_canh>")
    # Điều xuất hiện trước trong xếp hạng đứng trước; mỗi điều chỉ một tiêu đề.
    assert ctx.index("Điều 35.") < ctx.index("Điều 40.")
    assert ctx.count("Điều 35.") == 1 and ctx.count("Điều 40.") == 1
    assert f"{BLLD} (45/2019/QH14) – Điều 35." in ctx
    # Các khoản trong một điều xếp theo số khoản, không theo thứ tự tìm thấy.
    assert ctx.index("Khoản 1. Người lao động có quyền") < ctx.index("Khoản 2. Người lao động có quyền")


def test_build_context_max_articles(chunks):
    arts = context_articles(chunks, max_articles=1)
    assert [a["article_no"] for a in arts] == ["35"]
    assert arts[0]["clauses"] == [1, 2]
    assert "Điều 40" not in build_context(chunks, max_articles=1)


def test_context_expands_from_all_chunks(chunks):
    found = chunks.iloc[[0]]  # chỉ tìm thấy khoản 2 của Điều 35
    assert context_articles(found)[0]["clauses"] == [2]
    assert context_articles(found, all_chunks=chunks)[0]["clauses"] == [1, 2]


def test_build_context_empty():
    assert build_context(pd.DataFrame(columns=["law_id", "article_no", "clause_no", "text"])) == \
        "<ngu_canh>\n\n</ngu_canh>"


def test_extract_citations_variants():
    cits = extract_citations(
        "A [Điều 35, Khoản 1, Bộ luật Lao động 2019]. B [Điều 40, Bộ luật Lao động; "
        "Điều 36, Khoản 2, Điểm a, Bộ luật Lao động]. [không phải trích dẫn]")
    assert [(c.article_no, c.clause_no, c.point, c.year) for c in cits] == [
        ("35", 1, None, 2019), ("40", None, None, None), ("36", 2, "a", None)]


def test_check_citations_one_valid_one_invalid(chunks):
    arts = context_articles(chunks)
    text = ("Bạn được nghỉ không cần báo trước [Điều 35, Khoản 2, Bộ luật Lao động 2019]. "
            "Nhưng phải bồi thường [Điều 41, Khoản 1, Bộ luật Lao động].")
    bad = check_citations(text, arts, aliases={})
    assert len(bad) == 1
    assert bad[0]["article_no"] == "41" and bad[0]["reason"] == "điều không có trong ngữ cảnh"


@pytest.mark.parametrize("cite, reason", [
    ("[Điều 35, Khoản 9, Bộ luật Lao động]", "khoản không có trong ngữ cảnh"),
    ("[Điều 35, Khoản 1, Bộ luật Lao động 2012]", "sai năm ban hành"),
    ("[Điều 35, Khoản 1, Bộ luật Dân sự 2015]", "văn bản không có trong ngữ cảnh"),
])
def test_check_citations_reasons(chunks, cite, reason):
    bad = check_citations(f"Câu trả lời {cite}.", context_articles(chunks), aliases={})
    assert [b["reason"] for b in bad] == [reason]


def test_check_citations_alias_and_law_id(chunks):
    arts = context_articles(chunks)
    text = "[Điều 40, Khoản 2, BLLĐ] và [Điều 35, Khoản 1, Bộ luật số 45/2019/QH14]"
    assert check_citations(text, arts, aliases={"blld": "lao động"}) == []


class _FakeRetriever:
    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, query, method="bm25", k=10):
        return self.chunks.head(k)


def _fake_llm(monkeypatch, fn):
    # Thay cả module src.llm.client để test không cần openai/httpx hay API key.
    mod = types.ModuleType("src.llm.client")
    mod.call_llm = fn
    monkeypatch.setitem(sys.modules, "src.llm.client", mod)


def test_answer_dry_run_does_not_call_llm(chunks, monkeypatch):
    _fake_llm(monkeypatch, lambda *a, **k: pytest.fail("dry-run không được gọi LLM"))
    res = answer("Nghỉ việc không báo trước có được trả lương không?", "bm25", dry_run=True,
                 retriever=_FakeRetriever(chunks))
    assert res["answer"] is None and res["invalid_citations"] == []
    assert "<ngu_canh>" in res["user_input"] and "Câu hỏi: Nghỉ việc" in res["user_input"]
    assert [a["article_no"] for a in res["articles"]] == ["35", "40"]


def test_answer_checks_citations(chunks, monkeypatch):
    fake = {"text": "Trả lời [Điều 35, Khoản 1, Bộ luật Lao động] [Điều 99, Bộ luật Lao động]",
            "usage": {"input_tokens": 10, "output_tokens": 5}, "model": "fake",
            "cost_usd": 0.0, "cached": False}
    _fake_llm(monkeypatch, lambda *a, **k: fake)
    res = answer("câu hỏi", "bm25", retriever=_FakeRetriever(chunks))
    assert res["answer"] == fake["text"]
    assert [c["article_no"] for c in res["invalid_citations"]] == ["99"]


def test_citation_year_inside_law_number_is_ignored():
    # Luật sửa đổi ghi số hiệu của luật được sửa trong tên: năm 2015 trong "100/2015/QH13" không phải năm ban hành.
    title = "Luật Sửa đổi, bổ sung một số điều của Bộ luật Hình sự số 100/2015/QH13"
    art = {"law_id": "12/2017/QH14", "law_title": title, "law_year": 2017, "article_no": "1", "clauses": []}
    (c,) = extract_citations(f"[Điều 1, {title}]")
    assert c.year is None
    assert check_citations(f"Theo [Điều 1, {title}].", [art]) == []
    (c,) = extract_citations("[Điều 1, Bộ luật Lao động 2019]")
    assert c.year == 2019


def test_citation_law_name_with_line_break():
    title = "LUẬT\nSỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU\nCỦA LUẬT TỔ CHỨC VIỆN KIỂM SÁT NHÂN DÂN"
    rows = pd.DataFrame([_row("82/2025/QH15", title, 2025, "1", "Sửa đổi", None, "Nội dung.")])
    (art,) = context_articles(rows)
    assert "\n" not in art["law_title"]
    (c,) = extract_citations(f"[Điều 1, {title}]")
    assert check_citations(f"Theo [Điều 1, {title}].", [art]) == []
