# PR #206 最终增量验收报告（head `f98b47c`）

- 结论：**PASS**
- 验收角色：测试工程师（独立新会话，只读；未 merge / 未 push / 未改代码）
- 仓库：`vincento666/mini-harness`；对象：PR #206（base `exp/agent-team-0.1.5@3673af1`，当前 head `f98b47cdb9ff9c89ef4c02a6e497fda469284f86`）
- 验收时间：2026-12-25 09:40–09:45（Asia/Shanghai）
- 证据目录：`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/`（新增 `docs-increment-de62226-to-f98b47c.diff`、`revert-4e6c431-to-f98b47c.diff`、`pr206-final.json`、`final-job-159822938866.log`、`api-job-159811641038.log`、`api-job-159822940391.log`、`api-job-159822941121.log`）

---

## 一、判据逐条结论

| # | 验收判据 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | `de62226..f98b47c` 净 diff 为 3 个 `docs/**` 文件、`+66−55`，`reports/**` 净 diff 为 0 | **PASS** | `git diff --shortstat de62226 f98b47c` = `3 files changed, 66 insertions(+), 55 deletions(-)`；仅三个 docs 文件；`reports/` diff 0 行；`f98b47c` 为 `4e6c431` 的 revert 子提交（`-99`），`4e6c431` 仍在其祖先链上，未 force |
| 2 | `3673af1..f98b47c` = 9 文件 / 376 行（≤400 / ≤20） | **PASS** | `9 files changed, 350 insertions(+), 26 deletions(-)` = 376 行；PR API `changed_files=9`、`additions=350`、`deletions=26`、`commits=12` |
| 3 | gates run `51697766945` 是 PR 事件（head `f98b47c`），三端 success；ubuntu `159822938866` 1774/12、94.77%；windows `159811641304` 1740/46、94.35%；macOS `159811641342` 1773/13、94.81%；mypy 三端 Success | **PASS** | run `event=pull_request`、`head_sha=f98b47c`、`conclusion=success`、`run_attempt=2`；三端读数逐项吻合；mypy 三端 `Success: no issues found in 62 source files`；ruff 三端绿；壳 84/689；kernel-diff 2 tests |
| 4 | ubuntu attempt 1 的 `test_sigint_in_a_serve_subprocess_exits_with_five` `TimeoutExpired` 为已知 spawn 窗口竞态，rerun 后绿，按已知风险记录 | **PASS（已知风险）** | attempt 1 日志原文：`FAILED tests/test_cli_serve.py::test_sigint_in_a_serve_subprocess_exits_with_five - subprocess.TimeoutExpired … timed out after 30 seconds`、`1 failed, 1773 passed, 12 skipped`；attempt 2 ubuntu success `1774 passed, 12 skipped`；记录为已知风险，不计 #206 失败 |
| 5 | PR 正文已更新 head / 376 行 / 复跑 | **PASS** | 正文含 `head=f98b47c`、`revert`、`9 文件 / +350 / −26 = 376 行`、`12 个提交`、run `51697766945` 三端 job/读数表、attempt 1 flake 与 rerun 说明 |
| 6 | `#203` / `#204` 未动 | **PASS** | 均 OPEN；head 仍 `60e2b42` / `3942254`；`updated_at` 仍为 `2026-12-24T21:11:25Z` / `2026-12-24T22:03:02Z`；无 close / force |
| 7 | `#206` 未合并 | **PASS** | `state=open`、`merged=False`、`merged_at=None`、`closed_at=None` |

---

## 二、关键证据原文

### 1. 提交链与 diff 范围

```text
$ git log --oneline de62226..f98b47c
f98b47c revert: 从 #206 撤掉 reports/ 交付报告（不进 PR）
4e6c431 feat: update workspace
7cdfc49 docs(coverage): 记录 POSIX 端覆盖率在 run 之间的 2 行抖动
bb61334 docs(coverage): 统一 ADR-0078 与交付报告的 host 派生 guard 行号/行数
1677e15 docs(coverage): N2 读数统一到 PR 事件 run 51675637020

$ git log -1 --format='%H %P %s' f98b47c
f98b47cdb9ff9c89ef4c02a6e497fda469284f86 4e6c431a9a027d466a35fa8ce7aa5ae82b2de101 revert: 从 #206 撤掉 reports/ 交付报告（不进 PR）

$ git diff --numstat de62226 f98b47c
4	4	docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md
15	15	docs/verification/n2-windows-coverage-report.md
47	36	docs/verification/n2-windows-coverage.md

$ git diff --shortstat de62226 f98b47c
 3 files changed, 66 insertions(+), 55 deletions(-)

$ git diff --name-only de62226 f98b47c | grep -v '^docs/'
NONE

$ git diff --stat de62226 f98b47c -- reports/
（空，0 行）

$ git ls-tree -r --name-only f98b47c | grep '^reports/'
NO_REPORTS

$ git diff --shortstat 3673af1 f98b47c
 9 files changed, 350 insertions(+), 26 deletions(-)
$ git rev-list --count 3673af1..f98b47c
12

$ git merge-base --is-ancestor de62226 f98b47c && echo YES   # YES
$ git merge-base --is-ancestor 4e6c431 f98b47c && echo YES   # YES（未 force）
```

`4e6c431 → f98b47c` 只删除 `reports/n2-docs-readings-report-20261225.md`（`1 file changed, 99 deletions(-)`），与上一轮指出的漂移一一对应；`7cdfc49 → f98b47c` 的 docs 内容零变化（`git diff 7cdfc49 f98b47c --stat` 为空）。

### 2. gates run `51697766945`（PR 事件）

```text
id: 51697766945
name: gates
event: pull_request
status: completed
conclusion: success
head_sha: f98b47cdb9ff9c89ef4c02a6e497fda469284f86
head_branch: change/n2-plus-shell-encoding
run_number: 1083
run_attempt: 2
created_at: 2026-12-25T00:56:41Z
updated_at: 2026-12-25T01:39:25Z
actor: vincento666
triggering_actor: vincento666
```

`gh pr checks 206`（退出码 0）：

```text
auto-pr	pass	9s	.../runs/51697761901/job/159811517229
gates (macos-latest)	pass	17m22s	.../runs/51697766945/job/159822941121
gates (ubuntu-latest)	pass	15m48s	.../runs/51697766945/job/159822938866
gates (windows-latest)	pass	25m40s	.../runs/51697766945/job/159822940391
key-check	pass	2s	.../runs/51697761955/job/159811517551
real-endpoint	pass	16s	.../runs/51697761955/job/159811574918
gates	skipping	0	.../runs/51697767631/job/159811537864   # draft #207 的同 sha 触发，非 #206 门禁
```

三端 job 原始日志（attempt 2 / 最终结论）：

```text
# ubuntu 159822938866（attempt 2）
1774 passed, 12 skipped in 891.86s (0:14:51)
TOTAL                                            9507    497  94.77%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 413ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# windows 159822940391（与 attempt 1 的 159811641304 日志内容一致）
1740 passed, 46 skipped in 1431.30s (0:23:51)
TOTAL                                            9507    537  94.35%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 722ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# macos 159822941121（与 attempt 1 的 159811641342 日志内容一致）
1773 passed, 13 skipped in 977.96s (0:16:17)
TOTAL                                            9507    493  94.81%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 764ms
Test Files  84 passed (84)
     Tests  689 passed (689)
```

三端 job 的非绿步骤仅为条件性 `skipped`（`装 bubblewrap` 非 Linux、`pytest 失败名单` 仅失败时），无其他失败/跳过。

> 说明：run attempt 2 的 jobs API 中 windows/macOS 的 job ID 为 `159822940391` / `159822941121`（`gh pr checks 206` 链接到这两个），而用户判据与 PR 正文引用的是 attempt 1 的 `159811641304` / `159811641342`；两组 job 的起止时间与日志内容逐字节一致（同一 run、同一 head、success），仅 rerun 后 GitHub 侧 ID 呈现不同。读数均与判据一致。

### 3. ubuntu attempt 1 失败与 rerun（已知风险）

```text
# attempt 1（run 51697766945 / job 159811641038，conclusion=failure）
FAILED tests/test_cli_serve.py::test_sigint_in_a_serve_subprocess_exits_with_five
  - subprocess.TimeoutExpired: Command '[... 'mini_harness.cli.main', 'serve', '--http', '-p', '任务', '--port', '32939', ...]' timed out after 30 seconds
1 failed, 1773 passed, 12 skipped in 1021.46s (0:17:01)

# attempt 2（job 159822938866，conclusion=success）
1774 passed, 12 skipped in 891.86s (0:14:51)
```

按判据记为**已知 spawn 窗口竞态**，rerun 后绿，不算 #206 失败；在评论与报告中留档为已知风险（建议另立缺陷单跟踪）。

### 4. PR 正文、相关 PR 状态

PR #206 API（`pr-206-final.json`）：

```text
state: open
draft: False
merged: False
merged_at: None
closed_at: None
additions: 350
deletions: 26
changed_files: 9
commits: 12
updated_at: 2026-12-25T01:40:38Z
head: f98b47cdb9ff9c89ef4c02a6e497fda469284f86
base: exp/agent-team-0.1.5 3673af1f79738496ad9cb136417ddc13b9517334
```

正文已更新：`head = f98b47c`、`revert` 撤掉 `reports/n2-docs-readings-report-20261225.md`（未 force）、`3673af1..f98b47c` = `9 文件 / +350 / −26 = 376 行`、12 个提交、run `51697766945` 三端 job 与读数表、attempt 1 的 `TimeoutExpired` flake 与 rerun 说明；正文不含 `475`（已撤销的 475 行状态不再出现）。

相关 PR：

```text
PR #203: state open, draft False, merged_at None, updated_at 2026-12-24T21:11:25Z, head 60e2b4222dab1e819ee401ceb855a09e48da87d5
PR #204: state open, draft True,  merged_at None, updated_at 2026-12-24T22:03:02Z, head 39422542856b5e2a422b7b5ed90f940628a90527
PR #206: state open, merged False, merged_at None, head f98b47cdb9ff9c89ef4c02a6e497fda469284f86
```

---

## 三、非阻塞观察

1. **docs §7 的抖动记录范围**：PR 正文 §5.1 写「POSIX 端总缺号在 493 / 495 / 497 之间抖动（94.77–94.81%），…已写进 n2-windows-coverage.md §7」；docs §7 实际只记录了 ubuntu 的 495 ↔ 497（94.79% / 94.77%），未写入本次 macOS 的 493（94.81%）。文档结论仍锚定 run `51675637020` 的 `9507/495/94.79%`，且已声明「判据钉 ≥94.40 与地板 94，不是某一次绝对值」，不构成第二套当前结论；PR 正文已如实给出本次 run 三端读数，不影响本次判据，记录备查。
2. **job ID 呈现**：如 §2 说明，attempt 1 的 windows/macOS job ID 与 attempt 2 API 列出的 ID 不同但日志/时间一致，PR 正文链接指向 attempt 1 的两个 job；两者都属 run `51697766945` 且 success。
3. **同支 `#207`**：auto-pr 自动创建的 draft（base `main`，head `f98b47c`）仍存在，未动；PR #206 的 `gates` 三端 required checks 取 run `51697766945` 的成功 job，draft `#207` 的 `gates` 为 `skipping`，不构成冲突。
4. **已知风险**：ubuntu `test_sigint_in_a_serve_subprocess_exits_with_five` 在 attempt 1 命中一次 `subprocess.TimeoutExpired`（30s），rerun 后绿；按判据作为已知 spawn 窗口竞态记录，建议后续独立缺陷单跟踪。

---

## 四、证据文件（新增）

`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/`：

- `docs-increment-de62226-to-f98b47c.diff`：最终净增量 diff（3 个 docs 文件）
- `revert-4e6c431-to-f98b47c.diff`：撤销 `reports/**` 的提交 diff
- `pr206-final.json`：PR #206 最终元数据与正文
- `final-job-159822938866.log`：attempt 2 ubuntu 成功日志
- `api-job-159811641038.log`：attempt 1 ubuntu 失败日志
- `api-job-159822940391.log`、`api-job-159822941121.log`：windows / macOS 日志
