# Spec Delta: memory

## MODIFIED Requirements

### Requirement: 记忆按 scope 每轮加载并留下可重放的记录

系统 SHALL 在会话开始时（第一轮装配前）各读一次项目与用户两份 `MEMORY.md`，为存在的文件各写一条
`memory/loaded`；记录 MUST 携带 `scope`、`path`、`digest`、`bytes`、`truncated` 与 `content`。
会话进行中文件内容变化、被删除或新建 MUST NOT 触发新的注入，MUST NOT 写退休记录。压缩遮蔽
（`compaction/summary.shadowed_range` 覆盖该记录）之后，系统 SHALL 重读当前文件并追加一条新的
`memory/loaded`；重读时文件不存在则 MUST NOT 写记录。`--resume` 时已有可见 `memory/loaded` 的
scope MUST NOT 重复注入；旧日志里的 `removed: true` 记录 MUST 视为未注入。渲染 MUST 转义正文里的
`</system-reminder>`。flat 模式的注入 MUST NOT 包含绝对路径；索引模式的 `content` MUST 以一行
`Memory dir: <绝对路径>` 指向 topic 目录，其余记录字段不变，payload 追加 `kind: "index"` 与 `dir`。

#### Scenario: 首轮注入两个 scope

- **WHEN** 项目根与 `$MINIHNS_HOME` 各有一份 `MEMORY.md`
- **THEN** 第一轮装配前写出两条 `memory/loaded`（项目在前、用户在后），两条都进入模型上下文

#### Scenario: 中途外部改动不重发

- **WHEN** 会话进行中有人直接改了 `MEMORY.md`
- **THEN** 不再写新的 `memory/loaded`，上下文里仍是启动时的那一份

#### Scenario: 中途删除不退休

- **WHEN** 已加载的 `MEMORY.md` 在会话中被删除
- **THEN** 不写 `removed: true` 记录，也不写新的 `memory/loaded`；上下文里的启动快照保留

#### Scenario: 中途新建不注入

- **WHEN** 会话开始时某个 scope 没有 `MEMORY.md`，会话中通过文件工具新建
- **THEN** 不写 `memory/loaded`；该 scope 在本会话保持缺席

#### Scenario: 压缩遮蔽后重发当前文件

- **WHEN** 一条 `memory/loaded` 被 `compaction/summary.shadowed_range` 覆盖，且文件当前存在
- **THEN** 下一轮装配前重读该文件并追加一条新的 `memory/loaded`，`content` 是当前正文

#### Scenario: resume 不重复注入

- **WHEN** `--resume` 打开一个已经有可见 `memory/loaded` 的会话
- **THEN** 第一轮不再追加新的 `memory/loaded`

#### Scenario: 超预算加载带 marker

- **WHEN** 手工把 `MEMORY.md` 写成超过该 scope 上限
- **THEN** `memory/loaded.truncated` 为 `true`，正文按字符截断，并带「已截断到 N 字符，用 consolidate 或 remove 删旧条目」的提示

#### Scenario: 索引模式注入目录与索引

- **WHEN** `MEMORY.md` 首行是 `<!-- mini-memory-index v1 -->`
- **THEN** `memory/loaded` 的 `content` 含索引行与 `Memory dir:` 绝对路径，payload 带 `kind: "index"` 与 `dir`，且不含任何 topic 正文

### Requirement: `memory` 工具只能在固定 scope 上读、追加、替换

系统 SHALL 提供 `memory` 工具，`action` 只能是 `add` / `replace` / `remove` / `consolidate` /
`write_topic` / `delete_topic`，`scope` 只能是 `project` / `user`；scope MUST 映射到固定路径（项目
`<发现根>/MEMORY.md`，用户 `$MINIHNS_HOME/MEMORY.md`），工具 MUST NOT 接受任意路径。`add` /
`replace` / `remove` / `consolidate` MUST 只在 flat 模式可用，索引模式 MUST 返回
`MEMORY_INDEX_MODE`；`write_topic` / `delete_topic` MUST 只在索引模式可用，flat 模式 MUST 返回
`MEMORY_INDEX_MODE`；`topic` MUST 只是 slug，MUST NOT 含路径分隔符。`add` / `replace` / `remove` 三
个动作 MUST NOT 要求先读，MUST NOT 使用 digest CAS；未读目标时 MUST NOT 返回 `WRITE_WITHOUT_READ`，
目标被外部改动时 MUST NOT 返回 `STALE_EDIT`。`add` MUST 追加非空 `content`；去掉首尾空白后的
`content` 若已作为完整行或完整块存在于当前正文，MUST 返回 `MEMORY_DUPLICATE` 且不写盘。`replace`
MUST 用 `old_string` 做精确子串匹配，恰好出现一次时 MUST 替换为 `new_string`（可为空串）；0 次 MUST
返回 `EDIT_TARGET_NOT_FOUND`，多次 MUST 返回 `EDIT_TARGET_AMBIGUOUS`。`remove` MUST 用同一匹配规则
删除 `old_string` 本身；若删除目标是整行（首尾都落在行边界），MUST 连同行尾换行一起删除，避免留下
空行；MUST NOT 整理其它空行。写入 MUST 用原子替换，不得让读者看到半份文件。
`consolidate` MUST 只作用于一个 `scope`，按需求「记忆巩固必须引用流水并经确定性校验」执行。
六个动作 MUST 都按会改动的工具处理。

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

- **WHEN** flat 下调用 `write_topic`，或索引模式下调用 `add` / `consolidate`
- **THEN** 结果是 `MEMORY_INDEX_MODE`，不写盘

### Requirement: 记忆写入受档位、审批与计划模式约束

`memory` 的六个动作 SHALL 都按会改动的工具处理：`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`
（围栏码 `SANDBOX_DENIES_WRITE`）；`approval=ask` 时 MUST 先问人；计划模式 MUST 拒绝
（`DENIED_BY_PLAN`）。工具 MUST NOT 提供只读动作。加载时超过 scope 上限的正文 SHALL 截断并带
marker（`truncated: true`），MUST NOT 省略 marker 静默截断；marker MUST 指向下一步（用 `consolidate`
或 `remove` 删除旧条目）。

#### Scenario: 只读档位拒绝写

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `add`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

#### Scenario: ask 档位先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `replace`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 计划模式拒绝记忆写入

- **WHEN** 计划模式激活时调用 `memory` 的 `remove`
- **THEN** 结果是 `DENIED_BY_PLAN`，不派发

#### Scenario: 只读档位拒绝巩固

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件与审计目录不变

#### Scenario: ask 档位巩固先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `consolidate`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`，不读日志、不写盘

#### Scenario: 计划模式拒绝巩固

- **WHEN** 计划模式激活时调用 `memory` 的 `consolidate`
- **THEN** 结果是 `DENIED_BY_PLAN`，不读日志、不写盘、不写审计

#### Scenario: 只读档位拒绝索引写入

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `write_topic`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，索引与 topic 都不变

#### Scenario: ask 档位索引写入先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `delete_topic`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`，索引与 topic 都不变

## ADDED Requirements

### Requirement: 索引模式：索引注入与 topic 按需读取

系统 SHALL 在 `MEMORY.md` 首行恰为 `<!-- mini-memory-index v1 -->` 时进入索引模式。索引行 MUST 是
`- [标题](topics/<slug>.md) — 一句话`；`slug` MUST 匹配 `^[a-z0-9][a-z0-9-]{0,47}$`，`标题` MUST
非空、单行、不超过 60 个字符且不含 `[` / `]` / `(` / `)`，一句话 MUST 非空、单行且不超过 120 个
字符。项目 topic MUST 落在 `<发现根>/.minihns/memory/topics/<slug>.md`，用户 topic MUST 落在
`$MINIHNS_HOME/memory/topics/<slug>.md`。没有 marker 时 MUST 保持 flat 模式，行为与改动前一致。

索引模式的注入 MUST 只含索引正文与 `Memory dir:` 绝对路径，MUST NOT 含任何 topic 正文。读取 topic
MUST 通过标准文件工具按该路径完成；工具 MUST NOT 提供 `memory(action="read")`。

`write_topic` MUST 要求 `topic` / `title` / `summary` / 非空 `content`；先原子写 topic，再原子写
索引；同 slug 的索引行 MUST 原位替换，多行引用同一 slug 时 MUST 合并为一行，否则 MUST 追加。
`delete_topic` MUST 先删除索引行并原子写回，再删除 topic 文件；索引里没有该 slug 时 MUST 返回
`EDIT_TARGET_NOT_FOUND`；topic 文件已不存在时 MUST 仍删除索引行并返回 `OK`。写入后的完整索引文件
（含 marker 行）MUST 不超过 scope 上限（project 2200 / user 1375 字符），单个 topic MUST 不超过
16 KiB（UTF-8 字节）；超限 MUST 返回 `MEMORY_FULL` 且不写半份。两次写入之间失败时 MUST 返回 `TOOL_IO_FAILED`，详情 MUST 说明哪一侧
已写入、哪一侧未完成；MUST NOT 尝试回滚。

#### Scenario: 索引模式启动注入

- **WHEN** `MEMORY.md` 首行带 marker，且 `topics/` 下有若干 topic 文件
- **THEN** 注入的 `content` 含索引行与 `Memory dir:`，不含任何 topic 正文

#### Scenario: 无 marker 保持 flat

- **WHEN** `MEMORY.md` 没有 marker（或 marker 不在首行）
- **THEN** 按 flat 注入全文，`memory/loaded` payload 不新增字段

#### Scenario: 新建 topic 并维护索引

- **WHEN** 索引模式调用 `write_topic(scope="project", topic="deploy", title="发布", summary="tag 触发", content="…")`
- **THEN** 结果是 `OK`，`topics/deploy.md` 写入，索引末尾追加对应一行

#### Scenario: 同 slug 覆盖

- **WHEN** 对已存在的 `deploy` 再次 `write_topic`
- **THEN** topic 文件被原子覆盖，索引中该 slug 只保留一行且原位替换

#### Scenario: 删除 topic

- **WHEN** 索引模式调用 `delete_topic` 删除存在的 slug
- **THEN** 结果是 `OK`，索引行与 topic 文件都被删除

#### Scenario: 删除不存在的 topic

- **WHEN** `delete_topic` 的 slug 不在索引里
- **THEN** 结果是 `EDIT_TARGET_NOT_FOUND`，索引与 topic 都不变

#### Scenario: topic 或索引超限

- **WHEN** `write_topic` 的 `content` 超过 16 KiB，或写入后索引超过 scope 上限
- **THEN** 结果是 `MEMORY_FULL`，索引与 topic 都不变

#### Scenario: 索引写失败

- **WHEN** topic 已写入，但索引写入失败
- **THEN** 结果是 `TOOL_IO_FAILED`，详情说明 topic 已写入而索引未更新，不回滚

#### Scenario: 按需读取 topic

- **WHEN** 模型需要索引里的详情，用 `read` 打开注入的 `Memory dir:` 下的 topic 文件
- **THEN** 读取成功并命中 topic 正文；注入本身从未包含该正文
