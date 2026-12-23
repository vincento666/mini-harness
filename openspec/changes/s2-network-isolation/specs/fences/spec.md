# Spec Delta: fences

## MODIFIED Requirements

### Requirement: 围栏不做 OS 级强制

系统 SHALL 只由 harness 自身的路径判定与 CAS 判定实施**默认**围栏；默认配置 MUST NOT 依赖或承诺 Windows ACL、job object、受限令牌或 landlock 级别的强制。该 Requirement 的标题描述的是默认配置；显式开启时由本条第二段与下方新增要求扩展。

当显式开启 `--os-write-deny` 时，系统 SHALL 在既有围栏之外再加一层**只作用于 `bash` 子进程**的 OS 沙箱：`workspace-write` 下的命令只被允许写工作区根、系统临时目录（`tempfile.gettempdir()` 解析后的真实路径；macOS 通常是 `/private/var/folders/.../T`，`/tmp` 另按 realpath 加入）与 `/dev/null`；`danger-full-access` MUST 绕过该层（与档位轴一致）；`read-only` 仍在派发前拒绝 `bash`，不进入该层。该层 MUST NOT 改变 `write` / `edit` 的路径判定、写前必读与 CAS。该层 SHALL 同时对 `bash` 施加**敏感路径读隔离**：家目录下的 `~/.ssh`、`~/.config/minihns`、`~/.aws`、`~/.kube`、`~/.docker` 在 `workspace-write` 下 MUST NOT 可读；`~/.gitconfig` MUST NOT 被遮蔽；遮蔽 SHALL 压过工作区绑定（工作区恰好落在某个敏感路径里时仍以遮蔽为准）。该层 SHALL 另外按下方「OS 沙箱默认拒绝出站网络」默认拒绝 `bash` 子进程的出站网络；进程可见性不在该层承诺内。`danger-full-access` MUST 同样绕过读隔离与网络拒绝；`read-only` 不进该层。Windows 上该层 MUST NOT 承诺读隔离或网络隔离（S4 待裁决），无后端平台仍按「无后端平台即使最高档位也拒绝启动」处理。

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

### Requirement: OS 沙箱默认拒绝出站网络

开启 `--os-write-deny` 且档位为 `workspace-write` 时，`bash` 子进程 SHALL 默认不能建立出站网络连接：Linux SHALL 用私有网络命名空间（bwrap `--unshare-net`），macOS SHALL 用 Seatbelt `(deny network-outbound)`；macOS 的 deny MUST 排在 `(allow default)` 之后。系统 SHALL 提供显式 opt-in（provider 的 `allow_network=True`，默认 `False`）才放行出站网络；opt-in 时 Linux MUST NOT 加 `--unshare-net`，macOS SHALL 在 deny 之后补 `(allow network-outbound)`。实现 MUST NOT 依赖 `bash` 内部的命令过滤，MUST NOT 改变 harness 自身 provider 调用的网络。`danger-full-access` MUST 绕过网络拒绝；`read-only` 不进该层。该要求 MUST NOT 承诺域名白名单、出站代理或 TCP/UDP 的细分策略；Windows 上 MUST NOT 承诺网络隔离（S4 待裁决）。

#### Scenario: 默认连不上回环端口

- **WHEN** 父进程在回环上监听一个端口，`--os-write-deny --sandbox workspace-write` 下让 `bash` 用子进程连接它
- **THEN** 子进程以非零退出码结束，连接没有被父进程 accept，结果里没有连接成功的标记

#### Scenario: opt-in 才放行

- **WHEN** 同一个回环端口，provider 以 `allow_network=True` 装配后让 `bash` 连接
- **THEN** 子进程以 0 退出码结束，父进程 accept 到连接

#### Scenario: 探针与实跑同配方

- **WHEN** 以默认配置跑启动期探针
- **THEN** 探针 argv 与实跑 argv 都含 `--unshare-net`；探针失败时按既有契约 `SANDBOX_UNAVAILABLE` 退出 2

#### Scenario: 最高档位绕过网络拒绝

- **WHEN** 以 `--os-write-deny --sandbox danger-full-access` 跑一条 `bash` 命令
- **THEN** 该命令不经过 OS 层（网络拒绝不套），与「最高档位绕过该层」同一判据
