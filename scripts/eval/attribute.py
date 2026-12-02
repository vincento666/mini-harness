"""失败归因：从会话 JSONL 派生可观测标签，不判断真实根因。"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

FAILURE_PRIORITY = (
    "premature_termination",
    "no_verification",
    "loss_of_context",
    "step_repetition",
    "reasoning_action_mismatch",
)
WRITE_TOOLS = frozenset({"write", "edit"})
VERIFY_TOOLS = frozenset({"read", "grep", "glob"})
ACTION_CLAIM = re.compile(r"我会|我将|I will|I'll|going to|let me|准备")
JUDGE_MIN_SAMPLES = 50
JUDGE_MIN_KAPPA = 0.7


def _payload(record: object) -> dict[str, Any]:
    if not isinstance(record, dict):
        return {}
    payload = record.get("payload")
    return payload if isinstance(payload, dict) else {}


def _record_type(record: object) -> object:
    return record.get("type") if isinstance(record, dict) else None


def _tool_calls(payload: dict[str, Any]) -> list[dict[str, Any]]:
    calls = payload.get("tool_calls")
    if not isinstance(calls, list):
        return []
    return [call for call in calls if isinstance(call, dict)]


def _arguments(payload: dict[str, Any]) -> object:
    return payload.get("arguments")


def _normalized(arguments: object) -> str:
    return json.dumps(arguments, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _indexed_tool_calls(records: Sequence[object]) -> list[tuple[int, str, object]]:
    calls: list[tuple[int, str, object]] = []
    for index, record in enumerate(records):
        if _record_type(record) != "tool/call":
            continue
        payload = _payload(record)
        name = payload.get("name")
        if isinstance(name, str):
            calls.append((index, name, _arguments(payload)))
    return calls


def _premature_termination(records: Sequence[object]) -> bool:
    responses = [_payload(record) for record in records if _record_type(record) == "model/response"]
    if not responses:
        return False
    if not _tool_calls(responses[-1]):
        return True
    ends = [_payload(record) for record in records if _record_type(record) == "step/end"]
    return bool(ends) and ends[-1].get("stop_reason") == "MAX_STEPS"


def _no_verification(records: Sequence[object]) -> bool:
    calls = _indexed_tool_calls(records)
    last_write = max(
        (position for position, (_, name, _) in enumerate(calls) if name in WRITE_TOOLS),
        default=None,
    )
    if last_write is None:
        return False
    return not any(name in VERIFY_TOOLS for _, name, _ in calls[last_write + 1 :])


def _loss_of_context(records: Sequence[object]) -> bool:
    compaction = next(
        (
            index
            for index, record in enumerate(records)
            if _record_type(record) == "compaction/summary"
        ),
        None,
    )
    if compaction is None:
        return False
    calls = _indexed_tool_calls(records)

    def read_paths(after: int | None = None, before: int | None = None) -> set[str]:
        paths: set[str] = set()
        for index, name, arguments in calls:
            if name != "read":
                continue
            if after is not None and index <= after:
                continue
            if before is not None and index >= before:
                continue
            if isinstance(arguments, dict):
                path = arguments.get("file_path")
                if isinstance(path, str):
                    paths.add(path)
        return paths

    return bool(read_paths(before=compaction) & read_paths(after=compaction))


def _step_repetition(records: Sequence[object]) -> bool:
    keys = [(name, _normalized(arguments)) for _, name, arguments in _indexed_tool_calls(records)]
    if any(keys[index] == keys[index - 1] for index in range(1, len(keys))):
        return True
    counts = Counter(keys)
    return any(count >= 3 for count in counts.values())


def _reasoning_action_mismatch(records: Sequence[object]) -> bool:
    responses = [_payload(record) for record in records if _record_type(record) == "model/response"]
    for payload in responses[:-1]:
        content = payload.get("content")
        if isinstance(content, str) and ACTION_CLAIM.search(content) and not _tool_calls(payload):
            return True
    return False


def attribute_failures(records: Sequence[object], success: bool) -> list[str]:
    """按固定优先级输出命中的失败类别；成功运行永远为空。"""
    if success:
        return []
    hit = {
        "premature_termination": _premature_termination,
        "no_verification": _no_verification,
        "loss_of_context": _loss_of_context,
        "step_repetition": _step_repetition,
        "reasoning_action_mismatch": _reasoning_action_mismatch,
    }
    return [tag for tag in FAILURE_PRIORITY if hit[tag](records)]


def cohen_kappa(predictions: Sequence[str], labels: Sequence[str]) -> float:
    """标准 Cohen's κ；完全一致且无期望分歧时按 1.0 处理。"""
    pairs = list(zip(predictions, labels, strict=False))
    total = len(pairs)
    if total == 0:
        return 0.0
    observed = sum(1 for prediction, label in pairs if prediction == label) / total
    predicted_counts = Counter(prediction for prediction, _ in pairs)
    label_counts = Counter(label for _, label in pairs)
    expected = sum(
        predicted_counts[key] * label_counts[key]
        for key in set(predicted_counts) | set(label_counts)
    ) / (total * total)
    if expected >= 1.0:
        return 1.0 if observed >= 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def load_calibration(path: Path) -> tuple[float, int] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    kappa = payload.get("kappa")
    samples = payload.get("samples")
    if isinstance(kappa, bool) or not isinstance(kappa, (int, float)):
        return None
    if isinstance(samples, bool) or not isinstance(samples, int):
        return None
    return float(kappa), samples


def judge_fields(calibration: tuple[float, int] | None) -> tuple[None, str]:
    """judge 默认关闭；只有达到样本与 κ 门槛才写「已校准」原因。"""
    if calibration is None:
        return None, "未校准（无校准产物）"
    kappa, samples = calibration
    if samples < JUDGE_MIN_SAMPLES:
        return None, "未校准（人标样本 N<50）"
    if kappa < JUDGE_MIN_KAPPA:
        return None, f"未校准（κ={kappa:g} < 0.7）"
    return None, "已校准但 judge 默认关闭"
