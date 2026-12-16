#!/usr/bin/env python3
"""反馈台账入口：agent 自报、用户反馈、去重、复发统计与状态回写。

用法见 docs/design/0001-harness-self-evolution-loop.md §14.2。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = common.default_ledger()

STRONG_EVIDENCE = frozenset({"session-log", "command", "test", "report", "file", "issue"})
EVIDENCE_KINDS = frozenset({"session-log", "command", "test", "file", "issue", "report", "url"})


def _evidence_item(kind: str, ref: str, base: Path, note: str = "") -> dict[str, Any]:
    item: dict[str, Any] = {"kind": kind, "ref": ref}
    if note:
        item["note"] = note
    if kind in {"session-log", "file", "report"}:
        path = Path(ref.split("#", 1)[0]).expanduser()
        if not path.is_absolute():
            path = base / path
        digest = common.file_digest(path)
        if digest:
            item["digest"] = digest
        else:
            item["unverified"] = True
    return item


def _parse_evidence(raw: str, base: Path) -> dict[str, Any]:
    if "=" in raw:
        prefix, _, rest = raw.partition("=")
        if prefix in EVIDENCE_KINDS and rest:
            return _evidence_item(prefix, rest, base)
    if raw.startswith(("http://", "https://")):
        return _evidence_item("url", raw, base)
    if raw.startswith("pytest:"):
        return _evidence_item("test", raw, base)
    if raw.startswith("cmd:"):
        return _evidence_item("command", raw, base)
    if raw.endswith(".jsonl") or "#" in raw:
        return _evidence_item("session-log", raw, base)
    return _evidence_item("file", raw, base)


def _collect_evidence(args: argparse.Namespace) -> list[dict[str, Any]]:
    evidence = [_parse_evidence(raw, REPO_ROOT) for raw in args.evidence]
    if args.session_log:
        ref = args.session_log
        if args.session_seq is not None:
            ref = f"{ref}#{args.session_seq}"
        evidence.append(_evidence_item("session-log", ref, REPO_ROOT))
    if args.issue_url:
        evidence.append(_evidence_item("issue", args.issue_url, REPO_ROOT))
    # 去重，保留首次出现的顺序。
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in evidence:
        key = (str(item["kind"]), str(item["ref"]))
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique[: common.MAX_EVIDENCE]


def _build_report(args: argparse.Namespace, channel: str) -> dict[str, Any]:
    evidence = _collect_evidence(args)
    if not evidence:
        raise SystemExit("缺证据：至少给 --evidence、--session-log 或 --issue-url 之一")
    strong = [item for item in evidence if item["kind"] in STRONG_EVIDENCE]
    if not strong:
        raise SystemExit(
            "证据不足：URL 只能作参考，至少需要 session-log/command/test/report/file 之一"
        )
    if args.confidence == "measured" and not any(
        item["kind"] in {"session-log", "command", "test", "report"} for item in evidence
    ):
        raise SystemExit("confidence=measured 需要 session-log/command/test/report 证据")

    scope = args.scope or common.default_scope(args.component)
    key = args.key or args.symptom
    reporter: dict[str, Any] = {"kind": "agent" if channel == "agent" else "human"}
    if args.reporter:
        reporter["id"] = args.reporter
    if args.session_id:
        reporter["session_id"] = args.session_id
    if args.model:
        reporter["model"] = args.model

    record: dict[str, Any] = {
        "schema": common.SCHEMA,
        "kind": "report",
        "id": common.new_id(),
        "created_at": common.iso(common.now_utc()),
        "channel": channel,
        "reporter": reporter,
        "scope": scope,
        "component": args.component,
        "symptom": args.symptom[: common.MAX_SYMPTOM],
        "severity": args.severity,
        "confidence": args.confidence,
        "fingerprint": common.fingerprint(scope, args.component, key),
        "evidence": evidence,
    }
    if args.expected:
        record["expected"] = args.expected
    if args.actual:
        record["actual"] = args.actual
    if args.note:
        record["note"] = args.note
    if args.tag:
        record["tags"] = sorted(set(args.tag))
    if args.issue_url:
        record["origin"] = {"url": args.issue_url}
    return record


def _is_duplicate(
    records: list[dict[str, Any]],
    record: dict[str, Any],
    moment: Any,
) -> dict[str, Any] | None:
    wanted = common.evidence_key(record["evidence"])
    for existing in reversed(records):
        if existing.get("kind") != "report":
            continue
        if existing.get("fingerprint") != record["fingerprint"]:
            continue
        try:
            created = common.parse_iso(str(existing["created_at"]))
        except (KeyError, ValueError):
            continue
        if abs(moment - created) > timedelta(hours=common.DEDUPE_WINDOW_HOURS):
            continue
        if common.evidence_key(list(existing.get("evidence", []))) == wanted:
            return existing
    return None


def _fingerprint_count(records: list[dict[str, Any]], fingerprint: str) -> int:
    return sum(
        1
        for record in records
        if record.get("kind") == "report" and record.get("fingerprint") == fingerprint
    )


def _append_report(ledger: Path, record: dict[str, Any], as_json: bool) -> int:
    records, _corrupt = common.read_records(ledger)
    moment = common.parse_iso(record["created_at"])
    duplicate = _is_duplicate(records, record, moment)
    if duplicate is not None:
        result = {
            "status": "duplicate",
            "fingerprint": record["fingerprint"],
            "existing": duplicate.get("id"),
        }
        if as_json:
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        else:
            print(
                f"重复：fingerprint={record['fingerprint']} 已存在（{duplicate.get('id')}），"
                "同证据 24 小时内不重复记账"
            )
        return 0
    common.append_record(ledger, record)
    count = _fingerprint_count([*records, record], record["fingerprint"])
    result = {
        "status": "appended",
        "fingerprint": record["fingerprint"],
        "count": count,
        "id": record["id"],
    }
    if as_json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        print(f"已记账：{record['id']} fingerprint={record['fingerprint']} 第 {count} 次")
    return 0


def _latest_status(records: list[dict[str, Any]], fingerprint: str) -> dict[str, Any] | None:
    latest: dict[str, Any] | None = None
    for record in records:
        if record.get("kind") != "status" or record.get("fingerprint") != fingerprint:
            continue
        if latest is None or str(record.get("created_at", "")) >= str(latest.get("created_at", "")):
            latest = record
    return latest


def _status_history(records: list[dict[str, Any]], fingerprint: str) -> set[str]:
    return {
        str(record.get("status"))
        for record in records
        if record.get("kind") == "status" and record.get("fingerprint") == fingerprint
    }


def _week_key(value: str) -> str:
    try:
        moment = common.parse_iso(value)
    except ValueError:
        return ""
    iso = moment.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _metrics(records: list[dict[str, Any]], moment: Any, window_days: int) -> dict[str, Any]:
    window = timedelta(days=window_days)
    reports = [
        record
        for record in records
        if record.get("kind") == "report"
        and record.get("fingerprint")
        and moment - common.parse_iso(str(record.get("created_at", ""))) <= window
    ]
    by_fingerprint: dict[str, list[dict[str, Any]]] = {}
    for report in reports:
        by_fingerprint.setdefault(str(report.get("fingerprint", "")), []).append(report)
    multi_week = {
        fingerprint
        for fingerprint, items in by_fingerprint.items()
        if len({_week_key(str(item.get("created_at", ""))) for item in items}) >= 2
    }

    aggregated = {item["fingerprint"]: item for item in _aggregate(records, moment)}
    candidates: set[str] = {
        fingerprint
        for fingerprint, item in aggregated.items()
        if fingerprint in by_fingerprint and item["reasons"]
    }
    accepted = {
        fingerprint
        for fingerprint in candidates
        if _status_history(records, fingerprint) & {"accepted", "fixed"}
    }
    fixed_ever = {
        fingerprint
        for fingerprint in by_fingerprint
        if "fixed" in _status_history(records, fingerprint)
    }
    reopened = {
        fingerprint
        for fingerprint in fixed_ever
        if aggregated.get(fingerprint, {}).get("state") == "reopened"
    }

    def rate(numerator: int, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    return {
        "schema": "mini.feedback.metrics.v1",
        "generated_at": common.iso(moment),
        "window_days": window_days,
        "sources": {
            "ledger": "docs/feedback/ledger.jsonl",
            "reports": "kind=report",
            "status": "kind=status",
        },
        "recurrence_rate": {
            "value": rate(len(multi_week), len(by_fingerprint)),
            "numerator": len(multi_week),
            "denominator": len(by_fingerprint),
            "formula": "窗口内跨 ≥2 个 ISO 周出现的 fingerprint / 窗口内有报告的 fingerprint",
        },
        "candidate_acceptance_rate": {
            "value": rate(len(accepted), len(candidates)),
            "numerator": len(accepted),
            "denominator": len(candidates),
            "formula": "有 accepted/fixed 状态的候选 fingerprint / 候选 fingerprint",
        },
        "post_fix_regression_rate": {
            "value": rate(len(reopened), len(fixed_ever)),
            "numerator": len(reopened),
            "denominator": len(fixed_ever),
            "formula": "fixed 后 reopened 的 fingerprint / 曾 fixed 的 fingerprint",
        },
    }


def _cmd_metrics(args: argparse.Namespace) -> int:
    records, corrupt = common.read_records(Path(args.ledger).expanduser())
    result = _metrics(records, common.now_utc(), args.window_days)
    result["corrupt"] = corrupt
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    def show(value: object) -> str:
        return "null" if value is None else str(value)

    lines = [
        "# 反馈收敛指标",
        "",
        f"- 窗口：最近 {result['window_days']} 天；坏行：{corrupt}",
        f"- 同类问题复发率：{show(result['recurrence_rate']['value'])}"
        f"（{result['recurrence_rate']['numerator']}/{result['recurrence_rate']['denominator']}）",
        f"- 候选接受率：{show(result['candidate_acceptance_rate']['value'])}"
        f"（{result['candidate_acceptance_rate']['numerator']}/"
        f"{result['candidate_acceptance_rate']['denominator']}）",
        f"- 修复后回归率：{show(result['post_fix_regression_rate']['value'])}"
        f"（{result['post_fix_regression_rate']['numerator']}/"
        f"{result['post_fix_regression_rate']['denominator']}）",
        "",
        "口径见 docs/design/0001-harness-self-evolution-loop.md §15.1；每周一次。",
    ]
    print("\n".join(lines))
    return 0


def _aggregate(records: list[dict[str, Any]], moment: Any) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        if record.get("kind") != "report":
            continue
        groups.setdefault(str(record.get("fingerprint", "")), []).append(record)

    items: list[dict[str, Any]] = []
    window = timedelta(days=common.RECURRENCE_WINDOW_DAYS)
    for fingerprint, reports in groups.items():
        reports.sort(key=lambda item: str(item.get("created_at", "")))
        latest = reports[-1]
        channels = sorted({str(item.get("channel", "")) for item in reports})
        sessions = {
            str(item.get("reporter", {}).get("session_id", ""))
            for item in reports
            if item.get("reporter", {}).get("session_id")
        }
        days = {str(item.get("created_at", ""))[:10] for item in reports}
        recent = [
            item for item in reports if moment - common.parse_iso(str(item["created_at"])) <= window
        ]
        recent_days = {str(item.get("created_at", ""))[:10] for item in recent}
        recent_sessions = {
            str(item.get("reporter", {}).get("session_id", ""))
            for item in recent
            if item.get("reporter", {}).get("session_id")
        }
        severity = max(
            (str(item.get("severity", "nit")) for item in reports),
            key=lambda value: common.SEVERITY_RANK.get(value, 0),
        )
        reasons: list[str] = []
        if severity == "blocker":
            reasons.append("存在 blocker")
        if len(recent) >= common.RECURRENCE_THRESHOLD and (
            len(recent_days) >= 2 or len(recent_sessions) >= 2
        ):
            reasons.append("14 天内 ≥3 次且跨天/跨会话")
        if set(channels) == {"agent", "user"} and len(reports) >= 2:
            reasons.append("双渠道复现")

        status = _latest_status(records, fingerprint)
        state = "new" if len(reports) < common.RECURRENCE_THRESHOLD else "recurring"
        if reasons:
            state = "candidate"
        if status is not None:
            state = str(status.get("status", state))
            status_index = max(
                (
                    index
                    for index, record in enumerate(records)
                    if record.get("kind") == "status" and record.get("fingerprint") == fingerprint
                ),
                default=-1,
            )
            latest_report_index = max(
                (
                    index
                    for index, record in enumerate(records)
                    if record.get("kind") == "report" and record.get("fingerprint") == fingerprint
                ),
                default=-1,
            )
            if state == "fixed" and latest_report_index > status_index:
                state = "reopened"

        items.append(
            {
                "fingerprint": fingerprint,
                "state": state,
                "count": len(reports),
                "recent_count": len(recent),
                "channels": channels,
                "sessions": len(sessions),
                "days": len(days),
                "scope": latest.get("scope"),
                "component": latest.get("component"),
                "symptom": latest.get("symptom"),
                "severity": severity,
                "confidence": latest.get("confidence"),
                "first_seen": reports[0].get("created_at"),
                "last_seen": latest.get("created_at"),
                "reasons": reasons,
                "latest_id": latest.get("id"),
                "status_reason": status.get("reason") if status else None,
            }
        )

    order = {
        "candidate": 0,
        "reopened": 1,
        "recurring": 2,
        "new": 3,
        "accepted": 4,
        "fixed": 5,
        "dismissed": 6,
    }
    items.sort(
        key=lambda item: (
            order.get(str(item["state"]), 9),
            -common.SEVERITY_RANK.get(str(item["severity"]), 0),
            -int(item["count"]),
        )
    )
    return items


def _markdown(items: list[dict[str, Any]], corrupt: int, ledger: Path) -> str:
    lines = [
        "# 反馈台账",
        "",
        f"- 台账：`{ledger}`",
        f"- 指纹数：{len(items)}；"
        f"候选：{sum(1 for item in items if item['state'] == 'candidate')}；坏行：{corrupt}",
        "",
        "| 状态 | 次数 | 渠道 | 组件 | 严重度 | 最近 | 指纹 | 症状 |",
        "|---|---:|---|---|---|---|---|---|",
    ]
    for item in items:
        symptom = str(item["symptom"] or "").replace("|", "\\|")
        lines.append(
            f"| {item['state']} | {item['count']} | {'+'.join(item['channels'])} | "
            f"{item['component']} | {item['severity']} | {item['last_seen']} | "
            f"`{item['fingerprint']}` | {symptom} |"
        )
    candidates = [item for item in items if item["state"] == "candidate"]
    if candidates:
        lines.extend(["", "## 候选（待人审）", ""])
        for item in candidates:
            lines.append(
                f"- `{item['fingerprint']}` {item['component']}：{item['symptom']}"
                f"（{item['count']} 次；{'；'.join(item['reasons'])}）"
            )
    else:
        lines.extend(["", "## 候选（待人审）", "", "暂无。"])
    return "\n".join(lines) + "\n"


def _cmd_report(args: argparse.Namespace, channel: str) -> int:
    record = _build_report(args, channel)
    return _append_report(Path(args.ledger).expanduser(), record, args.json)


def _cmd_stats(args: argparse.Namespace) -> int:
    ledger = Path(args.ledger).expanduser()
    records, corrupt = common.read_records(ledger)
    items = _aggregate(records, common.now_utc())
    if args.format == "json":
        print(
            json.dumps(
                {
                    "schema": "mini.feedback.stats.v1",
                    "generated_at": common.iso(common.now_utc()),
                    "ledger": str(ledger),
                    "corrupt": corrupt,
                    "total_reports": sum(1 for record in records if record.get("kind") == "report"),
                    "fingerprints": len(items),
                    "candidates": sum(1 for item in items if item["state"] == "candidate"),
                    "items": items,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
    else:
        print(_markdown(items, corrupt, ledger), end="")
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    records, corrupt = common.read_records(Path(args.ledger).expanduser())
    selected = records[-args.limit :]
    if args.json:
        print(json.dumps({"corrupt": corrupt, "records": selected}, ensure_ascii=False, indent=2))
        return 0
    for record in selected:
        if record.get("kind") == "status":
            print(
                f"{record.get('created_at')} status {record.get('status')} "
                f"{record.get('fingerprint')} {record.get('reason', '')}"
            )
            continue
        print(
            f"{record.get('created_at')} {record.get('channel')} {record.get('component')} "
            f"{record.get('severity')} {record.get('fingerprint')} {record.get('symptom')}"
        )
    if corrupt:
        print(f"坏行：{corrupt}", file=sys.stderr)
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    ledger = Path(args.ledger).expanduser()
    records, _corrupt = common.read_records(ledger)
    fingerprints = {
        str(record.get("fingerprint", "")) for record in records if record.get("kind") == "report"
    }
    matches = sorted(value for value in fingerprints if value.startswith(args.fingerprint))
    if len(matches) != 1:
        raise SystemExit(f"fingerprint 需要唯一前缀：{args.fingerprint} 命中 {matches}")
    if args.status in {"accepted", "dismissed", "fixed"} and args.by != "human":
        raise SystemExit(f"status={args.status} 只能由人写：加 --by human")
    if not args.reason.strip():
        raise SystemExit("状态变更需要 --reason")
    record = {
        "schema": common.SCHEMA,
        "kind": "status",
        "id": common.new_id("st"),
        "created_at": common.iso(common.now_utc()),
        "fingerprint": matches[0],
        "status": args.status,
        "by": args.by,
        "reason": args.reason,
        "evidence": [_evidence_item("url", args.issue_url, REPO_ROOT)] if args.issue_url else [],
    }
    common.append_record(ledger, record)
    if args.json:
        print(json.dumps(record, ensure_ascii=False, sort_keys=True))
    else:
        print(f"状态已记录：{matches[0]} → {args.status}")
    return 0


def _sections(body: str) -> dict[str, str]:
    result: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("### "):
            current = line[4:].strip()
            result[current] = []
        elif current is not None:
            result[current].append(line)
    return {key: "\n".join(value).strip() for key, value in result.items()}


def _section(sections: dict[str, str], aliases: tuple[str, ...]) -> str:
    for key, value in sections.items():
        lowered = key.lower()
        if any(alias.lower() in lowered for alias in aliases):
            return value
    return ""


def _component_from(text: str) -> str:
    for component in common.COMPONENTS:
        if component in text:
            return component
    return ""


def _cmd_import_issue(args: argparse.Namespace) -> int:
    event = json.loads(Path(args.event).expanduser().read_text(encoding="utf-8"))
    issue = event.get("issue", event)
    if not isinstance(issue, dict):
        raise SystemExit("issue 事件格式不对：缺 issue 对象")
    title = str(issue.get("title") or "")
    body = str(issue.get("body") or "")
    sections = _sections(body)
    component = args.component or _component_from(_section(sections, ("组件", "component")))
    component = component or "unknown"
    symptom = args.symptom or _section(sections, ("症状", "symptom")) or title
    if not symptom.strip():
        raise SystemExit("issue 没有症状字段，也没有标题：加 --symptom")
    severity_text = _section(sections, ("严重", "severity")).lower()
    severity = next(
        (value for value in common.SEVERITIES if value in severity_text),
        "minor",
    )
    expected = _section(sections, ("期望", "expected"))
    actual = _section(sections, ("实际", "actual"))
    raw_evidence = _section(sections, ("证据", "evidence"))
    url = str(issue.get("html_url") or "")
    number = issue.get("number")
    evidence = []
    if url:
        evidence.append(
            {
                "kind": "issue",
                "ref": url,
                "note": raw_evidence[:300] if raw_evidence else "",
            }
        )
    if not evidence:
        raise SystemExit("issue 没有 html_url，无法作为证据")
    scope = args.scope or common.default_scope(component)
    record: dict[str, Any] = {
        "schema": common.SCHEMA,
        "kind": "report",
        "id": common.new_id(),
        "created_at": common.iso(common.now_utc()),
        "channel": "user",
        "reporter": {
            "kind": "human",
            "id": str(issue.get("user", {}).get("login", "")),
        },
        "scope": scope,
        "component": component,
        "symptom": symptom[: common.MAX_SYMPTOM],
        "severity": severity,
        "confidence": "inferred",
        "fingerprint": common.fingerprint(scope, component, args.key or symptom),
        "evidence": evidence,
        "origin": {"issue": number, "url": url},
    }
    if expected:
        record["expected"] = expected
    if actual:
        record["actual"] = actual
    return _append_report(Path(args.ledger).expanduser(), record, args.json)


def _add_report_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--scope", choices=common.SCOPES, default=None)
    parser.add_argument("--component", choices=common.COMPONENTS, required=True)
    parser.add_argument("--symptom", required=True)
    parser.add_argument("--expected", default="")
    parser.add_argument("--actual", default="")
    parser.add_argument("--severity", choices=common.SEVERITIES, default="minor")
    parser.add_argument("--confidence", choices=common.CONFIDENCES, default="inferred")
    parser.add_argument("--evidence", action="append", default=[])
    parser.add_argument("--session-log", default="")
    parser.add_argument("--session-seq", type=int, default=None)
    parser.add_argument("--issue-url", default="")
    parser.add_argument("--key", default="", help="稳定的归并 key；缺省用规范化 symptom")
    parser.add_argument("--tag", action="append", default=[])
    parser.add_argument("--note", default="")
    parser.add_argument("--reporter", default="")
    parser.add_argument("--session-id", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--json", action="store_true")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="mini-harness 反馈台账")
    sub = parser.add_subparsers(dest="command", required=True)

    agent = sub.add_parser("agent", help="agent 自报")
    _add_report_arguments(agent)
    agent.set_defaults(handler=lambda args: _cmd_report(args, "agent"))

    user = sub.add_parser("user", help="用户反馈/代报")
    _add_report_arguments(user)
    user.set_defaults(handler=lambda args: _cmd_report(args, "user"))

    stats = sub.add_parser("stats", help="聚合与候选")
    stats.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    stats.add_argument("--format", choices=("markdown", "json"), default="markdown")
    stats.set_defaults(handler=_cmd_stats)

    metrics = sub.add_parser("metrics", help="每周收敛指标")
    metrics.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    metrics.add_argument("--window-days", type=int, default=28)
    metrics.add_argument("--format", choices=("markdown", "json"), default="markdown")
    metrics.set_defaults(handler=_cmd_metrics)

    listing = sub.add_parser("list", help="看最近记录")
    listing.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(handler=_cmd_list)

    status = sub.add_parser("status", help="回写候选状态")
    status.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    status.add_argument("--fingerprint", required=True)
    status.add_argument("--status", choices=common.STATUSES, required=True)
    status.add_argument("--reason", required=True)
    status.add_argument("--by", choices=("human", "agent"), default="agent")
    status.add_argument("--issue-url", default="")
    status.add_argument("--json", action="store_true")
    status.set_defaults(handler=_cmd_status)

    imported = sub.add_parser("import-issue", help="把 issue 事件导入台账")
    imported.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    imported.add_argument("--event", required=True)
    imported.add_argument("--scope", choices=common.SCOPES, default=None)
    imported.add_argument("--component", choices=common.COMPONENTS, default="")
    imported.add_argument("--symptom", default="")
    imported.add_argument("--key", default="")
    imported.add_argument("--json", action="store_true")
    imported.set_defaults(handler=_cmd_import_issue)

    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
