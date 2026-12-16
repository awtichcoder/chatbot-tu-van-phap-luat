"""Tách từ tiếng Việt cho BM25 (underthesea)."""
from __future__ import annotations

import os
import re
from concurrent.futures import ProcessPoolExecutor

RE_TOKEN_OK = re.compile(r"\w", re.UNICODE)


def vi_tokenize(text: str, remove_punct: bool = True) -> list[str]:
    from underthesea import word_tokenize

    toks = word_tokenize(text.lower(), format="text").split()
    if remove_punct:
        toks = [t for t in toks if RE_TOKEN_OK.search(t)]
    return toks


def _tok_batch(args: tuple[list[str], bool]) -> list[list[str]]:
    texts, remove_punct = args
    return [vi_tokenize(t, remove_punct) for t in texts]


def tokenize_many(texts: list[str], remove_punct: bool = True, n_jobs: int = -1,
                  batch: int = 500) -> list[list[str]]:
    """Tách từ song song nhiều tiến trình (kết quả giữ đúng thứ tự)."""
    n = (os.cpu_count() or 1) if n_jobs in (-1, None) else max(1, n_jobs)
    if n == 1 or len(texts) < 2 * batch:
        return _tok_batch((texts, remove_punct))
    chunks = [(texts[i:i + batch], remove_punct) for i in range(0, len(texts), batch)]
    out: list[list[str]] = []
    with ProcessPoolExecutor(max_workers=n) as ex:
        for part in ex.map(_tok_batch, chunks):
            out.extend(part)
    return out
