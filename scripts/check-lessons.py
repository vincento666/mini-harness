#!/usr/bin/env python3
"""校验 docs/lessons.md 的「规则 ↔ 执行器表」。

规则：
- `enforced` 行的执行器路径必须存在；只校验路径样式的 token，命令交给运行时。
- 2026-12-10 之前已登记的 `enforced` 行 grandfather；新增 `enforced` 行的
  Evidence 必须包含「红证」和一个存在的路径。

用法：uv run python scripts/check-lessons.py [lessons.md]
退出码：0 通过；1 有结构错误。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "docs/lessons.md"
TABLE_HEADING = "### 规则 ↔ 执行器表"
HEADER = ["规则", "执行器", "证据", "状态"]

# 2026-12-10 之前登记的 enforced 行；新增行不在这个集合里，必须带红证。
GRANDFATHERED = {
    "四道门禁顺序",
    "覆盖率三步不拆",
    "提交前快检",
    "归档前检查",
    "规格结构",
    "分支盘点",
}

BACKTICK_RE = re.compile(r"`([^`]+)`")
PATH_RE = re.compile(
    r"(?<![\w/])((?:docs|scripts|openspec|src|tests|\.githooks)/[^\s|，,、。；;）)`]+)"
)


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
    return "/" in token or token.endswith((".sh", ".py", ".md", ".toml", ".json", ".yaml", ".yml"))


def paths_in(cell: str) -> list[str]:
    found = [token for token in BACKTICK_RE.findall(cell) if looks_like_path(token)]
    found += PATH_RE.findall(cell)
    return sorted(set(found))


def exists(candidate: str) -> bool:
    return (ROOT / candidate.split("#", 1)[0]).exists()


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not path.is_file():
        print(f"缺文件：{path}", file=sys.stderr)
        return 1

    rows = table_rows(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    enforced = 0

    for rule, executor, evidence, status in rows:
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

    if errors:
        print("规则表校验未通过：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(f"规则表校验通过：{len(rows)} 行，{enforced} 条 enforced")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
