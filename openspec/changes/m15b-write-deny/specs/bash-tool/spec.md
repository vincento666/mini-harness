# Spec Delta: bash-tool

## ADDED Requirements

### Requirement: 写拒绝只包装 `bash` 的子进程

当 `--os-write-deny` 生效且档位为 `workspace-write` 时，`bash` SHALL 先经一层受限执行包装再启动；命令的工作目录、超时、输出截断与退出码语义 MUST NOT 改变。该层 MUST NOT 作用于 `read` / `write` / `edit` / `glob` / `grep`，也 MUST NOT 改变它们的路径判定。

#### Scenario: 工作目录与退出码不变

- **WHEN** 开启写拒绝后在 `--sandbox workspace-write` 下跑 `pwd` 与 `exit 7` 两条命令
- **THEN** 第一条输出工作区根的绝对路径，第二条内容里的退出码为 7，两条结果都是 `OK`

#### Scenario: 文件工具不吃这层

- **WHEN** 开启写拒绝后模型用 `write` 在工作区外写文件
- **THEN** 判定仍是既有的 `OUTSIDE_WORKSPACE` 围栏，不依赖 OS 拒绝，也不产生 `SANDBOX_UNAVAILABLE`

### Requirement: 可写根是显式清单

写拒绝层 SHALL 只放行三类可写位置：会话工作区根（解析符号链接后的真实路径）、系统临时目录（`tempfile.gettempdir()` 解析后的真实路径；macOS 通常是 `/private/var/folders/.../T`，`/tmp` 另按 realpath 加入）、`/dev/null`。清单之外的位置 MUST 被 OS 拒绝；清单 MUST NOT 被模型入参或客户端参数扩展。

#### Scenario: 临时目录可写

- **WHEN** 开启写拒绝后在 `workspace-write` 下让 `bash` 写系统临时目录里的一个文件
- **THEN** 文件被创建，结果是 `OK`

#### Scenario: 工作区符号链接不扩大边界

- **WHEN** 工作区内有一个指向工作区外的符号链接，命令经该链接写文件
- **THEN** 目标落在可写清单之外，写入被 OS 拒绝

#### Scenario: Linux 后端可用时同样约束

- **WHEN** 在提供 `bwrap` 后端的 Linux 上开启写拒绝
- **THEN** 工作区内写成功、工作区外写被拒；没有 `bwrap` 时启动按 `SANDBOX_UNAVAILABLE` 失败
