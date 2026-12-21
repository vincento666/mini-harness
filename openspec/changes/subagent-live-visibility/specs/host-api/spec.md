## MODIFIED Requirements

### Requirement: 事件流是日志的逐行镜像

`GET /sessions/{id}/events` SHALL 是 SSE：每个 durable 帧的 `id` 是该记录的 `seq`、`event` 是类型、`data` 是整行记录的 JSON；游标来自 `?from=` 或 `Last-Event-ID`，`0` 合法、负数与非整数是 `400`；`?snapshot=1` 时 SHALL 先发一帧 `event: snapshot`（含 `session_id`、`status`、`last_seq` 与折叠后的 `messages`），随后从 `last_seq + 1` 继续送 durable 帧。snapshot MUST NOT 补发 `last_seq` 之前的 `assistant/chunk`，也不承诺当前未完成步骤的过程；要从断点看过程，客户端 SHALL 用 `?from=` / `Last-Event-ID`。流式会话 SHALL 把每个 chunk 写成 `assistant/chunk` 记录并按 durable 帧送出（`id` 是 `seq`、`data` 是整行 JSON、参与游标与重连补帧）。H2 的 `model/delta` / `reasoning/delta` SHALL 继续作为无 `id` 的 live 兼容帧送出：`model/delta` 的 `data` 是 `{step_id, index, text}`，`reasoning/delta` 是 `{step_id, index, text, kind:"reasoning"}`；它们 MUST NOT 落日志、MUST NOT 参与游标、MUST NOT 在重连时重放。P3 起 MUST NOT 再送 `event: model/chunk`。写 durable 记录之前 SHALL 先写完已排队的兼容 delta 帧。

增量的单位是**步**（一次模型往返），不是轮：`step_id` 与同一步 durable `model/response` 载荷里的 `step_id` 同值。旧键 `turn_id` MUST NOT 再出现。

**运行中子会话**：`GET /sessions/{id}/events` SHALL 对**正在运行的子会话**返回 `200` 的 SSE，帧集 MUST 只含该子会话日志里的 durable 记录（`id` = `seq`、`data` = 整行 JSON），游标与 `?snapshot=1` 语义与根会话相同（`snapshot` 帧的 `status` SHALL 是 `running`）。这条流 MUST NOT 送 `model/delta`、`reasoning/delta` 或 `assistant/chunk`（子会话不装 `SessionStream`），MUST NOT 追加任何记录、MUST NOT 激活子会话。子会话收尾（正常 / 内核失败 / 父轮取消）后，宿主 SHALL 向该子会话的在连流发 `stream/end`，`data.reason` SHALL 是 `session_ended`；此后同 id 的 `GET /sessions/{id}/events` SHALL 回到 `404`，客户端 SHALL 改用 `GET /sessions/{id}/history/events`。子日志读不出时 SHALL 发 `stream/end{reason:"error", code:"LOG_UNREADABLE"}`。`GET /sessions/{id}/history/events` 与 `GET /sessions/{id}/projections/*` 对运行中子会话 SHALL 仍返回 `404 SESSION_NOT_FOUND`。

#### Scenario: 帧与日志逐字段相等

- **WHEN** 一次流式 host 会话跑完，客户端从 0 读到收尾
- **THEN** 每个 durable 帧（含 `assistant/chunk`）的 `event` 与 `data` 分别等于对应日志记录的 `type` 与整行 JSON，`id` 等于 `seq`

#### Scenario: chunk 只在日志与 durable 帧里出现一次

- **WHEN** 一次流式 host 会话产生正文增量
- **THEN** 日志里每个 chunk 恰好一条 `assistant/chunk`，SSE 里恰好一个同 `seq` 的 durable 帧，且没有与之重复的 `model/chunk` 帧

#### Scenario: 兼容帧无 id

- **WHEN** 客户端收到 `model/delta` 或 `reasoning/delta`
- **THEN** 帧不带 `id`，日志里没有对应记录

#### Scenario: 运行中子会话可以直播

- **WHEN** 父轮还在跑、子会话已写出若干记录，`GET /sessions/{id}/events?snapshot=1`
- **THEN** 首帧是 `snapshot` 且 `status` 是 `running`、`last_seq` 与该子会话日志一致；随后收到子会话的 durable 帧，每帧 `id` 等于 `data.seq`、`data.session_id` 等于子会话 id

#### Scenario: 子会话直播没有增量帧

- **WHEN** 订阅一个运行中子会话直到它收尾
- **THEN** 流里没有 `model/delta`、`reasoning/delta`、`assistant/chunk` 帧；该子日志里也没有 `assistant/chunk` 记录

#### Scenario: 收尾以 stream/end 收口

- **WHEN** 在连的客户端等到子会话写完 `session/end`
- **THEN** 收到 `stream/end` 且 `data.reason` 是 `session_ended`；随后 `GET /sessions/{id}/events` 是 404，`GET /sessions/{id}/history/events?from=0` 能读到整份日志，`GET /sessions` 里同一条是 `ended`

#### Scenario: 查询不激活也不写子日志

- **WHEN** 对运行中子会话连续建立两次 `/events` 连接
- **THEN** 子日志字节在查询前后不变，`last_seq` 的增长只来自子会话自己写的记录，`protocol` 仍 `1`

### Requirement: 会话列表与状态

`GET /sessions` SHALL 返回本进程持有的会话列表，每项含 `session_id`、`title`、`status`（`idle` / `running` / `ended`）、`workspace`、`created_at`、`last_seq`、`turns`、`parent_session_id`、`depth` 与 `parent_tool_call_id`（十键）；根会话的 `parent_session_id` SHALL 是 `null`、`depth` 是 `0`、`parent_tool_call_id` 是 `null`。`parent_tool_call_id` SHALL 是派生出该子会话的那次父 `tool/call` 的 id，根会话没有这次调用（C-03 的加字段：既有九键的名称与语义不变）。列表 SHALL 覆盖三处来源——本进程持有的根会话、磁盘索引里已收尾的会话、**正在运行的子会话**（见「运行中子会话的活登记」与「活登记不占根会话配额」）；同一 `session_id` MUST 在列表里只出现一次。`GET /sessions/{id}` SHALL 返回同一形状的一条，按同一来源顺序解析；未知 id SHALL 是 `404`。列表 MUST NOT 返回密钥或 `Authorization` 内容；`title` 是用户内容回显，不属于这条约束的对象。

`title` MUST 是非空字符串，按以下顺序派生：① 首条**人类** `user/message.payload.content`（`payload.source` 是对象且 `kind == "user"`，或缺少 `source` 的旧日志；`workspace-instructions` / `skill-catalog` 注入与 `source.kind == "goal"` 的目标轮次消息 MUST NOT 参与）；② 若该首条消息是技能命令展开的 `<skill_content …>` 正文，SHALL 改取此前最近一条 `command/run.payload.raw_input`；③ `session/start.payload.prompt`；④ `session_id` 前 8 位。每个候选 SHALL 把任意空白（含换行）折叠为单个空格并去首尾空白，折叠后为空 SHALL 跳过；结果超过 80 个码点 SHALL 截为前 80 个码点并追加 `…`（不保证字素簇完整）。

活会话在首条消息被接受前 SHALL 回落兜底值（`session_id` 前 8 位），首条消息被接受后 SHALL 固定为该消息（或技能命令 `raw_input`）的派生标题且此后 MUST NOT 改变；被拒绝的消息 MUST NOT 改变标题或占用首条消息名额。已结束会话与子会话的标题 SHALL 在索引扫描 / 子会话登记时从日志派生，同一日志重算结果 SHALL 相同。标题 MUST NOT 写入日志、新增事件或落盘。`title` SHALL 出现在所有复用会话视图的响应中，包括列表、详情、resume 与 delete。

由 `subagent` 创建的子会话 SHALL 在**派发成功后即刻**出现在列表里（`status` 为 `running`、`parent_session_id` 是父会话、`depth` 是父的 `depth + 1`），MUST NOT 等它收尾才出现；收尾（正常 / 失败 / 父轮取消）之后同一条 SHALL 变为 `status == "ended"` 且 MUST NOT 在列表里重复出现。`GET /sessions/{id}` SHALL 能查到运行中与已收尾的子会话。父会话的 `GET /sessions/{id}/events` SHALL 只镜像父日志：帧集 MUST 只含父日志自己的 durable 记录，MUST NOT 转发子会话的事件或帧；父自己的 `tool/result` 正文或 `context/assembled` 载荷里出现子会话 id 不算转发。

`turns` SHALL 是该会话日志里 `turn/start` 记录的条数，现算：运行中的子会话 MUST NOT 恒为 `0`，它 SHALL 随着子会话开新一轮而增长；同一会话在运行中与收尾后的取值口径 SHALL 相同（都按同一日志计数，收尾不清零）。

子会话的 `created_at` SHALL 在运行中与收尾后取**同一个值**（UAT O1：它是公开排序键）：来源是子日志首条记录的 `ts`；首条记录尚未写出时 SHALL 用派发时刻兜底，写出之后 MUST 改用该记录的 `ts`，索引登记 MUST 用同一来源。

#### Scenario: 子会话 running 与 ended 的 created_at 相同

- **WHEN** 一个子会话已经写出首条记录，先 `GET /sessions/{id}` 采样，收尾后再 `GET /sessions` / `GET /sessions/{id}`
- **THEN** 两次的 `created_at` 相等，且等于子日志首条记录的 `ts`

#### Scenario: 列表能看见刚开的会话

- **WHEN** 创建两个会话后 `GET /sessions`
- **THEN** 返回两条，`status` 与 `last_seq` 与各自日志一致

#### Scenario: 子会话带父子字段

- **WHEN** 一个子代理完成（或被取消）之后 `GET /sessions`
- **THEN** 列表里有那条子会话，`parent_session_id` 是父会话 id、`depth` 是 `1`、`status` 是 `ended`

#### Scenario: 子会话运行中就在列表里

- **WHEN** 父会话派发了一个仍在跑的子会话，父轮尚未结束，`GET /sessions`
- **THEN** 列表里已有那条子会话，`status` 是 `running`、`parent_session_id` 是父、`depth` 是 `1`；父轮结束后同一条变 `ended`，`session_id` 在列表里只出现一次

#### Scenario: 父流不转发子流

- **WHEN** 订阅父会话的事件流，同时它的子代理在跑
- **THEN** 流里只有父会话自己的记录（只镜像父日志）：没有子会话的 `session/start`，没有任何子会话的事件帧；父自身的帧可以携带 `child_session_id` 引用（父 `tool/result` 的内容与结构化回执、`context/assembled`、父模型对子会话的复述都算父的记录），MUST NOT 据此判为转发子流

#### Scenario: 父日志正文含子 id 不算转发

- **WHEN** 父会话的 `tool/result` 正文或 `context/assembled` 载荷里出现子会话 id，同时它的子代理在跑，订阅父会话事件流
- **THEN** 这些帧照常出现（它们属于父日志）；流里仍没有 `session_id` 等于子会话的帧或记录

#### Scenario: 运行中子会话的 turns 是活的

- **WHEN** 一个运行中子会话开了新一轮，前后两次 `GET /sessions/{id}`
- **THEN** 后一次的 `turns` 大于前一次，且等于该子日志里 `turn/start` 的条数；`last_seq` 同样只被子会话自己的写入推高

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

- **WHEN** 子代理正在运行或已完成，出现在 `GET /sessions`
- **THEN** 该子会话的 `title` 等于委派任务正文的折叠截断结果，不是 `session_id` 前 8 位

#### Scenario: 列表与详情标题一致

- **WHEN** 对同一会话分别请求 `GET /sessions` 与 `GET /sessions/{id}`
- **THEN** 两处的 `title` 相等，其余八个字段与改动前逐点相同

### Requirement: 运行中子会话的活登记

宿主 SHALL 在子会话**派发成功**时把它登记进进程内活登记表，登记 MUST 发生在子会话开始跑之前，且 MUST NOT 要求子会话先写出 `session/start`。条目 SHALL 与列表条目同形（十键，见「会话列表与状态」），`status` 在运行期间恒为 `running`，`turns` SHALL 按「会话列表与状态」的现算口径给出（不再恒 `0`），`last_seq` SHALL 现算。

`parent_tool_call_id`（父会话里那次 `tool/call` 的 id）SHALL 由宿主在进程内持有并**在 `GET /sessions` 与 `GET /sessions/{id}` 上返回**（C-03 起读面是十键，根会话该键为 `null`）；收尾时同一条 SHALL 从活登记表交接到磁盘索引条目，`parent_tool_call_id` MUST NOT 在这一步丢失。

活登记 MUST NOT 落盘、MUST NOT 追加任何 durable 记录、MUST NOT 新增事件类型；查询运行中子会话 MUST NOT 激活它、MUST NOT 写入它的日志，`protocol` SHALL 保持 `1`。

#### Scenario: 派发后未写出 session/start 也可查

- **WHEN** 子会话已派发但尚未写出 `session/start`，立刻 `GET /sessions/{id}`
- **THEN** 返回 200，`status` 是 `running`、`title` 是委派任务正文的折叠截断、`last_seq` 是 `-1`、`turns` 是 `0`

#### Scenario: 查询不写日志

- **WHEN** 对一个运行中子会话连续两次 `GET /sessions/{id}`
- **THEN** 两次的 `last_seq` 差额只来自子会话自己写的记录，查询本身没有追加任何记录，事件类型集合不变

#### Scenario: 运行中子会话的读面是十键

- **WHEN** 一个子会话正在跑，`GET /sessions` 与 `GET /sessions/{id}`
- **THEN** 列表条目与详情条目的键集合都恰为 `session_id`、`title`、`status`、`workspace`、`created_at`、`last_seq`、`turns`、`parent_session_id`、`depth`、`parent_tool_call_id` 十个；根会话的 `parent_tool_call_id` 是 `null`
