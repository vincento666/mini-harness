# memory-thin-tool：记忆工具薄化为 add / replace / remove

## Why

MEM1/MEM2 把记忆做成了「索引 + topic + lint + split + CAS」的小型 Wiki：两套读入口、七类 lint、拆分迁移、写前先读与 digest CAS。它解决了 8 KiB 硬墙，但代价是工具面、规格面与测试面都远大于记忆本身的价值。

2026-12-01 复核 Hermes Agent：它有一个独立的 `memory` 工具，但只做 `add` / `replace` / `remove`；两份固定文件 `MEMORY.md`（2200 字符）与 `USER.md`（1375 字符）；会话开始冻结快照注入，工具写入不刷新当轮上下文。Claude Code / Codex 则更薄：注入 + 标准文件工具或后台整理。主流没有「索引 + lint + split」这一层。

mini 保留一个薄工具的理由是用户级记忆在 `$MINIHNS_HOME`（围栏工作区之外），文件工具写不到；项目级记忆是普通文件，工作区覆盖发现根时本来就能用文件工具读写。这不是另造一套文件系统，而是给围栏外的那一份留一个固定入口。

## What Changes

- **工具**：`memory` 只保留 `add` / `replace` / `remove`；`scope` 固定 `project` / `user`；删除 `read` / `search` / `write` / `delete`、`topic` 与索引维护。三个动作都算写：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
- **写语义**：`add` 追加并拒绝完全重复（`MEMORY_DUPLICATE`）；`replace` / `remove` 用唯一子串匹配，0 次 `EDIT_TARGET_NOT_FOUND`、多次 `EDIT_TARGET_AMBIGUOUS`；删除先读后写与 digest CAS。
- **预算**：按字符，project **2200**、user **1375**（Hermes 同形）；超限写入 `MEMORY_FULL`；缩短写入不受上限阻断。
- **注入**：会话开始每个 scope 冻结注入一次；会话中文件变化或删除不重发；被压缩遮蔽后重读当前文件重发一次。`memory/loaded` 删 `kind` / `topics`，保留 `scope` / `path` / `digest` / `bytes` / `truncated` / `content`；`replay` 仍只依赖日志。
- **删除**：索引模式、topic 目录、lint、split、`minihns memory lint|split`，以及 `MEMORY_NOT_FOUND` / `MEMORY_NOT_INDEXED` 结果词与相关异常。
- **项目记忆**：固定 `<发现根>/MEMORY.md` 普通文件；文件工具可读；显式 `--workspace` 覆盖发现根时可写；默认会话模式的发现根在围栏外，写仍走 `memory` 工具。用户记忆在 home，写走 `memory` 工具 + 审批。

**DSH 对照**：DSH 没有独立 memory 子系统（与 MEM2 的结论一致）。本 change 是对 mini 自有扩展的收缩，不做 `aligned` 声明；写路径的 CAS 放弃与 `bash` 越界风险以 ADR 记录，旧 ADR-0047 标 `superseded`。

## Impact

- 代码：`memory.py`（store / 渲染 / 常量）、`tools/memory.py`（参数、动作、结果）、`loop/turn_loop.py`（冻结注入、`MemoryState`）、`cli/main.py`（删子命令）、`tools/registry.py`（结果词）。
- 规格：`memory` 主规格 6 条 MODIFIED、8 条 REMOVED，Purpose 重写。
- 文档：`docs/reference/memory.md`、`docs/roadmap.md`、`docs/CURRENT.md`；新增 ADR-0048。
- 测试：删 `test_memory_wiki.py`；重写 `test_memory.py` / `test_memory_tool.py`；词表测试同步。

## Non-goals

向量检索、自动抽取、定时巩固、会话级记忆、跨项目共享、索引 / topic / lint / split 的替代物、用户级记忆的后台任务、`memory` 的只读动作。

## 人裁（已决）

1. 上限取 Hermes 同形：project 2200 / user 1375 字符。
2. 冻结注入：会话开始后不再因外部改动重发；压缩遮蔽后重发当前文件。
3. `remove` 只删 `old_string` 本身，不整理空行。
