# 提案：MEM1 基础记忆

## 为什么

今天 mini 跨会话只有两样东西留下来：日志（`resume` 读它）与工作区契约（`AGENTS.md`，只读的**指令**）。
用户说过的稳定事实——「这个项目用 pnpm」「回答先给结论」——没有落点：会话一关就没了，下次要靠人再说一遍。
契约不能兼任：`AGENTS.md` 是团队共享、人写、只读的规则；记忆是个人/项目沉淀、模型可写、跨会话取回的事实。
两者混在一起，要么污染团队文件，要么让记忆没有写入路径。

DSH 本身**没有**内置记忆子系统（`docs/reference/memory.md` §1 已核）：它的记忆靠 MCP 第三方服务，
只提供一句「要求记住时调用写入工具」的指令。所以 MEM1 是 mini 的扩展，不是对齐项；对齐的是
「不进内核、按组件接口生出来」这条边界。

主流 harness 的做法（2026-11-29 调研，用于裁 §决策 第 1 条）：

| 产品 | 项目记忆锚点 | 用户级 | 加载 |
|---|---|---|---|
| Claude Code | 仓库根及各级 `CLAUDE.md`；auto memory 按 **git 根**存 `~/.claude/projects/<proj>/memory/MEMORY.md` | `~/.claude/CLAUDE.md` | 会话启动；索引 200 行 / 25KB |
| Codex | **git 根 → cwd** 的 `AGENTS.md` 链，32 KiB 上限 | `~/.codex/AGENTS.md` | 每次运行 |
| Pi | `~/.pi/agent/AGENTS.md` + **父目录链 + cwd** | 同左全局层 | 会话启动 |
| MiniMax Code | 项目 `AGENTS.md` / `CLAUDE.md`，**压缩后重新注入**；个人记忆只做索引 | 个人记忆目录 | 会话启动 |
| WorkBuddy | 项目 `.workbuddy/memory/MEMORY.md` + 每日日志 | `~/.workbuddy/MEMORY.md` | 会话启动，按需注入 |

五家都把项目记忆锚在**项目根 / 仓库根**，没有一家按会话临时目录放。这直接决定下面的第 1 条。

## 要改什么

- **两个 scope**：项目 `MEMORY.md` 锚**发现根**（默认是启动目录，与 `AGENTS.md` 同源；显式
  `--workspace` 时就是该目录），用户 `$MINIHNS_HOME/MEMORY.md`（默认 `~/.mini-harness/MEMORY.md`）。
  项目优先、用户兜底；渲染顺序项目在前。
- **`MemoryStore` 组件**：新模块 `memory.py` 提供 `load / read / write`（`search` 留接口不实现），
  `SessionEnv.memory` 注入；`turn_loop` 只通过组件读写，不碰文件路径。E2 直接换实现，不做二次抽取。
- **加载与重放**：每轮装配前按 digest 观测；变了（或首次）写一条 `memory/loaded`（每 scope 一条，
  payload 含 `content`、`digest`、`bytes`、`truncated`、`path`、`scope`）。`fold` 把这条事件还原成一条
  user 消息；`replay` **只用日志里的记录**，不读当前文件。文件被删时写一条 `removed: true` 的退休通知。
- **`memory` 工具**：`read` / `append` / `replace`，`scope` 只能是 `project` / `user`，不接受任意路径
  （scope 映射两个固定文件）。写是 `mutates=True`：`read-only` 档位拒绝、`approval=ask` 时问人、
  计划模式下拒绝。`append` / `replace` 要求本会话先 `read`（`WRITE_WITHOUT_READ`）且 digest 未变
  （`STALE_EDIT`）；写用临时文件 + 原子 rename。
- **预算**：每 scope **8 KiB**。加载超预算截断并保留 marker（`truncated: true`）；写入会让文件超预算时
  拒绝（新结果词 `MEMORY_FULL`），提示先删旧条目。正常使用不会出现加载截断，截断只为手改过的文件兜底。
- **安全**：记忆正文转义 `</system-reminder>`（与契约同款）；写入不跟随模型给的路径；用户级文件在
  工作区外是**设计例外**（专用 boundary，同 ADR-0008 的「无路径工具只受档位轴」）。

## 决策

| # | 决策 | 依据 |
|---|---|---|
| 1 | 项目记忆锚**发现根**，不锚会话工作区 | 五家主流都锚项目/仓库根；默认工作区是 `$MINIHNS_HOME/workspaces/<sid>/`，锚会话目录会让记忆每会话一份、跨会话失效。与 M14a 契约的锚点一致 |
| 2 | **每轮**观测 digest，变化才重发 | 与 `AGENTS.md` 契约同构；会话内写完下一轮可见，外部编辑也能跟上 |
| 3 | 专用边界 + `ask` 问人 | 用户级文件在工作区外，不能走 `write` / `edit` 的围栏；scope 枚举映射固定路径，等价于 `bash` 的「无路径工具」 |
| 4 | **8 KiB / scope** | 两 scope 合计约 16 KiB，与 `AGENTS.md` 总预算同量级；够放几十条事实，又不至于把压缩阈值吃掉 |

## 不做什么

- **向量库 / embedding / 语义检索**：MEM1 只做文本文件与 digest；`search` 留接口不实现。
- **自动抽取 / 每轮总结**：写入只由模型显式调工具或人改文件；自动沉淀留给 MEM2（定时巩固，壳后）。
- **父目录链**：Claude Code / Codex / Pi 会从根目录一路加载到 cwd；mini 保持两层（用户 + 项目），
  与 M14a 的「只做两步 scope」一致，避免 monorepo 的合并规则提前爆炸。
- **斜杠命令 `/memory` `/remember` `/forget`**：底稿 §5 排在 M14 之后；本 change 先落内核与工具，
  命令面另开 change（host 与 CLI 共用同一工具即可）。
- **静默写入**：任何记忆写入都必须留下 `tool/call` 与 `tool/result`。

## 影响面

- **规格**：新增 `memory` 能力（4 条 Requirement）。
- **代码**：新增 `src/mini_harness/memory.py`、`tests/test_memory.py`；改 `loop/turn_loop.py`（装配与
  `memory/loaded`）、`events/fold.py` + `vocabulary.py`、`tools/assistant.py` 或新 `tools/memory.py`、
  `config/assembly.py`（工具白名单）、`loop/turn_loop.py::SessionEnv`。
- **文档**：`docs/reference/memory.md` 从「规划底稿」升级为「MEM1 已实现 + MEM2 待做」；`CURRENT` 活动 change。
