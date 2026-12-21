# harness-feedback-loop：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。P0 骨架已在分支上，但本 change 仍按 apply 阶段重走判据，不预勾选。

## 1. 策略配置与硬闸

- [ ] 1.1 新增 `scripts/feedback/policy.toml`（`mini.feedback.policy.v1`），固定 10 USD/周、30 trial/日、repeat 3、并发 4–8、容器 2h/周、mock 每日/real 每周、标签两族、HF 镜像、台账路径、复现门槛；先写失败测试：policy 缺字段/放宽值必须红 → 转绿
- [ ] 1.2 `common.load_policy()` 与 `default_ledger()`：schema 不符/文件缺失直接失败，不回退宽松默认；台账默认路径来自 policy；先红 → 转绿
- [ ] 1.3 `eval_daily` 预算台账：`_budget_snapshot` / `_record_budget` 按 ISO 周与日累计；本周剩余为 0 拒绝 real；`--budget-usd` 只能收紧；超限写 `degraded: budget_exceeded`；先红 → 转绿
- [ ] 1.4 `eval_daily` 配额与频率闸：`--weekly-slot`、每日 30 trial、`repeat` ≤3；先红 → 转绿

## 2. 反馈台账与技能

- [ ] 2.1 `feedback.py` 双渠道写入、必填字段、证据门槛、`confidence=measured` 证据校验；先红 → 转绿
- [ ] 2.2 去重与复发：同 fingerprint 同证据 24h 内 duplicate；不同证据累计；14 天 ≥3 跨天/跨会话、双渠道、blocker → candidate；先红 → 转绿
- [ ] 2.3 状态回写：`accepted/dismissed/fixed` 只能 `by=human`；`fixed` 后新 report → reopened；先红 → 转绿
- [ ] 2.4 `import-issue` 解析表单并写 `channel=user`；先红 → 转绿
- [ ] 2.5 `harness-feedback` skill 可被 `discover_skills` 发现，内容覆盖边界/证据/记忆升级；先红 → 转绿
- [ ] 2.6 `feedback.py metrics` 计算收敛指标（复发率/接受率/回归率），输出分子、分母与公式；分母为 0 时 `null`；先红 → 转绿（propose 分支已有原型，apply 补红证）

## 3. Issue 分流

- [ ] 3.1 `triage_issue.classify` 只产出 `component/*` 与 `route/*`；安全/blocker → `route/needs-human`；论文 → `route/needs-repro`；先红 → 转绿
- [ ] 3.2 `_allowed_label` 与 `human_only_labels` 断言：`triage/accepted` 不可由 workflow 产出；先红 → 转绿
- [ ] 3.3 `GitHub.apply` 只 ensure/add 两族标签、只发一条带 marker 评论；不关闭/不指派/不改代码；先红 → 转绿
- [ ] 3.4 `.github/workflows/issue-triage.yml` 权限仅 `contents: read` + `issues: write`，只在 `opened/reopened` 跑；先红 → 转绿

## 4. 评测日报

- [ ] 4.1 `eval_daily` 选任务、子进程跑 E1 runner、`--from-reports` 分析；先红 → 转绿
- [ ] 4.2 组件映射：`success=false` / `harness_verdict=fail` / `failure_tags` / `targeted_asr` / `replay` / 缺字段 / 缺成本；同一失败合并 `occurrences`；先红 → 转绿
- [ ] 4.3 日报字段：`daily.json` / `daily.md` / `candidates.jsonl`，显式 `degraded`，mock 不冒充 real；先红 → 转绿
- [ ] 4.4 评测自身质量（P1 最小实现，propose 分支已有原型）：`_quality` 计算 flaky 率、判别力、覆盖缺口；`--append-ledger` 把漏判/误判/flaky/覆盖缺口作为 `eval-quality` 候选写台账；`validation.json` 缺失标 `not_measured`；先红 → 转绿

## 5. 论文域（P2/P3，未实现，不得提前生效）

> 当前没有 `scripts/feedback/paper_watch.py`。本 change 只落设计、`policy.toml` 与 `route/needs-repro` 分流；抓取实现放到 P2/P3，完成前不得声称「每日论文抓取已生效」，也不得产生论文候选进入 change。

- [ ] 5.1 `paper_watch` 抓取 arXiv/S2/HF 镜像，按 arXiv ID 去重，输出 top 10 元数据与链接；先红 → 转绿
- [ ] 5.2 只存元数据/链接，不落 PDF/全文；HF 不可用标 `degraded: [hf]`；先红 → 转绿
- [ ] 5.3 论文候选只进 `route/needs-repro`，附复现模板；复现报告后才允许 candidate；先红 → 转绿

## 6. 文档与验收契约

- [ ] 6.1 设计文档 §0.1/§6/§8.7/§15 与 `policy.toml` 一致，标注 2026-12-16 生效与硬闸位置
- [ ] 6.2 `docs/verification/harness-feedback-loop-uat.md` 场次与观察表骨架（UAT 在 propose 时立骨架）
- [ ] 6.3 PR 正文只保留目标/非目标/证据/风险/不合并原因，引用候选 fingerprint 与评测报告

## 7. 门禁

- [ ] 7.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 7.2 `uv run pytest scripts/feedback/tests -q` 全绿；全量 pytest 通过（环境受限项单独记录）
- [ ] 7.3 `src/` 零改动：`git diff --name-only main...HEAD -- src/` 为空
- [ ] 7.4 `openspec validate harness-feedback-loop --strict` 通过（CLI 不可用时明确记录并人工按 schema 核对）

## 8. 收尾（change 末尾固定）

- [ ] 8.1 真实端点：`docs/verification/harness-feedback-loop-real-endpoint.md`
- [ ] 8.2 UAT：独立代理跑并独立判决；`docs/verification/harness-feedback-loop-uat.md` 填完
- [ ] 8.3 变异一轮：`docs/verification/harness-feedback-loop-mutation.md`，每个变异至少一条测试杀死
- [ ] 8.4 Learning Gate：`docs/lessons.md` 收件箱三类记录；可执行项带执行器；无则 `NO-PROMOTION`
