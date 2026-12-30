"""Phần logic của giao diện Streamlit (app.py), tách khỏi giao diện để viết test.

- detect_mode(): chọn dữ liệu thật (data/processed + indexes/bm25.pkl đã build) hay DỮ LIỆU MẪU.
- llm_status(): kiểm tra cấu hình và model Ollama, không hiển thị khoá API.
- load_retriever(): dựng Retriever cho dữ liệu thật, hoặc BM25 trong bộ nhớ trên dữ liệu mẫu.
- ask(): truy xuất + (nếu có LLM) sinh câu trả lời; không có LLM thì chạy như --dry-run.
- method_options(), resolve_method(): phương pháp truy xuất nào dùng được (dense/hybrid/rerank cần
  indexes/faiss.index và thư viện sentence-transformers, faiss-cpu), chọn phương pháp thay thế nếu không.
- article_label(), citation_warnings(): chuỗi hiển thị cho giao diện.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.config import load_config, resolve_path
from src.retrieval.availability import (DENSE_LIBS, dense_unavailable_reason,  # noqa: F401
                                        faiss_index_path)

__all__ = ["REAL", "SAMPLE", "AppResult", "MethodOption", "METHOD_LABELS", "parse_app_args",
           "real_data_paths", "detect_mode", "llm_status", "method_options", "resolve_method",
           "default_method", "load_retriever", "sample_questions", "ask", "article_label",
           "citation_warnings"]

REAL = "real"
SAMPLE = "sample"
MAX_QUESTION_CHARS = 2000
METHOD_LABELS = {
    "bm25": "BM25 (từ khoá)",
    "dense": "Dense (bge-m3 + FAISS)",
    "hybrid": "Hybrid (BM25 + dense, RRF)",
    "hybrid_rerank": "Hybrid + rerank (bge-reranker-v2-m3)",
}


@dataclass
class AppResult:
    question: str
    method: str
    articles: list[dict[str, Any]] = field(default_factory=list)
    answer: str | None = None
    invalid_citations: list[dict[str, Any]] = field(default_factory=list)
    user_input: str = ""
    usage: dict[str, Any] | None = None
    dry_run: bool = True
    error: str | None = None


@dataclass
class MethodOption:
    method: str
    label: str
    available: bool
    reason: str = ""


def parse_app_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Cờ dòng lệnh của app: streamlit run app.py -- --sample [--dry-run]."""
    ap = argparse.ArgumentParser(description="Giao diện chatbot tư vấn pháp luật")
    ap.add_argument("--sample", action="store_true", help="dùng DỮ LIỆU MẪU (data/sample/) để demo")
    ap.add_argument("--dry-run", action="store_true", help="không gọi LLM, chỉ hiện ngữ cảnh")
    ap.add_argument("--method", choices=list(METHOD_LABELS), default=None,
                    help="phương pháp truy xuất mặc định (mặc định: generation.method trong config.yaml)")
    a, _ = ap.parse_known_args(argv or [])
    return a


# ---------------------------------------------------------------- chọn dữ liệu
def real_data_paths() -> tuple[Path, Path]:
    """(chunks.parquet, bm25.pkl) của dữ liệu thật."""
    c = load_config()
    chunks = resolve_path("processed_dir") / c["data"]["outputs"]["chunks"]
    bm25 = resolve_path("indexes_dir") / c["retrieval"]["bm25"]["index_file"]
    return chunks, bm25


def detect_mode(prefer_sample: bool = False,
                paths: tuple[Path, Path] | None = None) -> tuple[str, str]:
    """Trả về (mode, lý do). Dữ liệu thật chỉ khi đã build đủ chunks.parquet và bm25.pkl."""
    if prefer_sample:
        return SAMPLE, "Đang dùng DỮ LIỆU MẪU theo lựa chọn."
    chunks, bm25 = paths or real_data_paths()
    missing = [p.name for p in (chunks, bm25) if not Path(p).exists()]
    if missing:
        return SAMPLE, ("Chưa có " + ", ".join(missing) + " nên đang dùng DỮ LIỆU MẪU. Build dữ liệu thật bằng "
                        "`python -m src.data.build` rồi `python -m src.retrieval.build_bm25`.")
    return REAL, "Đang dùng kho luật thật."


def llm_status(env_file: Path | None = None) -> tuple[bool, str]:
    """Kiểm tra nhà cung cấp đang chọn mà không sinh câu trả lời."""
    from dotenv import load_dotenv

    load_dotenv(env_file or resolve_path("env_file"), override=False)
    llm = load_config()["llm"]
    provider = os.environ.get("LLM_PROVIDER", "").strip() or llm["provider"]
    if provider == "hf_local":
        model = os.environ.get(llm[provider]["model_env"], "").strip() or llm[provider]["model_id"]
        return True, f"Dùng Hugging Face local · {model}."
    if provider not in ("ollama", "openai_compatible"):
        return False, "Kiểm tra lại LLM_PROVIDER hoặc llm.provider trong config.yaml."
    lib = "httpx" if provider == "ollama" else "openai"
    if importlib.util.find_spec(lib) is None:
        return False, f"Chưa cài thư viện `{lib}` nên chỉ hiện ngữ cảnh (như --dry-run)."
    if provider == "ollama":
        from src.llm.providers import LLMConfigError, OllamaProvider

        # Chỉ đọc danh sách model, không chờ hết timeout sinh câu trả lời khi server tắt.
        local = OllamaProvider(llm["ollama"], {**llm, "timeout_s": 2})
        try:
            local.check()
        except LLMConfigError as e:
            return False, str(e)
        return True, f"Ollama · {local.model} tại {local.host}."
    key_env = llm[provider]["api_key_env"]
    if not os.environ.get(key_env, "").strip():
        return False, f"Chưa có `{key_env}` trong `.env` nên chỉ hiện ngữ cảnh (như --dry-run)."
    return True, "Đã có khoá LLM."


# ---------------------------------------------------------------- phương pháp truy xuất
def method_options(mode: str, faiss_path: Path | None = None,
                   missing_libs: list[str] | None = None) -> list[MethodOption]:
    """Các phương pháp truy xuất theo thứ tự METHOD_LABELS, kèm dùng được không và lý do.

    BM25 luôn dùng được. Dense/hybrid/hybrid_rerank cần dữ liệu thật, thư viện sentence-transformers
    và faiss-cpu, và indexes/faiss.index (build trên GPU Colab bằng notebooks/colab_embed.ipynb).
    """
    reason = "Dữ liệu mẫu chỉ có BM25." if mode == SAMPLE \
        else dense_unavailable_reason(faiss_path, missing_libs)
    out = []
    for m, label in METHOD_LABELS.items():
        ok = m == "bm25" or not reason
        out.append(MethodOption(m, label, ok, "" if ok else reason))
    return out


def default_method(options: list[MethodOption]) -> str:
    """Phương pháp mặc định của app: generation.app_method nếu dùng được, không thì generation.method
    (nếu cũng không dùng được thì BM25)."""
    g = load_config()["generation"]
    by = {o.method: o for o in options}
    for m in (g.get("app_method"), g["method"]):
        if m in by and by[m].available:
            return m
    return "bm25"


def resolve_method(requested: str | None, options: list[MethodOption]) -> tuple[str, str]:
    """(phương pháp sẽ dùng, ghi chú). Phương pháp chưa dùng được thì quay về BM25 và nói lý do."""
    by = {o.method: o for o in options}
    requested = requested or load_config()["generation"]["method"]
    opt = by.get(requested)
    if opt is None:
        return "bm25", f"Không có phương pháp '{requested}', dùng {METHOD_LABELS['bm25']}."
    if opt.available:
        return requested, ""
    return "bm25", f"{opt.label} chưa dùng được: {opt.reason} Đang dùng {METHOD_LABELS['bm25']}."


def load_retriever(mode: str) -> Any:
    """Retriever cho dữ liệu thật, hoặc BM25 dựng trong bộ nhớ trên dữ liệu mẫu."""
    from src.eval.answer_eval import load_sample, sample_retriever

    if mode == SAMPLE:
        chunks, _ = load_sample()
        return sample_retriever(chunks)
    from src.retrieval.pipeline import Retriever

    return Retriever()


def sample_questions() -> list[str]:
    """Câu hỏi trong DỮ LIỆU MẪU, để gợi ý khi demo."""
    from src.eval.answer_eval import load_sample

    return load_sample()[1]["question"].tolist()


# ---------------------------------------------------------------- hỏi đáp
class _OnceRetriever:
    """Bọc retriever để lần gọi thứ hai với cùng tham số dùng lại kết quả (không tìm lại)."""

    def __init__(self, inner: Any) -> None:
        self.inner, self._memo = inner, {}

    @property
    def chunks(self) -> Any:
        return self.inner.chunks

    def search(self, query: str, method: str = "bm25", k: int = 10) -> Any:
        key = (query, method, k)
        if key not in self._memo:
            self._memo[key] = self.inner.search(query, method=method, k=k)
        return self._memo[key]


def _safe_error(e: Exception) -> str:
    try:
        from src.llm.client import redact

        return redact(str(e))
    except Exception:  # noqa: BLE001
        return "(không hiện chi tiết)"


def ask(question: str, retriever: Any, *, use_llm: bool, method: str | None = None) -> AppResult:
    """Truy xuất và (nếu use_llm) sinh câu trả lời. Lỗi được ghi vào AppResult.error, không ném ra."""
    from src.generation.answer import answer

    q = " ".join((question or "").split())
    if not method:
        from src.retrieval.availability import resolve_default_method

        method, _ = resolve_default_method(bm25_only=getattr(retriever, "bm25_only", False))
    res = AppResult(question=q, method=method, dry_run=not use_llm)
    if not q:
        res.error = "Hãy nhập câu hỏi."
        return res
    if len(q) > MAX_QUESTION_CHARS:
        res.error = f"Câu hỏi dài quá {MAX_QUESTION_CHARS} ký tự, hãy rút gọn."
        return res
    retriever = _OnceRetriever(retriever)
    try:
        out = answer(q, method, dry_run=True, retriever=retriever)
    except Exception as e:  # noqa: BLE001
        res.error = f"Lỗi khi tìm điều luật: {type(e).__name__}: {e}"
        return res
    res.articles, res.user_input = out["articles"], out["user_input"]
    if not use_llm:
        return res
    try:
        out = answer(q, method, dry_run=False, retriever=retriever)
    except Exception as e:  # noqa: BLE001
        res.error = f"Không gọi được LLM ({type(e).__name__}): {_safe_error(e)}"
        return res
    res.articles, res.user_input = out["articles"], out["user_input"]
    res.answer, res.usage = out["answer"], out["usage"]
    res.invalid_citations = out["invalid_citations"]
    return res


def article_label(a: dict[str, Any]) -> str:
    """'Bộ luật Lao động (45/2019/QH14) – Điều 35. Quyền ...'."""
    title = f"Điều {a['article_no']}. {a.get('article_title') or ''}".rstrip(". ")
    return f"{a['law_title']} ({a['law_id']}) – {title}"


def citation_warnings(res: AppResult) -> list[str]:
    """Mỗi trích dẫn không khớp ngữ cảnh thành một dòng cảnh báo."""
    return [f"{c.get('raw', '')}: {c.get('reason', '')}".strip(": ") for c in res.invalid_citations]
