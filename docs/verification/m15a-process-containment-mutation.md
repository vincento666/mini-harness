# m15a-process-containment — 变异记录

**状态**：**6 个种子全部被杀**（2026-11-29）。注入点集中在 `src/mini_harness/tools/process_containment.py`；
每个变异注入后只跑 `tests/test_process_containment.py`，回滚用 `git checkout --`（代码已先提交）。
其中 M2 / M5 首轮存活，补判据后第二轮被杀——过程记在下面的「教训」。

## 第一轮

| 变异 | 注入点 | 结果 | 杀死它的判据 / 观察 |
|---|---|---|---|
| M1 只发 SIGTERM 就返回 | `terminate_tree` 在 `killpg(TERM)` 后直接 `return` | 杀死 | `test_a_term_friendly_command_gets_a_cleanup_window`、`test_an_ignoring_command_is_killed_after_the_grace`：前者连清理窗口都没等到，后者 1 秒就返回且后代仍活 |
| M2 只等直接子进程 | `_wait_group` 去掉 `not _group_alive(pid)` 两处 | **存活** | 现有命令里根进程也忽略 TERM，`returncode` 永远不会先变，整组判据被掩盖 |
| M3 `atexit` 只注销不杀 | `kill_all` 只 `self._trees.clear()` | 杀死 | `test_a_leftover_tree_stays_registered_and_can_be_killed`、`test_atexit_kills_a_leftover_when_the_host_exits`、`test_run_exits_143_and_reaps_the_tree_on_sigterm` |
| M4 job flag 写成 0 | `_KILL_ON_JOB_CLOSE = 0` | 杀死 | `test_install_job_wires_kill_on_close_before_assign`：断言期望 `0x2000` |
| M5 收尾窗口不忽略 SIGINT | `_ignoring_sigint` 只 `yield`，不装 `SIG_IGN` | **存活** | 首轮注入后 pytest 以 `KeyboardInterrupt` 中断整个会话（exit 2、无 `FAILED`），不算死在断言上 |
| M6 SIGTERM 处理器返回 0 | 处理器改成 `sys.exit(0)` | 杀死 | `test_run_exits_143_and_reaps_the_tree_on_sigterm`：期望 `-15` / `143` |

## 补齐判据后的第二轮

| 变异 | 新增判据 | 结果 | 观察 |
|---|---|---|---|
| M2 | `test_a_surviving_descendant_forces_the_kill_even_if_the_root_dies`：命令 `(trap '' TERM; exec sleep 30) & echo $! > pid; sleep 30`，根进程被 TERM 打死、后台后代忽略 TERM | 杀死 | 变异下根一死就返回（约 1s），忽略 TERM 的后代残留；正确实现等满 3 秒宽限后 SIGKILL 整组 |
| M5 | `test_sigint_during_cleanup_does_not_interrupt_it`：在子进程里于 1.5s 向自己发 SIGINT（落在 3 秒宽限内） | 杀死 | 变异下子进程以 `KeyboardInterrupt` 退出（rc=1，断言失败）；正确实现忽略 SIGINT，清理跑完、rc=0、后代消失 |

## 教训

- **M2 存活说明「根活着」掩盖了整组判据**：原判据的命令里根进程自己忽略 TERM，`returncode` 永远不会
  先变，「只等直接子进程」与「等整组」没有区别。要区分这两者，命令必须构造「根死、后代活」——
  `(trap '' TERM; exec sleep 30) &` 的后代持有 `SIG_IGN`，而外层 shell 保持默认处置。
- **M5 第一次让 pytest 非零退出，但不是判据在说话**：在主进程里注入信号会把 `KeyboardInterrupt`
  抛到事件循环层，pytest 直接中断会话，既不打印 `FAILED` 也不跑完其余判据。按
  `merge-reasoning-stream-mutation.md` 的纪律（「变异必须死在断言上，不能死在类型错误上」），
  把信号注入移到子进程：子进程非零退出、后代残留，两条都是可断言的观察。
- 注入脚本继续坚持「先 `assert` 目标文本存在」：`ruff format` 改写过目标块时，静默 no-op 会让变异
  假绿（`default-session-workspace-mutation.md` 的 M2 踩过）。

## 覆盖

六个种子对应 `verification-contract.md`「坏法清单」的六条，无遗漏；M1–M6 均落在 POSIX 收尾路径
与 Windows job 封装上。Windows 真机行为仍不在本变异的证明范围内（假 API 单测，见契约「不验什么」）。
