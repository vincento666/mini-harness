# N2 独立验收报告 · PR #198

- **验收结论**：**ISSUES**（判据 1/2/3/4/6/7 通过；判据 5「mypy 绿」不通过：`gates (windows-latest)` 的 `mypy --strict` 退出码 1，windows job 失败）
- **验收角色**：测试工程师（独立新会话，只读；未 merge / 未 push / 未改代码）
- **验收时间**：2026-12-25（Asia/Shanghai）
- **验收对象**：`vincento666/mini-harness` PR [#198](https://github.com/vincento666/mini-harness/pull/198)（draft）
  - base：`exp/agent-team-0.1.5@1140016381f041e7c2c1e4d78605bbfce1021a24`
  - 任务给定 head：`cac5db6`；**实测 PR 当前 head**：`da6b10801d4248e97a1ef0b393edf78843124046`（`change/windows-coverage-n2`）
  - 头漂移核对：`git diff --stat cac5db6..da6b108` 仅改 2 份验证文档（`docs/verification/n2-windows-coverage.md`、`n2-windows-coverage-report.md`，+63/−8），**代码文件在 `cac5db6..da6b108` 之间零差异**，故 run `51642452148` 的代码结论对当前 head 仍适用；但当前 head `da6b108` 的 `gates` pull_request run 因 draft 被跳过，尚无绑定 `da6b108` 的门禁 run。

---

## 一、验收判据逐条结论

| # | 判据 | 结论 | 摘要证据 |
|---|---|---|---|
| 1 | windows coverage exit 0 | **PASS** | job `159628217398`：`覆盖率地板` step `success`，`TOTAL 9502 534 94.38%`（run `51642452148` @ `cac5db6`） |
| 2 | ubuntu 不低于 94.40% | **PASS** | job `159628217038`：`TOTAL 9502 497 94.77%` |
| 3 | 排除清单逐行有理由且 CI 日志可审计 | **PASS**（附 3 条文档措辞小瑕，不阻塞） | 静态解析复核 Stmts 122→80 / 187→149（共 80 条、10 块）；windows 缺号实际减少 37+36=73；`show_missing=true` 已生效，日志逐行可审 |
| 4 | ruff 绿 | **PASS**（windows job 因 mypy 先红导致 ruff step 被 skipped；本地独立复核 head 绿） | ubuntu：`All checks passed!` / `177 files already formatted`；本地 head：`ruff check`、`ruff format --diff` 均 exit 0 |
| 5 | mypy 绿 | **ISSUES（阻塞）** | ubuntu 绿；**windows job 在 step `mypy --strict` 失败（exit 1）**，9 条错误；基线 `1140016` 本地 `mypy --strict src --platform win32` 同样 9 条 → 既有欠账、非本 change 引入，但判据未满足 |
| 6 | diff 仅白名单文件 | **PASS**（按 PR/ADR 声明的 N2 范围核对；任务卡白名单原文未随会话提供） | 7 个文件：`tests/test_cli_web.py`、`process_containment.py`、`fences.py`、`pyproject.toml`、3 份 docs；无越界文件 |
| 7 | 无 force、未改其他 PR | **PASS**（附 1 条观察：auto-pr 自动生成了同分支 PR #199） | 时间线无 `head_ref_force_pushed`；6 个线性提交自 `1140016`；PR #197 head 未变（`ecd49d7`，17:36 前已停止更新） |

---

## 二、CI 运行与日志原文（run `51642452148`）

### 2.1 run / job 总览

```
$ gh run view 51642452148 --repo vincento666/mini-harness
headSha = cac5db6cd845d9d2b25545da10884f9eed79c425
headBranch = change/windows-coverage-n2
event = workflow_dispatch
conclusion = failure

JOB 159628217038 gates (ubuntu-latest) completed success
JOB 159628217398 gates (windows-latest) completed failure
JOB 159628217528 gates (macos-latest) completed cancelled   # steps=[]，未跑任何 step
```

windows job 关键 step 状态（`gh api .../actions/jobs/159628217398`）：

```
pytest 全量（seam ⑥ 的子进程也记账）	completed	success
覆盖率地板	completed	success
覆盖率三端分别报告	completed	success
mypy --strict	completed	failure
ruff check	completed	skipped
ruff format --diff	completed	skipped
```

### 2.2 windows coverage 退出码 0（判据 1）

日志原文（job `159628217398`）：

```
2026-12-24T18:39:32.0463142Z 1740 passed, 46 skipped in 1192.52s (0:19:52)
2026-12-24T18:39:35.4203210Z Name                                            Stmts   Miss   Cover   Missing
...
2026-12-24T18:39:35.4214535Z src\mini_harness\cli\web.py                       289     10  96.54%   147, 164, 168, 250, 259, 262-263, 268, 305, 412
...
2026-12-24T18:39:35.4254401Z src\mini_harness\tools\fences.py                  149      1  99.33%   346
2026-12-24T18:39:35.4281557Z src\mini_harness\tools\process_containment.py      80     14  82.50%   54-57, 65-66, 128, 201-202, 308-309, 313-315
2026-12-24T18:39:35.4289408Z TOTAL                                            9502    534  94.38%
2026-12-24T18:39:36.3917096Z coverage TOTAL                                            9502    534  94.38%  on windows-latest
```

- `覆盖率地板` step 结论 `success`，随后 `覆盖率三端分别报告` 基于 `coverage report --fail-under=94` 再次成功；无 `Coverage failure:` 行。
- `cli/web.py` 缺号 10 行与 ubuntu 逐行相同（基线 windows 为 `289 / 125`，见基线 run `51620133486` / job `159573835776`：`src\mini_harness\cli\web.py 289 125 56.75%`），115 行测量丢失确已全部找回。

### 2.3 ubuntu coverage 与 ruff / mypy（判据 2、4、5）

日志原文（job `159628217038`）：

```
2026-12-24T18:35:37.3577074Z 1774 passed, 12 skipped in 970.73s (0:16:10)
2026-12-24T18:35:39.5014089Z TOTAL                                            9502    497  94.77%
2026-12-24T18:35:40.2559650Z coverage TOTAL                                            9502    497  94.77%  on ubuntu-latest
2026-12-24T18:35:44.2925125Z Success: no issues found in 62 source files
2026-12-24T18:35:44.3899184Z All checks passed!
2026-12-24T18:35:44.4695847Z 177 files already formatted
```

### 2.4 windows mypy 失败原文（判据 5 / 阻塞项）

```
2026-12-24T18:39:39.2723241Z src\mini_harness\tools\process_containment.py:78: error: Module has no attribute "killpg"  [attr-defined]
2026-12-24T18:39:39.2723970Z src\mini_harness\tools\process_containment.py:78: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
2026-12-24T18:39:39.2724601Z src\mini_harness\tools\process_containment.py:83: error: Module has no attribute "killpg"  [attr-defined]
2026-12-24T18:39:39.2725173Z src\mini_harness\tools\process_containment.py:88: error: Module has no attribute "killpg"  [attr-defined]
2026-12-24T18:39:39.2725826Z src\mini_harness\tools\process_containment.py:137: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
2026-12-24T18:39:39.2726469Z src\mini_harness\tools\process_containment.py:221: error: Unused "type: ignore" comment  [unused-ignore]
2026-12-24T18:39:39.2727053Z src\mini_harness\tools\process_containment.py:276: error: Unused "type: ignore" comment  [unused-ignore]
2026-12-24T18:39:39.2727605Z src\mini_harness\tools\process_containment.py:289: error: Unused "type: ignore" comment  [unused-ignore]
2026-12-24T18:39:39.2728154Z src\mini_harness\tools\process_containment.py:294: error: Unused "type: ignore" comment  [unused-ignore]
2026-12-24T18:39:39.2728768Z Found 9 errors in 1 file (checked 62 source files)
2026-12-24T18:39:40.8262050Z ##[error]Process completed with exit code 1.
```

---

## 三、排除清单审计（判据 3）

### 3.1 基线核对（先确认分母与基线数字）

基线 run `51620133486`（`exp/agent-team-0.1.5@1140016`）：

```
# windows / job 159573835776
src\mini_harness\tools\fences.py                  187     37  80.21%
src\mini_harness\tools\process_containment.py     122     51  58.20%
TOTAL                                            9582    722  92.47%
Coverage failure: total of 92.47 is less than fail-under=94.00.
Process completed with exit code 1.

# ubuntu / job 159573835827
src/mini_harness/cli/web.py                       289     10  96.54%
src/mini_harness/tools/fences.py                  187      4  97.86%
src/mini_harness/tools/process_containment.py     122     17  86.07%
TOTAL                                            9582    507  94.71%
```

基线与验收文档、dev 自述一致（92.47% / 94.71%；基线 windows 在覆盖率步即红，从未走到 mypy）。

### 3.2 pragma 位置与块/行口径（静态解析实测）

用 `coverage` 7.16.2 的 `Coverage(config_file=pyproject.toml, source=['mini_harness'])` 对 `1140016` 与 `da6b108` 两份导出树做静态语句统计：

| 文件 | 基线 `Stmts` | 改后 `Stmts` | 减少 | 文档声称 |
|---|---|---|---|---|
| `tools/process_containment.py` | 122 | 80 | **42** | 42 ✓ |
| `tools/fences.py` | 187 | 149 | **38** | 38 ✓ |
| 合计 | 9582（全库） | 9502（全库） | **80** | 80 ✓ |

新增 pragma 位置（head 实际行号，均由 `grep -n 'pragma: no cover'` 核对）：

```
src/mini_harness/tools/process_containment.py:49:  return  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:75:  with contextlib.suppress(  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:81:  def _signal_group(...):  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:86:  def _group_alive(...):  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:97:  def _ignoring_sigint(...):  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:110: async def _wait_group(  # pragma: no cover - POSIX 专属
src/mini_harness/tools/process_containment.py:133: with _ignoring_sigint():  # pragma: no cover - POSIX 专属
src/mini_harness/tools/fences.py:163: return str(_folded_existing_prefix(Path(resolved)))  # pragma: no cover - POSIX 专属
src/mini_harness/tools/fences.py:184: def _same_file(...):  # pragma: no cover - POSIX 专属
src/mini_harness/tools/fences.py:198: def _folded_existing_prefix(...):  # pragma: no cover - POSIX 专属
```

块级口径与文档 §4 的逐块表逐项对上：

- `process_containment`：`49`(1) + `75-78`(2) + `81-83`(3) + `86-93`(8) + `96-107`(10) + `110-121`(9) + `133-142`(9) = **42**；
- `fences`：`163`(1) + `184-192`(5) + `198-235`(32) = **38**；
- 合计 10 个块 80 条语句。

缺号变化对账（实测）：

- windows：`process_containment` 51 → 14（−37），`fences` 37 → 1（−36），合计 **−73**；`722 − 115(cli/web.py) − 73 = 534` ✓
- 其中 7 条为 import 期执行的 `def` / 装饰器行（head 行号 81、86、96、97、110、184、198），排除前在 windows 也已被覆盖，不减少缺号：`80 − 7 = 73` ✓
- ubuntu：`process_containment` 17 → 10（−7），`fences` 4 → 1（−3），合计 **−10**（即 80 条中被排除的语句有 10 条在 ubuntu 原本也缺号，70 条原已覆盖）；`507 − 10 = 497`，`(9502−497)/9502 = 94.77%` ✓

### 3.3 平台不可达核实

逐块核对源码平台条件与调用点：

- `process_containment.py`：
  - `platform` 来源为 `CommandRunner.platform`（`command_runner.py:117-122`：`Win32CommandRunner.platform = "win32"` / `PosixCommandRunner.platform = "posix"`），`default_command_runner()` 在 `sys.platform == "win32"` 时返回 `Win32CommandRunner`（`command_runner.py:125-129`）；Windows 生产路径的 `platform` 恒为 `"win32"`。
  - `kill_now` 在 67-74 行 win32 分支 `taskkill` 后 `return`，75-78 行 POSIX 尾巴不可达；`terminate_tree` 在 129-132 行 win32 分支后 `return`，133-142 行 POSIX 阶梯不可达。
  - `_signal_group` / `_group_alive` / `_wait_group` / `_ignoring_sigint` 只被上述 POSIX 分支调用；`release_if_tree_gone` 第 48 行在 `platform == "win32"` 时短路，第 49 行 `return` 走不到。
  - 测试侧：`tests/test_process_containment.py` 的 POSIX 判据均带 `posix_only = skipif(sys.platform == "win32")`；`tests/test_write_deny.py` 在 Windows 上虽出现 `PosixCommandRunner()`，但两处均在 `SandboxUnavailable` / `confine` 抛错处提前失败，不触达子进程与收尾原语；其余 `PosixCommandRunner` 用例带 `not MACOS` / `not (LINUX and BWRAP)` 跳过。windows CI 实测 1740 passed / 46 skipped，与「POSIX 块未执行」一致。
- `fences.py`：
  - `path_key` 第 161 行 `if os.name == "nt": return _windows_key(resolved)`；Windows 上 `os.name` 恒为 `"nt"`，第 163 行不可达；`_same_file` / `_folded_existing_prefix` 仅由第 163 行（及 225 行）在非 Windows 路径调用，`grep` 无其他调用点或测试直接调用。

结论：新增排除均落在源码显式平台条件下 Windows 不可达的一支，符合 ADR-0078 自定的归类口径；`cli/host.py` / `session/host.py` 无平台条件（`grep -n 'sys.platform\|os.name'` 空，退出码 1），确实未被排除，windows 日志里 `cli/host.py` 的 632 / 1456 / 1557、`session/host.py` 的 1843-1849 缺号仍在（未藏可执行代码）。

### 3.4 CI 日志可审计性

`pyproject.toml` 新增 `show_missing = true` 已生效：基线日志没有 `Missing` 列，收口 run 两端日志均逐行打印缺号。windows 日志中：

- `process_containment.py` 的 `Missing` 为 `54-57, 65-66, 128, 201-202, 308-309, 313-315`——新增排除的 49 / 75-78 / 81-83 / 86-93 / 96-107 / 110-121 / 133-142 均已消失，未排除的 `kill_all`（54-57）与 `pid <= 0` 守卫（65-66）仍在；
- `fences.py` 的 `Missing` 仅剩 `346`；
- ubuntu 日志同样可对照：`process_containment` 80/10、`fences` 149/1，分母变化与块清单一致。

### 3.5 文档/口径小瑕（非阻塞，建议顺手修正）

1. 任务说明括注「逐行口径 69 + 7 条 import 期 def/装饰器」与实测不符：实测排除 80 条语句、其中 7 条 import 期、windows 缺号实际减少 **73** 条（`80−7=73`，由两端日志逐文件差额复核：37+36=73），产物文档（ADR-0078、`n2-windows-coverage.md` §4.2）写的也是 73，未见 69。
2. `n2-windows-coverage.md` §4.3 称 `process_containment` 的 4 条可执行未测是「`kill_all` / `kill_now` 的 `pid <= 0` 守卫」。实测 windows 相对 ubuntu 多缺 5 行（54-57、65），但 ubuntu 另缺 1 行 192（Windows 已覆盖），净差才是 4；措辞略粗，不影响结论。
3. ADR-0078 写「ubuntu 因此丢掉 80 条本来覆盖到的 POSIX 语句（实测 94.71% → 94.6x%）」略不精确：80 条中有 10 条在 ubuntu 原本也缺号（`n2-windows-coverage.md` §4.2 已正确写出），且实测 ubuntu 为 94.77%（不降反升）。

---

## 四、ruff / mypy 独立复核（判据 4、5）

将 `1140016` 与 `da6b108` 分别导出到 `/tmp/n2base`、`/tmp/n2head`，`uv sync --frozen` 后直接运行对应 `.venv/bin/{ruff,mypy}`（ruff 0.17.1 / mypy 2.4.0，与 CI 锁文件一致）。

### 4.1 ruff

```
# head（da6b108）
$ .venv/bin/ruff check src tests      → All checks passed!            exit=0
$ .venv/bin/ruff format --diff src tests → 177 files already formatted  exit=0

# base（1140016）
$ .venv/bin/ruff check src tests      → All checks passed!            exit=0
$ .venv/bin/ruff format --diff src tests → 177 files already formatted  exit=0
```

结论：**PASS**。备注：windows CI 因 `mypy` 步骤先失败，`ruff check` / `ruff format --diff` 两步被 skipped；ruff 为静态检查，与 OS 无关，本地 head 独立复核覆盖同一 `src tests` 集合。

### 4.2 mypy（基线对比）

```
# base 1140016
$ .venv/bin/mypy --strict src                 → Success: no issues found in 62 source files   exit=0
$ .venv/bin/mypy --strict src --platform win32
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:81: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:86: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:133: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:217: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:272: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:285: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:290: error: Unused "type: ignore" comment  [unused-ignore]
Found 9 errors in 1 file (checked 62 source files)   exit=1

# head da6b108
$ .venv/bin/mypy --strict src                 → Success: no issues found in 62 source files   exit=0
$ .venv/bin/mypy --strict src --platform win32
src/mini_harness/tools/process_containment.py:78:  error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:78:  error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:83:  error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:88:  error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:137: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:221: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:276: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:289: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:294: error: Unused "type: ignore" comment  [unused-ignore]
Found 9 errors in 1 file (checked 62 source files)   exit=1
```

判定：

1. **基线同样存在**：是。基线本地 `--platform win32` 同样 9 条，消息、错误类型、文件全部相同（行号 76/81/86/133/217/272/285/290 → 78/83/88/137/221/276/289/294 的位移来自本 change 在 `kill_now` / `_wait_group` 处拆分换行与新增 pragma 行）。
2. **是否本 change 引入**：否。改动仅新增注释与两处换行，未改 `os.killpg`/`SIGKILL`/`type: ignore` 逻辑；基线 windows job 在 coverage 步即红、从未执行到 mypy，本次是把既有欠账暴露到门禁面上。
3. **是否超出白名单**：修法要么给 `process_containment.py` 的 POSIX 原语加 `sys.platform` / `TYPE_CHECKING` 分支（行为面/结构改动），要么改 `[tool.mypy]` 口径（`overrides`/`platform` 相关配置）；两者都超出「逐块加 pragma 注释」的 N2 白名单与任务范围，按流程应由人裁决后再立单。
4. **是否满足 N2 的「ruff/mypy 绿」判据**：**不满足**。`gates (windows-latest)` job conclusion=`failure`，`mypy --strict` step exit 1；按 AGENTS.md「完成 = 测试、覆盖率地板、`mypy --strict`、ruff 四道全绿」与发布门禁「三端 gates 全绿」，不能判为 mypy 绿，也不能在本项未解决/未获人裁豁免前断言 N2 验收通过。

---

## 五、diff 白名单与内容审查（判据 6）

```
$ git diff --stat 1140016...da6b108
 docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md | 13 +  (A)
 docs/verification/n2-windows-coverage-report.md                                    | 41 +  (A)
 docs/verification/n2-windows-coverage.md                                           | 115 +  (A)
 pyproject.toml                                                                     |  4 +  (M)
 src/mini_harness/tools/fences.py                                                   |  6 +- (M)
 src/mini_harness/tools/process_containment.py                                      | 18 +- (M)
 tests/test_cli_web.py                                                              | 133 +- (M)
```

- `src/mini_harness/tools/process_containment.py`、`fences.py`：除 pragma 注释与两处换行外无逻辑变更；
- `pyproject.toml`：仅新增 `show_missing = true` 及 4 行说明注释，地板仍 `fail_under = 94`、`precision = 2`；
- `tests/test_cli_web.py`：Windows 收尾改 `CTRL_BREAK` 广播（一次性 helper + 读数落文件 + 独占控制台），非 Windows 路径保持 `terminate()`；`returncode == 0` 断言扩到两端（Linux 上原本就成立）；本地在 head 上跑 `tests/test_cli_web.py`：`33 passed in 65.17s`，ubuntu CI 全量 `1774 passed / 12 skipped`；
- 3 份 docs：ADR-0078 与两份验证/交付记录；
- 无其他文件（无 `cli/host.py`、`tools/write_deny.py`、`tools/bash_tools.py`、`tests/test_host_remote.py` 改动，与文档声明一致）；
- 备注：`cli/host.py` / `cli/web.py` 虽在文档所述「pragma 白名单」内，实际未加 pragma，无越界；任务卡白名单原文未在仓库中，本项按 PR 正文与 ADR/验证记录声明的范围核对。

---

## 六、分支纪律（判据 7）

- 提交链为 6 个线性提交，父链完整，merge-base = `1140016381f041e7c2c1e4d78605bbfce1021a24`：

```
57581ec  parents 1140016  test(cli-web): windows 收尾改用独占控制台广播 CTRL_BREAK_EVENT（N2）
d8225ae  parents 57581ec  chore(coverage): 逐块排除 80 条 Windows 不可达语句（N2）
896aaa8  parents d8225ae  docs(coverage): ADR-0078 与 N2 windows 覆盖率收口记录
cac5db6  parents 896aaa8  docs(coverage): 验证记录里的分支名对齐实际分支（change/windows-coverage-n2）
021f38f  parents cac5db6  docs(coverage): 回填 N2 收口 run 的实测读数（windows 94.38% / ubuntu 94.77%）
da6b108  parents 021f38f  docs(coverage): N2 交付报告（验收对照、排除清单、回滚、上报项）
```

- PR 时间线（`gh api .../issues/198/timeline`）：无 `head_ref_force_pushed`、无 force push；仅有 1 条 `base_ref_changed`（2026-12-24T18:18:53Z，`vincento666` 操作，base 由 `main` 改为 `exp/agent-team-0.1.5`）与若干 `committed`。
- 远端分支 `origin/change/windows-coverage-n2` = `da6b10801d4248e97a1ef0b393edf78843124046`，与 PR head 一致。
- 未改其他 PR：旧尝试 PR #197（`change/n2-windows-coverage`）head 仍为 `ecd49d7`、`updatedAt 2026-12-24T17:36:07Z`，早于本分支首个提交（18:17:53），未被触碰；但 **PR #199（同分支 `change/windows-coverage-n2` → `main`）由 `auto-pr.yml` 工作流自动创建**（18:19:03，draft），属推送分支的自动产物而非手工改其他 PR，需注意不要误合 #199。

---

## 七、阻塞项与处置建议

### 阻塞项（1 项，导致本次判 ISSUES）

1. **windows `mypy --strict` 红 → `gates (windows-latest)` job 失败**
   - 现象：run `51642452148` / job `159628217398` 的 `mypy --strict` exit 1，9 条错误全在 `src/mini_harness/tools/process_containment.py`（5 条 `attr-defined`：`os.killpg`×3、`signal.SIGKILL`×2；4 条 `unused-ignore`：`_CtypesJobApi`）。
   - 归属：**既有欠账**。基线 `1140016` 本地 `mypy --strict src --platform win32` 同样 9 条（行号不同，消息与错误类型逐条相同）；基线 windows job 在覆盖率步即红、未走到 mypy；不是本 change 引入。
   - 为何阻塞：它直接使 N2 判据 5「mypy 绿」与门禁「三端 gates 全绿」不成立；本 change 已修改 `process_containment.py`（虽仅注释/换行），且 PR 正文自认该红灯仍红。
   - 修复所需范围（供人裁，非本验收执行）：二选一——① 在 `process_containment.py` 用 `sys.platform` / `TYPE_CHECKING` 条件收敛 POSIX 原语引用与 `type: ignore`，使其在 win32 类型检查下不解析 `os.killpg`/`signal.SIGKILL`（涉及 1 个文件、约 9 处告警，需保持 POSIX/Windows 两端运行行为不变并补/跑两端判据）；② 调整 `[tool.mypy]` 的 win32 口径（overrides / 忽略策略）——属门禁口径变更，须人裁。两种都超出当前 N2 白名单，应在修复单或裁决后另立/扩范围实施，不能由实现者或测试在本次验收内自行放宽。

### 非阻塞观察（建议在处理时一并确认）

1. **head 漂移**：任务给定 head `cac5db6`，当前实际 head `da6b108`（+2 文档提交，代码零差异）；`da6b108` 的 `gates` pull_request run 因 draft 被 `if` 跳过（`51646660412`/`51646660542`，conclusion=skipped）。建议转 ready 或在最终 head 上重跑 `workflow_dispatch`，让门禁 run 与最终 head 一一对应。
2. **macOS 无读数**：run `51642452148` 的 `gates (macos-latest)` job `159628217528` conclusion=`cancelled`、`steps=[]`。若发布门禁要求三端齐全，需补跑并补记录。
3. **PR #199 重复副本**：`auto-pr.yml` 自动创建了指向 `main` 的同分支 draft PR #199；验收与后续合并只应围绕 #198（base `exp/agent-team-0.1.5`），避免误合。
4. **文档小瑕**：见 §3.5 三条（任务说明中的 `69`、§4.3 的「4 条」措辞、ADR 的「80 条本来覆盖到」表述），均不影响实测结论与审计链。

---

## 八、复现命令清单

```bash
# PR 元数据与 CI
gh pr view 198 --repo vincento666/mini-harness --json baseRefName,headRefOid,isDraft,files
gh run view 51642452148 --repo vincento666/mini-harness --json jobs,conclusion,headSha
gh api repos/vincento666/mini-harness/actions/jobs/159628217398/logs
gh api repos/vincento666/mini-harness/actions/jobs/159628217038/logs
gh api repos/vincento666/mini-harness/actions/jobs/159573835776/logs   # 基线 windows
gh api repos/vincento666/mini-harness/actions/jobs/159573835827/logs   # 基线 ubuntu
gh api repos/vincento666/mini-harness/issues/198/timeline

# 本地复核（基线 vs head，导出树到 /tmp 避免污染仓库）
git fetch origin exp/agent-team-0.1.5:refs/remotes/origin/exp/agent-team-0.1.5 \
                 'refs/pull/198/head:refs/remotes/origin/pr/198'
git archive origin/exp/agent-team-0.1.5 | tar -x -C /tmp/n2base
git archive origin/pr/198              | tar -x -C /tmp/n2head
(cd /tmp/n2head && uv sync --frozen --no-progress)
(cd /tmp/n2head && .venv/bin/ruff check src tests && .venv/bin/ruff format --diff src tests)
(cd /tmp/n2head && .venv/bin/mypy --strict src && .venv/bin/mypy --strict src --platform win32)
(cd /tmp/n2base && .venv/bin/mypy --strict src && .venv/bin/mypy --strict src --platform win32)
(cd /tmp/n2head && .venv/bin/python -m pytest -q tests/test_cli_web.py)

# 静态语句/排除口径
# 对两棵树分别运行 coverage Coverage(config_file='pyproject.toml', source=['mini_harness'])
# 的 _analyze(...).statements 计数，核对 122→80 / 187→149
```

---

**最终结论：ISSUES**。N2 的覆盖率收口目标（windows 94.38% 退出码 0、ubuntu 94.77%、80 条语句/10 块排除可逐条审计、ruff 绿、diff 范围与分支纪律）均经独立证据核实成立；唯一阻塞是 windows `mypy --strict` 的 9 条既有错误使 `gates (windows-latest)` 仍失败，按「mypy 绿」判据与三端门禁要求不能判 PASS，须由人裁修复范围/是否豁免后再复验。
