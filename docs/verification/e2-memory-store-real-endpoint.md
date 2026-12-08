# e2-memory-store — 真实端点验收

**日期**：2026-12-03。模型 `qwen/qwen3.8-27b`（openrouter，`~/.config/minihns/openrouter.env`）。

## 命令

```bash
tmp=$(mktemp -d)
printf -- '- 真实端点记忆哨兵\n' > "$tmp/MEMORY.md"
uv run minihns run --provider openrouter --model qwen/qwen3.8-27b \
  --workspace "$tmp" --session-dir "$tmp/sessions" -p "只回复 ok" --max-steps 1
```

## 读数

| 判据 | 读数 |
|---|---|
| 退出码 | 0 |
| `session/start.payload.components` | 7 条：`provider/openrouter` / `approval/ask` / `tool/default` / `context/default` / `compaction/default` / `failure/default` / `memory/file` |
| `memory/loaded` | `scope=project`，`truncated=false`，正文含「真实端点记忆哨兵」 |
| `turn/end.stop_reason` | `MODEL_COMPLETED` |

**判定：PASS**
