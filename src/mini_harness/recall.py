"""会话流水召回：在当前项目的历史日志里做字面检索，只回片段。

边界在这里收口：项目锚（发现根）、当前会话排除、200 份上限、200 码点片段、六类脱敏。
工具层只做参数与结果文案；本模块不读 `DispatchContext`，便于在 seam ② 直接判。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: 查询：去首尾空白后的码点上限。
MAX_QUERY_CHARS = 200
#: 查询：空白分隔片段上限（防止超长正则）。
MAX_QUERY_TOKENS = 20
#: 默认与最大返回条数。
DEFAULT_LIMIT = 5
MAX_LIMIT = 20
#: 单条片段上限（Unicode 码点）。
SNIPPET_CHARS = 200
#: 一次调用最多扫描的日志份数（按 mtime 倒序）。
MAX_SESSION_FILES = 200
#: 片段窗口：命中前后各取多少码点。
WINDOW_BEFORE = 60
WINDOW_AFTER = 140
#: 脱敏占位符。
REDACTED = "[REDACTED]"

#: 可召回的记录类型；正文必须来自 `payload.content`。
SEARCHABLE_TYPES = frozenset({"user/message", "tool/result", "model/response"})

#: 先长后短：PEM 块先整体吃掉，避免被后面的键值对规则切碎。
_REDACTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        re.DOTALL,
    ),
    re.compile(r"(?i)\b(?:api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*[\"']?[^\s\"']{8,}"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    # 令牌前后可能紧贴中文或其它词字符，`\b` 会漏；这里按「出现即遮」处理。
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
)

_WHITESPACE = re.compile(r"\s+")


class RecallIOError(RuntimeError):
    """会话目录整体读不动：工具层映射成 `TOOL_IO_FAILED`。"""


@dataclass(frozen=True)
class RecallHit:
    session_id: str
    seq: int
    record_type: str
    ts: datetime
    snippet: str


@dataclass(frozen=True)
class RecallResult:
    hits: tuple[RecallHit, ...]
    searched: int
    skipped_other_project: int
    skipped_no_anchor: int
    skipped_unreadable: int
    skipped_current: int
    skipped_over_cap: int


def normalize_query(query: str) -> str:
    """校验并返回去首尾空白的查询；不合法抛 `ValueError`（工具层映射成参数错误）。"""
    stripped = query.strip()
    if not stripped:
        raise ValueError("query 不能为空")
    if len(stripped) > MAX_QUERY_CHARS:
        raise ValueError(f"query 不能超过 {MAX_QUERY_CHARS} 个码点")
    if "\x00" in stripped:
        raise ValueError("query 不能包含 NUL")
    if len(stripped.split()) > MAX_QUERY_TOKENS:
        raise ValueError(f"query 的空白分隔片段不能超过 {MAX_QUERY_TOKENS} 个")
    return stripped


def query_pattern(query: str) -> re.Pattern[str]:
    """字面、大小写不敏感、空白弹性的查询正则；正则元字符按字面处理。"""
    stripped = normalize_query(query)
    parts = [re.escape(part) for part in stripped.split()]
    return re.compile(r"\s+".join(parts), re.IGNORECASE)


def redact(text: str) -> str:
    """把已知形状的密钥/令牌替换成占位符；best-effort，不保证覆盖所有密钥。"""
    cleaned = text
    for pattern in _REDACTION_PATTERNS:
        cleaned = pattern.sub(REDACTED, cleaned)
    return cleaned


def _same_path(left: str, right: str) -> bool:
    try:
        left_resolved = Path(left).expanduser().resolve()
        right_resolved = Path(right).expanduser().resolve()
    except OSError:
        return False
    return os.path.normcase(str(left_resolved)) == os.path.normcase(str(right_resolved))


def _parse_timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        return datetime.min.replace(tzinfo=UTC)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return datetime.min.replace(tzinfo=UTC)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _parse_record(line: str) -> dict[str, Any] | None:
    try:
        record = json.loads(line)
    except json.JSONDecodeError:
        return None
    return record if isinstance(record, dict) else None


def _read_anchor(path: Path) -> tuple[str | None, bool]:
    """返回 `(project_root, readable)`；`project_root` 为 None 表示没有项目锚。"""
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                record = _parse_record(line)
                if record is None:
                    return None, False
                if record.get("type") != "session/start":
                    continue
                payload = record.get("payload")
                if not isinstance(payload, dict):
                    return None, True
                root = payload.get("project_root")
                return (root if isinstance(root, str) else None), True
    except (OSError, UnicodeDecodeError):
        return None, False
    return None, True


def _cut_inside_marker(text: str, cut: int) -> int:
    """截断点落在 `[REDACTED]` 内部时，退回标记起点，避免留半截。"""
    for marker in re.finditer(re.escape(REDACTED), text):
        if marker.start() < cut < marker.end():
            return marker.start()
    return cut


def _trim_partial_marker(body: str, *, at_start: bool, at_end: bool) -> str:
    """窗口边界可能切在 `[REDACTED]` 中间：把残片整体去掉，别留半截。"""
    if at_start:
        for size in range(len(REDACTED) - 1, 0, -1):
            if body.startswith(REDACTED[-size:]):
                body = body[size:]
                break
    if at_end:
        for size in range(len(REDACTED) - 1, 0, -1):
            if body.endswith(REDACTED[:size]):
                body = body[:-size]
                break
    return body


def _snippet(text: str, match: re.Match[str]) -> str:
    start = max(0, match.start() - WINDOW_BEFORE)
    end = min(len(text), match.end() + WINDOW_AFTER)
    body = _WHITESPACE.sub(" ", text[start:end]).strip()
    body = _trim_partial_marker(body, at_start=start > 0, at_end=end < len(text)).strip()
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    budget = SNIPPET_CHARS - len(prefix) - len(suffix)
    if len(body) > budget:
        cut = max(1, budget - 1)
        body = body[: _cut_inside_marker(body, cut)].rstrip() + "…"
    return prefix + body + ("" if body.endswith("…") else suffix)


def _scan_hits(path: Path, session_id: str, pattern: re.Pattern[str]) -> list[RecallHit] | None:
    """扫一份日志；坏行 / 读失败返回 None，由调用方计为「不可读」。"""
    hits: list[RecallHit] = []
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                record = _parse_record(line)
                if record is None:
                    return None
                record_type = record.get("type")
                if record_type not in SEARCHABLE_TYPES:
                    continue
                payload = record.get("payload")
                if not isinstance(payload, dict):
                    continue
                content = payload.get("content")
                seq = record.get("seq")
                if not isinstance(content, str) or not isinstance(seq, int):
                    continue
                cleaned = redact(content)
                match = pattern.search(cleaned)
                if match is None:
                    continue
                hits.append(
                    RecallHit(
                        session_id=session_id,
                        seq=seq,
                        record_type=str(record_type),
                        ts=_parse_timestamp(record.get("ts")),
                        snippet=_snippet(cleaned, match),
                    )
                )
    except (OSError, UnicodeDecodeError):
        return None
    return hits


def search(
    *,
    session_dir: Path,
    project_root: str,
    current_session_id: str,
    query: str,
    limit: int = DEFAULT_LIMIT,
) -> RecallResult:
    """在当前项目的会话目录里检索；目录整体读不动抛 `RecallIOError`。"""
    pattern = query_pattern(query)
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit 必须在 1-{MAX_LIMIT} 之间")
    if not session_dir.is_dir():
        return RecallResult((), 0, 0, 0, 0, 0, 0)
    try:
        candidates = sorted(
            (path for path in session_dir.glob("*.jsonl") if path.is_file()),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
    except OSError as error:
        raise RecallIOError(str(error)) from error

    over_cap = max(0, len(candidates) - MAX_SESSION_FILES)
    searched = 0
    skipped_other = 0
    skipped_no_anchor = 0
    skipped_unreadable = 0
    skipped_current = 0
    hits: list[RecallHit] = []
    for path in candidates[:MAX_SESSION_FILES]:
        if path.stem == current_session_id:
            skipped_current += 1
            continue
        anchor, readable = _read_anchor(path)
        if not readable:
            skipped_unreadable += 1
            continue
        if anchor is None:
            skipped_no_anchor += 1
            continue
        if not _same_path(anchor, project_root):
            skipped_other += 1
            continue
        file_hits = _scan_hits(path, path.stem, pattern)
        if file_hits is None:
            skipped_unreadable += 1
            continue
        searched += 1
        hits.extend(file_hits)

    # 先 session_id 升序、seq 倒序，再按 ts 倒序（稳定排序保留前一组次序作为并列次序）。
    hits.sort(key=lambda hit: (hit.session_id, -hit.seq))
    hits.sort(key=lambda hit: hit.ts, reverse=True)
    return RecallResult(
        hits=tuple(hits[:limit]),
        searched=searched,
        skipped_other_project=skipped_other,
        skipped_no_anchor=skipped_no_anchor,
        skipped_unreadable=skipped_unreadable,
        skipped_current=skipped_current,
        skipped_over_cap=over_cap,
    )
