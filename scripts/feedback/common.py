#!/usr/bin/env python3
"""反馈台账的共享底座：schema、规范化、指纹、只追加读写。

这里只做本地文件的确定性操作，不联网、不依赖 mini_harness 包。
规格见 docs/design/0001-harness-self-evolution-loop.md。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import tomllib
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = "mini.feedback.v1"
POLICY_SCHEMA = "mini.feedback.policy.v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = Path(__file__).with_name("policy.toml")
DEFAULT_LEDGER_PATH = "docs/feedback/ledger.jsonl"

SCOPES = ("kernel", "scaffold", "eval", "docs", "process", "unknown")
COMPONENTS = (
    "turn-loop",
    "tool-pipeline",
    "file-tools",
    "event-log",
    "provider",
    "context-compaction",
    "fences",
    "host-api",
    "skills",
    "memory",
    "eval",
    "process",
    "docs",
    "unknown",
)
SEVERITIES = ("blocker", "major", "minor", "nit")
CONFIDENCES = ("measured", "inferred", "guess")
CHANNELS = ("agent", "user")
STATUSES = ("accepted", "dismissed", "fixed", "reopened")

# 初始阈值，P1 用真实反馈校准；改这里等于改流程，需要人裁。
RECURRENCE_THRESHOLD = 3
RECURRENCE_WINDOW_DAYS = 14
DEDUPE_WINDOW_HOURS = 24
MAX_SYMPTOM = 500
MAX_EVIDENCE = 20

SEVERITY_RANK = {"blocker": 3, "major": 2, "minor": 1, "nit": 0}

# 组件到层的默认映射；显式 --scope 优先。
KERNEL_COMPONENTS = frozenset(
    {"turn-loop", "event-log", "provider", "context-compaction", "fences"}
)

_HEX = re.compile(r"\b[0-9a-f]{8,}\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d+")
_PUNCT = re.compile(
    r"[\"'`\u201c\u201d\u2018\u2019《》〈〉「」『』【】\[\]{}()（）<>.,;:!?\uff01\uff1f。，；：…·|/\\]+"
)
_SPACE = re.compile(r"\s+")


def now_utc() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def default_scope(component: str) -> str:
    if component in KERNEL_COMPONENTS:
        return "kernel"
    if component == "eval":
        return "eval"
    if component in {"process", "docs"}:
        return component
    return "scaffold"


def load_policy(path: Path | None = None) -> dict[str, Any]:
    """读已批准的流程配置；缺失或 schema 不对直接失败，不带默认值降级。"""
    target = path or POLICY_PATH
    try:
        data = tomllib.loads(target.read_text(encoding="utf-8"))
    except OSError as error:
        raise SystemExit(f"读 policy 失败：{target}：{error}") from error
    except tomllib.TOMLDecodeError as error:
        raise SystemExit(f"policy TOML 解析失败：{target}：{error}") from error
    if data.get("schema") != POLICY_SCHEMA:
        raise SystemExit(f"policy schema 不是 {POLICY_SCHEMA}：{target}")
    return data


def default_ledger() -> Path:
    policy = load_policy()
    raw = str(policy.get("ledger", {}).get("path", DEFAULT_LEDGER_PATH))
    return (REPO_ROOT / raw).resolve()


def normalize(text: str) -> str:
    """把措辞差异压到可比较的 key；数字与 ID 用占位符保留位置。"""
    value = unicodedata.normalize("NFKC", text).lower()
    value = _HEX.sub(" id ", value)
    value = _NUMBER.sub(" n ", value)
    value = _PUNCT.sub(" ", value)
    value = _SPACE.sub(" ", value).strip()
    return value[:120]


def fingerprint(scope: str, component: str, key: str) -> str:
    payload = f"{scope}|{component}|{normalize(key)}".encode()
    return hashlib.sha256(payload).hexdigest()[:16]


def file_digest(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return f"sha256:{digest.hexdigest()}"


def evidence_key(evidence: list[dict[str, Any]]) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((str(item.get("kind", "")), str(item.get("ref", ""))) for item in evidence))


def read_records(path: Path) -> tuple[list[dict[str, Any]], int]:
    """读台账；坏行跳过并计数，不重写、不抛。文件不存在视为空。"""
    records: list[dict[str, Any]] = []
    corrupt = 0
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return records, corrupt
    except OSError as error:
        raise SystemExit(f"读台账失败：{path}：{error}") from error
    for line in lines:
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            corrupt += 1
            continue
        if not isinstance(record, dict) or record.get("schema") != SCHEMA:
            corrupt += 1
            continue
        if record.get("kind") not in {"report", "status"}:
            corrupt += 1
            continue
        records.append(record)
    return records, corrupt


def append_record(path: Path, record: dict[str, Any]) -> None:
    """单行 O_APPEND 写入；读者不会看到半行（同一文件系统上的本地写者）。"""
    validate_record(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    payload = line.encode("utf-8")
    descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
    try:
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def validate_record(record: dict[str, Any]) -> None:
    if record.get("schema") != SCHEMA:
        raise ValueError(f"schema 必须是 {SCHEMA}")
    kind = record.get("kind")
    common_fields = {"schema", "kind", "id", "created_at"}
    missing = sorted(common_fields - set(record))
    if missing:
        raise ValueError(f"缺字段：{missing}")
    if kind == "report":
        required = {
            "channel",
            "reporter",
            "scope",
            "component",
            "symptom",
            "severity",
            "confidence",
            "fingerprint",
            "evidence",
        }
        missing = sorted(required - set(record))
        if missing:
            raise ValueError(f"report 缺字段：{missing}")
        evidence = record.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            raise ValueError("report 至少需要一条 evidence")
    elif kind == "status":
        required = {"fingerprint", "status", "by", "reason"}
        missing = sorted(required - set(record))
        if missing:
            raise ValueError(f"status 缺字段：{missing}")
    else:
        raise ValueError(f"未知 kind：{kind}")


def new_id(prefix: str = "fb") -> str:
    stamp = now_utc().strftime("%Y%m%dT%H%M%S")
    return f"{prefix}-{stamp}-{secrets.token_hex(3)}"
