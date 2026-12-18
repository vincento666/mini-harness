## ADDED Requirements

### Requirement: 同一附件在会话内只编码一次 data URL

provider SHALL 按附件 id 与 mime 缓存 data URL：同一附件在同一 provider 实例内第一次构造 `data:<mime>;base64,<字节>` 后，后续轮次重发历史消息时 SHALL 复用该字符串，MUST NOT 每轮重新做 base64 编码。缓存键 MUST 使用内容寻址的附件 id（与降级副本 id），MUST NOT 使用消息下标或对象身份。字节仍 SHALL 按内容寻址从附件存储读取，日志里 MUST NOT 出现 base64。

#### Scenario: 两轮重发只编码一次

- **WHEN** 同一 provider 连续两次 `generate`，两次消息里都有同一个图片附件
- **THEN** `base64.b64encode` 只被调用 1 次，两次请求体里的 data URL 完全相同

#### Scenario: 不同附件各自编码

- **WHEN** 一条消息里有两个不同 id 的图片附件
- **THEN** 两个 data URL 各编码 1 次，互不覆盖

### Requirement: 模型拒绝图片 mime 时自动降级一次

当带图片的请求收到 HTTP 415，或 HTTP 400 且错误正文含 `unsupported`（大小写不敏感）或明确的图片拒绝措辞（如 `image too large`、`invalid image`、`unsupported image`）时，provider SHALL 在**同一次 `generate` 内**改用该附件的降级副本重发一次：原 WebP 用 PNG 副本，原 PNG 用 JPEG 副本。降级副本由壳在上传时生成，id 与 mime 随附件元数据进入日志；provider MUST NOT 自行做像素转码。

降级重发 MUST 只发生一次，MUST NOT 形成循环。降级后仍收到同样的拒绝时，provider SHALL 返回失败结果，`detail` MUST 含「模型不支持该图片格式」与「已自动降级一次」，MUST NOT 返回成功、MUST NOT 静默删除图片或改成纯文本而不留原因。

已降级过的附件 id SHALL 记在 provider 实例内；后续轮次遇到同一附件时 SHALL 直接使用降级副本，MUST NOT 再先发原格式。

#### Scenario: WebP 被拒后换 PNG 成功

- **WHEN** 第一次请求返回 415，附件有 PNG 降级副本，第二次请求返回 200
- **THEN** 第二次请求的图片 data URL 以 `data:image/png;base64,` 开头，调用返回正常回复

#### Scenario: 降级后仍失败是可见失败

- **WHEN** 第一次与降级后的请求都返回 415
- **THEN** 返回 `ProviderFailure`，`detail` 同时含「模型不支持该图片格式」与「已自动降级一次」，且请求最多发出 2 次

#### Scenario: 后续轮次直接使用降级副本

- **WHEN** 同一附件上一轮已降级成功，下一轮再次装配到它
- **THEN** 第一次请求就使用降级副本，MUST NOT 再发原 WebP

#### Scenario: 没有降级副本时直接可见失败

- **WHEN** 图片附件没有降级副本，provider 收到 415
- **THEN** 返回失败，`detail` 含「模型不支持该图片格式」，不发出第二次请求
