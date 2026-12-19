## ADDED Requirements

### Requirement: 图片附件按像素尺寸估算 token

`estimate_tokens` SHALL 用图片附件的像素尺寸估算，MUST NOT 对每张图使用固定常量。估算 SHALL 同时参考两种主流口径并取较大者：

- Anthropic 口径：`ceil(width * height / 750)`；
- OpenAI 512px tile 口径：先把图片等比缩到最长边 ≤2048，再把短边缩到 ≤768，`tiles = ceil(w / 512) * ceil(h / 512)`，估算为 `85 + 170 * tiles`。

取较大者是为了在预算守卫上宁可高估、不要低估。代码 SHALL 注明这是估算，与真实计费可能有偏差，MUST NOT 把估算值写成厂商账单。

旧日志的附件没有尺寸字段时，估算 SHALL 按文件字节大小分档（不再使用固定 1024）：≤64 KiB 计 256，≤512 KiB 计 768，≤4 MiB 计 1536，更大计 2560。文本附件仍按字节长度除以 4 向上取整。

#### Scenario: 估算随尺寸变化

- **WHEN** 同一会话分别装配 512×512 与 2048×2048 的 PNG 附件
- **THEN** 后者的估算严格大于前者，且差值等于两条公式取较大者后的差

#### Scenario: 四张大图抬高预算

- **WHEN** 一条消息带 4 个 2048×2048 的图片附件、正文为空
- **THEN** `estimate_tokens` 等于 4 倍单张估算，且明显大于 4096

#### Scenario: 旧附件按字节分档

- **WHEN** 一条旧日志的图片附件只有 `bytes`、没有宽高
- **THEN** 估算按 64 KiB / 512 KiB / 4 MiB 分档，不再固定 1024

#### Scenario: 报告文本附件

- **WHEN** 一条消息带一个 4000 字节的文本附件
- **THEN** 该附件贡献 1000，正文贡献不变
