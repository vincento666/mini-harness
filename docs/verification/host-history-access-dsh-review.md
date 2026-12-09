# host-history-access — 第一道：契约与对齐复核（第一轮）

- **复核对象**：OpenSpec change `host-history-access`，分支 `change/host-history-access`，原始 propose 提交 **`60b026f`**（`60b026f0c99039067329130077a57a577851b7b3`，2026-12-09）。本报告所有位置与 severity 均按 60b026f 原文记录；分支尖端后续修正不在本轮被复核对象内。
- **复核日期**：2026-12-09。
- **复核角色**：与提案撰写者不共享上下文的独立子代理；apply 前第一道（devops-loop §0.4 六项检查 + dsh-alignment-checklist 十项）。
- **基线**：main 工作树规格（`openspec/specs/host-api`、`openspec/specs/session-resume`）、`docs/prd-web-shell.md` OQ15/D2/A④、`docs/roadmap.md`、`docs/reference/storage-resume-and-cache.md`。
- **结论**：**GAPS** —— 1 Blocker / 5 Major / 7 Minor。GAPS 先改契约，不进 apply。

---

## 1. 六项检查（devops-loop §0.4）

| # | 检查项 | 结论 | Gap 位置（60b026f） | Severity |
|---|---|---|---|---|
| ① | 可追溯：每条目标→可观察行为→判据 | **GAPS**。目标 `verification-contract.md:7` → 行为 1–4（:11–14）→ 判据 1–4（:20–23）映射 1:1；但行为 1 / 判据 1 只覆盖「已结束会话」，而 spec delta `host-api/spec.md:7` 把活句柄也纳入 SHALL 读面；活会话回放无对应判据，且依赖未决人裁项 4。 | `verification-contract.md:7,11,20`；`specs/host-api/spec.md:7`；`proposal.md:30` | Major（见 M1） |
| ② | 可证伪：每条判据存在能失败的方式，禁同义反复 | **PASS**。判据 1 帧序列逐字段相等 + 末帧 history_complete 可失败；判据 2 sha256/mtime/last_seq 不变可失败；判据 3 续轮 seq=last+1、围栏仍拒可失败；判据 4 坏游标 400 / 未知 404 / 无 token 401 / 坏行 error 帧均可失败。无同义反复。 | — | — |
| ③ | 坏法覆盖：≥3 个「做完但不对」 | **GAPS**。现有 5 条（`verification-contract.md:27–31`）≥3；缺两类安全坏法：(a) 路径参数绕过（spec:7 MUST NOT 接受日志路径参数，无变异种子）；(b) ephemeral/snapshot 泄漏（design:13 MUST NOT 发 ephemeral 帧或 snapshot，坏法清单未列）。 | `verification-contract.md:27–31`；`design.md:13`；`specs/host-api/spec.md:7` | Minor（m1） |
| ④ | 范围：不验什么明确，不混实现细节 | **PASS**。不验什么 `:35–37` 明确（偏移索引/性能、OQ13①②、fork/snapshot/批量导出）；与 proposal 非目标 `:34–37` 一致；契约页未混入实现细节，机制描述留在 design 层（允许）。 | — | — |
| ⑤ | 可读：非实现者能读懂目标那一句 | **PASS**。`verification-contract.md:7` 一句话可懂，未绑实现名词。 | — | — |
| ⑥ | 对齐：与 DSH 同名机制指到一手赋值点 | **GAPS**。提案 DSH 对齐锚到已退役的 id-addressed 四读面 `prepare/load/inspect/readFrom`；master 一手源码中这些标识符不存在，seam 已重构为 handle-based。指不到一手赋值点，按 §0.4 ⑥ 明记失据。 | `proposal.md:18,20,21,22,23`；`design.md:37,38,39` | Blocker（B1） |

---

## 2. 十项 DSH 对齐（checklist 十项；结论只用 aligned / simplified / deferred）

一手基线：上游仓库 `deepseek-ai/deepseek-harness` master `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`；npm 旧包 `@deepseek-ai/dsh-session-persistence@0.0.1-rc.1`（版本 skew 见 B1）。

| # | 项 | DSH 一手（master da0d98425） | mini（60b026f） | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 服务面五方法：`create(header)` / `open(id,'read'|'write')` / `stat(id)` / `list()` / `flush()`；`SessionHandle.read(offset?,length?)` / `append` / `flush` / `close`；不存在按 id 寻址的 append 或 load（`session-persistence/README.zh.md:39–51`；note `2026-08-27-handle-based-session-persistence`）。 | `history/events` 只读 SSE 按游标逐条送 durable；resume 重装配登记活句柄。 | **aligned**（角色对应：只读观察 ≈ `open(id,'read')` + `handle.read(offset?,length?)`；resume ≈ `open(id,'write')` 单写者认领）。⚠️ 提案命名锚在旧四读面，须改锚 master 句柄形状（B1）。 |
| 2 | 机制 | agent-loop 发布前取句柄；后端按 id 路由事件；读句柄不持所有权。`session-data-persisted` `openWrite` 经写句柄读日志→算 `interruptedTurnClosers`→追加后才出 Session；`openRead` closer 仅在内存配平（`session-data-persisted/src/index.ts:54–93`）。 | history handler 定位日志→`read_events` 全量读→按游标过滤逐条 yield；不订阅 observer、不进 live 循环；resume 复用 `assembly.py` 与 CLI `--resume`（`design.md:23,25`）。 | **aligned**（所有权、不发布活会话、不订阅 observer）。交付 JSONL 后端整文件读入后按逻辑 offset 内存切片，与 mini 全量读后过滤同构；偏移索引 deferred。提案把「全量读」标 simplified 系于旧 `readFrom` seek 对照，纠锚后该标注需复核（见 m7、M2）。 |
| 3 | 语义 | `openWrite` 持久化合成 closer；`openRead` 内存配平；崩溃尾部由恢复侧写句柄追加 closer 修复（note「语义崩溃修复移出了持久化」）。 | 索引只收含 `session/end` 的日志；重装配不合成闭合；硬杀未闭合日志不进索引、Host 路径 404，缺口留 CLI `--resume`（`proposal.md:22`；`design.md:39`；`specs/session-resume/spec.md:9`）。 | **simplified**（无合成闭合）。代价：硬杀不可经 Host resume，缺口处理留在 CLI；触发条件：将来索引收硬杀日志须重议。 |
| 4 | 不变量 | 存储 append-only，读不改写既有记录；写句柄单写者所有权由注册表进程内强制。 | history MUST NOT append 日志、改 status/`last_seq`、注册活句柄（`design.md:13`；`specs/host-api/spec.md:7`）；读面不写日志，不变量 A 保持；围栏双轴 + 工作区边界不动。 | **aligned**。 |
| 5 | 面 | host 返回持久投影；模型不经持久化端点读历史；日志不改写。 | history 只回 durable 投影；模型不见该端点；snapshot 消息基线仍走活会话 `/events`（非目标 `proposal.md:36`）。 | **aligned**。 |
| 6 | 失败与降级 | 未知/已关闭句柄、写所有权占用、只读句柄改动作各有错误词族；corruption/未知版本拒绝。 | 未知 id 404 `SESSION_NOT_FOUND`；日志读不动 → `stream/end(error, LOG_UNREADABLE)`；坏游标 400；无 token 401；硬杀未索引 404（`design.md:12,19`；`specs/host-api/spec.md:7`；`specs/session-resume/spec.md:9`）。 | **aligned**；硬杀排除是第 3 项 simplified 的一部分。 |
| 7 | 组合与扩展 | 插件/分层组合；session-query 是独立读面包（`observeSession/readSession/readTitle(Snapshot(s))/listEvents/filterEvents/readSurface/readEvent`）。 | v1 内置端点，无插件/分层注册面。 | **deferred**（v1 不做组合扩展；触发：多实例/多作用域需要时另立 change）。 |
| 8 | 资源与约束 | 单写者所有权；有界批处理窗口；连接/队列上限由既有节奏约束。 | 读类限流与 `GET /events` 同档、不进变更类限流；SSE 连接计入既有全局/每会话上限（`design.md:24`；`specs/host-api/spec.md:7`）；偏移索引 deferred。 | **aligned**（复用既有上限）；偏移索引/组提交 **deferred**（触发：长会话/含 chunk 日志的回放性能压力）。 |
| 9 | 信任与授权 | 写所有权凭句柄类型运行时拒绝（`SessionReadOnlyError`/`SessionAlreadyOwnedError`）；读句柄不可改。 | Bearer token + Origin/`Sec-Fetch-Site` 栅栏复用既有端点；读面无审批门；路径参数 MUST NOT（`design.md:7,13`；`specs/host-api/spec.md:7`）。 | **aligned**。 |
| 10 | 回放与确定性 | 回放事实从日志取；同句柄重复读取单调不回退；读不含撕裂尾部。 | 帧序列与日志 durable 记录逐字段相等；同游标重连重放同序列（幂等，`design.md:31`）；resume 续轮 seq=last+1。 | **aligned**。 |

---

## 3. GAPS 清单（按 severity）

### Blocker

**B1 — DSH 对齐锚到已退役的 id-addressed 四读面；master 已为 handle-based，出处错位。**
- 位置：`proposal.md:18,20,21,22,23`；`design.md:37,38,39`。
- 一手核实：npm `@deepseek-ai/dsh-session-persistence@0.0.1-rc.1` 包文档确有旧四读面 `prepare(id)` / `load(id)` / `inspect(id)` / `readFrom(id,seq)`（tarball README.md:16–19，已逐字核对）；但 master `da0d98425` 源码与 README 中 `prepare/load/inspect/readFrom` 标识符已不存在，seam 按 note `2026-08-27-handle-based-session-persistence` 重构为 `create/open(read|write)/stat/list/flush` + `handle.read/append/flush/close`。
- **版本 skew 本身（单列 finding）**：npm `latest` dist-tag 仍挂旧版 `0.0.1-rc.1`（旧文档），`next` 0.2.2-rc.5、`alpha` 0.2.3-alpha.4；master 仓库 `session-persistence` package 版本 0.2.3-alpha.4。提案以 `latest` 旧包文档为锚即被 skew 带到退役 API；不得把旧 API 当作 DSH 现状。
- 改锚要求：形状对照改指 master 句柄面——history 只读观察 ≈ `open(id,'read')` + `handle.read(offset?,length?)`；resume ≈ `open(id,'write')` 认领 + 冷恢复闭合；`inspect/readFrom/prepare/load` 旧名移除或标注「旧 0.0.1-rc.1 文档面，master 已退役」。

### Major

**M1 — 活会话读面被写成 SHALL，但人裁项 4 未决；契约无活会话回放判据。**
- 位置：`specs/host-api/spec.md:7`（SHALL 含活句柄、已结束句柄、跨重启索引）；`proposal.md:30`（人裁项 4：活会话是否开读面，建议开、仅 ended 亦可）；`verification-contract.md:11,20`（行为 1/判据 1 只验重启后已结束会话）。
- 问题：规格把待裁决策固化成 SHALL；提案建议（开/不开）在人裁前不得写成定案。活会话回放若终裁开放，缺对应判据；若终裁仅 ended，spec:7 须收窄。

**M2 — 「readFrom seek 后端只读后缀」前提与交付 JSONL 后端不符。**
- 位置：`proposal.md:21`；`design.md:38`。
- 一手核实：master 交付 JSONL 后端 `readStableJsonlFile` 整文件读入后 `scanLog` 全缓冲解析、按逻辑 offset 内存切片（`session-persistence-jsonl/src/index.ts:915,939`）；seek 后缀是可选 `loadStoredFrom`（SQLite `WHERE seq >= ?`），缺该后端时回退整读+前跳（旧 README:51）。提案以旧 `readFrom` seek 语义作对照前提，需改锚；交付后端上 mini 全量读后过滤与 DSH 同构（见第 2 项）。

**M3 — 新错误码 `WORKSPACE_MISSING → 409` 未同步进基线错误信封表。**
- 位置：`specs/session-resume/spec.md:11`（`WORKSPACE_MISSING`，Host 信封 409）；基线 `openspec/specs/host-api/spec.md:311` 错误表枚举无 `WORKSPACE_MISSING`；本 change 的 host-api delta 未 MODIFIED 该 Requirement。
- 问题：HTTP 状态与 code 的固定对应表缺新码，契约侧无法核验 409 信封；须在 host-api delta 补错误表条目（或明确该码归属 session-resume 信封）。

**M4 — 产品页引句未一手核实，不应作一手来源锚点。**
- 位置：`proposal.md:18`（「Resume, fork, search, and replay all operate on the same event stream」，来源 deepseek.com/harness/en）。
- 核实：抓取 `https://deepseek.com/harness/en` 已读正文未含该句；该引用本轮未能一手证实，应撤下（不作为对齐依据），待有一手出处再补。

**M5 — 远程固定工作区根与日志 workspace 恢复冲突，无处置规则与 scenario。**
- 位置：`specs/session-resume/spec.md:9,11`（resume 从日志 `session/start` 恢复 workspace）；基线 `openspec/specs/host-api/spec.md:637–639`（远程可达时启动期固定根，creation 携带异根 `workspace` 返回 400 `INVALID_ARGUMENT`，根不得被请求参数扩大）。
- 问题：远程模式下，日志记录的 workspace 与启动固定根不同时，Host resume 拒还是放、返回什么信封，提案无规则、无 scenario；这是围栏根（不变量 E）边界问题。须补：冲突处置（建议 400 `INVALID_ARGUMENT`，与 creation 同构）+ 对应判据与坏法。

### Minor 清单（供任务方核对覆盖情况）

- **m1** 坏法清单缺「路径参数绕过安全」种子：`specs/host-api/spec.md:7` MUST NOT 接受日志路径参数，但 `verification-contract.md:27–31` 无对应坏法（对照基线 `host-api/spec.md:299–302` 已有路径穿越 400 scenario，可补变异种子）。
- **m2** 人裁清单未单列「Host 硬杀开放轮收窄」独立决策：`specs/session-resume/spec.md:9` 把硬杀排除在 Host 索引路径外、缺口留 CLI，是公开行为收窄；提案将其折进 simplified 3（`proposal.md:22,29`；`design.md:39`），建议在人裁项中单列。
- **m3** 活会话回放判据缺：与 M1 同源；`verification-contract.md:11,20` 仅已结束会话，待 M1 裁决后补判据。
- **m4** F14 壳「收到 history_complete 不重连」在 host 黑盒 seam ⑥ 无判据：`specs/host-api/spec.md:26–27` 是壳状态机行为；host 侧只能验证终止帧发出，壳不重连留 UAT/壳 seam 观察，记录为观察项。
- **m5** 「live `load` 拒绝开放轮」仅旧 0.0.1-rc.1 README 核实（`proposal.md:22`）；master 持久化 / session-data 层未找到开放轮拒绝的对照点，按 §0.4 ⑥ 应标「无对照」，不得记为已对齐。
- **m6** 旧 npm README 引用未钉版本/commit：`proposal.md:18` 只写包名；按引用纪律须带 URL + 版本（0.0.1-rc.1）/ commit。
- **m7** 「全量读后过滤」的 simplified 标注待纠锚复核：mini `read_events` 整文件读属实（`events/reader.py:56`），交付 JSONL 后端整读内存切片亦属实；改锚 master 后读路径在 JSONL 后端上应判 aligned，simplified 仅限「无偏移索引 / 无 SQLite seek 后缀」这一约束。

---

## 4. 需人裁清单（复核核对）

提案已列人裁项（`proposal.md:27–30`；`verification-contract.md:41` 指向 1–4）：

1. 契约划界：逐条 durable SSE 与「不提供原始日志下载 / 审计与 replay 留本机」的关系。
2. `stream/end` 新 reason `history_complete`（公开帧语义）。
3. 重装配零写盘 vs DSH 恢复提交闭合。
4. 活会话是否也开 `history/events`。

复核补记（提案未单列、建议补入人裁）：

- **H1**（对应 M5）：远程固定根与日志 workspace 冲突时的拒/放规则与信封。
- **H2**（对应 m2）：Host 路径排除硬杀未闭合日志、缺口留 CLI 的收窄是否作为独立公开决策记账。

纪律核对：提案 `proposal.md:23` 已标 simplified/deferred「待人裁后记账」，未把建议写成已定案；simplified 代价与 deferred 触发条件在 `proposal.md:21,22,37` 与 `design.md:41` 已写。复核不自行定案任何 simplified/deferred。

---

## 5. 引用列表

### DSH 一手（上游仓库 + npm 包）

- 上游仓库：`https://github.com/deepseek-ai/deepseek-harness`，master commit `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`
  - `.agents/notes/implemented/architecture/2026-08-27-handle-based-session-persistence.zh.md`（handle-based 重构决策、所有权模型、崩溃修复移出持久化）
  - `packages/session/session-persistence/README.zh.md:39–55`（五服务方法 + `SessionHandle.read/append/flush/close`；无 id-addressed append/load）
  - `packages/session/session-data-persisted/src/index.ts:54–93`（`openWrite` 追加 `interruptedTurnClosers`；`openRead` closer 仅内存）
  - `packages/session-query/session-query/src/index.ts:159,203,239,270,288,299,329,374`（`observeSession/readSession/readTitle(Snapshot(s))/listEvents/filterEvents/readSurface/readEvent`）
  - `packages/session/session-persistence-jsonl/src/index.ts:906–939`（`readStableJsonlFile` 整读 + `scanLog` 内存切片）
- npm 旧包：`https://www.npmjs.com/package/@deepseek-ai/dsh-session-persistence/v/0.0.1-rc.1`，README.md:16–19,51（旧四读面 `prepare/load/inspect/readFrom`；`readStoredFrom` 可选 seek 后缀，SQLite 实现、JSONL 回退整读前跳）
- npm dist-tags（2026-12-09 核对 registry）：`latest` 0.0.1-rc.1，`next` 0.2.2-rc.5，`alpha` 0.2.3-alpha.4；master `session-persistence/package.json` version 0.2.3-alpha.4
- 产品页：`https://deepseek.com/harness/en`——引句「Resume, fork, search, and replay all operate on the same event stream」未在已抓正文中出现，未核实（M4，撤锚）

### mini 一手（main 工作树）

- `src/mini_harness/session/host.py:143–170`（`_scan_session_index` 只索引 `session/start` + `session/end` 日志）；`:654–665`（`resume_session` 只查 `state.sessions`，None → `SESSION_NOT_FOUND`）
- `src/mini_harness/cli/host.py:650–655`（resume 路由委托 `resume_session`）；`:718–720`（`/events` 只查活句柄）；`:770,805,814,846`（既有 reason：`error`/`slow_consumer`/`session_ended`）
- `src/mini_harness/events/reader.py:51–59`（`read_events` 整文件 `read_text().splitlines()`，无 seek 后缀）
- `src/mini_harness/session/assembly.py:161–197,323,433`（resume 先例：workspace 从日志、`EventLog.open` 续写）
- `openspec/specs/host-api/spec.md:311`（错误信封表，无 `WORKSPACE_MISSING`）；`:551–579`（`stream/end` reason 枚举）；`:581–588`（原始日志下载禁止）；`:637–639`（远程固定工作区根）
- `openspec/specs/session-resume/spec.md:17,19`（基线 resume 装配 / workspace 恢复条款）
- `docs/reference/storage-resume-and-cache.md:22`（完全重启后 Host resume 仍需重装配 index 条目）
- `docs/prd-web-shell.md` OQ15/D2/A④（:339,:506,:591,:614,:647,:717）；`docs/roadmap.md:276–277`
