## ADDED Requirements

### Requirement: provider 只依赖 events 与 contracts

`src/mini_harness/provider/**` 内的任何模块 SHALL 只 import `mini_harness.events`、`mini_harness.contracts` 与 provider 包自身的模块；MUST NOT import `mini_harness.attachments` 或任何其它顶层模块。附件字节 SHALL 由调用方以「按附件 id 读字节」的能力注入 provider（`read_attachment(attachment_id) -> bytes | None`），provider MUST NOT 自行推导附件存储路径、MUST NOT 自行校验附件 id 形状、MUST NOT 触碰文件系统。

#### Scenario: provider 包不 import attachments
- **WHEN** 扫描 `src/mini_harness/provider/**` 全部模块的 import 语句
- **THEN** 没有任何一条指向 `mini_harness.attachments`，且顶层依赖集合是 `{events, contracts, provider}` 的子集

#### Scenario: 门禁拦下回潮
- **WHEN** 在 provider 的某个模块里重新写入 `from mini_harness.attachments import ...`，并运行 `scripts/check-import-boundaries.py`
- **THEN** 退出码为 1，stderr 含 `provider -> attachments（provider 只允许 contracts, events）`

#### Scenario: 字节读取来自注入的能力
- **WHEN** provider 收到一条带附件的 user 消息并需要字节
- **THEN** 它调用注入的 `read_attachment(attachment_id)` 取字节，自己不读路径、不认存储布局

### Requirement: 附件处理行为不随依赖方向改变

provider 对附件的处理 SHALL 与读取能力注入前逐点相同：开启视觉时图片以 `data:<mime>;base64,...` 进 content parts，关闭视觉时出稳定占位行，字节读不到时只换占位原因而不失败整轮，文本附件按单文件 32 KiB 与单消息合计 64 KiB 内联、超限只出「文本过大」占位，图片格式被模型拒绝时用降级副本重发一次，data URL 在会话内只编码一次。

#### Scenario: 注入方式换了，请求体不变
- **WHEN** 用同一个附件存储分别构造「注入读取能力」的 provider，跑视觉开启、视觉关闭、字节缺失、文本超限四类判据
- **THEN** 请求体、占位文案与失败详情与注入前逐点相同

#### Scenario: 未注入读取能力按读不到处理
- **WHEN** 构造 provider 时没有给 `read_attachment`，随后发一条带附件的 user 消息
- **THEN** 该附件按「附件字节不可读」出占位行，回合不失败、不抛异常

#### Scenario: 读不到只换原因
- **WHEN** 注入的读取能力对某个附件 id 返回 `None`
- **THEN** 该附件出「附件字节不可读」占位行，同一条消息里的其它附件与正文照常处理

### Requirement: 附件存储布局只有一处真源

附件的存储路径派生（`<root>/<2hex>/<64hex>`）与 id 形状校验 SHALL 只由 `mini_harness.attachments` 拥有；装配层 SHALL 在 `build_provider` 一处把 `attachment_root` 转成注入 provider 的读取能力，宿主与 CLI 的调用点 SHALL NOT 因此改变签名。

#### Scenario: 宿主调用点不变
- **WHEN** 宿主在装配期与会话内切换模型时构造 provider
- **THEN** 仍按 `attachment_root=state.attachments.root` 调用 `build_provider`，签名与调用点不变，读取能力在这一层内部接好
