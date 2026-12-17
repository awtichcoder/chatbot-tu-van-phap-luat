"""Lớp gọi LLM dùng chung cho mọi nhà cung cấp (config llm.provider).

- call_llm(prompt_file, user_input, effort, json_mode) -> dict(text, usage, model, ...)
- Retry exponential backoff (429/5xx/timeout, tối đa llm.max_retries lần).
- Cache theo hash(provider + model + tên/nội dung prompt + input + effort + json_mode) vào data/cache/.
- Ghi mỗi lần gọi vào logs/usage.csv. KHÔNG bao giờ ghi/in API key.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

from dotenv import load_dotenv

from src.config import load_config, resolve_path
from src.llm.providers import LLMConfigError, Provider, make_provider

__all__ = ["call_llm", "check_provider", "get_provider", "get_model", "redact", "LLMConfigError"]

USAGE_COLUMNS = [
    "timestamp", "provider", "prompt_file", "api_mode", "model_sent", "model_returned",
    "input_tokens", "output_tokens", "cost_usd", "latency_s", "cached", "status",
]
T = TypeVar("T")
_providers: dict[str, Provider] = {}


# ---------------------------------------------------------------- provider
def get_provider(name: str | None = None) -> Provider:
    """Provider theo tên; không truyền thì lấy biến môi trường LLM_PROVIDER, rồi llm.provider trong config."""
    load_dotenv(resolve_path("env_file"), override=False)
    llm = load_config()["llm"]
    name = name or os.environ.get("LLM_PROVIDER", "").strip() or llm["provider"]
    if name not in _providers:
        _providers[name] = make_provider(name, llm)
    return _providers[name]


def check_provider(name: str | None = None) -> str:
    """Kiểm tra cấu hình provider; trả về mô tả an toàn (key chỉ hiện độ dài + 4 ký tự cuối)."""
    return get_provider(name).check()


def get_model(name: str | None = None) -> str:
    return get_provider(name).model


def redact(msg: str, name: str | None = None) -> str:
    try:
        return get_provider(name).redact(msg)
    except Exception:  # noqa: BLE001
        return msg


# ---------------------------------------------------------------- prompt & cache
def _read_prompt(prompt_file: str) -> str:
    p = Path(prompt_file)
    if not p.is_absolute() and not p.exists():
        p = resolve_path("prompts_dir") / prompt_file
    return p.read_text(encoding="utf-8")


def _cache_key(provider: str, model: str, prompt_file: str, instructions: str, user_input: str,
               effort: str, json_mode: bool) -> str:
    raw = json.dumps([provider, model, Path(prompt_file).name, instructions, user_input, effort,
                      json_mode], ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_get(key: str) -> dict[str, Any] | None:
    f = resolve_path("cache_dir") / f"{key}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _cache_put(key: str, value: dict[str, Any]) -> None:
    d = resolve_path("cache_dir")
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- usage log
def estimate_cost(input_tokens: int, output_tokens: int, provider: Provider) -> float:
    pr = provider.pricing()
    return input_tokens / 1e6 * pr["input_per_1m"] + output_tokens / 1e6 * pr["output_per_1m"]


def _log_usage(row: dict[str, Any]) -> None:
    path = resolve_path("usage_log")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            header = f.readline().strip().split(",")
        if header != USAGE_COLUMNS:  # đổi định dạng cột -> giữ file cũ, mở file mới
            path.rename(path.with_name(f"{path.stem}.{datetime.now():%Y%m%d%H%M%S}.old.csv"))
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=USAGE_COLUMNS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in USAGE_COLUMNS})


# ---------------------------------------------------------------- retry
def _with_retry(fn: Callable[[], T], provider: Provider) -> T:
    llm = load_config()["llm"]
    attempts = int(llm["max_retries"])
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if not provider.is_retryable(e) or i == attempts - 1:
                raise
            time.sleep(min(llm["backoff_base_s"] * 2 ** i, llm["backoff_max_s"]) + random.uniform(0, 1))
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------- main API
def call_llm(prompt_file: str, user_input: str, effort: str = "low", json_mode: bool = False,
             *, provider: str | None = None, api_mode: str | None = None,
             use_cache: bool | None = None) -> dict[str, Any]:
    """Gọi LLM với system prompt lấy từ prompt_file (tên file trong prompts/ hoặc đường dẫn).

    Trả về dict(text, usage{input_tokens, output_tokens}, model, provider, api_mode,
    latency_s, cost_usd, cached).
    """
    llm = load_config()["llm"]
    prov = get_provider(provider)
    mode = api_mode or prov.mode
    model = prov.model
    instructions = _read_prompt(prompt_file)
    cache_on = llm["cache_enabled"] if use_cache is None else use_cache
    key = _cache_key(prov.name, model, prompt_file, instructions, user_input, effort, json_mode)
    base_row = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "provider": prov.name, "prompt_file": Path(prompt_file).name, "api_mode": mode,
                "model_sent": model}

    if cache_on and (hit := _cache_get(key)) is not None:
        _log_usage({**base_row, "model_returned": hit["model"], **hit["usage"], "cost_usd": 0,
                    "latency_s": 0, "cached": True, "status": "ok"})
        return {**hit, "latency_s": 0.0, "cost_usd": 0.0, "cached": True}

    t0 = time.perf_counter()
    try:
        text, usage, model_ret = _with_retry(
            lambda: prov.generate(instructions, user_input, effort, json_mode, mode), prov)
    except Exception as e:
        _log_usage({**base_row, "latency_s": round(time.perf_counter() - t0, 3), "cached": False,
                    "status": f"error:{type(e).__name__}"})
        raise
    latency = round(time.perf_counter() - t0, 3)
    cost = estimate_cost(usage["input_tokens"], usage["output_tokens"], prov)
    _log_usage({**base_row, "model_returned": model_ret, **usage, "cost_usd": round(cost, 6),
                "latency_s": latency, "cached": False, "status": "ok"})
    result = {"text": text, "usage": usage, "model": model_ret, "provider": prov.name, "api_mode": mode}
    if cache_on:
        _cache_put(key, result)
    return {**result, "latency_s": latency, "cost_usd": cost, "cached": False}
