# Spec Delta

## ADDED Requirements

宿主对**自己启动的进程树**负什么责任：怎么登记、超时或取消时按什么阶梯收、宿主退出前收到什么程度、Windows 上靠什么兜住硬杀。它管的是「收自己启动的进程」，不是围栏（`fences` 管的是「不让模型越界」），两者不能互相替代。边界（人裁 2026-11-28）：POSIX 上宿主被 `SIGKILL` 之后**不保证**无残留——没有 `PR_SET_PDEATHSIG`，也不引入旁观的 supervisor / reaper；与 DSH 的边界一致（`deepseek-ai/deepseek-harness@47f9438`，`packages/subprocess/subprocess-local/src/index.ts` 的 `'exit'` 钩子在硬杀下跑不到）。

### Requirement: bash 的进程树是可寻址的一组

系统 SHALL 让每次 `bash` 启动的进程树成为可被宿主单独寻址的一组：POSIX 上子进程 MUST 是独立进程组的组长（`pgid == 根 pid`），Windows 上以根 `pid` 标识整棵树。树在启动后 SHALL 进入宿主的活动登记表，正常结束 SHALL 注销。

#### Scenario: 命令跑在自己的进程组里

- **WHEN** 一条 `bash` 命令输出 `ps -o pgid= -p $$` 与 `$$`
- **THEN** 两个数字相等（POSIX），且与宿主自身的进程组不同

#### Scenario: 结束的树不再被登记

- **WHEN** 一条命令正常结束，随后宿主触发收尾
- **THEN** 收尾不会再对这条命令的进程组发信号，也不会因它报错

### Requirement: 超时或取消按 SIGTERM → 3 秒 → SIGKILL 收尾

`bash` 超时或被取消时，系统 SHALL 先向整棵树发 `SIGTERM`，最多等 **3 秒**；树未退出 SHALL 再发 `SIGKILL`，并在返回前确认树已静默（POSIX：进程组不再存在；Windows：根进程已退出）。Windows 无 TERM 语义，SHALL 直接 `taskkill /T /F`。收尾 MUST NOT 改变工具的结果词：超时仍是 `TOOL_TIMEOUT`。

#### Scenario: 收到 TERM 的命令能自己清理

- **WHEN** 一条命令捕获 `SIGTERM`、写下一个标记文件后退出，而它已超过 `timeout_seconds`
- **THEN** 标记文件存在，进程树在 3 秒内消失，结果仍是 `TOOL_TIMEOUT`

#### Scenario: 忽略 TERM 的命令被强杀

- **WHEN** 一条命令 `trap '' TERM` 并启动一个长跑的后代，随后超时
- **THEN** 3 秒后整组被 `SIGKILL`，工具返回时用 `ps` 查不到该组里的任何进程

#### Scenario: 返回时树已经静默

- **WHEN** 一条命令的后代在超时后仍试图写工作区
- **THEN** 工具返回之后不再出现它写出的新内容（收尾是「等到静默」，不是「发完信号就返回」）

### Requirement: 宿主可观察退出前收掉所有登记树

宿主在 Python 可观察的退出路径上（正常返回、未捕获异常、`sys.exit`、`run` 收到 `SIGTERM`）SHALL 在进程结束前对所有登记树同步发 `SIGKILL`。`serve` / `host` 的优雅关闭 SHALL 继续走取消会话的路径，登记表只作兜底。`run` 的 SIGTERM 处理器 MUST NOT 改写退出码语义：收完树后 SHALL 以 143 结束。

#### Scenario: 命令留了后台进程，宿主退出后它不在了

- **WHEN** 一条命令 `sleep 60 &` 之后立刻返回，会话正常结束
- **THEN** 宿主进程退出后，那个 `sleep` 的 pid 不再存在

#### Scenario: 未捕获异常也收

- **WHEN** 会话因未捕获异常结束进程
- **THEN** 登记表里的树在进程消失前已被强杀，退出码仍反映原来的错误

#### Scenario: run 被 SIGTERM 终止

- **WHEN** `minihns run` 执行期间收到 `SIGTERM`
- **THEN** 进程以 143 结束，登记表里的进程树全部消失

### Requirement: Windows 宿主加入 kill-on-close job

在 win32 上，宿主 SHALL 在第一次启动子进程之前把自己放进一个设置了 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` 的 job object，并保持句柄直到进程结束；子进程通过继承成为 job 成员。安装失败 SHALL 只告警一次并继续执行命令（fail-open），MUST NOT 让 `bash` 因此不可用。

#### Scenario: 硬杀宿主后后代被内核收掉

- **WHEN** win32 上宿主在执行一条命令期间被硬杀
- **THEN** 该命令启动的后代进程随 job 关闭被系统终止

#### Scenario: job 装不上时 bash 仍可用

- **WHEN** job 安装失败（例如外层 job 不允许嵌套）
- **THEN** stderr 出现一次告警，命令照常执行并返回它自己的退出码
