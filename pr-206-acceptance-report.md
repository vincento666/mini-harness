# PR #206 组合独立验收报告

- 结论：**PASS**
- 验收角色：测试工程师（独立新会话，只读；未 merge / 未 push / 未改代码）
- 仓库：`vincento666/mini-harness`
- 对象：PR #206（ready，base `exp/agent-team-0.1.5@3673af1f79738496ad9cb136417ddc13b9517334`，head `change/n2-plus-shell-encoding@de622264eb299e65541bff82ace982c22839ffa4`）
- 覆盖 change：N2（#203，Windows 覆盖率收口）+ shell 编码（#204，`kernel_projection.py` utf-8 输出）
- 验收时间：2026-12-25（Asia/Shanghai）
- 证据目录：`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/`（CI 三端原始日志、API JSON、本地门禁日志、cp1252 复现输出）

---

## 一、判据逐条结论

| # | 验收判据 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | PR 事件 run `51675637020`：actor `vincento666`、sha `de62226`、conclusion success、3 job 全绿；三端 pytest / coverage / mypy / 壳 vitest 数值符合；三端 ruff 绿；无关键 skipped | **PASS** | run `event=pull_request`、`actor=vincento666`、`head_sha=de62226…`、`conclusion=success`；3 job `159738403460 / 159738403864 / 159738403800` 全 success；三端读数与判据逐项一致 |
| 2 | 三端 gates 在 PR checks 里；不是 `workflow_dispatch` 读数 | **PASS** | `gh pr checks 206` 三端 gates 的 URL 均指向 run `51675637020`；dispatch 预校验 run `51671250190` 未作为结论 |
| 3 | diff vs `exp@3673af1` = 9 文件 / 365 行；N2 7 + shell 2；无 `src/` 行为面改动；`pyproject.toml` 仅 `show_missing=true` | **PASS** | `git diff --shortstat 3673af1 de62226` = `9 files changed, 339 insertions(+), 26 deletions(-)`；AST 比对两个 `src/` 文件完全相等（仅注释）；pyproject 去注释后仅 `+show_missing = true` |
| 4 | #203/#204 未改、未关、未 force；#205 已关闭并由 #206 取代；#206 未合并 | **PASS** | #203 OPEN head `60e2b42`；#204 OPEN head `3942254`；两者 timeline 无 `closed` / `head_ref_force_pushed`，`updated_at` 均早于 #206 创建；#205 CLOSED（base `main`，同 head，评论注明由 #206 取代）；#206 `merged_at=null`、`state=open`、`draft=false` |
| 5 | ubuntu SIGINT 真实竞态本轮未命中，作为已知风险记录 | **PASS（未命中）** | 三端日志无 `SIGINT` / `KeyboardInterrupt` / `FAILED` / `ERROR` / `timeout` / `Traceback`；pytest 全绿；已知风险记录在案 |
| 6 | shell cp1252 用例与 N2 coverage/mypy 判据在组合 head 上成立 | **PASS** | 本地组合 head：base `PYTHONIOENCODING=cp1252` 复现 `UnicodeEncodeError: 'charmap' codec can't encode…`，head 输出合法 utf-8 JSON；kernel-diff `2 passed`；壳全量 `84 files / 689 passed`；本地 coverage `TOTAL 9507 528 94.45%`（exit 0）；`mypy --strict` Success |

---

## 二、证据与命令原文

### 1. PR #206 元数据与合并状态

命令：

```bash
gh api repos/vincento666/mini-harness/pulls/206
```

原文（节选）：

```text
number: 206
title: change(n2+shell): 组合 N2 覆盖率收口与壳 vitest 编码修复（承 #203 + #204）
state: open
draft: False
merged: False
merged_at: None
closed_at: None
additions: 339
deletions: 26
changed_files: 9
commits: 7
mergeable: True
mergeable_state: clean
user: vincento666
base: exp/agent-team-0.1.5 3673af1f79738496ad9cb136417ddc13b9517334
head: change/n2-plus-shell-encoding de622264eb299e65541bff82ace982c22839ffa4
```

### 2. PR 事件 run 与三端 job

命令：

```bash
gh api repos/vincento666/mini-harness/actions/runs/51675637020
gh api repos/vincento666/mini-harness/actions/runs/51675637020/jobs
```

原文（节选）：

```text
id: 51675637020
name: gates
event: pull_request
status: completed
conclusion: success
head_sha: de622264eb299e65541bff82ace982c22839ffa4
head_branch: change/n2-plus-shell-encoding
created_at: 2026-12-24T22:08:18Z
updated_at: 2026-12-24T22:34:12Z
actor: vincento666
triggering_actor: vincento666
pull_requests: [(206, 'de622264eb299e65541bff82ace982c22839ffa4')]

total_count: 3
JOB 159738403460 gates (ubuntu-latest) completed success
JOB 159738403800 gates (macos-latest) completed success
JOB 159738403864 gates (windows-latest) completed success
```

三端 job 步骤结论（`gh api .../jobs`）：

- ubuntu `159738403460`：20 个有效步骤全 `success`；仅 `pytest 失败名单（annotation）`（`if: failure()`）`skipped`。
- macos `159738403800`：除 `装 bubblewrap（Linux 写拒绝后端）`（`if: runner.os == 'Linux'`）与 `pytest 失败名单` 条件性 `skipped` 外，全 `success`。
- windows `159738403864`：同 macos，条件性 `skipped` 仅上述两步，其余全 `success`。

### 3. 三端关键读数（来自原始 job 日志）

日志文件：`pr-206-evidence/job-ubuntu.log`、`job-windows.log`、`job-macos.log`。

| 项 | ubuntu-latest (`159738403460`) | windows-latest (`159738403864`) | macos-latest (`159738403800`) |
|---|---|---|---|
| pytest | `1774 passed, 12 skipped in 1143.19s` | `1740 passed, 46 skipped in 1436.47s` | `1773 passed, 13 skipped in 999.27s` |
| coverage | `TOTAL 9507 495 94.79%` | `TOTAL 9507 537 94.35%` | `TOTAL 9507 495 94.79%` |
| mypy --strict | `Success: no issues found in 62 source files` | `Success: no issues found in 62 source files` | `Success: no issues found in 62 source files` |
| ruff check | `All checks passed!` | `All checks passed!` | `All checks passed!` |
| ruff format --diff | `177 files already formatted` | `177 files already formatted` | `177 files already formatted` |
| 壳 vitest | `Test Files 84 passed (84)` / `Tests 689 passed (689)` | 同左 | 同左 |
| kernel-diff | `✓ tests/core/kernel-diff.test.ts (2 tests) 600ms` | `✓ tests/core/kernel-diff.test.ts (2 tests) 757ms` | `✓ tests/core/kernel-diff.test.ts (2 tests) 1036ms` |

原始日志行（节选）：

```text
# ubuntu
1774 passed, 12 skipped in 1143.19s (0:19:03)
TOTAL                                            9507    495  94.79%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 600ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# windows
1740 passed, 46 skipped in 1436.47s (0:23:56)
TOTAL                                            9507    537  94.35%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 757ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# macos
1773 passed, 13 skipped in 999.27s (0:16:39)
TOTAL                                            9507    495  94.79%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 1036ms
Test Files  84 passed (84)
     Tests  689 passed (689)
```

三端 `覆盖率地板` 步骤均为 `success`（exit 0），无 `Coverage failure`；windows 94.35% ≥ 94。

#### 关于 skipped（无关键 skipped）

- 三端 `passed + skipped` 均为 **1786**（ubuntu 1774+12、windows 1740+46、macos 1773+13），用例集合一致，无 `failed/error/deselected`。
- 本地 ubuntu 复跑带 `-rs` 得到 31 skipped；其中 19 条是「远程门槛需要一个可用的 OS 写拒绝后端 / 需要 Linux 上的 bwrap」（本地无 bwrap，CI ubuntu 已装 bwrap 会执行），剩余 12 条与 CI ubuntu 的 12 skipped 完全对上：macOS Seatbelt 专属 4、Windows Ctrl-C/fsutil/junction/NTFS 专属 5、两条明确标注「压力预算规则下不可达」的占位 1+1、以及 Windows Ctrl-C 判据 1 条（`test_cli_chat.py:863` 等）。均为平台/环境条件或结构性不可达，**无门禁用例被静默跳过**。

### 4. PR checks（三端 gates 在 PR checks 里，非 dispatch）

命令：

```bash
gh pr checks 206 --repo vincento666/mini-harness
```

原文：

```text
auto-pr	pass	12s	https://github.com/vincento666/mini-harness/actions/runs/51675561113/job/159738152330
gates (macos-latest)	pass	18m2s	https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403800
gates (ubuntu-latest)	pass	20m11s	https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403460
gates (windows-latest)	pass	25m49s	https://github.com/vincento666/mini-harness/actions/runs/51675637020/job/159738403864
key-check	pass	3s	https://github.com/vincento666/mini-harness/actions/runs/51675560936/job/159738152027
real-endpoint	pass	20s	https://github.com/vincento666/mini-harness/actions/runs/51675560936/job/159738219168
```

三端 gates 的 check 链接全部指向 PR 事件 run `51675637020`，不是 `workflow_dispatch` 的 `51671250190`。

### 5. diff 与来源核对

命令：

```bash
git diff --numstat 3673af1f79738496ad9cb136417ddc13b9517334 de622264eb299e65541bff82ace982c22839ffa4
git diff --shortstat 3673af1 de62226
git diff --name-status 3673af1 de62226
git log --oneline 3673af1..de62226
```

原文：

```text
13	0	docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md
41	0	docs/verification/n2-windows-coverage-report.md
115	0	docs/verification/n2-windows-coverage.md
4	0	pyproject.toml
21	7	shell/tests/core/kernel-diff.test.ts
5	2	shell/tests/kernel_projection.py
3	3	src/mini_harness/tools/fences.py
11	7	src/mini_harness/tools/process_containment.py
126	7	tests/test_cli_web.py

 9 files changed, 339 insertions(+), 26 deletions(-)

de62226 fix(shell): kernel_projection 写 utf-8 字节，修 Windows 的 vitest 编码红
60e2b42 docs(coverage): N2 交付报告（验收对照、排除清单、回滚、上报项）
b563a2c docs(coverage): 回填 N2 收口 run 的实测读数（windows 94.38% / ubuntu 94.77%）
21c9535 docs(coverage): 验证记录里的分支名对齐实际分支（change/windows-coverage-n2）
b25d995 docs(coverage): ADR-0078 与 N2 windows 覆盖率收口记录
b265fbb chore(coverage): 逐块排除 80 条 Windows 不可达语句（N2）
8bc2d71 test(cli-web): windows 收尾改用独占控制台广播 CTRL_BREAK_EVENT（N2）
```

构成核对：

- N2 7 文件：`tests/test_cli_web.py`、`src/mini_harness/tools/fences.py`、`src/mini_harness/tools/process_containment.py`、`pyproject.toml`、`docs/adr/0078-…md`、`docs/verification/n2-windows-coverage.md`、`docs/verification/n2-windows-coverage-report.md`。
- shell 2 文件：`shell/tests/kernel_projection.py`、`shell/tests/core/kernel-diff.test.ts`。
- `.github/workflows/**` diff 为空。
- `src/` 无行为面改动：AST 比对 `fences.py`、`process_containment.py` 在 `3673af1` 与 `de62226` 的 `ast.dump(ast.parse(...))` 均为 `True`（仅新增 `# pragma: no cover - POSIX 专属` 注释）。
- `pyproject.toml` 去掉注释/空行后的净改动仅：`+show_missing = true`。
- 组合关系：`de62226` 父提交为 `60e2b42`；`diff(60e2b42..de62226)` 与 `diff(3673af1..3942254)` 逐字节相同（命令 `diff <(...) <(...)` 输出 `IDENTICAL_DIFF`）。

### 6. #203 / #204 / #205 状态

命令与原文（节选）：

```text
=== PR #203 ===
{"baseRefName":"exp/agent-team-0.1.5","closedAt":null,"headRefName":"change/windows-coverage-n2-v2","headRefOid":"60e2b4222dab1e819ee401ceb855a09e48da87d5","isDraft":false,"mergedAt":null,"number":203,"state":"OPEN"}

=== PR #204 ===
{"baseRefName":"exp/agent-team-0.1.5","closedAt":null,"headRefName":"fix/win-shell-vitest-encoding","headRefOid":"39422542856b5e2a422b7b5ed90f940628a90527","isDraft":true,"mergedAt":null,"number":204,"state":"OPEN"}

=== PR #205 ===
{"baseRefName":"main","closedAt":"2026-12-24T22:08:49Z","headRefName":"change/n2-plus-shell-encoding","headRefOid":"de622264eb299e65541bff82ace982c22839ffa4","isDraft":true,"mergedAt":null,"number":205,"state":"CLOSED"}
```

- 远端分支 head 与上述一致：`change/windows-coverage-n2-v2=60e2b42`、`fix/win-shell-vitest-encoding=3942254`、`change/n2-plus-shell-encoding=de62226`、`exp/agent-team-0.1.5=3673af1`。
- timeline 事件统计：#203 `{'committed': 6, 'base_ref_changed': 1, 'renamed': 1, 'ready_for_review': 1, 'cross-referenced': 1, 'commented': 1}`；#204 `{'committed': 1, 'commented': 1}`；均无 `closed` / `head_ref_force_pushed`。
- #203 `updated_at=2026-12-24T21:11:25Z`、#204 `updated_at=2026-12-24T22:03:02Z`，均早于 #206 创建（`2026-12-24T22:08:14Z`）。
- #205 评论（`vincento666`，2026-12-24T22:08:49Z）注明由 #206 取代，并于 22:08:50Z 关闭；`closed_at` 一致。

### 7. SIGINT 已知竞态检查

对三端原始日志执行：

```bash
grep -n -i -E 'SIGINT|KeyboardInterrupt|FAILED|ERROR|Traceback|timeout|timed out|flaky|retry|cancel' job-*.log
```

排除 setup/命令文本噪声后无命中；三端 pytest 均 `0 failed`、无重试/取消。**本轮未命中**已知 ubuntu SIGINT 竞态（spawn 窗口 abort 进程组回收），按判据记为已知风险，不算 #206 失败。

### 8. 组合 head 本地复验（只读 worktree `/tmp/pr206-head@de62226`）

环境：Linux、Python 3.13.5（CI 为 3.12）、`uv sync --frozen`、`npm ci`；本地无 `bwrap`。

#### 8.1 shell cp1252 先红后绿

命令：

```bash
# base 3673af1 的脚本
PYTHONIOENCODING=cp1252 uv run --frozen python /tmp/kernel_projection_base.py shell/tests/fixtures/mock-turn.jsonl
# head de62226 的脚本
PYTHONIOENCODING=cp1252 uv run --frozen python shell/tests/kernel_projection.py shell/tests/fixtures/mock-turn.jsonl
```

原文：

```text
=== BASE (3673af1) with PYTHONIOENCODING=cp1252 ===
exit=1
  File "/usr/lib/python3.13/encodings/cp1252.py", line 19, in encode
    return codecs.charmap_encode(input,self.errors,encoding_table)[0]
UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4: character maps to <undefined>

=== HEAD (de62226) with PYTHONIOENCODING=cp1252 ===
exit=0
valid utf8 json, messages= 2
has_chinese= True
```

#### 8.2 壳测试（tsc + kernel-diff + 全量 vitest）

原文：

```text
tsc_exit=0
✓ tests/core/kernel-diff.test.ts (2 tests) 430ms
Test Files  1 passed (1)
     Tests  2 passed (2)
...
 Test Files  84 passed (84)
      Tests  689 passed (689)
vitest_exit=0
```

#### 8.3 Python 四道门禁（组合 head）

原文：

```text
All checks passed!
ruff_check_exit=0
177 files already formatted
ruff_format_exit=0
Success: no issues found in 62 source files
mypy_exit=0
1755 passed, 31 skipped in 742.15s (0:12:22)
pytest exit=0
Combined 400 files, skipped 202
TOTAL                                            9507    528  94.45%
coverage exit=0
```

说明：本地 31 skipped = CI ubuntu 12 skipped + 19 条依赖 bwrap/OS 写拒绝后端的用例（本地无 bwrap）；本地 coverage 94.45% ≥ 94，`TOTAL` 语句数 9507 与三端 CI 一致。

---

## 三、观察项 / 非阻塞记录

1. **同 sha 上的机器人失败 run（不影响 #206 门禁结论）**：`de62226` 上共有 5 条 run，其中 PR 事件 gates 有两条：
   - `51675634092`（run #1072）：`event=pull_request`、`actor=github-actions[bot]`、`conclusion=failure`、`total_count=0` job、无 check run；创建时间 `22:08:16Z`，与 auto-pr 机器人创建 draft PR #205（`base=main`，`22:08:13Z`）吻合，3 秒后 #205 被关闭（`22:08:49Z`，评论注明由 #206 取代）。
   - `51675637020`（run #1073）：`event=pull_request`、`actor=vincento666`、`conclusion=success`、3 job 全绿；`gh pr checks 206` 三端 gates 全部指向它。
   结论：PR #206 的门禁结论取 `51675637020`；`51675634092` 是误基 `main` 的 #205 draft 触发的空跑（0 job），不构成 #206 的失败项，但建议后续排查 auto-pr 在 `exp` 分支推送上为何开 `base=main` 的 PR，避免再次产生歧义 run。
2. **N2 文档中的历史读数**：diff 内 `docs/verification/n2-windows-coverage-report.md` 与 `n2-windows-coverage.md` §7 仍记录早期 run `51642452148` 的 `9502 / 534 / 94.38%` 与「windows mypy ISSUES」；本次 #206 组合 base 上的实测为 `9507 / 537 / 94.35%`、windows mypy Success（PR 正文已按新读数说明）。属来源文档未回填新 base 读数，不影响本次验收判据，记录备查。
3. **#203 / #204 仍为 OPEN**：按 PR #206 正文与人审边界，保留来源与证据链、不自行关闭；本次判据只要求「未改、未关、未 force」，已满足。
4. **已知风险**：ubuntu SIGINT 真实竞态（spawn 窗口 abort 进程组回收）本轮未命中；保留为已知风险，后续如命中需按新缺陷处理。
5. **本地环境差异**：本地 Python 3.13 下裸 `uv run` 会因 `aiohttp` 依赖解析失败，故本地统一用 `uv run --frozen` / `.venv`；CI 三端 Python 3.12 未受影响。

---

## 四、证据清单

目录：`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/`

- `job-ubuntu.log`、`job-windows.log`、`job-macos.log`：三端 gates job 原始日志
- `run-51675637020.json`、`run-51675637020-jobs.json`、`check-runs-de62226.json`
- `pr206.json`、`pr203.json`、`pr204.json`、`pr205.json`、`pr206-checks.txt`
- `diff-numstat.txt`
- `kp_base.err`、`kp_head.out`：cp1252 复现输出
- `local-pytest.log`、`local-coverage.log`、`local-ruff.log`、`local-format.log`、`local-mypy.log`、`local-vitest.log`、`local-tsc.log`：本地组合 head 复验日志
