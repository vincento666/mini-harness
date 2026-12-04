# 验证契约

**日期**：2026-12-04。这是人审的那一页；通过后进入 apply。

## 目标

把已存在的 `CommandRunner` 缝提升为会话组件：组合期选一次、记一次，运行期 `bash` 只经 `SessionComponents.runner` 取执行器；默认行为逐点不变，唯一可观察新增是 `session/start.payload.components` 多一条 `runner`。

## 可观察行为

1. 一次会话的 `session/start.payload.components` 有 10 条：前 9 条 id / version / config_hash 与改动前逐值一致，末项是 `runner`，id 为 `runner/posix` 或 `runner/win32`，载荷只有 `{id,version,config_hash}`，不含路径或密钥。
2. 在组合期注入一个带 `info`、记录调用并返回哨兵结果的 fake `CommandRunner`，`bash` 的 `tool/result` 来自它，且它记录到的入参是 `(command, 工作区根, timeout_seconds)`。
3. 有会话上下文时，即使 `bash_tool_definitions(runner=另一个)`，运行也走组件里的 runner；`default_command_runner()` 不被调用。
4. 默认组合下同一条命令的输出、退出码、超时与 spill 行为与改动前逐点一致；两次会话的 `runner` 身份稳定。
5. 子会话继承父组合的 `runner`（子会话里的 `bash` 用同一个执行器）。
6. 命令执行器不可用时仍是 `SANDBOX_UNAVAILABLE`、CLI 退出码 3，命令没有真正执行，不回退到未受限执行。
7. 无会话上下文的直接派发（仅测试辅助）仍可用注入的 `runner` 或平台默认；这条例外不与「真实会话只认组件」冲突。

## 判据

| 行为 | 判据 |
|---|---|
| 1 | `tests/test_components.py` / `tests/test_session_assembly.py`：默认清单 10 条、前 9 项不变、末项 `runner/<platform>` 三键；`session/start` 快照断言 |
| 2 | 注入 fake `CommandRunner`（带 `info`）到 `SessionComponents`，经会话执行 `bash`，断言结果与 spy 调用 |
| 3 | 同一会话里再用 `bash_tool_definitions(runner=other)` 派发，断言走组件；代码判据：`run_bash` 在 `context.session is not None` 时不展开 `default_command_runner()` |
| 4 | 改动前后同一命令的 `tool/result` 内容与退出码逐值一致；两次 `payload()` 的 `runner` 相等 |
| 5 | 子会话 `session/start.payload.components.runner` 与父相同；子会话 `bash` 用同一 runner |
| 6 | `tests/test_cli_runner_unavailable.py`：真实子进程退出码 3，日志 `error/fence.code == SANDBOX_UNAVAILABLE` |
| 7 | `dispatch_call`（无会话）注入 `runner` 仍生效；这是唯一允许的注入路径 |

## 坏法清单（变异种子）

1. `run_bash` 仍先 `default_command_runner()`，组件 runner 只在有会话时被绕过（伪抽离）。
2. 组件 runner 被忽略，真实会话始终用平台默认（抽了但没接）。
3. 有会话时注入参数仍覆盖组件（两个来源并存，行为随调用点漂移）。
4. `payload()` 仍返回 9 条，或把 `runner` 插在中间改变了前 9 项顺序 / id。
5. `DEFAULT_COMPONENTS` 漏填 `runner`（空实现或错平台），默认测试组合的 `bash` 行为变。
6. `info` 的 id 写进绝对路径 / 可执行文件 / 密钥，或同平台两次构造不稳定。
7. 子会话 `replace` 时丢掉 `runner`，子会话回落到平台默认。
8. `SandboxUnavailable` 被捕获后回退到未受限执行，或退出码不再是 3。

## 不验什么

- 不做 OS 级隔离 / 受限 adapter / `sandboxPolicy` profile（M15b）；不改围栏档位与 approval。
- 不改 `CommandResult`、`SandboxUnavailable`、进程收容与退出码 3 的既有映射。
- 不做组件目录发现、CLI overrides、运行中替换、HMR。
- 不改既有 9 项组件的顺序与语义；不把 `Verifier` 拉回 `SessionComponents`。
- 门禁只跑 `tests`；真实端点与 UAT 按流程另跑。

## 待裁决

无（若 apply 中出现「需要改 `CommandResult` / `SandboxUnavailable` / 围栏档位」「需要引入 OS 隔离」「需要改无会话派发语义」的分叉，按流程停下问人）。
