# Spec Delta: fences

## MODIFIED Requirements

### Requirement: 围栏不做 OS 级强制

系统 SHALL 只由 harness 自身的路径判定与 CAS 判定实施**默认**围栏；默认配置 MUST NOT 依赖或承诺 Windows ACL、job object、受限令牌或 landlock 级别的强制。

当显式开启 `--os-write-deny` 时，系统 SHALL 在既有围栏之外再加一层**只作用于 `bash` 子进程**的 OS 文件写拒绝：`workspace-write` 下的命令只被允许写工作区根、系统临时目录与 `/dev/null`；`danger-full-access` MUST 绕过该层（与档位轴一致）；`read-only` 仍在派发前拒绝 `bash`，不进入该层。该层 MUST NOT 改变 `write` / `edit` 的路径判定、写前必读与 CAS，也 MUST NOT 承诺网络、进程可见性或读取限制。

#### Scenario: 默认不引入 OS 强制

- **WHEN** 不传 `--os-write-deny` 跑一次 `--sandbox workspace-write --yes`，命令写工作区外
- **THEN** 文件被创建；`tool/result` 的 `outcome` 为 `OK`；日志里没有 `error/fence`；`session/start.os_write_deny` 为 `false`

#### Scenario: 开启后工作区内写成功

- **WHEN** 在 macOS 上以 `--os-write-deny --sandbox workspace-write --yes` 跑一条只在工作区内创建文件的命令
- **THEN** 结果是 `OK`，文件存在，日志里没有 `error/fence`

#### Scenario: 开启后工作区外写被 OS 拒

- **WHEN** 在 macOS 上以 `--os-write-deny --sandbox workspace-write --yes` 跑一条写工作区外路径的命令
- **THEN** 文件没有被创建，命令以非零退出码结束（结果仍是 `OK` 的 `tool/result`，退出码与 stderr 在内容里）

#### Scenario: 最高档位绕过该层

- **WHEN** 以 `--os-write-deny --sandbox danger-full-access --yes` 跑一条写工作区外路径的命令
- **THEN** 文件被创建，命令不经过写拒绝层

#### Scenario: read-only 不进新层

- **WHEN** 以 `--os-write-deny --sandbox read-only` 请求一次 `bash`
- **THEN** 结果仍是既有围栏的 `DENIED_BY_FENCE`，`error/fence` 的 `code` 为 `SANDBOX_DENIES_WRITE`，命令没有被启动

#### Scenario: 协议设备不被误伤

- **WHEN** 开启写拒绝后在 `--sandbox workspace-write` 下让 `bash` 重定向到 `/dev/null`
- **THEN** 命令正常结束，结果是 `OK`，退出码为 0

#### Scenario: 执行期被 OS 拒不是围栏终止

- **WHEN** 开启写拒绝后命令成功启动，但其中一次写被 OS 拒绝
- **THEN** 结果是 `OK` 的 `tool/result`，内容里的退出码非 0；日志没有 `error/fence`，回合继续

#### Scenario: 拒绝只表现为结果与事件

- **WHEN** 一次越界写被拒
- **THEN** 拒绝只体现为 `tool/result`、`error/fence` 与退出码 3，进程没有未捕获异常，也没有对文件系统权限做任何改动（默认关闭时该条不变）

#### Scenario: 无后端平台即使最高档位也拒绝启动

- **WHEN** 在 Windows 上以 `--os-write-deny --sandbox danger-full-access` 启动
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，不建日志

### Requirement: error/fence 的 code 词表每个值可达

`error/fence` 的 `code` SHALL 是 `OUTSIDE_WORKSPACE`、`SANDBOX_DENIES_WRITE`、`SANDBOX_UNAVAILABLE`、`APPROVAL_DENIED`、`APPROVAL_UNAVAILABLE`；词表外的值 MUST NOT 被写出。

#### Scenario: 五类拒绝各有判据

- **WHEN** 跑完 M2 与 M15b 的围栏测试
- **THEN** 五个 `code` 每个都至少被一条测试断言到

## ADDED Requirements

### Requirement: OS 写拒绝的可用性是启动期事实且 fail closed

开启 `--os-write-deny` 时，系统 SHALL 在创建会话日志之前完成一次功能探针；探针失败或平台没有后端时 MUST 以退出码 2 结束、stderr 含 `SANDBOX_UNAVAILABLE`，且 MUST NOT 创建会话日志。运行期若 OS 写拒绝层在执行命令之前失败，系统 SHALL 按 M10 已定的路径塌成 `tool/result(outcome: DENIED_BY_FENCE)` 与 `error/fence(code: SANDBOX_UNAVAILABLE)`，MUST NOT 静默回退到未受限执行。

#### Scenario: 探针失败不建日志

- **WHEN** 在 Windows 上以 `minihns run --os-write-deny -p "x"`
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，会话目录没有新日志

#### Scenario: 运行期不可用不回退

- **WHEN** OS 写拒绝层在执行命令之前报不可用，此时跑一次会写工作区的 `bash`
- **THEN** 该调用是 `DENIED_BY_FENCE`，`error/fence` 的 `code` 是 `SANDBOX_UNAVAILABLE`，命令的副作用没有发生

#### Scenario: host 在绑定之前探针

- **WHEN** 以 `minihns host --http --os-write-deny` 启动且探针失败
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，端口没有被绑定，也没有会话日志

### Requirement: 开关与生效值可审计

`run`、`chat`、`host` SHALL 接受 `--os-write-deny`（默认关）。每次会话的 `session/start` SHALL 记录生效值 `os_write_deny`（布尔）；该值 MUST NOT 随单次工具调用改变。

#### Scenario: 默认值进日志

- **WHEN** 不带 `--os-write-deny` 创建一个会话
- **THEN** `session/start` 的 `os_write_deny` 为 `false`

#### Scenario: 开启值进日志

- **WHEN** 带 `--os-write-deny` 创建一个会话
- **THEN** `session/start` 的 `os_write_deny` 为 `true`
