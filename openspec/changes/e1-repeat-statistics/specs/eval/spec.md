# Spec Delta: eval

## ADDED Requirements

### Requirement: 统计推断

`summary.json` MUST 为成功率与关键指标提供 95% 置信区间，并 MUST 提供 `pass^k` 与 `pass@k`。`--compare` MUST 接受两份 summary，对指标差值做配对 bootstrap 并输出带 CI 的方向性结论；`samples_per_side` MUST 写入报告；summary 缺 CI 字段时 compare MUST 拒绝并退出非 0。

#### Scenario: 相同配置的差值含 0

- **WHEN** 用同一配置生成两份 summary 后 compare
- **THEN** 差值 CI 包含 0

#### Scenario: 注入差异可分辨

- **WHEN** fixture 注入已知 10 pp 的成功率差异
- **THEN** 差值 CI 不包含 0

#### Scenario: 缺 CI 拒绝比对

- **WHEN** summary 没有 CI 字段
- **THEN** compare 退出非 0 并说明缺哪个字段
