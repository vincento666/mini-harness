## ADDED Requirements

### Requirement: 附件上传是会话内的裸字节端点

宿主 SHALL 提供 `POST /sessions/{session_id}/attachments`：请求体是该文件的裸字节，`Content-Type` 是文件类型，`X-Attachment-Name` 是文件名。端点 SHALL 把字节写入宿主侧内容寻址存储，并返回 `201 {"id", "name", "mime", "bytes"}`，其中 `id` 是字节的 sha256 小写十六进制（64 字符）。端点 MUST NOT 接受 multipart 表单，MUST NOT 把字节或本地路径写进事件日志，MUST NOT 提供任何回读/下载路由（`GET` 与 `HEAD` 都是 405）。

字节判定 MUST 以内容为准：图片按 magic bytes 识别 `png` / `jpeg` / `gif` / `webp`；文本必须能按 UTF-8 解码且不含 NUL，MIME 归一为 `text/plain; charset=utf-8`；其余一律 `415 ATTACHMENT_TYPE_UNSUPPORTED`。`X-Attachment-Name` MUST 只取 basename、去掉路径分隔符与控制字符、长度 ≤ 120，缺失或清洗后为空是 `400 INVALID_ARGUMENT`。单文件上限 20 MiB，**按读流累计**判定，超限返回 `413 ATTACHMENT_TOO_LARGE` 且 MUST NOT 在存储里留下部分文件；全局 `REQUEST_BODY_LIMIT` MUST NOT 因此放宽。会话不存在是 `404 SESSION_NOT_FOUND`；并发与频率沿用既有 mutating 限速（`429 RATE_LIMITED`）。

相同字节重复上传 SHALL 返回同一个 `id` 且只落一份；文件权限 MUST 是 `0600`（目录 `0700`）。端点 MUST NOT 触发模型调用、MUST NOT 写任何 durable 事件。

#### Scenario: 上传返回内容哈希

- **WHEN** 向一个活会话 POST 一个 6.2 KB 的 PNG，`X-Attachment-Name: shot.png`
- **THEN** 返回 201，`id` 等于该文件字节的 sha256、`mime` 为 `image/png`、`bytes` 为 6349、`name` 为 `shot.png`；日志 `last_seq` 不变

#### Scenario: 同字节只存一份

- **WHEN** 同一份字节上传两次
- **THEN** 两次返回同一个 `id`，存储里只有一个对象文件

#### Scenario: 超限不留半截

- **WHEN** 上传一个 21 MiB 的 PNG
- **THEN** 返回 413 `ATTACHMENT_TOO_LARGE`，存储目录里没有这次上传产生的新文件

#### Scenario: 类型以内容为准

- **WHEN** 把一个 `.txt` 改名成 `.png` 上传
- **THEN** 端点按内容判定为文本（`text/plain`），不按扩展名报 `image/png`；音频或压缩包返回 415

#### Scenario: 文件名不成为路径

- **WHEN** `X-Attachment-Name: ../../etc/passwd`
- **THEN** 存下来的 `name` 是 `passwd`；存储路径只由 `id` 派生，不包含任何用户可控路径段

## MODIFIED Requirements

### Requirement: 消息开一轮，轮进行中排队

`POST /sessions/{id}/messages` SHALL 在会话空闲时开一轮、写 `user/message` 并返回 `202`；轮进行中再发 SHALL 进入深度为 1 的队列并返回 `202` 与 `queued: true`；队列已满 SHALL 返回 `429`；空消息 SHALL 返回 `400`。请求体 MAY 带 `attachments`（字符串数组，最多 4 个，每项是本会话上传过的 `id`）；`content` 非空**或** `attachments` 非空即视为非空消息，两者都空是 `400 INVALID_ARGUMENT`。未知、别处会话的或格式不合法的 `id` MUST 整体 `400 INVALID_ARGUMENT`，MUST NOT 落半条消息、MUST NOT 部分接受。附件元数据（`id` / `name` / `mime` / `bytes`）SHALL 写进 `user/message.payload.attachments`，队列项 MUST 携带同样的附件，出队后写出的记录与直接发送的逐字段相同。同一会话同一时刻 MUST NOT 有两轮在跑。

轮收尾后，只要队列非空，SHALL 先开会话队列里的下一条人类消息；队列为空且目标 `active`、已武装、还有轮次额度时，SHALL 自动开下一 goal 轮。也就是说 host 与 `chat` / `run` 共用同一套轮后收尾（见 `turn-loop` 的「轮后收尾只有一份实现」）；host MUST NOT 只执行 `/goal` 命令而不驱动轮次。

#### Scenario: 第二句在轮进行中排队

- **WHEN** 第一句已经让轮跑起来，立刻再 POST 一句
- **THEN** 第二次返回 202 且 `queued` 为 true，第一轮收尾后第二句自动开下一轮，日志里两条 `user/message` 的先后与请求一致

#### Scenario: 队列已满

- **WHEN** 已有一轮在跑、队列里已有一句，再 POST 第三句
- **THEN** 第三次返回 429

#### Scenario: 带附件的消息落盘元数据

- **WHEN** POST `{"content": "看图", "attachments": ["<sha256>"]}`
- **THEN** 返回 202，`user/message.payload.attachments` 恰为一条与上传响应同字段的记录，且不含任何 base64 或本地路径

#### Scenario: 只有附件也能开轮

- **WHEN** POST `{"content": "", "attachments": ["<sha256>"]}`
- **THEN** 返回 202 并开一轮，`user/message.payload.content` 为空串

#### Scenario: 未知附件整体拒绝

- **WHEN** POST 的 `attachments` 里有一个不存在或属于别的会话的 `id`
- **THEN** 返回 400 `INVALID_ARGUMENT`，该会话日志不新增 `user/message`，也不开轮

#### Scenario: 队列里的附件不丢

- **WHEN** 一轮正在跑时 POST 一条带附件的消息，随后第一轮收尾
- **THEN** 第二条 `user/message` 的 `attachments` 与请求一致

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
