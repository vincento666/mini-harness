# draft PR：harness 自进化双轨闭环（设计 + 第一阶段骨架）

## 目标

把 mini-harness 的迭代优化做成日常闭环：agent 自报 + 用户反馈 → 台账去重/复发 → 候选需求；issue 自动分流；评测日报定位薄弱模块；论文 triage 只做候选与复现。所有自动化止步于「候选 + 证据」，代码合并仍只由人完成。

## 非目标

- 不自动改代码、不自动建分支、不自动开 PR、不自动合并、不自动关闭 issue。
- 不改 `src/mini_harness/` 运行时语义、事件 schema 或 A–F 不变量。
- 不接真实模型、不下载数据集、不跑 Docker；不新增 CI required check。
- 不做公开榜单、模型排名、GPU 训练。

## 可执行证据

```text
$ uv run --frozen pytest scripts/feedback/tests -q
16 passed in 0.35s

$ uv run --frozen ruff check src tests
All checks passed!

$ uv run --frozen mypy --strict src
Success: no issues found in 60 source files

$ uv run --frozen python scripts/feedback/eval_daily.py --mode mock --out .tmp/eval-daily
5/5 任务成功；候选 0 个；降级 0 项；产出 daily.json / daily.md / candidates.jsonl

$ uv run --frozen python -c '<discover_skills>'
harness-feedback rank=100 source=project

$ PyYAML safe_load
ok: .github/workflows/issue-triage.yml
ok: .github/ISSUE_TEMPLATE/harness-feedback.yml
```

未跑：真实端点、Docker 评测、UAT、变异测试——本 PR 是骨架，不是可归档 change；这些属于后续 change 的收尾四项。

## 风险与回滚

- 风险：台账归一化过度、候选阈值未经真实数据校准、issue 误分流、评测组件映射是启发式、台账入库并发。
- 缓解：证据门槛 + 人审 + `--key` 显式归并 + 所有降级写进报告 + workflow 最小权限。
- 回滚：本 PR 不改 `src/`，直接关闭 PR / 删除分支即可；`docs/feedback/ledger.jsonl` 为空，无数据迁移。

## 不合并原因

1. L3 未裁：真实评测预算、配额、是否允许每日自动跑评测、issue 自动打标范围。
2. 尚未走 OpenSpec propose → 人审 → apply；本 PR 只是 pre-proposal 骨架与设计，不是已批准的 change。
3. 团队规范：合并权只在人；本 PR 由 agent 准备，保持 Draft。

L3 待裁摘要：

- 真实评测预算：建议 10 USD/周，`--budget-usd` 硬闸。
- 配额：每日 ≤30 real trial；repeat ≤3；并发沿用 4 会话/8 工具；容器 ≤2h/周。
- 是否每日自动跑评测：建议 mock 每日 + real 每周，不建议 real 每日。
- issue 自动打标范围：建议 `feedback/*` + `component/*` + `route/*`，只打标/评论，不自动建 issue、不自动接受、不自动关闭。
- 是否启用 workflow：需要仓库允许 Actions `issues: write`。
- 论文源：arXiv + S2 + HF；HF 直连本机不可用，允许镜像/跳过。
- 台账入库：建议 `docs/feedback/ledger.jsonl`，只追加。

