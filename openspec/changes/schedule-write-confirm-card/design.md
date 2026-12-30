# schedule-write-confirm-card：design

> 本 design 只定卡片形状、机制、seam 边界与测试策略，**不写实现代码**；实现留给人审通过后的 apply change。
> 证据标注：`measured` = 本轮在 `origin/main@17a81158` 源码实测；`inferred` = 由实测推断；`待核` = 需人确认。

## 1. 目标与非目标

**目标**：把 A-8 已裁的「日程写入计划确认卡」落成可实现的规格：一张表格、每行两个独立开关（默认全选；delete 行只呈现「是否采纳」，D-10）、三种结果、全盘否定 + 意见 + 重新生成、每行展示 A-7 四类信息、每行映射到一次写入 API 调用，并写清它与 mini 既有审批门的关系。

**非目标**：不实现工具 / 事件 / 宿主端点 / 壳组件 / 适配层；不改 `ask_user` 与 `question/*` 既有形状；不改 11 §2 其它行；不恢复壳「待确认区」、不新建 proposals 线、不动壳 undo 栈；不新增运行时依赖、不新增进程或服务。

## 2. 承载方式（D-1：新增卡片类型）

**定**：新增一种卡片类型——新工具 `schedule_confirm_write_plan`（`mutates=False`、`concurrency="exclusive"`、能力位复用 `CAPABILITY_ASK_USER`）、新事件对 `schedule/plan_asked` / `schedule/plan_answered` + 消费记录 `schedule/plan_consumed`、新宿主端点 `POST /sessions/{session_id}/schedule-plans/{plan_id}`、壳 pending 位新卡片。**机制语义复用问答门**（单挂起、超时塌成「问不到人」、不伪造答案），**载荷形状不复用**。

**候选与取舍**：

| 候选 | 为什么不选 |
| --- | --- |
| 复用审批卡（`approval/request`） | 审批门 per-tool-call、二元 `approve\|deny`、在**派发前**触发（measured：`dispatch.py:147-172`）。A-8 要求 agent **按开关结果**调写入 API（落 inbox 用参数），即卡片必须在写调用**之前**；审批卡时机不对。 |
| 扩展问答卡（`ask_user` / `question/*`） | 现有形状是「一个问题 + 字符串选项 + 字符串答案」（measured：`assistant.py:28-59`、`pending.ts:41-47`、`fold.py:555-568`）。塞表格会扩大 `ask_user` 外延（AGENTS.md 引用纪律明确警告），且 `pending.ts` / `fold.py` / `phases.ts` / `notify.ts` 四处消费端都按字符串读，形状漂移风险大。 |
| **新增卡片类型（选中）** | 语义独立（表格 ≠ 一个问题）；新增面是既有基础设施上的**新面**（词表、宿主 HTTP、壳 pending 位），不新增运行时依赖、不新增进程。 |

**新增面的清单**（都是加法，不改既有形状）：词表 3 个事件类型（measured 现状 28 个具体类型 + `error/*`，`vocabulary.py:6-37`，无 `schedule/*` 命名空间，无冲突）；结果词 1 个（`PLAN_ROUND_LIMIT`）；宿主端点 1 个；壳组件 1 个；工具 1 个；三个写工具各加 2 个可选入参（`toInbox`、`planId`+`rowId`）。

## 3. 卡片形状

**工具入参**（`schedule_confirm_write_plan`，`mutates=False`）：

- `rows`：1–50 行（D-9），每行 `{rowId, op, targetId?, write, reason}`。`op ∈ {create, update, delete}`；`write` 是该行将提交的写入参数（对应三个写工具的入参子集）；`reason` 是 agent 的改动理由（A-7 第 4 类，必填非空）。**上限 50 的理由**：卡片在 pending 交互位（Composer 上方）以表格渲染，超过 50 行既不可读、也让人无法逐行看清 A-7 四类信息——而四类信息看不清就等于审批门不成立；超出行数要求 agent 分批发卡，不静默截断。
- 行为：先预读 `GET /schedule/state`（现有端点，**不依赖适配层**）组装每行 A-7 前三类信息 → 落 `schedule/plan_asked` → 经门等结构化应答 → 落 `schedule/plan_answered` → 把结构化结果回给 agent。

**`schedule/plan_asked` 载荷**：`{plan_id, round, max_rounds, rows: [{row_id, op, target_id, write, state, schema, context, reason}], defaults: {adopt: true, to_inbox: true}}`。`defaults` 固定两列全选（人可在卡片上改）。

**`schedule/plan_answered` 载荷**：`{plan_id, round, rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。`reject_all=true` 时 `opinion` 必填非空；`reject_all=false` 时 `opinion` 忽略。

**`schedule/plan_consumed` 载荷**：`{plan_id, row_id, tool_call_id}`——审批门消费某行结论时的落盘记录，每行至多一条（防重放，不变量 A：日志是唯一真源）。

**宿主端点**：`POST /sessions/{session_id}/schedule-plans/{plan_id}`，请求体 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`；应答 `202`。语义与既有 `POST /sessions/{session_id}/questions/{question_id}`（measured：`cli/host.py:582-585`）同构，只是体是结构化的。**路径只写这一处**：宿主路由无 `/api` 前缀（measured：`cli/host.py:578-585` 的 approvals / questions 同样无前缀）；壳经 `requestJson` 发同一路径，`shell/src/runtime/http.ts:60-65` 用 `fetch(\`/api${path}\`)` 自动加前缀，`cli/web.py:55` 的 `API_PREFIX = "/api"` 剥前缀后转发给宿主——所以壳侧 URL 是 `/api/sessions/...`，宿主侧路由是 `/sessions/...`，两者不是两种写法。

**壳渲染（D-8）**：复用 pending 交互位（Composer 上方），沿用 `pendingInteractions` 的「同一时刻只展示队首」（measured：`pending.ts:56-110`），**不新增独立面板页**。表格每行：摘要 + 两列开关（默认都勾选）+ A-7 四类信息（状态 / schema / 上下文 / 改动理由）；底部：意见输入框 + 「全盘否定」按钮 + 「提交」按钮。delete 行只呈现「是否采纳」并标注「删除无收件箱落点」（D-10）。

## 4. A-7 四类信息的组装（D-7：工具侧组装）

**定**：工具侧组装 + 审批载荷 / 壳渲染扩展；适配层只做只读预检（可选）。理由：卡片由工具发出，工具侧最贴近数据；不动围栏判定逻辑（`judge_fence` 的两轴判定不改）。

| 类 | 卡片上必须有什么 | 来源 |
| --- | --- | --- |
| 状态 | 目标 item 当前字段值 + `version` + 读取时刻（新鲜度）；create 行列目标项目与初始字段 | 工具发卡前 `GET /schedule/state` 预读 |
| schema | 本次写入涉及字段名 / 类型 / 必填约束；未知字段被 `itemBaseSchema`（`z.object` 非 strict）静默丢弃的风险；是否级联影响 stage / project | 工具按 `write` 与冻结源 schema 组装（11 §7.1） |
| 上下文 | 日期范围（`plainDate` / `endsDate` 或 state 的 `rangeStart` / `rangeEnd`）、所属项目 / 阶段、`refTaskId` 关联任务及摘要 | 同上 |
| 改动理由 | agent 对本次改动的理由 | 工具入参 `reason`（必填） |

**预读失败 → 不发卡**（结果词 `NETWORK_ERROR`，内容带结构化 code）：四类信息不齐则审批门不成立，宁可不发卡也不发一张缺信息的卡。**非卡片路径同样要补**：`schedule_*` 三个写工具 SHALL 覆写 `approval_detail()` 并新增 `reason` 入参，使 `approval/request` 载荷带四类信息摘要（measured 现状：`approval_detail()` 默认返回 `target_path() or ""`，schedule 无路径 → 空串，`registry.py:21-26`）。

## 5. 卡片与审批门的关系（D-2：同一张卡）

**定**：**同一张卡**。写调用仍 `mutates=True`、仍经 `judge_fence` 与审批门（11 §1 硬规则字面不变）；差别只在**门的结论来源**：

- 写工具新增可选 `planId` + `rowId`。带引用的 `schedule_*` 写调用在 `approval=ask` 档仍进审批门，门按**会话日志**核验：该 `plan_id` 有 `schedule/plan_answered`、`reject_all=false`、该 `row_id` 存在且 `adopt=true`、且该行尚无 `schedule/plan_consumed` → 判定 `APPROVED`、落 `schedule/plan_consumed`、**不再另问人**。
- 任何一项不满足（引用不存在 / `reject_all=true` / `adopt=false` / 已消费 / 日志无该 plan）→ **照常提问**，不静默放行。
- 每行至多消费一次；引用**只按日志核验，不信工具入参**（与 11 §1「actor 由适配层在边界判定，不信转发来的头」同口径）。
- `approval/request` 仍落盘（保持派发链与可审计性不变），载荷加 `plan_id` / `row_id` / `source: "plan_card"`；壳 MUST NOT 把带 `source: "plan_card"` 的 `approval/request` 渲染成待审批条。
- **两个开关不是第二次授权**：授权来源仍只有审批门，开关是 agent 按人类决策传的参数（A-8 两层交界）。

**三条候选路径**（若人裁否决本机制，见 §9.1-①）：

| 路径 | 一次交互 | 内核改动 | 风险 |
| --- | --- | --- | --- |
| **Z（选中）** 卡片（问答门）+ 审批门消费卡片结论 | 是 | 派发 / 门 / 词表 / 壳 | 门新增一条授权来源 → 触及不变量 E 解释，须 ADR |
| Y 卡片 + 逐条写调用各自再过审批门 | 否（1 + N 次） | 无 | 人对同一批被问两次；真正过门的那张卡若不带四类信息则审批门不成立 |
| X 卡片作为 `mutates=True` 计划工具的审批呈现，工具内逐条写 | 是 | 派发（审批应答要传给工具）/ 门 / 词表 / 壳 | 写路径绕开 `schedule_create_item` 等三工具，与 A-7「任何 `schedule_*` 写工具进入审批门」的框架不符；且「agent 按开关结果调写入 API」变成工具调 |

## 6. 每行到写入 API 的映射（D-3）与 inbox 参数

**定**：**一条一次调用**。理由：11 §2 只有单条写端点（`POST /schedule/items`、`PUT` / `DELETE /schedule/items/{id}`）；新增批量端点＝改契约面；逐条让 A-2 的 undo 记录边界清晰。

| 行 | 调什么 | 入参 |
| --- | --- | --- |
| `op=create` + `adopt=true` | `schedule_create_item` 一次 | 该行 `write` + `toInbox` + `planId` / `rowId` |
| `op=update` + `adopt=true` | `schedule_update_item` 一次 | 同上 |
| `op=delete` + `adopt=true` | `schedule_delete_item` 一次 | `id` + `planId` / `rowId`（无 `toInbox`） |
| `adopt=false` | **不调用** | — |
| `reject_all=true` | **一条都不调用**（含已勾选） | — |

- **串行**：写工具现状已是 `concurrency="exclusive"`（measured：`schedule_tools.py:217`），按卡片行序逐条执行。
- **失败不阻断后续行**：每行都是人单独授权的，停在中间会让「已授权 / 未执行」状态不明；11 §6.3 已说明级联非原子、修复方式是 undo 或重放。逐条结果如实回报（已执行 / 未执行 / 失败）。
- **inbox 参数**（A-8 已裁，ADR-0082 §4 已裁映射，不新增补丁）：工具侧可选 `toInbox: bool`，**缺省 `false`**（不改变现状行为）；适配层请求体可选 `inbox: bool`，映射＝`true` → 省略（创建）或清除（更新）`plainDate`；`false` / 缺省 → 按请求体原样。`toInbox=true` 与显式 `plainDate` 同传时**以 `toInbox` 为准并清除 `plainDate`**，卡片上该行须显示「落 inbox 将清除日期」。
- **适配层未落地时的安全规则**：`toInbox=true` 的行 MUST NOT 静默降级为直写——返回结构化失败（`retryable=false`），否则会把人的「落 inbox」决策悄悄变成直写。
- **依赖顺序**：① 卡片机制（工具 / 事件 / 门 / 宿主端点 / 壳）只依赖现有 `GET /schedule/state`，**不依赖适配层**，可先落；② `toInbox` / `inbox` 通路依赖适配层（A-8）与 `GET /schedule/items/{id}`（P3）落地后接通；③ A-7 状态预读优先用现有 `GET /schedule/state`（不阻塞于 P3）。

## 7. 全盘否定、意见与轮次（D-4 / D-5 / D-6）

- **D-4 只到整批**：契约面只要求整批否决；逐行开关已能表达「这条不采纳」，部分否决会产生「既不采纳又不否决」的第三态。
- **D-5 意见必填**：`reject_all=true` 时 `opinion` trim 后 MUST 非空，否则提交被拒（结果，不是异常）；空意见会让 agent 只能原样重发，浪费一轮并可能死循环。`reject_all=false` 时 `opinion` 忽略。
- **D-6 轮次上限**：**同一会话连续全盘否定最多 2 次，第 3 张卡为最后一轮**；第 3 张卡仍被全盘否定时工具返回 `PLAN_ROUND_LIMIT`（整批作废、不再重生成），agent MUST 停下回报、不写任何一条。
  - 计数模型：**`round` = 1 + 会话日志里连续 `reject_all=true` 应答链的长度**，不按 `plan_id` 计——agent 换计划内容不能绕过上限；中间出现一次 `reject_all=false` 的提交即把链清零，下一张卡片 `round` 回到 1。
  - 选 3 的理由：覆盖「意见 → 修正」的两三次迭代；超过说明任务本身需要人重新下指令，继续自动重生成只是消耗轮次。
- **重新生成**：agent 依 `opinion` 生成新计划 → 再调 `schedule_confirm_write_plan` → 新卡片重新走勾选（新 `plan_id`；`round` 按上面的计数模型重算——连续链未被打断时为上一张的 `round + 1`，中间有成功提交则为 1）。

## 8. 失败路径（都是结果，不是异常）

| 情形 | 结果 |
| --- | --- |
| `rows` 为空 / 超过 50 / `reason` 空 / `rowId` 重复 | `TOOL_ARGS_INVALID`（不落 `schedule/plan_asked`）。超过 50 是因为 pending 位的表格超过 50 行不可读、A-7 四类信息也看不清（审批门不成立），要求 agent 分批发卡而不是静默截断 |
| 预读 `GET /schedule/state` 失败 | `NETWORK_ERROR`（结构化 code，`retryable=true`），**不发卡** |
| 问不到人 / 超时 / 宿主停止 | `QUESTION_UNAVAILABLE`（沿用既有结果词，语义一致），**整批不执行**，不落 `schedule/plan_answered`，不伪造答案 |
| 全盘否定且未到上限 | `OK`，回传 `reject_all=true` + `opinion` + `round`（agent 依意见重生成） |
| 全盘否定且到上限 | `PLAN_ROUND_LIMIT`（整批作废，不再重生成） |
| 提交时 `reject_all=true` 且 `opinion` 空 | 提交被拒（`400`），卡片保持未决，人可补写意见后重提 |
| `toInbox=true` 但适配层未落地 | 结构化失败（`retryable=false`），**不降级为直写** |

## 9. 待人裁与已定

### 9.1 仍需人裁（2 项，本提案不自行改判）

1. **审批门消费确认卡结论的机制（§5 路径 Z）**——给审批门新增一条授权来源，触及围栏与不变量 E（「approval 是否问人」轴）的解释：人确实被问了（在卡片上、逐行、带四类信息），但派发时不再另问。按 AGENTS.md「放宽或改判 A–F 须在 `docs/adr/` 留 ADR 并由人裁决」，**apply 前须立 ADR 并经人裁**。若否决，备选为 §5 的 Y（人被问两次）或 X（写路径绕开三个写工具）。规格 delta 里该条 Requirement 单独成条（`specs/fences/spec.md`），便于按裁决替换。
2. **卡片载荷落会话事件日志 vs 11 §1 硬规则「排班数据不进会话事件日志」**——卡片载荷含 A-7「状态」（目标 item 字段值），落 `schedule/plan_asked` 即进日志。**支持落日志的证据**：11 §7.1 已把「内核/壳：把审批摘要写入 `approval/request` 并在审批条渲染」列为 A-7 补法落点之一，且现状 `tool/call` / `approval/request` 已把 `schedule_*` 的 `arguments`（含 `title` / `plainDate`）落日志，故「单次写入请求与审批展示进日志」与硬规则不冲突，硬规则约束的是**排班状态全集不作第二真相**。**若按最严读法**（任何排班字段值都不进日志）：卡片正文须改为按 `plan_id` 实时取（新增宿主读端点），日志只落 `plan_id` + 决策。**请裁读法**。

### 9.2 已定（Bunny 2026-12-30 裁；属可逆实现细节，用户可推翻）

3. **delete 行只呈现「是否采纳」一个开关**（D-10）——**已裁：接受**。落 inbox 的映射是省略 / 清除 `plainDate`，删除没有该字段。主 spec 已补例外句，与 `specs/web-shell/spec.md`、本文件 §3 三处一致。
4. **UAT 骨架位置**——**已裁：按仓库惯例放 `docs/verification/schedule-write-confirm-card-uat.md`**（本分支已补，`openspec/config.yaml` proposal 规则与 `scripts/check-change.sh:19-20` 只认这个位置）。change 目录内的 `uat.md` **改为指向该文件的指针**，不保留第二份骨架——两份并存会漂移，`check-change.sh` 也只校验 `docs/verification/` 那份。
5. **`inbox` / `toInbox` 参数载体形状**——**已裁：不算改 11 §2 契约面**（A-8 已裁「写入 API 增加可选参数」，形状属落地）。定死为「适配层请求体可选 `inbox: bool` + 工具侧可选 `toInbox: bool`」；实现阶段在 11 §2 的 `POST /schedule/items` 与 `PUT /schedule/items/{id}` 两行补一句可选 `inbox` 参数说明即可，ADR-0082 §4 的映射与「不新增补丁、对账范围仍为 P1–P7」不变。

## 10. seam 与测试策略

**不新增 seam**（11 §7：测试落既有 seam ② 工具契约、④ 日志追加与折叠与 ⑥ CLI 黑盒；壳判据落 shell `vitest`）。

| 判什么 | seam |
| --- | --- |
| 工具入参校验、预读失败不发卡、载荷四类信息齐备、默认两列全选、应答回传、轮次计数与上限 | ② 工具注册与管线（工具契约） |
| 卡片覆盖的写调用不重复提问、未覆盖的照常提问、每行至多消费一次、引用伪造被拒 | ② + ⑥ |
| 宿主端点形状（`202` / `400` / `404`）、超时塌成 `QUESTION_UNAVAILABLE`、整批零写入 | ⑥ CLI 黑盒 + 宿主 HTTP |
| 事件词表（三个新类型 `is_known_type` 为真、既有 28 个类型不变）与落盘形状（`schedule/plan_asked` / `plan_answered` / `plan_consumed` 载荷、`approval/request` 加 `plan_id` / `row_id` / `source`、`approval/response` 仍落盘且 `decision == "APPROVED"`） | ④ 日志追加与折叠 |
| 壳渲染表格 / 两列开关 / 意见框 / 全盘否定 / 不新增面板页 | shell `vitest`（`shell/tests/**`） |

**坏法种子**（详见 `verification-contract.md`）：默认有一列不勾；未采纳仍写入；全盘否定后仍写已勾选行；空意见被接受；换 `plan_id` 绕过轮次上限；伪造 `planId` / `rowId` 被放行；同一行被消费两次；`toInbox=true` 静默直写；预读失败仍发卡；壳把 `source: "plan_card"` 的 `approval/request` 渲染成待审批条。

## 11. 与 11 契约 / ADR-0082 / 08 契约的关系

- **11 §1 硬规则**：写操作仍 `mutates=True` 走既有审批门 ✓；排班数据不进会话事件日志 → **读法待裁（§9.1-②）**；actor 仍由适配层在边界判定 ✓。
- **11 §2 / §3**：只用既有单条写端点 + `GET /schedule/state`；`inbox` 参数形状见 §9.2-⑤（已定）；不启用 proposals / approve / reject / `X-Schedule-Actor: ai`（P6）。**现状偏差（不在本 change 修）**：`schedule_tools.py` 现状仍发 `X-Schedule-Actor: ai`（`:163,170`）并读 `/api/proposals`（`:153`），与 P6 不一致——归适配层 / 工具对齐 change。
- **11 §7.1 A-7**：补法归属由本 change 定死并记录（§4）✓；现状缺口列为实现阶段必须补齐项。
- **11 §8 A-8**：两列开关 / 三种结果 / 全盘否定 / 写入 API 可选参数 / 不新增面板页 / 不恢复待确认区 / 承载方式由实现 change 定——本 change 即该实现 change 的规格面。
- **ADR-0082 §2.2 / §4**：审批内容四类信息、审批门保留、副本补丁清单 P1–P7 不变（A-8 参数不新增补丁）。
- **08 契约 §2 / §3**：真相边界不变（排班真相在 workbench 工作区文件）；`refTaskId` 通路已铺，本卡片只读不写。

## 12. 现状实测（measured，本轮在 `origin/main@17a81158`）

| 事实 | 位置 |
| --- | --- |
| 审批门 per-call、二元、派发前触发；`question = decision.detail or args.approval_detail()` | `src/mini_harness/tools/dispatch.py:147-172` |
| 审批载荷只有 `step_id` / `tool_call_id` / `name` / `arguments`（`exit_plan_mode` 额外 `purpose` / `plan`） | `src/mini_harness/loop/turn_loop.py:394-405` |
| `approval/response` 载荷 `{step_id, tool_call_id, decision}` | `src/mini_harness/loop/turn_loop.py:522-533` |
| `HostApprovalGate` 单挂起、超时塌 `UNAVAILABLE`、不默认批准 | `src/mini_harness/session/host.py:1926-1955` |
| `HostQuestionGate` 单挂起、超时塌 `None` | `src/mini_harness/session/host.py:1958-1984` |
| `ask_user` 工具：`mutates=False`、`concurrency="exclusive"`、`CAPABILITY_ASK_USER`；落 `question/asked` / `question/answered`；问不到人回 `QUESTION_UNAVAILABLE` | `src/mini_harness/tools/assistant.py:28-59,177-185` |
| 壳 `PendingApproval` / `PendingQuestion` 形状与「同一时刻只展示队首」 | `shell/src/core/pending.ts:32-110` |
| 壳审批条只渲染工具名 + `approvalTarget()`（只认 `command` / `file_path` / `path` / `task`） | `shell/src/components/Composer.tsx:352-360,447-499` |
| 壳问答应答：`POST /sessions/{id}/questions/{id}`，体 `{answer: string}`；空串被拒 | `shell/src/runtime/controller.ts:216-228`、`shell/src/stores/app.ts:1278-1298` |
| 事件词表 28 个具体类型 + `error/*`，无 `schedule/*` 命名空间 | `src/mini_harness/events/vocabulary.py:6-51` |
| `schedule_*` 未覆写 `target_path()` / `approval_detail()` → 审批 `question` 为空串 | `src/mini_harness/tools/schedule_tools.py:79-122`、`registry.py:21-26` |
| 三个写工具 `mutates=True`、`concurrency="exclusive"`；现状仍发 `X-Schedule-Actor: ai`、读 `/api/proposals` | `src/mini_harness/tools/schedule_tools.py:153,163,170,210-217` |
