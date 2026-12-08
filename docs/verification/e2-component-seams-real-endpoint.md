# e2-component-seams — 真实端点验收

**日期**：2026-12-03　**端点**：`openrouter` / `qwen/qwen3.8-27b`（密钥来自 `~/.config/minihns/openrouter.env`）。

## 跑法

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run minihns run --provider openrouter --model qwen/qwen3.8-27b \
  --workspace /tmp/e2-real --session-dir /tmp/e2-real/sessions \
  --max-steps 2 --sandbox read-only --yes -p "只回答 OK，不要调用任何工具"
```

## 读数

| 项 | 值 |
|---|---|
| 退出码 | 0 |
| `session/start.payload.components` | 5 条：`provider/openrouter`、`approval/auto`、`context/default`、`compaction/default`、`failure/default` |
| 每条字段 | `{id, version, config_hash}`；`config_hash` 均为 `44136fa355b3`（默认空配置），无路径/密钥 |
| 停止理由 | `MODEL_COMPLETED` |
| `model/request` 次数 | 1（默认路径未多出请求） |

## 判定

真实端点这一半**通过**：组件清单在真实会话里落盘，默认组合下行为与改动前一致（一次请求、正常收尾），没有把绝对路径或密钥写进日志。
