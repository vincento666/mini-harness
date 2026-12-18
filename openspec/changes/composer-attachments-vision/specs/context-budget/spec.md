## ADDED Requirements

### Requirement: 图片与文本附件计入预算估算

`estimate_tokens` SHALL 把消息附件计入估算：每个图片附件按固定常量 `IMAGE_TOKEN_ESTIMATE = 1024` 计，每个文本附件按其字节长度除以 4 向上取整计。附件项 MUST NOT 被算成 0；同一消息的文本正文仍按既有公式计。常量 SHALL 定义在一个地方并被引用，MUST NOT 在多处各写一个数。

该估算 SHALL 参与压力预算与触发线判定，使「只发图片、正文很短」的消息也能触发压缩或 `CONTEXT_WINDOW_EXCEEDED`，MUST NOT 只依赖 provider 回报的 `input_tokens` 才发现超限。

#### Scenario: 四张图抬高估算

- **WHEN** 一条消息带 4 个图片附件、正文为空
- **THEN** `estimate_tokens` 比不带附件时多 4096

#### Scenario: 文本附件按长度

- **WHEN** 一条消息带一个 4000 字节的文本附件
- **THEN** 该附件贡献 1000，正文贡献不变

#### Scenario: 只有图片也会触发压缩

- **WHEN** 会话窗口很小、一条只带图片的消息使压力预算越线
- **THEN** 装配期先走压缩；压不动时以 `CONTEXT_WINDOW_EXCEEDED` 收尾，MUST NOT 把请求发出去
