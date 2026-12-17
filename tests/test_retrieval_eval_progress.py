"""Kiểm tra retrieval_eval lưu tiến độ theo nhóm câu và chạy tiếp được (không cần dữ liệu thật)."""
import json

import pytest

from src.eval.retrieval_eval import rank_with_progress

IDS = [f"q{i}" for i in range(7)]
QS = [f"câu {i}" for i in range(7)]


class Search:
    def __init__(self, fail_after=None):
        self.seen = []
        self.fail_after = fail_after

    def __call__(self, batch):
        if self.fail_after is not None and len(self.seen) >= self.fail_after:
            raise KeyboardInterrupt
        self.seen.extend(batch)
        return [[(int(q.split()[1]) * 10 + k, 1.0 / (k + 1)) for k in range(3)] for q in batch]


def _expected(q):
    return [(int(q.split()[1]) * 10 + k, 1.0 / (k + 1)) for k in range(3)]


def test_full_run_returns_in_order(tmp_path):
    s = Search()
    rankings, secs = rank_with_progress(s, "bm25", IDS, QS, tmp_path / "p.jsonl", batch=3, log=lambda _: None)
    assert rankings == [_expected(q) for q in QS]
    assert s.seen == QS and secs >= 0


def test_resume_after_interrupt(tmp_path):
    pf = tmp_path / "p.jsonl"
    with pytest.raises(KeyboardInterrupt):
        rank_with_progress(Search(fail_after=3), "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert len(pf.read_text(encoding="utf-8").splitlines()) == 1 + 3  # header + 3 câu đã lưu
    s = Search()
    rankings, _ = rank_with_progress(s, "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == QS[3:]
    assert rankings == [_expected(q) for q in QS]


def test_deadline_stops_and_resumes(tmp_path):
    pf = tmp_path / "p.jsonl"
    assert rank_with_progress(Search(), "bm25", IDS, QS, pf, batch=3, deadline=0.0, log=lambda _: None) is None
    s = Search()
    rankings, _ = rank_with_progress(s, "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == QS and len(rankings) == 7


def test_other_method_or_questions_start_over(tmp_path):
    pf = tmp_path / "p.jsonl"
    rank_with_progress(Search(), "bm25", IDS[:4], QS[:4], pf, batch=2, log=lambda _: None)
    s = Search()
    rank_with_progress(s, "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == QS  # tập câu khác -> làm lại
    s = Search()
    rank_with_progress(s, "dense", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == QS  # phương pháp khác -> làm lại


def test_ignores_half_written_last_line(tmp_path):
    pf = tmp_path / "p.jsonl"
    with pytest.raises(KeyboardInterrupt):
        rank_with_progress(Search(fail_after=3), "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    with pf.open("a", encoding="utf-8") as f:
        f.write('{"qa_id": "q3", "ranki')
    s = Search()
    rankings, _ = rank_with_progress(s, "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == QS[3:] and rankings == [_expected(q) for q in QS]
    s = Search()  # lần chạy sau vẫn đọc đủ, không làm lại câu nào
    rank_with_progress(s, "bm25", IDS, QS, pf, batch=3, log=lambda _: None)
    assert s.seen == []
