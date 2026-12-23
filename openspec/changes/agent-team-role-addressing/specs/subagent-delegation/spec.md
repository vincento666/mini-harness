## ADDED Requirements

### Requirement: 成员的角色标签是进程内标签

`team_spawn` SHALL 接受可选 `role`，模式 SHALL 是 `^[a-z][a-z0-9_-]{0,31}$`；缺省 SHALL 结算为本次生效的 preset id，本次没有 preset 时结算为 `default`。结算后的标签 SHALL 只存在活条目上，MUST NOT 写入任何日志、`session/start`、`GET /sessions` 的十键或索引，宿主重启后 MUST NOT 存在。角色 MAY 重复，`name` 的唯一性与 `TEAM_NAME_TAKEN` MUST NOT 改变。`list_agents` 的成员行 SHALL 带加法键 `role_label`（结算值），Lead 的 `role_label` SHALL 是 `null`，既有 `AgentMember.role`（`lead` / `member`）MUST NOT 改变。

#### Scenario: 缺省标签取 preset

- **WHEN** Lead 调 `team_spawn(name="scout", task=…, preset="explorer")` 且不传 `role`
- **THEN** `list_agents` 里该成员的 `role_label` 是 `"explorer"`，`send_message(role="explorer", content=…)` 命中它

#### Scenario: 没有 preset 时缺省是 default

- **WHEN** 部署没有可用的 preset，Lead 调 `team_spawn(name="w1", task=…)` 且不传 `role`
- **THEN** 该成员的 `role_label` 是 `"default"`，`send_message(role="default")` 命中它

#### Scenario: 标签不落盘

- **WHEN** 建一个带 `role="worker"` 的成员，读它的 `session/start` 与 `GET /sessions` / `GET /sessions/{id}`
- **THEN** 该成员的 `session/start.payload` 键集不含角色字段，两条读面条目键集仍恰为十键，子日志字节与不传 `role` 时逐字节相同

#### Scenario: 非法标签是既有参数词

- **WHEN** Lead 调 `team_spawn(name="w1", task=…, role="Worker!")`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不创建子会话、不产生条目

#### Scenario: 角色可重复而名字不可

- **WHEN** 同一 Lead 先后建 `w1` 与 `w2`，两次都传 `role="worker"`，再建第三个成员仍用 `name="w1"`
- **THEN** 前两次都成功、两条 `role_label` 都是 `"worker"`；第三次是 `TEAM_NAME_TAKEN`

### Requirement: `default` 是保留角色值

`default` SHALL 是保留角色值：`[subagent.presets]` 里出现 id 为 `default` 的条目 SHALL 是装配期配置失败（`CONFIG_INVALID_VALUE`），MUST NOT 变成工具期结果词，MUST NOT 起会话。角色标签的其它取值 MUST NOT 受此限制。

#### Scenario: preset 与保留角色值重名被装配期拒绝

- **WHEN** 配置里有 `[subagent.presets.default]` 这一条（不论 `[subagent].preset` 缺省是否指向它）
- **THEN** 装配失败并给出 `CONFIG_INVALID_VALUE`，不起会话、没有 `list_agents` 可读；错误发生在装配期，与 `send_message` 的任何结果词无关

### Requirement: 角色选择是唯一确定性规则

`send_message(role=…)` 的候选集 SHALL 是发送方同一团队内、活条目、`role_label` 等于该值的成员，且 SHALL 排除发送方自己（`session_id == from_session_id` 的条目 MUST NOT 入选）；Lead MUST NOT 入选。顺序 SHALL 是活登记表插入序（spawn 成功顺序），MUST NOT 依赖状态排序或轮询先后。第一档 SHALL 取序里第一个 `status == idle` 且收件箱为空的实例；无第一档候选时第二档 SHALL 取同序第一个活实例；两档都在排除发送方之后的集合上判定。集合为空时 SHALL 返回 `TEAM_ROLE_UNKNOWN`——包括「只有发送方自己带这个标签」这一情形。选择 MUST NOT 写任何日志、MUST NOT 改变任何实例的状态。

#### Scenario: 两个 idle 落首个

- **WHEN** 同角色 `worker` 的 `w1`（先建）与 `w2` 都停在 `idle` 且收件箱为空，Lead 调 `send_message(role="worker", content="…")`
- **THEN** 结果是 `OK`，`meta.to_session_id` 是 `w1` 的 id；`w1` 的收件箱深度是 1、`w2` 是 0

#### Scenario: 唯一 idle 恰好是发送方时不投给自己

- **WHEN** 同角色 `worker` 的 `w1`（先建）停在 `idle` 且它就是发送方，`w2` 在 `running`，`w1` 调 `send_message(role="worker", content="…")`
- **THEN** 结果是 `OK`、`meta.to_session_id` 是 `w2` 的 id（档二：剔除 `w1` 后同序首个 live）；`w1` 的收件箱深度是 0；消息在 `w2` 的下一个轮边界成为 `user/message(source.kind="agent")`

#### Scenario: 并发双投不重复

- **WHEN** 同一批里两次 `send_message(role="worker", content=…)`，候选仍是两个 idle 且空的实例
- **THEN** 两条消息落在两个不同实例上，各自收件箱深度是 1，没有实例收到两条，也没有消息丢失

#### Scenario: 并发双投从不落到发送方

- **WHEN** 同角色 `worker` 的 `w1`（先建、`idle`）就是发送方，`w2` 在 `running`，`w1` 在同一批里连发两次 `send_message(role="worker", content=…)`
- **THEN** 两条都落 `w2`（各自走档二，`w2` 收件箱深度是 2、`w1` 是 0），没有一条回到发送方，也没有消息丢失

#### Scenario: 全忙时按同序排队

- **WHEN** `w1` 与 `w2` 都在 `running`，Lead 调 `send_message(role="worker", content="…")`
- **THEN** 结果是 `OK`、`meta.to_session_id` 是 `w1` 的 id，消息在 `w1` 本轮收尾后的下一个轮边界成为 `user/message(source.kind="agent")`

#### Scenario: 没有活实例的固定词

- **WHEN** 团队里没有任何活实例的 `role_label` 是 `"ghost"`，Lead 调 `send_message(role="ghost", content="…")`
- **THEN** 结果词恰为 `TEAM_ROLE_UNKNOWN`，收发双方日志的 `last_seq` 与字节都不变，没有任何收件箱变化

#### Scenario: 已收尾的成员不算候选

- **WHEN** 唯一带 `role="worker"` 的成员已被 `team_stop` 收尾，Lead 再调 `send_message(role="worker", content="…")`
- **THEN** 结果是 `TEAM_ROLE_UNKNOWN`，该成员的子日志不新增记录

### Requirement: 角色投递沿用既有投递形状与单写者

命中实例时 SHALL 返回 `OK`，`meta` SHALL 含 `to_session_id`、`to_name`、`role`；按 `to` 投递的 `meta` MUST NOT 因此改变。消息 SHALL 经既有 `deliver_to_session` 进接收方 Inbox 并 MUST NOT 写任何日志；接收方 SHALL 在自己的轮边界把它写成 `user/message(source.kind="agent")`。队列满 SHALL 仍是 `TEAM_QUEUE_FULL`。本能力 MUST NOT 新增 durable 事件、MUST NOT 改 `protocol`（保持 `1`）、MUST NOT 改 `GET /sessions` 十键。

#### Scenario: 投递返回三键

- **WHEN** 一条按角色寻址的消息命中成员 `w1`
- **THEN** `tool/result.outcome` 是 `OK`，`meta` 恰含 `to_session_id`（`w1` 的 id）、`to_name`（`"w1"`）、`role`（`"worker"`），正文写明解析到的实例

#### Scenario: 投递前后日志逐字节不变

- **WHEN** 在接收方开轮之前采样双方日志，投递一条按角色寻址的消息，再采样一次
- **THEN** 两次采样的字节（`sha256`）与 `replay` 输出逐字节相同，两个日志的 `last_seq` 都不变

#### Scenario: 接收方是唯一写者

- **WHEN** 接收方在下一个轮边界取走这条消息并开轮
- **THEN** `user/message` 与 `turn/start` 由接收方自己的日志写出、`seq` 连续无跳号；发送方日志只有自己的 `tool/call` 与 `tool/result` 两条

#### Scenario: 队列满仍是既有词

- **WHEN** 被选中的实例收件箱已有 64 条，再投一条按角色寻址的消息
- **THEN** 结果是既有的 `TEAM_QUEUE_FULL`，已有 64 条一条不丢
