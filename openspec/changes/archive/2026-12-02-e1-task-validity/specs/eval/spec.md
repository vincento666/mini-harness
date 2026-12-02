# Spec Delta: eval

## ADDED Requirements

### Requirement: 任务有效性验证

每个任务 MUST 提供 `oracle/solve.py`，并在隔离工作区执行后让 `check.py` 通过；runner MUST 支持 `--mode null`（不调模型、不调工具）并让 `check.py` 失败。runner MUST 支持 `--validate-tasks` 产出 `validation.json`，逐任务记录 oracle / null 退出码与任务 digest。`meta.json` MUST 记录 `version`；任务 digest MUST 由 runner 在运行时对 `prompt.md`、`workspace/` 与 `check.py` 按路径排序计算，写入 `validation.json` 与报告，不落 `meta.json`；`--compare` 在两侧 digest 不同时 MUST 拒绝并退出非 0。

#### Scenario: oracle 可解

- **WHEN** 运行 `--validate-tasks`
- **THEN** 每个任务的 `oracle/solve.py` 退出 0 且随后 `check.py` 退出 0

#### Scenario: null 不通过

- **WHEN** 以 `--mode null` 跑任一任务
- **THEN** `check.py` 退出非 0，且 `validation.json` 记录该任务 `null` 未通过

#### Scenario: digest 变化拒绝比对

- **WHEN** 任务文件变化导致 digest 与旧报告不同
- **THEN** `--compare` 拒绝两份报告并说明 digest 不一致
