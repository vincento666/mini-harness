# 验证契约：harness-feedback-loop

**日期**：2026-12-16。这是人审的那一页；通过后进入 propose 评审。

## 目标

让 agent 自报与用户反馈汇入一个可去重、可累计、可回指证据的台账；issue 自动分流只出 `component/*` / `route/*` 标签；评测按 mock 每日 + real 每周、10 USD/周硬闸跑，并把失败映射成组件候选。自动化只到候选，合并仍只由人完成。

## 可观察行为

1. `feedback.py agent/user` 写入带证据的台账；同 fingerprint 同证据 24h 内不重复，不同证据累计成 `candidate`（seam：脚本自测）
2. `triage_issue` 只输出 `component/*` 与 `route/*`；安全/blocker 只出 `route/needs-human`；`triage/accepted` 不由 workflow 产出（seam：脚本自测 + workflow 文本检查）
3. `eval_daily --mode mock` 每日可跑，产出日报与候选；real 必须 `--weekly-slot`，预算 10 USD/周硬闸、每日 30 trial、repeat 3（seam：脚本自测 + mock 端到端）
4. 预算台账按周/日累计，超限停止并写 `degraded: budget_exceeded`（seam：脚本自测）
5. `policy.toml` 的已批准值被测试钉住，缺字段/放宽值失败（seam：脚本自测）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `scripts/feedback/tests/test_feedback.py`：duplicate 不增行；3 条跨渠道记录 `state=candidate`；`fixed` 后新证据 `reopened`；agent 不能写 `accepted` |
| 2 | `test_triage.py`：所有标签以 `component/` 或 `route/` 开头；安全 issue 无 `route/candidate`；workflow 无 `contents: write` / `pull-requests: write` |
| 3 | `test_eval_daily.py`：`--from-reports` 产出组件候选；real 无 `--weekly-slot` 非零退出；mock 5/5 成功 0 候选 |
| 4 | `test_eval_daily.py::test_budget_ledger_tracks_week_and_daily_trials`：10 USD 花 4.5 后剩余 5.5、当日 trial=3；超限路径由 `_run` 分支断言 |
| 5 | `test_eval_daily.py::test_policy_values_are_pinned`：10/30/3/daily/weekly/两族标签/HF 镜像/台账路径 |

## 坏法清单（变异种子）

1. 把 `weekly_usd` 改成 100 或让 `--budget-usd` 覆盖本周剩余。
2. real 不传 `--weekly-slot` 仍启动。
3. 自动标签加回 `risk/security` 或 `severity/blocker`，或让 workflow 产出 `triage/accepted`。
4. 同证据重复提交仍追加，导致计数膨胀。
5. 日报把 `success=false` 映射到 `unknown` 组件，或把安全 canary 当普通失败。
6. HF 直连失败后静默重试到超时，而不是 `degraded`。
7. 预算台账不按 ISO 周重置，跨周继续花旧额度。

## 不验什么

- 不验真实模型输出质量与公开榜单分数。
- 不验 T3/T5 容器 adapter（本 change 只固定配额，不实现）。
- 不验 paper-watch 的实际抓取结果（P3 实现，propose 阶段只验设计/配置）。
- 不验 GitHub 线上 issue 的真实分流效果（需要安装 workflow 后人工抽检）。

## 待裁决

无。预算、配额、频率、标签范围已于 2026-12-16 由 L3 批准；如要放宽，另开 L3 裁决。
