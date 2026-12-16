"""Viết lại câu hỏi đời thường thành truy vấn pháp lý (prompts/rewrite_query.txt) — bật/tắt qua config."""
from __future__ import annotations

import json

from src.config import load_config


def rewrite_query(question: str) -> str:
    cfg = load_config()["retrieval"]["query_rewrite"]
    if not cfg["enabled"]:
        return question
    from src.llm.client import call_llm

    r = call_llm(cfg["prompt_file"], question, effort=cfg["effort"], json_mode=True)
    try:
        d = json.loads(r["text"])
    except json.JSONDecodeError:
        return question
    parts = [question, d.get("truy_van_chinh") or ""]
    parts += [p for p in d.get("truy_van_phu") or [] if isinstance(p, str)]
    parts += [p for p in d.get("tu_khoa") or [] if isinstance(p, str)]
    return " ".join(p for p in parts if p)
