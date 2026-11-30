# 记忆：DSH 对照与 MEM1 / MEM2 的设计与现状

**定位**：MEM1 已实现（2026-11-29），这份文档记录「为什么这样」与「代码落在哪」；对外行为以
`openspec/specs/memory/spec.md` 为准。MEM1b（卫生加固）已实现并归档（2026-11-30）；MEM2（Wiki 化与
渐进披露）已实现（2026-11-30，apply 中）；MEM3（离线巩固 / Dreaming）与 MEM4（会话流水检索）仍是规划。
架构对照见 `docs/analysis-memory-architecture-2026-11-30.md`，序列与进入条件见 `docs/roadmap.md` 的 MEM 段。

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
- `MemoryStore` Protocol：`load` / `read` / `write` / `display`（`search` 工具动作复用 `read`；`MemoryStore.search` 留待后续）；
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

`src/mini_harness/tools/memory.py`，`action` 为 `read` / `search` / `append` / `replace`，`scope` 只能是
`project` / `user`；`target_path()` 返回 `None`（专用边界，scope 映射固定路径）。

| action | 前置 | 行为 | 结果 |
|---|---|---|---|
| `read` | — | 读当前文件并记 `last_read[scope] = digest` | 正文；空文件返回「（空记忆）」 |
| `search` | — | 大小写不敏感子串匹配，按行返回行号；4096 字节上限 | 匹配行；空记忆 / 未找到 |
| `append` | 本会话读过且 digest 未变 | 末尾追加（保证换行），原子写 | 新字节数 / digest |
| `replace` | 同上 | `old_string` 必须恰好出现一次 | `EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS` |

- 未读就写 → `WRITE_WITHOUT_READ`；读后文件被外部改 → `STALE_EDIT`。
- 结果超过 **8192 字节** → `MEMORY_FULL`，不写盘；`read` 超过 64 KiB 同样 `MEMORY_FULL`。
- `mutates()` 按 action 判定（`read` / `search` 不算写）：`read-only` 只拒写；`ask` 只对写问人；
  计划模式只拦写。`memory` 仍在 `PLAN_BLOCKED_TOOLS` 里，但判定等参数校验之后。

### 3.5 预算与失败

- 每 scope 8192 字节；加载超限取头部 8192 字节（UTF-8 边界回退）并在正文后加
  `Memory budget: truncated … to 8192 bytes. Use memory(action="search") …`，`truncated: true`。
- `search` 单次输出上限 4096 字节；匹配条数由字节上限自然约束。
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

### 3.7 MEM1b 卫生加固（已实现，2026-11-30）

change `mem1b-memory-hygiene`。目标是不动内核、不改注入语义，只补「记忆长大之后还能用」的五个缺口：

| 项 | 形状 | 为什么 |
|---|---|---|
| `search` | `memory(action="search", query=…)`；大小写不敏感子串、行号、4096 字节上限；只读 | 8 KiB 截断后模型没有下一步；`search` 给按行定位，但不替代 `read`（不写 `last_read`，不能绕过 CAS） |
| 重复拒绝 | 完整行/块精确匹配 → `MEMORY_DUPLICATE`，不写盘 | `append` 堆积会挤占预算；语义去重留给 MEM3 |
| 预算反馈 | 写结果 `N/8192（P%）`；`P ≥ 80` 提示合并/删除；`read` 超 8192 字节提示注入只含头部 | 让压力在 `MEMORY_FULL` 之前可见 |
| marker 可执行 | 截断 marker 指向 `search` / `read` | 「截断」不是终点，下一步要能走 |
| 描述给方向 | 只记隐性规则/决策/坑；一行一条；不记临时状态、可推导事实、密钥 | 文章 §2 的输入端筛选；不写死规则（CL-Bench） |

规格增量见 `openspec/changes/archive/2026-11-30-mem1b-memory-hygiene/specs/memory/spec.md`；复核见
`docs/verification/mem1b-memory-hygiene-dsh-review.md`。

## 4. MEM2 Wiki 化与渐进披露（L3，已实现，2026-11-30）

当 `MEMORY.md` 经常超过 8 KiB 时，单文件全文注入不再够用。照 Claude Code 的两层与 Karpathy LLM Wiki 的
「Markdown + 索引 + grep」，把「每轮注入什么」与「按需读什么」分开。

### 4.1 布局与检测

| 内容 | 项目 scope | 用户 scope |
|---|---|---|
| 索引（每轮注入） | `<发现根>/MEMORY.md` | `$MINIHNS_HOME/MEMORY.md` |
| topic 正文（按需读） | `<发现根>/.minihns/memory/topics/<slug>.md` | `$MINIHNS_HOME/memory/topics/<slug>.md` |

- **索引检测靠显式标记**：首行 `<!-- mini-memory-index v1 -->`。没有标记 = 旧扁平模式，全文注入、
  行为与 MEM1b 完全一致；这保证旧文件与手改坏的文件永远有一条安全退路。
- **slug**：`^[a-z0-9][a-z0-9-]{0,47}$`，`_` 与中文不进文件名。标题是中文时由模型给英文 slug；
  给不出时用 `t-<6 位 hex>`（由标题 hash 派生，确定性）。大小写不敏感文件系统上不会撞名。
- **不把 `.minihns/memory/` 放进工作区**：项目记忆锚**发现根**，默认模式下发现根是启动目录、
  工作区是 `$MINIHNS_HOME/workspaces/<id>/`，两者不重合。但**读不受围栏限制**（`judge_fence` 只判
  `mutates=True`）：注入块给一行 `Memory dir: <绝对路径>`，标准文件工具就能按需读 topic；`memory`
  工具是免路径读入口。写工具（`write` / `edit`）工作区外的写被围栏拦；但 `bash` 的
  `raw_path=None`，边界轴对它恒真（ADR-0008），所以「写只走 `memory` 工具」是约定与审批，不是
  围栏强制——`bash` 可绕过 CAS，记在 ADR-0047。

### 4.2 索引与预算

- 一行一条：`- [标题](topics/<slug>.md) — 一句话`；标题唯一（lint 查重复）。
- 预算 **4096 字节 / 32 条**。原规划「2 KiB / 40 行」在中文下算不过来：一条约 120 B（标题 30 B +
  路径 20 B + 一句话 60 B + 语法 10 B），40 条 ≈ 4.8 KiB。索引宁可比正文先满，也不能注入时再截断
  （截断索引 = 静默丢条目）。
- 索引写满 → `MEMORY_FULL`，提示合并条目或把条目迁到 topic；加载截断只作手改文件的兜底。

### 4.3 注入什么

每轮每个 scope 一条 `memory/loaded`，`kind: "index" | "flat"`：

```json
{
  "turn_id": "s1",
  "scope": "project",
  "kind": "index",
  "path": "MEMORY.md",
  "digest": "sha256:…",
  "bytes": 1180,
  "truncated": false,
  "topics": [{"name": "package-manager", "bytes": 1420, "updated": "2026-11-30T12:00:00Z"}],
  "content": "<system-reminder>…索引正文 + topic 清单 + lint 摘要…</system-reminder>"
}
```

- 注入正文 = 索引 + 一行 topic 清单（`package-manager.md 1.4 KiB`）+ 一行 `Memory dir: <绝对路径>`
  + 一行 lint 摘要（`Lint: 1 dead link, 1 orphan — run minihns memory lint`）；**不注入任何 topic
  正文**。`Memory dir` 是唯一允许注入的绝对路径，只指向记忆目录。
- digest 覆盖索引内容 + topic 元数据（name / bytes / mtime_ns）：topic 变了会重发一次清单，
  模型不会拿着过期目录找文件。digest 只用于「要不要再发」，`replay` 不重算。
- topic 正文只经工具结果或标准文件工具进上下文；`fold` 与 `replay` 的规则不变。

### 4.4 读与检索

两条读入口（对写 CAS 不等价）：**标准文件工具**（`read` / `bash` 的 `rg`、`ls`、`cat`，按注入的 `Memory dir`）与
**`memory` 工具**（免路径）。前者对齐 Claude Code 的「topic 按需用标准文件工具读」，后者是稳定、
可测、CAS 感知的入口。

| 动作 | 行为 |
|---|---|
| `read(scope)` | 索引模式返回索引正文；扁平模式返回全文（MEM1 行为） |
| `read(scope, topic=…)` | 返回该 topic 正文；记 `last_read["<scope>:<topic>"] = digest`，作为 topic 写入的 CAS 前置 |
| `search(scope, query)` | 搜索引 + 该 scope 的全部 topic；索引命中带 `index:行号:`，topic 命中带 `topic:<slug>:行号:`；4096 字节上限；大小写不敏感子串 |

- `search` 扩展成跨 topic 是 MEM2 的硬要求：否则模型只能靠猜 slug 逐个 `read`。
- 不做语义检索、不做中文分词、不建向量索引；几百个 topic 内子串 + 索引够用（Karpathy 的经验值）。

### 4.5 写与索引维护

| 动作 | 语义 | 失败与顺序 |
|---|---|---|
| `append(scope, topic=…)` | 追加到 topic 末尾 | 需先 `read(topic)`；digest 不符 → `STALE_EDIT` |
| `write(scope, topic, title, summary, content)` | 新建或整体替换 topic | 新建不要求先读；替换已存在 topic 需先 `read(topic)`。先写 topic，再 upsert 索引行；索引失败返回 `TOOL_IO_FAILED` + 「topic 已写，索引未更新」，lint 会报孤儿 |
| `delete(scope, topic=…)` | 删 topic 与索引行 | 需先 `read(topic)`；先删索引行再删文件——失败留孤儿、可重试 |

- 索引 upsert 是 store 内部的读改写：不要求模型先读索引；并发外部改写时以最后写入者为准，
  漂移由 lint 事后发现（不做索引级 CAS，见 design D5）。
- `replace(scope)` 仍用于修索引行；`append(scope)` 在扁平模式保留，索引模式拒绝（返回
  `MEMORY_NOT_INDEXED`，提示用 `write(topic)`）。
- 审批与档位：读 / 检索只读；写 / 删按 `mutates()` 走 `read-only` 拒绝、`ask` 问人、计划模式拒绝。
- 预算：索引 4096 字节；单 topic 16384 字节；`read` 单次仍受 64 KiB 上限。

### 4.6 lint（确定性，不用模型）

`minihns memory lint [--scope project|user] [--json]`，默认只读；省略 `--scope` 时检查两个 scope：

- 死链：索引行指向的 topic 不存在；
- 孤儿：topic 文件没有被索引；
- 重复标题（大小写不敏感）；
- 索引 > 4096 字节或 > 32 条；单 topic > 16384 字节；
- 有 topics 但 `MEMORY.md` 缺 marker；非法索引行（缩进条目、手写行）。

每次发出 `memory/loaded` 时把摘要塞进注入块（一行），完整报告走 CLI。`--fix` 不做：修索引是写操作，先让模型/人看见。

### 4.7 迁移

`minihns memory split --scope project|user [--dry-run] [--write]`（`--scope` 必填）：

- 切分优先级：有 `## ` → 每节一个 topic，第一个 `## ` 之前的非空内容进 `general`；无 `##` 但有
  列 0 的顶层 bullet → 每条 bullet 一个 topic（正文从该 bullet 到下一条顶层 bullet，含缩进续行、
  空行与中间散文），第一条之前的内容进 `general`；两者都没有 → 整份进 `topics/general.md`。
  `## ` 与顶层 bullet 的识别忽略 fenced code block 内部的行。
- 条目数超过 32、索引预估超过 4096 字节、单 topic 超过 16384 字节、标题 casefold 重复、slug 重复或
  目标 topic 已存在 → 拒绝，提示先合并条目、加 `##` 分节或清掉同名 topic。
- 标题取 `##` 文本或 bullet 首行（无标题取「General」），summary 取该条第一行（截 60 字符）。
- 先写 topic，再校验拼接，最后写索引并加 marker；中途失败索引仍是旧的扁平文件，已写 topic 作为
  孤儿由 lint 报出。
- `--dry-run` 打印「哪一条 → 哪个 slug / 多少字节」；已有 marker 时拒绝并返回非零。
- 无损判据：拆分前后把 topic 正文按索引顺序拼回去，与原文逐字节相等（末尾换行归一除外）。

### 4.8 规模上限与明确不做

- 上限：32 条索引 / 单 topic 16 KiB / 64 KiB 读取；每条注入正文（索引 + 清单 + 模板）≤ 8 KiB。
  上千个 topic 后再谈专门检索层，不提前建向量库。
- 不做：向量 / 图记忆、每轮自动抽取、语义去重（MEM3 的 `MERGE`）、git 自动初始化、
  跨用户 / 组织 scope、模型判断式蒸馏。

**完成判据**：索引注入 ≤ 4 KiB；模型能按索引 `read(topic)` / `search` 找到正文；`memory lint`
能报出死链、孤儿、超预算；旧单文件可无损拆分（dry-run 与实跑）；`replay` 逐点相等。

## 5. MEM3 离线巩固（Dreaming，MEM2 之后，未实现）

在 MEM2 的 topic 结构上做模型对账。`minihns memory consolidate --since <seq|time> [--dry-run]` 读
「上次巩固以来」的会话日志（L1 底账），产出操作集而不是「一段摘要再 append」。

### 5.1 操作集

| op | target | 前置 | 语义 |
|---|---|---|---|
| `ADD` | `scope/topic` 或索引行 | topic 不存在 | 新建 topic（含 title / summary）或追加索引行 |
| `UPDATE` | `scope/topic` | `before_digest` 匹配 | 替换正文或索引行 |
| `DELETE` | `scope/topic` | `before_digest` 匹配 | 删 topic 与索引行 |
| `MERGE` | 两个 topic → 一个 | 两者 digest 都匹配 | 正文合并、来源取并集、删旧建新 |
| `SPLIT` | 一个 topic → 两个 | digest 匹配 | 按 `##` 拆分，新 slug 由模型给 |

### 5.2 来源、落盘与恢复

- 每条 op 必带 `sources: ["<session_id>#<seq>", …]` 与 `reason`；候选引用要读回原文校验，
  引用不到或与流水矛盾的 op 不写。
- 一次巩固写一条 `memory/consolidated`：`{sources, ops, applied, failed, before_digest, after_digest}`。
- **多文件没有事务，用幂等重放代替回滚**：崩溃后重跑，`before_digest` 已变的 op 跳过；半成品由 lint 暴露
  （死链 / 孤儿），不假装原子。
- 无新日志 → no-op，不写事件。

### 5.3 剪枝与定时器

- 剪枝：被流水否定，或连续 N 次巩固未被引用且无来源；不按时间无条件过期。
- 定时器住在 host：一个 interval 触发器，不是内核 cron；默认关闭，显式开启；关掉时零副作用。
  DSH 的 `schedule` 扩展轴有 6 个方法，mini 只做「按 interval 触发一次巩固」。

**完成判据**：手动跑一次能纠一条与流水矛盾的笔记并记理由；同一份日志重放得到同一条
`memory/consolidated`；lint 从红转绿；关掉时零副作用。

**明确不做**：每轮自动总结、无来源的「凭印象」改写、跨用户、向量检索、内核内置 cron。

## 5A. MEM4 会话流水检索（待评估，未实现）

给模型一个 `recall(query, scope=project, limit)`，扫 `sessions/*.jsonl` 返回 `session_id#seq + 片段`。
这是文章 L1 的检索面，也是 mini 相对别家最便宜的一层——日志本来就在。

- **不建索引**：线性 grep；几百份会话内够用。到上千份再谈专门检索层。
- **项目过滤**：按 `session/start` 记录的项目锚过滤，不能把别的项目日志倒给模型。
  `project_root`（发现根）在 MEM4 自己的提案里补，不依赖 MEM2。
- **脱敏**：命中片段先过密钥 / 令牌正则；大块工具输出只回摘要与 seq；`recall` 自身结果进日志，可审计。
- **默认关闭**：`recall` 是工具还是 CLI 子命令（`minihns recall`）待裁；若做成工具，要单独过审批档位。
- **进入条件**：MEM3 稳定 + ≥ 2 次真实「想不起上次」；隐私评审先过。

**明确不做**：embedding、跨用户、把整段流水当上下文注入。

## 6. 与斜杠命令的关系（未实现）

壳面命令（另开 change）：

- `/memory`：看当前加载了哪些 scope、各自多少字节、最近一次写入；
- `/remember <text>`：写入项目 memory（走 `memory` 工具，日志有记录）；
- `/forget <text>`：从 memory 删除/替换（同样走工具与审批）。

这些命令**不绕过内核**：它们调用同一个 `memory` 工具，CLI 与 host 走同一份命令面。

## 7. 已定的开放问题（2026-11-29）

- `memory/loaded` 的 `content` **完整落盘**（受 8192 字节预算约束）；`replay` 用同一条记录，
  不再读文件。
- 项目 memory 与用户 memory 同名冲突：先按「项目 > 用户」，两层都注入，不做合并。
- `memory` 写默认审批：`approval=ask` 要审批；`auto` 直接写；`read-only` 拒绝。
- 记忆不进压缩的遮蔽范围；被遮蔽后靠 `_catalog_shadowed` 重发，投影三态留给 M11 的后续。

## 8. 与 Anthropic 四层 / Letta / Mem0 的对照（2026-11-30）

| 文章/框架 | mini 现状 | 差距 | 处置 |
|---|---|---|---|
| L1 Transcripts | 事件日志 JSONL，append-only、可重放 | 模型侧无检索入口 | MEM4（待评估）`recall` |
| L2 Notes | 两份 `MEMORY.md`，扁平 | 无分节、无来源、无时间戳 | MEM1b 卫生已归档；MEM2 分节；MEM3 加来源 |
| L3 Wiki | 无 | 无结构化知识网络 | MEM2 索引 + topic（propose） |
| L4 Injected | 每轮注入全文 ≤ 8 KiB | 截断后无下一步 | MEM1b `search` + marker（已实现） |
| Dreaming | 无 | 无对账/纠错/剪枝 | MEM3 离线巩固 |
| Letta sleep-time | 无 | 无空闲期整理 | MEM3 定时器（默认关闭） |
| Mem0 混合检索 | 无（`read` 全文件） | 无按行定位 | MEM1b `search` 已实现；向量不做 |
| Mem0 scope | project / user | 无 run/agent/org | 不做（单用户 CLI） |
| 三条法则 | 底账 ✅ / 索引 ❌ / 给方向 ✅ | 索引这一条 | 索引 → MEM2；给方向 → MEM1b 描述已落地 |

**顺序**：MEM1（基础）→ MEM1b（卫生）→ MEM2（容量 / 结构）→ MEM3（可信）→ MEM4（待评估）。
先让 8 KiB 用得干净，再把知识搬到可按需检索的结构里，再用流水对账让它可信，最后才把 L1 直接开放给模型。
每一步的进入条件与出口判据见 `docs/roadmap.md` 的 MEM 序列表。
