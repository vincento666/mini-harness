# schedule-adapter-cas：design（提纲 + 分叉选项）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开（§8 D-1…D-7）。基线 `origin/main@6917a46f`；分支 `change/schedule-adapter-cas`。
> **状态更新（2027-01-02）**：D-1…D-7 已由用户裁定**全按推荐**（12:24），本 design 的推荐项即落地口径；实现已进 apply 期（tasks §1–§4），**§5 收尾四项留给下一条任务**。分支已 rebase 到 `origin/main@b19e0e25`。

## 1. 目标与非目标

**目标**：让适配进程对 item 写提供真正的乐观并发控制——客户端声明 `expectedVersion` 时，服务端只在目标 item 的当前 `version` 仍等于该值时落盘，否则回结构化冲突；不声明时保持现状 LWW。

**非目标**：创建态 CAS；projects / stages / workspace / timer 的版本化；跨条目事务；版本历史查询端点；恢复 ADR-0083 已取消的 G3 执行前预检；改 mini 内核。

## 2. F8 根因定位：`expectedVersion` 在哪一环被忽略

| # | 环节 | 位置（基线 `6917a46f`） | 实测行为 |
| --- | --- | --- | --- |
| 1 | 客户端产生 | mini 工具 `schedule_update_item` / `schedule_delete_item`：`src/mini_harness/tools/schedule_tools.py:117`（UpdateItemArgs）、`:98`（DeleteItemArgs）、`:162`（DELETE 拼查询参数）；壳侧检查器按 08 契约 SHELL-2 带 `expectedVersion`（`shell/e2e/schedule-fusion.spec.ts:96`） | 字段**已存在**，正整数（`ge=1`） |
| 2 | 传输 | 宿主 `cli/host.py` 的 `/schedule/*` 同源代理、`cli/web.py` 剥 `/api` 前缀 | 只透传，不解析 body |
| 3 | **丢弃点** | 适配进程写路由 `sidecar/schedule-adapter/src/adapter.ts:190`：`const { expectedVersion: _ignored, inbox, ...patch } = payload;`（POST 同形 `:171`）；DELETE 路由 `:215` 的签名只有 `(id)`，且 `:375` 的 path 解析直接 `split("?")[0]`，**查询参数根本没被读** | PUT/POST 显式剥离；DELETE 连读都没读 |
| 4 | core | `vendor/core/src/application/schedule-service.ts` 的 `putItem` 无任何版本断言；core 里唯一的版本冲突断言在 proposal apply 路径 `:228-231`（`version conflict for … expected … found …`），而 proposals 端点**不在契约面** | core 层无 CAS |
| 5 | 二道保险（不可靠） | `vendor/core/src/domain/item.ts:106` 的 `itemBaseSchema` 是 `z.object` 且**无 `.strict()`** → 未知字段静默丢弃；变异测试把「`expectedVersion` 透传给 core」记为**等价变异 M13**（`openspec/changes/schedule-adapter-process/tasks.md:65`、`:71`） | 即使不剥离，也会被 core 静默吞掉 |

**结论（根因一句话）**：`expectedVersion` 一路无损到达适配进程，**在 `adapter.ts:190`（PUT）/ `:171`（POST）/ `:215`（DELETE 不解析查询串）这一层被丢弃**；丢弃是**契约设计**（11 契约 §2/§3、ADR-0082 P5、规格 Requirement「人类并发编辑按 LWW」三处都写明「即忽略，CAS 归未来迭代」），不是传输或序列化 bug。

**这条链上的三个附带事实**（写方案时必须带上）：

- core **已经有** `version` 字段与每次写 +1 的语义（`schedule-service.ts:69` 的 `createItem`、`:379`/`:765` 的更新分支），CAS 不需要新造版本号来源。
- core **已经有** per-root 串行队列（`schedule-service.ts:846-859` 的 `serialize` / `commitWrite`），「比较 + 写入」若落在队列内即原子。
- core 的 proposal apply 路径**已有一份同款冲突文案**（`version conflict for {id}: expected {x}, found {y}`），可作为错误文案的既有口径参照。

## 3. CAS 语义（推荐口径）

### 3.1 比较什么

- 比较对象：**目标 item 当前 `version`**（core 既有字段，正整数，每次已提交写 +1）。
- PUT：`expectedVersion`（body，可选，正整数）与当前 `item.version` **严格相等**才写。
- DELETE：`expectedVersion`（查询参数，可选，正整数）同上。
- POST（创建）：`expectedVersion` **不适用**（08 契约同口径），带了就 400 `SCHEDULE_INVALID_INPUT`（推荐，避免静默忽略让人误以为有保护）。

### 3.2 冲突时返回什么

| 字段 | 值 |
| --- | --- |
| HTTP | **409** |
| `errorDetail.code` | `SCHEDULE_VERSION_CONFLICT`（08 契约 §3 早有的码，本 change 是**实现**它而不是新造码） |
| `errorDetail.detail` | `version conflict for {id}: expected {expectedVersion}, found {actualVersion}`（沿用 core proposal 路径的文案口径） |
| `errorDetail.retryable` | `false` |
| `errorDetail.field` | `expectedVersion` |
| `errorDetail.details` | `{expectedVersion, actualVersion}`（08 契约 §3 已写死这个形状） |
| `errorDetail.epoch` / `revision` | 当前 epoch / **未推进**的 revision |
| `error.error` | 旧形状的错误串（11 契约 §2.1 要求双形状信封） |

**不落盘、不写 audit、不推进 revision、不发 SSE `schedule/changed`**（与 11 契约 §2.1「校验失败 / 409 / 无写入不推进」一致）。

### 3.3 省略与非法

- **省略 `expectedVersion`** → 保持现状 LWW，逐点等价，零回归（旧 UI 不变，08 契约同口径）。
- **非法值**（非正整数 / 非整数 / 字符串）→ 400 `SCHEDULE_INVALID_INPUT`，`field="expectedVersion"`，零写入、不推进 revision。

### 3.4 连带语义（需人审，见 D-6 / D-7）

- **确认卡路径**：ADR-0083 §3.4 以「workbench 返回码」为冲突权威，CAS 落地后 `SCHEDULE_VERSION_CONFLICT` 自然落入「冲突码」集合 → 按 §3.4「同一 intent 内（同目标 + 同操作类型）调整并重试覆盖」处理。**G3 式执行前预检不恢复**。
- **审批简报文案**：mini 写工具的审批简报现在写着「适配层忽略 `expectedVersion`，不能假定 CAS」（`openspec/changes/schedule-integrations-config/tasks.md:34` 记录了这句），CAS 落地后这句**变成错的**，必须改（契约面文案 → 人审）。
- **undo / redo**：服务端权威逆写**不带** `expectedVersion`，语义不变（撤销以服务端记录为准）；CAS 不改变 undo 栈与级联非原子（11 §6 边界 3）。

## 4. 落点选择与取舍

| | **方案 A：适配层前置校验** | **方案 B：CAS 下沉 core 副本（新补丁 P8）** | **方案 C：B + 适配层薄壳**（推荐） |
| --- | --- | --- | --- |
| 机制 | 适配进程读 item → 比版本 → 不匹配则抛 409；匹配则调 `commitWrite` | core 的 `putItem` / `deleteItem` 接受可选 `expectedVersion`，**比较与写在同一 per-root 串行队列内**完成 | core 做原子比较 + 写（新增 op，如 `put_item_with_version`）；适配层只做契约包装（解析、映射 409、保证不推进 revision） |
| 原子性 | **不原子**：比较在队列外，两个并发请求可都通过比较（TOCTOU） | 原子（队列内） | 原子 |
| 副本改动 | 无（`vendor/core/**` 不动，漂移对账零变化） | 有（`schedule-service.ts` + `SOURCE.md` 登记 P8 + `check-vendored-core-drift.py` 复核） | 同 B |
| 覆盖面 | PUT；DELETE 需在适配层先读后删（多一次读、且删除与比较仍分离） | PUT + DELETE + 未来任何带版本语义的写 | 同 B |
| 契约面改动 | 11 契约 §2/§3/§6 + 08 契约加法 | 同 A | 同 A |
| 额外风险 | 并发覆盖仍可能发生（只是概率降低）；人类在壳上编辑仍可能被覆盖 | 副本补丁扩大 → 漂移对账与源仓同步节奏的维护成本上升；ADR-0082 §4 补丁清单需增 P8 | 同 B；另加一层「core 抛什么、适配层映射什么」的映射表要写准 |
| 成本 | 小（约 30–60 行适配层改动） | 中（core 补丁 + 副本登记 + core 测试 + 适配层） | 中（同 B，适配层多一层映射） |

**推荐：方案 C（实质是 B + 薄适配层）**。

理由：

1. **只有把比较放进 core 的串行队列才是真 CAS**。core 已有 per-root 队列（`schedule-service.ts:846-859`），方案 A 的比较在队列外——两个并发 PUT 可以同时读到 version=1、同时通过比较，然后依次写，后写覆盖先写；这恰恰是 F8 想消灭的行为，只是概率下降而非消除。
2. **core 侧已有全部现成件**：既有 `version` 字段与 +1 语义、既有串行队列、既有同款冲突文案与 proposal baseVersion 断言（`:228-231`）。CAS 是把既有机制接到 item 写路径上，不是新机制。
3. **副本可改是已裁形态**（ADR-0082 A-1「Node 适配进程 + workbench core 的可改副本」），P8 是该机制下的第 8 个补丁，走既有登记与漂移对账通道，不新增形态风险。
4. **适配层仍是唯一契约面**：CAS 的对外形状（409 / 码 / `details` / 不推进 revision）全部在适配层收口，core 只提供「原子比较 + 写」的机制，不泄漏 HTTP 语义。
5. **代价可控**：副本改动 = 1 个 core 文件 + `SOURCE.md` 一行登记 + core 测试一例；漂移检查脚本已支持「已声明补丁」判定（`check-vendored-core-drift.py` 退出码 0/1/2）。

**退路**：若人审不接受动 core 副本（见 D-2），则走方案 A，并**在契约里如实写明「比较非原子、只在适配进程单写者假设下有效」**（11 契约 §2.1 的 SSE 单写者假设成立时，方案 A 足以覆盖「所有写都经适配进程」的场景；覆盖不了绕过适配进程直写同一数据根的写入者）。

## 5. 对既有契约与 ADR 的改动清单（全部需人审）

| # | 文件 | 位置 | 现状 | 改法 | 是否人审 |
| --- | --- | --- | --- | --- | --- |
| C1 | `docs/agent-team/11-schedule-adapter-contract-2026-12-30.md` | §2 表 `PUT /schedule/items/{id}` 行 | 「收到 `expectedVersion` **即忽略**（LWW），仍回 200」 | 改为「带 `expectedVersion` 时按 CAS 判定；不匹配回 409 `SCHEDULE_VERSION_CONFLICT`；省略时保持 LWW」 | **是**（契约面） |
| C2 | 同上 | §2 表 `DELETE /schedule/items/{id}` 行 | 仅「透传 / 204」 | 增补「可选查询参数 `expectedVersion`；不匹配回 409，零写入」 | **是** |
| C3 | 同上 | §2 表 `POST /schedule/items` 行 | 「`expectedVersion` 不适用」 | 补一句「带了就 400（不静默忽略）」——**待 D-3 定** | **是** |
| C4 | 同上 | §3 缺口表「`expectedVersion` 409 / CAS」行 | 分类「**未来迭代**」 | 改为「本 change 实现」并注明落点与判据 | **是** |
| C5 | 同上 | §6 边界 1「人类并发编辑 = LWW」 | 「CAS 归未来迭代」 | 改为「客户端省略 `expectedVersion` 时仍是 LWW；声明时由服务端 CAS 拒绝；并与 ADR-0083 §3.4 的冲突码集合对齐」 | **是** |
| C6 | 同上 | §2.1 epoch/revision 段 | 「校验失败 / 409 / 无写入不推进」 | 无需改（既有规则已覆盖 409），但要**显式点名** CAS 409 属该类 | 否（补记） |
| C7 | `docs/agent-team/08-schedule-fusion-contract.md` | §2「AI 写路由响应」段与 §3 错误表 | 已定义 409 `SCHEDULE_VERSION_CONFLICT` 与 `details={expectedVersion,actualVersion}` | 加「适配层已实现」口径与日期；`SCHEDULE_INVALID_ARGUMENT` vs 适配层 `SCHEDULE_INVALID_INPUT` 的既有词不一致**不在本 change 范围**，另记 | **是** |
| C8 | `docs/adr/0082-schedule-adapter-node-process-with-vendored-core.md` | §4 补丁表 P5 行 | 「`PUT` 收到 `expectedVersion` 即忽略（LWW）仍回 200；CAS / 409 `SCHEDULE_VERSION_CONFLICT` 归未来迭代」 | 改为「P5 保留 + 新增 P8（CAS）」；§4 补丁清单登记 P8 | **是**（副本改动 + ADR 改动） |
| C9 | `docs/adr/0083-confirm-card-consumes-approval-gate.md` | §3.4 冲突判定、§8 风险行（「G3 取消…因为适配层忽略 `expectedVersion`」） | 冲突以 workbench 返回码为权威；风险行写「人类并发编辑被 agent 的写静默覆盖时 mini 不再拦截」 | 把 `SCHEDULE_VERSION_CONFLICT` 明确为冲突码；风险行改为「有声明 `expectedVersion` 的写会被服务端拒绝；未声明的仍是 LWW」 | **是**（触及 ADR 已裁结论的读法） |
| C10 | `src/mini_harness/tools/schedule_tools.py` | 审批简报文案 | 「适配层忽略 `expectedVersion`，不能假定 CAS」 | 改为「带 `expectedVersion` 时服务端做 CAS 判定，冲突回 409 `SCHEDULE_VERSION_CONFLICT`」 | **是**（契约面文案，用户明确要审批内容对齐状态/schema/上下文） |
| C11 | `openspec/changes/schedule-adapter-process/specs/schedule-adapter-process/spec.md` | Requirement「人类并发编辑按 LWW」 | 钉死「SHALL 忽略…CAS MUST NOT 在本轮实现」 | 归档时被本 change 的 delta 取代（`MODIFIED`） | 否（归档同步时） |

## 6. 需要新立 ADR 吗

**推荐：不新立 ADR，扩 ADR-0082 的补丁清单（P8）**。

理由：ADR-0082 已经立了「双运行时 + 副本可改 + 补丁逐条登记 + 漂移对账」这套形制（§4 补丁 P1–P7、§5 门禁分裂），CAS 是该形制下的第 8 个补丁，不引入新的形态判断（不新增运行时、不新增依赖、不改门禁分裂结论），因而 09 §7 的「vendored / 双栈须立 ADR」兜底条款已被 ADR-0082 覆盖。

**但这条要人裁**（D-4）：若人审认为「CAS 改变了副本的语义边界（从纯转发变为主动拒绝写入）」值得独立论证，则新立 `ADR-0084` 专写 CAS 语义与 08 契约的对应关系，ADR-0082 只留 P8 指针。两种做法都能过 ADR-0080 的门禁，差别只在文档位置。

## 7. 测试与验收计划

### 7.1 seam 与落点

| 层 | 落点 | 判据 |
| --- | --- | --- |
| core 副本（若走 D-2 = B） | `vendor/tests/core/`（新增一例 CAS 冲突用例） | 并发两个 `put_item_with_version`，第二个冲突；`version` 只 +1；audit 不增 |
| 适配进程契约测试 | `sidecar/schedule-adapter/tests/adapter.test.ts` | A1–A5（见 proposal） |
| 适配层门禁 | `sidecar/schedule-adapter/scripts/gate.sh` | `tsc --noEmit` 退出码 0；vitest 全绿 |
| 副本对账 | `python3 scripts/check-vendored-core-drift.py` | 退出码 0（登记文件判 PATCHED，其余 OK） |
| mini 工具侧 | `tests/test_schedule_tools.py` | A7：409 → `TOOL_IO_FAILED` + 原码 + `details` 透传；审批简报不再声称「不能假定 CAS」 |
| Python 四道门 | pytest / ruff / mypy / coverage | 全绿（沿用既有门禁） |
| 规格 | `npx -y @fission-ai/openspec@2.4.1 validate schedule-adapter-cas --strict` | 退出码 0 |

### 7.2 收尾四项（仓库固定口径，见 `openspec/config.yaml`）

1. **真实端点验收**：起真进程 `node dist/src/main.js`（随机端口 + 临时数据根），打真实 HTTP 复现 F8 场景（先无条件写推版本 → 带过期 `expectedVersion` 写 → 必须 409 → 文件字节不变、revision 不前进、不发 `changed`），记进 `docs/verification/schedule-adapter-cas-real-endpoint.md`（带会话 id 与响应原文）。
2. **UAT 验收**：场次骨架 `docs/verification/schedule-adapter-cas-uat.md`（本轮已落骨架），由独立代理跑与判决，人专场次升级问人。
3. **变异测试一轮**：至少 5 个单点变异（把比较改成恒真 / 把 `details` 删掉 / 让 409 也推进 revision / 让 DELETE 不校验 / 让错误码写错），要求**全杀**；每个变异后按 sha256 校验还原。
4. **Learning Gate**：按 `docs/lessons.md` 现行容量消化（**本轮不动 `docs/lessons.md`**，它已贴线；Learning Gate 属 apply 期任务）。

### 7.3 验收里必须有的对照

- **旧路径零回归对照**：同一份契约测试在不传 `expectedVersion` 时逐点等价（**修前对照 0/N** 的做法沿用 `schedule-integrations-config` 那轮的现场证据格式）。
- **并发对照**：两个并发 PUT 带同一 `expectedVersion` → 恰好一个成功、一个 409（这条是方案 B 的核心价值，方案 A 未必做得到，须在验收里显式区分）。

## 8. 待人裁分叉点（每条给推荐与理由，**不代拍**）

| # | 分叉 | 选项 | 推荐 | 理由 |
| --- | --- | --- | --- | --- |
| **D-1** | CAS 是否进 11 契约（契约面加法） | A 进（改 §2/§3/§6 三处）｜B 不进，只落 08 契约与实现 | **A 进** | 11 契约是适配层的唯一真源；它现在明写「即忽略（LWW）」，不改就会与实现长期打架（今天的 F8 就是这么来的）。但 11 契约已「人审（2027-01-01）」，改它须人审 |
| **D-2** | 落点：动 core 副本还是只动适配层 | A 只在适配层前置校验（不动副本）｜B 下沉 core 副本（新补丁 P8） | **B** | 只有 B 的「比较 + 写」落在 core 的 per-root 串行队列内才是原子 CAS；A 是 TOCTOU 缩小版。代价是副本补丁与漂移对账维护（见 §4） |
| **D-3** | 错误码与 400 形状 | A 用 08 契约已有的 `SCHEDULE_VERSION_CONFLICT`（409）+ `details={expectedVersion,actualVersion}`｜B 复用适配层既有的 `SCHEDULE_CONFLICT`（409）｜C 新造码 | **A** | 08 契约 §3 早就写死了这个码与 `details` 形状；复用 `SCHEDULE_CONFLICT` 会让客户端无法区分「版本冲突」与「其它 409」，mini 侧也就无法按 ADR-0083 §3.4 判冲突。**这是协议面读法的人审项**（新增码名不存在，但启用既有码名会改变既有客户端的判读） |
| **D-4** | ADR 形式 | A 扩 ADR-0082 补丁表（P5 改写 + 新增 P8）｜B 新立 ADR-0084 专写 CAS | **A**（若人审认为语义边界变了再走 B） | ADR-0082 已立「副本可改 + 补丁登记 + 漂移对账」形制，CAS 不引入新运行时/依赖/门禁分裂；新立 ADR 是更整齐但多一份文档与一次人审 |
| **D-5** | 创建态 `POST /schedule/items` 带 `expectedVersion` | A 400 拒绝（不静默忽略）｜B 继续静默忽略 | **A** | 静默忽略会让调用方误以为有保护；08 契约已写「`expectedVersion` 不适用于创建」。但这是新增的拒绝行为 → 契约面人审 |
| **D-6** | 确认卡路径是否恢复执行前预检（G3） | A 不恢复，只把 `SCHEDULE_VERSION_CONFLICT` 纳入冲突码集合，按 ADR-0083 §3.4 调整重试｜B 恢复 G3 式重读比对 | **A** | G3 是 2026-12-31 16:53 明确取消的已裁结论；CAS 落地并不改变「计划内部不冲突就直接写」的用户裁定，只把服务端拒绝变成可观察的冲突码 |
| **D-7** | mini 侧审批简报文案是否随之改 | A 改（去掉「不能假定 CAS」，写明 CAS 判定与冲突码）｜B 不改 | **A** | 那句话在 CAS 落地后是**错的**，留着会让审批人按错的心智模型点头；且用户明确要求审批内容对齐「状态 + schema + 上下文」。但它属于契约面文案 → 人审 |

### 8.1 附带的归档序依赖（非裁决项，但会卡住归档）

`openspec validate schedule-adapter-cas --strict` **通过**（实测：`Change 'schedule-adapter-cas' is valid`），但同时给出一条 INFO：`schedule-adapter-process/spec.md: Archive would refuse this delta: schedule-adapter-process: target spec does not exist; only ADDED requirements are allowed for new specs. MODIFIED and RENAMED operations require an existing spec.`

原因：`schedule-adapter-process` 仍是**未归档**的 change，主规格 `openspec/specs/schedule-adapter-process/` 尚不存在（`openspec/specs/` 下无该目录），因此本 change 的 `MODIFIED`（取代 Requirement「人类并发编辑按 LWW」）在**归档期**才有效。

处置：**归档序必须是 `schedule-adapter-process` 先归档 → 本 change 的 delta 再 sync**；若先归档本 change，则那条 LWW Requirement 会被原样写进主规格，随后再改一次。本轮**不代裁归档序**，只把它记成 apply 期的硬前置（tasks 0.10）。若人审希望本 change 自带归档，不改 `MODIFIED` 而改成 `ADDED`（新 Requirement 名），代价是主规格里会**同时存在**一条「CAS 判定」与一条旧的「人类并发编辑按 LWW」，语义打架——不推荐。

## 9. 风险与遗留

| 风险 | 说明 | 缓解 |
| --- | --- | --- |
| **分支基准依赖** | 本 change 的基线是 `origin/main@6917a46f`；F1（canonical `/api/*`，分支 `change/schedule-adapter-canonical-route`）与 F7（删 `includePending`）**尚未合入**，两者都改同一段路由代码 | apply 期在 F1 合入后再切分支（或先 rebase），避免同一段路由被两条线各改一次 |
| **副本漂移** | P8 改 `vendor/core/src/application/schedule-service.ts` → 必须在 `SOURCE.md` 登记补丁后 sha256，否则 `check-vendored-core-drift.py` 判 DRIFT | 补丁与登记同一次提交；漂移检查进 gate |
| **错误码面影响** | 409 从「不存在」变为「可能出现」→ 壳与 mini 侧既有错误处理路径第一次遇到它 | 契约测试 + UAT 场次显式覆盖「壳收到 409 不覆盖本地状态」（08 契约 SHELL-3 的既有要求） |
| **确认卡语义漂移** | ADR-0083 §8 的风险行原文写「人类并发编辑被 agent 的写静默覆盖时 mini 不再拦截」——CAS 只对**声明了** `expectedVersion` 的写生效，未声明的仍是 LWW | 契约面如实写「部分生效」，不要写成「并发问题解决」 |
| **性能** | 每次带版本的写多一次读（或一次队列内读） | 单文件级原子写，成本可忽略；不做缓存 |
| **跨进程写入者** | 若有人绕过适配进程直写同一数据根（工作台 UI 直连冻结源那套），CAS 看不到那个写入 | 本 change 只承诺「经适配进程的写」；跨进程一致性另议，不在本轮 |
| **未覆盖的写面** | projects / stages / workspace / timer 无版本语义 | 契约面显式声明「本轮只覆盖 items」，将来要扩另立 change |
| **遗留** | 11 契约 §9.3 的「实现 change 留白」清单不因本 change 变更；`docs/lessons.md` 本轮不动 | — |
