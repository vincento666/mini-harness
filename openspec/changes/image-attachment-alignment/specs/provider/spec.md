## ADDED Requirements

### Requirement: 同一附件在会话内只编码一次 data URL

provider SHALL 按附件 id 与 mime 缓存 data URL：同一附件在同一 provider 实例内第一次构造 `data:<mime>;base64,<字节>` 后，后续轮次重发历史消息时 SHALL 复用该字符串，MUST NOT 每轮重新做 base64 编码。缓存键 MUST 使用内容寻址的附件 id（与降级副本 id），MUST NOT 使用消息下标或对象身份。字节仍 SHALL 按内容寻址从附件存储读取，日志里 MUST NOT 出现 base64。

#### Scenario: 两轮重发只编码一次

- **WHEN** 同一 provider 连续两次 `generate`，两次消息里都有同一个图片附件
- **THEN** `base64.b64encode` 只被调用 1 次，两次请求体里的 data URL 完全相同

#### Scenario: 不同附件各自编码

- **WHEN** 一条消息里有两个不同 id 的图片附件
- **THEN** 两个 data URL 各编码 1 次，互不覆盖
