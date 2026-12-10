#!/usr/bin/env python3
"""校验 mini_harness 的顶层模块依赖方向。

第一批只拦最明确的越界，不做全序 DAG：
- events / provider / context 只能依赖 events 与 contracts；
- 除 cli 外，任何模块不得 import cli。

这是 fail-on-new 的起点：现有 loop <-> session <-> tools 的环是已知欠账，
不在本脚本里一次性重排；新增越界会被拦下。

用法：uv run python scripts/check-import-boundaries.py [src/mini_harness]
退出码：0 通过；1 有越界。
"""

from __future__ import annotations

import ast
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / "src" / "mini_harness"

LOW_LAYERS = {
    "events": {"events", "contracts"},
    "provider": {"events", "contracts"},
    "context": {"events", "contracts"},
}

# contracts 是允许低层依赖的共享模块；它没有子目录，显式当成一个组。
VIRTUAL_GROUPS = {"contracts"}


def group_of(parts: tuple[str, ...], packages: set[str]) -> str:
    if len(parts) > 1:
        return parts[0]
    return parts[0] if parts and parts[0] in packages else "<root>"


def imports_of(
    path: Path, package_parts: tuple[str, ...], known_modules: set[str]
) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module == "mini_harness":
                    modules.extend(
                        f"mini_harness.{alias.name}"
                        for alias in node.names
                        if alias.name in known_modules
                    )
                elif node.module and node.module.startswith("mini_harness."):
                    modules.append(node.module)
            else:
                base = package_parts[: len(package_parts) - (node.level - 1)]
                if node.module:
                    modules.append(".".join(("mini_harness", *base, node.module)))
                else:
                    modules.extend(
                        ".".join(("mini_harness", *base, alias.name))
                        for alias in node.names
                        if alias.name in known_modules
                    )
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        for module in modules:
            if module.startswith("mini_harness."):
                found.add(module)
    return found


def main() -> int:
    src = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_SRC
    if not src.is_dir():
        print(f"缺目录：{src}", file=sys.stderr)
        return 1

    violations: set[str] = set()
    edges: dict[str, set[str]] = defaultdict(set)
    known_modules = (
        {item.name for item in src.iterdir() if item.is_dir()}
        | {item.stem for item in src.glob("*.py") if item.stem != "__init__"}
        | VIRTUAL_GROUPS
    )

    for path in sorted(src.rglob("*.py")):
        source_parts = path.relative_to(src).with_suffix("").parts
        source = group_of(source_parts, known_modules)
        for module in imports_of(path, source_parts[:-1], known_modules):
            target = group_of(tuple(module.split(".")[1:]), known_modules)
            if source == target:
                continue
            edges[source].add(target)

            if target == "cli":
                if source != "cli":
                    violations.add(f"{source} -> cli（内层不得依赖 cli）：{path}")
                continue

            allowed = LOW_LAYERS.get(source)
            if allowed is not None and target not in allowed:
                violations.add(
                    f"{source} -> {target}（{source} 只允许 {', '.join(sorted(allowed))}）：{path}"
                )

    if violations:
        print("依赖方向校验未通过：", file=sys.stderr)
        for item in sorted(violations):
            print(f"  - {item}", file=sys.stderr)
        return 1

    print("依赖方向校验通过：")
    for source in sorted(edges):
        print(f"  {source} -> {', '.join(sorted(edges[source]))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
