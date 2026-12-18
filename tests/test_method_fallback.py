"""generation.method mặc định là hybrid; máy thiếu faiss.index / thư viện dense thì tự quay về bm25."""
from __future__ import annotations

import pytest

import src.eval.answer_eval as ae
from src.generation.answer import answer
from src.retrieval.availability import dense_unavailable_reason, resolve_default_method
from src.ui import logic


def test_config_default_is_hybrid():
    from src.config import load_config

    assert load_config()["generation"]["method"] == "hybrid"


def test_dense_unavailable_reason(tmp_path):
    f = tmp_path / "faiss.index"
    r = dense_unavailable_reason(f, ["sentence_transformers", "faiss"])
    assert "sentence-transformers, faiss-cpu" in r and "faiss.index" in r
    assert "sentence-transformers" not in dense_unavailable_reason(f, [])
    f.write_bytes(b"x")
    assert dense_unavailable_reason(f, []) == ""


def test_resolve_default_method(tmp_path):
    f = tmp_path / "faiss.index"
    m, note = resolve_default_method(faiss_path=f, missing_libs=[])
    assert m == "bm25" and "'hybrid'" in note and "faiss.index" in note
    f.write_bytes(b"x")
    assert resolve_default_method(faiss_path=f, missing_libs=[]) == ("hybrid", "")
    m, note = resolve_default_method(bm25_only=True, faiss_path=f, missing_libs=[])
    assert m == "bm25" and "Dữ liệu mẫu" in note


class _Rec:
    """Retriever giả ghi lại phương pháp được gọi."""

    def __init__(self, chunks, bm25_only=False):
        self.chunks, self.seen = chunks, []
        if bm25_only:
            self.bm25_only = True

    def search(self, query, method="bm25", k=10):
        self.seen.append(method)
        return self.chunks.head(k)


@pytest.fixture(scope="module")
def chunks():
    return ae.load_sample()[0]


def test_answer_default_falls_back_to_bm25(chunks):
    r = _Rec(chunks, bm25_only=True)
    with pytest.warns(RuntimeWarning, match="Đang dùng 'bm25'"):
        res = answer("Nghỉ việc không báo trước?", dry_run=True, retriever=r)
    assert res["method"] == "bm25" and r.seen == ["bm25"] and "Dữ liệu mẫu" in res["method_note"]


def test_answer_explicit_method_kept(chunks):
    r = _Rec(chunks, bm25_only=True)
    res = answer("Nghỉ việc không báo trước?", "hybrid", dry_run=True, retriever=r)
    assert res["method"] == "hybrid" and r.seen == ["hybrid"] and res["method_note"] == ""


def test_choose_method(tmp_path):
    f = tmp_path / "faiss.index"
    m, note = ae.choose_method(None, faiss_path=f, missing_libs=[])
    assert m == "bm25" and "faiss.index" in note
    m, note = ae.choose_method("hybrid", faiss_path=f, missing_libs=[])
    assert m is None and "--method hybrid" in note
    assert ae.choose_method("bm25", faiss_path=f, missing_libs=[]) == ("bm25", "")
    f.write_bytes(b"x")
    assert ae.choose_method(None, faiss_path=f, missing_libs=[]) == ("hybrid", "")
    assert ae.choose_method("hybrid_rerank", faiss_path=f, missing_libs=[]) == ("hybrid_rerank", "")
    assert ae.choose_method(None, sample=True, faiss_path=f, missing_libs=[])[0] == "bm25"
    assert ae.choose_method("dense", sample=True, faiss_path=f, missing_libs=[])[0] is None


def test_main_sample_records_real_method(tmp_path, capsys):
    pytest.importorskip("underthesea")
    pytest.importorskip("rank_bm25")
    assert ae.main(["--sample", "--dry-run", "--max-questions", "2", "--out-dir", str(tmp_path)]) == 0
    rep = (tmp_path / "answer_eval.md").read_text(encoding="utf-8")
    assert "phương pháp truy xuất: `bm25`" in rep and "Lưu ý phương pháp" in rep and "Dữ liệu mẫu" in rep
    assert "CẢNH BÁO" in capsys.readouterr().err


def test_main_explicit_dense_on_sample_stops_early(tmp_path, capsys):
    assert ae.main(["--sample", "--dry-run", "--method", "hybrid", "--out-dir", str(tmp_path)]) == 2
    assert "LỖI" in capsys.readouterr().err and not (tmp_path / "answer_eval.md").exists()


def test_ask_default_uses_bm25_on_sample(chunks):
    r = _Rec(chunks, bm25_only=True)
    res = logic.ask("Nghỉ việc không báo trước?", r, use_llm=False)
    assert res.method == "bm25" and r.seen == ["bm25"]


def test_report_shows_method_note():
    import pandas as pd

    df = pd.DataFrame([{"qa_id": "x", "question": "q", "gold": ["a#1"], "context_articles": ["a#1"],
                        "n_articles": 1, "context_hit": True, "context_recall": 1.0}])
    meta = {"sample": False, "method": "bm25", "method_note": "generation.method là 'hybrid' nhưng chưa dùng được",
            "dry_run": True, "judge": False, "time": "t"}
    rep = ae.write_report(ae.summarize(df), df, meta)
    assert "phương pháp truy xuất: `bm25`" in rep and "**Lưu ý phương pháp:** generation.method" in rep
    assert "Lưu ý phương pháp" not in ae.write_report(ae.summarize(df), df, {**meta, "method_note": ""})
