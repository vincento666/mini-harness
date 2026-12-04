# Spec Delta: tool-pipeline

## MODIFIED Requirements

### Requirement: CommandRunner 是 injectable 的缝

系统 SHALL 通过一个 `CommandRunner` 缝执行外部命令；至少提供 win32 与 posix 两个 adapter。`CommandRunner` MUST 提供 `info`（`id` / `version` / `config_hash`），并 SHALL 作为会话组件 `SessionComponents.runner` 在会话开始时组合一次。会话运行期的 `bash` MUST 只经 `SessionComponents.runner` 取执行器，MUST NOT 在工具层直接调用 `default_command_runner()`；子会话 MUST 继承父组合的 `runner`。无会话上下文的直接派发（仅测试辅助）MAY 使用注入的 `runner` 或按平台默认。命令执行器不可用时 SHALL 产出 `FenceCode.SANDBOX_UNAVAILABLE`，CLI 以退出码 3 结束，且 MUST NOT 回退到未受限的 runner。

#### Scenario: runner 不可用

- **WHEN** 注入一个构造即失败的 `CommandRunner` 并执行一次 `bash`
- **THEN** `error/fence` 的 `code` 为 `SANDBOX_UNAVAILABLE`，退出码为 3，命令没有真正执行

#### Scenario: 平台 adapter 选择

- **WHEN** 在 win32 上运行一次 `bash`
- **THEN** 使用的是 win32 adapter；在 posix 上使用 posix adapter
- **AND** 组件清单里的 `runner` id 分别为 `runner/win32` 或 `runner/posix`

#### Scenario: 运行期经组件取执行器

- **WHEN** 会话组合里注入一个记录调用、返回哨兵结果的 `CommandRunner`
- **THEN** `bash` 由它执行，`tool/result` 来自它的返回值
- **AND** 有会话上下文时，工具定义闭包里注入的另一个 `runner` 不被采用；`default_command_runner()` 不会被执行
