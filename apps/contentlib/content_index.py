"""Проверка и чтение артефакта content_dist/index.json."""

from __future__ import annotations

import json
from pathlib import Path


def read_content_index(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def direction_count(index: dict) -> int:
    return len(index.get("directions", []))


def require_minimum_directions(index_path: Path, minimum: int = 1) -> int:
    if not index_path.is_file():
        raise RuntimeError(f"Content index not found: {index_path}")
    count = direction_count(read_content_index(index_path))
    if count < minimum:
        raise RuntimeError(f"Content index has {count} directions, expected at least {minimum}")
    return count