# N2 · Windows 覆盖率收口（`_stop` 改 CTRL_BREAK + 平台不可达行逐块排除）

**分支**：`change/n2-windows-coverage`（自 `exp/agent-team-0.1.5@3da2602` 切出）　**决策**：[ADR-0078](../adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md)

## 1. 判据（本篇要回答的四件事）

1. `windows-latest` 的 `coverage report --fail-under=94` 退出码 0；
2. `ubuntu-latest` 不低于 94.40%；
3. 每一条排除都能逐条说出理由，且**能被 CI 日志审计**；
4. `ruff` / `mypy --strict` 绿。

## 2. 基线（measured，不是推断）

| 端 | run / job | 语句 | 未覆盖 | TOTAL | 备注 |
|---|---|---|---|---|---|
| windows | [51620133486](https://github.com/vincento666/mini-harness/actions/runs/51620133486) / 159553700565 | 9582 | 722 | **92.47%** | 红线：`92.47 < 94.00`，pytest 本身全绿 |
| ubuntu | 同上 / 159553700542 | 9582 | 507 | 94.71% | 同一提交 |

净差 **215 行**，逐文件对账（windows 未覆盖 − ubuntu 未覆盖）：

| 文件 | 差额 | 性质 |
|---|---|---|
| `cli/web.py` | **+115** | 测量丢失：`_stop` 用 `terminate()`（`TerminateProcess`），web 子进程不收尾，`coverage run` 的 partial 不落盘 |
| `tools/process_containment.py` | +34 | 30 平台不可达（POSIX 专属）+ 5 可执行未测 |
| `tools/fences.py` | +33 | 全部平台不可达（Windows 上 `path_key` 在 `os.name == "nt"` 处就返回） |
| `cli/host.py` | +30 | **可执行未测**：host 子进程在 `tests/test_cli_host.py` 里同样被 `terminate()` 打死 |
| `session/host.py` | +2 | 同上（远程固定工作区的读侧校验） |
| `tools/write_deny.py` | +2 | Linux bwrap 探针（Windows 不可达） |
| `tools/bash_tools.py` / `tools/command_runner.py` | +1 / +1 | POSIX 形态分支（Windows 不可达） |
| `cli/provider_store.py` | −2 | Windows 上多测到两行（`%APPDATA%` 分支） |

## 3. 第一半：修测量（`tests/test_cli_web.py`）

`_stop` 在 Windows 上从 `terminate()` 改成往**子进程独占的那张控制台**广播 `CTRL_BREAK_EVENT`：

- web / host 都把 `SIGBREAK` 收成同一个停止事件（`cli/web.py:_install_stop_handlers`、`cli/host.py:_install_stop_handlers`），所以这一发走「正常返回 0」的收尾路径，`coverage run` 的 partial 落盘；
- 子进程用 `CREATE_NEW_CONSOLE` 起（广播的粒度是整张控制台，组号只能是 0——非零时函数成功但组内收不到，见 `tests/cli_blackbox.py` 的探针记录；与 pytest 共用一张会把测试进程一起打死，run 50448114229 实测 130）；
- 投递者是一次性子进程（一个进程只能挂一张控制台），它装系统级 `SetConsoleCtrlHandler` 回调把自己摘出射程，读数落临时文件——只装 Python 的 `SIGBREAK` 处理器不够，run 51626390222 上 helper 被自己那一发打死（exit `0xC000013A`），读数没打出来；现在 helper 报这个码本身就被认作投递成功；
- 「忽略 Ctrl-C」位（runner 进程链继承的 `SetConsoleCtrlHandler(NULL, TRUE)`）只关 `CTRL_C`，管不到 `CTRL_BREAK`——所以这里不需要 `tests/cli_blackbox.py` 那张中转进程；
- `returncode == 0` 的断言从「仅非 Windows」扩到两端：优雅收尾成了 Windows 上也必须成立的事实，不成立就让判据红，而不是让覆盖率悄悄掉。

**实测效果（run 51630674275 / job 159588915110）**：windows pytest `1740 passed / 46 skipped`（0 红），`TOTAL 93.66%`（9581 / 607）——比基线拿回 **115 行**，与 `cli/web.py` 的差额逐行对上。

## 4. 第二半：逐块排除平台不可达行

排除只用 `# pragma: no cover - <理由>`（不用整文件 `omit`：那会把同文件另一端可达的语句一起扣掉）。**按块排除**：pragma 打在 `def` / `with` 这类块起始行上，覆盖整块，所以块数比行数少、可审计。

### 4.1 `src/mini_harness/tools/process_containment.py`（42 条语句）

| 位置（改后行号） | 被排除的语句 | 为什么在 Windows 上不可达 |
|---|---|---|
| 49 | 1 | `release_if_tree_gone` 的 `platform != "win32" and _group_alive(pid)` 在 Windows 上短路 |
| 75-76 | 2 | `kill_now` 的 POSIX 尾巴：Windows 在 67 行 `taskkill` 之后已 `return` |
| 78 / 81-83 | 4 | `_signal_group`（`os.killpg`）：只被 POSIX 收尾路径调用 |
| 86 / 86-93 | 8 | `_group_alive`（`os.killpg(pid, 0)` 组探活）：Windows 没有组探活（与 DSH 一致） |
| 96 / 96-105 | 10 | `_ignoring_sigint`：只被 `terminate_tree` 的 POSIX 分支调用 |
| 107 / 110-121 | 12 | `_wait_group`：依赖 `_group_alive` 的组探活 |
| 133-142 | 10 | `terminate_tree` 的 POSIX 收尾分支：Windows 在 129 行 `taskkill` 之后已 `return` |

### 4.2 `src/mini_harness/tools/fences.py`（38 条语句）

| 位置（改后行号） | 被排除的语句 | 为什么在 Windows 上不可达 |
|---|---|---|
| 163 | 1 | `path_key` 的 POSIX 返回：Windows 在 161-162 行 `os.name == "nt"` 处返回 `_windows_key` |
| 186 / 189-194 | 6 | `_same_file`：只服务大小写折叠，Windows 走 `normcase` |
| 200 / 208-239 | 31 | `_folded_existing_prefix`（按目录 `casefold` 找磁盘写法）：只在非 Windows 生效 |

两处合计 **80 条语句**（triage 估的 69 行是逐行口径；按块排除会连带 `def` / `with` 起始行本身，所以多 11 行，逐块清单见上两表）。其中 74 条在 windows 上本来就是未覆盖行，6 条是 `def` 起始行（import 时执行，两端都覆盖）。

### 4.3 没被排除的、以及为什么

- **`cli/host.py` +34、`session/host.py` +6**：`--http` 远程模式的启动校验、限流、事件流上限、以及「远程会话工作区由启动期固定」这条不变量的三处执法点（`host.py:632` / `:1456` / `:1557`）与读侧校验（`session/host.py:1843-1848`）——**它们不是平台派生行**，是 host 子进程在 `tests/test_cli_host.py` 里被 `terminate()` 打死导致的测量丢失。排除它们等于把可执行代码藏起来，所以不排除；修法在 `tests/test_cli_host.py`（本次白名单外），账留着。
- **`tools/process_containment.py` 的 5 条可执行未测**：`kill_all` 与 `kill_now` 的 `pid <= 0` 守卫——`tests/test_process_containment.py` 用 `posix_only` 标记跳过了这些判据，所以 Windows 上没人跑到。要补的是判据，不是排除。
- **`tools/write_deny.py` / `bash_tools.py` / `command_runner.py` / `provider_store.py` 的 5 行 POSIX 专属分支**：本次白名单只放行 `cli/web.py`、`cli/host.py`、`tools/process_containment.py`、`tools/fences.py` 的 pragma，故未动；它们不影响本条判据（见 §6 的落点）。

## 5. 排除清单怎么在 CI 日志里审计

`pyproject.toml` 的 `[tool.coverage.report]` 打开 `show_missing = true`：三端每次门禁都会把**每个文件的未覆盖行号**打进日志（`coverage report` 的 `Missing` 列）。审计步骤：

1. 在 windows job 的「覆盖率地板」步骤里读 `Missing` 列——被排除的块不再出现在那里，而**没被排除的**（如 `cli/host.py` 的 632 / 1456 / 1557）仍然在；
2. 拿同一 run 的 ubuntu job 对照：同一文件的 `Stmts` 比改动前少 80（本次实测 `process_containment` 122 → 80、`fences` 187 → 149），差额必须与 §4 两张表的块逐条对上；
3. 任何一次改动若新加 `# pragma: no cover` 而没有理由串，`Missing` 列会少行而清单不变——评审时按 `git log -p -- src/mini_harness/tools/{process_containment,fences}.py` 就能看见。

## 6. 验证记录

| 项 | 结果 |
|---|---|
| run 51620133486（基线） | windows `TOTAL 92.47%`，退出码 1 |
| run 51626390222（只修 `_stop` 第一版） | windows `1739 passed / 1 failed`：helper 被自己那一发打死（`0xC000013A`）→ 已修 |
| run 51630674275（修完 `_stop`） | windows pytest `1740 passed / 46 skipped`，`TOTAL 93.66%`（9581 / 607），退出码 1（差 0.34pp） |
| 本 change 收口 run | 见下方「收口」一节 |

**收口**：（由独立验收在 change 分支的 `gates` run 上核对后回填：windows exit 0 / TOTAL、ubuntu TOTAL、ruff、mypy、`show_missing` 可审计性）

## 7. 回滚

单个 `git revert <merge-commit>` 即可：改动只落在 `tests/test_cli_web.py` 的收尾投递、`pyproject.toml` 的 `show_missing`、两个文件的 pragma 注释与本目录的文档，没有数据结构、协议或行为面变更。
