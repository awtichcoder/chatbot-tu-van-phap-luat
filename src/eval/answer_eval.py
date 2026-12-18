"""Đánh giá câu trả lời của chatbot (sau Giai đoạn 3).

Với mỗi câu hỏi có nhãn gold (tập điều luật law_id#article_no):
- Ngữ cảnh (không cần LLM): context_hit = có ít nhất 1 điều gold trong <ngu_canh>,
  context_recall = tỷ lệ điều gold nằm trong <ngu_canh>.
- Câu trả lời (cần LLM): has_citation, citation_ok (có trích dẫn và mọi trích dẫn khớp ngữ cảnh),
  cited_gold (trích dẫn trúng ít nhất 1 điều gold), refusal (trả lời "chưa tìm thấy quy định").
- LLM-judge theo prompts/judge.txt (thang 1–5): bam_nguon, trich_dan_dung, dung_trong_tam, day_du, de_hieu.

Chạy:
    python -m src.eval.answer_eval                      # tập test thật (data/processed), gọi LLM
    python -m src.eval.answer_eval --dry-run            # chỉ phần ngữ cảnh, không gọi LLM
    python -m src.eval.answer_eval --sample --dry-run   # DỮ LIỆU MẪU data/sample/, không cần tải kho luật
    python -m src.eval.answer_eval --provider hf_local --progress tiendo.jsonl --out-dir reports/local_llm
                                                        # model mở chạy local (Colab GPU), chạy tiếp được
Kết quả: reports/answer_eval.md và reports/runs/answer_eval.parquet
(chạy --sample thì ghi vào reports/sample/, không đè kết quả thật; --out-dir đổi thư mục ghi).
--progress: ghi từng câu vào file JSONL ngay khi xong; chạy lại với cùng file thì bỏ qua câu đã xong
(câu bị lỗi được chạy lại), dùng khi Colab mất kết nối giữa chừng.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import PROJECT_ROOT, load_config, resolve_path
from src.generation.answer import answer
from src.generation.citation_check import match_citations

JUDGE_KEYS = ("bam_nguon", "trich_dan_dung", "dung_trong_tam", "day_du", "de_hieu")
REFUSAL = "chưa tìm thấy quy định"


# ---------------------------------------------------------------- dữ liệu
def load_sample(path: str | Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Đọc file DỮ LIỆU MẪU: trả về (chunks, questions[qa_id, question, gold, reference])."""
    cfg = load_config()["eval"]["answer"]
    p = Path(path or cfg["sample_file"])
    p = p if p.is_absolute() else PROJECT_ROOT / p
    d = json.loads(p.read_text(encoding="utf-8"))
    chunks = pd.DataFrame(d["chunks"])
    chunks["clause_no"] = chunks["clause_no"].astype("Int64")
    chunks["article_key"] = chunks["law_id"] + "#" + chunks["article_no"].astype(str)
    head = (chunks["law_title"] + " – Điều " + chunks["article_no"].astype(str) + ". "
            + chunks["article_title"])
    head = head + chunks["clause_no"].map(lambda c: "" if pd.isna(c) else f" – Khoản {int(c)}")
    chunks["embed_text"] = head + "\n" + chunks["text"]
    qs = pd.DataFrame(d["questions"])
    qs["gold"] = qs["gold"].map(lambda g: sorted(set(g)))
    return chunks.reset_index(drop=True), qs


def sample_retriever(chunks: pd.DataFrame) -> Any:
    """Retriever BM25 dựng trong bộ nhớ trên chunk mẫu (không cần indexes/bm25.pkl)."""
    from src.retrieval.bm25 import BM25Retriever
    from src.retrieval.pipeline import Retriever

    ret = Retriever(chunks)
    b = ret.cfg["bm25"]
    ret._bm25 = BM25Retriever.build(ret.texts, b["k1"], b["b"], b["remove_punct"], n_jobs=1)
    ret.bm25_only = True  # không có faiss.index cho dữ liệu mẫu: dense/hybrid không dùng được
    return ret


def load_real(max_q: int | None) -> pd.DataFrame:
    """Câu hỏi tập test thật kèm gold; thêm đáp án tham chiếu từ qa.parquet nếu có."""
    from src.eval.retrieval_eval import load_eval_questions

    c = load_config()
    qs = load_eval_questions(c["eval"]["split"], max_q)
    qa_path = resolve_path("processed_dir") / c["data"]["outputs"]["qa"]
    if qa_path.exists():
        ref = pd.read_parquet(qa_path, columns=["id", "answer"]).rename(
            columns={"id": "qa_id", "answer": "reference"})
        qs = qs.merge(ref.drop_duplicates("qa_id"), on="qa_id", how="left")
    return qs


# ---------------------------------------------------------------- chấm từng câu
def context_scores(articles: list[dict[str, Any]], gold: list[str]) -> dict[str, Any]:
    ctx = {a["article_key"] for a in articles}
    g = set(gold)
    return {"n_articles": len(articles),
            "context_hit": bool(ctx & g),
            "context_recall": len(ctx & g) / len(g) if g else float("nan")}


def answer_scores(text: str, articles: list[dict[str, Any]], gold: list[str],
                  aliases: dict[str, str] | None = None) -> dict[str, Any]:
    m = match_citations(text, articles, aliases)
    cited = {hit["article_key"] for _, hit, _ in m if hit}
    n_bad = sum(1 for _, _, reason in m if reason)
    return {"n_citations": len(m), "n_invalid_citations": n_bad,
            "has_citation": bool(m), "citation_ok": bool(m) and n_bad == 0,
            "cited_gold": bool(cited & set(gold)),
            "refusal": REFUSAL in text.lower()}


def parse_judge(text: str) -> dict[str, Any]:
    """Đọc JSON của LLM-judge; chịu được ```json ...``` bao ngoài. Lỗi -> {"judge_error": ...}."""
    s = text.strip()
    if s.startswith("```"):
        s = s.strip("`")
        s = s[s.find("{"):] if "{" in s else s
    start, end = s.find("{"), s.rfind("}")
    try:
        d = json.loads(s[start:end + 1])
    except (ValueError, json.JSONDecodeError):
        return {"judge_error": "không đọc được JSON"}
    out: dict[str, Any] = {}
    for k in JUDGE_KEYS:
        v = d.get(k)
        out[f"judge_{k}"] = float(v) if isinstance(v, (int, float)) and 1 <= v <= 5 else float("nan")
    out["judge_hallucinations"] = len([h for h in d.get("hallucinations") or [] if str(h).strip()])
    out["judge_note"] = str(d.get("nhan_xet") or "")
    return out


def judge_input(user_input: str, answer_text: str, reference: str | None) -> str:
    parts = [user_input, f"Câu trả lời của chatbot:\n{answer_text}"]
    if reference:
        parts.append(f"Đáp án tham chiếu:\n{reference}")
    return "\n\n".join(parts)


def load_progress(path: str | Path | None) -> dict[str, dict[str, Any]]:
    """Đọc file tiến độ JSONL: {qa_id: dòng kết quả}. Bỏ qua dòng hỏng (ghi dở khi mất kết nối)."""
    done: dict[str, dict[str, Any]] = {}
    if path and Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(r, dict) and "qa_id" in r:
                done[str(r["qa_id"])] = r
    return done


def _json_default(o: Any) -> Any:
    return o.item() if hasattr(o, "item") else str(o)  # số numpy -> số Python


def _append_progress(path: str | Path, row: dict[str, Any]) -> None:
    p = Path(path)
    # Dòng cuối ghi dở (mất kết nối) không có "\n": xuống dòng trước để dòng mới không dính vào nó.
    broken = p.exists() and p.stat().st_size > 0 and not p.read_bytes().endswith(b"\n")
    with open(p, "a", encoding="utf-8") as f:
        if broken:
            f.write("\n")
        f.write(json.dumps(row, ensure_ascii=False, default=_json_default) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _reference(q: Any) -> str | None:
    ref = getattr(q, "reference", None)
    return ref if isinstance(ref, str) and ref.strip() else None  # NaN khi câu không có đáp án gốc


def evaluate(qs: pd.DataFrame, retriever: Any, *, method: str | None = None, dry_run: bool = False,
             judge: bool = True, aliases: dict[str, str] | None = None,
             progress: str | Path | None = None, verbose: bool = False) -> pd.DataFrame:
    """Chạy answer() cho từng câu và chấm. Lỗi gọi LLM ở một câu được ghi lại, không dừng cả lượt.

    progress: file JSONL; câu đã có trong file (không lỗi) được lấy lại thay vì chạy lại,
    mỗi câu mới chạy xong được ghi thêm vào file ngay.
    """
    cfg = load_config()["eval"]["answer"]
    if not method:  # chọn một lần cho cả lượt (cảnh báo nếu phải quay về bm25), không chọn lại từng câu
        method, note = choose_method(None, sample=getattr(retriever, "bm25_only", False))
        if note:
            print("CẢNH BÁO: " + note, file=sys.stderr)
    done = load_progress(progress)
    if progress:
        Path(progress).parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    n = len(qs)
    for i, q in enumerate(qs.itertuples(index=False), 1):
        prev = done.get(str(q.qa_id))
        if prev is not None and not prev.get("error") and (dry_run or (
                "answer" in prev and not (judge and prev.get("judge_error")))):
            rows.append(prev)
            if verbose:
                print(f"[{i}/{n}] {q.qa_id}: đã có trong file tiến độ, bỏ qua", flush=True)
            continue
        row = _evaluate_one(q, retriever, method, dry_run, judge, aliases, cfg)
        rows.append(row)
        if progress:
            _append_progress(progress, row)
        if verbose:
            status = row.get("error") or row.get("judge_error") or (
                f"ngữ cảnh {'trúng' if row.get('context_hit') else 'trượt'}"
                + ("" if dry_run else f", trích dẫn {'đúng' if row.get('citation_ok') else 'chưa đúng'}"))
            print(f"[{i}/{n}] {q.qa_id}: {status} ({row.get('latency_s', 0):.0f} giây)", flush=True)
    return pd.DataFrame(rows)


def _evaluate_one(q: Any, retriever: Any, method: str | None, dry_run: bool, judge: bool,
                  aliases: dict[str, str] | None, cfg: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"qa_id": q.qa_id, "question": q.question, "gold": list(q.gold)}
    t0 = time.perf_counter()
    try:
        res = answer(q.question, method, dry_run=dry_run, retriever=retriever)
    except Exception as e:  # noqa: BLE001
        row.update(error=f"{type(e).__name__}: {e}"[:300])
        return row
    row.update(method=res["method"], context_articles=[a["article_key"] for a in res["articles"]],
               **context_scores(res["articles"], q.gold))
    if not dry_run:
        text = res["answer"] or ""
        row.update(answer=text, cost_usd=(res["usage"] or {}).get("cost_usd", 0.0),
                   **answer_scores(text, res["articles"], q.gold, aliases))
        if judge:
            from src.llm.client import call_llm

            try:
                j = call_llm(cfg["judge_prompt"],
                             judge_input(res["user_input"], text, _reference(q)),
                             effort=cfg["judge_effort"], json_mode=True)
                row.update(parse_judge(j["text"]))
                row["cost_usd"] = row["cost_usd"] + j.get("cost_usd", 0.0)
            except Exception as e:  # noqa: BLE001
                row["judge_error"] = f"{type(e).__name__}: {e}"[:300]
    row["latency_s"] = round(time.perf_counter() - t0, 3)
    return row


# ---------------------------------------------------------------- tổng hợp & báo cáo
def _mean(df: pd.DataFrame, col: str) -> float | None:
    if col not in df or df[col].dropna().empty:
        return None
    return float(np.mean(df[col].dropna().astype(float)))


def summarize(df: pd.DataFrame) -> dict[str, Any]:
    ok = df[df["error"].isna()] if "error" in df else df
    s: dict[str, Any] = {"n_questions": len(df), "n_errors": len(df) - len(ok)}
    for col in ("context_hit", "context_recall", "n_articles", "has_citation", "citation_ok",
                "cited_gold", "refusal", "n_invalid_citations"):
        s[col] = _mean(ok, col)
    for k in JUDGE_KEYS:
        s[f"judge_{k}"] = _mean(ok, f"judge_{k}")
    s["judge_hallucinations"] = _mean(ok, "judge_hallucinations")
    s["judge_errors"] = int(ok["judge_error"].notna().sum()) if "judge_error" in ok else 0
    s["cost_usd"] = float(ok["cost_usd"].sum()) if "cost_usd" in ok else 0.0
    return s


def _fmt(v: float | None, pct: bool = False) -> str:
    if v is None:
        return "–"
    return f"{v:.1%}" if pct else f"{v:.2f}"


def write_report(s: dict[str, Any], df: pd.DataFrame, meta: dict[str, Any]) -> str:
    lines = ["# Đánh giá câu trả lời\n"]
    if meta["sample"]:
        lines += ["> **DỮ LIỆU MẪU.** Lượt chạy này dùng `data/sample/answer_eval_sample.json` "
                  "(8 câu hỏi, 8 điều luật rút gọn), không phải tập test thật. Số liệu chỉ để kiểm tra "
                  "pipeline chạy đúng, không dùng để đánh giá chất lượng chatbot.\n"]
    if meta.get("provider") == "hf_local":
        lines += [f"> **THAM KHẢO, MODEL NHỎ CHẠY LOCAL.** Câu trả lời và điểm judge đều do `{meta.get('model')}` "
                  "(chạy local bằng transformers, vd 4-bit trên GPU Colab) tạo ra; model tự chấm câu trả lời của chính nó nên điểm judge "
                  "dễ bị chấm lỏng. Chỉ dùng để so sánh tương đối, không phải kết quả cuối của chatbot.\n"]
    lines += [f"- Thời điểm: {meta['time']}; phương pháp truy xuất: `{meta['method']}`; "
              f"chế độ: {'dry-run (không gọi LLM)' if meta['dry_run'] else 'gọi LLM'}"
              f"{'' if meta['dry_run'] or meta['judge'] else ', không chấm bằng LLM'}",
              *([f"- **Lưu ý phương pháp:** {meta['method_note']}"] if meta.get("method_note") else []),
              *([f"- LLM: `{meta['provider']}` / `{meta['model']}`"] if meta.get("model") else []),
              f"- Số câu: {s['n_questions']} (lỗi: {s['n_errors']})", "",
              "## Ngữ cảnh đưa vào LLM", "",
              "| Chỉ số | Giá trị |", "|---|---|",
              f"| Có ≥1 điều gold trong ngữ cảnh | {_fmt(s['context_hit'], True)} |",
              f"| Tỷ lệ điều gold nằm trong ngữ cảnh | {_fmt(s['context_recall'], True)} |",
              f"| Số điều trung bình trong ngữ cảnh | {_fmt(s['n_articles'])} |", ""]
    if not meta["dry_run"]:
        lines += ["## Câu trả lời", "", "| Chỉ số | Giá trị |", "|---|---|",
                  f"| Có trích dẫn | {_fmt(s['has_citation'], True)} |",
                  f"| Mọi trích dẫn khớp ngữ cảnh | {_fmt(s['citation_ok'], True)} |",
                  f"| Trích trúng ≥1 điều gold | {_fmt(s['cited_gold'], True)} |",
                  f"| Từ chối vì thiếu căn cứ | {_fmt(s['refusal'], True)} |",
                  f"| Số trích dẫn sai trung bình | {_fmt(s['n_invalid_citations'])} |",
                  f"| Chi phí (USD) | {s['cost_usd']:.4f} |", ""]
        if meta["judge"]:
            lines += ["## LLM-judge (thang 1–5, `prompts/judge.txt`)", "", "| Tiêu chí | Điểm TB |", "|---|---|"]
            lines += [f"| {k} | {_fmt(s[f'judge_{k}'])} |" for k in JUDGE_KEYS]
            lines += [f"| Số ý bịa trung bình | {_fmt(s['judge_hallucinations'])} |",
                      f"| Câu chấm lỗi | {s['judge_errors']} |", ""]
    miss = df[df["context_hit"].eq(False)] if "context_hit" in df else df.iloc[0:0]
    if len(miss):
        lines += ["## Câu không có điều gold trong ngữ cảnh", "", "| qa_id | câu hỏi | gold | ngữ cảnh |",
                  "|---|---|---|---|"]
        for r in miss.head(20).itertuples(index=False):
            lines.append(f"| {r.qa_id} | {r.question} | {', '.join(r.gold)} | {', '.join(r.context_articles)} |")
        lines.append("")
    return "\n".join(lines)


def choose_method(requested: str | None, *, sample: bool = False,
                  faiss_path: Path | None = None,
                  missing_libs: list[str] | None = None) -> tuple[str | None, str]:
    """(phương pháp, ghi chú) cho một lượt đánh giá.

    Không truyền --method: dùng generation.method, quay về bm25 kèm cảnh báo nếu máy chưa có
    faiss.index / thư viện dense (hoặc đang dùng DỮ LIỆU MẪU). Truyền --method dense/hybrid/... mà
    chưa dùng được: trả về (None, lý do) để dừng sớm, thay vì để cả 50 câu cùng lỗi.
    """
    from src.retrieval.availability import DENSE_METHODS, dense_unavailable_reason, resolve_default_method

    if not requested:
        return resolve_default_method(bm25_only=sample, faiss_path=faiss_path, missing_libs=missing_libs)
    if requested in DENSE_METHODS:
        reason = "Dữ liệu mẫu chỉ có BM25." if sample else dense_unavailable_reason(faiss_path, missing_libs)
        if reason:
            return None, (f"--method {requested} chưa dùng được: {reason} "
                          "Bỏ --method để tự quay về bm25, hoặc chạy với --method bm25.")
    return requested, ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Đánh giá câu trả lời của chatbot.")
    ap.add_argument("--sample", nargs="?", const="", default=None,
                    help="dùng DỮ LIỆU MẪU (mặc định eval.answer.sample_file) thay cho tập test thật")
    ap.add_argument("--method", default=None, help="bm25 | dense | hybrid | hybrid_rerank")
    ap.add_argument("--max-questions", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true", help="chỉ chấm phần ngữ cảnh, không gọi LLM")
    ap.add_argument("--no-judge", action="store_true", help="không chấm bằng LLM-judge")
    ap.add_argument("--provider", default=None,
                    help="openai_compatible | ollama | hf_local (mặc định: LLM_PROVIDER hoặc llm.provider)")
    ap.add_argument("--progress", default=None,
                    help="file JSONL ghi từng câu; chạy lại cùng file thì chạy tiếp từ câu chưa xong")
    ap.add_argument("--out-dir", default=None, help="thư mục ghi báo cáo (mặc định reports/ hoặc reports/sample/)")
    a = ap.parse_args(argv)
    if a.provider:
        os.environ["LLM_PROVIDER"] = a.provider

    c = load_config()
    cfg = c["eval"]["answer"]
    sample = a.sample is not None
    method, method_note = choose_method(a.method, sample=sample)
    if method is None:
        print("LỖI: " + method_note, file=sys.stderr)
        return 2
    if method_note:
        print("CẢNH BÁO: " + method_note, file=sys.stderr)
    if sample:
        chunks, qs = load_sample(a.sample or None)
        retriever = sample_retriever(chunks)
        if a.max_questions:
            qs = qs.head(a.max_questions)
        out_dir = resolve_path("reports_dir") / cfg["sample_report_dir"]
    else:
        from src.retrieval.pipeline import Retriever

        qs = load_real(a.max_questions or cfg["max_questions"])
        retriever = Retriever()
        out_dir = resolve_path("reports_dir")
    if a.out_dir:
        out_dir = Path(a.out_dir) if Path(a.out_dir).is_absolute() else PROJECT_ROOT / a.out_dir
    judge = cfg["judge"] and not a.no_judge
    print(f"{len(qs)} câu hỏi{' (DỮ LIỆU MẪU)' if sample else ''}, phương pháp {method}"
          f"{', dry-run' if a.dry_run else ''}")

    meta = {"sample": sample, "method": method, "method_note": method_note, "dry_run": a.dry_run,
            "judge": judge, "time": datetime.now().isoformat(timespec="seconds")}
    if not a.dry_run:
        from src.llm.client import get_provider

        prov = get_provider()
        meta.update(provider=prov.name, model=prov.model)
        print(f"LLM: {prov.name} / {prov.model}")
    df = evaluate(qs, retriever, method=method, dry_run=a.dry_run, judge=judge,
                  progress=a.progress, verbose=a.progress is not None)
    s = summarize(df)
    out_dir.mkdir(parents=True, exist_ok=True)
    rep = out_dir / cfg["report_file"]
    rep.write_text(write_report(s, df, meta), encoding="utf-8")
    runs = out_dir / c["eval"]["runs_dir"]
    runs.mkdir(parents=True, exist_ok=True)
    df.to_parquet(runs / "answer_eval.parquet", index=False)
    (runs / "answer_eval_metrics.json").write_text(
        json.dumps({**meta, **s}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  " + "  ".join(f"{k}={v:.3f}" for k, v in s.items() if isinstance(v, float)))
    print(f"-> {rep}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
