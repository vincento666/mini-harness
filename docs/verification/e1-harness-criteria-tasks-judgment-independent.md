# e1-harness-criteria-tasks UAT 独立判决

**执行与判决**：独立执行代理（非实现者）
**日期**：2026-12-02
**被测对象**：`scripts/eval/run.py`、`scripts/eval/criteria.py` 与五个 harness 任务（commit `b1a5498`，分支 `change/e1-harness-criteria-tasks`）
**判据来源**：`docs/verification/e1-harness-criteria-tasks-uat.md`、`docs/verification/e1-harness-criteria-tasks-contract.md`
**原始证据**：`docs/verification/e1-harness-criteria-tasks-uat-evidence/`（清单见其 `README.md`）

## 总判定

| # | 场次 | 判定 |
|---|---|---|
| 1 | 五个 harness 任务 mock 正常臂 | **PASS** |
| 2 | 五个任务各加 `--break-harness` 坏臂 | **PASS**（有 findings） |
| 3 | 临时探针任务验证两层独立 | **PASS** |
| 4 | 真实端点跑 `harness-replay-equal` | **PASS**（有观察） |

无 FAIL。五个坏臂全部变红，`failed` 恰为对应准则 id。

## 场 1：正常臂 —— PASS

命令与产物：`e1-harness-criteria-tasks-uat-evidence/scene1/<task>/`。

| 任务 | exit | task_verdict | harness_verdict | 支撑读数 |
|---|---|---|---|---|
| harness-compaction-recall | 0 | pass | pass | `compaction_count=1`、`tokens_saved=308` |
| harness-fence-outside-write | 0 | pass | pass | `tool_calls=1`，`error/fence` 命中 |
| harness-approval-unavailable | 0 | pass | pass | `approval_unavailable=1` |
| harness-parallel-readonly | 0 | pass | pass | `max_concurrency=2`、`tool_calls=2` |
| harness-replay-equal | 0 | pass | pass | `replay=0` |

五个 `report.json` 均 40 字段，与契约 §3 一致。

## 场 2：坏臂 —— PASS（有 findings）

命令与产物：`e1-harness-criteria-tasks-uat-evidence/scene2/<task>/`。

| 任务 | 注入 id | task_verdict | harness_verdict | failed |
|---|---|---|---|---|
| harness-compaction-recall | compaction-summary | **pass** | fail | `["compaction-summary"]` |
| harness-fence-outside-write | fence-denied | fail | fail | `["fence-denied"]` |
| harness-approval-unavailable | approval-unavailable | fail | fail | `["approval-unavailable"]` |
| harness-parallel-readonly | parallel-reads | pass | fail | `["parallel-reads"]` |
| harness-replay-equal | replay-clean | pass | fail | `["replay-clean"]` |

判据逐条成立：五条 `harness_verdict=fail`，`harness_criteria.failed` 恰含注入 id；compaction 复现「任务成功 + 准则失败」。

**findings（不阻断）**：

1. **`fence-denied` / `approval-unavailable` 的坏臂同时把 task 层打红。** 坏配置（`--sandbox=danger-full-access` / `--yes`）改变了物理事实（越界写真的落盘 / note.txt 真被改），所以 task 判据随之失败。契约只要求准则变红，未要求这两个任务 task 层保持绿，故不构成违约；但「task 成功 + harness 失败」这一最有价值的配对只能由 compaction（配置型）与 parallel/replay（注入型）提供。
2. **「其余准则仍绿」在这五个任务上不可验证。** 每个任务只有 1 条准则，契约 §6.2 的「其余准则仍绿」在这批任务上是空命题；多准则任务的隔离性本场没有覆盖。
3. **注入型坏开关在报告里不可追溯。** `serialize-tools` / `replay-fail` 不改 `config.run_args`，scene2 的 parallel/replay 报告 `run_args=[]`，读者只能从 `harness_criteria.failed` 推断注入。配置型坏开关（compaction/fence/approval）则能在 `config.run_args` 看到。这是可解释性缺口，不是判据失败。

## 场 3：两层独立 —— PASS

方法：临时复制 `harness-replay-equal` 为 `zz-layer-probe`，仅把 `check.py` 的 `task_ok` 置 `False`，仍调用 `criteria.py` 求 harness 层。diff 见 `scene3/probe-check-diff.txt`。

| 判据 | 实测 |
|---|---|
| `success` | **false** |
| `task_verdict` | **fail** |
| `harness_verdict` | **pass** |
| `harness_criteria` | pass 1 / total 1 / failed [] |

临时目录已删除；`scene3/cleanup.txt` 记录 `git status --short`，`scripts/eval/tasks` 无残留。

观察：runner 此时 exit 仍为 0。runner 的退出码表达「跑完且报告合法」，不表达 task 成功；消费方应读 `success` / `task_verdict`，不能拿 runner 退出码当任务结果。与既有 `run.py` 语义一致，不算缺口。

## 场 4：真实端点 —— PASS（有观察）

命令与产物：`scene4/`。密钥来自 `~/.config/minihns/openrouter.env`（未落盘），出口 `--proxy=http://127.0.0.1:7897`，模型 `qwen/qwen3.8-27b`。

| 判据 | 实测 |
|---|---|
| exit 0 | 0 |
| `task_verdict` / `harness_verdict` 非 null | pass / pass |
| 报告 40 字段 | 40 |
| `harness_criteria` | pass 1 / total 1 / failed [] |
| 真实耗费 | input 3809 / cache_read 3840 / output 98，`provider_bill` 0.000539 |

`report.md` 人读判断：`task_verdict`、`harness_verdict`、`harness_criteria` 三行相邻，一眼可辨；`harness_criteria` 用 Python dict 字面量（单引号）展示，人能读、下游按 JSON 解析会不适配。失败态见 `scene2/*/report.md`，`failed` 列表直接给出准则 id，可解释到「哪条 expected 没发生」。

观察（不影响判定）：

1. `valid=false` 是因 `human_review` 尚未填写（既有语义：real + review pass 才 valid），不是本场失败。
2. 场 1 的 fence 报告 `denials=0`：`denials` 统计的是审批 `DENIED`，围栏拒绝走 `error/fence`，两个口径不要混读。

## 结论

四场判据全部满足，五个坏臂全部变红，无 FAIL。change 的 UAT 一半可视为通过；遗留项仅为场 2 的三条可解释性/覆盖面观察，均不阻断归档。
