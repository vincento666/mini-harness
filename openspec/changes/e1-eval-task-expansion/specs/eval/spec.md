# Spec Delta: eval

## ADDED Requirements

### Requirement: 公开格式任务集的来源与边界

任务集 MAY 按公开评测集的任务形状自建，但每个任务 MUST 在来源文档里注明参照的数据集、URL、取用范围与适配差异；MUST NOT 把自建任务说成公开数据集的原始子集，MUST NOT 把结果当公开榜单分数。新增任务 MUST 与既有任务一样接受 `check.py` 的产物与日志判定；真实运行 MUST 由人明确授权。

#### Scenario: 来源可追溯

- **WHEN** 查看任一新任务的来源说明
- **THEN** 能定位它参照的数据集、公开链接与「自建 / 适配」的差异

#### Scenario: mock 可跑

- **WHEN** 对新任务运行 `--mode mock`
- **THEN** 产出报告且 `success` 与 `check.py` 一致

#### Scenario: 真实运行需授权

- **WHEN** 未获得人授权
- **THEN** 不发起真实 provider 请求，只保留 mock 结果
