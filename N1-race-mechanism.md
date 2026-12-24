# 机制说明：这个修复是「消除竞态」还是「降低概率」

对象：`change/ctrl-c-after-session-end@aa4db3e`（PR #190，base `exp/agent-team-0.1.5`）。
下文行号都指 `aa4db3e` 的树。

## 0. 结论

**消除，不是降低概率**——对被判的那一类事件（「会话已经收尾之后再来的取消」）而言，修复后不存在
「送达时间落在哪个窗口」这个随机变量：判据的投递点由「`session/end` 已落盘」触发，而
「`session/end` 落盘 ⇒ 控制台静音已装」是同一线程内的语句顺序，不是时间猜测。
样本量只用来否决「修复无效」，不用来证明「消除」（见第 4 节）。

## 1. 测试当前逻辑：不再盲发 40 次

`tests/test_cli_chat.py::test_ctrl_c_at_the_prompt_ends_the_session_without_traceback`（L910 起）：

| 位置 | 内容 |
|---|---|
| L971 | `_send_ctrl_c(process.pid)` —— **场景本身**：提示符上的一次取消（应当结束会话，退出码 0） |
| L972–973 | 关 stdin（管道上的阻塞读不响应 Ctrl-C，给一个 EOF 让解释器回到字节码边界） |
| L978–990 | `wait_for(...)`：20 s 上限，`process.poll()` 提前死则跳出；超时走 `pytest.fail`，带 `rc` / teardown 标记 / 每份日志大小 / stdout 尾 120 字 / stderr 尾 600 字 |
| L992 | `wait_for(lambda: _has_session_end(tmp_path), …)` —— 先等 `session/end` **落盘** |
| L993 | `wait_for(teardown_mark.exists, …)` —— 再等子进程进到**解释器收尾**（注入的 `sitecustomize.__del__` 写下标记再睡 1 s，它活在 `_PySignal_Fini` 之后） |
| L996 | `_send_ctrl_c(process.pid)` —— **只发这一发** |
| L1000–1001 | `assert returncode == 0` / `assert "Traceback" not in chat_stderr`（断言未放宽） |

全文 `range(40)` 计数 = **0**：盲发循环已经删掉，两段等待是按「先落盘、再收尾」的顺序串起来的，
不是等其中任意一个。两个 `wait_for` 的失败模式是「红 + 诊断」，不会静默变绿。

## 2. 修复的同步点与因果链

`src/mini_harness/cli/main.py`：

- L1112 `def finish()`；L1122 `signal.signal(signal.SIGINT, _suppress_sigint)`；
  L1123 `_mute_console_cancel()`；L1124 `return end_session(...)`（`session/end` 在 `end_session` 里写）。
- L606–L622 `_mute_console_cancel()`：win32 上 `SetConsoleCtrlHandler(NULL, TRUE)`（L622），
  同步返回；在 POSIX 上 L617–L618 直接 return。

因果链（每一步都是顺序，不是概率）：

1. `finish()` 里 `_mute_console_cancel()`（L1123）**先于** `end_session()`（L1124）执行 → 单线程语句顺序；
2. `session/end` 是 `end_session()` 写的 → 所以「盘上有 `session/end`」⇒「静音已装」；
3. 判据观察到 `session/end` 之后才发那一发（L992 → L996）→ 观察在写入之后，发送在观察之后，
   控制台派发在发送之后 → **那一发必然在静音之后被派发**；
4. 静音装在控制台层，位于 Python 信号处理器**之下**：`_PySignal_Fini` 之后即使 SIGINT 被
   `PyOS_setsig(SIG_DFL)` 换回默认处置，也没有事件被派发到本进程的处理器链 → CRT 默认处置
   （`ExitProcess(STATUS_CONTROL_C_EXIT)`）不会发生。

所以修复不是「把窗口缩窄到测试大概率打不中」，而是**把被判事件的发生条件从「时间」换成「因果」**：
修复前判据靠「40 发里总有一发落在窗口里」（概率）；修复后判据只需要「一发，且这一发的派发在
盘上标记之后」（必然）。

## 3. 还有没有窗口（逐条，不掩盖）

| 区间 | 实际行为 | 判据能否命中 | 是否概率性 |
|---|---|---|---|
| 进程创建 → CLI 装 SIGINT 处理器 | 平台默认处置，进程被杀 | 命中不了：测试先等 `> ` 提示符上屏才发第一发，此时处理器早已装好 | 是，但不属本缺陷（「启动期按 Ctrl-C 杀进程」是产品行为） |
| 处理器安装 → `finish()` | 真的有取消语义（取消当前段 / 结束会话） | 会命中（L971 那一发就是） | 不是洞，是设计 |
| L1122 → L1123（换处理器到静音之间） | Python 层已 no-op；掉进来不杀进程 | 可以命中，安全 | 几微秒，且安全；顺序反了才会开洞（`b9a8c8a` 首跑 windows 红的正是这个） |
| L1123 之后 → 进程退出（含 `_PySignal_Fini`、CRT 收尾） | 控制台不派发 CTRL_C | 就是 L996 那一发 | **全封，非概率** |
| `CTRL_BREAK_EVENT` | 不在静音范围（MSDN：`NULL, TRUE` 只忽略 CTRL_C） | 判据只发 CTRL_C，命中不了 | **未覆盖**，明确记下 |
| `TerminateProcess` / taskkill | 不受任何处理器影响 | 不适用 | 不在本判据语义内 |

即：仍有两处「不是 0 就不是 0」的地方——**启动期**与**CTRL_BREAK**——它们都不是本判据所判的事件，
本 change 也没有声称覆盖它们。

## 4. 结论与统计口径

- 定性：**消除**（针对「会话收尾之后再来的 CTRL_C」）。
- 定量（撤修复 = 变异 `dd368f8`）：25 轮喷雾 **24 红**；修复后 **0/25**、窗口模式 **0/10**；
  windows 整跑两次全绿（`51616777309`/`159542366498`、`51620133486`/`159553700565`）。
- 但要说清楚：`0/25` 单靠样本只能给出 **p < 12%** 的上界（rule of three，3/25≈0.12）。
  「消除」的依据是第 2 节的因果链，不是这 25 个样本；样本只负责否决「修复没起作用」。

## 5. 今后判「竞态类红」的口径（建议）

1. 判据里出现「反复投递/反复轮询直到某事件出现」= 竞态嫌疑：先问**这一发落在哪个语义区间**，
   不要先加重试、加 sleep、加样本。
2. 判「消除」只认可复述的 happens-before 链：触发投递的依据必须是被测进程**已写盘**、且那次写盘
   的语句在「目标安装点」**之后**的状态——否则只能说「概率降低」。
3. 样本量只能否决、不能证明：全绿 N 轮只给出 p < 3/N 的上界，不许写成「已根治」。
4. 残留未覆盖区必须逐条列出（本 change：启动期、`CTRL_BREAK`、`TerminateProcess`），
   不许用一句「已修复」盖过去；与判据无关的（如 `0xC000013A` 的 C 层跳数）标 inferred。

## 6. 证据索引

- 分支 `change/ctrl-c-after-session-end@aa4db3e`；PR #190（draft，base `exp/agent-team-0.1.5`）
- 变异分支 `change/ctrl-c-after-session-end-mutation-v2@dd368f8` → gates run `51616790917` / job
  `159542414064`（目标用例 `FAILED … assert 4294967295 == 0`）
- 压测：run `51627307391`（base job `159577694334`：window 9/10、spray 12/25；merge187 job
  `159577693930`：9/10、9/25；fix job `159577694401`：0/10、0/25）
- 差分取证报告：`N1-windows-ctrl-c-diff-report.md`（同份在 `probe/merge-187@6a722f9`）
