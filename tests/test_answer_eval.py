"""Test đánh giá câu trả lời trên DỮ LIỆU MẪU (không gọi LLM thật, không cần tải kho luật)."""
from __future__ import annotations

import json
import sys
import types

import pandas as pd
import pytest

import src.eval.answer_eval as ae
from src.generation.answer import context_articles

GOLD_LAO_DONG = ["45/2019/QH14#35", "45/2019/QH14#40"]


@pytest.fixture(scope="module")
def sample():
    return ae.load_sample()


def _fake_llm(monkeypatch, answer_text, judge_text):
    calls = []

    def call_llm(prompt_file, user_input, effort="low", json_mode=False, **kw):
        calls.append(prompt_file)
        text = judge_text if prompt_file == "judge.txt" else answer_text
        return {"text": text, "usage": {"input_tokens": 1, "output_tokens": 1}, "model": "fake",
                "cost_usd": 0.001, "cached": False}

    mod = types.ModuleType("src.llm.client")
    mod.call_llm = call_llm
    monkeypatch.setitem(sys.modules, "src.llm.client", mod)
    return calls


def test_load_sample(sample):
    chunks, qs = sample
    assert len(qs) == 8 and qs["qa_id"].str.startswith("mau-").all()
    assert set(k for g in qs["gold"] for k in g) <= set(chunks["article_key"])
    row = chunks[(chunks["article_key"] == "45/2019/QH14#35") & (chunks["clause_no"] == 2)].iloc[0]
    assert row["embed_text"].startswith("Bộ luật Lao động – Điều 35. ") and "– Khoản 2\n" in row["embed_text"]
    # Điều không chia khoản (BLDS Điều 429) không có "Khoản" trong tiêu đề.
    assert "Khoản" not in chunks[chunks["article_key"] == "91/2015/QH13#429"].iloc[0]["embed_text"].split("\n")[0]


def test_context_scores(sample):
    chunks, _ = sample
    arts = context_articles(chunks[chunks["article_key"] == "45/2019/QH14#35"])
    s = ae.context_scores(arts, GOLD_LAO_DONG)
    assert s == {"n_articles": 1, "context_hit": True, "context_recall": 0.5}
    assert ae.context_scores([], GOLD_LAO_DONG)["context_hit"] is False


def test_answer_scores(sample):
    chunks, _ = sample
    arts = context_articles(chunks[chunks["law_id"] == "45/2019/QH14"], max_articles=5)
    good = "Phải bồi thường [Điều 40, Khoản 2, Bộ luật Lao động]."
    s = ae.answer_scores(good, arts, GOLD_LAO_DONG, aliases={})
    assert s == {"n_citations": 1, "n_invalid_citations": 0, "has_citation": True, "citation_ok": True,
                 "cited_gold": True, "refusal": False}
    bad = "Xem [Điều 113, Khoản 1, Bộ luật Lao động] và [Điều 999, Bộ luật Lao động]."
    s = ae.answer_scores(bad, arts, GOLD_LAO_DONG, aliases={})
    assert (s["citation_ok"], s["cited_gold"], s["n_invalid_citations"]) == (False, False, 1)
    s = ae.answer_scores("Tôi chưa tìm thấy quy định đủ để trả lời câu hỏi này.", arts, GOLD_LAO_DONG)
    assert s["refusal"] and not s["has_citation"] and not s["citation_ok"]


def test_parse_judge():
    d = ae.parse_judge('```json\n{"bam_nguon":5,"trich_dan_dung":4,"dung_trong_tam":5,"day_du":3,'
                       '"de_hieu":9,"hallucinations":["x", ""],"nhan_xet":"ổn"}\n```')
    assert d["judge_bam_nguon"] == 5 and d["judge_day_du"] == 3
    assert pd.isna(d["judge_de_hieu"])  # ngoài thang 1–5 -> bỏ
    assert d["judge_hallucinations"] == 1 and d["judge_note"] == "ổn"
    assert ae.parse_judge("không phải JSON") == {"judge_error": "không đọc được JSON"}


def test_evaluate_dry_run_on_sample(sample, monkeypatch):
    pytest.importorskip("underthesea")
    pytest.importorskip("rank_bm25")
    _fake_llm(monkeypatch, "x", "x")
    sys.modules["src.llm.client"].call_llm = lambda *a, **k: pytest.fail("dry-run không được gọi LLM")
    chunks, qs = sample
    df = ae.evaluate(qs, ae.sample_retriever(chunks), dry_run=True)
    assert len(df) == 8 and "error" not in df
    assert df["context_hit"].all()
    s = ae.summarize(df)
    assert s["n_questions"] == 8 and s["context_hit"] == 1.0 and s["citation_ok"] is None


def test_evaluate_with_fake_llm(sample, monkeypatch):
    pytest.importorskip("underthesea")
    pytest.importorskip("rank_bm25")
    chunks, qs = sample
    judge = json.dumps({"bam_nguon": 4, "trich_dan_dung": 5, "dung_trong_tam": 4, "day_du": 3,
                        "de_hieu": 5, "hallucinations": [], "nhan_xet": "ok"})
    calls = _fake_llm(monkeypatch, "Bồi thường nửa tháng lương [Điều 40, Khoản 2, Bộ luật Lao động 2019].", judge)
    df = ae.evaluate(qs.head(2), ae.sample_retriever(chunks), aliases={})
    assert calls == ["answer.txt", "judge.txt"] * 2
    assert df["citation_ok"].all()
    assert df["cited_gold"].tolist() == [True, False]  # câu 2 chỉ có gold Điều 35
    s = ae.summarize(df)
    assert s["judge_day_du"] == 3.0 and s["cost_usd"] == pytest.approx(0.004)
    rep = ae.write_report(s, df, {"sample": True, "method": "bm25", "dry_run": False, "judge": True,
                                  "time": "t"})
    assert "DỮ LIỆU MẪU" in rep and "LLM-judge" in rep and "| day_du | 3.00 |" in rep


def test_evaluate_records_llm_error(sample, monkeypatch):
    chunks, qs = sample

    class Boom:
        chunks = None

        def search(self, *a, **k):
            raise RuntimeError("hỏng")

    df = ae.evaluate(qs.head(1), Boom(), dry_run=True)
    assert df["error"].iloc[0].startswith("RuntimeError") and ae.summarize(df)["n_errors"] == 1


def test_main_sample_writes_to_given_dir(tmp_path, monkeypatch):
    pytest.importorskip("underthesea")
    pytest.importorskip("pyarrow")
    real = ae.resolve_path
    monkeypatch.setattr(ae, "resolve_path", lambda k: tmp_path if k == "reports_dir" else real(k))
    assert ae.main(["--sample", "--dry-run", "--max-questions", "3"]) == 0
    rep = (tmp_path / "sample" / "answer_eval.md").read_text(encoding="utf-8")
    assert "DỮ LIỆU MẪU" in rep and "Số câu: 3" in rep
    assert (tmp_path / "sample" / "runs" / "answer_eval_metrics.json").exists()


class FakeRetriever:
    """Trả về chunk Bộ luật Lao động mẫu cho mọi câu (không cần underthesea/BM25)."""

    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, question, method=None, k=30):  # noqa: ARG002
        return self.chunks[self.chunks["law_id"] == "45/2019/QH14"]


def test_evaluate_progress_resume(sample, monkeypatch, tmp_path, capsys):
    chunks, qs = sample
    judge = json.dumps({"bam_nguon": 4, "trich_dan_dung": 4, "dung_trong_tam": 4, "day_du": 4,
                        "de_hieu": 4, "hallucinations": [], "nhan_xet": "ok"})
    calls = _fake_llm(monkeypatch, "Bồi thường [Điều 40, Khoản 2, Bộ luật Lao động].", judge)
    prog = tmp_path / "tiendo" / "answer_eval_progress.jsonl"
    df1 = ae.evaluate(qs.head(3), FakeRetriever(chunks), aliases={}, progress=prog, verbose=True)
    assert len(calls) == 6 and len(prog.read_text(encoding="utf-8").splitlines()) == 3
    assert "[3/3]" in capsys.readouterr().out

    # Mất kết nối giữa lúc ghi: dòng cuối hỏng. Câu 4 đã chạy nhưng bị lỗi -> phải chạy lại.
    with open(prog, "a", encoding="utf-8") as f:
        f.write(json.dumps({"qa_id": qs["qa_id"].iloc[3], "error": "OutOfMemoryError: x"}) + "\n")
        f.write('{"qa_id": "hỏng')
    assert set(ae.load_progress(prog)) == set(qs["qa_id"].head(4))
    calls.clear()
    df2 = ae.evaluate(qs.head(5), FakeRetriever(chunks), aliases={}, progress=prog, verbose=True)
    assert calls == ["answer.txt", "judge.txt"] * 2  # chỉ câu 4 (lỗi) và câu 5 (chưa có)
    assert df2["qa_id"].tolist() == qs["qa_id"].head(5).tolist()
    assert df2.head(3)[["answer", "judge_bam_nguon"]].equals(df1[["answer", "judge_bam_nguon"]])
    assert "error" not in df2 or df2["error"].isna().all()
    s = ae.summarize(df2)
    assert s["n_questions"] == 5 and s["citation_ok"] == 1.0 and s["judge_bam_nguon"] == 4.0
    assert ae.load_progress(prog)[qs["qa_id"].iloc[3]]["citation_ok"] is True  # dòng mới thay dòng lỗi


def test_evaluate_progress_retries_judge_error(sample, monkeypatch, tmp_path):
    chunks, qs = sample
    prog = tmp_path / "p.jsonl"
    calls = _fake_llm(monkeypatch, "Trả lời [Điều 40, Bộ luật Lao động].", "không phải JSON")
    df = ae.evaluate(qs.head(1), FakeRetriever(chunks), aliases={}, progress=prog)
    assert df["judge_error"].iloc[0] == "không đọc được JSON"
    calls.clear()
    ae.evaluate(qs.head(1), FakeRetriever(chunks), aliases={}, progress=prog)
    assert calls == ["answer.txt", "judge.txt"]  # judge lỗi -> chấm lại
    calls.clear()
    ae.evaluate(qs.head(1), FakeRetriever(chunks), aliases={}, progress=prog, judge=False)
    assert calls == []  # không chấm judge thì câu đã có câu trả lời được giữ


def test_report_marks_local_model():
    df = pd.DataFrame([{"qa_id": "a", "question": "q", "gold": ["x#1"], "context_articles": ["x#1"],
                        "context_hit": True, "context_recall": 1.0, "n_articles": 1}])
    meta = {"sample": False, "method": "bm25", "dry_run": False, "judge": True, "time": "t",
            "provider": "hf_local", "model": "Qwen/Qwen2.5-7B-Instruct"}
    rep = ae.write_report(ae.summarize(df), df, meta)
    assert "THAM KHẢO, MODEL NHỎ CHẠY LOCAL" in rep and "`hf_local` / `Qwen/Qwen2.5-7B-Instruct`" in rep
    rep = ae.write_report(ae.summarize(df), df, {**meta, "provider": "openai_compatible", "model": "m"})
    assert "THAM KHẢO" not in rep and "`openai_compatible` / `m`" in rep


def test_main_out_dir_and_provider(tmp_path, monkeypatch):
    pytest.importorskip("underthesea")
    pytest.importorskip("pyarrow")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert ae.main(["--sample", "--dry-run", "--max-questions", "2", "--provider", "hf_local",
                    "--out-dir", str(tmp_path / "local_llm")]) == 0
    import os

    assert os.environ.pop("LLM_PROVIDER") == "hf_local"
    assert (tmp_path / "local_llm" / "answer_eval.md").exists()
    assert (tmp_path / "local_llm" / "runs" / "answer_eval.parquet").exists()
