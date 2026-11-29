# 设计：进程收容（M15a）

> **人裁（2026-11-28，AskUserQuestion）**：① POSIX **不做**硬杀（不引入 supervisor / reaper，边界对齐 DSH）；② Windows job object **本轮写**，用假 API 单测；③ 超时/取消的收尾语义改为 **SIGTERM → 3 秒 → SIGKILL**（对齐 DSH）。

## D0 DSH 事实（一手）

出处：`deepseek-ai/deepseek-harness` 提交 `47f943859bef60e4160492346772ded9b24f765a`（2026-08-13）。

- **树根**：POSIX 用 `detached: true` 让子进程自成进程组；Windows 无组，按根 pid 用 `taskkill /PID <pid> /T /F`（`packages/subprocess/subprocess-local/src/spawn.ts:350-361`、`:276-282`）。
- **终止阶梯**：`terminate()` 是唯一终止动词——`SIGTERM` → `graceMs` 定时器 → `SIGKILL`，全部作用于整组；定时器保持 ref，父进程不能先于 escalation 退出（`spawn.ts:439-453`）。`graceMs` 在 bash 执行器默认 **3000ms**（`packages/shell/bash-local/src/index.ts:34-35`、`:105-112`）。
- **整棵树静默**：`waitForExit()` 轮询 `process.kill(-pid, 0)`，不是只等直接子进程；Linux 上再查 `/proc` 排除「整组只剩僵尸」（`spawn.ts:380-410`、`process-inspector.ts:98-117`）。
- **优雅退出**：服务在 `process.prependListener('exit')` 里对所有活句柄同步 `terminateForHostExit()`（= `SIGKILL` 整组 / `taskkill`），dispose 则先 `terminate()` 再 `await waitForExit()`（`subprocess-local/src/index.ts:47-102`）。测试覆盖 `process.exit()`、未捕获异常、未处理拒绝三种触发（`tests/process-exit.spec.ts:141-173`）。
- **版本差（重要）**：本仓库引用纪律钉的是 `47f943859bef60e4160492346772ded9b24f765a`（2026-08-13）。该提交上 POSIX 用 detached 进程组、Windows 用 `taskkill /T /F`，**没有** job object、**没有** pdeathsig；host 退出靠 `process.prependListener('exit')` 同步强杀。
- **master 后来补了原生收容**：`packages/subprocess/win32-process`（目录历史最早 2026-08-20）与归档 note `2026-08-28-subprocess-native-containment`（Archived 2026-09-30）——Linux 普通命令进临时 **user-systemd scope**（`setsid`/reparent 的后代仍在 cgroup 内），Windows 由**私有 runner 拥有 unnamed kill-on-close Job**、target 以 suspended 创建、assign 后 resume，再经 IPC 交回结果；**macOS 明确不在该决策内，保留 PGID fallback**（note「Consequences」节）。
- **由此修正的口径**：Windows job 不是「DSH 没有、我们多加」，而是「DSH master 有、本 change 取简化形态」；POSIX 的硬杀边界在 **macOS 上与 DSH 一致**，在 **Linux 上比 master 弱**（我们没有 scope）。

| 机制 | DSH master | 本 change | 结论 |
|---|---|---|---|
| Windows 硬杀 | runner-owned job + suspended assign + IPC | 宿主自入 job（`KILL_ON_JOB_CLOSE`） | simplified |
| Linux 逃逸后代 | user-systemd scope | 进程组 | simplified |
| macOS 硬杀 | PGID fallback，不保证 | 同 | aligned |
| TERM → grace → KILL | `graceMs` 默认 3000 | 固定 3 秒 | aligned（去可配置性） |
| 整树静默 | `waitForExit` 轮询 + Linux `/proc` | 轮询 + 2 秒上界 | aligned（加上界） |
| 宿主可观察退出 | `'exit'` 同步强杀 | `atexit` + `run` 的 SIGTERM | aligned + added（SIGTERM） |
| 子进程环境 | `scrubbedParentEnv`（KEY/PASSWORD/SECRET/TOKEN/`DSH_*`） | 无（继承全部环境） | **未对齐，另议** |

## D1 登记表与退出收尾

新增 `tools/process_containment.py`：

- 进程内单例 `_Registry`，`dict[int, str]`（key：POSIX 为 `pgid`、Windows 为根 `pid`；value 为平台标签）。`start_new_session=True` 保证 `pgid == 子进程 pid`，所以登记时机就是 `Popen` 返回之后。
- 首次登记时装 `atexit` 钩子；钩子对每棵树同步强杀，逐棵 `try/except` 吞掉「已经没了」，绝不抛异常（退出阶段抛异常会盖掉真正的退出码）。
- `atexit` 覆盖：正常返回、未捕获异常、`sys.exit`。**不覆盖** `SIGKILL`（记录为边界，见 D4）。
- `run` 路径额外装一个 SIGTERM 处理器：先收树，再恢复默认处理器并用 `os.kill(os.getpid(), SIGTERM)` 重新自杀——退出码仍是 143，不把 SIGTERM 悄悄变成「正常取消」。`serve` / `host` 已有 stop 事件与 `shutdown(state)` 的取消路径，不重复装。
- 注销在 `finally` 里做：树已经收干净才注销，避免「注销了但还在跑」。

## D2 收尾阶梯与静默等待

`_terminate_tree()` 改成有阶梯、且返回前确认树静默：

1. POSIX：`killpg(pgid, SIGTERM)`；Windows：`taskkill /T /F` 并 `await process.wait()` 后返回（无 TERM 语义，与 DSH 一致）。
2. POSIX：边轮询 `kill(-pgid, 0)` 边 `await process.wait()` 回收直接子进程；轮询间隔 20ms，上限 **3 秒**（`GRACE_SECONDS`）。组消失即返回。
3. 到点还在：`killpg(pgid, SIGKILL)`，再等最多 2 秒（`KILL_WAIT_SECONDS`）。仍可见则往 stderr 写一行「进程树 <pgid> 在 SIGKILL 后仍可见」，**不**把工具结果改成失败——收不干净是宿主的观察，不是命令的语义。
4. 收尾窗口内把 SIGINT 设为 `SIG_IGN`，结束后恢复：避免用户连按 Ctrl-C 打断清理、留下半棵树。

为什么轮询而不是事件：macOS 没有 `pidfd`；20ms × 3s 的代价只在超时路径上发生，正常命令零开销。

`TOOL_TIMEOUT` 的语义不变（`bash_tools.py` 不动），但实际返回时刻晚一个 grace——手册里要写明「超时 3 秒的命令，墙钟约 6 秒」。

## D3 Windows job object（假 API 单测）

`install_kill_on_close_job()`：

- `CreateJobObjectW(None, None)` → `SetInformationJobObject(hJob, JobObjectExtendedLimitInformation=9, info)`（`BasicLimitInformation.LimitFlags = 0x2000`，即 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`）→ `AssignProcessToJobObject(hJob, GetCurrentProcess())`。
- 句柄存模块级变量，进程活多久留多久；**从不显式 Close**——最后一个句柄关闭就是硬杀触发器，宿主正常退出时也由它兜底收后代。
- 把**宿主自己**放进 job，而不是逐个 assign 子进程：子进程自动继承 job 成员身份，没有「spawn 之后、assign 之前孙进程已经跑起来」的竞态。
- 失败（非 win32 / API 缺失 / assign 被拒，例如外层 job 不支持嵌套）：返回 `False`，往 stderr 告警**一次**，`bash` 继续跑。fail-open 的理由：DSH 本身没有这层，fail-closed 会让受限终端里的 `bash` 全废。
- 单测注入 `JobApi` 假实现（`create_job` / `set_kill_on_close` / `assign_current_process` / `close`），断言调用序列、flag 值、失败路径只告警一次；真机行为留给 Windows UAT（触发条件见 D6）。

## D4 平台边界：硬杀与「静默」的判据

| 场景 | POSIX | Windows |
|---|---|---|
| 超时 / 取消 | TERM → 3s → KILL，等到组消失 | `taskkill /T /F`，等直接子进程退出 |
| 宿主正常退出 / 未捕获异常 / SIGTERM | `atexit`（或 SIGTERM 处理器）同步 KILL 整组 | 同左（`taskkill`）+ job 兜底 |
| 宿主被 `SIGKILL` | **不保证**（无 pdeathsig、无旁观者） | job 的 kill-on-close 保证整棵树被内核收掉 |

「静默」的判据：POSIX 是 `kill(-pgid, 0)` 抛 `ProcessLookupError`；`PermissionError` 视为仍存在。Windows 直接子进程退出就是可观察边界（DSH 同样没有组探活，`spawn.ts:386-390`）。

## D5 与规格、文档的关系

- 新增 `process-containment` 能力：登记、退出收尾、阶梯、Windows job。`bash-tool` 的既有 Requirement 不改——它承诺「不留后代」，本 change 提供可验证的实现，不把实现手段写进工具契约。
- `docs/reference/host-security-threat-model.md` 第 3 条从「job object / kill-on-close / 进程组」改写为实际保证矩阵（D4 那张表的口径）。

## D6 风险与 deferred

- **超时结果晚 3 秒**：`timeout_seconds=1` 的命令墙钟约 4 秒，UAT 与文档都要写明，避免被当成卡死。
- **收尾期间 SIGINT 被忽略**（最多 5 秒）：用户第二次 Ctrl-C 不生效。这是有意的取舍——半棵树比多等几秒更糟。
- **Windows 真行为未验**：本机 macOS，只能证明 ctypes 调用序列与降级路径；真机（job 生效、嵌套 job 被拒）留给 UAT，触发条件写进 tasks 的 2.x。
- **deferred：inherited-pipe 的 drain grace**。命令 `cmd &` 出去的后代握着 stdout 管道时，`communicate()` 仍要等到超时才返回（DSH 用同一个 `graceMs` 兜住这个）。触发条件：出现「命令已经退出、工具却报超时」的真实案例时另开 change，不塞进 M15a。
- **deferred：POSIX 硬杀收容**。触发条件：无人值守壳要在 POSIX 上跑不可信中长任务，或出现真实的孤儿事故。
