"""附加观察：大小写敏感文件系统上同时存在 a.md 与 A.MD 时的路径键与写前必读。

只读探针；用于报告 §五 F-B。
"""

from __future__ import annotations

import asyncio
import pathlib
import sys
import tempfile
from dataclasses import replace

sys.path.insert(0, "/tmp/exp00d7/tests")

from mini_harness.provider.contract import ToolCall  # noqa: E402
from mini_harness.tools.dispatch import dispatch_tool_call  # noqa: E402
from mini_harness.tools.fences import (  # noqa: E402
    UNAVAILABLE_APPROVAL_GATE,
    PriorRead,
    path_key,
)
from mini_harness.tools.file_tools import file_tool_definitions  # noqa: E402
from mini_harness.tools.registry import ToolRegistry  # noqa: E402
from tool_harness import dispatch_context  # noqa: E402


async def main() -> int:
    ws = pathlib.Path(tempfile.mkdtemp(prefix="bl-fold-edge-"))
    (ws / "a.md").write_text("lower\n", encoding="utf-8")
    (ws / "A.MD").write_text("upper\n", encoding="utf-8")
    print("workspace      =", ws)
    print("目录项          =", sorted(p.name for p in ws.iterdir()))
    print("path_key(a.md) =", path_key(ws, "a.md"))
    print("path_key(A.MD) =", path_key(ws, "A.MD"))
    print("两个键相等?     =", path_key(ws, "a.md") == path_key(ws, "A.MD"))

    reads = {
        path_key(ws, "A.MD"): PriorRead(raw_path="A.MD", offset=1, limit=None, content="upper\n")
    }
    context = replace(dispatch_context(ws), reads=reads)
    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="write", arguments={"file_path": "a.md", "content": "被未读覆盖\n"}),
        ToolRegistry(file_tool_definitions()),
        context,
        UNAVAILABLE_APPROVAL_GATE,
    )
    print("只读过 A.MD 后写 a.md → outcome =", outcome.result.outcome)
    print("a.md 内容 =", (ws / "a.md").read_text(encoding="utf-8").strip())
    print("A.MD 内容 =", (ws / "A.MD").read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
