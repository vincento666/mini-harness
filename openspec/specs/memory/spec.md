# memory Specification

## Purpose
规定跨会话记忆的最小形状：项目与用户两份 `MEMORY.md` 的加载、注入、重放与写入。记忆是**事实**层，与 `AGENTS.md` 契约（**指令**层，人写只读）分开。项目记忆锚发现根，用户记忆锚 `$MINIHNS_HOME`；每次注入必须留下可重放的 `memory/loaded`，`replay` 不读当前文件。写入只能经 `memory` 工具发生在两个固定 scope 上，受先读后写、digest CAS、8 KiB 预算与档位/审批约束。不做向量检索、自动抽取与定时巩固（MEM2 另行设计）。
## Requirements
### Requirement: 记忆按 scope 每轮加载并留下可重放的记录

系统 SHALL 在每轮装配前观察项目与用户两份 `MEMORY.md`：内容没变（digest 相等）且上一条
`memory/loaded` 仍可见时 MUST NOT 重复注入；首次出现、内容变化、或被压缩遮蔽之后 SHALL 写一条新的
`memory/loaded`。每条记录 MUST 携带 `scope`、`path`、`digest`、`bytes`、`truncated` 与进上下文的
`content`；文件被删除时 SHALL 写一条 `removed: true` 的退休记录。渲染 MUST 转义正文里的
`</system-reminder>`，且 MUST NOT 注入绝对路径。

#### Scenario: 首轮注入两个 scope

- **WHEN** 项目根与 `$MINIHNS_HOME` 各有一份 `MEMORY.md`
- **THEN** 第一轮装配前写出两条 `memory/loaded`（项目在前、用户在后），两条都进入模型上下文

#### Scenario: 没变就不重发

- **WHEN** 连续两轮之间 `MEMORY.md` 的字节内容没有变化
- **THEN** 第二轮不再写 `memory/loaded`，上下文里仍只有第一条

#### Scenario: 外部改动下一轮可见

- **WHEN** 会话进行中有人直接改了 `MEMORY.md`
- **THEN** 下一轮装配前出现新的 `memory/loaded`，`digest` 与内容都是新文件的

#### Scenario: 文件被删后退休

- **WHEN** 已加载的 `MEMORY.md` 在会话中被删除
- **THEN** 下一轮写一条 `removed: true` 的记录，内容告知「此前加载的记忆不再适用」

### Requirement: 记忆的 replay 只依赖日志

`replay`（以及任何从日志重建上下文的行为）MUST 用 `memory/loaded` 里的 `content` 重建记忆消息，
MUST NOT 读取当前 `MEMORY.md`。因此修改或删除记忆文件 MUST NOT 让既有会话的 `context/assembled`
重算失配。

#### Scenario: 改文件不影响旧会话重放

- **WHEN** 一个会话加载过 `MEMORY.md`，随后文件被改写，再对该会话执行 `replay`
- **THEN** 重算的上下文与日志里的 `context/assembled` 逐点相等

#### Scenario: resume 不重复注入

- **WHEN** `--resume` 打开一个已经有 `memory/loaded` 的会话，且文件内容未变
- **THEN** 第一轮不再追加新的 `memory/loaded`

### Requirement: `memory` 工具只能在固定 scope 上读、追加、替换

系统 SHALL 提供 `memory` 工具，`action` 为 `read` / `append` / `replace`，`scope` 只能是
`project` / `user`；scope MUST 映射到固定的两个路径，工具 MUST NOT 接受任意路径。`append` 与
`replace` MUST 要求本会话先 `read`（否则 `WRITE_WITHOUT_READ`），且文件的 digest 与读到的一致
（否则 `STALE_EDIT`）。`replace` 的 `old_string` MUST 恰好出现一次（否则 `EDIT_TARGET_NOT_FOUND` /
`EDIT_TARGET_AMBIGUOUS`）。写入结果超过 **8192 字节**时 MUST 拒绝并返回 `MEMORY_FULL`，不得写半份。
写入 MUST 用原子替换，不得让读者看到半份文件。

#### Scenario: 没读就写被拒

- **WHEN** 模型直接调用 `memory(action="append", scope="project", content="…")` 而本会话没读过
- **THEN** 结果是 `WRITE_WITHOUT_READ`，文件不变

#### Scenario: 读后文件被外部改

- **WHEN** 模型 `read` 之后，文件被别人改写，再调用 `append`
- **THEN** 结果是 `STALE_EDIT`，提示重新读取，文件不被覆盖

#### Scenario: 超预算写入被拒

- **WHEN** 一次 `append` 会让文件超过 8192 字节
- **THEN** 结果是 `MEMORY_FULL`，文件保持写入前的字节

#### Scenario: 只能写两个固定文件

- **WHEN** 模型尝试用 `memory` 指定其他路径
- **THEN** 工具没有这样的参数；`scope` 之外的取值在参数校验阶段被拒

### Requirement: 记忆写入受档位、审批与计划模式约束

`memory` 的写操作 SHALL 按会改动的工具处理：`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`）；
`approval=ask` 时 MUST 先问人；计划模式 MUST 拒绝（`DENIED_BY_PLAN`）。读操作（`read` 与 `search`）MUST NOT
触发审批。加载时超过预算的正文 SHALL 截断并带 marker（`truncated: true`），MUST NOT 省略 marker
静默截断；marker MUST 指向下一步（`search` 定位或 `read` 取全文）。

#### Scenario: 只读档位拒绝写

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `append`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

#### Scenario: 只读档位允许检索

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `search`
- **THEN** 结果是 `OK`，不发生围栏拒绝

#### Scenario: ask 档位先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `replace`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 计划模式拒绝记忆写入

- **WHEN** 计划模式激活时调用 `memory` 的 `append`
- **THEN** 结果是 `DENIED_BY_PLAN`，不派发

#### Scenario: 计划模式允许检索

- **WHEN** 计划模式激活时调用 `memory` 的 `search`
- **THEN** 结果是 `OK`

#### Scenario: 超预算加载带 marker

- **WHEN** 手工把 `MEMORY.md` 写成超过 8192 字节
- **THEN** `memory/loaded` 的 `truncated` 为 `true`，上下文里的正文带
  「truncated … to 8192 bytes」与「用 search 定位 / read 取全文」的下一步提示

### Requirement: 记忆可按行检索

系统 SHALL 提供 `memory(action="search")`：对指定 scope 的正文做大小写不敏感的子串匹配，按行返回
`行号: 原文`（行号从 1 开始）。结果 MUST 限制在 **4096 字节**以内，超出 SHALL 截断并提示
缩小 query。`query` MUST 非空；工具 MUST NOT 支持正则。`search` MUST 是只读操作：
`read-only` 档位与计划模式 MUST 放行；MUST NOT 更新 `last_read`，因此 MUST NOT 满足 `append` /
`replace` 的先读要求。

#### Scenario: 按行定位

- **WHEN** 正文有三行，第二行含 `pnpm`，调用 `memory(action="search", query="pnpm")`
- **THEN** 结果包含 `2: ` 开头的匹配行，且不返回整份文件

#### Scenario: 大小写不敏感

- **WHEN** 正文含 `PNPM`，查询 `pnpm`
- **THEN** 该行仍被命中

#### Scenario: 结果有上限

- **WHEN** 正文有 100 行都含同一个词
- **THEN** 最多返回 4096 字节，并带「结果已截断」提示

#### Scenario: search 不能替代 read

- **WHEN** 本会话只调用过 `search`，随后直接 `append`
- **THEN** 结果是 `WRITE_WITHOUT_READ`，文件不变

#### Scenario: 空 query 被拒

- **WHEN** 调用 `memory(action="search", query="")`
- **THEN** 参数校验失败，不派发工具

### Requirement: 完全相同的追加被拒

`append` MUST 在写入前检查：去掉首尾空白后的 `content` 若已作为完整行或完整块存在于当前正文，
MUST 返回 `MEMORY_DUPLICATE`，MUST NOT 写盘，MUST NOT 改变 `last_read`。检查 MUST 是精确匹配，
不做语义相似、大小写折叠或空白折叠。

#### Scenario: 重复追加被拒

- **WHEN** 正文已有 `- 项目用 pnpm`，再次 `append` 同一行
- **THEN** 结果是 `MEMORY_DUPLICATE`，文件字节不变

#### Scenario: 改述不被误杀

- **WHEN** 正文已有 `- 项目用 pnpm`，`append` 一行 `- 包管理器是 pnpm`
- **THEN** 写入成功（精确匹配不命中）

### Requirement: 写入与读取暴露预算压力

成功写入的结果 MUST 包含 `N/8192 字节（P%）`；`P >= 80` 时 MUST 追加「接近上限，先合并或删除旧条目」
的提示。`read` 返回的正文超过 8192 字节时 MUST 追加提示：注入只含前 8192 字节，可用 `search` 定位。
`MEMORY_FULL` 的拒绝语义不变。

#### Scenario: 80% 提示

- **WHEN** 一次 `append` 后文件达到 8192 字节的 80% 以上
- **THEN** 结果是 `OK`，正文含百分比与「接近上限」提示

#### Scenario: 超预算读取提示

- **WHEN** `read` 一个 9000 字节的文件
- **THEN** 正文末尾含「注入只含前 8192 字节，可用 search 定位」

