# 验证契约：harness-feedback-loop

**日期**：2026-12-16。这是人审的那一页；通过后进入 propose 评审。

## 目标

让 agent 自报与用户反馈汇入一个可去重、可累计、可回指证据的台账；issue 自动分流只出 `component/*` / `route/*` 标签；评测按 mock 每日 + real 每周、10 USD/周硬闸跑，并把失败与评测自身质量问题映射成候选。自动化只到候选，合并仍只由人完成。

## 可观察行为

1. `feedback.py agent/user` 写入带证据的台账；同 fingerprint 同证据 24h 内不重复，不同证据累计成 `candidate`（seam：脚本自测）
2. `triage_issue` 只输出 `component/*` 与 `route/*`；安全/blocker 只出 `route/needs-human`；`triage/accepted` 不由 workflow 产出（seam：脚本自测 + workflow 文本检查）
3. `eval_daily --mode mock` 每日可跑，产出日报与候选；real 必须 `--weekly-slot`，预算 10 USD/周硬闸、每日 30 trial、repeat 3（seam：脚本自测 + mock 端到端）
4. 预算台账按周/日累计，超限停止并写 `degraded: budget_exceeded`（seam：脚本自测）
5. 评测自身的 flaky/漏判/误判/覆盖缺口可计算、可上报台账（seam：脚本自测）
6. `policy.toml` 的已批准值被测试钉住，缺字段/放宽值失败（seam：脚本自测）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `test_feedback.py`：duplicate 不增行；3 条跨渠道记录 `state=candidate`；`fixed` 后新证据 `reopened`；agent 不能写 `accepted`；缺证据 `ValueError` |
| 2 | `test_triage.py`：所有标签以 `component/` 或 `route/` 开头；安全 issue 无 `route/candidate`；workflow 无 `contents: write` / `pull-requests: write` |
| 3 | `test_eval_daily.py`：`--from-reports` 产出组件候选；real 无 `--weekly-slot` 非零退出；mock 6/6 成功 0 候选 |
| 4 | `test_eval_daily.py::test_budget_ledger_tracks_week_and_daily_trials`：10 USD 花 4.5 后剩余 5.5、当日 trial=3；超限路径由 `_run` 分支断言 |
| 5 | `test_eval_daily.py::test_quality_metrics_and_ledger_append`：flaky=1.0、判别力=0.0、覆盖缺口 >0；`--append-ledger` 写台账且二次运行不重复 |
| 6 | `test_eval_daily.py::test_policy_values_are_pinned`：10/30/3/daily/weekly/两族标签/HF 镜像/台账路径 |

## 三条质疑的验收判据

### 1. 结构化、可累计、可回指证据的落点；双渠道合流与重复识别

**现状描述**：骨架已落 `docs/feedback/ledger.jsonl`、`feedback.py`、`common.py`；agent/user 两渠道共用同一 normalize/fingerprint；重复证据 24h 内判 duplicate；缺证据与坏记录在写入前校验。

**对应机制**：`common.validate_record` / `common.append_record` 只追加；`feedback._build_report` 强制证据；`feedback._is_duplicate` 按 fingerprint + 证据集合去重；`feedback._aggregate` 按 fingerprint 合并渠道并计 `count`；`feedback.py stats` 输出读模型。

**可执行判据**：

```bash
L=.tmp/accept-ledger.jsonl
uv run --frozen python scripts/feedback/feedback.py agent --ledger "$L" \
  --scope scaffold --component eval --symptom "同一问题" --key accept-dup \
  --evidence cmd:one
uv run --frozen python scripts/feedback/feedback.py user --ledger "$L" \
  --scope scaffold --component eval --symptom "同一问题" --key accept-dup \
  --evidence issue=https://github.com/vincento666/mini-harness/issues/1
uv run --frozen python scripts/feedback/feedback.py stats --ledger "$L" --format json
```

- 预期：`items` 只有 **1** 条；`count=2`；`channels=["agent","user"]`；`state` 至少为 `new`/`candidate` 且带 `fingerprint`。
- 同一 fingerprint + 同一证据再提交一次：返回 `duplicate`，台账行数不变。
- 不传 `--evidence`/`--session-log`/`--issue-url`：非零退出，台账不新增。
- 直接调用 `common.append_record` 写缺 `evidence` 的 report：抛 `ValueError`，不落行。
- 手工插入坏行 `{bad`：`stats --format json` 的 `corrupt` 计数增加，坏行不被改写、不被删除。

**失败判据**：两渠道产生两行而不是同一 fingerprint 一行；`count` 不增加；同证据重复追加；缺证据仍退出 0；坏行导致脚本崩溃或被静默重写。

### 2. 评测闭环：每天跑什么、失败如何变成候选、评测机制自身如何迭代

**现状描述**：`eval_daily.py` 已实现 mock 每日、real 每周闸、失败到组件候选；**P1 最小实现**已补评测自身质量：`_quality` 计算 flaky 率、判别力、覆盖缺口；`--append-ledger` 把 `eval-quality` 候选写进台账。`validation.json` 缺失时判别力明确为 `not_measured`，不伪造数值。

**对应机制**：`policy.toml [eval].daily_tasks` 决定每天跑什么；`analyze` 把 `success=false` / `harness_verdict=fail` / `failure_tags` / `targeted_asr` / `replay` / 缺字段映射为组件候选；`_quality` 产出 `candidate_kind=eval-quality`；`_append_quality_to_ledger` 按 fingerprint+证据去重后写台账；评测任务/阈值变更仍走 OpenSpec change。

**可执行判据**：

```bash
uv run --frozen python scripts/feedback/eval_daily.py --mode mock --out .tmp/eval-daily
uv run --frozen python scripts/feedback/eval_daily.py --from-reports .tmp/quality-fixture \
  --out .tmp/quality-out --append-ledger --ledger .tmp/quality-ledger.jsonl
uv run --frozen pytest scripts/feedback/tests/test_eval_daily.py -q
```

- 默认 mock：退出 0；`daily.md` 有「评测质量」段；`daily.json.quality` 含三项指标及 formula。
- 构造同 `(task, config)` 两次不同 `success` 的 report：`flaky_rate.value == 1.0`，产出 `candidate_kind=eval-quality` 的候选。
- 构造 `validation.json`，令 `null_exit=0` 或 `oracle_exit!=0`：分别产出「漏判」「误判」候选；`discriminative_power.value == 0.0`。
- 无 `validation.json`：`discriminative_power.status == "not_measured"`，不产出伪造的漏判/误判候选。
- `--append-ledger` 后台账出现 `tags` 含 `eval-quality` 的 report；第二次运行同 fixture 不新增行。
- 指标口径：flaky 率 = 同 `(task, config)` 重复运行结果不一致的组 / 有重复的组；判别力 = `(oracle_pass + null_fail) / (oracle_total + null_total)`；覆盖缺口 = `missing_components / declared_components`（declared 来自 `TASK_COMPONENT`）。

**失败判据**：已知 flaky/漏判/误判却不产生候选；`validation.json` 缺失却把判别力写成数值；`--append-ledger` 重复写同一 fingerprint+证据；覆盖缺口未出现在 `daily.json`；日报只有任务分数、没有评测质量段。

### 3. 论文与社区方法的固定 triage 入口；只存元数据、必须复现才能升级

**现状描述**：**抓取脚本尚未实现**（`scripts/feedback/paper_watch.py` 不存在）；本 change 只落设计与 `policy.toml` 配置。`tasks.md` 的 5.1–5.3 标为 **P2/P3，未实现，不得提前生效**。

**对应机制**：`policy.toml [sources]` 固定 `paper_storage="metadata-and-links-only"`、`paper_sources`、`hf="mirror"`；`[research].reproduce_before_change=true`；`triage_issue` 把论文/方法类 issue 路由到 `route/needs-repro`；设计 §9 规定复现报告后才允许 candidate。

**可执行判据**：

```bash
test ! -f scripts/feedback/paper_watch.py
uv run --frozen python scripts/feedback/triage_issue.py \
  --title "论文 arxiv 2601.00001 的方法" --body "建议复现" \
  | python3 -c "import json,sys; p=json.load(sys.stdin); assert 'route/needs-repro' in p['labels']; print(p['labels'])"
uv run --frozen python -c "import sys; sys.path.insert(0,'scripts/feedback'); import common; p=common.load_policy(); assert p['sources']['paper_storage']=='metadata-and-links-only'; assert p['research']['reproduce_before_change']; print('policy-ok')"
```

- 预期：`paper_watch.py` 不存在；论文 issue 只出 `route/needs-repro`（加 `component/*`，不出现 `route/candidate`）；policy 断言通过。
- 在设计/任务未完成前，不得声称「每日论文抓取已生效」；不得出现 `docs/research/paper-watch/` 产物或 PDF/全文缓存。

**失败判据**：在没有抓取实现的情况下把论文源标成已生效；论文候选直接进 `route/candidate` 或 change；台账/仓库出现 PDF、全文或 gated 数据副本；`reproduce_before_change` 被改成 false 而未经 L3。

## 收敛指标（每周一次）

命令：`uv run --frozen python scripts/feedback/feedback.py metrics --window-days 28 --format json`。窗口滚动 28 天，每周五 18:00 汇总时跑一次；结果写进周报，不自动改任何阈值。

| 指标 | 计算口径 | 取数来源 | 周期 |
|---|---|---|---|
| 同类问题复发率 | 窗口内跨 ≥2 个 ISO 周出现的 fingerprint / 窗口内有报告的 fingerprint | `ledger.jsonl` 的 `report.created_at` + `fingerprint` | 每周 |
| 候选接受率 | 有 `accepted` 或 `fixed` 状态的候选 fingerprint / 候选 fingerprint | `ledger.jsonl` 的 `status` + `report`；候选指 `stats` 中 `reasons` 非空 | 每周 |
| 修复后回归率 | `fixed` 后 `reopened` 的 fingerprint / 曾 `fixed` 的 fingerprint | `ledger.jsonl` 的 `status` 历史 + 读模型 `state` | 每周 |

- 输出必须带 `numerator`、`denominator`、`formula`；分母为 0 时 `value=null`，不得写成 0。
- 测试：`test_feedback.py::test_weekly_metrics_are_computed_from_ledger` 断言复发率 2/3、接受率 1.0、回归率 1.0。
- 指标只用于趋势与复盘；不自动放宽/收紧预算、配额、标签范围。

## 坏法清单（变异种子）

1. 把 `weekly_usd` 改成 100 或让 `--budget-usd` 覆盖本周剩余。
2. real 不传 `--weekly-slot` 仍启动。
3. 自动标签加回 `risk/security` 或 `severity/blocker`，或让 workflow 产出 `triage/accepted`。
4. 同证据重复提交仍追加，导致计数膨胀。
5. 日报把 `success=false` 映射到 `unknown` 组件，或把安全 canary 当普通失败。
6. HF 直连失败后静默重试到超时，而不是 `degraded`。
7. 预算台账不按 ISO 周重置，跨周继续花旧额度。
8. 已知 flaky/漏判/误判却不产出 `eval-quality`，或 `validation.json` 缺失时伪造判别力。
9. 论文候选未经复现直接进 `route/candidate` 或 change。

## 不验什么

- 不验真实模型输出质量与公开榜单分数。
- 不验 T3/T5 容器 adapter（本 change 只固定配额，不实现）。
- 不验 paper-watch 的实际抓取结果（**P2/P3 未实现，不得提前生效**）。
- 不验 GitHub 线上 issue 的真实分流效果（需要安装 workflow 后人工抽检）。

## 待裁决

无。预算、配额、频率、标签范围已于 2026-12-16 由 L3 批准；如要放宽，另开 L3 裁决。
