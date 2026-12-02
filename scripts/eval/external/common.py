"""Shared helpers for the E1 external benchmark adapters."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


class ManifestError(RuntimeError):
    """Raised when a cached source or attachment does not match its manifest hash."""


def cache_root() -> Path:
    home = os.environ.get("MINIHNS_HOME")
    base = Path(home).expanduser() if home else Path.home() / ".mini-harness"
    return base / "eval-cache"


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    hasher.update(path.read_bytes())
    return hasher.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def to_hashable(item: Any) -> Any:
    """Port of tau-bench `to_hashable`, used by the official DB reward hash."""
    if isinstance(item, dict):
        return tuple((key, to_hashable(value)) for key, value in sorted(item.items()))
    if isinstance(item, list):
        return tuple(to_hashable(element) for element in item)
    if isinstance(item, set):
        return tuple(sorted(to_hashable(element) for element in item))
    return item


def consistent_hash(value: Any) -> str:
    """Port of tau-bench `consistent_hash`."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def load_manifest(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ManifestError(f"{path}: manifest must be an object")
    return payload


def write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify_files(entries: list[dict[str, str]], root: Path) -> None:
    for entry in entries:
        relative = entry.get("path", "")
        expected = entry.get("sha256", "")
        path = root / relative
        if not relative or not expected:
            raise ManifestError("manifest file entry needs path and sha256")
        if not path.is_file():
            raise ManifestError(f"missing cached file: {relative}")
        actual = sha256_file(path)
        if actual != expected:
            raise ManifestError(
                f"sha256 mismatch for {relative}: {actual} != {expected}"
            )
