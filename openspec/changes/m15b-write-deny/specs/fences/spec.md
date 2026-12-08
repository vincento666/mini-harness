# Spec Delta: fences

## MODIFIED Requirements

### Requirement: 工作区边界只约束会改动的操作

系统 SHALL 要求 `write` 与 `edit` 的目标路径解析后落在工作区根之内；`read`、`glob`、`grep` MUST NOT 受该边界约束。边界判定发生在执行之前。没有目标路径的会改动工具（`bash`）MUST NOT 被**边界轴**判定：它对边界的唯一体现是命令的工作目录固定为工作区根，档位轴照常约束它（ADR-0008）。其中「`bash` 不被边界轴判定」这一句不因 `--os-write-deny` 改变——开启后 `bash` 仍不被边界轴判定，只是额外受 OS 写拒绝层约束（见「OS 写拒绝的可用性是启动期事实且 fail closed」）；`write` / `edit` 的边界判定始终适用。

#### Scenario: 越界写被拒
- **WHEN** 工作区为 `<dir>` 且模型 `write` 一个解析后在 `<dir>` 之外的路径
- **THEN** 该调用产出 `outcome: DENIED_BY_FENCE` 的 `tool/result`，且该路径上没有任何文件被创建或修改

#### Scenario: 读工作区外不受边界约束
- **WHEN** 模型 `read` 一个工作区之外的绝对路径
- **THEN** 结果是 `OK`，run 不因边界而终止

#### Scenario: 边界轴对 bash 恒真
- **WHEN** 一次 `--sandbox workspace-write` 的 run 里 `bash` 在工作区内写一个文件
- **THEN** 结果是 `OK`，日志里没有 `error/fence`

#### Scenario: 未开启写拒绝时两个档位对 bash 没有可观察差别
- **WHEN** 未开启 `--os-write-deny`，同一条命令分别在 `--sandbox workspace-write` 与 `--sandbox danger-full-access` 下各跑一次
- **THEN** 两次的 `tool/result.outcome` 相同，围栏没有对命令实际写到哪儿做任何判定

### Requirement: 围栏不做 OS 级强制

系统 SHALL 只由 harness 自身的路径判定与 CAS 判定实施**默认**围栏；默认配置 MUST NOT 依赖或承诺 Windows ACL、job object、受限令牌或 landlock 级别的强制。该 Requirement 的标题描述的是默认配置；显式开启时由本条第二段与下方新增要求扩展。

当显式开启 `--os-write-deny` 时，系统 SHALL 在既有围栏之外再加一层**只作用于 `bash` 子进程**的 OS 文件写拒绝：`workspace-write` 下的命令只被允许写工作区根、系统临时目录（`tempfile.gettempdir()` 解析后的真实路径；macOS 通常是 `/private/var/folders/.../T`，`/tmp` 另按 realpath 加入）与 `/dev/null`；`danger-full-access` MUST 绕过该层（与档位轴一致）；`read-only` 仍在派发前拒绝 `bash`，不进入该层。该层 MUST NOT 改变 `write` / `edit` 的路径判定、写前必读与 CAS，也 MUST NOT 承诺网络、进程可见性或读取限制。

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

#### Scenario: 围栏层拒绝只表现为结果与事件

- **WHEN** 一次越界写被**围栏层**拒绝（工作区边界或档位轴，不是 OS 层）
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

开启 `--os-write-deny` 时，系统 SHALL 在创建会话日志之前完成一次功能探针；探针失败或平台没有后端时 MUST 以退出码 2 结束、stderr 含 `SANDBOX_UNAVAILABLE`，且 MUST NOT 创建会话日志。运行期若 OS 写拒绝层在**启动子进程之前**报不可用，系统 SHALL 按 M10 已定的路径塌成 `tool/result(outcome: DENIED_BY_FENCE)` 与 `error/fence(code: SANDBOX_UNAVAILABLE)`，MUST NOT 静默回退到未受限执行。包装器已经启动、随后自身失败的情形不在本句承诺内（见 design §3.4 的已知边界）。

#### Scenario: 探针失败不建日志

- **WHEN** 在 Windows 上以 `minihns run --os-write-deny -p "x"`
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，会话目录没有新日志

#### Scenario: 运行期不可用不回退

- **WHEN** OS 写拒绝层在执行命令之前报不可用，此时跑一次会写工作区的 `bash`
- **THEN** 该调用是 `DENIED_BY_FENCE`，`error/fence` 的 `code` 是 `SANDBOX_UNAVAILABLE`，命令的副作用没有发生

#### Scenario: host 在绑定之前探针

- **WHEN** 以 `minihns host --http --os-write-deny` 启动且探针失败
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，端口没有被绑定，也没有会话日志

### Requirement: 开关与请求值可审计

`run`、`chat`、`host` SHALL 接受 `--os-write-deny`（默认关）。每次会话的 `session/start` SHALL 记录**开关请求值** `os_write_deny`（布尔），它不代表每次调用都实际套了 OS 层（`danger-full-access` 会绕过）；该值 MUST NOT 随单次工具调用改变。

#### Scenario: 默认值进日志

- **WHEN** 不带 `--os-write-deny` 创建一个会话
- **THEN** `session/start` 的 `os_write_deny` 为 `false`

#### Scenario: 开启值进日志

- **WHEN** 带 `--os-write-deny` 创建一个会话
- **THEN** `session/start` 的 `os_write_deny` 为 `true`
