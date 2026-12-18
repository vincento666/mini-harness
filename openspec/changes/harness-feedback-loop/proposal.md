# harness-feedback-loop：proposal

> 基线：`docs/design/0001-harness-self-evolution-loop.md`（2026-12-16，L3 已批准）；`scripts/feedback/policy.toml`；`scripts/eval/` 的 E1 底座。

## 为什么

agent 在跑任务时能看见 harness 自身的缺陷，但当前没有结构化、可累计、可回指证据的落点；用户反馈与 agent 自报是两条散落渠道，重复问题无法识别。评测已有 runner 与任务集，但缺少「每天跑什么、失败怎么变成候选、评测本身怎么变好」的闭环。论文/社区方法也没有固定 triage 入口。

## 做什么

- 新增 `scripts/feedback/`：只追加台账、agent/user 双渠道、按 fingerprint 去重与复发计数、证据引用、状态回写。
- 新增 `.minihns/skills/harness-feedback/SKILL.md`：agent 在任务中/结束时自报 harness 自身问题，不报用户工作内容。
- 新增 issue 表单与 `triage_issue.py` + `issue-triage.yml`：只加 `component/*` 与 `route/*` 两类标签，只打标和评论；不自动开 issue、不自动接受、不自动关闭。
- 新增 `eval_daily.py`：mock 每日、real 每周（`--weekly-slot`）、10 USD/周硬闸、每日 ≤30 real trial、`repeat` ≤3、组件映射与候选输出；并计算 flaky 率/判别力/覆盖缺口，`--append-ledger` 把评测自身质量问题写入台账。
- 新增 `feedback.py metrics`：每周计算同类问题复发率、候选接受率、修复后回归率，输出分子/分母/公式。
- 新增 `scripts/feedback/policy.toml`：预算、配额、频率、标签范围、HF 镜像、台账路径、论文只存元数据/链接、复现前只能 `route/needs-repro`。
- 论文源（arXiv / Semantic Scholar / HF 镜像）纳入每日抓取设计，只存元数据与链接；复现通过前不得进入 change。

## 不做什么

- 不自动改代码、不自动建分支、不自动开 PR、不自动合并、不自动关闭 issue。
- 不改 `src/mini_harness/` 运行时语义、事件 schema、A–F 不变量。
- 不接真实模型、不下载数据集、不跑 Docker（P0 骨架只跑 mock）。
- 不做公开榜单、模型排名、GPU 训练。
- 不在本 change 实现 T3/T5 容器 adapter；只在 policy 里固定配额。

## 已批准决策（2026-12-16）

1. 真实评测 **10 USD/周**，`--budget-usd` 硬闸，超限即停并记录。
2. 配额：每日 real trial ≤30、`repeat` ≤3、并发 4–8、容器 ≤2h/周。
3. 频率：**mock 每日 + real 每周**，不每日跑真实。
4. issue 自动打标：只加 `component/*` 与 `route/*`，只打标/评论；`triage/accepted` 只能由人加。
5. 启用 `issues: write` 的 triage workflow，仍只有 `contents: read`。
6. 其他默认：HF 走镜像；台账 `docs/feedback/ledger.jsonl` 入库；论文源每日抓取但只存元数据/链接；复现前只能 `route/needs-repro`。

## DSH 对照

**无同名机制（无对照）**：DSH 是 agent 运行时，不包含「反馈台账 + issue 分流 + 评测日报 + 论文 triage」这套研发过程闭环；本 change 属于过程/脚手架层，不宣称与 DSH 运行时对齐，也不改其对应语义。

## 影响

- 新增 `scripts/feedback/`、`.minihns/skills/harness-feedback/`、`.github/ISSUE_TEMPLATE/`、`.github/workflows/issue-triage.yml`、`docs/feedback/`、`docs/design/0001-*`。
- 不新增运行时依赖；脚本只用 stdlib（`tomllib` / `urllib` / `subprocess`）。
- 不新增 CI required check；`issue-triage` 只做标签/评论，不参与合并门禁。
- PR 正文需引用候选 fingerprint / issue / 评测报告。

## 风险与代价

- 台账归一化过度、候选阈值未校准、issue 误分流、评测组件映射是启发式、台账入库并发。
- 缓解：证据门槛 + 人审 + `--key` 显式归并 + 所有降级写进报告 + workflow 最小权限。
- 预算/配额由 `policy.toml` 与测试钉住，agent 不得自行放宽；放宽需新的 L3 裁决。
