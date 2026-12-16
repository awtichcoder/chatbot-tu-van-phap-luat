"""Giai đoạn 3: đánh giá retrieval ở cấp ĐIỀU luật.

Với mỗi câu hỏi test: gold = tập điều luật (law_id#article_no) được trích dẫn.
Xếp hạng chunk -> gộp về điều (thứ tự lần xuất hiện đầu tiên) -> tính:
- Recall@k = |gold ∩ top-k điều| / |gold|, trung bình theo câu hỏi
- Hit@k    = có ít nhất 1 điều gold trong top-k
- MRR@10   = 1 / hạng của điều gold đầu tiên (0 nếu ngoài top-10)

Chạy:  python -m src.eval.retrieval_eval --methods bm25
       python -m src.eval.retrieval_eval --methods bm25 dense hybrid hybrid_rerank   (Colab GPU)
Kết quả từng phương pháp lưu ở reports/runs/<method>.parquet và reports/runs/metrics.json;
reports/retrieval.md được viết lại từ toàn bộ metrics.json (gộp kết quả local + Colab).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from src.config import load_config, resolve_path
from src.retrieval.pipeline import METHODS, Retriever, articles_from_chunks

METHOD_LABEL = {"bm25": "BM25", "dense": "Dense", "hybrid": "Hybrid (RRF)",
                "hybrid_rerank": "Hybrid + rerank"}


def load_eval_questions(split: str, max_q: int | None) -> pd.DataFrame:
    c = load_config()
    ev = pd.read_parquet(resolve_path("processed_dir") / c["data"]["outputs"]["eval_pairs"])
    ev = ev[ev["split"] == split]
    q = (ev.groupby("qa_id")
         .agg(question=("question", "first"), area=("area", "first"),
              gold=("article_key", lambda s: sorted(set(s))))
         .reset_index().sort_values("qa_id").reset_index(drop=True))
    return q.head(max_q) if max_q else q


def metrics_for(ranked: list[list[str]], gold: list[list[str]], ks: list[int]) -> dict[str, float]:
    out: dict[str, float] = {}
    for k in ks:
        rec = [len(set(r[:k]) & set(g)) / len(g) for r, g in zip(ranked, gold)]
        hit = [bool(set(r[:k]) & set(g)) for r, g in zip(ranked, gold)]
        out[f"recall@{k}"] = float(np.mean(rec))
        out[f"hit@{k}"] = float(np.mean(hit))
    rr = []
    for r, g in zip(ranked, gold):
        gs = set(g)
        rank = next((i for i, a in enumerate(r[:10], start=1) if a in gs), None)
        rr.append(1.0 / rank if rank else 0.0)
    out["mrr@10"] = float(np.mean(rr))
    return out


def write_report(all_metrics: dict[str, Any], ks: list[int]) -> str:
    rcfg = load_config()["retrieval"]
    cols = [f"recall@{k}" for k in ks] + ["mrr@10"] + [f"hit@{k}" for k in ks]
    head = ["Phương pháp"] + [c.replace("recall", "Recall").replace("hit", "Hit").replace("mrr", "MRR")
                              for c in cols] + ["Số câu", "Chạy trên", "Thời gian/câu"]
    lines = ["# Đánh giá retrieval (Giai đoạn 3)\n",
             "Đánh giá ở **cấp điều luật** trên tập test (điều luật trong test không xuất hiện trong train). "
             "Gold = các điều được trích trong câu trả lời gốc của thuvienphapluat — nhãn có nhiễu "
             "(nhiều câu trả lời viện dẫn cả điều liên quan gián tiếp), nên số liệu là cận dưới.\n",
             f"- Recall@k: tỷ lệ điều gold nằm trong top-k điều (trung bình theo câu hỏi)",
             f"- Hit@k: tỷ lệ câu hỏi có ít nhất 1 điều gold trong top-k",
             f"- MRR@10: nghịch đảo hạng của điều gold đầu tiên trong top-10",
             f"- Chunk -> điều: lấy {rcfg['top_k_chunks']} chunk, gộp theo thứ tự xuất hiện đầu tiên\n",
             "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for m in METHODS:
        if m not in all_metrics:
            continue
        r = all_metrics[m]
        vals = [f"{r['metrics'][c]:.3f}" for c in cols]
        lines.append("| " + " | ".join([METHOD_LABEL[m]] + vals + [
            str(r["n_questions"]), r["host"], f"{r['sec_per_query'] * 1000:.0f} ms"]) + " |")
    lines += ["", "## Cấu hình", "",
              f"- BM25: rank_bm25 BM25Okapi k1={rcfg['bm25']['k1']}, b={rcfg['bm25']['b']}, "
              f"tách từ underthesea, index cột `{rcfg['text_field']}`",
              f"- Dense: `{rcfg['dense']['model']}` (max_seq_length={rcfg['dense']['max_seq_length']}), FAISS IndexFlatIP",
              f"- Hybrid: RRF k={rcfg['hybrid']['rrf_k']}, mỗi nguồn {rcfg['hybrid']['candidates']} chunk",
              f"- Rerank: `{rcfg['rerank']['model']}` trên top-{rcfg['rerank']['top_n']} chunk của hybrid",
              f"- Viết lại truy vấn bằng LLM: {'BẬT' if rcfg['query_rewrite']['enabled'] else 'TẮT'}", ""]
    for m in METHODS:
        if m in all_metrics and all_metrics[m].get("by_area"):
            lines += [f"## Recall@5 theo lĩnh vực — {METHOD_LABEL[m]} (top 12 lĩnh vực nhiều câu nhất)", "",
                      "| area | số câu | Recall@5 | Hit@10 |", "|---|---|---|---|"]
            for a in all_metrics[m]["by_area"][:12]:
                lines.append(f"| {a['area']} | {a['n']} | {a['recall@5']:.3f} | {a['hit@10']:.3f} |")
            lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=["bm25"], choices=METHODS)
    ap.add_argument("--max-questions", type=int, default=None)
    ap.add_argument("--host", default=platform.node() or "local", help="ghi chú nơi chạy (vd colab)")
    args = ap.parse_args(argv)

    cfg = load_config()["eval"]
    ks = cfg["ks"]
    qs = load_eval_questions(cfg["split"], args.max_questions or cfg["max_questions"])
    print(f"{len(qs)} câu hỏi tập {cfg['split']}, trung bình {qs['gold'].str.len().mean():.2f} điều gold/câu")

    runs_dir = resolve_path("reports_dir") / cfg["runs_dir"]
    runs_dir.mkdir(parents=True, exist_ok=True)
    mpath = runs_dir / "metrics.json"
    all_metrics: dict[str, Any] = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}

    ret = Retriever()
    for m in args.methods:
        print(f"--- {m}")
        t0 = time.time()
        rankings = ret.search_many(qs["question"].tolist(), m)
        dt = time.time() - t0
        ranked = [articles_from_chunks(r, ret.chunk_article) for r in rankings]
        met = metrics_for(ranked, qs["gold"].tolist(), ks)
        by_area = []
        for area, idx in qs.groupby(qs["area"].fillna("(trống)")).groups.items():
            sub = metrics_for([ranked[i] for i in idx], [qs["gold"][i] for i in idx], [5, 10])
            by_area.append({"area": area, "n": len(idx), "recall@5": sub["recall@5"], "hit@10": sub["hit@10"]})
        by_area.sort(key=lambda a: -a["n"])
        all_metrics[m] = {"metrics": met, "n_questions": len(qs), "host": args.host,
                          "sec_per_query": dt / max(len(qs), 1), "by_area": by_area,
                          "time": datetime.now().isoformat(timespec="seconds")}
        print("    " + "  ".join(f"{k}={v:.3f}" for k, v in met.items()) + f"  ({dt:.0f}s)")
        pd.DataFrame({"qa_id": qs["qa_id"], "gold": qs["gold"],
                      "ranked_articles": [r[:20] for r in ranked],
                      "ranked_chunks": [[i for i, _ in r[:20]] for r in rankings]}
                     ).to_parquet(runs_dir / f"{m}.parquet", index=False)
        mpath.write_text(json.dumps(all_metrics, ensure_ascii=False, indent=1), encoding="utf-8")

    rep = resolve_path("reports_dir") / cfg["report_file"]
    rep.write_text(write_report(all_metrics, ks), encoding="utf-8")
    print(f"-> {rep}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
