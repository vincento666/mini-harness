# 记忆架构：Anthropic 四层、主流框架与 mini 的加固/延伸（2026-11-30）

**图索引**：图 1 四层金字塔与 mini 覆盖｜图 2 离线巩固闭环｜图 3 记忆演进三阶段

**定位**：§1–§3 是可验证事实（文章原文 / 框架文档 / 仓库代码）；§4–§7 是建议，逐条标【建议·待人裁】；§8 是引用。对外行为以 `openspec/specs/memory/spec.md` 为准；本轮代码改动只到 `mem1b-memory-hygiene` 提案，未 apply。

---

## 1. 文章说了什么

来源：Anthropic《The components of agent memory》，Datawhale 中文转述（2026-11-10）。

### 1.1 边界：什么不算记忆

文章先把三种「信息留存」排除在记忆之外：训练权重、会话内的 in-context learning、为防爆窗而做的压缩摘要（compaction）。它讨论的记忆专指：**Agent 从任务与交互中习得、跨会话持久、后续轮次可自主读取的知识与规则**。

### 1.2 两个失败模式

- **滥记拖垮带宽**：Claude 跑《宝可梦 红版》，早期 Sonnet 3.7 每场战斗、每个道具、每次 NPC 对话都建文件；到约第 10,000 步已写 **413 个文件 / 225 个文件夹 / 977,930 字符**，随后连续 17 步在整理笔记（建 6 删 9），游戏零推进，仅 1 枚徽章。Fable 5 只保留 **10 个文件 / 43,406 字符**，拿到 4 枚徽章；Opus 5.5 用紧凑策略通关。
- **错误记忆级联**：月见山一条错误笔记「宝可梦中心在山洞东侧」让角色连续 3 次跳下单向台阶摔回原点，后续每个新会话都无条件信任旧笔记，任务失败。修正后的笔记（「切勿向右侧悬崖跳跃，必须返回洞内向北行进」）让 Agent 在第 1,935 步抵达华蓝市。

### 1.3 记什么：隐性规则，不记易变事实

- **易变事实**：NPC 坐标、背包剩几个药、网页当前 DOM。屏幕上看得见、随时刷新；重新看比从记忆里调旧值更便宜也更准。
- **隐性规则/策略**：某洞穴不能跳右侧台阶、某 API 并发要先拿锁、某类报错的根因是环境变量缺失。这些无法从单帧读出，只能跨会话提炼。

文章同时给了一条反直觉的警告：**别用死板 Prompt 限制强模型**。CL-Bench 上给 Opus 5 施加「只记失败经验」的严苛限制，平均奖励从 **0.828 跌到 0.594（−0.234）**；给 Sonnet 4.6 明确方向引导（先读记忆再验证假设），跑分近乎翻倍；Sonnet 5 无需提示就会高频调阅记忆。结论：强模型不该被规则锁死记录动作，系统该提供**分层容器与事后修正管道**。

### 1.4 四层金字塔

```mermaid
flowchart TB
    L4["第四层 · 开局注入上下文<br/>轻量索引，不含海量细节"] --> L3["第三层 · Wiki / 知识网络<br/>离线把笔记抽象、归纳、交叉链接"]
    L3 --> L2["第二层 · 记忆笔记<br/>会话中写下的显著观察，平铺 Markdown"]
    L2 --> L1["第一层 · 原始执行流水<br/>对话 / 工具参数 / 结果 / 环境反馈，唯一底账"]
    D["离线 Dreaming<br/>对账 / 纠错 / 拓扑修补"] -. "读写各层" .-> L3
```

**图 1**：四层金字塔与 mini 的覆盖。L1 已可重放，L2 是扁平笔记，L4 是全文注入；L3 与 Dreaming 缺，分别由 MEM3 / MEM2 补。

| 层 | 内容 | 文章要点 |
|---|---|---|
| L1 Transcripts | 无损对话、工具调用参数、执行结果、环境反馈 | 唯一 ground truth；支持关键词与全文检索 |
| L2 Memory Notes | 会话中自主打标签/写入的显著观察 | 单次任务的局域教训，平铺 Markdown |
| L3 Wiki | 离线把碎片笔记抽象、归纳、交叉链接 | 最有生产力的一层；Stainless 128 轮生长出多级目录与双向链接 |
| L4 Injected Context | 新会话启动时预加载的极轻量摘要 | 只做「元数据导航」，不放细节 |

Stainless 实测：每次去底层流水捞代码规范要吞上万 Token 且命中不稳；让 Claude 在 128 轮里持续沉淀 Markdown Wiki，跨语料问答准确率上升，平均每题少花约 **20,000 Token** 的盲目检索。

### 1.5 Dreaming：离线对账

Dreaming 是离线运行的自我对账与演化引擎，三个工程特性：

1. **对照 L1 底账推翻线上错误总结**：专用审判模型直接读原始流水，抓出「笔记说中心在东侧，流水证明向东走会坠崖」，删除并重写笔记。
2. **拓扑修补与去重**：遍历 Wiki，扫描「被引用但未创建」的文件名并补齐；把多次验证的临时教训合并为通用规范；剔除过期记录。
3. **把整理移出关键路径**：在线只捕获显著性事件，离线做校验、合并、剪枝。

### 1.6 Claude Code 的生产做法

- **只加载前 200 行或 25 KB**（先到者为准），超出部分截断不读；写入仍成功，但下次加载会丢弃并提示重写索引。
- 前 200 行是**目录索引**：告诉模型「有哪些模块知识、细节在哪个路径」，需要时再用标准文件工具按需读 topic 文件。
- 存储：`~/.claude/projects/<repo>/memory/`，同一 repo 的 worktree/子目录共用，machine-local，不跨机器同步。
- 刻意不存：能从代码推出的架构、文件路径、调试过程、CLAUDE.md 已写过的事。
- 三个工程权衡：在线捕获 vs 离线梳理；记忆漂移 vs 全量沉淀（需要访问频次与置信度衰减）；轻量索引 vs 深度知识图。

### 1.7 三条底层法则

1. **不要盲信中间记忆，永远保留原始底账**：笔记是易碎的二次加工缓存，L1 必须无损存档。
2. **顶层做目录，底层做仓库**：开局只放精炼索引，细节下沉，按需深读。
3. **给强模型目标，不要写死死板规则**：把精力放在分层存储与离线对账闭环。

---

## 2. 其他框架的工程做法

| 框架 | 分层/结构 | 写入与更新 | 检索 | 值得 mini 借的 |
|---|---|---|---|---|
| **Letta（MemGPT）** | Core（常驻上下文，带 limit/description 的类型化块：human/persona/task/project/safety）/ Recall（历史消息，可检索）/ Archival（外部冷存） | 模型用 `core_memory_append` / `core_memory_replace` 显式自编辑；块修改后系统提示词整体重编译 | Recall 向量/全文/混合；Archival 按需检索 | **sleep-time agent**：独立进程在空闲期整理记忆，不占主路径；可用更强模型；主 Agent 在睡眠模式下不直接改核心块 |
| **Mem0** | 抽取后的长期事实（语义/情景/程序性/工作记忆） | v3 改为**单遍 ADD-only**：抽取阶段只加不覆盖，时间线保留（「以前住纽约」「现在住旧金山」都留）；论文版是 ADD/UPDATE/DELETE/NOOP | **混合检索**：语义 + BM25 + 实体匹配；图记忆改为内建实体链接 | **scope 五维**（user/run/agent/app/org）；ADD-only 避免错误覆盖，但需要额外治理防膨胀 |
| **Claude Code** | MEMORY.md 索引 + topic 文件 | 模型自主写；索引超限时提示重写 | 启动只读索引；topic 用标准文件工具按需读 | **索引/仓库两层**、200 行/25 KB 硬上限、刻意不存可推导事实 |
| **Karpathy LLM Wiki** | 三层：原始资料（只读）/ LLM 维护的 Markdown Wiki（摘要、实体、交叉引用）/ 维护约定（类 CLAUDE.md） | 摄入时对照现有 Wiki 更新 10–15 个页面；lint 查孤儿、死链、过时论断、被提及未建页的概念 | 索引文件本身可读（几千 token）；几百个页面内 `rg` / grep 够用；上千页面后需要专门检索层 | **索引 + grep 的 Wiki 形态**、lint 作为 Dreaming 的确定性前置 |
| **Codex** | `AGENTS.md` 链（git 根 → cwd） | 人写为主 | 启动加载 | 32 KiB `project_doc_max_bytes` 上限；契约与记忆分开 |
| **DSH** | 无独立 memory 子系统 | 靠 MCP 第三方服务；文档只给一句使用指令 | 会话日志 + resume + compaction | 「不进内核、按组件接口生出来」的边界 |
| **WorkBuddy** | 项目 `.workbuddy/memory/MEMORY.md` + 每日日志 | 人/模型写 | 启动加载 + 知识库检索 | 项目锚点 + 每日日志的分离 |

两家记忆框架的共同点：**在线只做廉价捕获，整理放到离线；检索必须多信号或分层，不能指望一个向量库**。两家 harness 的共同点：**启动注入必须有硬上限，细节下沉到可按需读取的文件**。Anthropic 的文章把这两条合并成了「四层 + Dreaming」。Karpathy 的 LLM Wiki 补了一个规模边界：**几百个页面内索引 + grep 够用，上千页面才需要专门检索层**——这与 mini 当前 8 KiB 的量级匹配，也是把 L3 提前的现实依据。

---

## 3. mini 现状（MEM1 已落盘）

代码：`src/mini_harness/memory.py`、`src/mini_harness/tools/memory.py`、`loop/turn_loop.py` 的 `_maybe_emit_memory` / `_adopt_memory`、`events/fold.py` 的 `memory/loaded`。规格：`openspec/specs/memory/spec.md`（4 条 Requirement）。

| 文章概念 | mini 对应 | 状态 |
|---|---|---|
| L1 Transcripts | 会话事件日志 JSONL（append-only、`seq`、`fold`、`replay`） | **有，且可重放**；但模型侧没有检索入口 |
| L2 Notes | 项目/用户两份 `MEMORY.md` | **有**；扁平、无分节、无来源、无时间戳 |
| L3 Wiki | — | **缺**（MEM2 原计划只是「摘要并进 MEMORY.md」） |
| L4 Injected | 每轮 `memory/loaded` 注入完整正文（每 scope ≤ 8 KiB） | **有**；按 digest 去重、被压缩遮蔽后重发、删除退休、replay 不读文件 |
| Dreaming | — | **缺**（MEM2 未定义对账/纠错/剪枝） |
| 衰减/剪枝 | 只能靠模型手动 `replace` | **缺** |
| 写入护栏 | 先读后写 + digest CAS + 审批 + 固定 scope + 原子写 | **有，强于多数框架** |
| 检索 | `read` 读全文件（≤ 64 KiB） | **缺 `search`**；超过 8 KiB 的注入截断后没有下一步 |

三个具体的「卡点」：

1. **截断是死路**。`MEMORY.md` 超过 8 KiB 时，注入只给头部 8192 字节并加一句 `truncated …`；模型不知道还能用 `read` 取全文、也不知道能按行定位。它只会看到「记忆被截断了」，然后继续盲写。
2. **append 会堆积**。没有重复检测；同一事实重试写两次就占两份预算。写到 80% 时也没有任何提示，直到下一次 `MEMORY_FULL` 才被迫清理。
3. **工具描述不教「记什么」**。当前描述只讲参数与错误码，没讲「只记跨会话仍有用的隐性规则/决策/坑，不记临时状态与可推导事实」。这正是文章说的「输入端第一道防线」，而且用工具描述给方向、不写死系统规则，符合「给强模型目标」的结论。

---

## 4. 差距矩阵与处置

| # | 能力 | 文章/框架 | mini 现状 | 差距 | 处置 |
|---|---|---|---|---|---|
| 1 | 启动注入硬上限 | Claude Code 200 行/25 KB | 8 KiB/scope，带 marker | 量级够，缺「截断后怎么办」 | **MEM1b**：marker 指向 `search`/`read` |
| 2 | 按需检索 | L1/L3 + topic 文件 | 只有 `read` 全文件 | 缺按行定位 | **MEM1b**：`search`（子串、行号、上限） |
| 3 | 写入卫生 | Mem0 ADD-only + 冲突治理 | 无去重、无预算反馈 | 重复 append 挤占预算 | **MEM1b**：精确重复拒绝 + 80% 提示 |
| 4 | 记录指导 | 隐性规则 vs 易变事实 | 工具描述只讲参数 | 模型不知道记什么 | **MEM1b**：工具描述给方向 |
| 5 | 离线巩固/对账 | Dreaming / sleep-time | 无 | 笔记无人校验，错误会级联 | **MEM2**：审判模型 + 流水引用 + 操作集 |
| 6 | 结构化知识 | L3 Wiki / topic 文件 | 单文件扁平 | 长了只能截断 | **MEM3**：索引 + topic + 按需读 |
| 7 | 衰减/剪枝 | 访问频次/置信度衰减 | 无 | 陈旧记忆永久占位 | **MEM2** 的巩固策略 |
| 8 | 原始流水检索 | L1 关键词/全文 | 有日志、无入口 | 模型无法「回忆上次」 | **MEM4（待评估）**：`recall` 工具 |
| 9 | 向量/图检索 | Mem0/Letta | 无 | — | **不做**：8–64 KiB 子串足够，规模不匹配 |
| 10 | 多 scope | Mem0 五维 | project/user 两维 | — | **不做**：单用户本地 CLI，两维够用 |
| 11 | 每轮自动抽取 | Mem0 extraction | 无 | — | **不做**：成本/噪声高，巩固放离线 |
| 12 | 记忆块引擎 | Letta blocks | 无 | — | **不做**：MEM3 用 Markdown 分节即可，不引块引擎 |

---

## 5. 现在做：MEM1b 卫生加固【建议·待人裁】

目标：不动内核、不动注入语义，只补「记忆长大之后还能用」的四个缺口。一个 change，`mem1b-memory-hygiene`。

### S1 `search`：按行定位

`memory(action="search", scope=..., query=...)`：

- 大小写不敏感的子串匹配，逐行返回 `行号: 原文`；
- 上限 **4096 字节**（匹配条数由字节上限自然约束），超出加「结果已截断，缩小 query」；
- 空 query 在参数校验阶段拒绝；不支持正则（避免 ReDoS 与转义歧义）；
- **只读**：`mutates=False`，`read-only` 与计划模式都放行；**不替代 `read`**，不更新 `last_read`，所以不能靠它绕过先读后写。

### S2 精确重复拒绝

`append` 前把 `content` 去掉首尾空白，按「完整行/完整块」在现有正文里查重；命中返回 `MEMORY_DUPLICATE`，不写盘、不改状态。只做精确匹配（不做语义相似），避免误杀「同一事实的不同表述」。

### S3 预算反馈

- 写入成功：`已更新 …：N/8192 字节（P%）`；`P ≥ 80` 追加一行「接近上限，先用 replace 合并或删除旧条目」。
- `read` 的正文超过 8192 字节：末尾追加提示「注入只含前 8192 字节，可用 search 定位」。
- `MEMORY_FULL` 的语义不变（仍是硬拒绝），只是让模型更早看到压力。

### S4 截断 marker 可执行

`Memory budget: truncated … to 8192 bytes.` 之后补一句：`Use memory(action="search") to locate a line, or memory(action="read") to load the full file.` 这是「顶层做目录、底层做仓库」在 8 KiB 规模下的最小形态，不引入 topic 文件。

### S5 工具描述给方向

补三句：只记跨会话仍有用的隐性规则、决策与踩过的坑；一行一条；不记临时状态、能从代码/仓库直接读出的事实、密钥；更新旧事实用 `replace`，别重复 `append`。**不写死「只能记失败教训」这类限制**（文章 CL-Bench 的教训）。

### 明确不做（MEM1b）

分节模板、topic 文件、向量/图检索、自动抽取、衰减、跨用户 scope、每轮自动巩固。这些留给 MEM2/MEM3。

---

## 6. 后续规划

### 6.1 MEM2：Wiki 化与渐进披露（L3，先行）

`MEMORY.md` 超过 8 KiB 后，单文件全文注入不再够用。照 Claude Code（`MEMORY.md` 索引 + topic 按需用标准文件工具读）与 Karpathy LLM Wiki（`index.md` + markdown 页 + 文件搜索）：

- `MEMORY.md` 收缩为**索引**（**4096 字节 / 32 条**，一行一条指针：`- [标题](topics/xxx.md) — 一句话`）；
- 正文下沉到 topic 文件：项目 `<发现根>/.minihns/memory/topics/*.md`，用户 `$MINIHNS_HOME/memory/topics/*.md`；
- 每轮只注入索引 + topic 清单（名字、字节数、mtime）+ 一行 `Memory dir`，不注入正文；
- **读**：双入口——标准文件工具（`read` / `bash` 的 `rg` / `ls`）按 `Memory dir` 读，或 `memory(action="read", topic=…)` / `search` 免路径读。**读不触发围栏**（围栏只判写）；默认模式下发现根 ≠ 工作区，所以 `Memory dir` 必须注入，模型才知道去哪读；
- **写**：统一走 `memory` 工具（`append` / `replace` / `write(topic)` / `delete(topic)`），保留 CAS、审批与预算；`bash` 不作为记忆写入口（约定；ADR-0008 下边界轴不约束 bash，残余绕过记在 ADR-0047）；
- **确定性 lint**：死链、孤儿、单 topic 超预算、索引超 4 KiB、重复标题；`memory lint` 默认只读；
- **迁移**：`memory split` 先 dry-run；有 `##` 按节拆，无分节按顶层 bullet 一条一个 topic（对齐 Claude Code 一条记忆一个文件），散文整份 `general`；
- `memory/loaded` 增加 `kind: index` 与 topic 清单；topic 正文只经工具结果 / 标准文件工具进上下文，`replay` 逐点相等；
- 规模上限：Karpathy LLM Wiki 的经验是「几百个页面内 grep + 索引够用，上千个页面后需要专门检索层」；mini 到这个量级再谈向量/全文索引。

**为什么先行**：容量是硬墙（`MEMORY_FULL` 直接拒写，Dreaming 也救不了一个已经写不进去的文件）；结构是 Dreaming 的修复对象（拓扑修补需要 topic 与索引）；索引 + topic + grep 是确定性、可测的，而 Dreaming 的模型对账更难验证。反过来先做 Dreaming，等 L3 落地时它的 `MERGE` / `SPLIT` 与 lint 规则要重写。

### 6.2 MEM3：离线巩固（Dreaming，MEM2 之后）

在 MEM2 的 topic 结构上做模型对账。原 roadmap 的「读日志 → 生成摘要 → 并进 MEMORY.md」缺了文章里最关键的**对照流水纠错**。重定义为：

```mermaid
flowchart LR
    A["会话日志（L1 底账）"] --> B["巩固任务<br/>挑候选事实"]
    B --> C["审判模型<br/>逐条引用 session#seq 对账"]
    C -->|"矛盾 / 无来源"| D["丢弃或改写<br/>记录理由"]
    C -->|"通过"| E["操作集<br/>ADD / UPDATE / DELETE / MERGE / SPLIT"]
    E --> F["MEMORY.md 索引 + topic（L2/L3）<br/>CAS + 预算 + 原子写"]
    F --> G["memory/consolidated<br/>来源 + 操作，可重放"]
    G --> A
```

**图 2**：离线巩固（Dreaming）闭环。候选事实必须能引用 `session_id#seq`，审判模型对照流水后才写；操作集与理由落 `memory/consolidated`，可重放。

- **手动先行**：`memory consolidate [--since <seq|time>] [--dry-run]`，默认关闭；定时器后置到 host。
- **每条候选事实必须引用 `session_id#seq`**；引用不到、或与流水矛盾的，不写。这是 mini 相对文章的优势：L1 本来就是 append-only 的事件日志，引用可核。
- **操作集**：`ADD` / `UPDATE` / `DELETE` / `MERGE` / `SPLIT`，而不是「生成一段摘要再 append」。Mem0 v3 的 ADD-only 是为了避免错误覆盖；mini 有 CAS + git 历史 + 流水引用，可以做受控的 UPDATE/DELETE，但每次都要记理由。
- **可重放**：写 `memory/consolidated`（来源 session 列表、seq 范围、操作集、理由），重放同一批日志得到同一条记录；无新日志时 no-op。
- **剪枝**：被流水否定、或连续 N 次巩固都未被引用且无来源的条目，降级/删除并记理由；不搞「按时间无条件过期」。
- **完成判据**：手动跑一次能纠一条与流水矛盾的笔记并记理由；同一份日志重放得到同一条 `memory/consolidated`；lint 从红转绿；关掉时零副作用。

### 6.3 MEM4（待评估）：会话流水检索

给模型一个 `recall` 工具，按项目 scope 搜索历史会话日志（`sessions/*.jsonl`），返回 `session_id#seq + 片段`。这是文章 L1 的检索面，但涉及隐私（日志含用户原文与工具输出）、体积与 replay 语义，先不立项；触发条件：MEM3 落地后仍有「想不起上次怎么做的」类需求。

### 6.4 演进顺序

```mermaid
flowchart LR
    M1["MEM1 基础记忆<br/>已归档 2026-11-29"] --> M1b["MEM1b 卫生加固<br/>search / 去重 / 预算反馈"]
    M1b --> M2["MEM2 Wiki 化<br/>索引 + topic + grep"]
    M2 --> M3["MEM3 离线巩固<br/>Dreaming：对账 + 剪枝"]
    M3 --> M4["MEM4（待评估）<br/>会话流水检索"]
```

**图 3**：记忆演进三阶段。顺序是刻意的：先把 8 KiB 用干净（MEM1b），再把知识搬到可按需检索的结构里（MEM2），再用流水对账让它可信（MEM3），最后才考虑开放 L1（MEM4）。

理由：容量是硬墙，结构是 Dreaming 的修复对象；先做 L3 还能让 MEM1b 的 `search` 直接复用为 topic 检索原语。反过来先做 Dreaming，等 L3 落地时它的拓扑修补与操作集要重写。

## 7. 风险与代价

- **MEM1b 的 `search` 不是万能检索**：只做子串，不做语义；中文分词也不做。这是刻意的——8 KiB 规模下语义检索的收益不抵复杂度。
- **精确去重会漏掉改述**：同一事实换个说法仍会重复。真正的去重靠 MEM3 的 MERGE，不靠字符串匹配。
- **MEM3 的 UPDATE/DELETE 有写坏风险**：必须要求流水引用与理由，且每次操作落 `memory/consolidated`；必要时 `--dry-run` 先看操作集。
- **MEM2 改变注入语义**：从「全文」变成「索引」，模型要知道 topic 怎么读；迁移要保证旧 `MEMORY.md` 无损拆分、replay 逐点相等。
- **隐私**：记忆与日志都可能含密钥/用户原文。工具描述明确「不记密钥」；MEM4 若开放日志检索，必须先做脱敏与 scope 边界。

---

## 8. 引用

Anthropic. “The components of agent memory.” 转述于 Datawhale：《刚刚！Anthropic 首次公开 Claude 记忆架构！》，微信公众号，2026-11-10，mp.weixin.qq.com/s/qtnDtNjS6lYJCiPfPMCVWg.

Letta. “Agent Memory: How to Build Agents That Learn and Remember.” letta.com/blog/agent-memory.

Letta. “Sleep-time Compute.” letta.com/blog/sleep-time-compute.

Mem0. “Migrating to the New Memory Algorithm.” docs.mem0.ai/migration/platform-v2-to-v3.

Mem0. “AI Memory Management: 4 Layers & Production Benchmarks.” mem0.ai/library/agent-memory/ai-memory-management-for-llms-and-agents.

Claude Code 文档（经社区整理）：《记忆系统》，luoluo.help/docs/claude-code/memory；《memory 渐进式披露机制》，aicoding.csdn.net/6a6853ae662f9a54cb94fd42.html.

OpenAI. “Codex CLI — AGENTS.md / project_doc_max_bytes.”（本仓库 2026-11-29 五家调研记录，`docs/reference/memory.md` §3.1）

DeepSeek AI. “deepseek-harness.” GitHub, commit 47f943859bef60e4160492346772ded9b24f765a / master，2026-11-29 核对无独立 memory 子系统。

Karpathy, Andrej. “LLM Wiki.” 转述于《LLM Wiki：Karpathy 提出的 Agent 知识库方案为什么火了》，itinfotools.com/blog/karpathy-llm-wiki；《读：Karpathy 的 LLM Wiki——让 AI 帮你维护知识库》，lujun9972.win，2026-04-28.

PwC. “Is Grep All You Need? How Agent Harnesses Reshape Agentic Search.” arXiv, May 2026. 转述于《本地优先检索》，menuagentic.com/zh/deep-dives/retrieval-and-rag/local-first-retrieval.
