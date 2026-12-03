# Spec Delta: eval

## ADDED Requirements

### Requirement: 真实子集适配

runner MUST 支持从 GAIA 与 τ-bench 的官方数据生成任务子集，并 MUST 把原始题目与附件放在仓库外缓存，只提交 manifest、哈希与适配脚本。每个子集任务 MUST 记录来源、split、许可证、适配差异与 `oracle` 状态；无公开 oracle 的任务 MUST 标 `oracle: absent` 并说明原因，同时仍通过 `--mode null`。GAIA 答案 MUST 按官方 normalization 精确匹配；τ-bench MUST 以最终 DB 状态与政策约束判定。子集结果 MUST 单独标注，不得与公开榜单直接比较。

#### Scenario: manifest 可复现子集

- **WHEN** 在空缓存上按 manifest 拉取并生成任务
- **THEN** 生成结果的哈希与 manifest 一致；哈希不符时拒绝运行

#### Scenario: 离线 fixture 不触网

- **WHEN** 用已缓存的 fixture 跑测试
- **THEN** 不产生任何网络请求

#### Scenario: τ-bench 判终态

- **WHEN** agent 通过 `db.py` 修改数据库后结束
- **THEN** check 以最终 DB 状态与政策约束判定，而不是看模型自述

#### Scenario: 无 oracle 仍跑 null

- **WHEN** GAIA 任务标 `oracle: absent`
- **THEN** `--mode null` 仍使 check 失败并记录原因
