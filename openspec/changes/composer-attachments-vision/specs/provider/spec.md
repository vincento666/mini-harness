## ADDED Requirements

### Requirement: 视觉开关决定图片是否进入请求

系统 SHALL 用该轮生效的 `vision`（布尔，默认 `false`）决定用户消息里的附件如何进入 `/chat/completions` 请求。`vision` 为真且附件是图片时，该条 user 消息的 `content` SHALL 是数组：先一个 `{"type": "text", "text": <正文>}`（正文为空时可省略），随后每个图片一个 `{"type": "image_url", "image_url": {"url": "data:<mime>;base64,<字节>"}}`，顺序与日志里的附件顺序一致。`vision` 为假时，同一消息的 `content` SHALL 保持字符串，每个附件替换为**稳定占位行** `[附件 <name>（<mime>, <bytes> 字节）：当前模型未开启视觉，未发送]`，MUST NOT 出现 `image_url`、`base64` 或附件本地路径。字节读不到时占位原因 SHALL 改为「附件字节不可读」，请求 SHALL 继续，MUST NOT 因此失败整轮。

文本附件 SHALL 内联为 `--- 附件 <name> ---` 块（无论 `vision` 真假）：单文件 ≤ 32 KiB 且单消息合计 ≤ 64 KiB 时内联，超限替换为占位行 `[附件 <name>：文本过大，未内联]`。占位行 MUST 是确定字符串，同一附件在重放、换模型与 resume 后 MUST 得到同一行。

`vision` 为假而消息里有图片时 MUST NOT 返回 provider 失败，MUST NOT 自动重试，MUST NOT 从请求里静默删掉附件且不留痕迹。多模态**输出**不在本 Requirement 内：回复仍只解析文本与工具调用。

#### Scenario: 开启视觉时图片进数组

- **WHEN** 一条 user 消息带一张 PNG 与正文「这是什么」，该轮 `vision` 为真
- **THEN** 请求体 `messages` 里该条的 `content` 是数组，第一项是文本、第二项 `image_url.url` 以 `data:image/png;base64,` 开头；其它消息形状不变

#### Scenario: 关闭视觉时是稳定占位

- **WHEN** 同一消息在该轮 `vision` 为假时发出
- **THEN** 该条 `content` 是字符串，含 `[附件 shot.png（image/png, 6349 字节）：当前模型未开启视觉，未发送]`，不含 `base64` 与 `image_url`

#### Scenario: 换模型不改日志

- **WHEN** 先在有视觉的模型上跑一轮，切到无视觉模型再跑一轮
- **THEN** 两轮的请求形状不同，但两轮读到的 `user/message` 与 `Message.attachments` 完全相同，日志不新增、不改写

#### Scenario: 字节缺失不失败

- **WHEN** 日志引用的附件对象在磁盘上不存在
- **THEN** 请求照发，占位行原因为「附件字节不可读」，该轮正常收尾

#### Scenario: 文本附件内联与上限

- **WHEN** 一条消息带一个 1 KiB 的 `.txt` 与一个 100 KiB 的 `.txt`
- **THEN** 前者内联进文本块，后者替换为「文本过大，未内联」占位行
