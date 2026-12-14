## MODIFIED Requirements

### Requirement: 窗口预算由 window 与 reserve 两个参数决定

系统 SHALL 用 `--window`（默认 128000）与 `--reserve`（默认 8192）决定一次 run 的窗口预算；两者取值 MUST 是 ≥ 1 的整数，CLI 上的非法取值 SHALL 在 session 开始之前以退出码 2 结束并在 stderr 输出 `INVALID_ARGUMENT`，宿主上的非法取值（`POST /sessions/{id}/model`）SHALL 以 `400 INVALID_ARGUMENT` 拒绝且不改会话状态。有效值 SHALL 进 `session/start` 的 payload（`window` 与 `reserve`），作为**创建时快照**。

会话内替换模型选择时 `window` / `reserve` MAY 随之改变：每一轮的预算 MUST 用该轮生效的值，MUST NOT 把 `session/start` 的快照当作后续轮的唯一来源；该轮实际使用的值 SHALL 记进同轮每条 `model/request` 的 `window` / `reserve`（见 `event-log`）。替换后的值 MUST 满足 `window > reserve` 且两者都是正整数。

#### Scenario: 默认预算进 payload

- **WHEN** 一次 run 不带 `--window` 与 `--reserve`
- **THEN** `session/start` 的 payload 里 `window` 为 128000、`reserve` 为 8192

#### Scenario: 非法窗口取值不产生日志

- **WHEN** 执行 `minihns run -p "x" --window 0`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建任何 session 日志

#### Scenario: 每轮预算取该轮生效的值

- **WHEN** 会话从 `window=128000` 切到 `window=8000` 后跑一轮
- **THEN** 该轮所有 `model/request` 的 `window` 都是 8000，压缩触发线与压力预算按 8000 计算；`session/start` 仍保留创建时的 128000

#### Scenario: 切换时的非法预算不改状态

- **WHEN** 宿主收到把 `window` 设成小于等于 `reserve` 的替换请求
- **THEN** 返回 400 `INVALID_ARGUMENT`；下一轮的预算与 `model/request.window` 仍是替换前的值
