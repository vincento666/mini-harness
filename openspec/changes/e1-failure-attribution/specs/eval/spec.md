# Spec Delta: eval

## ADDED Requirements

### Requirement: 失败归因

报告 MUST 从 JSONL 派生 `failure_tags[]`，至少覆盖 step repetition、premature termination、no verification、loss of context、reasoning-action mismatch 五类。LLM judge MAY 作为并列辅助，但只有在 ≥50 条人标子集上 κ≥0.7 时才允许写入报告；未达标时字段 MUST 为 null 并注明原因。compare 的 attribution MUST 能按准则或失败类别归因。

#### Scenario: 规则标注精确命中

- **WHEN** 对含已知失败模式的 fixture 轨迹运行标注器
- **THEN** 每类失败被精确标出，且不把异常族里不显眼的成员漏掉

#### Scenario: judge 未校准不入报告

- **WHEN** judge 的人标 κ 低于 0.7
- **THEN** judge 字段为 null，并写明「未校准」而不是静默省略

#### Scenario: compare 可按失败归因

- **WHEN** 两份报告的成功率差异来自 premature termination
- **THEN** attribution 指出该类失败及其计数差
