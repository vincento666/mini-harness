## ADDED Requirements

### Requirement: 门禁脚本以冻结锁执行

`scripts/bootstrap.sh`、`scripts/pre-commit.sh`、`scripts/gates.sh`、`scripts/coverage-report.sh` SHALL 以 `UV_FROZEN=1 uv run --frozen` 调用 uv，MUST NOT 使用会重新解析依赖的裸 `uv run`。锁文件与项目声明不一致时，脚本 SHALL 以非零退出码失败并把错误原文写到 stderr，MUST NOT 自行改写锁文件。

#### Scenario: 锁过期时脚本失败而不是自动修锁

- **WHEN** 在锁文件与 `pyproject.toml` 不一致的状态下跑 `./scripts/bootstrap.sh`
- **THEN** 脚本退出码非零，stderr 含 uv 的解析/锁错误原文，`uv.lock` 的内容没有被改写

#### Scenario: 锁一致时脚本正常完成

- **WHEN** 在锁与声明一致的状态下跑 `./scripts/bootstrap.sh`
- **THEN** 脚本退出码为 0

### Requirement: 门禁跑 pytest 前先建 basetemp 父目录

`scripts/gates.sh` SHALL 在调用 pytest 之前为 `--basetemp` 的**父目录**执行 `mkdir -p`，使父目录不存在时 pytest 仍能创建 basetemp。缺少父目录时 pytest 报出的 `FileNotFoundError` MUST NOT 出现。

#### Scenario: 父目录不存在时门禁不再批量报错

- **WHEN** `.tmp/` 不存在时以 `--basetemp=.tmp/gates` 跑 `scripts/gates.sh`
- **THEN** pytest 正常创建 `.tmp/gates`，没有用例以 `FileNotFoundError` 失败

### Requirement: 壳门禁单独打印内核与壳的差分判据

`scripts/shell-gates.sh` SHALL 独立执行一次内核 fold 与壳 reducer 的差分判据，并把捕获帧在两侧的消息序列逐条相等的结论原文打印到输出。差分判据 SHALL 以 `--frozen` 方式调用 uv，MUST NOT 使用裸 `uv run --project ..`。

#### Scenario: 差分判据自成一个步骤

- **WHEN** 跑 `./scripts/shell-gates.sh`
- **THEN** 输出中有一段独立的差分结论（逐条相等的消息序列），该步骤不依赖 `npm run test` 的汇总行
