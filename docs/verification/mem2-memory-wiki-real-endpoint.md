# mem2-memory-wiki — 真实端点验收（2026-11-30）

**端点**：OpenRouter `https://openrouter.ai/api/v1`，模型 `qwen/qwen3.8-27b`，`--proxy http://127.0.0.1:7897`。
**会话**：`240d265b2745448c8ea13e8d1d34d63c`。
**准备**：`.tmp/verify/mem2-memory-wiki/project` 下预置索引（`package-manager` / `testing` 两条）与两个
topic；提示词只问包管理器与锁文件名，事实只在 `topics/package-manager.md` 里。
**命令**：在项目目录里跑 `minihns run -p "只依据项目记忆回答：…先按索引读相关 topic，不要猜。"`。

## 读数

| 项 | 值 |
|---|---|
| `memory/loaded` | project，`kind=index`，739 字节；正文含索引、`Topics (2)`、`Memory dir`，不含 topic 正文 |
| `tool/call` | `memory`，`{"action":"read","scope":"project","topic":"package-manager"}` |
| `tool/result` | `OK`，`- 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml` / `- 安装依赖用 pnpm install` |
| `model/response` | 「包管理器：`pnpm`；锁文件：`pnpm-lock.yaml`（安装依赖用 `pnpm install`。）」 |
| 退出码 | 0 |

## 判据

- 预置索引 + 两个 topic 时，模型按索引选对 topic（没有读 `testing`）→ 通过。
- `read(topic)` 返回正文并记录 digest → 通过。
- 回答与 topic 正文一致，没有来自其他来源的猜测 → 通过。

## 不验什么

- 写路径、`delete`、`split` 由单测与 UAT 场次覆盖；这次真端点只验「索引注入 → 按索引读 topic → 答对」。
- `Memory dir` 下的标准文件工具读由 seam ⑥ 的 CLI 黑盒判据覆盖，不重复烧额度。
