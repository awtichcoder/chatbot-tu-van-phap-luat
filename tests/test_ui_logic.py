"""Test phần logic của giao diện (src/ui/logic.py) trên DỮ LIỆU MẪU, không cần streamlit, không gọi LLM thật."""
from __future__ import annotations

import sys
import types

import pytest

import src.eval.answer_eval as ae
from src.ui import logic


@pytest.fixture(scope="module")
def chunks():
    return ae.load_sample()[0]


class FakeRetriever:
    """Trả về các chunk của Bộ luật Lao động trong dữ liệu mẫu, đếm số lần tìm."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.calls = 0

    def search(self, query, method="bm25", k=10):
        self.calls += 1
        rows = self.chunks[self.chunks["law_id"] == "45/2019/QH14"].head(k).copy()
        rows["score"] = 1.0
        return rows


def _fake_llm(monkeypatch, text=None, exc=None):
    calls = []

    def call_llm(prompt_file, user_input, effort="low", json_mode=False, **kw):
        calls.append(prompt_file)
        if exc:
            raise exc
        return {"text": text, "usage": {"input_tokens": 10, "output_tokens": 5}, "model": "fake",
                "cost_usd": 0.0, "cached": False}

    mod = types.ModuleType("src.llm.client")
    mod.call_llm = call_llm
    mod.redact = lambda msg, name=None: msg.replace("sk-bimat", "***")
    monkeypatch.setitem(sys.modules, "src.llm.client", mod)
    return calls


def test_parse_app_args():
    assert logic.parse_app_args([]).sample is False
    a = logic.parse_app_args(["--sample", "--dry-run", "--la"])
    assert a.sample and a.dry_run


def test_detect_mode(tmp_path):
    c, b = tmp_path / "chunks.parquet", tmp_path / "bm25.pkl"
    mode, note = logic.detect_mode(paths=(c, b))
    assert mode == logic.SAMPLE and "chunks.parquet" in note and "bm25.pkl" in note
    c.write_bytes(b"x")
    mode, note = logic.detect_mode(paths=(c, b))
    assert mode == logic.SAMPLE and "chunks.parquet" not in note
    b.write_bytes(b"x")
    assert logic.detect_mode(paths=(c, b))[0] == logic.REAL
    assert logic.detect_mode(prefer_sample=True, paths=(c, b))[0] == logic.SAMPLE


def test_real_data_paths_from_config():
    c, b = logic.real_data_paths()
    assert c.name == "chunks.parquet" and b.name == "bm25.pkl"


def test_llm_status_without_key(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr(logic.importlib.util, "find_spec", lambda name: object())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    ok, note = logic.llm_status(tmp_path / ".env")
    assert not ok and "OPENAI_API_KEY" in note


def test_llm_status_with_key_never_shows_key(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr(logic.importlib.util, "find_spec", lambda name: object())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("OPENAI_API_KEY=sk-bimat\n", encoding="utf-8")
    ok, note = logic.llm_status(env)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert ok and "sk-bimat" not in note


def test_llm_status_without_library(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr(logic.importlib.util, "find_spec", lambda name: None)
    ok, note = logic.llm_status(tmp_path / ".env")
    assert not ok and "openai" in note


@pytest.mark.parametrize("state", ["ready", "missing", "offline", "timeout"])
def test_ollama_status_without_api_key(tmp_path, monkeypatch, state):
    httpx = pytest.importorskip("httpx")
    from src.llm.providers import OllamaProvider

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    cfg = logic.load_config()["llm"]
    monkeypatch.setitem(cfg, "provider", "ollama")
    model = cfg["ollama"]["model"]

    def tags(request):
        assert request.method == "GET" and request.url.path == "/api/tags"
        if state == "offline":
            raise httpx.ConnectError("offline")
        if state == "timeout":
            raise httpx.ConnectTimeout("timeout")
        return httpx.Response(200, json={"models": [{"name": model}] if state == "ready" else []})

    monkeypatch.setattr(OllamaProvider, "_http", lambda self: httpx.Client(transport=httpx.MockTransport(tags)))
    ok, note = logic.llm_status(tmp_path / ".env")
    assert ok == (state == "ready")
    expected = {"ready": model, "missing": f"ollama pull {model}"}
    assert expected.get(state, "ollama serve") in note


def test_ask_dry_run_lists_articles(chunks, monkeypatch):
    calls = _fake_llm(monkeypatch, text="x")
    r = FakeRetriever(chunks)
    res = logic.ask("  Nghỉ việc\n không báo trước? ", r, use_llm=False, method="bm25")
    assert res.error is None and res.answer is None and res.dry_run
    assert res.question == "Nghỉ việc không báo trước?"
    assert [a["article_key"] for a in res.articles][:2] == ["45/2019/QH14#35", "45/2019/QH14#40"]
    assert "<ngu_canh>" in res.user_input and calls == []


def test_ask_with_llm_and_citation_warning(chunks, monkeypatch):
    text = ("Phải bồi thường [Điều 40, Khoản 2, Bộ luật Lao động 2019] "
            "và [Điều 99, Bộ luật Lao động 2019].")
    calls = _fake_llm(monkeypatch, text=text)
    r = FakeRetriever(chunks)
    res = logic.ask("Nghỉ không báo trước?", r, use_llm=True, method="bm25")
    assert calls == ["answer.txt"] and r.calls == 1  # chỉ tìm một lần
    assert res.answer == text and not res.dry_run and res.usage["model"] == "fake"
    warns = logic.citation_warnings(res)
    assert len(warns) == 1 and warns[0].startswith("[Điều 99,") and "không có trong ngữ cảnh" in warns[0]


def test_ask_llm_error_keeps_articles_and_hides_key(chunks, monkeypatch):
    _fake_llm(monkeypatch, exc=RuntimeError("401 khoá sk-bimat sai"))
    res = logic.ask("Nghỉ không báo trước?", FakeRetriever(chunks), use_llm=True, method="bm25")
    assert res.answer is None and res.articles
    assert "RuntimeError" in res.error and "sk-bimat" not in res.error


def test_ask_rejects_empty_and_too_long(chunks):
    r = FakeRetriever(chunks)
    assert logic.ask("   ", r, use_llm=False).error == "Hãy nhập câu hỏi."
    assert "dài quá" in logic.ask("a" * (logic.MAX_QUESTION_CHARS + 1), r, use_llm=False).error
    assert r.calls == 0


def test_ask_retrieval_error(chunks):
    class Boom:
        chunks = None

        def search(self, *a, **k):
            raise FileNotFoundError("bm25.pkl")

    res = logic.ask("hỏi", Boom(), use_llm=False, method="bm25")
    assert res.error.startswith("Lỗi khi tìm điều luật: FileNotFoundError") and not res.articles


def test_article_label():
    a = {"law_title": "Bộ luật Lao động", "law_id": "45/2019/QH14", "article_no": "35",
         "article_title": "Quyền đơn phương chấm dứt hợp đồng lao động của người lao động"}
    assert logic.article_label(a) == ("Bộ luật Lao động (45/2019/QH14) – Điều 35. "
                                      "Quyền đơn phương chấm dứt hợp đồng lao động của người lao động")
    assert logic.article_label({**a, "article_title": ""}).endswith("– Điều 35")


def test_sample_questions():
    qs = logic.sample_questions()
    assert len(qs) == 8 and all(q.strip() for q in qs)


def test_sample_mode_end_to_end():
    pytest.importorskip("underthesea")
    pytest.importorskip("rank_bm25")
    r = logic.load_retriever(logic.SAMPLE)
    res = logic.ask("Tôi nghỉ việc không báo trước thì có phải bồi thường cho công ty không?", r,
                    use_llm=False)
    assert res.error is None and res.articles
    assert {"45/2019/QH14#35", "45/2019/QH14#40"} & {a["article_key"] for a in res.articles}


# ---------------------------------------------------------------- phương pháp truy xuất
def _opts(**kw):
    return {o.method: o for o in logic.method_options(**kw)}


def test_method_options_sample_only_bm25(tmp_path):
    f = tmp_path / "faiss.index"
    f.write_bytes(b"x")
    o = _opts(mode=logic.SAMPLE, faiss_path=f, missing_libs=[])
    assert list(o) == ["bm25", "dense", "hybrid", "hybrid_rerank"]
    assert o["bm25"].available and o["bm25"].reason == ""
    assert not any(o[m].available for m in ("dense", "hybrid", "hybrid_rerank"))
    assert o["dense"].reason == "Dữ liệu mẫu chỉ có BM25."


def test_method_options_real_needs_index_and_libs(tmp_path):
    f = tmp_path / "faiss.index"
    o = _opts(mode=logic.REAL, faiss_path=f, missing_libs=["sentence_transformers", "faiss"])
    r = o["hybrid"].reason
    assert not o["hybrid"].available and "sentence-transformers, faiss-cpu" in r and "faiss.index" in r
    o = _opts(mode=logic.REAL, faiss_path=f, missing_libs=[])
    assert not o["dense"].available and "sentence-transformers" not in o["dense"].reason
    f.write_bytes(b"x")
    o = _opts(mode=logic.REAL, faiss_path=f, missing_libs=[])
    assert all(x.available for x in o.values())


def test_resolve_method(tmp_path):
    f = tmp_path / "faiss.index"
    none = logic.method_options(logic.REAL, f, missing_libs=[])
    assert logic.resolve_method("bm25", none) == ("bm25", "")
    m, note = logic.resolve_method("hybrid_rerank", none)
    assert m == "bm25" and "chưa dùng được" in note and "faiss.index" in note
    assert logic.resolve_method("khong-co", none)[0] == "bm25"
    assert logic.resolve_method(None, none)[0] == "bm25"  # generation.method (hybrid) chưa dùng được
    f.write_bytes(b"x")
    all_ok = logic.method_options(logic.REAL, f, missing_libs=[])
    assert logic.resolve_method("hybrid", all_ok) == ("hybrid", "")


def test_parse_app_args_method():
    assert logic.parse_app_args(["--method", "hybrid"]).method == "hybrid"
    assert logic.parse_app_args([]).method is None


def test_ask_passes_method_to_retriever(chunks):
    seen = []

    class R(FakeRetriever):
        def search(self, query, method="bm25", k=10):
            seen.append(method)
            return super().search(query, method, k)

    res = logic.ask("Nghỉ không báo trước?", R(chunks), use_llm=False, method="hybrid")
    assert res.method == "hybrid" and seen == ["hybrid"]


def test_default_method_prefers_app_method_when_available(tmp_path):
    f = tmp_path / "faiss.index"
    assert logic.default_method(logic.method_options(logic.REAL, f, missing_libs=[])) == "bm25"
    f.write_bytes(b"x")
    assert logic.default_method(logic.method_options(logic.REAL, f, missing_libs=[])) == "hybrid"
    assert logic.default_method(logic.method_options(logic.SAMPLE, f, missing_libs=[])) == "bm25"
