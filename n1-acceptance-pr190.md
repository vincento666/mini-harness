# N1 独立验收报告 · PR #190（change/ctrl-c-after-session-end）

- 验收人：测试工程师（独立新会话，只读；不 merge / 不 push / 不改代码）
- 时间：2026-12-25（Asia/Shanghai）
- 仓库：vincento666/mini-harness
- 对象：PR #190（draft，base `exp/agent-team-0.1.5` @ `3da2602f`，head `aa4db3eba6e72c814519a7d49f651818b98802fb`，分支 `change/ctrl-c-after-session-end`）
- URL：https://github.com/vincento666/mini-harness/pull/190

## 结论

**PASS —— 可合入 exp**（N1 七项验收判据全部满足）。

非阻塞观察 3 条（见文末「观察与备注」）：覆盖率 92.47% 红属 N2；run 51620133486 的 macos job 无 runner 被取消（不属 N1 判据，ubuntu/windows 证据充分）；PR 正文仍为占位，合入前需按流程 §十二补齐。

---

## 判据逐项核对

### 1. diff 仅白名单文件，量级约 +103/−15 —— 满足

命令：

```bash
git fetch origin 'refs/heads/change/ctrl-c-after-session-end:refs/remotes/origin/change/ctrl-c-after-session-end' \
  'refs/heads/exp/agent-team-0.1.5:refs/remotes/origin/exp/agent-team-0.1.5' --no-tags
git diff --stat 3da2602fdc590c47cb65e98384e5244563b1fbaa aa4db3eba6e72c814519a7d49f651818b98802fb
```

原文：

```
 src/mini_harness/cli/main.py | 31 ++++++++++++++--
 tests/test_cli_chat.py       | 87 ++++++++++++++++++++++++++++++++++++++------
 2 files changed, 103 insertions(+), 15 deletions(-)
```

PR API 复核（`gh api repos/vincento666/mini-harness/pulls/190`）：

```
base exp/agent-team-0.1.5 3da2602f head change/ctrl-c-after-session-end aa4db3eb mergeable True mergeable_state clean
changed_files 2 additions 103 deletions 15 commits 4
```

- 仅 2 个文件：`src/mini_harness/cli/main.py`（+27/−4）、`tests/test_cli_chat.py`（+76/−11），全部落在白名单内；未触碰 `tests/cli_blackbox.py`、`docs/CURRENT.md` 及其他路径。
- 合计 +103/−15，与判据量级一致。

### 2. 断言未放宽 —— 满足

命令：

```bash
git diff -U0 3da2602f aa4db3eb -- tests/test_cli_chat.py | grep -E '^[+-]\s*assert'
# 输出：No matches found
```

head 上目标用例的断言段（`git show aa4db3eb:tests/test_cli_chat.py`，与 base 逐字一致）：

```python
assert returncode == 0, f"会话收尾里没人接取消：{chat_stderr}"
assert "Traceback" not in chat_stderr, f"会话收尾里没人接取消：{chat_stderr}"
assert "不该出现" not in chat_stdout
records = _records(tmp_path)
types = [str(record["type"]) for record in records]
assert types[-1] == "session/end"
assert types.count("session/end") == 1, "连着送几次 Ctrl-C 也不能写出第二条 `session/end`"
assert types.count("session/start") == 1
assert records[-1]["payload"]["stop_reason"] == "MODEL_COMPLETED"
```

- 仍判 `exit code == 0`、`session/end` 恰一条、无 `Traceback`，并保留 `session/start` 恰一条与 `stop_reason == MODEL_COMPLETED`。
- 新增的 `wait_for` 只在两段同步超时时带出诊断信息（rc/日志大小/stdout/stderr）后 `pytest.fail`，不吞失败。
- 注入方式：`sitecustomize.py` 里 `_SlowTeardown.__del__` 写 `teardown.mark` 后睡 1.0s；测试先 `wait_for(_has_session_end)` 再 `wait_for(teardown_mark.exists)`，然后**只送一次** `_send_ctrl_c`（落盘前在提示符上送一次，落盘后/收尾中送一次）。

### 3. windows gates 连续两次 run 的 pytest 步 success（1740 passed, 46 skipped）、目标用例 PASS、0 failed —— 满足

| run | job | pytest 步 | 结论 |
|---|---|---|---|
| 51616777309 | 159542366498 | success | `1740 passed, 46 skipped in 865.40s (0:14:25)` |
| 51620133486 | 159553700565 | success | `1740 passed, 46 skipped in 1414.08s (0:23:34)` |

日志原文（run 51616777309 / job 159542366498）：

```
2026-12-24T15:54:25.7378956Z 1740 passed, 46 skipped in 865.40s (0:14:25)
```

日志原文（run 51620133486 / job 159553700565）：

```
2026-12-24T16:24:16.1529303Z 1740 passed, 46 skipped in 1414.08s (0:23:34)
```

- 两次 pytest 步均 `success`、0 failed、0 error（`-q --tb=no -rf` 的失败摘要行为空，见日志中 `pytest 失败名单（annotation）` 步 skipped）。
- 「目标用例 PASS」的判定依据（标注：计数为 measured，归属为算术推断）：两次绿跑均 `1740 passed / 46 skipped`（合计 1786）；同一用例在变异跑（`main.py` 退回 base，测试文件不变）为 `1 failed, 1739 passed, 46 skipped` 且失败者正是 `test_ctrl_c_at_the_prompt_ends_the_session_without_traceback`。绿跑若该用例被 skip，计数应为 1739 passed / 47 skipped，故该用例在两次绿跑中均已执行并通过。该用例为 `@pytest.mark.skipif(sys.platform != "win32")`，在 windows 上不会 skip。
- 覆盖率步（属 N2，不计 N1 失败，列明如下）：

run 51616777309 / job 159542366498：

```
2026-12-24T15:54:28.1938896Z TOTAL                                            9582    722  92.47%
2026-12-24T15:54:28.2765954Z ##[error]Process completed with exit code 1.
```

run 51620133486 / job 159553700565：

```
2026-12-24T16:24:20.1473702Z TOTAL                                            9582    722  92.47%
2026-12-24T16:24:20.2685821Z ##[error]Process completed with exit code 1.
```

两次 windows 均因 `coverage report --fail-under=94` 未过（92.47% < 94%）而在第 12 步失败，后续 mypy/ruff/壳检查步因此 skipped；这是 N2 的覆盖率欠账，不是 N1 判据失败。

### 4. ubuntu 同 run 全绿 —— 满足

| run | job | 结论 | pytest | 覆盖率 TOTAL | 其余步骤 |
|---|---|---|---|---|---|
| 51616777309 | 159542366930 | success | `1774 passed, 12 skipped in 950.52s` | `94.71%` | mypy/ruff/tsc/vitest 全 success（vitest 688 passed / 84 files） |
| 51620133486 | 159553700542 | success | `1774 passed, 12 skipped in 952.38s` | `94.71%` | 同上，全 success |

日志原文（两次同值）：

```
2026-12-24T15:55:55.5322368Z 1774 passed, 12 skipped in 950.52s (0:15:50)
2026-12-24T15:55:58.4472429Z coverage TOTAL                                            9582    507  94.71%  on ubuntu-latest
2026-12-24T15:56:34.1632608Z       Tests  688 passed (688)
```

（run 51620133486 ubuntu job 159553700542 对应行：`16:16:23` 1774 passed, 12 skipped；`16:16:26` TOTAL 94.71%；`16:17:03` 688 passed。）

### 5. 变异证据：`dd368f8` / run `51616790917` / job `159542414064`，目标用例 FAILED `assert 4294967295 == 0` —— 满足

变异提交：`dd368f86e4801e8a747267cff13cc525d5846408`（分支 `change/ctrl-c-after-session-end-mutation-v2`，parent `aa4db3eb`）：

```bash
git diff --stat aa4db3eb dd368f8
#  src/mini_harness/cli/main.py | 31 ++++---------------------------
#  1 file changed, 4 insertions(+), 27 deletions(-)
git diff --stat 3da2602f dd368f8 -- src tests
#  tests/test_cli_chat.py | 87 +++...（即 main.py 与 base 一致：整个收尾静音修复被撤掉，测试保持 aa4db3e 版）
```

run 51616790917（sha `dd368f86`，branch `change/ctrl-c-after-session-end-mutation-v2`），job 159542414064（windows-latest）pytest 步 failure：

```
2026-12-24T16:03:35.7535235Z =========================== short test summary info ===========================
2026-12-24T16:03:35.7537203Z FAILED tests/test_cli_chat.py::test_ctrl_c_at_the_prompt_ends_the_session_without_traceback - AssertionError: 会话收尾里没人接取消：会话 cf46eed432244beeb0cdfcb1acda6ebd
  ...
  assert 4294967295 == 0
2026-12-24T16:03:35.7538676Z 1 failed, 1739 passed, 46 skipped in 1398.50s (0:23:18)
```

- 变异只改 `src/mini_harness/cli/main.py`（撤掉 `_mute_console_cancel()` 及其调用与相关注释），测试文件与 head 相同；目标用例变红，判据抓得住该缺陷。

### 6. 第三样本 attempt 3 job `159535016973` FAILED 同断言（3/3） —— 满足

run `51539277818`（PR #187 分支 `change/tiering-p4-wire-model` @ `43b99963`）三次 attempt 的 windows job：

| attempt | job | 结论 | 关键日志 |
|---|---|---|---|
| 1 | 159283992391 | failure | `FAILED ...test_ctrl_c_at_the_prompt_ends_the_session_without_traceback ... assert 4294967295 == 0`；`1 failed, 1744 passed, 46 skipped` |
| 2 | 159298011588 | failure | 同断言；`1 failed, 1744 passed, 46 skipped` |
| 3 | 159535016973 | failure | 同断言；`1 failed, 1744 passed, 46 skipped` |

attempt 3 原文：

```
2026-12-24T15:44:31.7162278Z FAILED tests/test_cli_chat.py::test_ctrl_c_at_the_prompt_ends_the_session_without_traceback - AssertionError: 会话收尾里没人接取消：会话 ca8a3822a70e459785ea0687a7fbea5a
  ...
  assert 4294967295 == 0
2026-12-24T15:44:31.7165419Z 1 failed, 1744 passed, 46 skipped in 1036.26s (0:17:16)
```

`gh api repos/vincento666/mini-harness/actions/jobs/159535016973`：`run_attempt 3`，`head_sha 43b99963`，`head_branch change/tiering-p4-wire-model`。3/3 成立。

### 7. 分支无 force、未改写已推送历史、未改 #187/PR #187、未合并 —— 满足

- **无 force / 未改写历史**：`gh api repos/vincento666/mini-harness/issues/190/timeline?per_page=100` 事件序列只有 `committed`（b9a8c8ae、7b8e753b、f7556199、aa4db3eb）与 `cross-referenced`，**无任何 `head_ref_force_pushed`**；本地 `git log --format='%H %P'` 为线性链：`aa4db3eb → f7556199 → 7b8e753b → b9a8c8ae → 3da2602f`，首提交 parent 即 base 头 `3da2602f`；四个提交仍全部在远端分支上（`gh api .../commits?sha=change/ctrl-c-after-session-end` 可见）。
- **未改 #187 / PR #187**：`gh pr view 187` head `change/tiering-p4-wire-model @ 43b99963`，`updatedAt 2026-12-24T07:48:26Z`（早于 #190 首个提交 09:46:20Z）；`git ls-remote` 该分支仍为 `43b99963`；#190 的 2 个改动文件与 #187 无关。
- **未合并**：`gh api .../pulls/190`：`state open, draft True, merged False, merged_at None`；base 分支 `exp/agent-team-0.1.5` 仍为 `3da2602f`（`git merge-base` 等于 base 头，分支未偏离）。
- 本次验收只读：未 merge、未 push、未改代码；仅在 PR #190 留验收结论评论，并在工作区新增本报告文件。

---

## 观察与备注（非阻塞）

1. **覆盖率红属 N2**：两次 windows 均 `TOTAL 9582 722 92.47%`，未达 `--fail-under=94`；ubuntu 为 94.71% 通过。按任务口径不计 N1 失败，需在 N2 记账补齐（不建议用凑测试抬地板）。
2. **run 51620133486 的 macos job `159553700127` 为 cancelled**：job API 显示 `runner_name` 空、`steps 0`，16:00:08 开始排队、16:15:09 取消，即从未拿到 runner 执行；该 run 的 ubuntu 全绿、windows pytest 步 success（判据 3、4 均满足）。第一次 run 51616777309 的 macos job `159542367051` 为 success。若要求「三端同 run 全绿」作为发布门禁证据，建议在合入前补一次三端齐全的 gates run（或说明 macos 取消原因）。
3. **PR #190 正文仍是占位**：`gh pr view 190 --json body` 为 `"占位：验证跑完再补正文"`。团队流程 §十二要求 PR 正文含目标/非目标、change 列表、可执行证据、风险与回滚、不合并原因；建议合入前补齐（不影响 N1 七项判据结论）。
4. **验收方法说明**：本机为 linux，win32 专属用例无法本地复跑；N1 的 windows 证据全部来自 CI 日志（measured）。「目标用例 PASS」由两次绿跑与变异跑的通过/跳过计数一致性算术推出（inferred），已在判据 3 中写明推导。

## 复现命令清单

```bash
gh pr view 190 --json number,title,state,isDraft,baseRefName,headRefName,headRefOid,commits,files,body
gh api repos/vincento666/mini-harness/pulls/190
gh api "repos/vincento666/mini-harness/issues/190/timeline?per_page=100"
git fetch origin 'refs/heads/change/ctrl-c-after-session-end:refs/remotes/origin/change/ctrl-c-after-session-end' \
  'refs/heads/exp/agent-team-0.1.5:refs/remotes/origin/exp/agent-team-0.1.5' --no-tags
git diff --stat 3da2602f aa4db3eb
git diff -U0 3da2602f aa4db3eb -- tests/test_cli_chat.py | grep -E '^[+-]\s*assert'
git fetch origin dd368f86e4801e8a747267cff13cc525d5846408 --no-tags
git diff --stat aa4db3eb dd368f8 ; git diff --stat 3da2602f dd368f8 -- src tests
gh run view 51616777309 --repo vincento666/mini-harness --json jobs
gh run view 51620133486 --repo vincento666/mini-harness --json jobs
gh run view 51616790917 --repo vincento666/mini-harness --json jobs
gh api repos/vincento666/mini-harness/actions/jobs/159542366498/logs
gh api repos/vincento666/mini-harness/actions/jobs/159553700565/logs
gh api repos/vincento666/mini-harness/actions/jobs/159542366930/logs
gh api repos/vincento666/mini-harness/actions/jobs/159553700542/logs
gh api repos/vincento666/mini-harness/actions/jobs/159542414064/logs
gh api repos/vincento666/mini-harness/actions/jobs/159535016973/logs
gh api repos/vincento666/mini-harness/actions/jobs/159283992391/logs
gh api repos/vincento666/mini-harness/actions/jobs/159298011588/logs
```
