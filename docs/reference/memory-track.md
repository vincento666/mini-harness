# MEM 轨：记忆（MEM1 → MEM4）——机制与取舍

**定位**：MEM 轨的轨道级复盘，不是规格。对外行为以 `openspec/specs/memory/spec.md` 为准，实现落点见 `docs/reference/memory.md`，进度读数见 `docs/CURRENT.md`。

**一句话**：记忆分两层——`MEMORY.md` 承载跨会话事实（两个固定 scope、薄工具、冻结注入、索引模式按需读 topic）；`recall` 承载会话流水检索（默认关闭、只在本项目内、先脱敏）。

**图索引**：图 1 轨道顺序与依赖（§1）· 图 2 注入与重放（§2.2）· 图 3 写入与巩固（§2.3）· 图 4 召回的扫描与脱敏（§2.4）。四张图用 Mermaid 写在正文。

---

## 1. 轨道与顺序

```mermaid
flowchart LR
    M1["MEM1<br/>基础记忆"] --> M1b["MEM1b<br/>卫生加固"]
    M1b --> M2["MEM2<br/>索引 / topic"]
    M2 --> M2t["MEM2t<br/>薄工具"]
    M2t --> M3["MEM3<br/>离线巩固"]
    M3 --> M2b["MEM2b<br/>索引最小恢复"]
    M2b --> M4["MEM4<br/>流水召回"]
```

**图 1**：实际落地顺序；MEM2t 把 MEM2 的索引 / lint / split / CAS 薄化，MEM2b 只把「索引 + topic 按需读」接回来；MEM4 不依赖记忆索引，项目锚在自己的 change 里补。

| 顺序 | change | 归档 | 解决的问题 |
|---|---|---|---|
| MEM1 | `mem1-basic-memory` | 2026-11-29 | 跨会话有没有记忆 |
| MEM1b | `mem1b-memory-hygiene` | 2026-11-30 | 8 KiB 内干不干净 |
| MEM2 | `mem2-memory-wiki` | 2026-11-30 | 单文件装不下 |
| MEM2t | `memory-thin-tool` | 2026-12-01 | 索引 / lint / split / CAS 太重 |
| MEM3 | `mem3-memory-consolidation` | 2026-12-04 | 笔记可不可信 |
| MEM2b | `mem2b-memory-index` | 2026-12-06 | 装不下（最小恢复） |
| MEM4 | `mem4-transcript-recall` | 2026-12-07 | 想不想得起上次 |

MEM3 排在 MEM2b 之前，是因为它按薄工具（flat）落地，不依赖索引；MEM2b 只是把「装不下」的出口以最小形状恢复。

---

## 2. 机制

### 2.1 两层与两个 scope

| 层 | 载体 | 职责 |
|---|---|---|
| 事实层 | `MEMORY.md` | 跨会话保留的稳定事实；两个固定 scope，写入只经 `memory` 工具 |
| 流水层 | 会话 JSONL | 唯一真源；`recall` 只读它，不回写、不新增事件 |

| scope | 文件 | 预算 |
|---|---|---|
| project | `<发现根>/MEMORY.md`（默认模式发现根 = 启动目录；显式 `--workspace` 时就是该目录） | 2200 字符 |
| user | `$MINIHNS_HOME/MEMORY.md`（默认 `~/.mini-harness/MEMORY.md`） | 1375 字符 |

- 默认是 **flat 模式**；`MEMORY.md` 首行 `<!-- mini-memory-index v1 -->`（允许 BOM / CRLF）时进入**索引模式**：只注入索引与一行 `Memory dir: <绝对路径>`，topic 正文用标准文件工具按需读，单 topic 上限 16 KiB。
- 记忆是**事实**，工作区契约（`AGENTS.md` 等）是**指令**（人写只读），两者不混。

### 2.2 注入与重放

```mermaid
flowchart TB
    S["会话开始 / 每轮装配前"] --> L["读 project / user MEMORY.md"]
    L --> E{"文件存在？"}
    E -- 否 --> K["该 scope 本会话缺席"]
    E -- 是 --> F{"已有可见 memory/loaded 且未被遮蔽？"}
    F -- 是 --> N["不重发（冻结快照）"]
    F -- 否 --> W["追加 memory/loaded<br/>scope / path / digest / bytes / truncated / content"]
    W --> C["fold 还原成 user 消息 → 模型上下文"]
    W --> R["replay 只用日志里的 content"]
    B["压缩遮蔽覆盖该记录"] --> L
```

**图 2**：注入在每轮装配前由步循环触发，不是工具侧行为；会话中途文件变化、删除、新建都不重发，只有压缩遮蔽后重读当前文件补发一次。`replay` 不读当前文件。

- `memory/loaded` 每个 scope 各一条；`--resume` 时已有可见记录不重复注入，旧日志的 `removed: true` 视为未注入。
- 渲染转义 `</system-reminder>`；flat 不写绝对路径，索引模式追加 `kind: "index"` 与 `dir`。
- 超预算加载 `truncated: true`，正文按字符截断并给出可执行提示（flat 指向 `consolidate` / `remove`，索引模式指向 `delete_topic` / 收缩索引）。

### 2.3 写入与巩固

```mermaid
flowchart LR
    T["memory 动作"] --> G{"档位 / 审批 / 计划"}
    G -- 拒绝 --> D["DENIED_BY_FENCE<br/>approval/request<br/>DENIED_BY_PLAN"]
    G -- 通过 --> V["唯一子串校验 + 预算"]
    V --> F["flat：add / replace / remove"]
    V --> I["索引：memory_write_topic / delete_topic"]
    V --> C["consolidate：证据在当前会话日志唯一命中"]
    C --> A["审计写入<br/>$MINIHNS_HOME/consolidations/&lt;session_id&gt;.jsonl"]
```

**图 3**：五个 `memory` 动作与独立的 `memory_write_topic` 都不要求先读、都不做 digest CAS；`replace` / `remove` 用唯一子串保证目标不存在或不再唯一时安全失败。巩固的审计在会话日志之外，不参与注入与 `replay`。

| 模式 | 动作 | 行为 | 失败结果 |
|---|---|---|---|
| flat | `add` | 追加一条；完整行/块完全相同则拒绝 | `MEMORY_DUPLICATE` |
| flat | `replace` | 唯一子串替换，`new_string` 可为空 | 0 次 `EDIT_TARGET_NOT_FOUND`；多次 `EDIT_TARGET_AMBIGUOUS` |
| flat | `remove` | 删除唯一子串；整行删除连同行尾换行 | 同上 |
| flat | `consolidate` | 1–32 项原子批量；每项带 `evidence` 与 `reason` | `MEMORY_CONSOLIDATION_REJECTED`；超预算 `MEMORY_FULL` |
| index | `memory_write_topic` | 五字段全必填；原子写 topic，再 upsert 索引行；同 slug 原位替换、多行合并 | 第二笔失败 `TOOL_IO_FAILED` 且说明 topic 已写入 |
| index | `delete_topic` | 先删索引行，再删 topic 文件；文件已缺也算成功 | 第二笔失败 `TOOL_IO_FAILED` 且说明索引已更新 |

- 模式互斥：flat 调索引动作、索引模式调 flat 动作都返回 `MEMORY_INDEX_MODE`；`consolidate` 只支持 flat（topic 级巩固 deferred）。
- `consolidate` 的证据只认当前会话日志里 `user/message` 与 `tool/result` 的正文，去掉首尾空白后 ≥12 码点且**恰好出现一次**；`model/response` 不计入，防止模型先自述再引用。
- 索引模式的两笔写入不是事务：中间失败会留下孤儿 topic 或索引漂移，结果文案说清哪一侧已完成。

### 2.4 召回

```mermaid
flowchart TB
    Q["recall(query, limit=5)"] --> S["session_dir/*.jsonl<br/>mtime 倒序，最多 200 份"]
    S --> C{"当前会话？"}
    C -- 是 --> X["跳过"]
    C -- 否 --> P{"session/start.project_root<br/>与当前会话相同？"}
    P -- 无锚 / 其它项目 --> Y["跳过"]
    P -- 是 --> R["逐条记录：整条正文先脱敏"]
    R --> M["字面匹配<br/>大小写不敏感、空白弹性"]
    M --> N["取 200 码点片段<br/>边界标记残片去掉"]
    N --> O["作为普通 tool/result 进当前日志"]
```

**图 4**：脱敏在取窗口之前对整条正文做，避免密钥被窗口切半后漏遮；因此只出现在密钥里的查询词不会命中。项目锚取发现根，不取会话 `workspace`。

- 默认关闭：`[memory] recall = false`；关闭时工具**不进工具表**，白名单 / preset 引用它得到 `UNKNOWN_TOOL_NAME`。
- 查询：去首尾空白后 1–200 码点、≤20 个空白分隔片段、不含 NUL；`limit` 上限 20。
- 可搜 `user/message` / `tool/result` / `model/response` 的 `payload.content`；最多按 mtime 倒序扫 200 份，`ts` 倒序返回。
- 六类脱敏：PEM 私钥块、`api_key|secret|token|password|passwd` 键值对、`Bearer`、`sk-`、`AKIA`、`gh[pousr]_`，统一替换为 `[REDACTED]`；片段 ≤200 码点，完整落在窗口内的标记保留，跨边界的残片整体去掉。
- 结果形如 `session_id#seq [type] ts — 片段`；`replay` 不变。

### 2.5 代码落点

| 关注点 | 落点 |
|---|---|
| store 与渲染 | `src/mini_harness/memory.py` |
| 注入与状态 | `loop/turn_loop.py`：`_maybe_emit_memory`、`_adopt_memory`、`MemoryState` |
| 折叠 | `events/fold.py` 的 `memory/loaded` 分支；`events/vocabulary.py` |
| 工具 | `tools/memory.py`；`config/assembly.py` 注册；`tools/dispatch.py` 的按调用 `mutates` |
| 召回 | `src/mini_harness/recall.py`（扫描 / 过滤 / 脱敏 / 片段）；`tools/recall.py`；`[memory] recall` |
| 构造点 | `turn_loop.run_session`、`cli/main.py`、`session/host.py`、`tools/subagent.py` |

---

## 3. 决策与依据

| 决策 | 理由 | 记录 |
|---|---|---|
| 薄工具优先，写入不要 CAS | 先做最小可用面；没有只读动作时强制先读会回到 MEM1 的复杂度，单进程 CLI 没有并发写者 | ADR-0048 |
| 索引按需读，不全量注入 | 单文件装不下时给出口，同时让 flat 路径逐字节不变 | ADR-0053 |
| 巩固审计在会话日志之外 | 审计给人复核，不是第二真源；A 不变量与 `replay` 不被改写 | ADR-0052 |
| 召回默认关闭、线性扫描、项目锚取发现根 | 对齐 DSH 的默认关闭与「无调用方授权」；`workspace` 在默认模式下是每会话目录，会让跨会话检索静默失效 | ADR-0054 |
| 脱敏在取片段之前 | 先整条正文脱敏再开窗口，避免密钥被窗口切半；代价是密钥内的查询词召不回来 | ADR-0054 |

---

## 4. 边界与已知缺口

| 限制 | 现状 | 触发条件 / 处置 |
|---|---|---|
| 纯 `run` 会话的初始 prompt 不可召回 | 它只在 `session/start.prompt`，不产生 `user/message`（MEM4 UAT F1） | 需要时另立 change 决定是否补投影 |
| 召回是线性扫描、最多 200 份 | 没有索引、相关性排序、分页 | 会话目录超过 200 份、或真实召回质量不足时加索引 / 分页 |
| 没有投影过滤 | 不区分 `current` / `shadowed` / `log-only` | 需要按上下文状态过滤时另立 change |
| topic 级巩固未做 | `consolidate` 只支持 flat | 索引模式真实使用后出现纠错需求时再议 |
| 记忆写入无 CAS / lint | 文件工具与 `bash` 可直改，漂移只在下一次注入可见（ADR-0048） | 出现真实漂移事故时再议 |
| 模式可由文件工具切换 | flat 下模型可用 `replace` 自行写入 marker 进入索引模式（MEM2b UAT F1） | 接受为已知行为，非互斥失效 |
| 无向量 / 语义检索、无跨用户记忆、无自动抽取 | 明确不做 | 不在 MEM 轨范围 |

---

## 5. 证据索引

- **主规格**：`openspec/specs/memory/spec.md`；`config-layering` 的 `[memory]` 与 `cli` 的启动参数增量。
- **ADR**：`0048`（薄工具、无 CAS，已被 0053 部分取代）、`0052`（巩固审计在会话日志之外）、`0053`（索引与 topic 按需读）、`0054`（流水召回用线性扫描）。
- **归档 change**：`2026-11-29-mem1-basic-memory`、`2026-11-30-mem1b-memory-hygiene`、`2026-11-30-mem2-memory-wiki`、`2026-12-01-memory-thin-tool`、`2026-12-04-mem3-memory-consolidation`、`2026-12-06-mem2b-memory-index`、`2026-12-06-mem4-transcript-recall`（均在 `openspec/changes/archive/`）。
- **验收记录**：`docs/verification/` 下各 change 的 `-dsh-review` / `-real-endpoint` / `-uat` / `-mutation`。
- **横向分析**：`docs/analysis-memory-architecture-2026-11-30.md`（对照 Anthropic 四层、Karpathy LLM Wiki、Letta / Mem0）。

---

## 6. 复盘

- **先薄后厚**：MEM2 的完整 Wiki 化在真实使用前就过重；收缩成薄工具后，只按实际缺口恢复索引。
- **默认关闭的新入口**：`recall` 关闭时工具根本不存在，比运行期拒绝更干净，也不给模型一个用不上的常驻工具面。
- **证据校验防自证**：`consolidate` 排除 `model/response` 作为证据来源，防止「先自述、再引用自己」。
- **锚点选择决定机制生死**：跨会话能力必须锚「发现根」这类稳定标识，锚每会话目录会静默失效且难察觉。
- **UAT findings 就是规格缺口**：MEM4 的 F2（跨边界标记残片）直接改的是 spec 措辞；F1（`run` 初始 prompt）选择不改召回面、只记限制。
