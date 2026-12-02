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

### Requirement: 报告与强反馈信号

报告 MUST 把最终回答与思考分开：`Final answer` 取最后一个无 tool call 的模型答复，思考只进 `Reasoning`；被步数上限截断时 MUST 明确写 `(no final answer)`。重复运行 MUST 汇总每项指标的样本数、均值、标准差、最小值与最大值。任务 MAY 用 `meta.json` 的 `run_args` 改本轮参数、用 `auto_approve=false` 走无人值守审批门。

#### Scenario: 思考不冒充回答

- **WHEN** 模型只输出 reasoning 或以 tool call 结束
- **THEN** `Final answer` 不含思考文本，且明确标注没有最终回答

#### Scenario: 重复运行可看方差

- **WHEN** 用 `--repeat 3` 跑同一任务
- **THEN** 产出三次独立报告与一份含 `success_rate`、`mean`、`std` 的汇总

#### Scenario: 审批不可用可观测

- **WHEN** `auto_approve=false` 且进程非 tty
- **THEN** 报告记录 `approval_unavailable >= 1`，写操作不落盘
