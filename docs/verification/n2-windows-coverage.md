# N2 · Windows 覆盖率收口（`_stop` 改 CTRL_BREAK + 平台不可达块排除）

**分支**：`change/n2-plus-shell-encoding`（组合 PR [#206](https://github.com/vincento666/mini-harness/pull/206)，N2 与壳编码修复同支；N2 自身分支 `change/windows-coverage-n2-v2` / [#203](https://github.com/vincento666/mini-harness/pull/203) 为来源，自 `exp/agent-team-0.1.5@1140016` 切出，含 N1）
**决策**：[ADR-0078](../adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md)
**当前结论的 run**：[51675637020](https://github.com/vincento666/mini-harness/actions/runs/51675637020)（PR 事件，头 `de62226`）。下文的「结论」一律以它为准；早先的 `51642452148` 只作历史，见 §7。

## 1. 判据

1. `windows-latest` 的 `coverage report --fail-under=94` 退出码 **0**；
2. `ubuntu-latest` 不低于 **94.40%**（base `exp/agent-team-0.1.5@3673af1` 实测 94.39%）；
3. 每一条排除都能逐条说出理由，且能被 CI 日志审计；
4. `ruff` / `mypy --strict` 三端绿（Windows 端那 9 条 win32 欠账已由 [#202](https://github.com/vincento666/mini-harness/pull/202) 在 base 上修掉，历史读数见 §7「历史」）。

## 2. 基线（measured，旧 base `exp/agent-team-0.1.5@1140016`，历史）

> 本节是 N2 开工时的基线，**不是当前结论**；当前读数见 §5 与 §7。base 换到 `exp/agent-team-0.1.5@3673af1` 后分母是 `9587`（windows `725` / 92.44%，dispatch [51671254613](https://github.com/vincento666/mini-harness/actions/runs/51671254613)）。

| 端 | run / job | 语句 | 未覆盖 | TOTAL |
|---|---|---|---|---|
| windows | [51620133486](https://github.com/vincento666/mini-harness/actions/runs/51620133486) / 159573835776 | 9582 | 722 | **92.47%**（红：< 94） |
| ubuntu | 同上 / 159573835827 | 9582 | 507 | 94.71% |

净差 **215 行**，逐文件对账（windows 未覆盖 − ubuntu 未覆盖）：

| 文件 | 差额 | 归类 |
|---|---|---|
| `cli/web.py` | **+115** | 测量丢失：`_stop` 的 `terminate()` = `TerminateProcess`，web 子进程不落 partial |
| `tools/process_containment.py` | +34 | 30 平台不可达（POSIX 收尾原语）+ 4 可执行未测（`posix_only` 跳过的判据） |
| `tools/fences.py` | +33 | 平台不可达（Windows 在 `os.name == "nt"` 处就返回 `_windows_key`） |
| `cli/host.py` | +30 | 可执行未测（测量丢失）：`tests/test_host_remote.py::_stop` 的 `terminate()` 在 POSIX 是 SIGTERM、在 Windows 是硬杀 |
| `session/host.py` | +2 | 同上（远程固定工作区的读侧校验） |
| `tools/write_deny.py` | +2 | POSIX 后端（mac / bwrap）在 Windows 不可达——**本次白名单外，未排除** |
| `tools/bash_tools.py` | +1 | POSIX 形态分支——白名单外，未排除 |
| `cli/provider_store.py` | −2 | Windows 上多测到两行（`%APPDATA%` 分支），反向 |

## 3. 第一半：修测量（`tests/test_cli_web.py`）

`_stop` 在 Windows 上从 `terminate()` 改成往**子进程独占的那张控制台**广播 `CTRL_BREAK_EVENT`：

- web / host 都把 `SIGBREAK` 收成同一个停止事件（`cli/web.py:_install_stop_handlers`、`cli/host.py:_install_stop_handlers`），这一发走「正常返回 0」的收尾路径，`coverage run` 的 partial 落盘；
- 子进程用 `CREATE_NEW_CONSOLE` 起：广播的粒度是整张控制台，组号只能是 0（非零时函数返回成功但组内收不到）；与 pytest 共用一张会把测试进程一起打死；
- 投递者是一次性子进程（一个进程只能挂一张控制台），它装系统级 `SetConsoleCtrlHandler` 回调把自己摘出射程，读数落临时文件——只装 Python 的 `SIGBREAK` 处理器不够（helper 被自己那一发打死）；
- 「忽略 Ctrl-C」位只关 `CTRL_C`，管不到 `CTRL_BREAK`，所以不需要 `tests/cli_blackbox.py` 那张中转进程；
- `returncode == 0` 的断言从「仅非 Windows」扩到两端：优雅收尾成了 Windows 上也必须成立的事实。

**与 N1（`_mute_console_cancel()`）的交互**：`_mute_console_cancel()` 只在 `chat` 会话收尾时调（`src/mini_harness/cli/main.py`，`_chat_session` 的收尾分支），它打开的是**当前控制台**的「忽略 CTRL_C」位；`web` / `host` 子进程由 pytest 直接起，不经过 chat 的收尾路径，且该位按 Win32 定义只忽略 `CTRL_C`、**不忽略 `CTRL_BREAK`**——两者不共享控制台、也不共享被忽略的事件，故不冲突。可复核的事实是 `cli/web.py` 的缺号回到与 ubuntu 相同的 10 行（§7 收口 run）。

## 4. 第二半：逐块排除平台不可达语句

只用 `# pragma: no cover - POSIX 专属`，pragma 打在块起始行上（`def` / `with` / 返回行），整块生效。**语句数以 `Stmts` 差额为准**：`process_containment` 127 → 85、`fences` 187 → 149，合计 **80** 条（两个文件的 `Stmts` 取自 §7 的同一 run；`process_containment` 比 N2 起草时多出的 5 条来自 base 上 [#202](https://github.com/vincento666/mini-harness/pull/202) 的 win32 mypy 修复，不属本次排除面）。

### 4.1 `src/mini_harness/tools/process_containment.py`（42 条）

| 块（改后行号） | 语句 | 为什么在 Windows 上不可达 |
|---|---|---|
| 49 | 1 | `release_if_tree_gone` 的 `platform != "win32" and _group_alive(pid)` 在 Windows 上短路，`return` 走不到 |
| 87-90 | 2 | `kill_now` 的 POSIX 尾巴：Windows 在 79-86 行 `taskkill` 之后已 `return` |
| 93-95 | 3 | `_signal_group`（`_posix_killpg`）：只被 `terminate_tree` 的 POSIX 分支调用 |
| 98-105 | 9 | `_group_alive`（`_posix_killpg(pid, 0)` 组探活）：Windows 没有组探活（与 DSH 一致） |
| 109-119 | 9 | `_ignoring_sigint`：只被 POSIX 收尾分支调用 |
| 122-133 | 9 | `_wait_group`：依赖 `_group_alive` 的组探活 |
| 145-154 | 9 | `terminate_tree` 的 POSIX 收尾分支：Windows 在 141-144 行 `taskkill` 之后已 `return` |

合计 1+2+3+9+9+9+9 = **42** 条。文件里另有 6 处更早的 `# pragma: no cover - Windows 专属`（79、141、157、175、223、316），是 2026-12-01 人裁时加的，不在本次清单里。

### 4.2 `src/mini_harness/tools/fences.py`（38 条）

| 块（改后行号） | 语句 | 为什么在 Windows 上不可达 |
|---|---|---|
| 163 | 1 | `path_key` 的 POSIX 返回：Windows 在 161-162 行 `os.name == "nt"` 处返回 `_windows_key` |
| 184-192 | 5 | `_same_file`：只服务大小写折叠（`_folded_existing_prefix` 的调用点） |
| 198-235 | 32 | `_folded_existing_prefix`（按目录 `casefold` 找磁盘写法）：只在非 Windows 生效 |

两处合计 80 条。其中 **7 条**是 import 期就执行的 `def` / 装饰器行（93、98、108、109、122、184、198，两端都覆盖，排除它们不改变任何一端的缺号），真正从 windows 缺号里消失的是 **73 条**；这 73 条在 ubuntu 上本来计分，排除后不再计分（分母缩小，实测仍 94.79%，见 §5）——这是块级排除的已知代价（ADR-0078 Cost ①）。

### 4.3 没被排除的，以及为什么

- **`cli/host.py`（windows 缺 81 行 / ubuntu 49 行 / macOS 51 行）/ `session/host.py`（65 / 63 / 63）**：两个文件**没有任何平台条件**（`grep -n "sys.platform\|os.name" src/mini_harness/cli/host.py src/mini_harness/session/host.py` 为空），差额来自 `tests/test_host_remote.py::_stop` 的 `terminate()`——POSIX 上是可捕获的 SIGTERM（宿主优雅收尾），Windows 上是 `TerminateProcess`（不落盘）。按 ADR-0078 的口径，这是「可执行未测（测量丢失）」，不是平台不可达，**排除它们等于把可执行代码藏起来**。
- **其中 9 行派生 guard**（`cli/host.py:632` / `:1456` / `:1557`、`session/host.py:1843-1848`）：都是「远程会话的工作区由启动期固定」的执法点（`if fixed_workspace is not None` / `if fixed is not None`），只有 `test_host_remote.py` 的远程模式用例会走到；guard 自身没有平台条件，某个平台没测到只是那些用例的宿主被硬杀，所以归「可执行未测」，与其余 host 缺号同一口径，不单列排除。
- **`tools/write_deny.py` +2 行（windows 12 / ubuntu 10）/ `tools/bash_tools.py` +1 行（4 / 3）**：确属 POSIX 分支不可达，但本次白名单只放行 `cli/web.py` / `cli/host.py` / `tools/process_containment.py` / `tools/fences.py` 的 pragma，故未动；它们不影响本条判据（余量 0.35pp 容下，见 §5）。
- **`tools/process_containment.py` 的 17 行 windows 缺号全部落在没被排除的语句上**：`kill_all` 的注销循环（54-57）、`_posix_killpg` / `_posix_sigkill` 的函数体（67-68、72，N2 未给它们标 pragma）、`pid` 守卫（77-78、140）、job object 的收尾分支（213-214）、非主线程放行与 SIGTERM 处理器体（324-325、329-331）——`tests/test_process_containment.py` 的 `posix_only` 判据在 Windows 上被跳过，要补的是判据、不是排除。

## 5. 落点（measured）

`(9507 − 537) / 9507 = 94.35%`（windows，地板 94，余量 0.35pp）；ubuntu 与 macOS 都是 `(9507 − 495) / 9507 = 94.79%`（≥ 94.40）。windows 那 3 行不排除的 `write_deny` / `bash_tools` 缺口已被余量容下。读数出自 §7 的 run [51675637020](https://github.com/vincento666/mini-harness/actions/runs/51675637020)。

## 6. 排除清单怎么在 CI 日志里审计

`pyproject.toml` 打开 `show_missing = true`：三端每次门禁都把**每个文件的未覆盖行号**打进日志（`Missing` 列）。审计步骤：

1. 在 windows job 的「覆盖率地板」步骤读 `Missing` 列——§4 两张表里的块不再出现，而**没被排除的**（如 `cli/host.py` 的 632 / 1456 / 1557、`session/host.py` 的 1843-1848）仍然在；
2. 拿同一 run 的 ubuntu job 对照：`process_containment` 的 `Stmts` 从 127 掉到 85、`fences` 从 187 掉到 149，差额必须与 §4 的块逐条对上；
3. 任何一次改动若新加 `# pragma: no cover` 而没有理由串，`Missing` 列少行而 §4 清单不变——`git log -p -- src/mini_harness/tools/{process_containment,fences}.py` 就能看见。

## 7. 验证记录（measured）

**当前结论**：PR 事件 run [51675637020](https://github.com/vincento666/mini-harness/actions/runs/51675637020)（`event=pull_request`，head `de62226`，结论 **success**）。三端都取到了读数，没有 cancelled / skipped 占位。

| 项 | windows | ubuntu | macOS |
|---|---|---|---|
| job | [159738403864](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403864)（25m49s） | [159738403460](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403460)（20m11s） | [159738403800](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403800)（18m2s） |
| pytest | 1740 passed / 46 skipped / 0 failed | 1774 passed / 12 skipped / 0 failed | 1773 passed / 13 skipped / 0 failed |
| `coverage report --fail-under=94` | **退出码 0**，`TOTAL 9507 537 94.35%` | 退出码 0，`TOTAL 9507 495 94.79%` | 退出码 0，`TOTAL 9507 495 94.79%` |
| `cli/web.py` | 289 / **10** 未覆盖（= 另两端同一组 10 行） | 289 / 10 | 289 / 10 |
| `tools/fences.py` | 149 / 1 | 149 / 1 | 149 / 1 |
| `tools/process_containment.py` | 85 / 17 | 85 / 10 | 85 / 10 |
| `cli/host.py` | 930 / 81（未排除） | 930 / 49 | 930 / 51 |
| `session/host.py` | 902 / 65（未排除） | 902 / 63 | 902 / 63 |
| `ruff check` / `ruff format --diff` | 绿 | 绿 | 绿 |
| `mypy --strict` | **Success**（`no issues found in 62 source files`） | Success | Success |

macOS 与 ubuntu 走同一条 POSIX 路径：TOTAL 与缺号同量级，`cli/host.py` 的 51 / 49 之差就是下段那条时序敏感路径。

**POSIX 端的 ±2 行抖动（measured）**：同一棵代码树（`de62226`，以及只改 `docs/**` 的 `bb61334`）在两个 PR 事件 run 上，ubuntu 的总缺号分别是 **495**（`51675637020`，94.79%）与 **497**（`51683274473`，94.77%）；逐文件对账，差额只在 `cli/host.py` 的 1278-1279——审批超时那段路径（`tests/test_cli_host_approval_timeout.py` 覆盖）的时序敏感分支。判据钉的是「≥ 94.40%」与地板 94，不是某一次的绝对值；拿两个 run 的 TOTAL 互比不算回归。

**与 N1 的交互（判据落地）**：`cli/web.py` 在 windows 上的缺号是 **10 行，与 ubuntu / macOS 逐行相同**——115 行测量丢失全部拿回，说明 `_mute_console_cancel()` 那套「只忽略 `CTRL_C`」的控制台位不影响 `CTRL_BREAK` 的收尾路径。

### 历史（已被 `51675637020` 取代，不作结论）

早先的 `workflow_dispatch` run [51642452148](https://github.com/vincento666/mini-harness/actions/runs/51642452148)（ref `change/windows-coverage-n2@cac5db6`）读数是 windows `9502 534 94.38%`、ubuntu `9502 497 94.77%`、macOS job `cancelled`（未跑任何 step）、windows `mypy --strict` 红在 9 条既有错误。那时的分母 9502 比现在小 5 条，是因为 base 上还没有 [#202](https://github.com/vincento666/mini-harness/pull/202) 的 win32 mypy 修复；换到 `exp/agent-team-0.1.5@3673af1` 重放之后，同一批改动在 `51675637020` 上得到 `9507 / 537 / 94.35%`，macOS 也跑出了读数。**这套旧数字只作演进记录，不得当作当前结论引用。**

**windows mypy 那 9 条**已由 [#202](https://github.com/vincento666/mini-harness/pull/202)（`88c6e08`，base 已含）修掉：`os.killpg` / `signal.SIGKILL` 改为 `getattr` + `cast` 取值，`_CtypesJobApi` 的 4 处 `type: ignore` 删除；证据在 [win32-mypy-process-containment.md](win32-mypy-process-containment.md)。`51675637020` 三端 `mypy --strict` 全绿，说明这块欠账已不在本 change 的上报项里。

## 8. 回滚

单个 `git revert` 即可（本支上 N2 的代码提交是 `8bc2d71` 与 `b265fbb`）：改动只落在 `tests/test_cli_web.py` 的收尾投递、`pyproject.toml` 的 `show_missing`、两个文件的 pragma 注释与本目录文档，没有数据结构、协议或行为面变更。回滚后 windows 覆盖率回到 base 的读数（`9587 725 92.44%`，dispatch [51671254613](https://github.com/vincento666/mini-harness/actions/runs/51671254613)@`3673af1`，红），不影响其它端。
