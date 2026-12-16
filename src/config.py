"""Đọc config.yaml và phân giải đường dẫn tương đối theo thư mục gốc project."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]


def config_path() -> Path:
    """Đường dẫn config.yaml (ghi đè được bằng biến môi trường RAG_CONFIG)."""
    return Path(os.environ.get("RAG_CONFIG", PROJECT_ROOT / "config.yaml"))


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    with open(config_path(), encoding="utf-8") as f:
        return yaml.safe_load(f)


def reload_config() -> dict[str, Any]:
    load_config.cache_clear()
    return load_config()


def resolve_path(key: str) -> Path:
    """Trả về đường dẫn tuyệt đối cho cfg['paths'][key]."""
    p = Path(load_config()["paths"][key])
    return p if p.is_absolute() else PROJECT_ROOT / p
