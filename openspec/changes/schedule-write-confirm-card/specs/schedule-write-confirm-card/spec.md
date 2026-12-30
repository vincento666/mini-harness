## ADDED Requirements

### Requirement: 日程写入计划确认卡的形状与默认

系统 SHALL 提供 `schedule_confirm_write_plan` 工具（`mutates=False`、`concurrency="exclusive"`、能力位 `ask_user`），接受 1–50 行、每行 `{rowId, op, targetId?, write, reason}`，`op` 取 `create` / `update` / `delete`，`reason` MUST 非空。工具在发卡前 SHALL 预读 `GET /schedule/state` 组装每行的状态 / schema / 上下文三类信息，随后 SHALL 落一条 `schedule/plan_asked`，载荷 MUST 含 `plan_id`、`round`、`max_rounds`、`rows` 与 `defaults`；`defaults` SHALL 固定为 `{adopt: true, to_inbox: true}`（两列开关默认都勾选）。工具 MUST NOT 落 `schedule/plan_asked` 之前向人提问，也 MUST NOT 在四类信息不齐时发卡。行数为 0、超过 50、`rowId` 重复或 `reason` 为空时 SHALL 返回 `TOOL_ARGS_INVALID` 且不落 `schedule/plan_asked`。

#### Scenario: 卡片默认两列全选

- **WHEN** 模型用两行合法计划调用 `schedule_confirm_write_plan`，预读成功
- **THEN** 日志新增一条 `schedule/plan_asked`，`rows` 长度为 2，`defaults` 为 `{"adopt": true, "to_inbox": true}`，`round` 为 1，`max_rounds` 为 3，每行都带 `state` / `schema` / `context` / `reason` 四个键且非空

#### Scenario: 行数越界是参数错误

- **WHEN** 模型用 0 行或 51 行调用 `schedule_confirm_write_plan`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，日志里没有 `schedule/plan_asked`，也没有向人提问

#### Scenario: 缺改动理由是参数错误

- **WHEN** 某一行 `reason` 为空串
- **THEN** 结果是 `TOOL_ARGS_INVALID`，日志里没有 `schedule/plan_asked`

#### Scenario: 预读失败不发卡

- **WHEN** 预读 `GET /schedule/state` 失败（连接被拒或返回 5xx）
- **THEN** 结果是 `NETWORK_ERROR`、内容带结构化 code 且 `retryable` 为真；日志里没有 `schedule/plan_asked`；没有向人提问

### Requirement: 每行必须展示 A-7 四类信息

确认卡每行 SHALL 展示 11 契约 §7.1（A-7）要求的四类信息，缺任一类则该卡片 MUST NOT 发出：①**状态**——目标 item 当前字段值与 `version` 及读取时刻（create 行列目标项目与初始字段）；②**schema**——本次写入涉及字段名、类型与必填约束，未知字段被 `itemBaseSchema`（`z.object` 非 strict）静默丢弃的风险，以及是否级联影响 stage / project；③**上下文**——日期范围、所属项目 / 阶段、`refTaskId` 关联任务及摘要；④**改动理由**——agent 对本次改动的理由。`schedule_create_item` / `schedule_update_item` / `schedule_delete_item` 三个写工具 SHALL 覆写 `approval_detail()` 并接受 `reason` 入参，使非卡片路径的 `approval/request` 载荷同样带这四类信息的摘要。

#### Scenario: 四类信息齐备才发卡

- **WHEN** 预读成功且每行 `reason` 非空
- **THEN** `schedule/plan_asked` 的每一行都含非空的 `state`（含 `version` 与读取时刻）、`schema`、`context`、`reason`

#### Scenario: 非卡片路径的审批载荷也带四类信息

- **WHEN** 模型不经卡片直接调用 `schedule_update_item`（带 `reason`），审批档为 `ask`
- **THEN** `approval/request` 的 `arguments` 含 `reason`，且审批提问文本非空（不再是空串），含目标 item 标识与本次写入字段

### Requirement: 逐行三种结果与一条一次调用的写入映射

确认卡每行 SHALL 有两个互相独立的开关：「是否采纳」与「是否落 inbox」；`op` 为 `delete` 的行是例外，SHALL 只有「是否采纳」一个开关、MUST NOT 呈现「是否落 inbox」开关（落 inbox 的映射是省略 / 清除 `plainDate`，删除没有该字段），并 SHALL 标注「删除无收件箱落点」。三种结果 SHALL 分别是：未采纳＝不执行（不写入、不调用写入 API）；采纳且落 inbox＝写入时省略（创建）或清除（更新）`plainDate`，生成收件箱条目，由人在 workbench 自带 inbox 挑选落点；采纳但不落 inbox＝带 `plainDate` 直接落盘写入。映射粒度 SHALL 是一条一次调用：每条 `adopt=true` 的行各自调用一次 `schedule_create_item` / `schedule_update_item` / `schedule_delete_item`（按 `op`），按卡片行序串行执行；`adopt=false` 的行 MUST NOT 产生任何写入调用；`reject_all=true` 时 MUST NOT 产生任何写入调用（含已勾选的行）。单行失败 SHALL NOT 阻断后续行，各行结果 SHALL 如实回报。

#### Scenario: 未采纳的行零写入

- **WHEN** 卡片三行，人提交 `adopt` 分别为 `true` / `false` / `true`
- **THEN** 只产生两次写入调用（对应第 1、3 行），第 2 行不产生任何写入调用，也没有任何 item 被创建或修改

#### Scenario: 采纳且落 inbox

- **WHEN** 某 create 行 `adopt=true`、`to_inbox=true`，且该行 `write` 带 `plainDate`
- **THEN** 该行写入后 item 的 `plainDate` 为空（收件箱条目），卡片上该行显示「落 inbox 将清除日期」；不产生带日期的落盘条目

#### Scenario: 采纳但不落 inbox

- **WHEN** 某 create 行 `adopt=true`、`to_inbox=false`，且该行 `write` 带 `plainDate`
- **THEN** 该行写入后 item 的 `plainDate` 等于 `write` 里的值（直接落盘），不生成收件箱条目

#### Scenario: 单行失败不阻断后续行

- **WHEN** 三行都被采纳，第 2 行的写入返回结构化失败
- **THEN** 第 1、3 行照常执行，第 2 行的失败如实出现在回报里；工具不抛异常、不中断回合

#### Scenario: 开关互相独立

- **WHEN** 某行 `adopt=true`、`to_inbox=false`，另一行 `adopt=false`、`to_inbox=true`
- **THEN** 第一行直接落盘写入；第二行不执行（`to_inbox` 在未采纳时不产生任何效果）

### Requirement: 全盘否定、意见必填与重新生成轮次上限

确认卡 SHALL 支持「全盘否定」：人填写意见后整批写入计划作废、一条都不执行（包括已勾选的），agent 依意见重新生成一份新的提案卡片，新卡片重新走勾选。否决粒度 SHALL 只到整批，MUST NOT 提供部分否决——行级「是否采纳」开关是**采纳与否**（该行执行或不执行），不是部分否决；部分否决指「整批作废但只作废其中一部分」，本 change MUST NOT 提供；全盘否定是**整批作废**（含已勾选的行）。`reject_all=true` 时 `opinion` MUST 必填且 trim 后非空，空意见的提交 SHALL 被拒（`400`）且卡片保持未决。同一会话内连续的全盘否定 SHALL 最多 2 次，第 3 张卡片为最后一轮；第 3 张卡片仍被全盘否定时工具 SHALL 返回 `PLAN_ROUND_LIMIT`，整批作废且 MUST NOT 再重新生成，agent MUST 停下回报。轮次计数 SHALL 按会话日志里连续的 `reject_all=true` 应答链计算，`round` SHALL 等于 1 + 该连续链的长度（中间出现一次 `reject_all=false` 的提交即把链清零，下一张卡片 `round` 回到 1），MUST NOT 按 `plan_id` 计算（换计划内容不能绕过上限）。

#### Scenario: 全盘否定整批零写入

- **WHEN** 卡片三行都被勾选，人填意见「全部改到下周」并点全盘否定
- **THEN** 没有任何写入调用产生（已勾选的行也不执行）；工具结果是 `OK`，回传 `reject_all=true`、`opinion` 与 `round`；日志新增一条 `schedule/plan_answered`

#### Scenario: 空意见的提交被拒

- **WHEN** 人点全盘否定但意见为空或只有空白
- **THEN** 提交返回 `400`，卡片保持未决、不落 `schedule/plan_answered`；人补写意见后可再次提交

#### Scenario: 轮次到上限后不再重新生成

- **WHEN** 同一会话内连续三次全盘否定（中间没有一次成功提交）
- **THEN** 第三张卡片的工具结果是 `PLAN_ROUND_LIMIT`；日志里 `schedule/plan_asked` 恰好 3 条；此后 agent MUST NOT 再发第四张卡片

#### Scenario: 换计划内容不能绕过上限

- **WHEN** 同一会话内连续两次全盘否定后，agent 用内容完全不同的新计划再发一张卡片
- **THEN** 该卡片的 `round` 仍为 3（不是 1），因为计数按日志连续链而非 `plan_id`

#### Scenario: 一次成功提交重置轮次

- **WHEN** 同一会话内先全盘否定两次（前两张卡片 `round` 依次为 1、2），第三张卡片人正常提交（`reject_all=false`，该卡片 `round` 为 3），随后 agent 再发一张卡片
- **THEN** 第四张卡片的 `round` 为 1（`round` = 1 + 连续全盘否定次数，成功提交已把连续链清零）；若第四张卡片再被全盘否定，第五张卡片的 `round` 为 2

### Requirement: 确认卡问不到人时整批不执行

确认卡在问不到人、宿主超时或宿主停止时 SHALL 返回 `QUESTION_UNAVAILABLE`，整批 MUST NOT 执行任何一条写入，MUST NOT 落 `schedule/plan_answered`，MUST NOT 伪造或默认任何开关取值（不默认采纳、不默认落 inbox、不默认全盘否定）。`reject_all=true` 且未到轮次上限时 SHALL 返回 `OK` 并回传意见；到达上限时 SHALL 返回 `PLAN_ROUND_LIMIT`。宿主应答端点 SHALL 为 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由，无 `/api` 前缀；壳经 `requestJson` 发同一路径，`http.ts` 自动加 `/api` 前缀），请求体 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`，成功返回 `202`；`plan_id` 不存在或已应答返回 `404`。

#### Scenario: 问不到人整批不执行

- **WHEN** 卡片发出后无人应答，宿主超时
- **THEN** 工具结果是 `QUESTION_UNAVAILABLE`；日志里没有 `schedule/plan_answered`；没有任何写入调用；没有任何 item 被创建或修改

#### Scenario: 无人值守不伪造答案

- **WHEN** 会话没有挂问答门（无人值守）
- **THEN** 工具结果仍是 `QUESTION_UNAVAILABLE`，不会以「默认两列全选」当作人的答复执行

#### Scenario: 应答端点形状

- **WHEN** 壳向 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由；壳侧 URL 带 `/api` 前缀）提交 `{rows: [{row_id: "r1", adopt: true, to_inbox: false}], reject_all: false}`
- **THEN** 返回 `202`；日志新增一条 `schedule/plan_answered`，载荷含 `plan_id`、`round`、`rows`、`reject_all` 与 `opinion`

#### Scenario: 重复应答被拒

- **WHEN** 对同一个 `plan_id` 第二次提交应答
- **THEN** 返回 `404`，日志里该 `plan_id` 只有一条 `schedule/plan_answered`

### Requirement: 落 inbox 的写入参数与不降级规则

`schedule_create_item` 与 `schedule_update_item` SHALL 接受可选入参 `toInbox`（bool，缺省 `false`，缺省时行为与加该参数之前逐项相同）；`schedule_delete_item` MUST NOT 接受 `toInbox`。适配层 `POST /schedule/items` 与 `PUT /schedule/items/{id}` 的请求体 SHALL 接受可选 `inbox`（bool）：`true` 时适配层省略（创建）或清除（更新）`plainDate`，`false` 或缺省时按请求体原样透传；该映射 SHALL 只用 core 既有接口，MUST NOT 新增副本补丁（对账范围仍为 P1–P7）。`toInbox=true` 与显式 `plainDate` 同传时 SHALL 以 `toInbox` 为准并清除 `plainDate`。适配层未落地或不支持该参数时，`toInbox=true` 的行 SHALL 返回结构化失败（`retryable=false`），MUST NOT 静默降级为带 `plainDate` 的直接落盘写入。

#### Scenario: 缺省不改变现状

- **WHEN** 模型调用 `schedule_create_item` 不带 `toInbox`
- **THEN** 行为与加该参数之前逐项相同：带 `plainDate` 就落盘，不带就是收件箱条目

#### Scenario: toInbox 与 plainDate 冲突以 toInbox 为准

- **WHEN** 某行 `toInbox=true` 且 `write.plainDate` 为 `2026-12-31`
- **THEN** 写入后 item 的 `plainDate` 为空；不产生带 `2026-12-31` 的落盘条目

#### Scenario: 适配层未落地时不降级

- **WHEN** 某行 `toInbox=true`，适配层对该参数返回不支持
- **THEN** 该行返回结构化失败且 `retryable=false`；item 的 `plainDate` 保持原值；MUST NOT 出现「人勾了落 inbox 却直接落盘」的结果

#### Scenario: 删除不接受落 inbox 参数

- **WHEN** 模型给 `schedule_delete_item` 传 `toInbox`
- **THEN** 结果是 `TOOL_ARGS_INVALID`（入参模型拒绝未知键），删除本身不发生
