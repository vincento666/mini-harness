## ADDED Requirements

### Requirement: `user/message` 用定位符记录附件

`user/message` 的 payload MAY 追加 `attachments`：一个数组，每项恰为 `{id, name, mime, bytes}`，`id` 是内容 sha256、`bytes` 是非负整数。payload MUST NOT 出现附件字节、base64、宿主本地路径或 provider URL。没有附件的消息 SHALL 写空数组或省略该键；读取方 MUST 把缺键当作「没有附件」，MUST NOT 视为损坏。

折叠 SHALL 把 `attachments` 原样挂到 `Message.attachments`（`id/name/mime/bytes`）；`snapshot` 的 `messages[*]` SHALL 含同一份元数据。附件 MUST NOT 改变 `content` 的文本、MUST NOT 生成额外事件类型、MUST NOT 参与 `model/request` 的选择字段。

#### Scenario: 带附件的记录可读回

- **WHEN** 写入一条 `attachments: [{id, name, mime, bytes}]` 的 `user/message` 并折叠
- **THEN** 得到的 `Message.attachments` 与 payload 逐字段相同，`content` 不变

#### Scenario: 旧记录仍然合法

- **WHEN** 读取一条没有 `attachments` 键的旧 `user/message`
- **THEN** `Message.attachments` 是空列表，折叠不报错，`schema_version: 2` 的判定不变

#### Scenario: 字节不进日志

- **WHEN** 上传并发送一张图片后检查会话日志
- **THEN** 该行没有 `base64`、没有本地路径、没有 `data:` 前缀；只有 `id` / `name` / `mime` / `bytes`
