# process_containment win32 mypy 修复（独立小 change）

## 结论

`uv run mypy --strict src --platform win32` 由 9 条错误变为 exit 0；未改 mypy 配置/判据、未加全局 ignore、未加 `# noqa`、未降低 strict。改动只在 `src/mini_harness/tools/process_containment.py`，POSIX 运行时仍调用原生 `os.killpg` / `signal.SIGKILL`。

## 基线与产物

- 基线：`exp/agent-team-0.1.5` tip `1140016`（开工时核对一致）。
- 分支：`fix/win32-mypy-process-containment`
- 代码提交：`88c6e08`（本报告为同一分支的后续 docs 提交）
- PR：https://github.com/vincento666/mini-harness/pull/202 （draft，base `exp/agent-team-0.1.5`）

## 修复前（基线 `1140016`，独立复现）

```
$ uv run --frozen mypy --strict src --platform win32
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:81: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:86: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:133: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:217: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:272: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:285: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:290: error: Unused "type: ignore" comment  [unused-ignore]
Found 9 errors in 1 file (checked 62 source files)
```

## 修复方式

- `os.killpg` / `signal.SIGKILL` 是 POSIX 专属：`--platform win32` 的 typeshed 里没有这两个名字，而默认 POSIX 模式里它们存在，所以同一行 `# type: ignore[attr-defined]` 在两种模式下必然一边报 unused-ignore。改为 `getattr(..., None)` 取值、`cast` 补回精确签名，落在 `_posix_killpg` / `_posix_sigkill` 两个小函数里；调用点（`kill_now` / `_signal_group` / `_group_alive` / `terminate_tree`）逻辑不变。
- `ctypes.WinDLL` / `ctypes.get_last_error` 是 win32 专属：4 处平台相关的 `# type: ignore[attr-defined]` 全部删除，改为 `getattr` 取值并在 `__init__` 里存下 `_get_last_error`。
- `_CtypesJobApi` 仍在 win32 才构造（原 `# pragma: no cover` 与注释保留），Windows 侧调用序列不变。

## 修复后门禁实测

```
$ uv run --frozen mypy --strict src --platform win32
Success: no issues found in 62 source files          # exit 0

$ uv run --frozen mypy --strict src
Success: no issues found in 62 source files          # exit 0

$ uv run --frozen ruff format --diff src tests
177 files already formatted                          # exit 0

$ uv run --frozen ruff check src tests
All checks passed!                                   # exit 0

$ uv run --frozen pytest -q tests/test_process_containment.py
10 passed in 14.93s                                  # exit 0

$ bash scripts/gates.sh
1755 passed, 31 skipped in 833.16s (0:13:53)         # exit 0

$ uv run --frozen coverage combine --keep
$ uv run --frozen coverage report --fail-under=94
TOTAL  9587  538  94.39%                             # exit 0（地板 94）
```

`process_containment.py` 本文件覆盖率 86.61%，未覆盖点是原就存在的 POSIX/Windows 平台分支（Win32 job、taskkill、SIGTERM 宿主自杀等），本轮未新增不可达语句。

## 范围与边界

- 未改 `pyproject.toml`、未改 mypy 口径、未加 `noqa`/`type: ignore`。
- 未触碰 N2 分支 / PR #198、UI、`main`。
- 本改动是类型层修复，无新增运行时可观察行为；UAT / 真实端点 / 变异项不适用，验收由独立测试代理执行。

## 回滚

`git revert 88c6e08`（代码），或删除 `fix/win32-mypy-process-containment` 分支；PR #202 未合并前无其他影响。
