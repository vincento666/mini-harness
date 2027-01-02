## ADDED Requirements

### Requirement: 确认卡覆盖的日程写调用不再重复提问

`schedule_create_item` / `schedule_update_item` / `schedule_delete_item` SHALL 接受可选入参 `planId` 与 `rowId`（确认卡引用），且仍 SHALL 是 `mutates=True`、仍 SHALL 经 `judge_fence` 与审批门；`judge_fence` SHALL 仍返回 `NEEDS_APPROVAL`。审批档为 `ask` 时，带引用的写调用 SHALL 由**审批门一侧**（mini 审批门 / 派发前凭证核验，逐次校验）按**确认卡凭证**决定是否仍需提问，核验条件 MUST 全部满足才判定 `APPROVED` 且不再另问人：①该 `plan_id` 存在（进程内存）且未过期、未被整批否决、未被取代、未执行完；②该 `row_id` 在计划内且 `adopt` 为 `true`；③该行未被消费（未成功执行）；④同一会话（不跨会话、不跨 agent）；⑤同一 intent（同一目标条目 + 同一操作类型；时间／时长可调）；⑥`toInbox` 与人的落 inbox 决策一致。核验通过时 SHALL 留下凭证被消费的落盘记录（`approval/request` 载荷带 `plan_id` / `row_id` / `source: "plan_card"`；`approval/response` 仍落盘且 `decision == "APPROVED"`），每行至多消费一次。任一条件不满足时 SHALL 照常向人提问（回落为普通审批门），MUST NOT 静默放行。引用 MUST 只按日志／计划内存核验，MUST NOT 信任工具入参里的 `planId` / `rowId` 取值。未带引用的写调用行为 MUST NOT 改变。本条依据 ADR-0083 §3（对不变量 E 的解释，不是修订；E 的两条独立轴均保留，`approval` 轴仍然问人，只是「问」在计划阶段由确认卡完成）。记录 implement 落点：mini 审批门一侧的派发前凭证核验（`dispatch.py` 的 `NEEDS_APPROVAL` 分支调用 `schedule_plan` 存储核验；不是适配层、不是 workbench core）。

#### Scenario: 卡片覆盖的写调用不重复提问

- **WHEN** 某行在卡片上 `adopt=true`，模型随后带该 `planId` + `rowId` 调用 `schedule_update_item`，审批档为 `ask`
- **THEN** 审批门不再向人提问，直接判定 `APPROVED`；日志落一条 `approval/request`（带 `plan_id` / `row_id` / `source: "plan_card"`）与 `approval/response`（`decision == "APPROVED"`）；写入照常执行

#### Scenario: 未采纳的行照常提问

- **WHEN** 某行在卡片上 `adopt=false`，模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问（不静默放行）；人批准才写入，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 全盘否决的计划不可消费

- **WHEN** 卡片被整批否决（`reject_all=true`），模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问；MUST NOT 因该 `plan_id` 存在就放行

#### Scenario: 伪造引用被拒

- **WHEN** 模型传入进程内存里不存在的 `planId`（或该 plan 下不存在的 `rowId`）
- **THEN** 审批门照常向人提问；MUST NOT 判定 `APPROVED`

#### Scenario: 同一行不能消费两次

- **WHEN** 同一 `planId` + `rowId` 被第二次写调用引用（该行已成功执行）
- **THEN** 第二次照常向人提问；已成功执行的行 MUST NOT 在同一 `plan_id` 下被重跑

#### Scenario: 未带引用的写调用行为不变

- **WHEN** 模型不带 `planId` / `rowId` 调用 `schedule_create_item`，审批档为 `ask`
- **THEN** 行为与加本条之前逐项相同：审批门向人提问，日志落 `approval/request` 与 `approval/response`

#### Scenario: 沙箱档位仍然优先

- **WHEN** 沙箱档为 `read-only`，模型带合法 `planId` + `rowId` 调用写工具
- **THEN** 结果是 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`）；确认卡引用 MUST NOT 绕过沙箱轴

#### Scenario: 过期／被否决／被取代／跨会话的写不再放行

- **WHEN** 计划已过期、已被整批否决、已被新计划取代，或写调用来自另一会话（含子代理 / 成员会话）
- **THEN** 凭证失效，审批门照常向人提问；MUST NOT 判定 `APPROVED`

### Requirement: 冲突调整重试凭同一凭证，越界必须重新勾选

同一 intent 内（同一目标条目 + 同一操作类型，仅时间／时长可调）的冲突调整重试 SHALL 复用同一凭证（同一次批准）、不回落逐条审批门；调整后的实际写入参数 MUST 回卡可见并留痕（含调整前后参数与 workbench 返回码）。**越界**（换目标条目、换操作类型、新增条目、改落 inbox 参数、无 workbench 冲突码的自主改参数）SHALL 视为凭证无效、回落到普通审批门（必须重新勾选或新 `plan_id`）。调整重试 SHALL 有上限；超限后凭证不再有效。计划过期／被否决／被取代后 MUST NOT 再凭凭证重试。

#### Scenario: 冲突后同 intent 调整重试仍算同一次批准

- **WHEN** 被采纳行的写入返回 workbench 冲突码，agent 在同一目标条目 + 同一操作类型内调整时间／时长后，用同一 `planId` + `rowId` 重试
- **THEN** 重试仍判定 `APPROVED`（不向人提问）；结果态行内显示实际写入值与「已按冲突调整」标记

#### Scenario: 越界调整回落到普通审批门

- **WHEN** agent 在冲突后换目标条目、换操作类型或改落 inbox 参数后用同一 `planId` + `rowId` 调用写工具
- **THEN** 凭证核验不通过，审批门照常向人提问（或要求重新勾选新计划行）

#### Scenario: 重试超限后不再放行

- **WHEN** 同一行在同一 `plan_id` 内调整重试超过上限（3 次尝试）
- **THEN** 该行的凭证不再有效，审批门照常向人提问；agent MUST 停下回报或重新生成计划
