# memory Specification

## Purpose
规定跨会话记忆的最小形状：项目与用户两份 `MEMORY.md` 的加载、注入、重放与写入。记忆是**事实**层，与 `AGENTS.md` 契约（**指令**层，人写只读）分开。项目记忆锚发现根，用户记忆锚 `$MINIHNS_HOME`；每次注入必须留下可重放的 `memory/loaded`，`replay` 不读当前文件。写入只能经 `memory` 工具发生在两个固定 scope 上，受先读后写、digest CAS、8 KiB 预算与档位/审批约束。不做向量检索、自动抽取与定时巩固（MEM2 另行设计）。
## Requirements
### Requirement: 记忆按 scope 每轮加载并留下可重放的记录

系统 SHALL 在会话开始时（第一轮装配前）各读一次项目与用户两份 `MEMORY.md`，为存在的文件各写一条
`memory/loaded`；记录 MUST 携带 `scope`、`path`、`digest`、`bytes`、`truncated` 与 `content`。
会话进行中文件内容变化、被删除或新建 MUST NOT 触发新的注入，MUST NOT 写退休记录。压缩遮蔽
（`compaction/summary.shadowed_range` 覆盖该记录）之后，系统 SHALL 重读当前文件并追加一条新的
`memory/loaded`；重读时文件不存在则 MUST NOT 写记录。`--resume` 时已有可见 `memory/loaded` 的
scope MUST NOT 重复注入；旧日志里的 `removed: true` 记录 MUST 视为未注入。渲染 MUST 转义正文里的
`</system-reminder>`，且 MUST NOT 注入绝对路径。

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
- **THEN** `memory/loaded.truncated` 为 `true`，正文按字符截断，并带「已截断到 N 字符，用 remove 删旧条目」的提示

### Requirement: 记忆的 replay 只依赖日志

`replay`（以及任何从日志重建上下文的行为）MUST 用 `memory/loaded` 里的 `content` 重建记忆消息，
MUST NOT 读取当前 `MEMORY.md`。因此修改或删除记忆文件 MUST NOT 让既有会话的 `context/assembled`
重算失配。

#### Scenario: 改文件不影响旧会话重放

- **WHEN** 一个会话加载过 `MEMORY.md`，随后文件被改写，再对该会话执行 `replay`
- **THEN** 重算的上下文与日志里的 `context/assembled` 逐点相等

### Requirement: `memory` 工具只能在固定 scope 上读、追加、替换

系统 SHALL 提供 `memory` 工具，`action` 只能是 `add` / `replace` / `remove` / `consolidate`，`scope`
只能是 `project` / `user`；scope MUST 映射到固定路径（项目 `<发现根>/MEMORY.md`，用户
`$MINIHNS_HOME/MEMORY.md`），工具 MUST NOT 接受任意路径或 `topic`。`add` / `replace` / `remove` 三
个动作 MUST NOT 要求先读，MUST NOT 使用 digest CAS；未读目标时 MUST NOT 返回 `WRITE_WITHOUT_READ`，
目标被外部改动时 MUST NOT 返回 `STALE_EDIT`。`add` MUST 追加非空 `content`；去掉首尾空白后的
`content` 若已作为完整行或完整块存在于当前正文，MUST 返回 `MEMORY_DUPLICATE` 且不写盘。`replace`
MUST 用 `old_string` 做精确子串匹配，恰好出现一次时 MUST 替换为 `new_string`（可为空串）；0 次 MUST
返回 `EDIT_TARGET_NOT_FOUND`，多次 MUST 返回 `EDIT_TARGET_AMBIGUOUS`。`remove` MUST 用同一匹配规则
删除 `old_string` 本身；若删除目标是整行（首尾都落在行边界），MUST 连同行尾换行一起删除，避免留下
空行；MUST NOT 整理其它空行。写入 MUST 用原子替换，不得让读者看到半份文件。
`consolidate` MUST 只作用于一个 `scope`，按需求「记忆巩固必须引用流水并经确定性校验」执行。
四个动作 MUST 都按会改动的工具处理。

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

- **WHEN** 模型尝试用 `memory` 指定其他路径或 `topic`
- **THEN** 工具没有路径参数；`scope` 之外的取值或未知 action 在参数校验阶段被拒

### Requirement: 记忆写入受档位、审批与计划模式约束

`memory` 的四个动作 SHALL 都按会改动的工具处理：`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`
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

### Requirement: 完全相同的追加被拒

`add` MUST 在写入前检查：去掉首尾空白后的 `content` 若已作为完整行或完整块存在于当前正文，
MUST 返回 `MEMORY_DUPLICATE`，MUST NOT 写盘。检查 MUST 是精确匹配，不做语义相似、大小写折叠或
空白折叠。

#### Scenario: 改述不被误杀

- **WHEN** 正文已有 `- 项目用 pnpm`，`add` 一行 `- 包管理器是 pnpm`
- **THEN** 写入成功（精确匹配不命中）

### Requirement: 写入与读取暴露预算压力

成功写入的结果 MUST 包含 `N/<上限> 字符（P%）`，`P >= 80` 时 MUST 追加「接近上限，先 consolidate
或 remove 旧条目」的提示。project 上限 MUST 为 **2200 字符**，user 上限 MUST 为 **1375 字符**，按
Unicode 码点计数。写入结果超过对应 scope 上限时 MUST 返回 `MEMORY_FULL`，不得写半份；`remove` 的
缩短写入 MUST 允许在仍超限时继续收缩；`consolidate` 的最终正文若不超限，或原文已超限而最终正文更
短，MUST 允许写入。加载超过上限的正文 MUST 按字符截断到上限并置 `truncated: true`；`bytes` 仍记
截断后正文的 UTF-8 字节数。

#### Scenario: 80% 提示

- **WHEN** 一次 `add` 后目标达到其上限的 80% 以上
- **THEN** 结果是 `OK`，正文含百分比与「接近上限」提示，并提示先 consolidate 或 remove

#### Scenario: 超预算写入被拒

- **WHEN** 一次 `add` 会让 project `MEMORY.md` 超过 2200 字符
- **THEN** 结果是 `MEMORY_FULL`，文件保持写入前的字节

#### Scenario: 用户上限更短

- **WHEN** `add` 让 user `MEMORY.md` 达到 1376 字符
- **THEN** 结果是 `MEMORY_FULL`，文件不变

#### Scenario: 超限文件可被巩固收缩

- **WHEN** `MEMORY.md` 已被外部写成超过上限，`consolidate` 的最终正文比原文短但仍超过上限
- **THEN** 结果是 `OK`，写入收缩后的正文

### Requirement: 记忆巩固必须引用流水并经确定性校验

系统 SHALL 允许 `memory(action="consolidate")` 在一个 `scope` 上提交 `operations`（1–32 项）。每个
operation MUST 是 `add` / `replace` / `remove` 之一，并 MUST 携带 `evidence` 与非空 `reason`。
`evidence` MUST 是去掉首尾空白后不少于 12 个 Unicode 码点的原文摘录。

校验 MUST 同时读当前 scope 的记忆正文与**当前会话**日志（`env.log.path`）：摘录 MUST 在
`user/message` 的 `content` 与 `tool/result` 的 `content` 里**恰好出现一次**；0 次或多次 MUST 拒绝。
`model/response` 的正文 MUST NOT 计入证据池，防止模型先自述再引用。工具 MUST NOT 读当前会话日志
之外的任何日志，MUST NOT 接受路径或 session id 参数。`add` 的重复检查、`replace` / `remove` 的唯一
子串匹配 MUST 在记忆正文上按与逐条动作相同的规则完成。当前会话日志不存在、不可读或含坏行时 MUST
返回 `TOOL_IO_FAILED` 且整批不写。

证据与操作校验 MUST 在任何写入之前完成；任一项不合法 MUST 整批拒绝并返回
`MEMORY_CONSOLIDATION_REJECTED`，详情 MUST 带 1-based 操作序号，MUST NOT 写盘、MUST NOT 写审计。
证据全部合法后，操作 MUST 按给定顺序套用；任一操作失败（重复 `add`、`replace` 目标 0 次或多次、
`remove` 目标 0 次或多次）MUST 整批拒绝，文件字节 MUST 不变。全部成功但最终正文与原文相同 MUST 返回
`OK`，MUST NOT 写盘、MUST NOT 写审计。最终正文超过 scope 上限且不属于「原文已超限且最终更短」MUST
返回 `MEMORY_FULL`，MUST NOT 写盘、MUST NOT 写审计。

写入成功后，系统 MUST 向 `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 追加一行审计记录，
字段 MUST 包含 `schema_version`、`ts`、`session_id`、`scope`、`before_digest`、`after_digest`、
`sources`、`operations`；`operations` MUST 保留每项的 `action` / `evidence` / `reason` 与对应正文
字段。追加 MUST 使用 `O_APPEND` 语义并 `fsync`。审计追加失败 MUST 返回 `TOOL_IO_FAILED`，详情 MUST
说明记忆已写入而审计失败。审计文件 MUST NOT 进入会话日志、注入、折叠或 `replay`。

#### Scenario: 成功巩固纠正矛盾并留下审计

- **WHEN** 项目记忆里有相互矛盾的两行，`consolidate` 提交一条 `replace` 与一条 `remove`，两项都引用当前会话日志里真实出现过且各只出现一次的原文摘录
- **THEN** 结果是 `OK`，文件只剩纠正后的内容
- **AND** `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 多出一行，含两个 `sources` 与两项带 `reason` 的 `operations`，前后 digest 与文件变化一致

#### Scenario: 伪造引用整批被拒

- **WHEN** 某项 `evidence` 在当前会话日志里出现 0 次，或只有空白差异
- **THEN** 结果是 `MEMORY_CONSOLIDATION_REJECTED`，详情带该项序号，文件字节不变，审计文件不新增

#### Scenario: 摘录过短或多次命中被拒

- **WHEN** 某项 `evidence` 少于 12 个码点，或在日志的多个位置出现
- **THEN** 结果是 `MEMORY_CONSOLIDATION_REJECTED`，文件字节不变，审计文件不新增

#### Scenario: 模型自述不可引用

- **WHEN** 某项 `evidence` 只出现在本步（或以往的）`model/response` 正文里
- **THEN** 结果是 `MEMORY_CONSOLIDATION_REJECTED`，文件字节不变，审计文件不新增

#### Scenario: compaction 摘要不可引用

- **WHEN** `evidence` 只出现在 `model/response` 且该记录 `purpose == "compaction"` 的摘要里
- **THEN** 结果是 `MEMORY_CONSOLIDATION_REJECTED`，文件字节不变

#### Scenario: 操作失败整批不写

- **WHEN** 第 2 项 `replace` 的 `old_string` 在记忆正文里出现 0 次（或重复 `add` 已存在的行）
- **THEN** 结果是 `MEMORY_CONSOLIDATION_REJECTED`，详情指向第 2 项，第 1 项的效果 MUST NOT 落盘，审计文件不新增

#### Scenario: 日志不可读

- **WHEN** 当前会话日志缺失、含坏行或 schema 不受支持
- **THEN** 结果是 `TOOL_IO_FAILED`，整批不写，审计文件不新增

#### Scenario: 超预算不写

- **WHEN** 整批应用后的正文超过该 scope 上限，且不属于「原文已超限且最终更短」
- **THEN** 结果是 `MEMORY_FULL`，文件不变，审计文件不新增

#### Scenario: 无变化不写

- **WHEN** 操作全部合法但最终正文与原文逐字节相同
- **THEN** 结果是 `OK` 并说明未产生变化，文件与审计文件都不变

#### Scenario: 审计写失败

- **WHEN** 批量应用成功并已写入记忆，但 `consolidations/` 不可写
- **THEN** 结果是 `TOOL_IO_FAILED`，详情说明记忆已写入而审计失败；记忆文件保留新内容

#### Scenario: 操作数与参数互斥

- **WHEN** `operations` 为空数组或超过 32 项，或 `consolidate` 同时带了 `content`，或逐条动作带了 `operations`，或 `reason` 为空白
- **THEN** 参数校验失败，结果是 `TOOL_ARGS_INVALID`，不读日志、不写盘

#### Scenario: 默认路径零副作用

- **WHEN** 只用逐条 `add` / `replace` / `remove`
- **THEN** 不读会话日志、不创建 `consolidations/`，文件字节与事件序列与改动前一致

