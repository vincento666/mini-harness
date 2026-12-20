# draft PR：harness 自进化双轨闭环（设计 + OpenSpec propose + 策略硬闸）

## 目标

把 mini-harness 的迭代优化做成日常闭环：agent 自报 + 用户反馈 → 台账去重/复发 → 候选；issue 自动分流；评测日报定位薄弱模块；论文 triage 只做候选与复现。2026-12-16 已批准的预算、配额、频率、标签范围落成 `scripts/feedback/policy.toml` 与硬闸。所有自动化止步于「候选 + 证据」，代码合并仍只由人完成。

## 非目标

- 不自动改代码、不自动建分支、不自动开 PR、不自动合并、不自动关闭 issue。
- 不改 `src/mini_harness/` 运行时语义、事件 schema 或 A–F 不变量。
- 不接真实模型、不下载数据集、不跑 Docker；不新增 CI required check。
- 不做公开榜单、模型排名、GPU 训练。

## 可执行证据

```text
$ uv run --frozen pytest scripts/feedback/tests -q
23 passed

$ uv run --frozen python scripts/feedback/eval_daily.py --mode mock --out .tmp/eval-daily
6/6 任务成功；候选 0 个；降级 0 项

$ uv run --frozen ruff check src tests
All checks passed!

$ uv run --frozen mypy --strict src
Success: no issues found in 60 source files

$ python yaml.safe_load
ok: .github/workflows/issue-triage.yml
ok: .github/ISSUE_TEMPLATE/harness-feedback.yml
```

已批准的硬闸：

- 预算：`policy.toml [budget].weekly_usd = 10.0`；`eval_daily._run` 按本周剩余收紧 `--budget-usd`，超限写 `degraded: budget_exceeded` 并停止。
- 配额：每日 real trial ≤30、`repeat` ≤3、并发 4–8、容器 ≤2h/周。
- 频率：mock 每日 + real 每周；real 必须 `--weekly-slot`。
- 标签：只加 `component/*` 与 `route/*`；`triage/accepted` 只能由人加。
- workflow：`contents: read` + `issues: write`，只打标/评论。
- 评测质量：`eval_daily._quality` 计算 flaky 率、判别力、覆盖缺口；`--append-ledger` 把漏判/误判/flaky/覆盖缺口作为 `eval-quality` 候选写台账；`validation.json` 缺失标 `not_measured`。
- 收敛指标：`feedback.py metrics --window-days 28 --format json` 每周算复发率/接受率/回归率，带分子、分母、公式。
- 其他：HF 走镜像；台账 `docs/feedback/ledger.jsonl` 入库；论文只存元数据/链接；复现前只能 `route/needs-repro`。

OpenSpec propose 产物：`openspec/changes/harness-feedback-loop/`（proposal / design / tasks / verification-contract / 两个 spec delta）。

未跑：真实端点、Docker 评测、UAT、变异测试——本 PR 是 propose + 骨架，不是可归档 change；这些属于后续 apply 的收尾四项。

## 风险与回滚

- 风险：台账归一化过度、候选阈值未校准、issue 误分流、评测组件映射是启发式、台账入库并发、预算台账跨周重置错误。
- 缓解：证据门槛 + 人审 + `--key` 显式归并 + 所有降级写进报告 + workflow 最小权限 + policy 值由测试钉住。
- 回滚：本 PR 不改 `src/`；回滚为关闭 PR / 删除分支。台账为空，`budget.json` 不存在，无数据迁移。

## 不合并原因

1. 等待人审 `openspec/changes/harness-feedback-loop/` 的 proposal / specs / design / tasks；尚未进入 apply。
2. 真实端点、Docker、UAT、变异测试未跑；未满足 change 归档的三半验收。
3. 团队规范：合并权只在人；本 PR 由 agent 准备，保持 Draft。
