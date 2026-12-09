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

---

## 第二轮闭合复核（对照 bd0d094）

- **复核对象**：分支 `change/host-history-access`，修正提交 `91cfebb`（第一轮 GAPS 修正）+ `8b5e496`（UAT 场次手册骨架）+ `bd0d094`（第一轮产物归档）。第一轮全文如上，逐字保留；本轮仅核对第一轮 GAPS 闭合 + 新增 delta 自洽性，不重跑十项全表。
- **复核日期**：2026-12-09。
- **第二轮 verdict**：**GAPS**（B1/M2/M3/M4/M5/m4/m5/m6/m7 已闭合；残余 M1/m3 待裁、m1 未闭合、m2 partial；新增 1 条 minor 措辞观察 N1）。

### 1. 第一轮 GAPS 逐条闭合表

| 第一轮编号 | 结论 | 证据（新尖端 文件:行/节名） | 核对说明 |
|---|---|---|---|
| B1 | **closed** | `proposal.md:19–25`；`design.md:35,39,43` | 新锚 master `da0d9842537f` handle-based：服务面 `create / open(id,'write'\|'read') / stat / list / flush`，`SessionHandle.read(offset?,length?) / append / flush / close`；引用的 `src/index.ts` / `src/handle.ts` 经一手核实存在（`handle.ts:83,97,109,116`）。旧四读面 `prepare/load/inspect/readFrom` 仅出现在版本 skew / 退役声明（`proposal.md:25`、`design.md:43`），不再作当前 DSH 形状。版本 skew 已单列声明（npm `latest` 0.0.1-rc.1 / `next` 0.2.2-rc.5 / `alpha` 0.2.3-alpha.4）。 |
| M1 | **open** | `specs/host-api/spec.md:7`；`proposal.md:37`；`verification-contract.md:11,21` | spec:7 仍 SHALL 含活句柄；人裁项 4（`proposal.md:37`）未决；契约行为 1 / 判据 1（`:11,:21`）仍只验已结束会话，活会话回放无判据。待裁决策仍被写成 SHALL；建议终裁前 spec:7 活句柄条目标注「待人裁项 4 裁决」，裁决开放后补活会话判据。 |
| M2 | **closed** | `proposal.md:28`；`design.md:40` | 已一手复核：交付 JSONL 后端全读后按逻辑 offset 切片（无物理 byte seek；seek 后缀仅 SQLite `loadStoredFrom`）；全量读后过滤对 JSONL 后端改判 **aligned**；simplified 仅限无 revision token / 偏移索引。 |
| M3 | **closed** | host-api delta `:82`；scenario `:99–102`；session-resume delta `:11`；`verification-contract.md:15,25,35`；`tasks.md:12` | `WORKSPACE_MISSING` 409 已进 host-api 错误信封表枚举，配 409 scenario；判据 5、坏法 7、task 1.8 齐备。 |
| M4 | **closed** | `proposal.md:25`；`design.md:43` | 产品页「Resume, fork, search, replay 同事件流」引句已撤下、不再作锚；一手来源仅留 repo master 一手文件。 |
| M5 | **closed** | session-resume delta `:13`；scenario `:50–53`；`design.md:21`；`verification-contract.md:15,25,34`；`proposal.md:39`；`tasks.md:12`；UAT 场5② `host-history-access-uat.md:45–46` | 远程可达模式重装配以启动固定根为围栏根，日志 workspace 异根 → `400 INVALID_ARGUMENT`，MUST NOT 静默改根 / 落当前目录；loopback 按日志值恢复。规则、scenario、判据 5、坏法 6、人裁项 6、task 1.8、UAT 场5② 齐备；与基线 `host-api/spec.md:637–639`（creation 异根 400）同口径，围栏根 E 轴守住。 |
| m1 | **open** | `verification-contract.md:29–35`；`specs/host-api/spec.md:7` | 坏法 1–7 仍无「路径参数绕过」种子：坏法 6 是固定根静默改根、坏法 7 是错误码误映射；路径参数 MUST NOT（spec:7）缺对应变异种子（基线 `host-api/spec.md:299–302` 已有路径穿越 400 scenario，可补）。 |
| m2 | **partial** | `proposal.md:29,36`；`design.md:41`；session-resume delta `:9` | 硬杀排除在 Host 索引路径外、缺口留 CLI 的公开收窄仍折进 simplified 3；人裁项 3 只裁零写盘 vs provider 冷闭合，未单列 Host 硬杀收窄决策。建议补入人裁或在 simplified 代价中显式记账。 |
| m3 | **open** | `verification-contract.md:11,21`；`specs/host-api/spec.md:7` | 与 M1 同源：活会话回放判据缺，待 M1 裁决后补。 |
| m4 | **closed** | UAT 场7 `host-history-access-uat.md:53–56`；`verification-contract.md:32`；`specs/host-api/spec.md:24–27` | 壳 F14 不重连观察项落 UAT 场 7（含物理断线对照）；host 侧终止帧发出由坏法 4 + spec scenario 覆盖。 |
| m5 | **closed** | `proposal.md:29`；`design.md:41` | 未核实的「live load 拒开放轮」断言已移除；现仅述冷恢复闭合在 provider open 路径，无残留 live-rejection 对齐主张。 |
| m6 | **closed** | `proposal.md:25`；`design.md:43` | 旧 npm 引用钉版本 `0.0.1-rc.1`；退役 API 仅作 skew 声明。 |
| m7 | **closed** | `proposal.md:28`；`design.md:40` | 全量读对 JSONL 后端改判 aligned；simplified 仅限无 revision token / 偏移索引，与 M2 同闭合。 |

### 2. 新增 delta 自洽性结论

1. **错误表新码**：`WORKSPACE_MISSING` 409 在 host-api delta `:82` 登记、scenario `:99–102` 验证；与 session-resume delta `:11` 的 CLI 退出码 1 / Host 409 映射一致。409 与 `SESSION_BUSY` 共用 HTTP 状态，与基线多码共用 404 / 429 的既有模式一致，无冲突。
2. **远程固定根冲突条款**：session-resume delta `:13` + scenario `:50–53` + `design.md:21` + 行为 5 / 判据 5 + 坏法 6 + 人裁项 6 + `tasks.md:12` + UAT 场5② 内部一致；与基线 `host-api/spec.md:637–639` 同口径（远程固定根、异根 400、根不得被输入扩大）；loopback 例外与基线「loopback-only 保持每会话 workspace 行为」一致。围栏根 E 轴守住：拒绝改根、不静默落当前目录。
3. **判据 5 / 坏法 6·7 / tasks 1.8 / 人裁项 5·6 / UAT 骨架**：`proposal.md:38–39`、`verification-contract.md:15,25,34,35,45`、`tasks.md:12`、`host-history-access-uat.md` 场 5 / 场 7 互相映射，无悬空条目。
4. **与基线 main 无冲突**：错误信封表、`stream/end` reason 枚举（`history_complete` 扩展）、远程固定根、resume workspace 恢复条款均为增量 MODIFIED / ADDED，未推翻基线。
5. **新增观察（minor，不阻塞）N1**：行为 3 / 判据 3 / UAT 场 4 表述「围栏根仍是日志里的工作区」未限定 loopback；远程模式由固定根规则（判据 5）管辖。建议措辞补「loopback-only」限定，避免与 session-resume delta `:13` 远程条款读成两套口径。

### 3. 第二轮残余 open 清单（供任务方补）

- **M1 / m3（Major，待裁）**：spec:7 活句柄 SHALL 与人裁项 4 未决矛盾未解；裁决开放前收窄 spec 或补待裁标注，裁决后补活会话回放判据。
- **m1（Minor）**：坏法清单补路径参数绕过安全种子。
- **m2（Minor，partial）**：Host 硬杀开放轮收窄是否单列人裁 / 显式记账。
- **N1（Minor）**：判据 3 / 场 4「日志里的工作区」补 loopback-only 限定。
