# Spec Delta: cli

## ADDED Requirements

### Requirement: host 的远程选项

`minihns host` SHALL 接受 `--tls-cert PATH`、`--tls-key PATH`、`--workspace PATH` 与可重复的 `--trusted-host AUTHORITY`；TLS 两项必须成对，`--trusted-host` 的取值必须是可解析的 `host` 或 `host:port`（非法值在启动期以退出码 2 拒绝），`--workspace` 缺省为启动目录。这些选项 MUST NOT 改变 `run` / `chat` / `serve` 的 flag 表。

#### Scenario: TLS 只给一半是启动错误

- **WHEN** 执行 `minihns host --http --tls-cert cert.pem`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不绑定端口

#### Scenario: trusted-host 可重复

- **WHEN** 执行 `minihns host --http --trusted-host a.example --trusted-host b.example:8443 --os-write-deny`（写拒绝后端可用）
- **THEN** 启动成功，两个 authority 都被信任栅栏接受

#### Scenario: 只给 trusted-host 不给写拒绝是启动错误

- **WHEN** 执行 `minihns host --http --trusted-host a.example`
- **THEN** 退出码为 2，stderr 说明反代可达需要 OS 写拒绝，不绑定端口

#### Scenario: 其它入口没有这些选项

- **WHEN** 执行 `minihns run --trusted-host a.example -p "x"`
- **THEN** 以退出码 2 拒绝未知参数
