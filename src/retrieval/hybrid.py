"""Hybrid bằng Reciprocal Rank Fusion và rerank bằng cross-encoder."""
from __future__ import annotations

from typing import Any


def rrf(rankings: list[list[tuple[int, float]]], k: int = 60,
        limit: int | None = None) -> list[tuple[int, float]]:
    """score(d) = sum_r 1 / (k + rank_r(d)), rank bắt đầu từ 1."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, (doc, _) in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + rank)
    fused = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return fused[:limit] if limit else fused


def load_reranker(model_name: str, max_length: int, fp16: bool, cpu_bf16: bool = False) -> Any:
    import torch
    from sentence_transformers import CrossEncoder

    device = "cuda" if torch.cuda.is_available() else "cpu"
    kwargs: dict[str, Any] = {}
    if fp16 and device == "cuda":
        kwargs["model_kwargs"] = {"torch_dtype": torch.float16}
    elif cpu_bf16 and device == "cpu":
        kwargs["model_kwargs"] = {"torch_dtype": torch.bfloat16}
    return CrossEncoder(model_name, max_length=max_length, device=device, **kwargs)


def rerank(model: Any, query: str, candidates: list[int], texts: list[str],
           batch_size: int = 32) -> list[tuple[int, float]]:
    if not candidates:
        return []
    scores = model.predict([(query, texts[i]) for i in candidates], batch_size=batch_size,
                           show_progress_bar=False)
    return sorted(zip(candidates, map(float, scores)), key=lambda x: -x[1])
