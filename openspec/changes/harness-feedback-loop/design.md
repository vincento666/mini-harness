# harness-feedback-loop：design

## 1. 范围与形状

过程层/脚手架层闭环，不改 `src/mini_harness/`。三个域：

```text
agent 自报 ─┐
            ├─▶ ledger.jsonl（只追加 / 去重 / 复发）─▶ candidate
用户 issue ─┘                                             │
评测日报 ────▶ 组件映射 ───────────────────────────────────┤
论文 triage ─▶ 先复现 ─────────────────────────────────────┘
                                                           │ 人打 triage/accepted
                                                           ▼
                                  OpenSpec propose → 人审 → apply → PR
                                  → 三端 gates → 独立 UAT → 人合并
```

自动化只到「候选 + 证据」；`candidate → accepted` 只能由人；代码合并仍走现有分支保护与 required checks。

## 2. 数据契约

`docs/feedback/ledger.jsonl` 一行一个 JSON，只追加：

- `report`：`schema/kind/id/created_at/channel/reporter/scope/component/symptom/expected/actual/severity/confidence/fingerprint/evidence/tags/origin/note`。
- `status`：`fingerprint/status/by/reason/evidence`；`accepted|dismissed|fixed|reopened`，最后一条生效。
- 去重：同 fingerprint + 同证据集合 24 小时内不追加；不同证据追加并计复发。
- 复发：14 天内 ≥3 次且跨天/跨会话，或双渠道 ≥2，或 blocker → `candidate`。
- 证据：至少 1 条非 `url` 证据；`session-log/command/test/report/file/issue`；文件证据带 sha256。

`policy.toml`（`mini.feedback.policy.v1`）是已批准值的唯一来源；`common.load_policy()` 失败即退出，不带默认值降级。

## 3. 双渠道与 issue 分流

- agent：`harness-feedback` skill 调 `feedback.py agent`；用户：issue 表单或 `feedback.py user`；issue 可用 `import-issue` 导入台账。
- 同一 fingerprint 合并到一条读模型记录，`channels` 同时含 `agent`/`user`。
- `triage_issue.classify` 只产出 `component/*` 与 `route/*`；安全/blocker 路由到 `route/needs-human`，维度信息只进评论。
- `triage/accepted` 在 `human_only_labels` 中，workflow 代码断言禁止。
- workflow 权限：`contents: read` + `issues: write`；不建分支、不改代码、不合并、不关闭。

## 4. 评测域

- 复用 `scripts/eval/run.py`，`eval_daily.py` 只做选任务、子进程、读 report、组件映射、候选输出。
- 频率：mock 每日；real 每周且必须 `--weekly-slot`。
- 预算：`policy.toml [budget].weekly_usd = 10.0`；`_budget_snapshot` 读本周剩余，`--budget-usd` 只能收紧；超限停并写 `degraded: budget_exceeded`；`_record_budget` 写 `docs/verification/eval/daily/budget.json`。
- 配额：每日 real trial ≤30；`repeat` ≤3；并发 4–8；容器 ≤2h/周（T3/T5 adapter 后续读取）。
- 组件映射：任务名/`failure_tags`/`harness_criteria.failed`/`targeted_asr`/`replay` → `component`。
- 评测域自迭代：日报产出 `eval-gap` 候选；改任务/阈值仍走 OpenSpec change，脚本不自动改。

## 5. 论文域

- 源：arXiv（1 req/3s，元数据 CC0）、S2（key 1 RPS）、HF Daily Papers（镜像 `hf-mirror.com`）。
- 只存元数据与链接，不存 PDF/全文；HF 镜像不可用则 `degraded: [hf]`。
- 每日 top 10；跨源按 arXiv ID 去重；论文/方法未复现只能 `route/needs-repro`，复现报告后才可成候选。

## 6. 失败与降级

- 外部源不可达：跳过并标 `degraded`；不影响 mock 日报。
- 预算用完/无 key：只跑 mock，不冒充 real。
- 报告缺字段/成本缺失：产出 `eval-gap` 候选。
- 台账坏行：跳过计数，不重写。
- issue API 失败：workflow 红叉，人工重跑；不回退写文件。

## 7. 测试策略

- 不新增 seam；自测在 `scripts/feedback/tests/`，覆盖台账去重/复发/状态、issue 标签只两族、安全不候选、日报组件映射、预算台账、policy 钉值、workflow 权限。
- mock 日报用仓内 T0 任务，零模型配额；真实模式不在本 change 的日常门禁内。
- `ruff check src tests`、`mypy --strict src`、全量 pytest 不受影响；`src/` 零改动。

## 8. 迁移与兼容

- 台账为空文件起步，无迁移；历史 issue 旧标签保留，不自动清理。
- `policy.toml` 新增即生效；没有旧配置需要兼容。
- 不新增运行时依赖；Python ≥3.12 的 `tomllib` 可用。
