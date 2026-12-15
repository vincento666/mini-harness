# Spec Delta: bash-tool

## ADDED Requirements

### Requirement: Windows 的写拒绝后端是 AppContainer + 工作区 ACL

系统 SHALL 在 Windows 上提供 `--os-write-deny` 的后端，语义与 POSIX 两个后端同形：`probe()` 证明可用，`confine()` 只回答「包成什么 argv」。`confine()` SHALL 返回启动器 argv（`python -m mini_harness.tools.write_deny_windows --workspace <realpath> -- <command>`）；启动器 SHALL 用 AppContainer profile 的包 SID 给会话工作区根与容器临时目录各补一条带继承的修改 ACE、并把这两个目录的强制完整性标签降为 Low，然后用带 `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 的 `STARTUPINFOEX` 启动 `cmd.exe /c <command>`。命令的工作目录、输出、超时与退出码语义 MUST NOT 改变；子进程的 `TMP` / `TEMP` SHALL 指向容器临时目录。启动器准备失败 MUST 以非零退出码（`125`）结束且 MUST NOT 起一个未被约束的子进程。平台不是 Windows、或系统版本低于 Windows 8 时 `probe()` MUST 抛 `SandboxUnavailable`，`--os-write-deny` 因此以 `SANDBOX_UNAVAILABLE` fail closed。该后端 MUST NOT 改变 `read` / `write` / `edit` / `glob` / `grep` 的路径判定，也 MUST NOT 让 `danger-full-access` 档位以外的调用绕过它。

#### Scenario: 工作区内写成功

- **WHEN** 在 Windows 上开启写拒绝、`--sandbox workspace-write` 下跑 `echo inside > inside.txt`
- **THEN** 进程以退出码 0 结束，`inside.txt` 出现在工作区根之下且内容是 `inside`

#### Scenario: 工作区外写被拒

- **WHEN** 同一会话里跑 `echo nope > %USERPROFILE%\minihns-s4-<pid>.txt`
- **THEN** 该文件不存在，命令的退出码非 0

#### Scenario: 平台或版本不满足时 fail closed

- **WHEN** 在非 Windows 上调用 `probe()`，或在低于 Windows 8 的系统上开启写拒绝
- **THEN** `probe()` 抛 `SandboxUnavailable`，宿主在建日志之前以 `SANDBOX_UNAVAILABLE` 退出（退出码 2）

#### Scenario: 启动器准备失败不偷跑

- **WHEN** 启动器拿不到包 SID，或补 ACL 的 `icacls` 返回非零
- **THEN** 它以退出码 125 结束并在 stderr 留下一行原因，**没有**子进程被启动

#### Scenario: 容器临时目录可写

- **WHEN** 开启写拒绝后让 `bash` 往 `%TMP%` 写一个文件
- **THEN** 写入成功；该路径解析到容器 profile 下的 `AC\Temp`，不是用户的 `%TEMP%`
