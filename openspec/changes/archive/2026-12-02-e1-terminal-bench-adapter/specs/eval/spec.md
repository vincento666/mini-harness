# Spec Delta: eval

## ADDED Requirements

### Requirement: Harbor adapter 只转交、不判成功

系统 SHALL 提供 `scripts/eval/harbor_adapter.py` 作为 Harbor 容器内的 agent adapter：读取 instruction、在指定 workspace 运行 `minihns run --yes`、把会话 JSONL 与结果写到 `--logs-dir`。adapter MUST NOT 解析或写 `/logs/verifier`，MUST NOT 自行判 success；reward 与 success MUST 由 Harbor 的 `tests/test.sh` 决定。adapter MUST 遵守 `--timeout-sec`：超时 MUST 终止子进程、写 `agent_result.json` 并以非 0 退出。

#### Scenario: 日志落到 Harbor 约定目录

- **WHEN** 调用 adapter 并给 `--logs-dir`
- **THEN** 该目录出现会话 JSONL 与 `agent_result.json`，adapter 不写 `/logs/verifier`

#### Scenario: 超时不挂死

- **WHEN** 子进程运行超过 `--timeout-sec`
- **THEN** adapter 返回非 0，`agent_result.json.timed_out` 为 `true`

#### Scenario: 缺 instruction 被拒

- **WHEN** `--instruction-file` 不存在
- **THEN** adapter 以非 0 退出并给出可读错误，不启动子进程

### Requirement: 凭据与日志不含密钥

adapter SHALL 只从环境变量读取 provider 密钥，MUST NOT 把密钥写进命令行、结果文件或日志；复制到 `--logs-dir` 的 stdout / stderr MUST 先做 redact。`MINIHNS_HOME` MUST 指向 `--logs-dir` 下的可写目录。

#### Scenario: 日志脱敏

- **WHEN** 环境里存在 `OPENROUTER_API_KEY` 且子进程把它打进 stderr
- **THEN** `--logs-dir` 下的日志中该值被替换为 `[REDACTED]`
