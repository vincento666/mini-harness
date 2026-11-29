# 记忆：DSH 对照与 MEM1 / MEM2 的设计与现状

**定位**：MEM1 已实现（2026-11-29），这份文档记录「为什么这样」与「代码落在哪」；对外行为以
`openspec/specs/memory/spec.md` 为准。MEM2（定时巩固）仍是规划，未实现。

## 1. DSH 是什么形状

DSH 的参考文档里**没有独立的 memory 子系统**（2026-11-29 核 `master` 文件树：无 `MEMORY.md`，
记忆靠 MCP 第三方服务，文档只给一句「要求记住时调用写入工具」）。它的「会话记忆」是：

- `session` / `resume`：会话日志与恢复；
- `AGENTS.md` 类**约定文件**：项目/用户级的事实与偏好，启动时读入；
- `compaction`：长会话的摘要与遮蔽。

DSH 的扩展轴（`e06`）有 skills / commands / schedule / terminal，但**没有 memory 轴**；所以
「基础记忆」是 mini 的扩展，不是对齐项。对齐的是「不进内核、按组件接口生出来」这条边界。

## 2. mini 的约束

- 不变量 A：日志唯一真源，折叠从日志前缀派生。记忆进上下文必须在日志里有一条可重放的记录，
  否则 `replay` 会随记忆文件变化而失配。
- 记忆文件可能在工作区外（用户级），不能靠 `write` / `edit` 的围栏；要一个专用的 `memory`
  工具与边界。
- 记忆写入是持久副作用，和 `write` 一样要 CAS、审批（`ask` 档位）与边界。
- 预算：记忆不能无限长；加载时要有字节预算与截断 marker。

## 3. MEM1 基础记忆（已实现）

### 3.1 两个 scope 与锚点

| scope | 位置 | 优先级 |
|---|---|---|
| 项目 | `(settings.discovery_workspace or settings.workspace) / "MEMORY.md"` | 高 |
| 用户 | `$MINIHNS_HOME/MEMORY.md`（默认 `~/.mini-harness/MEMORY.md`） | 低 |

项目锚**发现根**：默认模式是启动目录（与 `AGENTS.md` 同源），显式 `--workspace` 时就是该目录。
2026-11-29 调研的五家主流（Claude Code / Codex / Pi / MiniMax Code / WorkBuddy）都把项目记忆锚在
项目根或仓库根，没有一家按会话临时目录放——按 `<workspace>` 字面会让默认模式每会话一份，
跨会话召回失效。两个文件都不必存在；不存在就是空 scope。冲突按「项目 > 用户」，两层都注入。

### 3.2 组件

`src/mini_harness/memory.py`：

- `MemoryDocument`：`scope` / `path` / `content`（已截断正文）/ `digest` / `bytes` / `truncated`；
- `MemoryStore` Protocol：`load` / `read` / `write` / `display`（`search` 留待后续）；
- `FileMemoryStore`：两个固定路径，读、预算截断、原子写（临时文件 + `os.replace`）；
- `MemoryState`：会话内的 `last_digest` / `last_seq` / `removed` / `last_read`；不落盘。

`SessionEnv.memory` 由装配层注入：`run_session`、`chat`、`host` 各自 `default_memory_store(...)`；
子会话共享父的 store、用新的 `MemoryState`。`turn_loop` 只通过组件读写，不碰文件路径。

### 3.3 加载：每轮观测

`_maybe_emit_memory(env, turn_id)` 在契约之后、技能目录之前调用，每个 scope 独立：

1. 没有文件且状态里没有记录 → 跳过；
2. digest 与上次相同，且上一条 `memory/loaded` 没被压缩遮蔽 → 跳过；
3. 否则写一条 `memory/loaded`：

```json
{
  "turn_id": "s1",
  "scope": "project",
  "path": "MEMORY.md",
  "digest": "sha256:…",
  "bytes": 123,
  "truncated": false,
  "content": "<system-reminder>…</system-reminder>"
}
```

4. 文件消失但状态里有记录 → 写 `removed: true` 的退休记录（内容为 `Memory removed: …`）；
5. 状态更新 `last_digest` / `last_seq`；resume 时 `_adopt_memory` 从日志回填。

`events/fold.py` 把 `memory/loaded` 还原成一条 user 消息；`replay` 只用这条记录的 `content`，
**不读当前文件**。渲染转义 `</system-reminder>`，不写绝对路径。

### 3.4 `memory` 工具

`src/mini_harness/tools/memory.py`，`action` 为 `read` / `append` / `replace`，`scope` 只能是
`project` / `user`；`target_path()` 返回 `None`（专用边界，scope 映射固定路径）。

| action | 前置 | 行为 | 结果 |
|---|---|---|---|
| `read` | — | 读当前文件并记 `last_read[scope] = digest` | 正文；空文件返回「（空记忆）」 |
| `append` | 本会话读过且 digest 未变 | 末尾追加（保证换行），原子写 | 新字节数 / digest |
| `replace` | 同上 | `old_string` 必须恰好出现一次 | `EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS` |

- 未读就写 → `WRITE_WITHOUT_READ`；读后文件被外部改 → `STALE_EDIT`。
- 结果超过 **8192 字节** → `MEMORY_FULL`，不写盘；`read` 超过 64 KiB 同样 `MEMORY_FULL`。
- `mutates()` 按 action 判定（`read` 不算写）：`read-only` 只拒写；`ask` 只对写问人；
  计划模式只拦写。`memory` 仍在 `PLAN_BLOCKED_TOOLS` 里，但判定等参数校验之后。

### 3.5 预算与失败

- 每 scope 8192 字节；加载超限取头部 8192 字节（UTF-8 边界回退）并在正文后加
  `Memory budget: truncated … to 8192 bytes.`，`truncated: true`。
- 正常使用靠写入侧拒绝（`MEMORY_FULL`），加载截断只为手改过的文件兜底。
- 文件不可读 → 本轮不注入（stderr 一行告警）；非 UTF-8 加载按 `errors="replace"`；
  写失败 → `TOOL_IO_FAILED`，状态不更新。

### 3.6 代码落点

| 关注点 | 落点 |
|---|---|
| store 与渲染 | `src/mini_harness/memory.py` |
| 加载与状态 | `loop/turn_loop.py`：`_maybe_emit_memory`、`_adopt_memory`、`MemoryState` |
| 折叠 | `events/fold.py` 的 `memory/loaded` 分支；`events/vocabulary.py` |
| 工具 | `tools/memory.py`；`config/assembly.py` 注册；`tools/dispatch.py` 的按调用 mutates |
| 构造点 | `turn_loop.run_session`、`cli/main.py::_chat_session`、`session/host.py`、`tools/subagent.py` |

## 4. MEM2 定时巩固（壳后，未实现）

**手动命令先跑稳**：`memory consolidate`（host 命令或 CLI 子命令）读「上次巩固以来」的会话日志，
调模型生成摘要（`model/request` 带 `purpose: memory`），写 `memory/summary` 并把结论并进
`MEMORY.md`；一次巩固是普通会话，可重放。

**定时器住在 host**：一个 interval 触发器，不是内核 cron；默认关闭，显式开启；关掉时零副作用。
DSH 的 `schedule` 扩展轴有 6 个方法，mini 只做「按 interval 触发一次巩固」，不做完整调度器。

**完成判据**：手动跑一次把两个会话的结论并进长期记忆；同一份日志重放得到同一条 `memory/summary`；
关掉时零副作用。

## 5. 与斜杠命令的关系（未实现）

壳面命令（另开 change）：

- `/memory`：看当前加载了哪些 scope、各自多少字节、最近一次写入；
- `/remember <text>`：写入项目 memory（走 `memory` 工具，日志有记录）；
- `/forget <text>`：从 memory 删除/替换（同样走工具与审批）。

这些命令**不绕过内核**：它们调用同一个 `memory` 工具，CLI 与 host 走同一份命令面。

## 6. 已定的开放问题（2026-11-29）

- `memory/loaded` 的 `content` **完整落盘**（受 8192 字节预算约束）；`replay` 用同一条记录，
  不再读文件。
- 项目 memory 与用户 memory 同名冲突：先按「项目 > 用户」，两层都注入，不做合并。
- `memory` 写默认审批：`approval=ask` 要审批；`auto` 直接写；`read-only` 拒绝。
- 记忆不进压缩的遮蔽范围；被遮蔽后靠 `_catalog_shadowed` 重发，投影三态留给 M11 的后续。
