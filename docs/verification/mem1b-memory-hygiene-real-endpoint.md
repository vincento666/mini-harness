# mem1b-memory-hygiene — 真实端点验收（2026-11-30）

**端点**：OpenRouter `https://openrouter.ai/api/v1`，模型 `qwen/qwen3.8-27b`。
**会话**：`de722e7a5ba64e32a58aa2bcc7d7c5b0`。
**准备**：`.tmp/uat-mem1b-real/ws/MEMORY.md` 三行（包管理器 / 构建 / 测试都用 pnpm）。
**提示词**：要求先用 `memory(action="search", query="pnpm")` 找到规则，再一句话回答；不要调用其他工具。

## 读数

| 项 | 值 |
|---|---|
| `memory/loaded` | project，77 字节，`truncated=false` |
| `tool/call` | `memory`，`{"action":"search","scope":"project","query":"pnpm"}` |
| `tool/result` | `OK`，三行：`1: - 包管理器：pnpm` / `2: - 构建命令：pnpm build` / `3: - 测试命令：pnpm test` |
| `model/response` | 「这个项目使用 pnpm 作为包管理器。」 |
| 退出码 | 0 |

## 判据

- 模型能在不 `read` 全文件的前提下，用 `search` 定位到目标行 → 通过。
- `search` 返回行号、大小写不敏感（`pnpm` 命中三行）→ 通过。
- 回答与记忆内容一致 → 通过。

## 不验什么

- 写路径（`append` / `replace`）由 UAT 场 2/3 与单测覆盖；这次真端点只验检索读取。
- 语义检索、跨 topic 检索属 MEM2。
