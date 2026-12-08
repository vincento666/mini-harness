# mem2b-memory-index：记忆索引与按需读取（最小复活）

## Why

MEM2 wiki 于 2026-11-30 落地，2026-12-01 被 `memory-thin-tool` 薄化删除：当时判断索引 / topic / lint /
split / CAS 的工具面与规格面远大于收益。现在按人裁重新评估，只恢复其中**索引 + topic 按需读**这一层：
单个 `MEMORY.md` 全量注入在 2200 / 1375 字符上限下装不下时只能删旧条目；索引把「注入什么」与「按需
读什么」分开，同时不改 flat 默认路径。

**触发**：人裁提前（2026-12-06）。需求证据（真实会话 ≥3 次 `MEMORY_FULL` 或 `truncated`）在本机现有
日志中未取得（默认 `$MINIHNS_HOME` 下没有 sessions 目录），因此本 change 以人裁为进入条件，效果由
UAT 与 E1 度量补证。

## What Changes

- **索引模式（opt-in）**：`MEMORY.md` 首行为 `<!-- mini-memory-index v1 -->` 时进入索引模式；没有
  marker 时保持 flat，行为与现在**逐字节一致**。索引一行 `- [标题](topics/<slug>.md) — 一句话`。
- **topic 正文**：项目 `<发现根>/.minihns/memory/topics/<slug>.md`，用户
  `$MINIHNS_HOME/memory/topics/<slug>.md`；slug 只允许 `^[a-z0-9][a-z0-9-]{0,47}$`。
- **注入**：索引模式只注入索引正文 + 一行 `Memory dir: <绝对路径>`，**不注入 topic 正文**；冻结注入、
  压缩遮蔽后重发、`replay` 只读 `content` 的语义不变。flat 的 `memory/loaded` payload 不加字段。
- **读**：只走标准文件工具（`read` / `ls` / `bash` 的 `rg`），按注入的 `Memory dir:` 路径读；不加
  `memory(action="read")`。
- **写**：新增 `write_topic`（`scope` / `topic` / `title` / `summary` / `content`）与 `delete_topic`
  （`scope` / `topic`）：topic 原子写后 upsert 索引行；删除先删索引行再删文件。沿用「不要求先读、无
  digest CAS」的薄工具语义。
- **模式互斥**：`add` / `replace` / `remove` / `consolidate` 只在 flat 可用；索引模式下返回
  `MEMORY_INDEX_MODE`。`write_topic` / `delete_topic` 只在索引模式可用，flat 下同样返回
  `MEMORY_INDEX_MODE`。
- **预算**：索引沿用 scope 字符上限（project 2200 / user 1375），不新增 `4096 / 32 条` 常量；单 topic
  上限 **16 KiB**（UTF-8 字节）。索引或 topic 超限返回 `MEMORY_FULL`，不写半份。
- **不做**：lint、split / 迁移 CLI、CAS、`memory` 只读动作、topic 级 `consolidate`、语义排序、向量。

**DSH 对照**：DSH 没有独立 memory 子系统（与 MEM2 结论一致），本 change 无可对齐的 DSH 机制；形状参照
Claude Code auto memory 的「索引启动注入、topic 按需用标准文件工具读」，出处
<https://code.claude.com/docs/en/memory/>（2026-12-06 复核，该页 auto memory 小节列有存储位置与
「how it works」；本机拉取被截断，只核到章节结构）。不声称 `aligned`。

## Impact

- 代码：`memory.py`（索引渲染 / marker / 常量 / `topic_dir`、`topic_path`）、`components.py`
  （`MemoryStore` 协议与 `NullMemoryStore` 的两个新方法）、`tools/memory.py`（两个新动作、模式互斥、
  结果词）、`loop/turn_loop.py`（索引注入与 `dir` 字段）、`tools/registry.py`（`MEMORY_INDEX_MODE`）。
- 规格：`memory` 主规格 5 条 MODIFIED、1 条 ADDED（此前一行误记为 3 条）；归档 sync 时一并修正 Purpose（去掉过时的
  CAS / 8 KiB 表述）。
- 文档：`docs/reference/memory.md`、`docs/roadmap.md`（MEM2b 行，并同步 MEM2 行与 MEM4 的
  「前提（索引）仍不存在」）、ADR 0053（**部分取代** 0048：恢复索引 / topic，保留 no-CAS / 无先读）。
- 测试：`tests/test_memory_index.py`（store / 注入 / 工具），`test_memory_tool.py` 与
  `test_memory_consolidation.py` 补模式互斥回归，`test_tool_registry.py` 与
  `test_vocabulary_reachability.py` 同步新结果词与可达路径。

## Non-goals

lint、split / 迁移、CAS、只读动作、topic 级巩固、自动抽取、定时巩固、语义去重、向量 / 图、跨项目
共享、按相关性排序、把 topic 正文注入上下文。

## 人裁（已决）

1. **触发**：人裁提前；需求证据未满足，效果由真实端点 UAT 与 E1 补。
2. **索引预算**：沿用 scope 字符上限，不恢复 MEM2 的 4096 字节 / 32 条。
3. **写入面**：只加 `write_topic` / `delete_topic`，不加 `read` / lint / split。
4. **巩固边界**：`consolidate` 只支持 flat；索引模式的 topic 级巩固记入 deferred。
