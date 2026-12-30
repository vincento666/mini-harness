## ADDED Requirements

### Requirement: 确认卡覆盖的日程写调用不再重复提问

`schedule_create_item` / `schedule_update_item` / `schedule_delete_item` SHALL 接受可选入参 `planId` 与 `rowId`（确认卡引用），且仍 SHALL 是 `mutates=True`、仍 SHALL 经 `judge_fence` 与审批门。审批档为 `ask` 时，带引用的写调用 SHALL 由审批门按**会话日志**核验后决定是否仍需提问，核验条件 MUST 全部满足才判定 `APPROVED` 且不再另问人：①日志里存在该 `plan_id` 的 `schedule/plan_answered`；②该应答 `reject_all` 为 `false`；③该 `row_id` 存在于该应答的 `rows` 且 `adopt` 为 `true`；④日志里尚无该 `plan_id` + `row_id` 的 `schedule/plan_consumed`。判定 `APPROVED` 时 SHALL 落一条 `schedule/plan_consumed`（`{plan_id, row_id, tool_call_id}`），每行至多消费一次。任一条件不满足时 SHALL 照常向人提问，MUST NOT 静默放行。引用 MUST 只按日志核验，MUST NOT 信任工具入参里的 `planId` / `rowId` 取值。`approval/request` 仍 SHALL 落盘，载荷加 `plan_id` / `row_id` / `source: "plan_card"`；`approval/response` 仍 SHALL 落盘且 `decision` 为 `APPROVED`。未带引用的写调用行为 MUST NOT 改变。

本条是 design §9.1-① 的**待人裁项**：它给审批门新增一条授权来源，触及围栏与不变量 E（「approval 是否问人」轴）的解释，apply 前 MUST 先立 ADR 并经人裁；若人裁否决，MUST 按 design §5 的路径 Y 或 X 替换本条。

#### Scenario: 卡片覆盖的写调用不重复提问

- **WHEN** 某行在卡片上 `adopt=true`，模型随后带该 `planId` + `rowId` 调用 `schedule_update_item`，审批档为 `ask`
- **THEN** 审批门不再向人提问，直接判定 `APPROVED`；日志新增一条 `schedule/plan_consumed`；写入照常执行

#### Scenario: 未采纳的行照常提问

- **WHEN** 某行在卡片上 `adopt=false`，模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问（不静默放行）；人批准才写入，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 全盘否定的计划不可消费

- **WHEN** 卡片被全盘否定（`reject_all=true`），模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问；MUST NOT 因存在 `schedule/plan_answered` 就放行

#### Scenario: 伪造引用被拒

- **WHEN** 模型传入日志里不存在的 `planId`（或该 plan 下不存在的 `rowId`）
- **THEN** 审批门照常向人提问；MUST NOT 判定 `APPROVED`

#### Scenario: 同一行不能消费两次

- **WHEN** 同一 `planId` + `rowId` 被第二次写调用引用
- **THEN** 第二次照常向人提问；日志里该 `plan_id` + `row_id` 只有一条 `schedule/plan_consumed`

#### Scenario: 未带引用的写调用行为不变

- **WHEN** 模型不带 `planId` / `rowId` 调用 `schedule_create_item`，审批档为 `ask`
- **THEN** 行为与加本条之前逐项相同：审批门向人提问，日志落 `approval/request` 与 `approval/response`

#### Scenario: 沙箱档位仍然优先

- **WHEN** 沙箱档为 `read-only`，模型带合法 `planId` + `rowId` 调用写工具
- **THEN** 结果是 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`）；确认卡引用 MUST NOT 绕过沙箱轴
