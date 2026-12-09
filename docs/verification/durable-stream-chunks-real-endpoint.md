# durable-stream-chunks 真实端点验收

**日期**：2026-12-09。端点：OpenRouter `qwen/qwen4-35b-a3b`（`--provider openrouter`），密钥 `OPENROUTER_API_KEY`。

## S1 `run --stream` 落 chunk

命令（cwd `/tmp/minihns-durable-real/work`，`MINIHNS_HOME=/tmp/minihns-durable-real`）：

```bash
minihns run --provider openrouter --stream --yes --events jsonl \
  -p "用 bash 运行 echo durable-ok，然后只回答 done。"
```

- 退出码 0，会话 `c3a77f92461d45ee93fa93b9ef6d4f93`，64 条记录。
- `assistant/chunk` 48 条；按 `step_id` 分组，每步都是 `model/request` → chunk 序列 → `model/response`（t1 25 条正文/思考 + 2 条 `tool-call-delta`，t2 13 条）。
- 日志里没有 `model/delta` / `reasoning/delta` / `model/chunk`。
- `seq` 从 0 到 63 连续、无重复。

## S2 host durable 帧与重连

脚本 `/tmp/minihns-durable-host-check.py`：起真实 host（`--provider openrouter`，Bearer token），`POST /sessions` → `POST /messages`，从 `?from=0` 读到 `turn/end`，再带 `?from=10` 重连。

- 会话 `0d0925f56bd240fcb717cb2ff7912ca1`。
- 首连：26 帧，19 个 durable，11 个 `assistant/chunk`；每个 chunk 帧都有 `id`，`data` 整行记录的 `type == "assistant/chunk"` 且 `str(seq) == id`。
- 没有 `model/chunk` 帧；`stream/end` 未出现（本轮以 `turn/end` 收尾，符合 host 常驻语义）。
- 重连 `?from=10`：第一帧 `id=11`，共 9 条；与已见的 `seq <= 10` 没有交集，每条恰好一次。

## 结论

真实端点下 durable chunk 的顺序、`seq` 游标、重连补发与「日志无兼容 delta 记录」均成立；`tool-call-delta` 在带工具的一步里真实产生。详细字段级断言见 `tests/test_cli_chat.py`、`tests/test_cli_host.py`、`tests/test_cli_replay.py` 与 `docs/verification/durable-stream-chunks-mutation.md`。
