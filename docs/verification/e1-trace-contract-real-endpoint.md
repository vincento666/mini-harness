# e1-trace-contract 真实端点验收

**日期**：2026-12-03　**端点**：OpenRouter `qwen/qwen3.8-27b`（`https://openrouter.ai/api/v1`，`OPENROUTER_API_KEY` 取自仓库外 `~/.config/minihns/openrouter.env`；未使用 `--proxy`）。

## 跑法

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run python scripts/eval/run.py --task fix-tests --mode real \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/e1-trace-contract-real-endpoint
uv run python scripts/eval/export_otel.py \
  --session-log <report.md 里的 session log> \
  --out docs/verification/e1-trace-contract-real-endpoint/otel-spans.json
```

## 读数

| 项 | 值 |
|---|---|
| success | true |
| steps | 8 |
| tool_calls | 9 |
| tokens | 9411 in / 846 out（cache 25984 read） |
| `reproducibility` | `partial`（provider 响应无 `model_snapshot`） |
| `prompt_hash` | `141e0258…c7c156` |
| `tools_hash` | `6ddced7a…93b672` |
| `sampling` | `{temperature: null, top_p: null, seed: null}` |
| `env` | python `3.13.3`、`uv 0.12.1` |
| `steps.json` | `step_count=8`，`compacted=0`（该题未触发压缩） |
| OTel span | `invoke_agent=1`、`chat=8`、`execute_tool=9` |
| tool id 一致性 | 9 个 `gen_ai.tool.call.id`，9 个唯一，与报告 `tool_calls=9` 一致 |

## 判定

真实端点这一半**通过**：报告六项可复现字段齐全，缺快照按规格标 `partial`；`steps.json` 与 OTel 导出都能从同一份真实日志生成，工具调用一一对应，源日志未被改写。

## 已知限制

- 该任务没有触发 `compaction/summary`，本次没有真实压缩样本；压缩归因由 `test_steps.py` 的合成日志判据覆盖。
- `model_snapshot` 恒为 `null` 是当前 provider 适配层的现状，不是本 change 的回归；要补需改 provider 契约（另开 change）。
