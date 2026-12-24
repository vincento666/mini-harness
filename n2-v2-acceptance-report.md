# N2 v2 独立验收报告（PR #203）

- 验收角色：测试工程师（新会话、独立上下文，只读）
- 仓库：`vincento666/mini-harness`
- 对象：PR #203（draft），base `exp/agent-team-0.1.5@3673af1f79738496ad9cb136417ddc13b9517334`，head `change/windows-coverage-n2-v2@60e2b4222dab1e819ee401ceb855a09e48da87d5`
- 规模：6 提交，7 文件，+313 / −17
- 验收时间：2026-12-25（Asia/Shanghai）
- 只读声明：未 merge、未 push、未改任何代码；仅在本地 fetch 引用、读取日志与在 `/tmp` 解包运行静态检查。

## 结论

**PASS（N2 范围内 5 条判据全部满足）**，附两条非阻断备注：

1. **已知 out-of-scope：Windows job `159683818816` 整体 `failure` 红在 `壳 · vitest run`（`shell/tests/kernel_projection.py` 在 cp1252 下 `UnicodeEncodeError`）**。判定：**不影响 N2 的 PASS**——N2 的 Python 侧三端判据（pytest / 覆盖率地板 / mypy / ruff）在该 job 中全部 `success`；`3673af1..60e2b42` 对 `shell/` 的 diff 为空；该文件最后修改是 `dd45448`；本地用 `PYTHONIOENCODING=cp1252` 可复现 `rc=1`，`utf-8` 下 `rc=0`，属既有欠账被 N2 修好前序步骤后新暴露，不是本 PR 引入。但**发布门禁要求三端 `gates` 全绿**，该红需另开独立问题单修复后，PR 才满足合入 `main` 的门禁条件。
2. 分支内 `docs/verification/n2-windows-coverage*.md` 仍记录上一轮 run `51642452148` 的读数（9502 / 534 / 94.38%，并指向 #198 / 旧分支名）；最终 head 的实测读数（9507 / 537 / 94.35% 等）写在 PR 正文与本次报告。属文档回填滞后，不影响代码与门禁判据，建议后续补齐。

## 判据逐条核对

| # | 判据 | 结果 | 证据（原始读数） |
|---|---|---|---|
| 1 | windows：pytest 1740 passed / 46 skipped；`coverage report --fail-under=94` exit 0，TOTAL 94.35%（≥94）；`mypy --strict src --platform win32` exit 0 | **PASS** | job `159683818816`（run `51659147479` attempt 1）：`1740 passed, 46 skipped in 1232.12s`；`TOTAL 9507 537 94.35%`；覆盖率地板 step #12 `success`；mypy step #14 `success` `Success: no issues found in 62 source files`；ruff check/format `success`。本地独立复跑 `mypy --strict src --platform win32` → `Success: no issues found in 62 source files`，`rc=0` |
| 2 | ubuntu：1774 passed / 12 skipped；coverage 94.77%（≥94.40）；ruff/mypy 绿 | **PASS** | job `159683818747`（同 run attempt 1）：`1774 passed, 12 skipped in 1034.97s`；`TOTAL 9507 497 94.77%`；覆盖率地板 step #12 `success`；mypy `Success: no issues found in 62 source files`；ruff `All checks passed!`；壳层 `688 passed`；job conclusion `success` |
| 3 | macOS：有实际 step 读数（attempt 2 success，1773 passed / 13 skipped，coverage 94.81%） | **PASS** | job `159696992993`（run `51659147479` attempt 2）：conclusion `success`，24 steps；`1773 passed, 13 skipped in 984.87s`；`TOTAL 9507 493 94.81%`；mypy/ruff 绿；壳层 `688 passed`。attempt 1 job `159683818363` 为 `cancelled`、`steps: []`、`runner_name: ""`，无读数 |
| 4 | diff 仅 7 文件；`pyproject.toml` 只加 `show_missing=true`；pragma 逐块有理由；cherry-pick 冲突处严格并集；未给 M0 新增函数加 pragma；M0 mypy 修复仍在 | **PASS** | `git diff --name-only 3673af1..60e2b42` 恰 7 个文件；`pyproject.toml` 仅新增 3 行注释 + `show_missing = true`；新增 10 个 pragma 块均带 `# pragma: no cover - POSIX 专属` 理由，ADR-0078 与 `docs/verification/n2-windows-coverage.md` §4 逐块说明；`kill_now()` 冲突处为 `with contextlib.suppress(...) # pragma` + `_posix_killpg(pid, _posix_sigkill())`；`_posix_killpg` / `_posix_sigkill` 无 pragma；M0 的 `getattr`+`cast` 修复仍在；`range-diff 57581ec^..da6b108 8bc2d71^..60e2b42` 显示 6 个提交仅第 2 个在 M0 包装处不同，其余 5 个完全相同；`tests/test_cli_web.py`、`pyproject.toml`、`fences.py` 与 #198 head 逐字节相同 |
| 5 | 无 force；#198 一字节未动 | **PASS** | PR #203 timeline 仅 6 条 `committed`，无 `head_ref_force_pushed`；提交链线性且 `8bc2d71^ = 3673af1`；#198 head 仍为 `da6b10801d4248e97a1ef0b393edf78843124046`，远端分支 `change/windows-coverage-n2` 同 SHA，updatedAt `2026-12-24T18:54:42Z`（早于 #203 创建 `20:10:43Z`），timeline 无 force push、无新提交 |

## 原始命令与日志证据

### 1. PR / diff 元数据

```text
$ gh api repos/vincento666/mini-harness/pulls/203 --jq ...
{"base":"3673af1f79738496ad9cb136417ddc13b9517334","baseRef":"exp/agent-team-0.1.5","changed_files":7,"commits":6,"deletions":17,"draft":true,"head":"60e2b4222dab1e819ee401ceb855a09e48da87d5","headRef":"change/windows-coverage-n2-v2","mergeable":true,"mergeable_state":"unstable","state":"open"}

$ git diff --stat 3673af1..60e2b42
 docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md |  13 ++
 docs/verification/n2-windows-coverage-report.md    |  41 +++++++
 docs/verification/n2-windows-coverage.md           | 115 ++++++++++++++++++
 pyproject.toml                                     |   4 +
 src/mini_harness/tools/fences.py                   |   6 +-
 src/mini_harness/tools/process_containment.py      |  18 +--
 tests/test_cli_web.py                              | 133 +++++++++++++++++++--
 7 files changed, 313 insertions(+), 17 deletions(-)

$ git diff 3673af1..60e2b42 -- shell/
（无输出）

$ git diff -U0 3673af1..60e2b42 -- pyproject.toml | grep -E '^[+-][^+-]'
+# 2026-12-25（N2）：`coverage report` 的 `Missing` 列逐行列缺号。三端共用同一个地板，而各端的
+# 平台不可达行不同；只看 `Miss` 计数无法审计「哪一行被排除、为什么」。打开它之后，被排除的行
+# 从该端日志的缺号里消失、没排除的仍留着，两件事都能在 CI 日志里复核（口径见 ADR-0078）。
+show_missing = true
```

### 2. Windows job `159683818816`（run `51659147479` attempt 1）

```text
2026-12-24T20:32:25.0082015Z 1740 passed, 46 skipped in 1232.12s (0:20:32)
2026-12-24T20:32:27.8925586Z ##[group]Run uv run coverage report --fail-under=94
2026-12-24T20:32:28.9252682Z TOTAL                                            9507    537  94.35%
2026-12-24T20:32:29.9756861Z coverage TOTAL                                            9507    537  94.35%  on windows-latest
2026-12-24T20:32:29.9988831Z ##[group]Run uv run mypy --strict src
2026-12-24T20:32:34.5126984Z Success: no issues found in 62 source files
2026-12-24T20:32:34.6339508Z ##[group]Run uv run ruff check src tests
2026-12-24T20:32:34.9647487Z All checks passed!
2026-12-24T20:32:35.0693594Z ##[group]Run uv run ruff format --diff src tests
2026-12-24T20:33:17.9918723Z UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4: character maps to <undefined>
2026-12-24T20:33:18.5069204Z  Test Files  1 failed | 83 passed (84)
2026-12-24T20:33:18.5073215Z       Tests  1 failed | 687 passed (688)
2026-12-24T20:33:18.7592546Z ##[error]Process completed with exit code 1.
```

步骤结论（API）：step #9 pytest `success`、#12 覆盖率地板 `success`、#14 mypy `success`、#15 ruff check `success`、#16 ruff format `success`、#19 `壳 · vitest run` `failure`；job conclusion `failure`。

本地独立复跑（解包 head `60e2b42` 到 `/tmp/pr203`）：

```text
$ /workspace/mini-harness-woor30xb/.venv/bin/mypy --strict src --platform win32 --cache-dir /tmp/mypy203-win32
Success: no issues found in 62 source files
rc=0
$ /workspace/mini-harness-woor30xb/.venv/bin/mypy --strict src --cache-dir /tmp/mypy203-posix
Success: no issues found in 62 source files
rc=0
$ ruff check src tests
All checks passed!  (rc=0)
$ ruff format --diff src tests
177 files already formatted  (rc=0)
```

### 3. Ubuntu job `159683818747`（同 run attempt 1）

```text
2026-12-24T20:28:51.3707545Z 1774 passed, 12 skipped in 1034.97s (0:17:14)
2026-12-24T20:28:52.9094472Z ##[group]Run uv run coverage report --fail-under=94
2026-12-24T20:28:53.6700919Z TOTAL                                            9507    497  94.77%
2026-12-24T20:28:54.4604541Z coverage TOTAL                                            9507    497  94.77%  on ubuntu-latest
2026-12-24T20:28:54.4690820Z ##[group]Run uv run mypy --strict src
2026-12-24T20:28:58.8236963Z Success: no issues found in 62 source files
2026-12-24T20:28:58.9291674Z All checks passed!
2026-12-24T20:29:34.6345207Z       Tests  688 passed (688)
```

job conclusion `success`，所有步骤 `success`。

### 4. macOS job `159696992993`（同 run attempt 2）

```text
2026-12-24T21:00:35.8456060Z 1773 passed, 13 skipped in 984.87s (0:16:24)
2026-12-24T21:00:37.9382440Z ##[group]Run uv run coverage report --fail-under=94
2026-12-24T21:00:38.5424350Z TOTAL                                            9507    493  94.81%
2026-12-24T21:00:39.1073590Z coverage TOTAL                                            9507    493  94.81%  on macos-latest
2026-12-24T21:00:42.4174350Z Success: no issues found in 62 source files
2026-12-24T21:00:42.7129870Z All checks passed!
2026-12-24T21:01:15.9042200Z       Tests  688 passed (688)
```

attempt 1（job `159683818363`）：`conclusion: cancelled`，`steps: []`，`runner_name: ""`。

### 5. 冲突并集与 M0 修复

```text
$ git show 60e2b42:src/mini_harness/tools/process_containment.py | sed -n '60,75p'
def _posix_killpg(pid: int, sig: int) -> None:
    killpg = cast(Callable[[int, int], None], getattr(os, "killpg", None))
    killpg(pid, sig)

def _posix_sigkill() -> int:
    return cast(int, getattr(signal, "SIGKILL", None))

$ git show 60e2b42:src/mini_harness/tools/process_containment.py | sed -n '87,90p'
    with contextlib.suppress(  # pragma: no cover - POSIX 专属
        ProcessLookupError, PermissionError
    ):
        _posix_killpg(pid, _posix_sigkill())
```

- 新增 pragma 共 10 个块，全部带理由：`process_containment.py` 7 块（行 49、87、93、98、109、122、145），`fences.py` 3 块（行 163、184、198）。
- `_posix_killpg` / `_posix_sigkill` 未打 pragma（符合判据）。
- M0 的 mypy 修复（`_posix_*` 的 `getattr`+`cast`，`_CtypesJobApi` 的 `WinDLL`/`get_last_error` 经 `getattr` 取值并删 4 处 `type: ignore`）仍在 head 中；`88c6e08` 是 base `3673af1` 的祖先。
- `git range-diff 57581ec^..da6b108 8bc2d71^..60e2b42`：第 1/3/4/5/6 个提交为 `=`（完全相同），仅第 2 个提交在 `kill_now`/`_signal_group`/`_group_alive`/`_wait_group` 等调用体处因 M0 包装不同。

### 6. 无 force 与 #198 未动

```text
$ gh api .../issues/203/timeline | select(force_pushed)
（无输出；仅 6 条 committed）

$ git log --format='%H %P' 3673af1..60e2b42
60e2b42... b563a2c...
b563a2c... 21c9535...
21c9535... b25d995...
b25d995... b265fbb...
b265fbb... 8bc2d71...
8bc2d71... 3673af1...

$ gh api repos/.../git/ref/heads/change/windows-coverage-n2
{"ref":"refs/heads/change/windows-coverage-n2","sha":"da6b10801d4248e97a1ef0b393edf78843124046"}

$ gh pr view 198 --json headRefOid,updatedAt
headRefOid=da6b10801d4248e97a1ef0b393edf78843124046, updatedAt=2026-12-24T18:54:42Z
```

### 7. Windows 壳层 vitest 红的独立复现

```text
$ git diff --stat 3673af1..60e2b42 -- shell/tests/kernel_projection.py shell/
（无输出）
$ git log -1 --format='%h %ad %s' 60e2b42 -- shell/tests/kernel_projection.py
dd45448 2026-12-16 10:03:47 +0800 docs(openspec): 归档已结束会话自动恢复变更

$ PYTHONIOENCODING=cp1252 uv run --frozen python shell/tests/kernel_projection.py shell/tests/fixtures/mock-turn.jsonl
UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4: character maps to <undefined>
cp1252 rc=1

$ PYTHONIOENCODING=utf-8 uv run --frozen python shell/tests/kernel_projection.py shell/tests/fixtures/mock-turn.jsonl
# rc=0，输出包含 "差分捕获" / "你好，我是 mock 回答。"
```

## 备注 / 建议（不改变 PASS 结论）

1. **发布门禁层面**：`gates (windows-latest)` 当前整体仍为 `failure`（虽 N2 判据全过）。按团队规范「三端 gates 全绿 + 独立验收 PASS + UAT/真实端点/变异/Learning Gate」才可合入 `main`，因此 N2 的 PASS 不等于 PR #203 已满足合并门禁；建议就 `kernel_projection.py` stdout 编码另开独立缺陷修复（`PYTHONIOENCODING=utf-8` 或 `io.TextIOWrapper` 二选一需人裁）。
2. **文档一致性**：分支内 `docs/verification/n2-windows-coverage*.md` 仍引用旧 run `51642452148` 与旧读数 `9502/534/94.38%`、旧分支名/PR #198；最终 head 的新读数只在 PR 正文。建议在合并前（或后续文档提交）回填 run `51659147479` 的三端读数（9507/537/94.35%、9507/497/94.77%、9507/493/94.81%）。
3. **Windows CI 的 mypy 命令**：`gates.yml` 在 Windows runner 上执行的是 `uv run mypy --strict src`（未显式写 `--platform win32`，Windows 原生平台即 win32）；本次已在本地显式复跑 `--platform win32` 并得到 exit 0，判据成立。

## 证据链接

- PR #203：https://github.com/vincento666/mini-harness/pull/203
- run `51659147479`：https://github.com/vincento666/mini-harness/actions/runs/51659147479
- windows job `159683818816`：https://github.com/vincento666/mini-harness/actions/jobs/159683818816
- ubuntu job `159683818747`：https://github.com/vincento666/mini-harness/actions/jobs/159683818747
- macOS job `159696992993`（attempt 2）：https://github.com/vincento666/mini-harness/actions/jobs/159696992993
- macOS attempt 1 job `159683818363`：https://github.com/vincento666/mini-harness/actions/jobs/159683818363
- #198：https://github.com/vincento666/mini-harness/pull/198
