# Spec Delta: memory

## ADDED Requirements

### Requirement: `memory_write_topic` 以窄契约承担 topic 写入

系统 SHALL 提供独立工具 `memory_write_topic`，参数 `scope` / `topic` / `title` / `summary` / `content`
MUST 全部必填，MUST NOT 有默认值；工具面（JSON schema）的 `required` MUST 同时包含这五个字段。
`scope` MUST 只能是 `project` / `user` 并映射到固定路径；`topic` MUST 只是 slug，MUST 匹配
`^[a-z0-9][a-z0-9-]{0,47}$`；`title` MUST 非空、单行、不超过 60 个字符且不含 `[` / `]` / `(` / `)`；
`summary` MUST 非空、单行且不超过 120 个字符；`content` MUST 非空且不超过 16 KiB（UTF-8 字节）。
任一字段缺失或不合法 MUST 返回 `TOOL_ARGS_INVALID`，且 MUST NOT 读记忆文件、MUST NOT 写盘。

`memory_write_topic` MUST 只在索引模式可用；flat 模式 MUST 返回 `MEMORY_INDEX_MODE`，详情 MUST 说明
当前模式与应改用的动作。写入 MUST 先原子写 topic，再 upsert 索引并原子写回：同 slug 的索引行 MUST
原位替换，多行引用同一 slug 时 MUST 合并为一行并保留首个位置，否则 MUST 追加。写入后的完整索引文件
（含 marker 行）MUST 不超过 scope 上限（project 2200 / user 1375 字符）；超限 MUST 返回
`MEMORY_FULL` 且不写半份。两次写入之间失败时 MUST 返回 `TOOL_IO_FAILED`，详情 MUST 说明哪一侧已写入、
哪一侧未完成；MUST NOT 尝试回滚。MUST NOT 要求先读，MUST NOT 使用 digest CAS。

`memory_write_topic` MUST 与其他写工具同受档位、审批与计划模式约束：`read-only` MUST 拒绝为
`DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`）；`approval=ask` MUST 先问人；计划模式 MUST 拒绝
（`DENIED_BY_PLAN`）。

#### Scenario: schema 显式必填

- **WHEN** 读取 `memory_write_topic` 的工具 spec
- **THEN** `parameters.required` 恰为 `scope` / `topic` / `title` / `summary` / `content`
- **AND** 缺 `content` 的调用返回 `TOOL_ARGS_INVALID`，错误里点名 `content`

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

#### Scenario: flat 模式拒绝

- **WHEN** 没有索引 marker 时调用 `memory_write_topic`
- **THEN** 结果是 `MEMORY_INDEX_MODE`，不写盘

#### Scenario: 只读档位拒绝

- **WHEN** `--sandbox read-only` 下调用 `memory_write_topic`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

## MODIFIED Requirements

### Requirement: `memory` 工具只能在固定 scope 上读、追加、替换

系统 SHALL 提供 `memory` 工具，`action` 只能是 `add` / `replace` / `remove` / `consolidate` /
`delete_topic`，`scope` 只能是 `project` / `user`；scope MUST 映射到固定路径（项目
`<发现根>/MEMORY.md`，用户 `$MINIHNS_HOME/MEMORY.md`），工具 MUST NOT 接受任意路径。`add` /
`replace` / `remove` / `consolidate` MUST 只在 flat 模式可用，索引模式 MUST 返回
`MEMORY_INDEX_MODE`；`delete_topic` MUST 只在索引模式可用，flat 模式 MUST 返回
`MEMORY_INDEX_MODE`；`topic` MUST 只是 slug，MUST NOT 含路径分隔符。`delete_topic` MUST 只要求
`topic`，MUST NOT 携带正文类字段或 `operations`；其余四个动作 MUST NOT 携带 `topic` / `title` /
`summary`。`MEMORY_INDEX_MODE` 的详情 MUST 说明当前模式与应改用的动作。`add` / `replace` / `remove` 三
个动作 MUST NOT 要求先读，MUST NOT 使用 digest CAS；未读目标时 MUST NOT 返回 `WRITE_WITHOUT_READ`，
目标被外部改动时 MUST NOT 返回 `STALE_EDIT`。`add` MUST 追加非空 `content`；去掉首尾空白后的
`content` 若已作为完整行或完整块存在于当前正文，MUST 返回 `MEMORY_DUPLICATE` 且不写盘。`replace`
MUST 用 `old_string` 做精确子串匹配，恰好出现一次时 MUST 替换为 `new_string`（可为空串）；0 次 MUST
返回 `EDIT_TARGET_NOT_FOUND`，多次 MUST 返回 `EDIT_TARGET_AMBIGUOUS`。`remove` MUST 用同一匹配规则
删除 `old_string` 本身；若删除目标是整行（首尾都落在行边界），MUST 连同行尾换行一起删除，避免留下
空行；MUST NOT 整理其它空行。写入 MUST 用原子替换，不得让读者看到半份文件。
`consolidate` MUST 只作用于一个 `scope`，按需求「记忆巩固必须引用流水并经确定性校验」执行。
五个动作 MUST 都按会改动的工具处理。topic 写入 MUST 由独立工具 `memory_write_topic` 承担，
`memory` MUST NOT 接受 `write_topic`。

#### Scenario: add 不需要先读

- **WHEN** 本会话没有读过 `MEMORY.md`，直接 `memory(action="add", scope="project", content="…")`
- **THEN** 结果是 `OK`，内容被追加

#### Scenario: 重复 add 被拒

- **WHEN** 正文已有 `- 项目用 pnpm`，再次 `add` 同一行
- **THEN** 结果是 `MEMORY_DUPLICATE`，文件字节不变

#### Scenario: replace 唯一命中

- **WHEN** 正文只有一处 `- 项目用 npm`，调用 `replace` 把它换成 `- 项目用 pnpm`
- **THEN** 结果是 `OK`，只替换这一处

#### Scenario: replace 找不到目标

- **WHEN** `old_string` 在正文里出现 0 次
- **THEN** 结果是 `EDIT_TARGET_NOT_FOUND`，文件不变

#### Scenario: replace 多处命中

- **WHEN** `old_string` 在正文里出现 2 次
- **THEN** 结果是 `EDIT_TARGET_AMBIGUOUS`，文件不变

#### Scenario: remove 删除整行

- **WHEN** 调用 `remove` 删除唯一出现的一行（`old_string` 可不带行尾换行）
- **THEN** 结果是 `OK`，该行连同其行尾换行被删除，不留下空行，其余字节不变

#### Scenario: 只能写固定目标

- **WHEN** 模型尝试用 `memory` 指定其他路径或非法 `topic`
- **THEN** 工具没有路径参数；`scope` 之外的取值、未知 action 或含路径分隔符的 `topic` 在参数校验阶段被拒

#### Scenario: 两种模式的动作用错

- **WHEN** flat 下调用 `memory_write_topic`，或索引模式下调用 `add` / `consolidate`
- **THEN** 结果是 `MEMORY_INDEX_MODE`，不写盘

### Requirement: 记忆写入受档位、审批与计划模式约束

`memory` 的五个动作与 `memory_write_topic` SHALL 都按会改动的工具处理：`read-only` 档位 MUST 拒绝为
`DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`）；`approval=ask` 时 MUST 先问人；计划模式 MUST 拒绝
（`DENIED_BY_PLAN`）。工具 MUST NOT 提供只读动作。加载时超过 scope 上限的正文 SHALL 截断并带
marker（`truncated: true`），MUST NOT 省略 marker 静默截断；marker MUST 指向当前模式可用的下一步
（flat 用 `consolidate` 或 `remove`，索引模式用 `delete_topic` 或收缩索引）。

#### Scenario: 只读档位拒绝写

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `add` 或 `memory_write_topic`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

#### Scenario: ask 档位先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `replace`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 计划模式拒绝记忆写入

- **WHEN** 计划模式激活时调用 `memory` 的 `remove` 或 `memory_write_topic`
- **THEN** 结果是 `DENIED_BY_PLAN`，不派发

#### Scenario: 只读档位拒绝巩固

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`

### Requirement: 索引模式：索引注入与 topic 按需读取

系统 SHALL 在 `MEMORY.md` 首行恰为 `<!-- mini-memory-index v1 -->` 时进入索引模式（首行允许一个
可选 UTF-8 BOM 与一个行尾 `\r`）。索引行 MUST 是 `- [标题](topics/<slug>.md) — 一句话`，识别 MUST
按整行匹配，MUST NOT 用裸子串；散文或代码块里出现同样链接 MUST NOT 被当成索引行。`slug` MUST 匹配
`^[a-z0-9][a-z0-9-]{0,47}$`，`标题` MUST 非空、单行、不超过 60 个字符且不含 `[` / `]` / `(` /
`)`，一句话 MUST 非空、单行且不超过 120 个字符。项目 topic MUST 落在 `<发现根>/.minihns/memory/topics/<slug>.md`，用户 topic MUST 落在
`$MINIHNS_HOME/memory/topics/<slug>.md`。没有 marker 时 MUST 保持 flat 模式，行为与改动前一致。

索引模式的**记忆正文** MUST 只含索引正文与 `Memory dir:` 绝对路径，MUST NOT 含任何 topic 正文；
`<system-reminder>` 包装、引导语与 `Memory from:` 行沿用现有渲染。读取 topic MUST 通过标准文件工具
按该路径完成；工具 MUST NOT 提供 `memory(action="read")`。

topic 写入 MUST 由 `memory_write_topic` 承担（形状见该工具的需求）。`delete_topic` MUST 先删除索引行
并原子写回，再删除 topic 文件；MUST NOT 要求先读，MUST NOT 使用 digest CAS；索引里没有该 slug 时
MUST 返回 `EDIT_TARGET_NOT_FOUND`；topic 文件已不存在时 MUST 仍删除索引行并返回 `OK`。

#### Scenario: 索引模式启动注入

- **WHEN** `MEMORY.md` 首行带 marker，且 `topics/` 下有若干 topic 文件
- **THEN** 注入的 `content` 含索引行与 `Memory dir:`，不含任何 topic 正文

#### Scenario: 无 marker 保持 flat

- **WHEN** `MEMORY.md` 没有 marker（或 marker 不在首行）
- **THEN** 按 flat 注入全文，`memory/loaded` payload 不新增字段

#### Scenario: CRLF 与 BOM 的 marker

- **WHEN** `MEMORY.md` 首行带 UTF-8 BOM 或以 `\r\n` 结尾的 marker
- **THEN** 仍进入索引模式，注入时不把 BOM / `\r` 当正文

#### Scenario: 同 slug 多行合并

- **WHEN** 索引里同一 slug 出现两行
- **THEN** `memory_write_topic` 写入后只保留一行，位置与首个出现的行相同

#### Scenario: topic 文件已缺失时删除

- **WHEN** 索引行存在但对应 topic 文件已被外部删除
- **THEN** `delete_topic` 仍删除索引行并返回 `OK`

#### Scenario: 删除 topic

- **WHEN** 索引模式调用 `delete_topic` 删除存在的 slug
- **THEN** 结果是 `OK`，索引行与 topic 文件都被删除

#### Scenario: 删除不存在的 topic

- **WHEN** `delete_topic` 的 slug 不在索引里
- **THEN** 结果是 `EDIT_TARGET_NOT_FOUND`，索引与 topic 都不变

#### Scenario: 按需读取 topic

- **WHEN** 模型需要索引里的详情，用 `read` 打开注入的 `Memory dir:` 下的 topic 文件
- **THEN** 读取成功并命中 topic 正文；注入本身从未包含该正文
