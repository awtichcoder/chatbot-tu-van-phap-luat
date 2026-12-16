"""So sánh 2 lần chạy retrieval (trước/sau) cho cùng một phương pháp.

Chạy:  python -m src.eval.compare_runs --before reports/runs/before_fix --after reports/runs \
           --method bm25 --out reports/retrieval_before_after.md
Mỗi thư mục cần <method>.parquet (qa_id, gold, ranked_articles) do retrieval_eval tạo ra.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from src.config import load_config, resolve_path
from src.eval.retrieval_eval import metrics_for

COLS = ["recall@1", "recall@5", "recall@10", "mrr@10", "hit@10"]


def _load(run_dir: Path, method: str, areas: pd.Series) -> pd.DataFrame:
    df = pd.read_parquet(run_dir / f"{method}.parquet")
    df["gold"] = df["gold"].map(list)
    df["ranked_articles"] = df["ranked_articles"].map(list)
    df["area"] = df["qa_id"].map(areas).fillna("(trống)")
    return df


def _m(df: pd.DataFrame) -> dict[str, float]:
    return metrics_for(df["ranked_articles"].tolist(), df["gold"].tolist(), [1, 5, 10])


def _row(name: str, b: pd.DataFrame, a: pd.DataFrame) -> str:
    mb, ma = _m(b), _m(a)
    cells = [f"{mb[c]:.3f} → {ma[c]:.3f} ({ma[c] - mb[c]:+.3f})" for c in COLS]
    return f"| {name} | {len(b)} → {len(a)} | " + " | ".join(cells) + " |"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--method", default="bm25")
    ap.add_argument("--out", required=True)
    ap.add_argument("--areas", nargs="*", default=None, help="lĩnh vực cần so (mặc định: top 12 + Thuế)")
    args = ap.parse_args(argv)

    c = load_config()["data"]
    qa = pd.read_parquet(resolve_path("processed_dir") / c["outputs"]["qa"], columns=["id", "area"])
    areas = qa.set_index("id")["area"]
    b, a = _load(Path(args.before), args.method, areas), _load(Path(args.after), args.method, areas)

    head = ("| Tập | Số câu (trước → sau) | " + " | ".join(x.replace("recall", "Recall").replace("mrr", "MRR")
                                                    .replace("hit", "Hit") for x in COLS) + " |")
    sep = "|" + "---|" * (len(COLS) + 2)
    lines = [f"# So sánh retrieval trước/sau sửa kho luật — {args.method}\n",
             "Mỗi ô: `trước → sau (chênh lệch)`. \"Trước\" = kho có 20 văn bản lỗi bị loại; \"sau\" = đã bổ sung "
             "bản đúng, sửa 13 tiêu đề, giữ 1 bản Luật Dân số. Tập test được tách lại theo điều luật nên "
             "hai lần có tập câu hỏi khác nhau; dòng \"Câu chung\" chỉ tính câu có mặt ở cả hai tập test "
             "với cùng tập điều gold, để tách riêng tác động của việc sửa kho.\n",
             "## Tổng thể\n", head, sep, _row("Toàn bộ tập test (mỗi lần tập riêng)", b, a)]
    key = lambda d: d["qa_id"] + "|" + d["gold"].map(lambda g: ",".join(sorted(g)))  # noqa: E731
    common = set(key(b)) & set(key(a))
    lines.append(_row("Câu chung, cùng gold", b[key(b).isin(common)], a[key(a).isin(common)]))

    tax = "Thuế - Phí - Lệ phí"
    wanted = args.areas or list(dict.fromkeys(
        list(a["area"].value_counts().head(12).index) + [tax]))
    lines += ["\n## Theo lĩnh vực (mỗi lần trên tập test riêng)\n", head, sep]
    for ar in wanted:
        lines.append(_row(ar, b[b["area"] == ar], a[a["area"] == ar]))
    lines += ["\n## Thuế: chi tiết\n", head, sep,
              _row("Thuế — toàn bộ", b[b["area"] == tax], a[a["area"] == tax]),
              _row("Thuế — câu chung, cùng gold", b[(b["area"] == tax) & key(b).isin(common)],
                   a[(a["area"] == tax) & key(a).isin(common)])]
    qlt = "38/2019/QH14#"
    has_qlt = lambda d: d["gold"].map(lambda g: any(x.startswith(qlt) for x in g))  # noqa: E731
    lines.append(f"\nCâu test có gold thuộc Luật Quản lý thuế 2019 (38/2019/QH14): "
                 f"trước {int(has_qlt(b).sum())} (nội dung là Luật Dân số) → sau {int(has_qlt(a).sum())}.")
    sub = a[has_qlt(a)]
    if len(sub):
        m = _m(sub)
        lines.append(f"Sau sửa, trên các câu này: Recall@5={m['recall@5']:.3f}, Recall@10={m['recall@10']:.3f}, "
                     f"MRR@10={m['mrr@10']:.3f}, Hit@10={m['hit@10']:.3f}.")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
