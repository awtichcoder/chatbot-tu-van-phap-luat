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

Chạy dài (vd hybrid_rerank trên CPU, khoảng 4 giây/câu): xếp hạng được lưu dần theo từng nhóm
--batch câu vào reports/runs/_progress/<method>.jsonl; chạy lại cùng lệnh thì bỏ qua câu đã xong.
--max-minutes N dừng gọn sau N phút (mã thoát 3 = chưa xong, chạy lại để tiếp).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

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


UNFINISHED = 3  # mã thoát khi --max-minutes dừng trước khi xong


def _fingerprint(method: str, qa_ids: list[str]) -> str:
    """Gắn tiến độ với đúng phương pháp, tập câu hỏi và cấu hình retrieval."""
    rcfg = load_config()["retrieval"]
    raw = json.dumps([method, qa_ids, rcfg], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def rank_with_progress(search: Callable[[list[str]], list[list[tuple[int, float]]]], method: str,
                       qa_ids: list[str], questions: list[str], progress_file: Path, batch: int,
                       deadline: float | None = None,
                       log: Callable[[str], None] = print
                       ) -> tuple[list[list[tuple[int, float]]], float] | None:
    """Xếp hạng từng nhóm `batch` câu, ghi nối vào progress_file (jsonl) sau mỗi nhóm.

    Chạy lại thì đọc các câu đã có và chỉ làm phần còn lại. File tiến độ của tập câu/cấu hình khác bị bỏ.
    Trả về (rankings theo đúng thứ tự qa_ids, tổng giây xếp hạng qua mọi lần chạy),
    hoặc None nếu hết giờ (deadline, time.time()) trước khi xong.
    """
    fp = _fingerprint(method, qa_ids)
    done: dict[str, list[tuple[int, float]]] = {}
    secs: dict[str, float] = {}
    if progress_file.exists():
        lines = progress_file.read_text(encoding="utf-8").splitlines()
        if lines and json.loads(lines[0]).get("fingerprint") == fp:
            for ln in lines[1:]:
                try:
                    d = json.loads(ln)
                except json.JSONDecodeError:  # dòng cuối ghi dở khi bị ngắt
                    continue
                done[d["qa_id"]] = [(int(i), float(sc)) for i, sc in d["ranking"]]
                secs[d["qa_id"]] = float(d.get("sec", 0.0))
        else:
            log(f"    file tiến độ {progress_file.name} thuộc lần chạy khác, làm lại từ đầu")
            progress_file.unlink()
    if not progress_file.exists():
        progress_file.parent.mkdir(parents=True, exist_ok=True)
        progress_file.write_text(json.dumps({"fingerprint": fp, "method": method}) + "\n", encoding="utf-8")
    elif not progress_file.read_bytes().endswith(b"\n"):  # dòng ghi dở: xuống dòng trước khi ghi tiếp
        with progress_file.open("a", encoding="utf-8") as f:
            f.write("\n")
    todo = [i for i, q in enumerate(qa_ids) if q not in done]
    if done:
        log(f"    đã có {len(done)}/{len(qa_ids)} câu từ lần trước, còn {len(todo)} câu")
    t0 = time.time()
    for start in range(0, len(todo), batch):
        if deadline is not None and time.time() >= deadline:
            log(f"    hết giờ: xong {len(qa_ids) - len(todo) + start}/{len(qa_ids)} câu, chạy lại để tiếp")
            return None
        part = todo[start:start + batch]
        tb = time.time()
        res = search([questions[i] for i in part])
        per_q = (time.time() - tb) / max(len(part), 1)
        with progress_file.open("a", encoding="utf-8") as f:
            for i, r in zip(part, res):
                f.write(json.dumps({"qa_id": qa_ids[i], "sec": per_q,
                                    "ranking": [[int(d), float(sc)] for d, sc in r]}) + "\n")
                done[qa_ids[i]] = r
                secs[qa_ids[i]] = per_q
        n = start + len(part)
        rate = n / max(time.time() - t0, 1e-9)
        log(f"    {len(qa_ids) - len(todo) + n}/{len(qa_ids)} câu ({rate * 60:.1f} câu/phút, "
            f"còn khoảng {(len(todo) - n) / max(rate, 1e-9) / 60:.0f} phút)")
    return [done[q] for q in qa_ids], sum(secs[q] for q in qa_ids)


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
    ap.add_argument("--batch", type=int, default=50, help="số câu mỗi lần lưu tiến độ")
    ap.add_argument("--max-minutes", type=float, default=None,
                    help="dừng gọn sau số phút này (mã thoát 3), chạy lại để tiếp")
    args = ap.parse_args(argv)
    deadline = time.time() + args.max_minutes * 60 if args.max_minutes else None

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
        pfile = runs_dir / "_progress" / f"{m}.jsonl"
        res = rank_with_progress(lambda b: ret.search_many(b, m), m, qs["qa_id"].tolist(),
                                 qs["question"].tolist(), pfile, args.batch, deadline)
        if res is None:
            return UNFINISHED
        rankings, dt = res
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
        pfile.unlink(missing_ok=True)

    rep = resolve_path("reports_dir") / cfg["report_file"]
    rep.write_text(write_report(all_metrics, ks), encoding="utf-8")
    print(f"-> {rep}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
