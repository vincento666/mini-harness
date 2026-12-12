#!/usr/bin/env python3
"""校验 docs/lessons.md 的收件箱纪律与「规则 ↔ 执行器表」。

收件箱纪律（`## Candidate Inbox` 区）：
- `Status: inbox` 的条目不得超过 15 条；超出必须先消化。
- 每条 inbox 必须写全 `Seen` / `Class` / `Date` / `LastSeen` / `Context` /
  `Observation`（或 `Lesson`）/ `Next use`。
- `Class` 只能是 `可执行` / `判断` / `一次性`；`一次性` 不得留在收件箱。
- `Class: 可执行` 必须带 `Executor:`，且路径必须存在；不按时间过期。
- `Class: 判断` 必须带 `Why not executable:`；`LastSeen` 超过 90 天即失败。
- `LastSeen` 晚于 `Date` 时必须写 `Reconfirmed: <path>`，路径必须存在。
- 字段有字符预算，超出即失败；细节应移进 archive / verification。

规则表纪律：
- `enforced` 行的执行器路径必须存在。
- 新增 `enforced` 行的 Evidence 必须包含「红证」和一个存在的路径。
- 退役规则登记在 `docs/lessons-retired.md`，必须有理由、证据路径与日期。
- 传入 `--baseline` 时，active 规则与 baseline 双向一致；删除必须先退役。

用法：
  uv run python scripts/check-lessons.py [lessons.md] [--today YYYY-MM-DD]
      [--retired docs/lessons-retired.md] [--baseline docs/lessons-rules.lock]
退出码：0 通过；1 有结构错误。
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "docs/lessons.md"
DEFAULT_RETIRED = ROOT / "docs/lessons-retired.md"
TABLE_HEADING = "### 规则 ↔ 执行器表"
RETIRED_HEADING = "### 退役规则表"
INBOX_HEADING = "## Candidate Inbox"
HEADER = ["规则", "执行器", "证据", "状态"]
RETIRED_HEADER = ["规则", "原执行器", "退役理由", "证据", "日期"]
INBOX_CAP = 15
CLASSES = {"可执行", "判断", "一次性"}
# 已消化区不甘落后：文件与规则表各有一条预算，超了就得合并/归档，而不是继续长。
FILE_LINE_BUDGET = 260
RULE_ROW_CAP = 20
# 只有判断类受日历寿命限制；可执行类靠执行器与红证，不按时间过期。
INBOX_LIFETIME_DAYS = 90
# 当前最大条目 + 20% 的字段预算；超了把细节移进 archive / verification。
CONTEXT_CAP = 130
OBSERVATION_CAP = 450
NEXT_USE_CAP = 130
WHY_CAP = 200
ENTRY_TOTAL_CAP = 800

# 2026-12-10 之前登记的 enforced 行；新增行不在这个集合里，必须带红证。
GRANDFATHERED = {
    "四道门禁顺序",
    "覆盖率三步不拆",
    "提交前快检",
    "归档前检查",
    "规格结构",
    "分支盘点",
    "依赖方向",
}

BACKTICK_RE = re.compile(r"`([^`]+)`")
PATH_RE = re.compile(
    r"(?<![\w/])((?:docs|scripts|openspec|src|tests|shell|\.githooks)/[^\s|，,、。；;）)`]+)"
)
ENTRY_RE = re.compile(r"^### (L-\d+)[^\n]*", re.MULTILINE)


def table_rows(
    text: str,
    heading: str,
    columns: int,
    header: list[str],
    *,
    required: bool = True,
) -> list[list[str]]:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        raise SystemExit(f"找不到表头：{heading}")

    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("### "):
            break
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != columns:
            raise SystemExit(f"{heading} 行列数不是 {columns}：{line}")
        if all(set(cell) <= {"-", ":", " "} for cell in cells):
            continue
        rows.append(cells)

    if not rows:
        if required:
            raise SystemExit(f"{heading} 下没有数据行")
        return []
    if rows[0] != header:
        raise SystemExit(f"{heading} 表头不对：{rows[0]}")
    return rows[1:]


def looks_like_path(token: str) -> bool:
    return "/" in token or token.endswith(
        (".sh", ".py", ".md", ".toml", ".json", ".yaml", ".yml", ".ts", ".tsx")
    )


def paths_in(cell: str) -> list[str]:
    found = [token for token in BACKTICK_RE.findall(cell) if looks_like_path(token)]
    found += PATH_RE.findall(cell)
    return sorted(set(found))


def exists(candidate: str) -> bool:
    return (ROOT / candidate.split("#", 1)[0]).exists()


def inbox_blocks(text: str) -> list[tuple[str, str]]:
    matches = list(ENTRY_RE.finditer(text))
    if not matches:
        raise SystemExit(f"找不到收件箱：{INBOX_HEADING}")
    blocks: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        stop = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        blocks.append((match.group(1), text[match.start() : stop]))
    return blocks


def field(block: str, name: str) -> str | None:
    match = re.search(rf"^- {re.escape(name)}: (.+)$", block, re.MULTILINE)
    return match.group(1).strip() if match else None


def check_field_budget(entry_id: str, block: str) -> list[str]:
    errors: list[str] = []
    fields = [
        ("Context", field(block, "Context"), CONTEXT_CAP),
        ("Observation", field(block, "Observation") or field(block, "Lesson"), OBSERVATION_CAP),
        ("Next use", field(block, "Next use"), NEXT_USE_CAP),
        ("Why not executable", field(block, "Why not executable"), WHY_CAP),
    ]
    total = 0
    for name, value, cap in fields:
        if value is None:
            continue
        total += len(value)
        if len(value) > cap:
            errors.append(f"{entry_id}: {name} {len(value)} 字符，超过预算 {cap}")
    if total > ENTRY_TOTAL_CAP:
        errors.append(f"{entry_id}: 条目正文合计 {total} 字符，超过预算 {ENTRY_TOTAL_CAP}")
    return errors


def check_inbox(text: str, today: date) -> tuple[list[str], int]:
    errors: list[str] = []
    blocks = inbox_blocks(text)
    seen_ids: set[str] = set()
    inbox = 0

    for entry_id, block in blocks:
        if entry_id in seen_ids:
            errors.append(f"{entry_id}: 编号重复")
        seen_ids.add(entry_id)

        status = field(block, "Status")
        if status is None:
            errors.append(f"{entry_id}: 缺 Status")
            continue
        if status not in {"inbox", "active", "promoted", "rejected"}:
            errors.append(f"{entry_id}: Status 取值不对：{status}")
        if status != "inbox":
            continue

        inbox += 1
        for name in ("Seen", "Class", "Date", "Context"):
            if not field(block, name):
                errors.append(f"{entry_id}: inbox 条目缺 {name}")

        klass = field(block, "Class")
        if klass and klass not in CLASSES:
            errors.append(f"{entry_id}: Class 只能是 {'/'.join(sorted(CLASSES))}，实为 {klass}")
        if klass == "一次性":
            errors.append(f"{entry_id}: 一次性教训不留在收件箱，归档即可")
        if klass == "判断" and not field(block, "Why not executable"):
            errors.append(f"{entry_id}: 判断类必须写 Why not executable")
        if klass == "判断" and field(block, "Executor"):
            errors.append(f"{entry_id}: 判断类不应带 Executor；能执行请改 Class: 可执行")
        if klass == "可执行":
            executor = field(block, "Executor")
            if not executor:
                errors.append(f"{entry_id}: 可执行类必须写 Executor")
            else:
                paths = paths_in(executor)
                if not paths:
                    errors.append(f"{entry_id}: Executor 必须带一个可解析的路径")
                for candidate in paths:
                    if not exists(candidate):
                        errors.append(f"{entry_id}: Executor 路径不存在：{candidate}")

        last_seen = field(block, "LastSeen")
        entry_date = field(block, "Date")
        if not last_seen:
            errors.append(f"{entry_id}: inbox 条目缺 LastSeen（最近一次复发/确认日期）")
        else:
            try:
                last_seen_date = date.fromisoformat(last_seen)
            except ValueError:
                errors.append(f"{entry_id}: LastSeen 不是 ISO 日期：{last_seen}")
            else:
                if last_seen_date > today:
                    errors.append(f"{entry_id}: LastSeen 晚于今天：{last_seen}")
                if entry_date:
                    try:
                        date_value = date.fromisoformat(entry_date)
                    except ValueError:
                        errors.append(f"{entry_id}: Date 不是 ISO 日期：{entry_date}")
                    else:
                        if last_seen_date < date_value:
                            errors.append(f"{entry_id}: LastSeen 早于 Date：{last_seen}")
                        if last_seen_date > date_value:
                            reconfirmed = field(block, "Reconfirmed")
                            if not reconfirmed:
                                errors.append(
                                    f"{entry_id}: LastSeen 晚于 Date，必须写 Reconfirmed 证据"
                                )
                            else:
                                paths = paths_in(reconfirmed)
                                if not paths:
                                    errors.append(f"{entry_id}: Reconfirmed 必须带一个路径")
                                for candidate in paths:
                                    if not exists(candidate):
                                        errors.append(
                                            f"{entry_id}: Reconfirmed 路径不存在：{candidate}"
                                        )
                        if klass == "判断":
                            age = (today - last_seen_date).days
                            if age > INBOX_LIFETIME_DAYS:
                                errors.append(
                                    f"{entry_id}: 已 {age} 天未复发"
                                    f"（上限 {INBOX_LIFETIME_DAYS} 天）："
                                    "归档进 docs/lessons-archive.md，或确认仍在后更新 LastSeen"
                                )

        if not (field(block, "Observation") or field(block, "Lesson")):
            errors.append(f"{entry_id}: inbox 条目缺 Observation / Lesson")
        if not field(block, "Next use"):
            errors.append(f"{entry_id}: inbox 条目缺 Next use")
        errors.extend(check_field_budget(entry_id, block))

    if inbox > INBOX_CAP:
        errors.append(
            f"收件箱 {inbox} 条，超过上限 {INBOX_CAP}：先合并同类并删掉已自证的条目，"
            "原文移进 docs/lessons-archive.md"
        )
    return errors, inbox


def check_table(text: str) -> tuple[list[str], int, int, set[str]]:
    rows = table_rows(text, TABLE_HEADING, 4, HEADER)
    errors: list[str] = []
    enforced = 0
    names: set[str] = set()

    for rule, executor, evidence, status in rows:
        if rule in names:
            errors.append(f"规则表重复规则：{rule}（合并成一行，别按条目复制）")
        names.add(rule)
        if not status.lower().startswith("enforced"):
            continue
        enforced += 1

        if not executor or executor == "无":
            errors.append(f"{rule}: enforced 行没有执行器")
            continue

        for candidate in paths_in(executor):
            if not exists(candidate):
                errors.append(f"{rule}: 执行器路径不存在：{candidate}")

        if rule in GRANDFATHERED:
            continue
        if "红证" not in evidence:
            errors.append(f"{rule}: 新增 enforced 行必须在 Evidence 里写「红证」")
            continue
        proof_paths = paths_in(evidence)
        if not proof_paths:
            errors.append(f"{rule}: 「红证」必须带一个可解析的路径")
            continue
        for candidate in proof_paths:
            if not exists(candidate):
                errors.append(f"{rule}: 红证路径不存在：{candidate}")

    return errors, len(rows), enforced, names


def check_retired(
    text: str, active_names: set[str], today: date
) -> tuple[list[str], int, set[str]]:
    rows = table_rows(text, RETIRED_HEADING, 5, RETIRED_HEADER, required=False)
    errors: list[str] = []
    names: set[str] = set()

    for rule, executor, reason, evidence, retired_date in rows:
        if not rule:
            errors.append("退役规则表有空规则名")
            continue
        if rule in names:
            errors.append(f"退役规则重复：{rule}")
        names.add(rule)
        if rule in active_names:
            errors.append(f"退役规则仍在 active 表：{rule}")
        if not executor:
            errors.append(f"{rule}: 退役行缺原执行器")
        if not reason:
            errors.append(f"{rule}: 退役行缺退役理由")
        paths = paths_in(evidence)
        if not paths:
            errors.append(f"{rule}: 退役行必须带证据路径")
        for candidate in paths:
            if not exists(candidate):
                errors.append(f"{rule}: 退役证据路径不存在：{candidate}")
        try:
            retired_date_value = date.fromisoformat(retired_date)
        except ValueError:
            errors.append(f"{rule}: 退役日期不是 ISO 日期：{retired_date}")
        else:
            if retired_date_value > today:
                errors.append(f"{rule}: 退役日期晚于今天：{retired_date}")

    return errors, len(rows), names


def baseline_names(path: Path) -> list[str]:
    if not path.is_file():
        raise SystemExit(f"缺 baseline：{path}")
    names: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        names.append(name)
    return names


def check_baseline(names: list[str], active_names: set[str], retired_names: set[str]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for name in names:
        if name in seen:
            errors.append(f"baseline 重复规则：{name}")
        seen.add(name)
        if name not in active_names and name not in retired_names:
            errors.append(f"规则被静默删除：{name} 不在 active 或 retired 表")
    for name in sorted(active_names - seen):
        errors.append(f"新增规则未登记 baseline：{name}")
    return errors


def check_budget(text: str, rows: int) -> list[str]:
    errors: list[str] = []
    lines = len(text.splitlines())
    if lines > FILE_LINE_BUDGET:
        errors.append(
            f"本文件 {lines} 行，超过预算 {FILE_LINE_BUDGET} 行：合并同类条目，"
            "把细节移进 docs/lessons-archive.md 或 docs/verification/"
        )
    if rows > RULE_ROW_CAP:
        errors.append(
            f"规则表 {rows} 行，超过预算 {RULE_ROW_CAP} 行：合并同类规则或删掉不再复发的行"
        )
    return errors


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验 lessons 收件箱、规则表与退役证明")
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--today", default=date.today().isoformat(), help="固定时钟，ISO 日期")
    parser.add_argument("--retired", type=Path, default=DEFAULT_RETIRED)
    parser.add_argument("--baseline", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        today = date.fromisoformat(args.today)
    except ValueError:
        print(f"--today 不是 ISO 日期：{args.today}", file=sys.stderr)
        return 1

    path: Path = args.path
    retired_path: Path = args.retired
    for candidate in (path, retired_path):
        if not candidate.is_file():
            print(f"缺文件：{candidate}", file=sys.stderr)
            return 1

    text = path.read_text(encoding="utf-8")
    retired_text = retired_path.read_text(encoding="utf-8")
    inbox_errors, inbox = check_inbox(text, today)
    table_errors, rows, enforced, active_names = check_table(text)
    retired_errors, retired_count, retired_names = check_retired(retired_text, active_names, today)
    budget_errors = check_budget(text, rows)

    baseline_count: int | None = None
    baseline_errors: list[str] = []
    if args.baseline is not None:
        baseline = baseline_names(args.baseline)
        baseline_count = len(baseline)
        baseline_errors = check_baseline(baseline, active_names, retired_names)

    errors = inbox_errors + table_errors + retired_errors + budget_errors + baseline_errors
    if errors:
        print("lessons 校验未通过：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    summary = (
        f"lessons 校验通过：收件箱 {inbox} 条（上限 {INBOX_CAP}），"
        f"规则表 {rows} 行（上限 {RULE_ROW_CAP}），{enforced} 条 enforced，"
        f"退役 {retired_count} 条，全文 {len(text.splitlines())} 行（预算 {FILE_LINE_BUDGET}）"
    )
    if baseline_count is not None:
        summary += f"，baseline {baseline_count} 条"
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
