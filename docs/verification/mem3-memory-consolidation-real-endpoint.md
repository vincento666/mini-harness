# mem3-memory-consolidation — 真实端点验收

**日期**：2026-12-04 · **端点**：OpenRouter `qwen/qwen3.8-27b`（`--proxy http://127.0.0.1:7897`，密钥来自
`~/.config/minihns/openrouter.env`，不进仓库） · **隔离**：`MINIHNS_HOME` 与工作区均为 `/tmp/mem3-uat.TJ6Q8Z`
下的临时目录。

## 命令

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run --project /Users/vincento/work/develop/mini-harness minihns run \
  -p '<开场消息含两条矛盾原文，要求先 read、再恰好一次 consolidate>' \
  --provider openrouter --model qwen/qwen3.8-27b \
  --proxy http://127.0.0.1:7897 \
  --workspace "$UAT/s1cws" --session-dir "$UAT/s1cws/sessions" \
  --max-steps 8 --yes
```

## 读数

- 会话 `367ccde179884bf981a6bee6cf6080b7`，结果 `MODEL_COMPLETED`。
- `memory` 成功那步：`OK：已巩固 MEMORY.md：23/2200 字符（1%）`。
- `MEMORY.md` 最终只剩 `- 项目包管理器统一使用 pnpm 安装依赖\n`。
- 审计 `$MINIHNS_HOME/consolidations/367ccde179884bf981a6bee6cf6080b7.jsonl` 恰一行：`operations` 1 项
  `remove` 带 `reason`；`before_digest` = 原文件 sha256（`ef4f07…`），`after_digest` = 最终文件
  sha256（`52628f…`）。
- 会话日志事件类型集合与逐条动作基线逐项相同，无新增事件类型。

## 观察

模型首次尝试直接引用开场提示原文作为 `evidence`，得到 `MEMORY_CONSOLIDATION_REJECTED`（0 次）——
`minihns run` 的开场提示只写 `session/start.payload.prompt`，按 design §2 不进证据池。模型随后先 `read`
目标文件，用 `tool/result` 原文作证据完成巩固。该行为符合规格，不构成失败；单轮真实场景下模型需要
「先读后引用」，已记入 UAT Finding。
