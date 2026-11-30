# mem2：记忆 Wiki 化与渐进披露（索引 + topic）

## Why

MEM1 与 MEM1b 让 8 KiB 内的记忆可用：能读、能按行搜、重复追加被拒、预算压力可见。但 8 KiB 是**硬墙**——
`MEMORY_FULL` 直接拒写，模型只能删旧条目换新条目，跨会话知识装不下。MEM1b 的 `search` 只解决了「截断后
还能找」，没有解决「装不下」。

MEM2 把「每轮注入什么」与「按需读什么」分开：`MEMORY.md` 收缩为索引，正文下沉为 topic 文件，模型按索引
用 `read(topic)` / `search` 取正文。这也是 Anthropic 四层里 L3 Wiki 与 Karpathy「Markdown + 索引 + grep」
的最小形状；不引入向量库，保持确定性、可测、可重放。

## What Changes

- **索引**：`MEMORY.md` 仍是唯一入口，首行标记 `<!-- mini-memory-index v1 -->`；没有标记 = 旧扁平模式
  （全文注入，MEM1b 行为一字不改）。索引一行 `- [标题](topics/<slug>.md) — 一句话`，预算 **4096 字节 / 32 条**。
- **topic 正文**：项目 `<发现根>/.minihns/memory/topics/<slug>.md`；用户 `$MINIHNS_HOME/memory/topics/<slug>.md`；
  slug 只允许 `^[a-z0-9][a-z0-9-]{0,47}$`。
- **注入**：每轮每个 scope 一条 `memory/loaded`，`kind: "index" | "flat"` + `topics[]`（name / bytes / updated）；
  注入正文 = 索引 + topic 清单 + 一行 lint 摘要，**不注入 topic 正文**。digest 覆盖索引与 topic 元数据，
  topic 变了会重发一次清单。
- **读**：`memory(action="read", topic=…)` 读单个 topic；`search` 扩成跨索引 + 该 scope 全部 topic，结果带
  `topic:行号:` 前缀。**不把 bash 读 topic 作为主路径**：项目记忆锚发现根，默认模式下发现根 ≠ 工作区，
  bash 会被围栏拒绝；只有显式 `--workspace` 时两者才重合。
- **写**：新增 `write(topic, title, summary, content)` 与 `delete(topic)`；`append` / `replace` 支持 `topic`。
  topic 落盘后 upsert 索引行；删除先删文件再删索引行（宁可孤儿，不留死链）。保留 CAS（按目标
  `scope` 或 `scope:topic`）、审批、档位与预算（索引 4 KiB、单 topic 16 KiB）。
- **lint**：确定性检查死链、孤儿、重复标题、索引超限、topic 超限、缺 marker；每轮注入一行摘要，完整报告走
  CLI `minihns memory lint [--scope …] [--json]`（只读）。
- **迁移**：CLI `minihns memory split [--scope …] [--dry-run] [--write]`，按 `##` 分节；无分节整份进
  `topics/general.md`；已有 marker 拒绝；拆分前后内容逐字节可还原。
- **结果词**：扁平模式下调用 topic 写操作 → `MEMORY_NOT_INDEXED`，提示先 `minihns memory split`。

## Impact

- 代码：`memory.py`（索引/topic store、marker、lint、split、digest）、`tools/memory.py`（action / topic / 结果）、
  `loop/turn_loop.py`（`kind` / `topics` 注入与摘要）、`cli/main.py`（`memory lint` / `memory split`）、
  `events/fold.py`（无变化，仍还原 content）、`registry.py`（`MEMORY_NOT_INDEXED`）。
- 规格：`memory` 能力新增 7 条 Requirement、修改 3 条；`memory/loaded` 增字段，`replay` 语义不变。
- 文档：`docs/reference/memory.md` §4 与实现对齐；`docs/roadmap.md` 的 MEM 表更新状态。
- 测试：新增 `tests/test_memory_wiki.py`（store / lint / split）与 `tests/test_memory_tool.py` 的 topic 用例；
  `tests/test_vocabulary_reachability.py`、`tests/test_tool_registry.py` 词表同步。

## Non-goals

向量 / 图记忆、每轮自动抽取、语义去重（MEM3 的 `MERGE`）、git 自动初始化、跨用户 / 组织 scope、
模型判断式知识蒸馏、`memory lint --fix`（修索引是写操作，先让人看见）。

## 人裁（四处）

1. **索引预算**：4096 字节 / 32 条（推荐）——原规划 2 KiB / 40 行在中文下算不过来（40 × ~120 B ≈ 4.8 KiB）。
2. **topic 主读取路径**：只走 `memory` 工具（推荐）——bash 只在显式 `--workspace` 时可用，不能进判据。
3. **索引维护**：`write(topic)` / `delete(topic)` 自动 upsert / 删除索引行（推荐）——索引是派生元数据，
   减少孤儿；手改造成的漂移由 lint 报出。
4. **拆分粒度**：按 `##` 分节（推荐）——无分节整份进 `general.md`，不按 bullet 猜聚类。
