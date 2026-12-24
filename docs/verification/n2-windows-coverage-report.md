# N2 交付报告 · Windows 覆盖率收口

**分支**：`change/windows-coverage-n2`（自 `exp/agent-team-0.1.5@1140016`，含 N1）
**PR**：[#198](https://github.com/vincento666/mini-harness/pull/198)（draft，base `exp/agent-team-0.1.5`，未合并、未 force）
**ADR**：[0078](../adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md)
**验证全量记录**：[n2-windows-coverage.md](n2-windows-coverage.md)

## 1. 验收对照

| 判据 | 结果 | 证据 |
|---|---|---|
| windows `coverage report --fail-under=94` 退出码 0 | **PASS**，`TOTAL 9502 534 94.38%`（基线 92.47%） | run [51642452148](https://github.com/vincento666/mini-harness/actions/runs/51642452148) / job [159628217398](https://github.com/vincento666/mini-harness/actions/jobs/159628217398) |
| ubuntu ≥ 94.40% | **PASS**，`9502 497 94.77%`（基线 94.71%） | 同 run / job [159628217038](https://github.com/vincento666/mini-harness/actions/jobs/159628217038) |
| 排除清单逐条有理由且 CI 可审计 | **PASS**：80 条语句 / 10 个块，`show_missing = true` 让两端日志逐行打缺号 | 见 §3 与验证文档 §4、§6 |
| ruff 绿 | **PASS**（两端） | 同 run |
| mypy 绿 | **ISSUES**：ubuntu 绿；windows 红在**既有** 9 条（白名单外，见 §5） | 同 run |
| 独立验收 | 待测试 Agent 新会话判定 | — |

## 2. 两半改动

1. **修测量（+115 行）**：`tests/test_cli_web.py::_stop` 在 Windows 上不再 `terminate()`（= `TerminateProcess`，partial 不落盘），改为往子进程独占的那张控制台广播 `CTRL_BREAK_EVENT`；投递者是装系统级 `SetConsoleCtrlHandler` 的一次性 helper，读数落临时文件，投递失败显式抛错、不静默降级。实测 `cli/web.py` 两端缺号都是 10 行（逐行相同），说明 **N1 的 `_mute_console_cancel()`（只忽略 `CTRL_C`）不影响 CTRL_BREAK 收尾**。
2. **逐块排除平台不可达（80 条语句）**：`tools/process_containment.py` 122 → 80（POSIX 组信号 / 组探活 / TERM→KILL 阶梯）、`tools/fences.py` 187 → 149（大小写折叠）。pragma 都是 `# pragma: no cover - POSIX 专属`，打在 `def` / `with` / 返回行上，块是审计单位；不用整文件 `omit`。

## 3. 排除清单（80 条 → 缺号实际减少 73 条）

| 文件 | 块（行号） | 语句 | 理由 |
|---|---|---|---|
| `process_containment.py` | 49 / 75-78 / 81-83 / 86-93 / 96-107 / 110-121 / 133-142 | 1+2+3+8+10+9+9 = 42 | Windows 在 `platform == "win32"` 处就 `taskkill` 返回；组探活、组信号、TERM→KILL 阶梯、收尾期忽略 SIGINT 都只在 POSIX 侧可达 |
| `fences.py` | 163 / 184-192 / 198-235 | 1+5+32 = 38 | Windows 在 `os.name == "nt"` 处返回 `_windows_key`，按目录 `casefold` 找磁盘写法只在非 Windows 生效 |

**不排除的**：`cli/host.py` 81 行、`session/host.py` 65 行（含 5 行派生 guard `host.py:632/1456/1557`、`session/host.py:1843-1844`）——两个文件全文没有平台条件，差额来自 `tests/test_host_remote.py::_stop` 的 `terminate()` 在 POSIX 是可捕获 SIGTERM、在 Windows 是硬杀，属「可执行未测（测量丢失）」，排除它们等于藏可执行代码。`tools/write_deny.py` 2 行、`tools/bash_tools.py` 1 行确属 POSIX 分支，但白名单外未动，已被 0.38pp 余量容下。

## 4. 回滚

`git revert 57581ec d8225ae`（或整支 revert 后重启）：改动只有测试收尾投递、`pyproject.toml` 的 `show_missing`、两处 pragma 注释与文档，无数据结构 / 协议 / 行为面变更。回滚后 windows 回到 92.47%（红），其它端不变。

## 5. 上报项（需裁决，本 change 未动）

1. **windows `mypy --strict` 既有红灯**：`uv run mypy --strict src --platform win32` 在基线与此改动后同样 9 条，全在 `tools/process_containment.py`（5 条 `os.killpg` / `signal.SIGKILL` 的 `attr-defined`、4 条 `_CtypesJobApi` 的 `unused-ignore`）。基线 windows job 在覆盖率那一步就红，从未走到 mypy，所以这是被本次改动**暴露**的既有欠账，不是新引入。修法要么给那几段加 `sys.platform` 分支（行为面改动），要么改 `[tool.mypy]` 口径——都超出本任务白名单，未擅自处理。
2. **macOS 那一格**：本 run 里 `gates (macos-latest)` 被取消、没跑任何 step，未取到读数；它走与 ubuntu 同一条 POSIX 路径。若发布门禁要求三端齐全，需要重跑一次 `gates`。
3. **host 侧 36 行测量丢失**：修法在 `tests/test_host_remote.py::_stop`（白名单外），本次不碰；账记在 ADR-0078。
