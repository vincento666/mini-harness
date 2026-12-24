## REMOVED Requirements

### Requirement: `plan` 模式与精确批准
**Reason**: A 案把「计划期硬拦写类工具」改成「只硬拦三条编排工具」，原 Requirement 的核心断言（`write` / `edit` / `bash` 在计划期 `DENIED_BY_PLAN`）被推翻，不能在原文上打补丁。
**Migration**: 由新增的「`plan` 模式与三条硬拦」接替；`/plan` 事件形状、`exit_plan_mode` 的复核审批、拒绝/问不到人保持 active、回放与恢复判据原样保留，只把拦截集合与写类工具的判定改掉。

## MODIFIED Requirements

### Requirement: 团队编排工具在计划模式被拒

计划模式 active 时，`team_spawn` 与 `team_stop` SHALL 在派发前被拒绝，结果词 `DENIED_BY_PLAN`、内容恰为「计划模式：先提交计划并获批准，再派生或终止执行体。」，副作用不发生；`send_message` / `list_agents` / `wait_agent` / `interrupt_agent` MUST NOT 因计划模式被拒。`exit_plan_mode` MUST NOT 受影响，计划复核仍只由真人批准（MUST NOT 由 Lead 模型代答）。

#### Scenario: 计划期建成员被拒

- **WHEN** 计划模式 active，Lead 调 `team_spawn`
- **THEN** 结果是 `DENIED_BY_PLAN` 且内容是「计划模式：先提交计划并获批准，再派生或终止执行体。」，没有创建子会话日志

#### Scenario: 计划期停成员被拒

- **WHEN** 计划模式 active，Lead 调 `team_stop`
- **THEN** 结果是 `DENIED_BY_PLAN`，目标成员的存活状态不变

#### Scenario: 批准后恢复

- **WHEN** 计划被真人批准、`plan/mode` 变 `false` 之后再调 `team_spawn`
- **THEN** 调用正常执行，返回成功

#### Scenario: 消息与观察工具不被计划拒绝

- **WHEN** 计划模式 active，Lead 调 `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`
- **THEN** 四者的结果都 MUST NOT 是 `DENIED_BY_PLAN`

## ADDED Requirements

### Requirement: `plan` 模式与三条硬拦

系统 SHALL 提供 `/plan` 与 `/plan off`，并以 `plan/mode` 记录状态（`/plan` 写 `{"active": true, "policy": "v1"}`，退出写 `{"active": false}`）；该事件 MUST 整值替换，`--resume` 与 `replay` MUST 从日志恢复。计划模式 active 时 SHALL 只硬拦 `subagent` / `team_spawn` / `team_stop`：结果词 `DENIED_BY_PLAN`、内容恰为「计划模式：先提交计划并获批准，再派生或终止执行体。」、副作用不发生。`write` / `edit` / `bash` / `memory` / `memory_write_topic` MUST NOT 因计划模式被拒；`exit_plan_mode` MUST NOT 被拦，SHALL 触发 `purpose="plan-review"` 的审批，只有批准 SHALL 置 `active:false`，拒绝或问不到人 SHALL 保持 active。

#### Scenario: 进入计划模式

- **WHEN** 用户输入 `/plan`
- **THEN** 日志新增 `plan/mode {"active": true, "policy": "v1"}`，`subagent` / `team_spawn` / `team_stop` 从下一步起被拒

#### Scenario: 计划期写工具走审批而不是计划拒绝

- **WHEN** 计划模式 active、`approval=ask`，模型调用 `write`
- **THEN** 日志出现一次 `approval/request`；批准后 `write` 是 `OK` 且文件写入，结果 MUST NOT 是 `DENIED_BY_PLAN`

#### Scenario: 计划期只读档位仍拒写

- **WHEN** 计划模式 active、`--sandbox read-only`，模型调用 `write`
- **THEN** 结果是 `DENIED_BY_FENCE`、围栏码 `SANDBOX_DENIES_WRITE`，不是 `DENIED_BY_PLAN`，文件未变

#### Scenario: 计划期 subagent 被拒

- **WHEN** 计划模式 active，模型调用 `subagent`
- **THEN** 结果是 `DENIED_BY_PLAN` 且内容是「计划模式：先提交计划并获批准，再派生或终止执行体。」，审批门零次询问，没有创建子会话日志

#### Scenario: 计划期团队编排工具被拒

- **WHEN** 计划模式 active，Lead 调 `team_spawn` 或 `team_stop`
- **THEN** 结果是 `DENIED_BY_PLAN` 且内容是「计划模式：先提交计划并获批准，再派生或终止执行体。」，roster 与子会话日志都不变

#### Scenario: `/plan off` 也写事件

- **WHEN** 计划模式 active，用户输入 `/plan off`
- **THEN** 日志新增 `plan/mode {"active": false}`

#### Scenario: 复核请求带正文

- **WHEN** 模型调用 `exit_plan_mode`，提交计划正文 P
- **THEN** 日志里 `approval/request` 的 payload 含 `purpose: "plan-review"` 与 `plan == P`

#### Scenario: 批准后恢复

- **WHEN** `exit_plan_mode` 的复核被批准，随后模型调用 `write`
- **THEN** 日志出现 `plan/mode {"active": false}`，`write` 按审批与档位判定并成功

#### Scenario: 拒绝保持计划模式

- **WHEN** 复核被拒绝
- **THEN** `plan/mode` 仍为 active，随后 `write` 仍按审批与档位判定（不被 `DENIED_BY_PLAN` 拒绝），`subagent` 仍返回 `DENIED_BY_PLAN`

#### Scenario: 问不到人保持计划模式

- **WHEN** `exit_plan_mode` 的复核返回 `UNAVAILABLE`
- **THEN** `plan/mode` 仍为 active，随后 `subagent` 仍返回 `DENIED_BY_PLAN`

#### Scenario: 回放相等

- **WHEN** 对含 `plan/mode` 进出的日志执行 `minihns replay`
- **THEN** 每个装配点逐点相等

#### Scenario: 恢复后状态一致

- **WHEN** 计划模式 active 时会话中断，随后 `--resume`
- **THEN** 计划模式仍为 active，下一次装配的提示段与中断前相同

### Requirement: 计划提示段由 `plan/mode` 推导

当装配点前缀折叠出的 `plan/mode.active` 为 true 且该事件的 `policy` 恰为 `"v1"`（`/plan` SHALL 写入该字面量）时，系统 SHALL 在受保护头部注入计划提示段；`active` 为 false 后 SHALL 在下一装配点移除。提示段 MUST 由日志前缀推导，MUST NOT 写进 `session/start`，MUST NOT 改变 `session/start.tools`。提示段文本 MUST 冻结；缺 `policy` 或值不是 `"v1"` 的旧日志 SHALL 折叠出与改动前逐字节相同的头部。

#### Scenario: 进入后下一步出现

- **WHEN** 日志写入 `plan/mode {"active": true, "policy": "v1"}` 后发生下一次装配
- **THEN** `context/assembled` 的 system 消息包含计划提示段

#### Scenario: 退出后下一步消失

- **WHEN** 日志随后写入 `plan/mode {"active": false}` 并发生下一次装配
- **THEN** 该装配的 system 消息不含计划提示段

#### Scenario: 工具目录不变

- **WHEN** 同一会话在计划模式内外各装配一次
- **THEN** `session/start.tools` 与两次请求的工具目录逐字相同

#### Scenario: 旧日志头部不变

- **WHEN** 对一条只有 `plan/mode {"active": true}`（无 `policy`）的改动前日志折叠
- **THEN** `header_fingerprint` 与不含计划段的头部相等

#### Scenario: 未知版本不注入

- **WHEN** `plan/mode` 的 `policy` 是 `v1` 之外的未知值
- **THEN** 不注入提示段，也不报错

### Requirement: 计划提示段的最小内容

计划提示段 MUST 至少包含六条：① 工具目录在两种模式下相同，写类工具仍可用，但受 approval、`read-only` 档位、工作区边界、写前必读 + CAS 与写作用域租约约束；② `exit_plan_mode` MUST 是该条回复里唯一且最后的工具调用；③ MUST NOT 用 `todo` 跟踪规划阶段；④ MUST 留在计划模式直到用户批准或用户自己切走；⑤ MUST NOT 把最终计划当普通回复贴出，也 MUST NOT 用散文或 `ask_user_question` 问「要不要继续」；⑥ MUST 优先复用既有功能与模式而不是新造机制。提示段 SHALL 还写明：人的对话式同意不算批准；复核不可用或被打断时留在计划模式并请人手动切换。

#### Scenario: 六条约束都在

- **WHEN** 读取计划模式下的 system 消息
- **THEN** 正文同时出现「工具目录」「唯一且最后」「不要用 todo」「留在计划模式直到用户批准」「不要把最终计划贴出来问要不要继续」「优先复用既有功能与模式」六处约束

#### Scenario: 提示段不得被追加段覆盖

- **WHEN** 会话同时有 `--append-system-prompt`
- **THEN** 计划提示段出现在追加段之前

### Requirement: 计划提示段可重放、可恢复

`replay` SHALL 在每个 `context/assembled` 装配点用该点之前的前缀重算出与之逐字节相等的 payload（含 `header_fingerprint`），`plan/mode` 的进出不影响该判据；`replay` MUST 报告至少一条 `verified seq=`，MUST NOT 在没有任何装配点时以 `no_context_assembled` 退 0 冒充通过；`--resume` SHALL 从日志恢复计划状态，并在下一次装配注入与中断前相同的提示段与指纹。

#### Scenario: 含进出的日志逐点相等

- **WHEN** 一次会话先 `/plan`、再 `exit_plan_mode` 批准退出，随后 `replay`
- **THEN** 退出码 0，没有 `REPLAY_MISMATCH`，输出至少一条 `verified seq=`，每个装配点逐点相等

#### Scenario: 恢复后段与指纹相同

- **WHEN** 计划模式 active 时中断，`--resume` 后发生下一次装配
- **THEN** 该装配的 `header_fingerprint` 与中断前最后一次装配相等

### Requirement: 计划模式只约束当前会话

计划模式 SHALL 只约束当前会话，MUST NOT 跨会话继承：`plan/mode` MUST NOT 写进子会话日志，子会话折叠的 `plan_active` 恒为 false；父会话进入计划模式 MUST NOT 改变已派生成员的派发判定，也 MUST NOT 使成员的写类调用被拒。子会话调用 `exit_plan_mode` 仍按其自身 `plan_active` 判定。

#### Scenario: 父进计划不约束已派生成员

- **WHEN** 父会话先 `team_spawn` 一名成员，再 `/plan`，成员随后调用 `write`
- **THEN** 成员的 `write` 按其自身档位与审批判定，MUST NOT 返回 `DENIED_BY_PLAN`

#### Scenario: 子会话日志没有计划状态

- **WHEN** 检查派生成员的会话日志
- **THEN** 日志里没有 `plan/mode`，折叠出的 `plan_active` 为 false

#### Scenario: 子会话不能开复核

- **WHEN** 成员调用 `exit_plan_mode`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不产生 `approval/request`
