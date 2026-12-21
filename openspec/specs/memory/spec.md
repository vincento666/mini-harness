# memory Specification

## Purpose
规定跨会话记忆的最小形状：项目与用户两份 `MEMORY.md` 的加载、注入、重放与写入；首行 marker 时进入索引模式，正文下沉为 topic，按 `Memory dir` 用标准文件工具按需读取。记忆是**事实**层，与 `AGENTS.md` 契约（**指令**层，人写只读）分开。项目记忆锚发现根，用户记忆锚 `$MINIHNS_HOME`；每次注入必须留下可重放的 `memory/loaded`，`replay` 不读当前文件。写入只能经 `memory` 工具发生在两个固定 scope 上，无先读要求、无 digest CAS，受 2200 / 1375 字符索引预算、16 KiB 单 topic 预算与档位/审批约束。不做 lint、split、自动抽取与向量检索。
## Requirements
### Requirement: 记忆按 scope 每轮加载并留下可重放的记录

系统 SHALL 在会话开始时（第一轮装配前）各读一次项目与用户两份 `MEMORY.md`，为存在的文件各写一条
`memory/loaded`；记录 MUST 携带 `scope`、`path`、`digest`、`bytes`、`truncated` 与 `content`。
会话进行中文件内容变化、被删除或新建 MUST NOT 触发新的注入，MUST NOT 写退休记录。压缩遮蔽
（`compaction/summary.shadowed_range` 覆盖该记录）之后，系统 SHALL 重读当前文件并追加一条新的
`memory/loaded`；重读时文件不存在则 MUST NOT 写记录。`--resume` 时已有可见 `memory/loaded` 的
scope MUST NOT 重复注入；旧日志里的 `removed: true` 记录 MUST 视为未注入。渲染 MUST 转义正文里的
`</system-reminder>`。flat 模式的注入 MUST NOT 包含绝对路径；索引模式 MUST 在记忆正文末尾加一行
`Memory dir: <绝对路径>` 指向 topic 目录，该行 MUST 与正文走同一转义，其余记录字段不变，payload
追加 `kind: "index"` 与 `dir`。marker 比较 MUST 允许一个可选 UTF-8 BOM 与一个行尾 `\r`。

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
- **THEN** `memory/loaded.truncated` 为 `true`，正文按字符截断；flat 提示「用 consolidate 或 remove 删旧条目」，索引模式提示「用 delete_topic 或收缩索引」

#### Scenario: 索引模式注入目录与索引

- **WHEN** `MEMORY.md` 首行是 `<!-- mini-memory-index v1 -->`
- **THEN** `memory/loaded` 的 `content` 含索引行与 `Memory dir:` 绝对路径，payload 带 `kind: "index"` 与 `dir`，且不含任何 topic 正文

### Requirement: 记忆的 replay 只依赖日志

`replay`（以及任何从日志重建上下文的行为）MUST 用 `memory/loaded` 里的 `content` 重建记忆消息，
MUST NOT 读取当前 `MEMORY.md`。因此修改或删除记忆文件 MUST NOT 让既有会话的 `context/assembled`
重算失配。

#### Scenario: 改文件不影响旧会话重放

- **WHEN** 一个会话加载过 `MEMORY.md`，随后文件被改写，再对该会话执行 `replay`
- **THEN** 重算的上下文与日志里的 `context/assembled` 逐点相等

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
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，记忆文件不变

### Requirement: 完全相同的追加被拒

`add` MUST 在写入前检查：去掉首尾空白后的 `content` 若已作为完整行或完整块存在于当前正文，
MUST 返回 `MEMORY_DUPLICATE`，MUST NOT 写盘。检查 MUST 是精确匹配，不做语义相似、大小写折叠或
空白折叠。

#### Scenario: 改述不被误杀

- **WHEN** 正文已有 `- 项目用 pnpm`，`add` 一行 `- 包管理器是 pnpm`
- **THEN** 写入成功（精确匹配不命中）

### Requirement: 写入与读取暴露预算压力

成功写入的结果 MUST 包含 `N/<上限> 字符（P%）`，`P >= 80` 时 MUST 追加按模式可用的下一步提示：
flat 为「先 consolidate 或 remove 旧条目」，索引模式为「先 delete_topic 或收缩索引」。project 上限
MUST 为 **2200 字符**，user 上限 MUST 为 **1375 字符**，按 Unicode 码点计数；索引模式的预算 MUST
计入 marker 行。写入结果超过对应 scope 上限时 MUST 返回 `MEMORY_FULL`，不得写半份；`remove` 的缩短
写入 MUST 允许在仍超限时继续收缩；`consolidate` 的最终正文若不超限，或原文已超限而最终正文更短，
MUST 允许写入。加载超过上限的正文 MUST 按字符截断到上限并置 `truncated: true`；`bytes` 仍记截断后
正文的 UTF-8 字节数。

#### Scenario: 80% 提示

- **WHEN** 一次 `add` 后 flat 目标达到其上限的 80% 以上
- **THEN** 结果是 `OK`，正文含百分比与「接近上限」提示，并提示先 consolidate 或 remove

#### Scenario: 索引模式 80% 提示

- **WHEN** 索引模式写入后索引达到 scope 上限的 80% 以上
- **THEN** 结果是 `OK`，提示先 delete_topic 或收缩索引，不提示 consolidate / remove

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

系统 SHALL 允许 `memory(action="consolidate")` **在 flat 模式下** 在一个 `scope` 上提交
`operations`（1–32 项）；索引模式 MUST 返回 `MEMORY_INDEX_MODE`，不读日志、不写盘。每个 operation
MUST 是 `add` / `replace` / `remove` 之一，并 MUST 携带 `evidence` 与非空 `reason`。`evidence` MUST
是去掉首尾空白后不少于 12 个 Unicode 码点的原文摘录。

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

- **WHEN** flat 项目记忆里有相互矛盾的两行，`consolidate` 提交一条 `replace` 与一条 `remove`，两项都引用当前会话日志里真实出现过且各只出现一次的原文摘录
- **THEN** 结果是 `OK`，文件只剩纠正后的内容
- **AND** `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 多出一行，含两个 `sources` 与两项带 `reason` 的 `operations`，前后 digest 与文件变化一致

#### Scenario: 索引模式拒绝巩固

- **WHEN** 索引模式下调用 `consolidate`
- **THEN** 结果是 `MEMORY_INDEX_MODE`，不读会话日志、不写盘、不写审计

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

### Requirement: 会话流水召回只在本项目内、默认关闭且脱敏

系统 SHALL 提供一个只读的 `recall` 工具，但**仅在**配置 `[memory] recall = true` 时注册；默认 `false` 时该工具 MUST NOT 出现在模型工具面，也 MUST NOT 出现在 `session/start.payload.tools`。配置形状不合法（未知键、非 bool）MUST 使启动失败（见 `config-layering`），且不创建会话日志。

`recall` 的参数是 `query` 与 `limit`。`query` MUST 去掉首尾空白、**不做内部空白折叠**，长度 MUST 在 1–200 个 Unicode 码点之间，按空白切出的片段数 MUST ≤ 20，MUST NOT 含 NUL（`\x00`）；`limit` MUST 是整数，默认 **5**，允许 `[1, 20]`，越界 MUST 拒绝而 MUST NOT 静默 clamp。任一不合法 MUST 返回 `TOOL_ARGS_INVALID`，且 MUST NOT 读任何日志。

检索范围 MUST 同时满足三条：① 只扫当前会话的日志目录（`session.log.path` 的父目录）；② 只扫 `session/start.payload.project_root`（按路径 `resolve()` 后）与本次会话项目锚相等的日志；③ MUST NOT 扫当前会话自己的日志。当前项目锚 MUST 取 `settings.discovery_workspace`；它为 `None` 时 MUST 直接不命中，MUST NOT 回落用 `workspace`。缺少 `project_root` 的旧日志 MUST 跳过并计数，MUST NOT 回落用 `session/start.workspace` 代替——默认模式下 `workspace` 是每会话目录，不能当项目锚。`project_root` MUST 是发现根的绝对路径，只在发现根存在时写入：默认模式是启动目录，显式 `--workspace` 时是该目录；MUST NOT 从 `workspace` 推导。**「项目」在本规格里就是发现根**，不是 git root。`project_root` MUST 由所有入口与子会话写入，子会话 MUST 继承父会话的值。

可召回的正文 MUST 只来自日志记录的 `payload.content` 字符串，记录类型限 `user/message`、`tool/result`、`model/response`；`compaction/summary` 是另一种记录类型、正文在 `summary` 字段，本轮 MUST NOT 召回；被它遮蔽的原始记录仍在日志里，照常参与。`user/message` 的所有来源（含技能目录、工作区契约、goal 轮次等注入消息）都按同一规则参与，本轮 MUST NOT 按 `source` 过滤。匹配 MUST 是字面、大小写不敏感、空白弹性（查询内部空白按 `\s+` 匹配），MUST NOT 解释正则、词干或 FTS 语法。结果 MUST 按 `ts` 倒序（naive 时间按 UTC，坏时间置后），再按 `session_id` 升序与 `seq` 倒序，取前 `limit` 条。

**脱敏 MUST 先作用于整条候选正文，再取片段**；MUST NOT 先截片段再脱敏。每条命中 MUST 含 `session_id#seq`、记录类型、`ts` 与片段；片段 MUST 先做空白折叠、去首尾空白，再截到 **200** 个 Unicode 码点。脱敏 MUST 至少覆盖：`sk-` 风格密钥、`api_key` / `secret` / `token` / `password` 键值对、`Bearer` 令牌、AWS `AKIA` 标识、GitHub `gh[pousr]_` 令牌、PEM 私钥块；替换为 `[REDACTED]`。截断 MUST NOT 切断 `[REDACTED]` 标记。若查询词只出现在被脱敏的密钥里，脱敏后查不到，MUST NOT 命中，MUST NOT 用原始偏移回退。脱敏 MUST 只作用于返回片段，MUST NOT 改写任何日志文件或既有记录；脱敏是 best-effort，工具描述 MUST 说明它只尽量覆盖已知形状。

没有命中或会话目录不存在时 MUST 返回 `OK 没有命中（扫描 N 份会话）`（`N` 为实际扫描份数）；单份日志坏行、所需字段缺失或读取失败 MUST 跳过该份并计数，MUST NOT 中断整次检索；`schema_version` 与当前值不同但 `type` / `seq` / `ts` / `payload.content` 仍可读出时 MUST 照常召回。会话目录存在但整体读不动 MUST 返回 `TOOL_IO_FAILED`。

`recall` MUST 是只读：`mutates()` 为假，MUST NOT 触发审批、MUST NOT 触发围栏写轴，计划模式 MUST NOT 拒绝。一次调用最多扫描 **200** 份日志（按文件 mtime 倒序），超出的份数 MUST 跳过并计数。

#### Scenario: 默认关闭时模型看不到工具

- **WHEN** 配置文件没有 `[memory]` 段或写 `recall = false`，会话正常开始
- **THEN** `session/start.payload.tools` 不含 `recall`，模型工具面也没有它；调用它得到 `UNKNOWN_TOOL`

#### Scenario: 开启后命中同项目历史

- **WHEN** 配置 `[memory] recall = true`；不传 `--workspace` 开会话；会话目录里有同项目旧会话，其中一条 `user/message` 含「发布用 tag 触发」
- **THEN** 结果以 `OK` 开头，恰含一条 `session_id#seq [user/message] …`，片段含「发布用 tag 触发」

#### Scenario: 其它项目的日志一条都不返回

- **WHEN** 同目录里有一份 `project_root` 指向另一个项目的会话，其正文含本项目查询词
- **THEN** 该会话的 `session_id` 与独有字符串一次都不出现在结果里，计数里记为「其它项目」

#### Scenario: 旧日志没有项目锚

- **WHEN** 一份旧日志的 `session/start` 没有 `project_root` 字段
- **THEN** 该日志被跳过并计数，结果不来自它

#### Scenario: 当前会话不召回

- **WHEN** 当前会话自己的日志里有查询词
- **THEN** 结果不包含当前 `session_id`，计数里记为「当前会话」

#### Scenario: 三种记录类型都可召回

- **WHEN** `user/message`、`tool/result`、`model/response` 各有一条含查询词，另一条 `tool/call` 也含同样文本
- **THEN** 前三条按规则命中，`tool/call` 不被召回

#### Scenario: 片段上限与脱敏

- **WHEN** 命中处附近有 `sk-abcdefghijklmnop1234` 且原文片段超过 200 码点
- **THEN** 返回片段 ≤ 200 码点、含 `[REDACTED]`、不含原密钥；日志文件字节不变

#### Scenario: 跨边界密钥也被脱敏

- **WHEN** 密钥起点落在片段窗口之前，或 PEM 私钥块长度超过 200 码点
- **THEN** 返回片段不含密钥的任何可识别片段；完整落在窗口内的标记保留为 `[REDACTED]`，被窗口边界切到的标记残片整体去掉（不要求出现完整标记）

#### Scenario: 密钥不可被检索捞出

- **WHEN** 查询词只出现在某条记录的 `sk-` 密钥里
- **THEN** 结果不命中该记录

#### Scenario: 坏日志不拖垮整次检索

- **WHEN** 会话目录里一份日志含坏 JSON 行，另一份同项目日志有正常命中
- **THEN** 结果仍是 `OK`，返回正常那份的命中，坏的那份计入「不可读」

#### Scenario: 旧 schema 的字段还在仍可召回

- **WHEN** 一份日志的 `schema_version` 与当前值不同，但 `type` / `seq` / `ts` / `payload.content` 都在
- **THEN** 该日志照常参与召回，不被当成坏日志

#### Scenario: 参数边界

- **WHEN** `query` 为空、超过 200 码点、含 NUL、或超过 20 个空白分隔片段；或 `limit` 为 0 / 21
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不读任何日志

#### Scenario: 扫描份数上限

- **WHEN** 会话目录里有 201 份可读日志，且全部同项目
- **THEN** 只扫描 mtime 最新的 200 份，第 201 份计入「超出扫描上限」，不返回它的命中

#### Scenario: 只读不触发审批

- **WHEN** `--sandbox read-only`、`approval=ask` 或计划模式下调用 `recall`
- **THEN** 正常返回结果，不产生 `approval/request`，不产生 `DENIED_BY_FENCE` 或 `DENIED_BY_PLAN`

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

