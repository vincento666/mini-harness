# E2 组件接缝：MemoryStore（记忆）

## Why

MEM1 已经把记忆做成薄工具与两个固定文件，但 store 还挂在 `SessionEnv.memory` 上：`turn_loop.run_session`、`cli._chat_session`、`session.host` 三处各自构造 `default_memory_store`，轮循环直接读 `env.memory`，`tools/memory.py` 与 `tools/subagent.py` 也直接拿 `session.memory`。E2 的验收要求「换一个 in-memory fake store，会话行为跟着变，且不改 `turn_loop.py`」；现在换 store 必须同时改入口构造点与 `SessionEnv`，接缝没有闭合。

本 change 把 `MemoryStore` 收进 `SessionComponents`，让 `turn_loop` 只经 `env.components.memory` 使用记忆；行为、事件、预算、两个 scope、冻结注入与 replay 语义全部不变。

## 一手调研（DSH，`841f76d3c51966375ebed9b25512ebce4ac02079`）

- DSH 的服务键里**没有 `memory`**；它的跨会话保留靠 session/resume、`AGENTS.md` 类约定文件与 `compaction`（记录见 `docs/reference/e2-component-seams.md` §3.5、`docs/reference/memory.md` §6）。
- 因此本 change **不是 DSH 模块复刻**，不做 DSH 十项对齐表；只借 E2 的「会话级组合根」语言（`SessionComponents` + `ComponentInfo` 清单）。记忆的文件形状、2200/1375 字符预算、冻结注入与 `add/replace/remove` 工具来自 MEM1（Hermes 同形），本 change 不改这些行为。
- 本机没有 DSH 检出；上述结论以仓库内已归档的一手记录为准，独立复核子代理需确认没有把「DSH 无此模块」误写成「DSH 有此模块」。

**对齐结论**：`deferred`（DSH 无对应模块，不复刻）；mini 内部对齐 MEM1 现有行为，默认路径零变化。

## What Changes

- `src/mini_harness/memory.py`：
  - `MemoryStore` Protocol 迁到 `components.py`（与其它组件协议同处）；`FileMemoryStore` 增加 `info`（`memory/file`，config hash 覆盖两个字符上限）。
  - 新增 `NullMemoryStore`（`memory/none`）：内存空实现，供 `DEFAULT_COMPONENTS` 与未配置记忆的测试使用；`load` 无内容时返回 `None`，`read` 同理，`write` 写进进程内字典，`display` 返回 scope。
- `src/mini_harness/components.py`：
  - `SessionComponents` 增加 `memory: MemoryStore`，`payload()` 变 7 条（`provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory`）。
  - `compose_components(settings, *, registry, approval_id=None, memory=None)`：`memory` 为空时用 `NullMemoryStore`；生产装配传入 `FileMemoryStore`。
  - `DEFAULT_COMPONENTS.memory = NullMemoryStore()`。
- `src/mini_harness/session/assembly.py`：`assemble` 构造 `default_memory_store(...)` 并传给 `compose_components`；四个入口共用这一份组合。
- `src/mini_harness/loop/turn_loop.py`：删除 `SessionEnv.memory` 字段；`_maybe_emit_memory` 改读 `env.components.memory`；`run_session` 不再自行构造 store。
- `src/mini_harness/cli/main.py`、`src/mini_harness/session/host.py`：删除各自的 `default_memory_store` 构造，改用 `prepared.components.memory`。
- `src/mini_harness/tools/memory.py`：读写改走 `context.session.components.memory`；删除「记忆存储不可用」的 `None` 分支。
- `src/mini_harness/tools/subagent.py`：子会话继承父 `components`（已含 memory），删除 `memory=session.memory`。
- 测试：默认清单 7 条；fake in-memory store 改变注入正文；memory 工具写入落到 `components.memory`；子会话继承同一 store；同一进程两套组合互不影响。

## Impact

- 代码：`memory.py`、`components.py`、`session/assembly.py`、`loop/turn_loop.py`、`cli/main.py`、`session/host.py`、`tools/memory.py`、`tools/subagent.py`。
- 规格：`session` delta（组件清单增加 `memory`，新增「替换 MemoryStore 改变注入」场景）。
- 测试：seam ①（会话装配与清单）、seam ②（工具写入落到组件）、seam ⑦（子会话继承）；默认路径逐点不变。
- 文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补一条 MemoryStore；`docs/verification/e2-memory-store-uat.md`。

## Non-goals（本轮明确不做）

- 不加 `search`（E2 文档标 optional；MEM2 未落地，无消费者）。
- 不改 `render_memory` 的正文格式、预算常量、`MemoryState`、`memory/loaded` payload 与折叠。
- 不改 `memory` 工具的 `add/replace/remove` 语义、围栏/审批/计划模式、原子写。
- 不做组件目录发现、CLI overrides、HMR、远程组件、多租户。
- 不新增事件类型、结果词、停止理由；不改 A–F 不变量。

## 人裁决（2026-12-03）

1. **接缝形状**：`SessionComponents.memory` 非可选；`DEFAULT_COMPONENTS` 用 `NullMemoryStore`，生产装配注入 `FileMemoryStore`。
2. **search**：本轮不加，标 deferred。
3. **范围上限**：3 个实现切片；遇到「要把渲染/预算也变成组件方法」或「需要新记忆语义」的设计分叉就停。
