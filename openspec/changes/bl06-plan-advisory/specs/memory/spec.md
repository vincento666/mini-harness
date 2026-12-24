## REMOVED Requirements

### Requirement: 记忆写入受档位、审批与计划模式约束
**Reason**: A 案下计划模式不再硬拦记忆写入。原条款把「计划模式 MUST 拒绝（`DENIED_BY_PLAN`）」与档位、审批并列，留着它会与 `assistant-tools` 的新口径直接矛盾：`memory` / `memory_write_topic` 在计划模式下必须按档位与审批判定。
**Migration**: 由新增的「记忆写入受档位与审批约束」接替；`read-only` → `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`）、`approval=ask` → 先问人这两条原样保留，计划模式不再额外拒绝。判据 `test_plan_mode_blocks_memory_writes` 等三条改写为「计划模式走审批/档位」。

### Requirement: `memory_write_topic` 以窄契约承担 topic 写入
**Reason**: 原文把「参数校验」「索引维护」「档位与审批」三件事写进同一条 Requirement，正文超过 500 字符；本次要改的只是最后一句的计划模式口径，整条 MODIFIED 会触发严格校验的长度警告。拆成两条同义 Requirement，行为不变。
**Migration**: 由新增的「`memory_write_topic` 的参数与可用模式」与「`memory_write_topic` 的写入与索引维护」接替；全部 MUST 条款与 Scenario 原样保留，只把计划模式从「MUST 拒绝」改为「MUST NOT 额外拒绝」。

## ADDED Requirements

### Requirement: 记忆写入受档位与审批约束

`memory` 的五个动作与 `memory_write_topic` SHALL 都按会改动的工具处理：`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`）；`approval=ask` 时 MUST 先问人；计划模式 MUST NOT 额外拒绝（MUST NOT 返回 `DENIED_BY_PLAN`），其强制力来自档位、审批、写前必读 + CAS 与写作用域租约。工具 MUST NOT 提供只读动作。加载时超过 scope 上限的正文 SHALL 截断并带 marker（`truncated: true`），MUST NOT 省略 marker 静默截断；marker MUST 指向当前模式可用的下一步（flat 用 `consolidate` 或 `remove`，索引模式用 `delete_topic` 或收缩索引）。

#### Scenario: 只读档位拒绝写

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `add` 或 `memory_write_topic`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

#### Scenario: ask 档位先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `replace`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 计划模式不额外拒绝

- **WHEN** 计划模式激活、`approval=ask` 时调用 `memory` 的 `remove`
- **THEN** 先产生 `approval/request`，批准后写入成功；结果 MUST NOT 是 `DENIED_BY_PLAN`

#### Scenario: 只读档位拒绝巩固

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`
- **THEN** 结果是 `DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`），不读日志、不写审计

### Requirement: `memory_write_topic` 的参数与可用模式

系统 SHALL 提供独立工具 `memory_write_topic`，参数 `scope` / `topic` / `title` / `summary` / `content` MUST 全部必填、MUST NOT 有默认值，工具面 `required` MUST 同时含这五个字段。`scope` MUST 是 `project` / `user` 并映射固定路径；`topic` MUST 匹配 `^[a-z0-9][a-z0-9-]{0,47}$`；`title` MUST 非空单行且 ≤60 字符、不含 `[` / `]` / `(` / `)`；`summary` MUST 非空单行且 ≤120 字符；`content` MUST 非空且 ≤16 KiB。不合法 MUST 返回 `TOOL_ARGS_INVALID`，MUST NOT 读记忆、MUST NOT 写盘。工具 MUST 只在索引模式可用，flat 模式 MUST 返回 `MEMORY_INDEX_MODE`。

#### Scenario: schema 显式必填

- **WHEN** 读取 `memory_write_topic` 的工具 spec
- **THEN** `parameters.required` 恰为 `scope` / `topic` / `title` / `summary` / `content`
- **AND** 缺 `content` 的调用返回 `TOOL_ARGS_INVALID`，错误里点名 `content`

#### Scenario: flat 模式拒绝

- **WHEN** 没有索引 marker 时调用 `memory_write_topic`
- **THEN** 结果是 `MEMORY_INDEX_MODE`，不写盘

### Requirement: `memory_write_topic` 的写入与索引维护

`memory_write_topic` 写入 MUST 先原子写 topic，再 upsert 索引并原子写回：同 slug 的索引行 MUST 原位替换，多行引用同一 slug 时 MUST 合并为一行并保留首个位置，否则 MUST 追加。写入后的完整索引（含 marker 行）MUST 不超过 scope 上限（project 2200 / user 1375 字符），超限 MUST 返回 `MEMORY_FULL` 且不写半份。两步之间失败 MUST 返回 `TOOL_IO_FAILED`，详情 MUST 说明哪一侧已写入、哪一侧未完成，MUST NOT 回滚。MUST NOT 要求先读，MUST NOT 使用 digest CAS。写入 MUST 与其它写工具同受档位与审批约束：`read-only` MUST 拒绝为 `DENIED_BY_FENCE`，`approval=ask` MUST 先问人，计划模式 MUST NOT 额外拒绝。

#### Scenario: 新建 topic 并维护索引

- **WHEN** 索引模式调用
  `memory_write_topic(scope="project", topic="deploy", title="发布", summary="tag 触发", content="…")`
- **THEN** 结果是 `OK`，`topics/deploy.md` 写入，索引末尾追加对应一行

#### Scenario: 同 slug 覆盖

- **WHEN** 对已存在的 `deploy` 再次调用 `memory_write_topic`
- **THEN** topic 文件被原子覆盖，索引中该 slug 只保留一行且原位替换

#### Scenario: 散文里的同链接不被改写

- **WHEN** 索引行之外的一段散文或代码块里出现 `](topics/deploy.md)` 链接
- **THEN** `memory_write_topic` 只改整行索引，散文与代码块字节不变

#### Scenario: topic 或索引超限

- **WHEN** `content` 超过 16 KiB，或写入后索引超过 scope 上限
- **THEN** 结果是 `MEMORY_FULL`，索引与 topic 都不变

#### Scenario: 索引写失败

- **WHEN** topic 已写入，但索引写入失败
- **THEN** 结果是 `TOOL_IO_FAILED`，详情说明 topic 已写入而索引未更新，不回滚

#### Scenario: 只读档位拒绝

- **WHEN** `--sandbox read-only` 下调用 `memory_write_topic`
- **THEN** 结果是 `DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`），不读记忆文件、不写盘

#### Scenario: 计划模式按审批走

- **WHEN** 计划模式激活、`approval=ask` 时调用 `memory_write_topic`
- **THEN** 先产生 `approval/request`，批准后写入成功；结果 MUST NOT 是 `DENIED_BY_PLAN`
