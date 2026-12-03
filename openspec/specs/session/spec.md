# session Specification

## Purpose
TBD - created by archiving change e2-component-seams. Update Purpose after archive.
## Requirements
### Requirement: 会话级组件组合与清单

会话开始前 MUST 从一组组件（`provider` / `approval` / `context` / `compaction` / `failure`）组合出 `SessionComponents`；轮循环 MUST 只经该组合装配上下文（首装配、压缩后重折、溢出重试重折三处），并只经它判定压缩与 provider 失败，不得在循环里写死这些策略。`session/start.payload.components` MUST 记录本次会话的组件清单 `[{id, version, config_hash}]`，MUST NOT 写文件路径或密钥。组合只在会话开始时发生；运行中的会话 MUST 不受后续替换影响。

#### Scenario: 默认组合与现状一致

- **WHEN** 不指定任何覆盖、用 CLI 默认审批模式开会话
- **THEN** 组件清单含 `context/default`、`compaction/default`、`failure/default`、`provider/<name>`、`approval/<mode>` 各一条，且 `version` 与 `config_hash` 稳定；host 与子会话的 `approval` id 分别反映 `host` 门与 `unavailable` 门
- **AND** 同一输入的模型请求、停止理由与事件序列与改动前逐点一致

#### Scenario: 替换 ContextPolicy 改变装配

- **WHEN** 测试注入一个在装配后追加一条哨兵 user 消息的 `ContextPolicy`
- **THEN** `context/assembled` 记录的消息里出现该哨兵，下一次 `model/request` 的上下文与该记录一致
- **AND** `turn_loop.py` 不含该 fake 的分支

#### Scenario: 替换 CompactionPolicy 改变压缩

- **WHEN** 测试注入一个 `shadowed_range` 恒为 `None` 的 `CompactionPolicy`
- **THEN** 越线时不再写 `compaction/summary`，按现有语义走向 `CONTEXT_WINDOW_EXCEEDED`

#### Scenario: 替换 FailurePolicy 改变重试

- **WHEN** 测试注入一个把 provider 上下文超限判为非超限的 `FailurePolicy`
- **THEN** 不再触发请求级压缩重试，直接按 provider 失败收尾

#### Scenario: 同一进程两套组件互不影响

- **WHEN** 同一进程先用 fake 组合开会话 A，再用默认组合开会话 B，然后让 A 再跑一轮
- **THEN** 两份 `session/start.payload.components` 不同
- **AND** A 的第二轮仍在 `context/assembled` 里带 fake 追加的哨兵，B 的所有轮都不带

