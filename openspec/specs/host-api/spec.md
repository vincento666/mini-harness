# host-api Specification

## Purpose
定义常驻宿主服务的外部契约：一个服务进程如何开会话、收发消息、取消一轮、应答审批、列出与关闭会话，以及事件流、鉴权、错误信封与资源上限。它是 UI 壳与内核之间的运行时边界，不是 CLI 的另一个模式。

## Requirements

### Requirement: 宿主是常驻多会话服务

系统 SHALL 提供 `minihns host --http`：一个进程常驻、可同时持有多个会话，服务生命周期 MUST NOT 绑定单个会话的收尾；`serve` 的一次性语义 MUST NOT 改变。绑定失败或启动期参数错误 SHALL 以退出码 2 结束且不创建会话日志。

#### Scenario: 服务比会话活得久

- **WHEN** 启动 `minihns host --http` 并在一个会话收尾后继续请求 `GET /health`
- **THEN** 服务仍在运行，`GET /sessions` 仍能列出该会话

#### Scenario: 绑定失败不建日志

- **WHEN** `--port` 已被占用时启动 host
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，会话目录里没有新日志

### Requirement: 创建会话记录宿主入口

`POST /sessions` SHALL 用请求体里的设置创建会话，写一条 `session/start`，其 `entry` 为 `host`、`prompt` 为空串，并返回 `201` 与 `{session_id, cursor}`；设置非法、缺必需项或配置失败 SHALL 是 `400` 且不创建日志，鉴权失败 SHALL 是 `401`。请求体 SHALL 只接受 `workspace` / `provider_id` / `provider` / `fixture` / `base_url` / `model` / `api_key_env` / `proxy` / `append_system_prompt` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` 这些键；`provider_id` 引用宿主侧 provider 记录（见「模型服务与 token 由宿主持有」），与 `provider` / `base_url` / `model` / `api_key_env` 同时出现 SHALL 是 `400`；`session_id` 与其它未知键 SHALL 是 `400 INVALID_ARGUMENT`、`detail` 指出该键，且 MUST NOT 创建日志——会话 id 只由宿主生成，客户端 MUST NOT 指定。

#### Scenario: 创建一个空闲会话

- **WHEN** 带 Bearer token 向 `POST /sessions` 发送 `{"workspace": "<dir>", "provider": "mock", "fixture": "<f>"}`
- **THEN** 返回 201，`session_id` 是 32 位小写十六进制，日志第一条是 `session/start`、`entry` 为 `host`、`prompt` 为空串

#### Scenario: 缺密钥不建日志

- **WHEN** 请求体选 `deepseek` 且 `DEEPSEEK_API_KEY` 未设
- **THEN** 返回 400，`error.code` 为 `INVALID_ARGUMENT`，会话目录里没有新日志

#### Scenario: 客户端不能指定 session_id

- **WHEN** 带 Bearer token 向 `POST /sessions` 发送 `{"session_id": "<32 位十六进制>"}`
- **THEN** 返回 400，`error.code` 为 `INVALID_ARGUMENT`，`detail` 指出 `session_id` 不是可接受的设置；会话目录里没有新日志，`GET /health` 的 `protocol` 仍是 `1`

### Requirement: 模型服务与 token 由宿主持有

宿主 SHALL 提供 `GET /providers`、`POST /providers`、`DELETE /providers/{id}`、`POST /providers/{id}/models`、`POST /providers/{id}/default`，全部与 `protocol` 1 的既有端点同源同鉴权；它们是 `protocol` 1 的**追加**能力，MUST NOT 改变既有端点形状。`GET /providers` SHALL 返回 `{providers, default_provider_id}`，每条只含 `id` / `mode` / `preset` / `provider` / `base_url` / `model` / `proxy` / `has_token` / `default`，MUST NOT 出现 token 或任何派生物。`POST /providers` SHALL 接受 `mode` 为 `preset` 或 `custom`：预设只认 `deepseek` / `openai` / `openrouter` 且 `base_url` 由宿主写死；自定义要求非空 `base_url` 与 `model`；未知键或非法值 SHALL 是 `400 INVALID_ARGUMENT`。`id` 省略是新增、给了就同 id 覆盖且旧 token 随之被替换（请求体没有再给 token 时 SHALL 沿用同 id 的旧值）。记录 SHALL 只落宿主配置目录的 `providers.json`（POSIX `~/.config/minihns/`、Windows `%APPDATA%/minihns`，`MINIHNS_CONFIG_DIR` 可覆盖），文件 SHALL 是 0600、目录 0700；token MUST NOT 进日志、MUST NOT 进任何响应。`DELETE` SHALL 连记录与 token 一起删掉，删的是默认时 `default_provider_id` 清空，未知 id 是 `404 PROVIDER_NOT_FOUND`。`POST /providers/{id}/models` SHALL 用记录里的 token 拉 `{base_url}/models`：成功回端点模型列表且 `source` 为 `remote`（当前模型不在列表里时 SHALL 改成列表第一条）；失败 SHALL 回静态列表、`source` 为 `static`、`detail` 说明原因，状态仍是 `200`，MUST NOT 阻断保存。`POST /providers/{id}/default` SHALL 把该记录设为默认，带 `model` 时同时改它的默认模型。创建会话时 `provider_id` SHALL 由宿主解析成记录并用记录里的端点与 token 装配（token 经进程内环境变量交给适配器），请求体与日志里 MUST NOT 出现原始 token。

#### Scenario: 预设保存 token 只在宿主

- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 返回 201，`provider.has_token` 为 `true` 且响应里没有 token；`providers.json` 权限 0600 且含该 token

#### Scenario: 模型列表用宿主 token

- **WHEN** 对一条自定义 provider 调 `POST /providers/{id}/models`
- **THEN** 宿主带记录里的 token 请求 `{base_url}/models`，响应 `source` 为 `remote`、`models` 是端点返回的名字

#### Scenario: 拉不到列表回落静态

- **WHEN** 端点的 `/models` 超时或回非 200
- **THEN** 仍是 200，`source` 为 `static`、`models` 非空、`detail` 说明原因；记录本身不变

#### Scenario: 删除清掉凭据

- **WHEN** `DELETE /providers/{id}` 删一条有 token 的记录
- **THEN** 返回 200，`providers.json` 里不再有该记录与 token；再 `GET /providers` 看不到它

#### Scenario: 会话引用 provider 不带原始 token

- **WHEN** `POST /sessions` 的请求体是 `{"provider_id": "<id>", ...}`
- **THEN** 返回 201，日志与响应里都没有记录里的 token；请求体同时给 `provider` / `base_url` 等字段时是 400

#### Scenario: 未知 provider 是 404

- **WHEN** 对不存在的 id 调 `DELETE`、`/models` 或 `/default`，或创建会话时引用它
- **THEN** 分别是 `404 PROVIDER_NOT_FOUND`；创建会话是 400 `INVALID_ARGUMENT` 且不建日志

### Requirement: danger-full-access 要服务器显式允许

宿主 SHALL 拒绝请求体里 `sandbox` 为 `danger-full-access` 的会话创建，除非启动时给了 `--allow-danger-full-access`；拒绝 SHALL 是 `400`、`error.code` 为 `INVALID_ARGUMENT`，且不创建日志。

#### Scenario: 未允许时拒绝

- **WHEN** 服务器没有 `--allow-danger-full-access`，`POST /sessions` 的请求体写 `"sandbox": "danger-full-access"`
- **THEN** 返回 400，会话目录里没有新日志

#### Scenario: 允许后创建

- **WHEN** 服务器启动时给了 `--allow-danger-full-access`，同一请求
- **THEN** 返回 201，`session/start` 的 `sandbox` 为 `danger-full-access`

### Requirement: auto 审批要服务器显式允许

宿主 SHALL 拒绝请求体里 `approval` 为 `auto` 的会话创建，除非启动时给了 `--allow-auto-approval`；拒绝 SHALL 是 `400`、`error.code` 为 `INVALID_ARGUMENT`，且不创建日志；允许后**该会话在 `approval` 为 `auto` 的轮里**，`write` / `edit` MUST NOT 产生 `approval/request` 或 `approval/response`。会话内可以把 `approval` 从 `ask` 切到 `auto` 或反向切回（见「会话内权限切换端点」）；每次切换 MUST 同样受启动开关约束，切回 `ask` 后新轮恢复逐次提问。

#### Scenario: 未允许时拒绝

- **WHEN** 服务器没有 `--allow-auto-approval`，`POST /sessions` 的请求体写 `"approval": "auto"`
- **THEN** 返回 400，会话目录里没有新日志

#### Scenario: 允许后不产生审批记录

- **WHEN** 服务器给了 `--allow-auto-approval`，同一请求创建会话并让它 `write`
- **THEN** `write` 直接 `OK`，日志里没有任何 `approval/*` 记录

#### Scenario: 切回询问后恢复审批

- **WHEN** 一个 `approval=auto` 的会话在会话内切回 `ask`，下一条消息里的 `write` 会改动文件
- **THEN** 该轮出现 `approval/request`，未应答时按既有超时路径收尾；切换前的轮没有新增 `approval/*`

### Requirement: 消息开一轮，轮进行中排队

`POST /sessions/{id}/messages` SHALL 在会话空闲时开一轮、写 `user/message` 并返回 `202`；轮进行中再发 SHALL 进入深度为 1 的队列并返回 `202` 与 `queued: true`；队列已满 SHALL 返回 `429 SESSION_BUSY`；空消息 SHALL 返回 `400`。同一会话同一时刻 MUST NOT 有两轮在跑。

轮收尾后，只要队列非空，SHALL 先开会话队列里的下一条人类消息；队列为空且目标 `active`、已武装、还有轮次额度时，SHALL 自动开下一 goal 轮。也就是说 host 与 `chat` / `run` 共用同一套轮后收尾（见 `turn-loop` 的「轮后收尾只有一份实现」）；host MUST NOT 只执行 `/goal` 命令而不驱动轮次。

#### Scenario: 第二句在轮进行中排队

- **WHEN** 第一句已经让轮跑起来，立刻再 POST 一句
- **THEN** 第二次返回 202 且 `queued` 为 true，第一轮收尾后第二句自动开下一轮，日志里两条 `user/message` 的先后与请求一致

#### Scenario: 队列已满

- **WHEN** 已有一轮在跑、队列里已有一句，再 POST 第三句
- **THEN** 第三次返回 429

#### Scenario: host 自动续跑目标轮次

- **WHEN** 人类轮里的模型调用 `create_goal` 建了一个上限为 2 的目标，该人类轮正常收尾
- **THEN** 不需要再来一条 `POST /messages`：日志里出现 goal 来源的 `user/message` 与新的轮，跑满两轮后落 `blocked{round-limit}`

#### Scenario: 人话先于自动轮次

- **WHEN** 一个 goal 轮次正在跑，客户端 POST 了一条人类消息；该轮次正常收尾
- **THEN** 队列里的消息先开人类轮；它收尾之后才出现下一 goal 轮

#### Scenario: 回答未决问题

- **WHEN** 一个 goal 轮次因 `ask_user` 超时以未决问题收尾
- **THEN** 会话回到 `idle`、目标仍 `active`；下一次 POST 的消息开一个人类轮，收尾后自动接下一 goal 轮，`rounds_started` 不因人类轮推进

#### Scenario: 命令面 resume 立刻驱动

- **WHEN** 会话空闲、目标 `paused`，客户端 POST `/commands` 执行 `/goal resume`
- **THEN** 响应 `ok` 为真后立刻出现 `turn/start` 与 `source.round == rounds_started + 1` 的 goal 消息，不需要再 POST `/messages`

### Requirement: 取消只结束当前轮

`POST /sessions/{id}/cancel` SHALL 只取消当前正在跑的轮：日志写 `error/abort`、`step/end(ABORTED)`、`turn/end(ABORTED)`，会话回到空闲并返回 `202`；没有轮在跑时 SHALL 是 `200` 且不写任何记录；会话 MUST NOT 因此结束。取消 MUST NOT 清空队列：队列里的下一条在轮收尾后照常开新轮。

#### Scenario: 取消后会话还能继续

- **WHEN** 轮进行中 POST cancel，等它收尾后再 POST 一条消息
- **THEN** 取消轮以 `ABORTED` 收尾，第二条消息正常开新轮并跑完

#### Scenario: 取消不清空已排队的消息

- **WHEN** 轮进行中已经排了一条消息，然后 cancel
- **THEN** 当前轮以 `ABORTED` 收尾，排队的那条随后开新轮，日志里两条 `user/message` 都在

### Requirement: 审批应答是 HTTP 回程

`POST /sessions/{id}/approvals/{tool_call_id}` SHALL 用请求体的 `decision`（`approve` 或 `deny`）回答该会话里正在等待的审批，并让内核写 `approval/response`（`APPROVED` / `DENIED`；超时路径写 `UNAVAILABLE`）；未知或已失效的 `tool_call_id` SHALL 是 `404`；等待超过宿主配置的审批超时 SHALL 以 `APPROVAL_UNAVAILABLE` 塌成拒绝结果（`approval/response.decision` 为 `UNAVAILABLE`、工具结果为 `DENIED_BY_APPROVAL`、`error/fence.code` 为 `APPROVAL_UNAVAILABLE`）。超时 SHALL 来自启动配置 `--approval-timeout`：缺省 `300` 秒；`0` 表示无限等待（MUST NOT 在 300 秒或任何固定时刻自动塌成拒绝）；`> 0` 时按该秒数超时。host 的审批 MUST NOT 读 stdin。

问答门 `POST /sessions/{id}/questions/{question_id}` SHALL 使用同一启动配置：超时塌成 `None`（未决问题），`0` 表示无限等待。

#### Scenario: 批准一次写

- **WHEN** 轮因 `write` 停在审批上，POST 该 `tool_call_id` 且 `decision` 为 `approve`
- **THEN** 返回 200，日志写 `approval/response(APPROVED)`，随后该 `tool/result` 为 `OK`

#### Scenario: 拒绝一次写

- **WHEN** 同一形状的请求 `decision` 为 `deny`
- **THEN** 日志写 `approval/response(DENIED)`，该调用是 `DENIED_BY_APPROVAL`，轮以 `FENCE_DENIED` 收尾

#### Scenario: 有界超时不自动批准

- **WHEN** 以 `--approval-timeout 5` 启动 host，轮因 `write` 停在审批上且无人应答
- **THEN** 约 5 秒后日志写 `approval/response(decision: UNAVAILABLE)`，该调用是 `DENIED_BY_APPROVAL`，`error/fence.code` 为 `APPROVAL_UNAVAILABLE`，日志没有 `approval/response(APPROVED)`

#### Scenario: 零表示无限等待

- **WHEN** 以 `--approval-timeout 0` 启动 host，轮因 `write` 停在审批上，超过 300 秒仍无人应答
- **THEN** 该轮仍在等审批；等待期间第一条额外消息返回 `202` 且 `queued` 为 true，第二条额外消息返回 429 `SESSION_BUSY`；随后 POST `cancel` 让等待塌成 `UNAVAILABLE`，已排队的消息在轮收尾后开新轮

#### Scenario: 零配置下应答仍然生效

- **WHEN** 以 `--approval-timeout 0` 启动 host，轮停在审批上，稍后 POST `decision` 为 `approve`
- **THEN** 返回 200，`approval/response(APPROVED)`，工具结果为 `OK`，不因超时先塌成 `UNAVAILABLE`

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

### Requirement: 活登记不占根会话配额

运行中子会话 MUST NOT 计入 `MAX_SESSIONS`：该上限只数宿主自己创建的根会话，`/health` 的 `capabilities.max_sessions` SHALL 仍是同一数值。每父会话的活跃子代理上限与深度上限 SHALL 仍由 `SubagentPolicy` 判（默认 8 与 1），超限结果词 SHALL 仍是 `ACTIVATION_LIMIT_REACHED` / `DEPTH_EXCEEDED`；本 change MUST NOT 新增宿主级子会话总配额。

#### Scenario: 四个根带活子会话仍是四

- **WHEN** 四个根会话都在跑且各自派生了一个仍在跑的子会话，`GET /sessions` 与 `POST /sessions`
- **THEN** 列表条数大于 4 且含这些 `running` 子会话；第五个 `POST /sessions` 仍是 429 `TOO_MANY_SESSIONS`；`capabilities.max_sessions` 仍是 4

#### Scenario: 冻结面不动

- **WHEN** 请求 `GET /health`
- **THEN** `protocol` 为 `1`、`features` 为 `["delta","chunks"]`、`capabilities` 恰为原有五键

### Requirement: 子会话收尾的清理

子会话收尾（正常结束、内核失败、父轮取消）后，宿主 SHALL 从活登记表移除该条目，并由既有收尾路径写入磁盘索引（`status` 为 `ended`）。移除 MUST 与收尾回调成对发生，任何登记失败或索引读取失败都 MUST NOT 让条目以 `running` 残留在列表里。

宿主重启后 MUST NOT 凭内存重建活登记表：运行中被中断的子会话不在列表里（其日志尾部不闭合），这是已知边界。

#### Scenario: 收尾后只剩 ended 一条

- **WHEN** 一个运行中的子会话写完了 `session/end`
- **THEN** `GET /sessions` 里该 `session_id` 只有一条、`status` 是 `ended`；`GET /sessions/{id}` 与列表逐项相同

#### Scenario: 父轮取消不留 running

- **WHEN** 子会话运行期间父会话收到 `POST /cancel`
- **THEN** 子会话按 `ABORTED` 收尾，列表里没有该 `session_id` 的 `running` 条目，`ended` 条目在

#### Scenario: 重启后不伪造运行中

- **WHEN** 宿主在子会话运行期间被硬杀，随后用同一 `--session-dir` 重启并 `GET /sessions`
- **THEN** 列表里没有该子会话的 `running` 条目（尾部未闭合的子日志不被索引），宿主不报错、不崩溃

### Requirement: 关闭会话

`DELETE /sessions/{id}` SHALL 在会话空闲时写 `session/end(MODEL_COMPLETED)`、停止该会话并返回 `200`；轮进行中 SHALL 是 `409`；未知 id SHALL 是 `404`；已关闭的会话再次 DELETE SHALL 是 `404`。

#### Scenario: 空闲时关闭

- **WHEN** 一个空闲会话收到 DELETE
- **THEN** 返回 200，日志最后一条是 `session/end`，`status` 变为 `ended`

#### Scenario: 轮进行中拒绝关闭

- **WHEN** 会话正在跑轮时 DELETE
- **THEN** 返回 409，轮照常跑完，不写 `session/end`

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

### Requirement: 鉴权是 Bearer token

除 `GET /health`、合法的 CORS 预检（`OPTIONS` 且带 `Access-Control-Request-Method`）以及启用静态资源时的静态 `GET|HEAD` 外，所有端点 SHALL 要求 `Authorization: Bearer <token>`；当前 token 从 `MINIHNS_HOST_TOKEN` 读，可选的前一 token 从 `MINIHNS_HOST_TOKEN_PREVIOUS` 读，两者都至少 32 字符；任一缺失长度要求或两者相等 SHALL 让启动以退出码 2 结束且不建日志。两个 token 在轮换窗口内都 SHALL 被接受，比较 MUST 使用常量时间。token MUST NOT 进日志、错误 detail、`session/start` 或 URL；缺 token 或 token 不符 SHALL 返回 `401` 且不写会话记录。静态 `GET|HEAD` 的豁免范围严格等于「静态资源只读路由」里列出的路径；MUST NOT 扩展到其它 GET 或任何变更方法。

#### Scenario: 无 token 被拒

- **WHEN** 不带 Authorization 请求 `GET /sessions`
- **THEN** 返回 401，`error.code` 为 `UNAUTHORIZED`，没有新日志

#### Scenario: health 免鉴权

- **WHEN** 不带 token 请求 `GET /health`
- **THEN** 返回 200 与 `{protocol: 1, sessions: <n>, features: ["delta", "chunks"]}`，不因缺少 token 被拒

#### Scenario: 轮换窗口内旧 token 仍可用

- **WHEN** 启动时同时设置 current 与 previous，分别用两者请求 `GET /sessions`
- **THEN** 两次都返回 200

### Requirement: 来源与绑定

`host` SHALL 默认只绑 `127.0.0.1`；`--host` 只接受 loopback 或本机具体接口地址字面量，通配地址（`0.0.0.0`、`::`、`::ffff:0.0.0.0` 等 IPv4-mapped 形式）SHALL 在启动期以退出码 2 拒绝。每个请求的 `Host` SHALL 被校验为 loopback、监听器绑定地址字面量或 `--trusted-host` 点名的 authority 之一，否则返回 `403`；`Host` 缺失返回 `400`。绑定地址字面量匹配时不限端口；`localhost` 按 loopback 处理；IPv4-mapped 的 loopback（如 `::ffff:127.0.0.1`）按 loopback 处理。trusted-host 条目 SHALL 在解析后再序列化回原字符串时保持一致（大小写除外）；解析后改变写法（zero-padded 端口、percent-encoding、未加方括号的 IPv6 等）的条目 SHALL 视为非法并在启动期拒绝。请求带 `Origin` 时，其 authority MUST 与 `Host` 相同（默认端口按 Origin 的 scheme 归一化），否则 `403`；`Origin: null` SHALL 一律拒绝（不设 loopback 例外；完全没有 `Origin` 的 curl/fetch 仍放行）。`Sec-Fetch-Site: cross-site` SHALL 被拒绝，且该判定优先于任何 Origin 例外（本规格已无例外）。CORS 只 SHALL 回显同一个允许来源，MUST NOT 回显通配。带 `Origin` 的 `OPTIONS` 预检 SHALL 走同一套 Host/Origin 判定，放行时允许 `Authorization` 与 `Content-Type`。

#### Scenario: 陌生 Origin 被拒

- **WHEN** 带 `Origin: https://example.com` 与正确 token 请求 `POST /sessions`
- **THEN** 返回 403，不创建日志

#### Scenario: 陌生 Host 被拒

- **WHEN** 以 loopback 启动，请求带 `Host: evil.example`（不在 trusted-host 里）与正确 token
- **THEN** 返回 403，不写会话记录

#### Scenario: 缺 Host 是 400

- **WHEN** 请求不带 `Host`
- **THEN** 返回 400 与 `INVALID_ARGUMENT`

#### Scenario: trusted-host 放行反代来源

- **WHEN** 以 `--trusted-host app.example` 启动，请求带 `Host: app.example` 与 `Origin: https://app.example`
- **THEN** 信任栅栏放行，请求继续进入鉴权

#### Scenario: 跨站请求被拒

- **WHEN** 请求带 `Sec-Fetch-Site: cross-site` 与正确 token
- **THEN** 返回 403，不写会话记录

#### Scenario: null 来源一律拒绝

- **WHEN** 无论 loopback 还是远程模式，请求带 `Origin: null`
- **THEN** 返回 403

#### Scenario: 同源预检放行

- **WHEN** 同源页面发 `OPTIONS /sessions`，带 `Access-Control-Request-Headers: authorization,content-type`
- **THEN** 返回 2xx，允许头里含 `Authorization` 与 `Content-Type`，且没有通配来源

### Requirement: 会话 id 与资源上限

`session_id` 路径参数 SHALL 只接受 `^[0-9a-f]{32}$`，否则 `400`；日志路径 MUST 由 id 派生，MUST NOT 接受客户端给路径；本进程同时持有的会话数 SHALL 有上限（默认 4），超过 SHALL 返回 `429` 与 `TOO_MANY_SESSIONS`；同一会话同时在跑的工具仍受 8 个上限约束。

#### Scenario: 路径穿越被拒

- **WHEN** 请求 `GET /sessions/../secret/events`
- **THEN** 返回 400，不读任何日志

#### Scenario: 超过会话上限

- **WHEN** 已有 4 个会话时再 POST /sessions
- **THEN** 返回 429，`error.code` 为 `TOO_MANY_SESSIONS`，不建日志

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`MODEL_UNAVAILABLE` 400、`PERMISSION_UNAVAILABLE` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`WORKSPACE_MISSING` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`TEAM_QUEUE_FULL` 429、`INTERNAL` 500；**`SESSION_BUSY` 按端点区分状态：`DELETE /sessions/{id}`（轮进行中）是 409、根会话 `POST /sessions/{id}/messages`（队列满）是 429；运行中成员 `POST /sessions/{id}/messages`（收件箱满）是 429 `TEAM_QUEUE_FULL`**，客户端 MUST 按端点与 `code` 区分。`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 模型选择不可用是 400

- **WHEN** `POST /sessions/{id}/model` 指向未知 provider 或缺失密钥
- **THEN** 返回 400 与 `MODEL_UNAVAILABLE`，形状与其它错误信封相同

#### Scenario: 权限不可用是 400

- **WHEN** `POST /sessions/{id}/permission` 请求宿主未开启动开关的档位
- **THEN** 返回 400 与 `PERMISSION_UNAVAILABLE`，形状与其它错误信封相同

#### Scenario: SESSION_BUSY 与 TEAM_QUEUE_FULL 按端点区分状态

- **WHEN** 删除一个轮正在进行的会话，向队列已满的根会话再发消息，或向收件箱已满的运行中成员再发消息
- **THEN** 依次是 409 `SESSION_BUSY`、429 `SESSION_BUSY`、429 `TEAM_QUEUE_FULL`；三者都是 JSON 错误信封，成员收件箱满的 `detail` 保留「收件箱已满」且队列不变

### Requirement: 静态资源只读路由

`minihns host --http` SHALL 接受可选 `--static-dir PATH`。给出时 SHALL 在 bind 之前校验：路径存在、是目录、且含普通文件 `index.html`；`index.html` resolve 后 MUST 仍在 resolve 后的静态根内（符号链接逃逸算失败）。任一不满足 SHALL 以 stderr 的 `INVALID_ARGUMENT` 与退出码 2 结束，MUST NOT bind、MUST NOT 建日志。未给出时 MUST NOT 注册任何静态路由，所有路径行为与改动前逐点相同。

静态路由 SHALL 只有 `GET|HEAD /`、`/index.html`、`/assets/{path:.+}`（含嵌套目录）、`/favicon.svg`、`/manifest.webmanifest` 五条，分别映射到静态根下的同名路径；MUST NOT 有 catch-all 或目录列表。命中静态路由但文件缺失、路径越界、白名单外扩展名 SHALL 返回 404，且 MUST NOT 回退 `index.html`。不在静态路由里的路径（如 `/nope`、`/assets`、`/assets/`）MUST NOT 进入静态 handler，也不享受鉴权豁免。

路径 SHALL 先 resolve 再要求落在 resolve 后的静态根内；符号链接逃逸同样拒绝。`Content-Type` SHALL 显式设置并来自固定扩展名白名单（`html` / `js` / `mjs` / `css` / `json` / `map` / `svg` / `png` / `jpg` / `jpeg` / `gif` / `webp` / `ico` / `woff` / `woff2` / `ttf` / `txt` / `wasm` / `webmanifest`）；`html` 与文本类 SHALL 带 `charset=utf-8`，`webmanifest` SHALL 是 `application/manifest+json`；所有静态响应 SHALL 带 `X-Content-Type-Options: nosniff`，`index.html` SHALL 带 `Cache-Control: no-store`。静态路径上的非 GET/HEAD 方法，在通过来源栅栏与鉴权后 SHALL 返回 405、空正文与 `Allow: GET, HEAD`；未鉴权的同一请求 SHALL 仍是 401。

静态请求 SHALL 仍受 Host / Origin / `Sec-Fetch-Site` 来源栅栏约束，且 MUST NOT 写日志、写会话或改变任何宿主状态。静态资源 MUST NOT 进入变更类限流，也 MUST NOT 消耗鉴权失败配额。

#### Scenario: 合法目录提供首屏

- **WHEN** 用含 `index.html`、`assets/app.js`、`assets/langs/zh.js`、`favicon.svg`、`manifest.webmanifest` 的目录启动 host，不带 token 请求 `GET /`
- **THEN** 返回 200，`Content-Type` 为 `text/html; charset=utf-8`，带 `X-Content-Type-Options: nosniff` 与 `Cache-Control: no-store`

#### Scenario: 资源按白名单给类型

- **WHEN** 请求 `GET /assets/app.js`、`GET /assets/langs/zh.js`、`GET /assets/logo.png`、`GET /manifest.webmanifest`
- **THEN** 依次返回 200 与 `text/javascript`（含 charset）/ `text/javascript`（含 charset）/ `image/png` / `application/manifest+json`，都带 `nosniff`

#### Scenario: HEAD 在 wire 上不写正文

- **WHEN** 用裸 socket 发 `HEAD /`
- **THEN** 状态 200，`Content-Length` 与文件长度一致，响应头之后没有 body 字节

#### Scenario: 越界与缺失一律 404

- **WHEN** 请求根内指向根外的符号链接、`/assets/..%2f..%2fsecret.txt`、`/assets/x.bin`、`/assets/nope.js`
- **THEN** 全部返回 404，且响应里不出现根外文件内容，也不出现 `index.html` 内容

#### Scenario: 不在静态路由的路径不享受豁免

- **WHEN** 启用静态资源后，不带 token 请求 `GET /nope`、`GET /assets`、`GET /assets/`
- **THEN** 都返回 401

#### Scenario: 命中静态路由的异常形状不返回文件

- **WHEN** 不带 token 请求 `GET /assets//x` 与 `GET /assets/app.js/`
- **THEN** 两者与路由同源命中（因此免 Bearer），但都返回 404，不返回任何文件内容

#### Scenario: 来源栅栏仍生效

- **WHEN** 启用静态资源后，带 `Origin: https://evil.example`、`Origin: null` 或 `Sec-Fetch-Site: cross-site` 请求 `GET /`
- **THEN** 都返回 403，不返回文件内容

#### Scenario: 豁免不外溢

- **WHEN** 启用静态资源后，不带 token 请求 `GET /sessions`，或对 `/assets/app.js` 发 `POST`
- **THEN** 都返回 401；带 token 的同一 `POST` 返回 405、空正文与 `Allow: GET, HEAD`

#### Scenario: 坏目录启动失败且先于 bind

- **WHEN** `--static-dir` 指向不存在的路径、普通文件、缺 `index.html` 的目录，或 `index.html` 指向根外的符号链接
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，会话目录不存在或为空；用已被占用的端口重跑其中一个坏目录用例时，stderr 报静态目录错误而不是绑定失败

#### Scenario: 静态请求不写状态

- **WHEN** 连续请求若干静态资源
- **THEN** 会话目录没有新日志，`GET /sessions` 的列表与 `seq` 不变

### Requirement: 会话工作区工件只读端点

`minihns host --http` SHALL 提供 `GET|HEAD /sessions/{session_id}/artifacts/{path:.+}`，且 MUST 要求 Bearer token；它 MUST NOT 加入静态资源的鉴权豁免。`session_id` SHALL 沿用 32 位小写十六进制校验，不合法是 400 `INVALID_ARGUMENT`。

路径 SHALL 相对**该会话的工作区**解析：活会话取 `HostSession.settings.workspace`，已结束会话或子会话取磁盘索引里的 `workspace`。工作区根 SHALL 在请求内先 `resolve()` 再参与比较。未知会话或空工作区 SHALL 返回 404 `SESSION_NOT_FOUND`。

相对路径 MUST 非空、不以 `/` 开头、没有空段、不含 NUL；拼接后 SHALL `resolve()` 并要求落在 resolve 后的工作区内（符号链接逃逸同判）。越界或形状不合法 SHALL 返回 400 `INVALID_ARGUMENT`，detail MUST NOT 回显工作区绝对路径。工作区内不存在或不是普通文件 SHALL 返回 404 `ARTIFACT_NOT_FOUND`。目标 resolve 后落在 `--session-dir` 内 SHALL 返回 403 `FORBIDDEN`（即使它在工作区内），既有「不提供原始日志下载」MUST NOT 被放宽。MUST NOT 有目录列表；`/sessions/{id}/artifacts` 与 `/sessions/{id}/artifacts/` 带 token 时 SHALL 返回 404 `ARTIFACT_NOT_FOUND`。

`Content-Type` SHALL 由扩展名白名单显式决定：`png` / `jpg` / `jpeg` / `webp` / `gif` 为对应 `image/*`；无扩展名或点开头文件、Markdown、纯文本、代码、配置、`html` / `svg` 等文本类为 `text/plain; charset=utf-8`（MUST NOT 以可执行的 `text/html` 或 `image/svg+xml` 内联返回）；其余扩展名 SHALL 返回 415 `UNSUPPORTED_MEDIA_TYPE`。所有成功响应 SHALL 带 `X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox` 与 `Cache-Control: no-store`。

工件路径上的非 GET/HEAD 方法（`OPTIONS` 除外，它仍走现有 204 分支，不论是否 CORS 预检），在通过来源栅栏与鉴权后 SHALL 返回 405、空正文与 `Allow: GET, HEAD`；未鉴权的同一请求 SHALL 仍是 401。读工件 MUST NOT 写日志、改 `seq`、订阅事件或进入变更类限流。

#### Scenario: 活会话读工作区文件

- **WHEN** 创建一个会话，在工作区写入 `docs/a.md`，带 token 请求 `GET /sessions/{id}/artifacts/docs/a.md`
- **THEN** 返回 200，`Content-Type` 为 `text/plain; charset=utf-8`，正文等于文件内容，带 `nosniff` / `sandbox` / `no-store`

#### Scenario: 已结束或子会话也可读

- **WHEN** 会话已写 `session/end`（或子会话只登记在索引里），host 重启后从磁盘索引列出它，
  带 token 请求其工作区内的文件
- **THEN** 返回 200 与文件内容

#### Scenario: 主动内容降级为纯文本

- **WHEN** 请求 `page.html` 与 `pic.svg`
- **THEN** 两者都是 200 且 `Content-Type` 为 `text/plain; charset=utf-8`，不是 `text/html` / `image/svg+xml`

#### Scenario: 图片按扩展名返回

- **WHEN** 请求 `img/x.png`
- **THEN** 返回 200 与 `image/png`

#### Scenario: 越界、NUL 与坏形状是 400

- **WHEN** 带 token 请求 `..%2f..%2fsecret.txt`、工作区内指向区外的符号链接、`/artifacts//x`、`/artifacts/a.md/` 或 `/artifacts/a%00b.md`
- **THEN** 都返回 400 `INVALID_ARGUMENT`，且响应里不出现工作区外文件内容

#### Scenario: 缺失与目录是 404

- **WHEN** 带 token 请求不存在的 `a-missing.md`、目录 `docs`、`/artifacts` 或 `/artifacts/`
- **THEN** 都返回 404 `ARTIFACT_NOT_FOUND`（后者是 JSON 信封，不是 text/plain）

#### Scenario: 类型不支持是 415

- **WHEN** 带 token 请求 `raw.bin`
- **THEN** 返回 415 `UNSUPPORTED_MEDIA_TYPE`

#### Scenario: 无扩展名与点开头文件是纯文本

- **WHEN** 带 token 请求 `.env` 与 `Makefile`
- **THEN** 都返回 200 且 `Content-Type` 为 `text/plain; charset=utf-8`

#### Scenario: 会话日志不可下载

- **WHEN** `--session-dir` 位于工作区内，带 token 请求该目录下的 `<session_id>.jsonl`
- **THEN** 返回 403 `FORBIDDEN`，正文不含日志内容

#### Scenario: 工作区根本身是符号链接

- **WHEN** `--workspace` 指向一个符号链接，文件在真实目录里，带 token 请求该文件
- **THEN** 返回 200 与文件内容（工作区根在请求内被 resolve）

#### Scenario: 空 workspace 的索引条目

- **WHEN** 磁盘索引里的会话没有 `session/start.workspace`，带 token 请求其工件路径
- **THEN** 返回 404 `SESSION_NOT_FOUND`

#### Scenario: 方法与鉴权边界

- **WHEN** 不带 token 或带 token 对 `/sessions/{id}/artifacts/a.md` 发 `POST`
- **THEN** 前者 401；后者 405、空正文、`Allow: GET, HEAD`

#### Scenario: 未知会话与坏 id

- **WHEN** 带 token 请求不存在的 32 位 id，或把 `..` 当 session id
- **THEN** 前者 404 `SESSION_NOT_FOUND`；后者 400 `INVALID_ARGUMENT`

#### Scenario: HEAD 在 wire 上不写正文

- **WHEN** 用裸 socket 对工件发 `HEAD`
- **THEN** 状态 200，`Content-Length` 与文件长度一致，响应头之后没有 body 字节

#### Scenario: 读工件不写状态

- **WHEN** 连续读取若干工件
- **THEN** 会话目录没有新日志，`GET /sessions` 的 `last_seq` 与 `turns` 不变

### Requirement: 服务退出取消所有轮并收尾

收到 SIGINT 时，host SHALL 取消所有正在跑的轮，并为每个会话写 `session/end`（运行中的先写 `error/abort` / `step/end` / `turn/end`，空闲的直接写 `session/end(MODEL_COMPLETED)`），再退出；退出码 SHALL 为 0；MUST NOT 留下没有 `session/end` 的空转会话。收尾已经开始的轮 MUST NOT 被写成半条。

#### Scenario: 退出时收干净

- **WHEN** 一轮正在跑时向 host 发 SIGINT
- **THEN** 该会话以 `ABORTED` 收尾、日志有 `session/end`，进程退出码为 0

### Requirement: 装配复用且失败不建日志

`host` SHALL 与 `run` / `chat` / `serve` 共用同一条装配路（配置层叠、工具白名单、provider 与密钥、窗口预算）；配置、密钥或工具白名单失败 SHALL 在创建日志之前塌成 `400` / 启动退出码 2，MUST NOT 留下空日志；成功会话的 `session/start` payload 字段表 MUST 与其它入口一致。

#### Scenario: 配置失败不建日志

- **WHEN** `POST /sessions` 的 `workspace` 根有一份非法 `mini.config.toml`
- **THEN** 返回 400，`error.code` 为 `INVALID_ARGUMENT`，会话目录没有新文件

### Requirement: health 报告流式能力

`GET /health` SHALL 保持 `protocol: 1`，并在响应中给出 `features: ["delta", "chunks"]`（`features` 保持顶层）；未知该字段的客户端 MUST 能继续工作。`chunks` 表示服务端会把流式 chunk 写成 `assistant/chunk` durable 记录并可按 `seq` 回放；只认 `delta` 的客户端可继续读兼容帧。既有 `sessions` 字段 SHALL 保留为整数计数。

`GET /health` SHALL 另给 `capabilities` 对象（附加字段，忽略它的客户端 MUST 能继续工作）：`allow_danger_full_access` 与 `allow_auto_approval`（bool，等于启动 flags）、`max_sessions`（int，活跃会话上限）、`queue_depth`（int，每会话排队深度）、`approval_timeout_seconds`（int，审批门超时；源常量为 float 时 SHALL 显式转整数后序列化；`0` SHALL 表示无限等待，MUST NOT 被当作非法值或被夹到最小值）。capabilities 是启动期快照，运行中 MUST NOT 改变；MUST NOT 含密钥值、环境变量值、token 或工作区绝对路径；`protocol` MUST NOT 因本字段改变。

`protocol: 1` 是**冻结的 v1 版本标识**；`features` 与 `capabilities` 只允许追加，且都按 `protocol` 的版本策略处理（见 `host-protocol`「协议版本策略」）。宿主只报告版本、不做协商；`protocol != 1` 时的客户端 fail-loud 归壳规格/PRD R1。

#### Scenario: health 带 delta 与 chunks 能力

- **WHEN** 请求 `GET /health`
- **THEN** 响应含 `protocol: 1` 与 `features: ["delta", "chunks"]`

#### Scenario: chunks 能力可按 seq 验证

- **WHEN** 客户端看到 `features` 含 `chunks`，并从 0 读到收尾
- **THEN** 事件流里有带 `id` 的 `assistant/chunk` 帧，且与日志里的同名记录逐条对应

#### Scenario: capabilities 与启动 flags 相等

- **WHEN** 以 `--allow-auto-approval` 起 host 后请求 `GET /health`
- **THEN** `capabilities.allow_auto_approval` 为 true、`allow_danger_full_access` 为 false，其余字段等于默认值表

#### Scenario: 默认 capabilities

- **WHEN** 不带 allow flags 起 host 后请求 `GET /health`
- **THEN** `capabilities` 为 `{allow_danger_full_access: false, allow_auto_approval: false, max_sessions: 4, queue_depth: 1, approval_timeout_seconds: 300}`，且 `approval_timeout_seconds` 为整数 `300`（非 `300.0`）

#### Scenario: 附加字段不破坏旧客户端

- **WHEN** 只读 `protocol` 与 `features` 的客户端请求 `GET /health`
- **THEN** 其兼容判断与改动前逐点相同（字段名、值、顺序）；capabilities 不含密钥值、环境变量值、token 或工作区绝对路径

#### Scenario: 审批超时为零表示无限

- **WHEN** 宿主以无限等待配置启动（`--approval-timeout 0`，由 `host-approval-timeout` 落地）
- **THEN** `capabilities.approval_timeout_seconds` 为整数 `0`，客户端据此渲染「无限等待」而不是「已超时」

### Requirement: 命令面

`GET /commands` SHALL 返回本进程可执行的命令清单，每项含 `name` 与 `description`。`POST /sessions/{id}/commands` SHALL 接受 `{name, arguments}`，执行与 CLI 相同的命令实现，写 `command/run` + `command/done`，并返回 200 与 `{output, cursor}`；它 MUST NOT 创建模型消息或开启轮。未知命令或参数不合法 SHALL 是 400 的 `INVALID_ARGUMENT` 信封且不写日志。鉴权、来源与错误信封与其它会话路由一致。

#### Scenario: 列命令

- **WHEN** 已授权客户端 `GET /commands`
- **THEN** 返回含 `skills` 与 `skill` 的清单

#### Scenario: 执行命令

- **WHEN** `POST /sessions/{id}/commands {name:"skill", arguments:"tdd"}`
- **THEN** 返回 200 与正文，日志里有 `command/run` + `command/done`，没有 `user/message` 或新轮

#### Scenario: 未知命令

- **WHEN** `POST` 一个不存在的命令名
- **THEN** 返回 400 的 `INVALID_ARGUMENT` 信封，不写日志

### Requirement: 初次同步的 snapshot 是消息基线，不是完整 UI

`GET /sessions/{id}/events?snapshot=1` SHALL 在首帧返回 `snapshot`，含 `session_id`、`status`、`last_seq`、`messages`；`messages` MUST 明确定义为 `fold` 出来的模型上下文，不是完整 UI transcript。需要完整 UI 的客户端 MUST 用 `/events` 从 seq 0 读 durable 事件并在本地建 projection，MUST NOT 把 snapshot 的 `messages` 当作 tool/approval/error 的完整历史。snapshot 之后流 SHALL 从 `last_seq` 之后继续。

#### Scenario: snapshot 后从 last_seq 继续

- **WHEN** snapshot 返回 `last_seq=42`
- **THEN** 后续 durable 帧的 seq 从 43 起，不重发 42

#### Scenario: snapshot 不是完整 UI

- **WHEN** 会话之前有 tool/approval/error 事件
- **THEN** snapshot.messages 只反映模型上下文；客户端要完整 UI 必须从 seq 0 读 events

### Requirement: Host 主动终止发 stream/end

Host 在主动终止事件流时（日志读不动等持久化错误、会话删除/结束、慢读者被断开、只读回放送完等）SHALL 先发一个 ephemeral `stream/end` 帧：

```json
{ "reason": "error" | "session_ended" | "slow_consumer" | "history_complete", "code": "<可选>" }
```

`reason=error` 时 `code` 必填；`session_ended`、`slow_consumer` 与 `history_complete` 不带 `code`。`stream/end` MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 参与游标。

#### Scenario: 业务错误终止

- **WHEN** Host 读日志失败并决定终止流
- **THEN** 先发 `stream/end`（reason=error，code=LOG_UNREADABLE），再关闭响应

#### Scenario: 会话结束终止

- **WHEN** 会话被删除而事件流还开着
- **THEN** 先发 `stream/end`（reason=session_ended），再关闭响应

#### Scenario: 慢读者终止

- **WHEN** 订阅者队列积压超过上限
- **THEN** 先发 `stream/end`（reason=slow_consumer），再关闭该响应；其它订阅者与日志不受影响

#### Scenario: 只读回放终止

- **WHEN** `history/events` 送完现存记录
- **THEN** 先发 `stream/end`（reason=history_complete），再关闭响应；该帧不落日志

#### Scenario: stream/end 不落日志与游标

- **WHEN** 客户端收到 `stream/end` 后重连（带或不带 `Last-Event-ID`）
- **THEN** 日志里没有 `stream/end` 记录；重放出来的 durable 帧序列不含它

### Requirement: 不提供原始日志下载

Host MUST NOT 暴露按路径读取原始 JSONL 的接口，MUST NOT 提供整文件批量导出。远端 UI 只能通过 snapshot + durable SSE 读取日志投影——**包括已结束会话经 `history/events` 的逐条、按游标只读回放**；审计与 `replay` CLI 留在 Host 本机。逐条 durable SSE 不等于批量下载：`history/events` MUST NOT 一次返回整文件字节、MUST NOT 接受路径参数、MUST NOT 绕过游标语义。

#### Scenario: 没有 log 路径接口

- **WHEN** 远端请求任意 `/log?path=...` 或等价路径
- **THEN** 不是合法路由；不能读取 Host 文件系统

#### Scenario: 历史回放是投影不是下载

- **WHEN** 远端回放一个已结束会话
- **THEN** 只能经 `history/events` 逐条 durable 帧读取；不存在返回整份 JSONL 字节的响应

### Requirement: 远程绑定必须 TLS，且启动不回退明文

当 `--host` 不是 loopback 时，`host` SHALL 要求同时给出 `--tls-cert` 与 `--tls-key`；缺任一项 SHALL 以退出码 2 结束且不建日志。证书链与不带口令的私钥 SHALL 在 bind 之前读一次；文件缺失、为空、PEM 非法或二者不配对 SHALL 让启动失败，MUST NOT 回退到 HTTP。监听器提供 TLS 时，启动行与 `/health` 之外的可观察输出 SHALL 使用 `https` scheme；启动行 MUST NOT 打印 token。

#### Scenario: 非 loopback 明文被拒

- **WHEN** 以 `--host 192.168.1.10 --os-write-deny` 启动且不给 TLS 材料（写拒绝后端可用，排除写拒绝门槛的干扰）
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不建日志

#### Scenario: 坏证书不回退

- **WHEN** 给出不存在的证书路径或与私钥不配对的证书
- **THEN** 启动失败，退出码为 2，端口没有被绑定

#### Scenario: 反代部署保持 loopback 明文

- **WHEN** 以 `--host 127.0.0.1 --trusted-host app.example --os-write-deny` 启动
- **THEN** 监听器可用 HTTP（TLS 由反代终止），trusted-host 的 Host/Origin 请求被放行，写拒绝门槛也已被满足

### Requirement: 请求体、SSE 连接与速率上限

`host` SHALL 对请求体、事件流连接与请求速率设上限：请求体超过 `1 MiB` SHALL 返回 `413 PAYLOAD_TOO_LARGE`；活跃 SSE 连接全局超过 `8` 或单会话超过 `4` SHALL 返回 `429 TOO_MANY_STREAMS`；同一客户端 IP 的变更类请求超过 `120` 次/分 SHALL 返回 `429 RATE_LIMITED` 与 `Retry-After`，鉴权失败超过 `10` 次/分 SHALL 同样返回 `429`。上限 MUST NOT 依赖 `X-Forwarded-For` 或其它转发头；它们按连接的 peer 地址计。

#### Scenario: 超量请求体

- **WHEN** `POST /sessions` 的请求体超过 1 MiB
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`

#### Scenario: SSE 连接上限

- **WHEN** 同一会话已有 4 条活跃 `/events` 连接，再开第 5 条
- **THEN** 返回 429，`error.code` 为 `TOO_MANY_STREAMS`，已有连接不受影响

#### Scenario: 速率限制带 Retry-After

- **WHEN** 同一客户端 IP 在一分钟内发第 121 条变更类请求
- **THEN** 返回 429、`error.code` 为 `RATE_LIMITED`，响应带 `Retry-After`

### Requirement: 慢读者不反压 durable 序列

事件流订阅者的待发队列 SHALL 有上限（`1024` 条）。队列超过上限时，系统 SHALL 断开该订阅者并先发一个 ephemeral `stream/end`（`reason` 为 `slow_consumer`，不带 `code`）；该帧 MUST NOT 落日志；该断开 MUST NOT 阻塞日志追加、MUST NOT 影响其它订阅者、MUST NOT 让会话进入错误状态。

#### Scenario: 慢读者被断开而日志继续

- **WHEN** 一个 SSE 订阅者停止读取，积压超过 1024 条事件
- **THEN** 该连接收到 `stream/end(reason: slow_consumer)` 并断开；日志继续追加；另一个正常订阅者仍能收到后续帧

### Requirement: 远程会话工作区由启动期固定

当远程可达时，`host` SHALL 在启动期固定一个工作区根（`--workspace PATH`，缺省为启动目录），并把它用于所有会话；`POST /sessions` 携带与该根不同的 `workspace` SHALL 返回 `400 INVALID_ARGUMENT`。该根就是 OS 写拒绝的可写根，MUST NOT 被请求参数、模型或其它客户端输入扩大。loopback-only 模式 MUST 保持 H1 的每会话 `workspace` 行为不变。

#### Scenario: 远程会话不能换工作区

- **WHEN** 以 `--workspace /srv/project` 与远程可达方式启动，`POST /sessions` 传 `workspace: "/"`
- **THEN** 返回 400 `INVALID_ARGUMENT`，不建会话、不建日志

#### Scenario: 远程会话用固定根

- **WHEN** 以 `--workspace /srv/project` 与远程可达方式启动，`POST /sessions` 不传 `workspace`
- **THEN** 会话的 `settings.workspace` 是 `/srv/project`，`bash` 的可写根也是它

#### Scenario: loopback 保持原行为

- **WHEN** 纯 loopback 启动，`POST /sessions` 传一个自定义 `workspace`
- **THEN** 行为与 H1 一致，不因本要求被拒

### Requirement: 远程可达时必须启用 OS 写拒绝

当 `--host` 不是 loopback **或**给出了至少一个 `--trusted-host`（即服务可被非本机客户端经反代访问）时，`host` SHALL 要求 `--os-write-deny` 生效且写拒绝后端探针通过；未开启或探针失败 SHALL 以退出码 2 结束且不建日志。同一条件下 `--allow-danger-full-access` SHALL 被拒绝（退出码 2），因为该档位会绕过 OS 写拒绝。该要求 MUST NOT 提供绕过开关。

#### Scenario: 远程无写拒绝拒绝启动

- **WHEN** 以非 loopback 地址与 TLS 材料启动，但没有 `--os-write-deny`
- **THEN** 退出码为 2，stderr 说明远程绑定需要 OS 写拒绝，不建日志

#### Scenario: 反代可达也算远程

- **WHEN** 以 `--host 127.0.0.1 --trusted-host app.example` 启动，但没有 `--os-write-deny`
- **THEN** 退出码为 2，不建日志（反代形态不因监听器是 loopback 而跳过写拒绝）

#### Scenario: 远程禁止最高档位

- **WHEN** 以非 loopback 或带 trusted-host 的方式启动，并给出 `--allow-danger-full-access`
- **THEN** 退出码为 2，stderr 说明远程可达时不允许最高档位

#### Scenario: 写拒绝后端不可用拒绝启动

- **WHEN** 远程可达 + `--os-write-deny`，但写拒绝探针失败
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，不建日志

### Requirement: 只读事件回放

`GET /sessions/{id}/history/events` SHALL 是只读 SSE：对任意有日志的会话（活句柄、已结束句柄、跨重启后的磁盘索引条目）按 seq 顺序逐条送 durable 记录，帧的 `id` 是该记录 `seq`、`event` 是类型、`data` 是整行记录 JSON（与 `/events` 的 durable 帧同编码）。**活会话 SHALL 可回放**（读面与订阅面分离：回放只读已落盘 durable 记录，不接管、不续流；未完成步骤的过程不承诺，与 snapshot 口径一致）；该条已由人裁项 4 于 2026-12-09 裁定开放。游标来自 `?from=` 或 `Last-Event-ID`：`?from=N` 从 seq N 起（含 N，`0` 是合法起点，用来拿整份日志）；`Last-Event-ID: N` 是半开续读（只送 seq > N）；负数与非整数 `400 INVALID_ARGUMENT`。送完请求时刻现存记录后 SHALL 发 `stream/end`（`reason=history_complete`）再关闭响应。该端点 MUST NOT 追加日志、MUST NOT 改变会话 status 或 `last_seq`、MUST NOT 注册活句柄、MUST NOT 发 ephemeral 帧或 snapshot、MUST NOT 接受日志路径参数（含查询串、请求体或任何等价的按路径读入口）。鉴权与来源栅栏同既有端点；限流归读类（不进变更类限流），SSE 连接计入既有上限。未知 id SHALL `404 SESSION_NOT_FOUND`；日志读不动 SHALL 发 `stream/end(reason=error, code=LOG_UNREADABLE)` 后关闭。

#### Scenario: 重启后回放已结束会话

- **WHEN** 会话跑完一轮并结束，host 进程重启，客户端 `GET /sessions/{id}/history/events?from=0`
- **THEN** 帧序列与该日志 durable 记录逐字段相等（`id`=seq），末帧为 `stream/end(history_complete)`

#### Scenario: 活会话只读回放

- **WHEN** 会话正在运行（句柄活），客户端 `GET /sessions/{id}/history/events?from=0`
- **THEN** 只送请求时刻已落盘的 durable 记录（含开放轮已落盘部分）后发 `stream/end(history_complete)`；会话 status 与 `last_seq` 不变、不注册新句柄、后续追加不被推送给该连接（跟随走 `/events`）

#### Scenario: 不接受按路径读日志

- **WHEN** 对 `history/events` 传 `?path=` / `?log=` 或请求体带日志路径，或任何等价按路径读入口
- **THEN** 路径参数被忽略且不读该路径（不返回任意文件内容）；非法形状按 `400 INVALID_ARGUMENT`，与「不提供原始日志下载」不变量一致

#### Scenario: 只读回放零写入

- **WHEN** 对同一会话连续两次全量回放
- **THEN** 日志字节与 mtime 不变、索引不新增记录、`GET /sessions` 的 status 与 last_seq 不变

#### Scenario: 游标续读与坏游标

- **WHEN** 带 `Last-Event-ID: N` 重连
- **THEN** 只送 seq > N 的记录；`from=-1` 或 `from=abc` 是 400

#### Scenario: 终止帧不触发重连

- **WHEN** 壳收到 `stream/end(history_complete)`
- **THEN** 不发起重连（F14 状态机把该 reason 视同业务终止）

### Requirement: 事件流空闲心跳

`GET /sessions/{id}/events` SHALL 在连接空闲超过服务端固定间隔（`15 s`）时发送 SSE 注释心跳帧：以 `:` 开头的行加一个空行（例 `: keepalive\n\n`）。心跳 MUST NOT 带 `id` / `event` / `data`，MUST NOT 落日志，MUST NOT 参与 `Last-Event-ID` 游标或改变重连补帧语义；按 SSE 规范客户端 MUST 忽略注释行。心跳不属于 durable 帧，MUST NOT 破坏「事件流是日志的逐行镜像」的逐条对应。`/history/events` 是有界回放，MUST NOT 发心跳；`serve --http` 的帧序列不变。

#### Scenario: 空闲连接收到心跳

- **WHEN** 客户端订阅一个空闲会话的 `/events` 并保持不发送任何帧超过一个心跳间隔
- **THEN** 收到至少一个 `: keepalive` 注释帧，且该帧没有 `id` / `event` / `data` 字段

#### Scenario: 心跳不改变日志与游标

- **WHEN** 一个连接收到若干心跳后断开，再用 `Last-Event-ID` 重连
- **THEN** 日志没有新增记录，重连补帧与没有心跳时逐条相同

#### Scenario: 历史回放不发心跳

- **WHEN** 客户端请求 `/sessions/{id}/history/events?from=0`
- **THEN** 响应里没有任何注释心跳帧，送完记录后照常发 `stream/end(history_complete)`

### Requirement: 会话内模型选择端点

宿主 SHALL 提供 `POST /sessions/{id}/model`，用于替换会话接下来的模型选择。请求体 SHALL 是 JSON 对象，只接受 `provider`、`model`、`base_url`、`api_key_env`、`window`、`reserve`、`fixture` 七个键；出现其它键（含 `proxy`、`workspace`、`session_dir`、`config`）MUST 返回 `400 INVALID_ARGUMENT`。端点 MUST NOT 接受客户端给的代理与服务器路径。

解析 SHALL 逐键取第一个有值者：请求体 → 会话当前选择（仅当 `provider` 与会话当前相同）→ `PROVIDER_PRESETS` 的默认 → 宿主启动 fixture（仅 mock 的 `fixture`）。非 mock 解析后 MUST 有非空 `model`、`base_url`、`api_key_env`，且 `api_key_env` 指向的环境变量在宿主进程里非空；`provider=mock` MUST 有 `fixture`，且 MUST NOT 同时给出非 mock 的端点三项。请求体在 `provider` 不是 mock 时带 `fixture` MUST 返回 `400 INVALID_ARGUMENT`（与创建口径一致）。`window` / `reserve` 缺省时保持会话当前值；给出时 MUST 是正整数且 `window > reserve`。

成功 SHALL 返回 `200`，正文为 `{"selection": {"provider", "model", "base_url", "api_key_env", "window", "reserve"}, "applies": "next_turn", "cursor": <int>}`；`selection` 是解析后的生效值，`api_key_env` 只回显**变量名**，MUST NOT 回显密钥值。会话不存在或已结束 MUST 返回 `404 SESSION_NOT_FOUND`。解析或校验失败 MUST 返回 `400 MODEL_UNAVAILABLE`（未知 provider、非 mock 缺 `model` / `base_url` / `api_key_env`、密钥变量未设置或为空、mock 缺 `fixture`）或 `400 INVALID_ARGUMENT`（请求体非对象、未知键、禁用键、非法 `window` / `reserve`）；失败 MUST NOT 改变会话的任何状态，MUST NOT 回落、MUST NOT 重试。运行中的会话 MUST 接受该请求（下一次请求装配生效），MUST NOT 返回 `SESSION_BUSY`。

该端点 SHALL 与其他变更类请求同受「请求体、SSE 连接与速率上限」约束（计入 120 次/分、1 MiB 体量）；MUST NOT 提供 `GET`：同路径 `GET` 是 `405`，当前选择由 durable 记录派生。

#### Scenario: 成功回显解析后的选择

- **WHEN** 对一个非 mock 会话发 `POST /sessions/{id}/model`，体只含 `provider` 与 `model`
- **THEN** 返回 200，`selection.base_url` / `api_key_env` 取预设或会话当前值，`applies` 为 `"next_turn"`，`cursor` 等于当前 `last_seq`

#### Scenario: 缺密钥是 400

- **WHEN** 请求里 `api_key_env` 指向一个未设置的环境变量
- **THEN** 返回 400 `MODEL_UNAVAILABLE`，`detail` 只出现变量名；随后一条消息仍用切换前的模型

#### Scenario: 禁用键被拒

- **WHEN** 请求体含 `proxy` 或 `workspace`
- **THEN** 返回 400 `INVALID_ARGUMENT`，会话选择与出口都不变

#### Scenario: 坏窗口被拒

- **WHEN** 请求体 `window` 为 0、负数，或 `window <= reserve`
- **THEN** 返回 400 `INVALID_ARGUMENT`，下一条消息的 `model/request.window` 与切换前相同

#### Scenario: 只接受 POST

- **WHEN** 对同一路径发 `GET`
- **THEN** 返回 405；没有读取当前选择的端点

### Requirement: 会话内权限切换端点

宿主 SHALL 提供 `POST /sessions/{id}/permission`，用于替换会话接下来的围栏两条轴。请求体 SHALL 是 JSON 对象，**必须同时**给出 `sandbox` 与 `approval`，取值分别是 `read-only` / `workspace-write` / `danger-full-access` 与 `ask` / `auto`；缺键、非字符串、词表外取值、出现任何其它键（含 `workspace`、`proxy`、`config`、`os_write_deny`）MUST 返回 `400 INVALID_ARGUMENT`。端点 MUST NOT 接受客户端自报的能力许可或 OS 写拒绝开关。

能力门控 MUST 与创建会话同源：`sandbox == "danger-full-access"` 而宿主启动时没有 `--allow-danger-full-access`，或 `approval == "auto"` 而没有 `--allow-auto-approval`，MUST 返回 `400 PERMISSION_UNAVAILABLE`，`detail` 写明缺哪个启动开关。六种组合都合法（两条轴独立）：`read-only` + `auto` 仍拒绝一切会改动的工具，`danger-full-access` + `ask` 仍逐次问人。

成功 SHALL 返回 `200`，正文为 `{"permission": {"sandbox": ..., "approval": ...}, "applies": "next_turn", "cursor": <int>}`；`permission` 等于解析后的生效值（本端点没有路径与密钥字段），`cursor` 等于当前 `last_seq`。会话不存在或已结束 MUST 返回 `404 SESSION_NOT_FOUND`。任何失败 MUST NOT 改变会话状态、MUST NOT 留下待生效值、MUST NOT 回落或重试。运行中的会话 MUST 接受该请求（下一次轮边界生效），MUST NOT 返回 `SESSION_BUSY`。

该端点 SHALL 与其他变更类请求同受「请求体、SSE 连接与速率上限」约束（计入 120 次/分、1 MiB 体量）；MUST NOT 提供 `GET`：同路径 `GET` 是 `405`，当前权限由 durable 记录派生（见 `event-log`「turn/start 记录当轮权限」）。

#### Scenario: 成功回显两条轴

- **WHEN** 对一个空闲会话发 `POST /sessions/{id}/permission`，体为 `{"sandbox":"read-only","approval":"ask"}`
- **THEN** 返回 200，`permission.sandbox` 是 `"read-only"`、`permission.approval` 是 `"ask"`，`applies` 是 `"next_turn"`，`cursor` 等于当前 `last_seq`

#### Scenario: 缺启动开关是 400

- **WHEN** 宿主没有 `--allow-danger-full-access`，请求体写 `{"sandbox":"danger-full-access","approval":"ask"}`
- **THEN** 返回 400 `PERMISSION_UNAVAILABLE`，`detail` 含 `--allow-danger-full-access`；随后一条消息的 `turn/start.sandbox` 仍是切换前的值

#### Scenario: 自动审批同样受启动开关约束

- **WHEN** 宿主没有 `--allow-auto-approval`，请求体写 `{"sandbox":"workspace-write","approval":"auto"}`
- **THEN** 返回 400 `PERMISSION_UNAVAILABLE`，`detail` 含 `--allow-auto-approval`

#### Scenario: 缺键与词表外取值被拒

- **WHEN** 请求体分别是 `{"sandbox":"read-only"}`、`{"sandbox":"yolo","approval":"ask"}`、`{"sandbox":"read-only","approval":"ask","proxy":"http://x"}`
- **THEN** 三次都是 400 `INVALID_ARGUMENT`，`last_seq` 不变

#### Scenario: 已结束会话是 404

- **WHEN** 对 `status=ended` 的会话发该请求
- **THEN** 返回 404 `SESSION_NOT_FOUND`，日志没有新增记录

#### Scenario: 只接受 POST

- **WHEN** 对同一路径发 `GET`
- **THEN** 返回 405；没有读取当前权限的端点

### Requirement: 已收尾成员的取消面是 200 `cancelled:false`

对磁盘索引里存在、且带 `parent_session_id` 的已收尾会话，`POST /sessions/{id}/cancel` SHALL 返回 `200` 与正文 `{"cancelled": false}`，MUST NOT 返回 `404`：同一条 `GET /sessions/{id}` 是 `200`，取消面 MUST NOT 与读面口径相反。索引里不存在该会话（含硬杀未闭合的日志）SHALL 返回 `404 SESSION_NOT_FOUND`。本端点 MUST NOT 因此改写任何日志，也 MUST NOT 复活会话。已收尾**根**会话（索引里存在但 `parent_session_id` 为空）的取消面不在本条范围内。

#### Scenario: 重启后取消已收尾成员

- **WHEN** 宿主重启后，对一个 `status == "ended"`、`parent_session_id` 非空的索引会话 `POST /sessions/{id}/cancel`
- **THEN** 状态码是 `200`，正文是 `{"cancelled": false}`；该会话的日志零写入

#### Scenario: 索引里不存在才是 404

- **WHEN** 对一个硬杀未闭合、不在索引里的成员 `POST /sessions/{id}/cancel`
- **THEN** 返回 `404 SESSION_NOT_FOUND`

### Requirement: 取消根轮级联成员

对正在跑一轮的根会话，`POST /sessions/{id}/cancel` SHALL 同步把它 roster 内仍活着的成员一并置取消位（`roster_root` 等于该根会话 id）；其中**正在跑一轮的**成员 SHALL 走自己的取消路径以 `session/end(ABORTED)` 收尾，而停在轮边界等消息（`idle`）的成员收到取消位后 SHALL 不等到消息就收尾、`stop_reason` 沿用它最后一轮 `turn/end` 的词（不新增词）。级联 MUST NOT 结束根会话、MUST NOT 清空它的队列、MUST NOT 命中别的根名下的成员。端点 MUST NOT 等成员收尾才返回，返回口径不变（有轮在跑 `202 {"cancelled": true}`）。

#### Scenario: 取消根轮带走运行中的成员

- **WHEN** 根会话正在跑一轮，它名下两个成员也在跑，客户端 `POST /sessions/{root}/cancel`
- **THEN** 响应是 `202` 与 `{"cancelled": true}`；两个成员的子日志都以 `session/end` 收尾且 `stop_reason == "ABORTED"`；活登记表里该根名下条目数为 `0`；`GET /sessions` 里这两条 `status == "ended"`；根日志该轮 `turn/end.stop_reason == "ABORTED"` 且根会话仍是 `idle`

#### Scenario: 别的根的成员不受牵连

- **WHEN** 两个根会话各自带着正在跑的成员，只取消其中一个根会话
- **THEN** 被取消根的成员按 `ABORTED` 收尾；另一个根的成员 `status` 与子日志 `last_seq` 都不变，子日志没有新增 `session/end`

### Requirement: 根空闲时取消不级联

根会话没有轮在跑时，`POST /sessions/{id}/cancel` SHALL 是 `200` 与正文 `{"cancelled": false}`，且 MUST NOT 级联到任何成员、MUST NOT 写任何记录；名下的成员 MUST NOT 因此改变状态。

#### Scenario: 根空闲不级联

- **WHEN** 根会话没有轮在跑（`idle`），它名下一个成员停在 `idle`
- **THEN** 响应是 `200` 与 `{"cancelled": false}`；该成员仍是 `idle`、子日志 `last_seq` 不变、没有任何新记录
