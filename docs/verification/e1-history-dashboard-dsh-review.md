# e1-history-dashboard — 契约与对齐复核

**日期**：2026-12-03　**复核者**：独立子代理（只读，读 proposal / spec / tasks / README 报告字段契约）。

## 第一轮

- verdict：`GAPS`
- blocker：spec 只说「缺字段的旧报告跳过并计数」，未定义哪些字段算必需；结合真实数据（8 份 2026-12-01 旧报告缺 `config`、12 份 tb2 报告缺 `mode`/`config`），跳过行为不可判定。
- major：tasks 与判据未要求验证必需字段集合；未说明与 `run.py` 的 `REPORT_FIELDS` 的关系。

处置：spec 第 7 行钉死必需字段为 `task` / `commit` / `success` / `config`，并注明该集合独立于 `REPORT_FIELDS`。

## 第二轮

- verdict：`GAPS`（blocker 已关闭）
- major：字段类型/默认值未写；与既有「缺字段报告」处理的关系需明确。
- minor：tasks 未显式要求测试字段契约。

处置：spec 补齐类型与默认值（`task`/`commit` 非空字符串、`success` 布尔、`config` 对象且 `label` 缺省 `default`）；测试覆盖缺 `config`、空 `task`、字符串 `success` 三种跳过原因。

## DSH 对齐（十项）

结论：**无 DSH 对照**。本 change 属 E1 评测支撑轨，只读聚合本仓库既有 `report.json`；DSH 一手资料没有对应的历史看板机制，proposal 引用的 HAL / Reliability Dashboard 是动机而非实现来源。数据形状沿用本仓库 `report.json` 契约，不新增运行时事件或日志语义。

## 最终结论

`aligned`（契约层）；实现层的两处聚合正确性缺口由归档前两轴复核发现并已修复，见 `e1-history-dashboard-code-review.md`。
