# E1 契约复核记录

**change**：`e1-eval-runner`　**日期**：2026-12-01　**复核方式**：独立子代理（general-purpose，只读；输入为契约 / proposal / spec / tasks / DSH 复核 / 选型文档 / 十项清单 / ADR-0034，不给实现叙事）。**轮次上限**：2 轮；二轮后升级人裁。

## 第一轮：GAPS

子代理裁决原文要点：

- [blocker] `verification-contract.md:21,44` — 判据 1 要求 `git status` 不变，但报告落在 `docs/verification/eval/<date>/`，首次运行必产生未跟踪文件；改为忽略该目录、只断言任务工作区与 `src`/`tests` 无变化。
- [blocker] `specs/eval/spec.md:21` — 「MUST NOT 在仓库工作区写入产物」与 ADR-0034 的报告落点冲突；把「产物」限定为任务产物，报告显式豁免。
- [major] `verification-contract.md:11-25` — spec 的多条 MUST 无判据：报告不含密钥、mock 不联网且两跑读数一致、CI 默认只跑 mock、held-out 人复核字段与 held-in/held-out 分划分报告；逐条补判据行。
- [major] `verification-contract.md:23` — 「缺字段报告被断言拒绝」在 spec 无依据；删除或在 spec 增「报告校验」Requirement。
- [major] `verification-contract.md:24` — 子进程 runner 无法用 seam ① 观测 provider 请求体；改为 seam ⑥ + 假 provider 端点录制请求。
- [major] `verification-contract.md:32` — 坏法 4 的「偷访真实 provider」「两次 mock 读数不同」无判据杀死；补断网断言与两次 `report.json` 相等断言。
- [major] `e1-eval-runner-dsh-review.md:21,25,26` — 第 6/8/9 项的 shell 300 s、自动压缩、固定 `danger-full-access`、启动期失败仅到文件级 URL，无赋值点锚点；补行锚或改记无对照。
- [minor] `verification-contract.md:22` — 18 个字段（含 `replay`）无字段集合判据；补一条全字段断言。
- [minor] `e1-eval-runner-dsh-review.md:18` — 第 1 项 `deferred` 未写触发条件；补「接外部评测集时再议」。

**处置**：全部接受。报告改到 `docs/verification/eval/<date>/` 并豁免出 `git status` 断言；spec 第 2 条改为「任务产物」；契约补 mock 断网、两次读数一致、CI 只跑 mock、held-out 人复核与分列、密钥扫描、字段集合等判据；spec 第 3 条增加报告校验与「缺字段被拒」场景；held-out 改假 provider 端点；DSH 复核补原文引用与证据锚点；第 1 项补 `deferred` 触发条件。

## 第二轮：GAPS

子代理裁决原文要点：

- [blocker] `verification-contract.md:25` — 「删除字段后构造变体」没有接口能构造出来：runner 只生成、从不读入外部 `report.json`；应改成写盘前自校验，并断言不会留下半份报告，或先在 spec 里增加 `--validate`。
- [blocker] `verification-contract.md:26` — 「held-out 运行时」与 spec 相反（跑 held-out 任务时，它自身的 prompt 必然进入上下文）；应改成跑 held-in 任务，并断言请求体里没有其他 held-out 任务的文本。
- [major] `verification-contract.md:23` — 判据断言的 `openspec/changes/e1-eval-runner/` 在 apply 过程中必然会被改动；应改为检查 `scripts/eval/`。
- [major] `verification-contract.md:27` — mock 分支不读 `--base-url`，把必失败端点设进去测不出任何东西；应改成断网，或断言运行期间没有任何 provider 请求。
- [major] `proposal.md:13` / `spec.md:35` — 约定的 17 个报告字段漏了 ADR-0034 明列的「首 token 延迟」；应补上该字段，或同步修改 ADR。
- [major] `tasks.md:31` — 真实基线只跑 held-in，覆盖不到 spec「真实基线同时含 held-in 与 held-out 并分列」；应补跑 held-out。
- [major] `e1-eval-runner-dsh-review.md:39` — 该段自述只有文档锚点、不能支撑 aligned，表里却把第 4、10 项判为 aligned；两处须择一修改。
- [minor] `verification-contract.md:30` — 第 8 行判据找不到对应的可观察行为；补一条行为或删掉该行。
- [minor] `verification-contract.md:25` — spec 里「任务 id 唯一」「MUST NOT 留下半份报告」两条没有判据；补上可失败的判据。
- [minor] `verification-contract.md:26` — 只验证报告里有「人复核字段」，没验证「未复核不得标为有效」；补一条反例。

**处置**：全部接受。契约改为报告构建器写盘前自校验（缺字段非 0、不留半份）；held-out 改为「跑 held-in，断言请求体不含其他 held-out 文本」；污染检查改为 `scripts/eval/tasks/`；mock 改为断网 / socket guard；报告字段补 `first_token_ms`（18 项）；真实基线改为三任务全跑、按划分分列；DSH 第 4/10 项改 `deferred`，结论改为「无 aligned 项」；补行为 8、重复任务 id、未复核 `valid=false` 的判据。

## 人裁

2026-12-01 用户选择「**接受修正后的契约**」：视为二轮 findings 已解决，不再开第三轮；0.4 通过，可进入 0.5 UAT 骨架与 apply。
