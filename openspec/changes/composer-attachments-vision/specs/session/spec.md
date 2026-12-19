## MODIFIED Requirements

### Requirement: 会话内模型选择与每轮重建

会话 SHALL 维护一个当前模型选择，由 `provider`、`model`、`base_url`、`api_key_env`、`window`、`reserve`、`vision` 组成（`provider=mock` 时另含 `fixture`）。`vision` 是布尔位，表示该模型能否理解图片；缺省为 `false`。宿主 MAY 在轮与轮之间替换该选择；替换 MUST 在**下一轮**的第一个 `step/start` 之前生效，MUST NOT 影响正在进行的轮，MUST NOT 重建 `SessionComponents`（工具面、记忆、技能、上下文/压缩/失败策略、审批门都不变）。每一轮开始时系统 SHALL 用该轮生效的选择提供 `Provider`，并把 `window` / `reserve` 作为该轮的设置；压缩触发线与压力预算 MUST 按该轮的值计算；该轮的 provider 请求 MUST 按该轮的 `vision` 决定图片是否进请求（见 `provider`「视觉开关决定图片是否进入请求」）。

选择 MUST NOT 表达为新 durable 事件类型；每次模型调用实际使用的选择 MUST 记录在同一条 `model/request` 的 payload 里（见 `event-log`「model/request 记录本次请求的选择」，含 `vision`）。`session/start.payload.model` / `base_url` / `api_key_env` / `window` / `reserve` / `vision` 与 `session/start.payload.components.provider` 是**创建时快照**，MUST NOT 因后续替换改写。

替换失败（未知 provider、非 mock 缺 `model` / `base_url` / `api_key_env`、密钥环境变量未设置或为空、mock 缺 `fixture`、`vision` 不是布尔）MUST 是 `MODEL_UNAVAILABLE` 结果；非法窗口（非正整数或 `window <= reserve`）MUST 是 `INVALID_ARGUMENT`。两种失败都 MUST 保持替换前的选择，MUST NOT 回落到任何默认模型，MUST NOT 自动重试，MUST NOT 留下待生效状态。

本 Requirement 是「会话级组件组合与清单」中「组合只在会话开始时发生；运行中的会话 MUST NOT 受后续替换影响」的**第一条例外**：替换只换 `Provider` 实例与该轮的 `window` / `reserve` / `vision`，MUST NOT 重新组合 `SessionComponents` 的任何一项。第二条例外是「会话内权限切换与每轮重建」，它只换该轮的 `sandbox` / `approval`；两条例外各自独立，同时待生效时都在同一轮边界装上。

跨重启恢复时，系统 SHALL 采用日志中**最后一条带 `provider` 的 `model/request`** 的选择字段重建 provider 与窗口；`provider=mock` 时 SHALL 取该记录的 `fixture`；`vision` 取该记录的 `vision`，缺字段时回落 `session/start.payload.vision`，再缺省为 `false`。没有这样的记录时 SHALL 回落 `session/start.payload` 的端点与窗口，mock 的 `fixture` 回落宿主启动值（与改动前一致）。恢复 MUST NOT 因旧日志缺选择字段而失败。

#### Scenario: 下一轮生效

- **WHEN** 空闲会话接受一次选择替换，随后收到一条新消息
- **THEN** 下一轮的第一条 `model/request` 带新选择，模型回答来自新 provider；替换前已落盘的记录逐字节不变

#### Scenario: 运行中的轮不被打断

- **WHEN** 会话正在跑一轮时接受替换
- **THEN** 该轮后续所有 `model/request` 仍带旧选择、`turn/end` 正常落盘；再下一条消息的那一轮带新选择

#### Scenario: 替换本身不落记录

- **WHEN** 接受一次替换后不再发送任何消息
- **THEN** 日志 `last_seq` 与替换前相同，事件词表没有新增类型

#### Scenario: 失败不改状态

- **WHEN** 替换请求指向未知 provider，或密钥环境变量未设置，或 `vision` 不是布尔
- **THEN** 结果是 `MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`；随后一条消息的 `model/request` 仍带替换前的选择

#### Scenario: 窗口随选择

- **WHEN** 替换把 `window` 从 128000 改成 8000
- **THEN** 下一轮的 `model/request.window` 是 8000；装配后预算读数超过新压力预算时先按新触发线压缩，压不动则以 `CONTEXT_WINDOW_EXCEEDED` 收尾且不调模型

#### Scenario: 视觉随选择

- **WHEN** 会话从有视觉的模型切到无视觉的模型，随后发送同一张图片
- **THEN** 下一轮 `model/request.vision` 为 `false`，请求体里该图是占位行；日志里的附件记录与切换前相同

#### Scenario: 跨重启恢复最后一次

- **WHEN** 会话切到 B 跑完一轮后宿主重启，客户端 resume 并发送消息
- **THEN** 新 `model/request` 的选择与 B 相同（含 `vision`），而不是 `session/start` 的创建值

#### Scenario: 组件不重建

- **WHEN** 一次会话内替换后继续跑
- **THEN** `session/start.payload.components` 与创建时逐项相同，工具面与审批门行为不变
