"""把捕获的 durable 帧送入内核 `fold`，输出与壳 transcript 同口径的规范化消息。

用法：`uv run --project .. python tests/kernel_projection.py <frames.jsonl>`
输出 JSON：`[{"role": "user"|"assistant", "content": "..."}]`（system / tool 不进画布）。
内核 `fold` 是权威侧；测试不手写期望值。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from mini_harness.events.fold import fold
from mini_harness.events.record import EventRecord


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("用法: kernel_projection.py <frames.jsonl>\n")
        return 2
    records = [
        EventRecord.model_validate(json.loads(line))
        for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    context = fold(records)
    messages = [
        {"role": message.role, "content": message.content}
        for message in context.messages
        if message.role in {"user", "assistant"}
    ]
    json_text = json.dumps(messages, ensure_ascii=False, indent=2)
    # 直接写 utf-8 字节，不走 `sys.stdout` 的文本层：壳侧按 utf-8 解码（kernel-diff.test.ts 的
    # encoding: "utf8"），而 Windows 的 stdout 默认是 cp1252，文本层写中文会 UnicodeEncodeError
    # （PR #203 的 windows `壳 · vitest run` 就是这么红的）。字节层与 locale、`PYTHONIOENCODING` 无关。
    sys.stdout.buffer.write(json_text.encode("utf-8") + b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
