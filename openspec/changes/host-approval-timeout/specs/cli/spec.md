# Spec Delta

## ADDED Requirements

### Requirement: host 的审批等待超时

`minihns host` SHALL 接受 `--approval-timeout SECONDS`：取值 SHALL 是 `>= 0` 的整数，缺省 `300`；`0` SHALL 表示无限等待。负数 SHALL 在绑定端口之前以退出码 2 结束、stderr 含 `INVALID_ARGUMENT`；非整数 SHALL 由参数解析以退出码 2 结束（文案按解析器标准错误，不要求 `INVALID_ARGUMENT`）。两者均 MUST NOT 创建会话日志。该选项 MUST NOT 出现在 `run` / `chat` / `serve` 的 flag 表中——这些入口给该参数 SHALL 按未知参数以退出码 2 结束。未来引入无人值守入口时，该入口 MUST NOT 接受 `0`（无限等待 + 无人 = 永久占用）。

#### Scenario: 缺省仍是 300 秒

- **WHEN** 执行 `minihns host --http` 且不给 `--approval-timeout`
- **THEN** 启动成功，`GET /health` 的 `capabilities.approval_timeout_seconds` 为整数 `300`

#### Scenario: 零表示无限等待

- **WHEN** 执行 `minihns host --http --approval-timeout 0`
- **THEN** 启动成功，`capabilities.approval_timeout_seconds` 为整数 `0`，且审批等待不因 300 秒或任何固定时刻自动塌成拒绝

#### Scenario: 负数在绑定前拒绝

- **WHEN** 执行 `minihns host --http --approval-timeout -1`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不绑定端口，session 目录没有新日志

#### Scenario: 非整数由解析器拒绝

- **WHEN** 执行 `minihns host --http --approval-timeout abc`
- **THEN** 退出码为 2，不绑定端口，session 目录没有新日志

#### Scenario: 其它入口没有该选项

- **WHEN** 执行 `minihns run --approval-timeout 0 -p "x"`
- **THEN** 以退出码 2 结束并报未知参数，不建日志
