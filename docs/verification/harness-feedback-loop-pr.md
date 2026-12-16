# draft PR：harness 自进化双轨闭环（设计 + 第一阶段骨架）

- **Base**：`main`（本分支从 `dd45448` 拉出）
- **Head**：`change/harness-feedback-loop`（本地提交 `120eb18a`；推送因本环境无 GitHub 凭据未完成）
- **状态**：Draft，**不合并**；等人裁 L3 与后续 OpenSpec change 评审

## 目标

把 mini-harness 的迭代优化做成日常闭环：agent 自报 + 用户反馈 → 台账去重/复发 → 候选需求；issue 自动分流；评测日报定位薄弱模块；论文 triage 只做候选与复现。所有自动化止步于「候选 + 证据」，代码合并仍只由人完成。

## 非目标

- 不自动改代码、不自动建分支、不自动开 PR、不自动合并、不自动关闭 issue。
- 不改 `src/mini_harness/` 运行时语义、事件 schema 或 A–F 不变量。
- 不接真实模型、不下载数据集、不跑 Docker；不新增 CI required check。
- 不做公开榜单、模型排名、GPU 训练。

## Change 列表

- 本 PR **不含** OpenSpec change 目录。它是 pre-proposal 骨架：L3（预算/配额/是否每日自动评测/自动打标范围）未裁，先不占用 change 流程。
- 若 L3 通过，建议第一个 change id：`harness-feedback-loop`；proposal 直接引用本设计与台账候选。

## 包含内容

| 文件 | 作用 |
|---|---|
| `docs/design/0001-harness-self-evolution-loop.md` | 设计：双渠道、台账字段/去重/复发、issue 分流、OpenSpec/PR 衔接、评测域、论文源可行性、日循环挂载、分阶段、L3 |
| `.minihns/skills/harness-feedback/SKILL.md` | agent 自报技能；何时报/不报、证据、记忆升级 |
| `scripts/feedback/common.py` | 台账 schema、规范化、fingerprint、只追加读写 |
| `scripts/feedback/feedback.py` | agent/user 双渠道、去重、复发统计、状态回写、issue 导入 |
| `docs/feedback/ledger.jsonl` | 只追加台账落点（空文件，首条由真实反馈产生） |
| `.github/ISSUE_TEMPLATE/harness-feedback.yml` | 用户反馈入口（结构化字段） |
| `scripts/feedback/triage_issue.py` | issue 分类维度/分流规则/评论模板/标签 ensure+apply |
| `.github/workflows/issue-triage.yml` | 自动打标/评论草案；`contents: read` + `issues: write` |
| `scripts/feedback/eval_daily.py` | 评测日报薄封装：mock 默认、组件映射、预算闸门、候选输出 |
| `scripts/feedback/tests/` | 16 条自测（去重/复发/状态/分流/日报/技能发现/权限） |

## 可执行证据

```text
$ uv run --frozen pytest scripts/feedback/tests -q
16 passed in 0.45s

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

1. L3 未裁：预算、配额、是否允许每日自动跑评测、issue 自动打标范围。
2. 尚未走 OpenSpec propose → 人审 → apply；本 PR 只是骨架与设计，不是已批准的 change。
3. 团队规范：合并权只在人；本 PR 由 agent 准备，保持 Draft。

## L3 待裁（摘要）

- 真实评测预算：建议 10 USD/周，`--budget-usd` 硬闸。
- 配额：每日 ≤30 real trial；repeat ≤3；并发沿用 4 会话/8 工具；容器 ≤2h/周。
- 是否每日自动跑评测：建议 mock 每日 + real 每周，不建议 real 每日。
- issue 自动打标范围：建议 `feedback/*` + `component/*` + `route/*`，只打标/评论，不自动建 issue、不自动接受。
- 是否启用 workflow：需要仓库允许 Actions `issues: write`。
- 论文源：arXiv + S2 + HF；HF 直连本机不可用，允许镜像/跳过。
- 台账入库：建议 `docs/feedback/ledger.jsonl`，只追加。

## 备注

- 分支从 `main` 拉出，因为 `origin/trial/agent-rd` 已领先 main 1332 个提交、落后 1 个提交；把 1332 个提交卷进本 PR 会让 diff 不可审。是否 rebase/合并 trial 由团队另定。
- `issue-triage` 不是 required check；它只加标签/评论，不参与合并门禁。
