## ADDED Requirements

### Requirement: model/request 记录本次请求的选择

系统 SHALL 在每条 `model/request` 的 payload 里记录该次请求**实际使用**的模型选择：`provider`（string）、`model`（string | null）、`base_url`（string | null）、`api_key_env`（string | null）、`window`（int）、`reserve`（int）；`provider` 为 `mock` 时 SHALL 另记 `fixture`（string），且 `model` / `base_url` / `api_key_env` 为 `null`。这组字段 MUST 取自该步真正使用的设置，MUST NOT 取自 `session/start` 的创建时快照；普通步、带 `purpose: compaction` 的摘要请求、请求级压缩后的重试步 MUST 同样携带。

`api_key_env` MUST 只记环境变量的**名字**；任何事件记录与 payload MUST NOT 出现密钥值（`event-log`「日志与事件里绝不出现密钥」不变）。

缺这组字段的旧记录 SHALL 是合法历史：读取 SHALL 按 `session/start.payload` 的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve` 解释，MUST NOT 视为损坏，MUST NOT 因此拒读；旧记录没有 `fixture` 时按宿主启动时的 fixture 解释（与改动前一致）。追加这些字段 MUST NOT 改变 `fold`、`replay`、窗口预算或入口对齐的结果；它们 MUST NOT 被当作 assistant 消息进入模型上下文。

#### Scenario: 普通步带全字段

- **WHEN** 一个非 mock 会话的一步调用了模型
- **THEN** 该 `model/request` 的 payload 含 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`，值与 `session/start.payload` 的对应项相同

#### Scenario: mock 步的端点字段为空

- **WHEN** 一个 `provider=mock` 的会话跑一步
- **THEN** 该 `model/request` 的 `provider` 是 `"mock"`、`fixture` 是 fixture 路径，`model` / `base_url` / `api_key_env` 都是 `null`

#### Scenario: 压缩请求也带

- **WHEN** 一次装配内压缩发出了摘要请求
- **THEN** 那条带 `purpose: compaction` 的 `model/request` 同样带全这组字段，`window` 是该轮使用的值

#### Scenario: 切换后相邻请求不同

- **WHEN** 会话内切换模型后跑下一轮
- **THEN** 切换前后的两条 `model/request` 的 `provider` / `model`（或 mock 的 `fixture`）不同，窗口字段取各自那轮的值

#### Scenario: 旧记录按创建时端点解释

- **WHEN** 读取一条只有 `step_id` 与 `tools` 的旧 `model/request`
- **THEN** 它被视为合法历史，选择按同一会话的 `session/start.payload` 解释；`fold` 与 `replay` 成功，预算读数不变

#### Scenario: 新字段不进模型上下文

- **WHEN** 一份带选择字段的日志被 `fold` 成模型消息
- **THEN** messages 里没有由这些字段派生的条目，折叠结果与加字段之前逐点相同
