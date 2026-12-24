# N2 交付报告 · Windows 覆盖率收口

**分支**：`change/n2-plus-shell-encoding`（N2 现承载于组合 PR [#206](https://github.com/vincento666/mini-harness/pull/206)，与壳编码修复同支；N2 自身分支 `change/windows-coverage-n2-v2` / [#203](https://github.com/vincento666/mini-harness/pull/203) 为来源，自 `exp/agent-team-0.1.5@1140016`，含 N1）
**ADR**：[0078](../adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md)
**验证全量记录**：[n2-windows-coverage.md](n2-windows-coverage.md)（结论 run：[51675637020](https://github.com/vincento666/mini-harness/actions/runs/51675637020)）

## 1. 验收对照

| 判据 | 结果 | 证据 |
|---|---|---|
| windows `coverage report --fail-under=94` 退出码 0 | **PASS**，`TOTAL 9507 537 94.35%`（base `exp/agent-team-0.1.5@3673af1` 基线 `9587 725 92.44%`） | run [51675637020](https://github.com/vincento666/mini-harness/actions/runs/51675637020) / job [159738403864](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403864) |
| ubuntu ≥ 94.40% | **PASS**，`9507 495 94.79%`（base 基线 `9587 538 94.39%`） | 同 run / job [159738403460](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403460) |
| macOS 有实测读数 | **PASS**，`9507 495 94.79%`（旧 run 里那一格是 `cancelled`） | 同 run / job [159738403800](https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403800) |
| 排除清单逐条有理由且 CI 可审计 | **PASS**：80 条语句 / 10 个块，`show_missing = true` 让两端日志逐行打缺号 | 见 §3 与验证文档 §4、§6 |
| ruff 绿 | **PASS**（三端 `All checks passed!`） | 同 run |
| mypy 绿 | **PASS**（三端 `Success: no issues found in 62 source files`；windows 的 9 条 win32 欠账已由 [#202](https://github.com/vincento666/mini-harness/pull/202) 在 base 上修掉） | 同 run |
| 独立验收 | 待测试 Agent 新会话判定 | — |

## 2. 两半改动

1. **修测量（+115 行）**：`tests/test_cli_web.py::_stop` 在 Windows 上不再 `terminate()`（= `TerminateProcess`，partial 不落盘），改为往子进程独占的那张控制台广播 `CTRL_BREAK_EVENT`；投递者是装系统级 `SetConsoleCtrlHandler` 的一次性 helper，读数落临时文件，投递失败显式抛错、不静默降级。实测 `cli/web.py` 三端缺号都是 10 行（逐行相同），说明 **N1 的 `_mute_console_cancel()`（只忽略 `CTRL_C`）不影响 CTRL_BREAK 收尾**。
2. **逐块排除平台不可达（80 条语句）**：`tools/process_containment.py` 127 → 85（POSIX 组信号 / 组探活 / TERM→KILL 阶梯）、`tools/fences.py` 187 → 149（大小写折叠）。pragma 都是 `# pragma: no cover - POSIX 专属`，打在 `def` / `with` / 返回行上，块是审计单位；不用整文件 `omit`。

## 3. 排除清单（80 条 → 缺号实际减少 73 条）

| 文件 | 块（行号） | 语句 | 理由 |
|---|---|---|---|
| `process_containment.py` | 49 / 87-90 / 93-95 / 98-105 / 109-119 / 122-133 / 145-154 | 1+2+3+9+9+9+9 = 42 | Windows 在 `platform == "win32"` 处就 `taskkill` 返回；组探活、组信号、TERM→KILL 阶梯、收尾期忽略 SIGINT 都只在 POSIX 侧可达 |
| `fences.py` | 163 / 184-192 / 198-235 | 1+5+32 = 38 | Windows 在 `os.name == "nt"` 处返回 `_windows_key`，按目录 `casefold` 找磁盘写法只在非 Windows 生效 |

**不排除的**：`cli/host.py`（windows 缺 81 行 / ubuntu 49 / macOS 51）、`session/host.py`（65 / 63 / 63），含派生 guard `cli/host.py:632/1456/1557`、`session/host.py:1843-1848`——两个文件全文没有平台条件，差额来自 `tests/test_host_remote.py::_stop` 的 `terminate()` 在 POSIX 是可捕获 SIGTERM、在 Windows 是硬杀，属「可执行未测（测量丢失）」，排除它们等于藏可执行代码。`tools/write_deny.py` +2 行（12 / 10）、`tools/bash_tools.py` +1 行（4 / 3）确属 POSIX 分支，但白名单外未动，已被 0.35pp 余量容下。

## 4. 回滚

`git revert 8bc2d71 b265fbb`（N2 在本支上的两个代码提交）：改动只有测试收尾投递、`pyproject.toml` 的 `show_missing`、两处 pragma 注释与文档，无数据结构 / 协议 / 行为面变更。回滚后 windows 回到 base 的 `9587 725 92.44%`（红），其它端不变。

## 5. 上报项（需裁决，本 change 未动）

1. ~~**windows `mypy --strict` 既有红灯**~~ —— **已关闭**：[#202](https://github.com/vincento666/mini-harness/pull/202)（`88c6e08`）已并入 base，`getattr` + `cast` 取值替代 5 条 `attr-defined`、删掉 4 条 `unused-ignore`；`51675637020` 三端 `mypy --strict` 全绿（证据：[win32-mypy-process-containment.md](win32-mypy-process-containment.md)）。
2. ~~**macOS 那一格被取消**~~ —— **已关闭**：`51675637020` 的 `gates (macos-latest)`（job 159738403800）success，`9507 495 94.79%`。
3. **host 侧 42 行测量丢失**（windows-only 缺号：`cli/host.py` 36 行 + `session/host.py` 6 行）：修法在 `tests/test_host_remote.py::_stop`（白名单外），本次不碰；账记在 ADR-0078。
