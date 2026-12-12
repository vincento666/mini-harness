#!/usr/bin/env python3
"""校验 docs/lessons.md 的收件箱纪律与「规则 ↔ 执行器表」。

收件箱纪律（`## Candidate Inbox` 区）：
- `Status: inbox` 的条目不得超过 15 条；超出必须先消化（合并同类、把已由代码/
  规格/门禁自证的条目删掉）。
- 每条 inbox 必须写全 `Seen` / `Class` / `Date` / `Context` / `Observation`（或
  `Lesson`）/ `Next use`。
- `Class` 只能是 `可执行` / `判断` / `一次性`；`一次性` 不得留在收件箱。
- `Class: 可执行` 必须带 `Executor:`，且其中的路径必须存在——没有执行器的教训
  不算落地。

规则表纪律（`### 规则 ↔ 执行器表`）：
- `enforced` 行的执行器路径必须存在；只校验路径样式的 token，命令交给运行时。
- 2026-12-10 之前已登记的 `enforced` 行 grandfather；新增 `enforced` 行的
  Evidence 必须包含「红证」和一个存在的路径。

用法：uv run python scripts/check-lessons.py [lessons.md]
退出码：0 通过；1 有结构错误。
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "docs/lessons.md"
TABLE_HEADING = "### 规则 ↔ 执行器表"
INBOX_HEADING = "## Candidate Inbox"
HEADER = ["规则", "执行器", "证据", "状态"]
INBOX_CAP = 15
CLASSES = {"可执行", "判断", "一次性"}
# 已消化区不甘落后：文件与规则表各有一条预算，超了就得合并/归档，而不是继续长。
FILE_LINE_BUDGET = 260
RULE_ROW_CAP = 20
# 收件箱条目寿命：超过这个天数没复发/没重新确认，就必须归档。
INBOX_LIFETIME_DAYS = 90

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


def table_rows(text: str) -> list[list[str]]:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == TABLE_HEADING), None)
    if start is None:
        raise SystemExit(f"找不到表头：{TABLE_HEADING}")

    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("### "):
            break
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4:
            raise SystemExit(f"规则表行列数不是 4：{line}")
        if all(set(cell) <= {"-", ":", " "} for cell in cells):
            continue
        rows.append(cells)

    if not rows:
        raise SystemExit(f"{TABLE_HEADING} 下没有数据行")
    if rows[0] != HEADER:
        raise SystemExit(f"规则表表头不对：{rows[0]}")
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
    match = re.search(rf"^- {name}: (.+)$", block, re.MULTILINE)
    return match.group(1).strip() if match else None


def check_inbox(text: str) -> list[str]:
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
        last_seen = field(block, "LastSeen")
        if not last_seen:
            errors.append(f"{entry_id}: inbox 条目缺 LastSeen（最近一次复发/确认日期）")
        else:
            try:
                age = (date.today() - date.fromisoformat(last_seen)).days
            except ValueError:
                errors.append(f"{entry_id}: LastSeen 不是 ISO 日期：{last_seen}")
            else:
                if age > INBOX_LIFETIME_DAYS:
                    errors.append(
                        f"{entry_id}: 已 {age} 天未复发（上限 {INBOX_LIFETIME_DAYS} 天）："
                        "归档进 docs/lessons-archive.md，或确认仍在后更新 LastSeen"
                    )
        if not (field(block, "Observation") or field(block, "Lesson")):
            errors.append(f"{entry_id}: inbox 条目缺 Observation / Lesson")
        if not field(block, "Next use"):
            errors.append(f"{entry_id}: inbox 条目缺 Next use")

        klass = field(block, "Class")
        if klass and klass not in CLASSES:
            errors.append(f"{entry_id}: Class 只能是 {'/'.join(sorted(CLASSES))}，实为 {klass}")
        if klass == "一次性":
            errors.append(f"{entry_id}: 一次性教训不留在收件箱，归档即可")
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

    if inbox > INBOX_CAP:
        errors.append(
            f"收件箱 {inbox} 条，超过上限 {INBOX_CAP}：先合并同类并删掉已自证的条目，"
            "原文移进 docs/lessons-archive.md"
        )
    return errors


def check_table(text: str) -> tuple[list[str], int, int]:
    rows = table_rows(text)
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

    return errors, len(rows), enforced


def check_budget(text: str, rows: int) -> list[str]:
    errors: list[str] = []
    lines = len(text.splitlines())
    if lines > FILE_LINE_BUDGET:
        errors.append(
            f"本文件 {lines} 行，超过预算 {FILE_LINE_BUDGET} 行：合并同类条目，"
            "把细节移进 docs/lessons-archive.md 或 docs/verification/"
        )
    if rows > RULE_ROW_CAP:
        errors.append(f"规则表 {rows} 行，超过预算 {RULE_ROW_CAP} 行：合并同类规则或删掉不再复发的行")
    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not path.is_file():
        print(f"缺文件：{path}", file=sys.stderr)
        return 1

    text = path.read_text(encoding="utf-8")
    inbox_errors = check_inbox(text)
    table_errors, rows, enforced = check_table(text)
    budget_errors = check_budget(text, rows)

    errors = inbox_errors + table_errors + budget_errors
    if errors:
        print("lessons 校验未通过：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    inbox = len([1 for _, block in inbox_blocks(text) if field(block, "Status") == "inbox"])
    print(
        f"lessons 校验通过：收件箱 {inbox} 条（上限 {INBOX_CAP}），"
        f"规则表 {rows} 行（上限 {RULE_ROW_CAP}），{enforced} 条 enforced，"
        f"全文 {len(text.splitlines())} 行（预算 {FILE_LINE_BUDGET}）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
