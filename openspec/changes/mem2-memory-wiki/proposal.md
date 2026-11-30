# mem2：记忆 Wiki 化与渐进披露（索引 + topic）

## Why

MEM1 与 MEM1b 让 8 KiB 内的记忆可用：能读、能按行搜、重复追加被拒、预算压力可见。但 8 KiB 是**硬墙**——
`MEMORY_FULL` 直接拒写，模型只能删旧条目换新条目，跨会话知识装不下。MEM1b 的 `search` 只解决了「截断后
还能找」，没有解决「装不下」。

MEM2 把「每轮注入什么」与「按需读什么」分开：`MEMORY.md` 收缩为索引，正文下沉为 topic 文件，模型按索引
用 `read(topic)` / `search` 取正文。这也是 Anthropic 四层里 L3 Wiki 与 Karpathy「Markdown + 索引 + grep」
的最小形状；不引入向量库，保持确定性、可测、可重放。

## What Changes

**DSH 对照**：DSH 没有独立 memory 子系统，MEM2 不是照抄某个 DSH 机制，而是 mini 在「约定文件 +
会话日志」之外的扩展；十项对齐里没有同名机制可逐点对照，按 `simplified` / `deferred` 记录，
不声称 `aligned`。写路径的 `bash` 绕过 CAS 是 ADR-0008 的既有边界，记在 ADR-0047。

- **索引**：`MEMORY.md` 仍是唯一入口，首行标记 `<!-- mini-memory-index v1 -->`；没有标记 = 旧扁平模式
  （全文注入，MEM1b 行为一字不改）。索引一行 `- [标题](topics/<slug>.md) — 一句话`，预算 **4096 字节 / 32 条**。
- **topic 正文**：项目 `<发现根>/.minihns/memory/topics/<slug>.md`；用户 `$MINIHNS_HOME/memory/topics/<slug>.md`；
  slug 只允许 `^[a-z0-9][a-z0-9-]{0,47}$`。
- **注入**：每轮每个 scope 一条 `memory/loaded`，`kind: "index" | "flat"` + `topics[]`（name / bytes / updated）；
  注入正文 = 索引 + topic 清单 + 一行 lint 摘要，**不注入 topic 正文**。digest 覆盖索引与 topic 元数据，
  topic 变了会重发一次清单。
- **读**：两套读入口——① **标准文件工具**（`read` / `bash` 的 `rg` / `ls`），注入块给一行
  `Memory dir: <绝对路径>`（只暴露记忆目录本身）；② `memory(action="read", topic=…)`，不需要路径。
  `search` 扩成跨索引 + 该 scope 全部 topic，结果带 `topic:行号:` 前缀。这对齐 Claude Code 的
  「索引启动注入、topic 按需用标准文件工具读」；**更正**：mini 的围栏只约束写操作，读不被拒，
  此前「bash 会被围栏拒绝」的说法是错的（见 D1）。
- **写**：新增 `write(topic, title, summary, content)` 与 `delete(topic)`；`append` / `replace` 支持 `topic`。
  topic 落盘后 upsert 索引行；删除先删索引行、再删文件（失败留孤儿，可重试）。保留 CAS（按目标
  `scope` 或 `scope:topic`）、审批、档位与预算（索引 4 KiB、单 topic 16 KiB）；新建 topic 不要求先读，
  替换已存在 topic 与删除必须先读。索引模式下裸 `append` 拒绝，避免写坏索引行。
- **lint**：确定性检查死链、孤儿、重复标题、索引超限、topic 超限、缺 marker；每次发出
  `memory/loaded` 时注入一行摘要，完整报告走 CLI `minihns memory lint`（只读）。
- **迁移**：CLI `minihns memory split --scope … [--dry-run] [--write]`：有 `##` 按节拆，前言进
  `general`；无分节按顶层 bullet 一条一个 topic（`general` 在前）；散文整份进 `topics/general.md`；
  重复标题 / slug 冲突 / 已有同名 topic / 超容量一律拒绝；已有 marker 拒绝。
- **结果词**：新增 `MEMORY_NOT_FOUND` 与 `MEMORY_NOT_INDEXED`；扁平模式下调用 topic 写操作或
  `read(topic)` → `MEMORY_NOT_INDEXED`，提示先 `minihns memory split`；重复标题 → `MEMORY_DUPLICATE`。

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

## 主流对照（2026-11-30 核）

| 系统 | 注入什么 | 正文怎么读 | 组织 |
|---|---|---|---|
| Claude Code auto memory | `MEMORY.md` 前 200 行 / 25 KB | 标准文件工具按需读 topic | 一条记忆一个 topic 文件，索引一行 |
| Codex | `AGENTS.md` 层级 + Memories | Memories 后台整理、需要时参考 | `~/.codex/memories/`，非 wiki |
| Karpathy LLM Wiki | `index.md` | 文件搜索 / 读取 wiki 页 | `index.md` + 页面 + `log.md`，约百份来源内够用 |

出处：Claude Code「前 200 行 / 25 KB、topic 文件按需读」见
<https://code.claude.com/docs/en/memory/>；Codex 的 `~/.codex/memories/`、后台整理与摘要注入见
OpenAI Academy《Codex 301》培训材料；Karpathy 的索引 + Markdown 页 + 文件搜索见
`docs/analysis-memory-architecture-2026-11-30.md` 的引用。

mini 的差异：注入预算只有 8 KiB，所以索引压到 **4096 字节 / 32 条**（Claude 的 200 行 / 25 KB 放不下）；
写工具（`write` / `edit`）受工作区围栏约束，但 `bash` 的 `raw_path=None` 让边界轴对它恒真
（ADR-0008），所以**写只走 `memory` 工具是约定与审批，不是围栏强制**；残余风险记在 ADR-0047。
读路径对齐主流——标准文件工具与 `memory` 工具都可用，但标准文件工具的读不满足写路径的先读 CAS。
Codex 那种后台整理属于 MEM3，不在本 change。

## 人裁（四处）

1. **索引预算**：4096 字节 / 32 条（已人裁）——原规划 2 KiB / 40 行在中文下算不过来（40 × ~120 B ≈ 4.8 KiB）。
2. **topic 读取路径**：标准文件工具 + `memory` 工具双入口（已人裁：按主流 harness 做法）——注入
   `Memory dir:` 绝对路径，只暴露记忆目录；`memory` 工具保留为免路径入口。**更正**：围栏只约束写，读不被拒。
3. **索引维护**：`write(topic)` / `delete(topic)` 自动 upsert / 删除索引行（已人裁）——索引是派生元数据，
   减少孤儿；手改造成的漂移由 lint 报出。
4. **拆分粒度**：`##` 按节；无分节按顶层 bullet 一条一个 topic（已人裁：按 Claude Code / Codex 做法，
   一条记忆一个文件）；散文整份进 `general.md`；超出索引容量时拒绝。
