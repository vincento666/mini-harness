# Spec Delta

## MODIFIED Requirements

### Requirement: 会话列表与状态

`GET /sessions` SHALL 返回本进程持有的会话列表，每项含 `session_id`、`title`、`status`（`idle` / `running` / `ended`）、`workspace`、`created_at`、`last_seq`、`turns`、`parent_session_id` 与 `depth`；根会话的 `parent_session_id` SHALL 是 `null`、`depth` 是 `0`。`GET /sessions/{id}` SHALL 返回同一形状的一条；未知 id SHALL 是 `404`。列表 MUST NOT 返回密钥或 `Authorization` 内容；`title` 是用户内容回显，不属于这条约束的对象。

`title` MUST 是非空字符串，按以下顺序派生：① 首条**人类** `user/message.payload.content`（`payload.source` 是对象且 `kind == "user"`，或缺少 `source` 的旧日志；`workspace-instructions` / `skill-catalog` 注入与 `source.kind == "goal"` 的目标轮次消息 MUST NOT 参与）；② 若该首条消息是技能命令展开的 `<skill_content …>` 正文，SHALL 改取此前最近一条 `command/run.payload.raw_input`；③ `session/start.payload.prompt`；④ `session_id` 前 8 位。每个候选 SHALL 把任意空白（含换行）折叠为单个空格并去首尾空白，折叠后为空 SHALL 跳过；结果超过 80 个码点 SHALL 截为前 80 个码点并追加 `…`（不保证字素簇完整）。

活会话在首条消息被接受前 SHALL 回落兜底值（`session_id` 前 8 位），首条消息被接受后 SHALL 固定为该消息（或技能命令 `raw_input`）的派生标题且此后 MUST NOT 改变；被拒绝的消息 MUST NOT 改变标题或占用首条消息名额。已结束会话与子会话的标题 SHALL 在索引扫描 / 子会话登记时从日志派生，同一日志重算结果 SHALL 相同。标题 MUST NOT 写入日志、新增事件或落盘。`title` SHALL 出现在所有复用会话视图的响应中，包括列表、详情、resume 与 delete。

由 `subagent` 创建的子会话 SHALL 在收尾时出现在列表里（`status` 为 `ended`、`parent_session_id` 是父会话、`depth` 是父的 `depth + 1`），`GET /sessions/{id}` SHALL 能查到它。父会话的 `GET /sessions/{id}/events` MUST NOT 转发子会话的事件。

#### Scenario: 新会话的标题是 id 前 8 位

- **WHEN** 创建一个会话但还没有发消息，`GET /sessions` 与 `GET /sessions/{id}`
- **THEN** 两处的 `title` 都等于 `session_id` 的前 8 个字符

#### Scenario: 首条用户消息生成标题

- **WHEN** 会话收到首条内容为 `"  帮我\n修一下   这个 bug  "` 的消息
- **THEN** `GET /sessions` 里该会话的 `title` 是 `"帮我 修一下 这个 bug"`

#### Scenario: 标题按码点截断

- **WHEN** 首条消息折叠空白后恰好 80 个码点，另一会话的首条消息折叠后有 81 个码点
- **THEN** 前者 `title` 原样（长度 80）；后者 `title` 是前 80 个码点加 `…`，长度为 81

#### Scenario: 第二条消息不覆盖标题

- **WHEN** 会话已有首条消息（包括首条摘要恰好等于 `session_id` 前 8 位的边界），再发一条不同的消息并等它跑完
- **THEN** `title` 仍是首条消息的摘要

#### Scenario: 空消息不占用标题

- **WHEN** 新会话先收到空串 / 纯空白消息（400），再收到内容为 `"真正的任务"` 的消息
- **THEN** `title` 是 `"真正的任务"`，不是 id 前 8 位

#### Scenario: 注入消息不生成标题

- **WHEN** 日志里只有 `workspace-instructions` / `skill-catalog` 注入或 `source.kind == "goal"` 的消息，`session/start.prompt` 为空，host 重启后 `GET /sessions`
- **THEN** 该会话的 `title` 是 `session_id` 前 8 位

#### Scenario: 技能命令取 raw_input

- **WHEN** 新会话通过 `POST /sessions/{id}/commands` 调用技能 `review`，指令为 `检查一下`
- **THEN** `title` 是 `/review 检查一下`，不是 `<skill_content` 开头的正文

#### Scenario: run 会话从开场提示派生标题

- **WHEN** 用 `run --provider mock` 创建一个带 `session/start.prompt` 的已结束会话，
  host 用同一 `--session-dir` 启动后 `GET /sessions`
- **THEN** 该会话的 `title` 等于 prompt 折叠空白并截断后的文本；纯空白 prompt 的会话回落 `session_id` 前 8 位

#### Scenario: 子会话标题是委派任务

- **WHEN** 子代理完成并出现在 `GET /sessions`
- **THEN** 该子会话的 `title` 等于委派任务正文的折叠截断结果，不是 `session_id` 前 8 位

#### Scenario: 列表与详情标题一致

- **WHEN** 对同一会话分别请求 `GET /sessions` 与 `GET /sessions/{id}`
- **THEN** 两处的 `title` 相等，其余八个字段与改动前逐点相同
