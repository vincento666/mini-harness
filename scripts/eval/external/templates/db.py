#!/usr/bin/env python3
"""Local retail DB tool: python db.py <tool_name> '<json args>'."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tau_bench.envs.retail.tools import ALL_TOOLS  # noqa: E402


def main(argv: list[str]) -> int:
    tools = {tool.get_info()["function"]["name"]: tool for tool in ALL_TOOLS}
    if len(argv) < 2 or argv[1] in {"--list", "list"}:
        print(json.dumps([tool.get_info() for tool in ALL_TOOLS], ensure_ascii=False, indent=2))
        return 0
    name = argv[1]
    raw = argv[2] if len(argv) > 2 else "{}"
    try:
        arguments = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"arguments must be JSON: {exc}", file=sys.stderr)
        return 2
    tool = tools.get(name)
    if tool is None:
        print(f"unknown tool {name}; available: {sorted(tools)}", file=sys.stderr)
        return 2
    data_path = ROOT / "db.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    result = tool.invoke(data=data, **arguments)
    data_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
