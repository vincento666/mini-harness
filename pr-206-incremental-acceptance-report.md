# PR #206 增量验收报告（de62226 → 7cdfc49，docs-only）

- 结论：**ISSUES**（`de62226 → 7cdfc49` 的 docs-only 增量本身 **PASS**；但验收时 PR #206 当前 head 已再次快进到 `4e6c431`，引入非 `docs/**` 文件并超出 PR 体积硬约束，且新 head 门禁未完成、PR 正文未同步）
- 验收角色：测试工程师（独立新会话，只读；未 merge / 未 push / 未改代码）
- 仓库：`vincento666/mini-harness`；对象：PR #206（base `exp/agent-team-0.1.5@3673af1`）
- 验收时间：2026-12-25 08:53–08:55（Asia/Shanghai）
- 证据目录：`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/`（新增 `new-job-*.log`、`docs-increment-de62226-to-7cdfc49.diff`、`drift-7cdfc49-to-4e6c431.diff`）

---

## 一、结论摘要

| 验收项 | 结果 | 说明 |
|---|---|---|
| `de62226 → 7cdfc49` 只改 `docs/**` | **PASS** | 3 文件 / `+66 −55`；3 个提交 `1677e15`、`bb61334`、`7cdfc49` 均为快进 |
| N2 当前读数统一为 `9507/537/94.35%`、ubuntu/macOS `9507/495/94.79%`；旧 run 只作历史且标明被 `51675637020` 取代；无第二套当前结论 | **PASS** | 三个文档逐处核对通过 |
| 新 gates run `51694337234` 为 PR 事件而非 dispatch，三端 success 且读数吻合 | **PASS** | `event=pull_request`、`head_sha=7cdfc49`；3 job 读数与判据逐项一致；mypy 三端 Success |
| PR 正文已更新 | **部分 PASS（对 `7cdfc49` 已更新；对当前 head `4e6c431` 已过期）** | 正文写 `head=7cdfc49`、9 文件 / 376 行；实际 head 已是 `4e6c431`、10 文件 / 475 行 |
| `#203` / `#204` 未动 | **PASS** | 均 OPEN、head 仍为 `60e2b42` / `3942254`，`updated_at` 未变，无 close / force-push |
| `#206` 仍未合并 | **PASS** | `state=open`、`merged=False`、`merged_at=None` |
| **当前 PR head 仍满足 docs-only / 体积约束 / 门禁全绿** | **ISSUES（阻塞）** | head 已漂移到 `4e6c431`：新增 `reports/n2-docs-readings-report-20261225.md`（+99，非 `docs/**`）；累计 10 文件 / `+449 −26` = **475 行 > 400**；新 gates run `51697223723` 验收时仍在跑（三端 pending）；正文未更新 |

---

## 二、阻塞问题（ISSUES）

### I1. PR #206 head 再次漂移到 `4e6c431`，增量不再是 docs-only

命令：

```bash
git fetch origin refs/pull/206/head:refs/remotes/origin/pr-206-head3
git log --oneline de62226..4e6c431
git log -1 --format='%H%nparents=%P%nauthor=%an%ndate=%cI%nsubject=%s' 4e6c431
git diff --stat 7cdfc49 4e6c431
```

原文：

```text
4e6c431 feat: update workspace
7cdfc49 docs(coverage): 记录 POSIX 端覆盖率在 run 之间的 2 行抖动
bb61334 docs(coverage): 统一 ADR-0078 与交付报告的 host 派生 guard 行号/行数
1677e15 docs(coverage): N2 读数统一到 PR 事件 run 51675637020

4e6c431a9a027d466a35fa8ce7aa5ae82b2de101
parents=7cdfc49bef158dbe6dabc74c46ccfc6b7fc9f6e4
author=traeagent <traeagent@users.noreply.github.com>
date=2026-12-25T08:52:16+08:00
subject=feat: update workspace

 reports/n2-docs-readings-report-20261225.md | 99 +++++++++++++++++++++++++++++
 1 file changed, 99 insertions(+)
```

- 当前 PR API：`head=4e6c431a9a027d466a35fa8ce7aa5ae82b2de101`（`updated_at=2026-12-25T00:52:19Z`）。
- `4e6c431` 父提交为 `7cdfc49`（快进，无 force），但新增文件在 `reports/` 而非 `docs/**`；`git diff --name-only de62226 4e6c431 | grep -v '^docs/'` 输出 `reports/n2-docs-readings-report-20261225.md`。
- `de62226 → 4e6c431` 累计 4 文件 / `+165 −55`，**不是 docs-only**。
- 附带 `#207`（auto-pr 自动开的 draft，base `main`，head 同步为 `4e6c431`）仍在，未动。

### I2. PR 累计改动 475 行，超出 ≤400 行硬约束

```text
# 3673af1..7cdfc49（增量验收目标）
 9 files changed, 350 insertions(+), 26 deletions(-)   # 376 行 ✓

# 3673af1..4e6c431（当前实际 head）
 10 files changed, 449 insertions(+), 26 deletions(-)  # 475 行 ✗（> 400）
```

PR API 同步显示 `changed_files=10`、`additions=449`、`deletions=26`、`commits=11`。

### I3. 当前 head `4e6c431` 的 gates 尚未完成

验收时（`2026-12-25T00:54:35Z`）：

```text
run 51697223723: event=pull_request, status=queued, conclusion=None, head=4e6c431
  159809752624 gates (ubuntu-latest) in_progress
  159809752866 gates (windows-latest) in_progress
  159809752928 gates (macos-latest)  queued

gh pr checks 206:
gates (ubuntu-latest)  pending  .../runs/51697223723/job/159809752624
gates (windows-latest) pending  .../runs/51697223723/job/159809752866
gates (macos-latest)   pending  .../runs/51697223723/job/159809752928
（gh pr checks 退出码 8）
```

`7cdfc49` 的 run `51694337234` 三端全绿只覆盖到 `7cdfc49`，**不能替代** `4e6c431` 的门禁结论。

### I4. PR 正文与当前 head 不一致

当前正文仍写：

- `change/n2-plus-shell-encoding = 7cdfc49`（实际 `4e6c431`）；
- `git diff --numstat 3673af1 7cdfc49：9 文件 / +350 / −26 = 376 行`、`10 个提交`（实际 10 文件 / 475 行 / 11 个提交）；
- 全文不含 `4e6c431`、`reports/`、`475`、`51697223723`。

### 建议处置（不代执行）

- 由负责人裁决 `4e6c431` 的去留：撤掉/回退该 `reports/**` 提交（需保持不 force 的前提下处理，例如 revert 提交；或由人决定是否允许 force 回退到 `7cdfc49`），或将其移出 PR 并改走共享盘/交付通道；
- 无论去留，都需：同步 PR 正文的 head/文件数/行数/门禁 run；等当前 head 的三端 gates 全绿后再验收。

---

## 三、`de62226 → 7cdfc49` 增量逐项证据（PASS）

### 3.1 diff 只改 `docs/**`

命令与原文：

```text
$ git diff --numstat de62226 7cdfc49
4	4	docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md
15	15	docs/verification/n2-windows-coverage-report.md
47	36	docs/verification/n2-windows-coverage.md

$ git diff --shortstat de62226 7cdfc49
 3 files changed, 66 insertions(+), 55 deletions(-)

$ git diff --name-only de62226 7cdfc49 | grep -v '^docs/'
NONE
```

- 3 个提交：`1677e15` → `bb61334` → `7cdfc49`，父链连续；`git merge-base --is-ancestor de62226 7cdfc49` 为真（快进、无 force）。
- `src/**`、`tests/**`、`shell/**`、`pyproject.toml`、`.github/**` 在 `de62226 → 7cdfc49` 零 diff。

### 3.2 N2 当前读数统一、旧 run 仅作历史

`docs/adr/0078-…md`（`7cdfc49`）：

```text
两半合起来的实测落点是 windows `9507 语句 / 537 未覆盖 = 94.35%`、ubuntu 与 macOS `9507 / 495 = 94.79%`
（run 51675637020，PR 事件，三端 success）…
早先按旧 base 预估的 `9502 / 534 = 94.38%`（run 51642452148）已被这次实测取代，不再作为结论。
```

`docs/verification/n2-windows-coverage-report.md`（`7cdfc49`）：

```text
| windows `coverage report --fail-under=94` 退出码 0 | **PASS**，`TOTAL 9507 537 94.35%`（base `exp/agent-team-0.1.5@3673af1` 基线 `9587 725 92.44%`） | run 51675637020 / job 159738403864 |
| ubuntu ≥ 94.40% | **PASS**，`9507 495 94.79%`（base 基线 `9587 538 94.39%`） | 同 run / job 159738403460 |
| macOS 有实测读数 | **PASS**，`9507 495 94.79%`（旧 run 里那一格是 `cancelled`） | 同 run / job 159738403800 |
```

`docs/verification/n2-windows-coverage.md`（`7cdfc49`）：

```text
第 5 行：**当前结论的 run**：[51675637020]（PR 事件，头 `de62226`）。下文的「结论」一律以它为准；早先的 `51642452148` 只作历史，见 §7。
§2 标题：## 2. 基线（measured，旧 base `exp/agent-team-0.1.5@1140016`，历史）
§2 引言：> 本节是 N2 开工时的基线，**不是当前结论**；当前读数见 §5 与 §7。
§5：(9507 − 537) / 9507 = 94.35%（windows，地板 94，余量 0.35pp）；ubuntu 与 macOS 都是 (9507 − 495) / 9507 = 94.79%（≥ 94.40）。
§7：**当前结论**：PR 事件 run 51675637020（`event=pull_request`，head `de62226`，结论 **success**）。
§7：### 历史（已被 `51675637020` 取代，不作结论）
§7：早先的 `workflow_dispatch` run 51642452148 … windows 9502 534 94.38%、ubuntu 9502 497 94.77%、macOS job cancelled、windows mypy 红在 9 条既有错误 … **这套旧数字只作演进记录，不得当作当前结论引用。**
§7（新增）：POSIX 端 495 ↔ 497 抖动，差额只在 `cli/host.py:1278-1279`；判据钉的是「≥ 94.40%」与地板 94，不是某一次的绝对值。
```

核对结论：

- 当前读数三处一致：windows `9507 / 537 / 94.35%`，ubuntu 与 macOS `9507 / 495 / 94.79%`；
- 旧数字 `9502 / 534 / 94.38%`、`9502 / 497 / 94.77%`、macOS `cancelled`、windows mypy 9 条只在「基线/历史」语境出现，且明确写「已被 `51675637020` 取代，不再作为结论」；
- `51683274473` 的 ubuntu `497 / 94.77%` 仅作为同树 ±2 行抖动的实测记录，并说明判据钉区间不钉绝对值，未形成第二套当前结论；
- 未发现残留的旧数字被当作当前结论引用。

### 3.3 新 gates run `51694337234`（PR 事件，非 dispatch）

命令与原文：

```text
id: 51694337234
name: gates
event: pull_request
status: completed
conclusion: success
head_sha: 7cdfc49bef158dbe6dabc74c46ccfc6b7fc9f6e4
head_branch: change/n2-plus-shell-encoding
created_at: 2026-12-25T00:30:22Z
updated_at: 2026-12-25T00:50:27Z
run_number: 1079
actor: vincento666
triggering_actor: vincento666

JOB 159800224091 gates (windows-latest) completed success
JOB 159800224400 gates (ubuntu-latest) completed success
JOB 159800224500 gates (macos-latest) completed success
```

三端 job 日志原文（`pr-206-evidence/new-job-*.log`）：

```text
# ubuntu 159800224400
1774 passed, 12 skipped in 1128.55s (0:18:48)
TOTAL                                            9507    495  94.79%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 557ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# windows 159800224091
1740 passed, 46 skipped in 929.31s (0:15:29)
TOTAL                                            9507    537  94.35%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 492ms
Test Files  84 passed (84)
     Tests  689 passed (689)

# macos 159800224500
1773 passed, 13 skipped in 1019.84s (0:16:59)
TOTAL                                            9507    495  94.79%
Success: no issues found in 62 source files
All checks passed!
177 files already formatted
✓ tests/core/kernel-diff.test.ts (2 tests) 710ms
Test Files  84 passed (84)
     Tests  689 passed (689)
```

- 三端无 `FAILED` / `ERROR` / `SIGINT` / `KeyboardInterrupt` / `Coverage failure`；非绿步骤仅条件性 `skipped`（`装 bubblewrap` 非 Linux、`pytest 失败名单` 仅失败时）。
- 同 sha 另有 run `51694336620`（`event=pull_request`、conclusion `skipped`、check `gates` skipped），为 draft `#207` 触发；`#206` 的三端 required gates 取 `51694337234`。
- 该 run 不是 `workflow_dispatch`（`event=pull_request`）。

### 3.4 PR 正文（针对 `7cdfc49` 已更新）

正文已含：

- `head = 7cdfc49`、三个 docs 提交 `1677e15 / bb61334 / 7cdfc49`、`de62226 → 7cdfc49` 只动 3 个 docs 文件 `+66 / −55`；
- 新增 `### 5.1 docs 提交后的复跑（当前 head 7cdfc49）`，列出 run `51694337234` 三端 job id、pytest、覆盖率、mypy，以及中间 head `bb61334` 的 run `51683274473`（macOS cancelled + 一次 `test_cli_host_approval_timeout.py` 红）；
- `git diff --numstat 3673af1 7cdfc49` = 9 文件 / `+350 −26` = 376 行、10 个提交；§8 状态写门禁全绿等用户 09:00 决定。

（对当前 head `4e6c431` 已过期，见 I4。）

### 3.5 `#203` / `#204` 未动、`#206` 未合并

```text
PR #203: state open, draft False, merged_at None, updated_at 2026-12-24T21:11:25Z, head 60e2b422…, base 3673af1…
PR #204: state open, draft True,  merged_at None, updated_at 2026-12-24T22:03:02Z, head 39422542…, base 3673af1…
PR #206: state open, draft False, merged False, merged_at None, head 4e6c431a…, base 3673af1…
```

- `#203` timeline 仅新增 `cross-referenced`（引用），无 `closed` / `head_ref_force_pushed`；`#204` 同理；两者 `updated_at` 与首次验收时一致。
- `#206` `merged_at=None`（未合并）。

---

## 四、证据文件

`/workspace/mini-harness-dcxzuwfl/pr-206-evidence/` 新增：

- `new-job-ubuntu.log`、`new-job-windows.log`、`new-job-macos.log`：run `51694337234` 三端 job 原始日志
- `docs-increment-de62226-to-7cdfc49.diff`：增量完整 diff
- `drift-7cdfc49-to-4e6c431.diff`：head 漂移提交完整 diff（新增 `reports/n2-docs-readings-report-20261225.md`）
