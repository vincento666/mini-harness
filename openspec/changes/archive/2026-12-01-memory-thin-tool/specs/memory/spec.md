# Spec Delta

## MODIFIED Requirements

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

系统 SHALL 提供 `memory` 工具，`action` 只能是 `add` / `replace` / `remove`，`scope` 只能是
`project` / `user`；scope MUST 映射到固定路径（项目 `<发现根>/MEMORY.md`，用户
`$MINIHNS_HOME/MEMORY.md`），工具 MUST NOT 接受任意路径或 `topic`。三个动作 MUST NOT 要求先读，
MUST NOT 使用 digest CAS；未读目标时 MUST NOT 返回 `WRITE_WITHOUT_READ`，目标被外部改动时 MUST NOT
返回 `STALE_EDIT`。`add` MUST 追加非空 `content`；去掉首尾空白后的 `content` 若已作为完整行或完整块
存在于当前正文，MUST 返回 `MEMORY_DUPLICATE` 且不写盘。`replace` MUST 用 `old_string` 做精确子串
匹配，恰好出现一次时 MUST 替换为 `new_string`（可为空串）；0 次 MUST 返回
`EDIT_TARGET_NOT_FOUND`，多次 MUST 返回 `EDIT_TARGET_AMBIGUOUS`。`remove` MUST 用同一匹配规则删除
`old_string` 本身，MUST NOT 整理空行。写入 MUST 用原子替换，不得让读者看到半份文件。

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

#### Scenario: remove 原样删除

- **WHEN** 调用 `remove` 删除唯一出现的一行
- **THEN** 结果是 `OK`，该行被删除，其余字节不变

#### Scenario: 只能写固定目标

- **WHEN** 模型尝试用 `memory` 指定其他路径或 `topic`
- **THEN** 工具没有路径参数；`scope` 之外的取值或未知 action 在参数校验阶段被拒

### Requirement: 记忆写入受档位、审批与计划模式约束

`memory` 的三个动作 SHALL 都按会改动的工具处理：`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`
（围栏码 `SANDBOX_DENIES_WRITE`）；`approval=ask` 时 MUST 先问人；计划模式 MUST 拒绝
（`DENIED_BY_PLAN`）。工具 MUST NOT 提供只读动作。加载时超过 scope 上限的正文 SHALL 截断并带
marker（`truncated: true`），MUST NOT 省略 marker 静默截断；marker MUST 指向下一步（用 `remove`
删除旧条目）。

#### Scenario: 只读档位拒绝写

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `add`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

#### Scenario: ask 档位先问人

- **WHEN** `approval=ask` 下调用 `memory` 的 `replace`
- **THEN** 先产生 `approval/request`，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 计划模式拒绝记忆写入

- **WHEN** 计划模式激活时调用 `memory` 的 `remove`
- **THEN** 结果是 `DENIED_BY_PLAN`，不派发

### Requirement: 完全相同的追加被拒

`add` MUST 在写入前检查：去掉首尾空白后的 `content` 若已作为完整行或完整块存在于当前正文，
MUST 返回 `MEMORY_DUPLICATE`，MUST NOT 写盘。检查 MUST 是精确匹配，不做语义相似、大小写折叠或
空白折叠。

#### Scenario: 改述不被误杀

- **WHEN** 正文已有 `- 项目用 pnpm`，`add` 一行 `- 包管理器是 pnpm`
- **THEN** 写入成功（精确匹配不命中）

### Requirement: 写入与读取暴露预算压力

成功写入的结果 MUST 包含 `N/<上限> 字符（P%）`，`P >= 80` 时 MUST 追加「接近上限，先 remove 旧
条目」的提示。project 上限 MUST 为 **2200 字符**，user 上限 MUST 为 **1375 字符**，按 Unicode
码点计数。写入结果超过对应 scope 上限时 MUST 返回 `MEMORY_FULL`，不得写半份；`remove` 的缩短写入
MUST 允许在仍超限时继续收缩。加载超过上限的正文 MUST 按字符截断到上限并置 `truncated: true`；
`bytes` 仍记截断后正文的 UTF-8 字节数。

#### Scenario: 80% 提示

- **WHEN** 一次 `add` 后目标达到其上限的 80% 以上
- **THEN** 结果是 `OK`，正文含百分比与「接近上限」提示

#### Scenario: 超预算写入被拒

- **WHEN** 一次 `add` 会让 project `MEMORY.md` 超过 2200 字符
- **THEN** 结果是 `MEMORY_FULL`，文件保持写入前的字节

#### Scenario: 用户上限更短

- **WHEN** `add` 让 user `MEMORY.md` 达到 1376 字符
- **THEN** 结果是 `MEMORY_FULL`，文件不变

## REMOVED Requirements

### Requirement: 记忆可按行检索

**Reason**: 冻结注入 + 标准文件工具已能覆盖「看记忆」的需求；`search` 只为旧的分层读路径服务，薄工具不再保留只读动作。

**Migration**: 项目记忆用文件工具 `read`；用户记忆由会话开始的注入快照提供，不再提供工具内检索。

### Requirement: 记忆可以是索引加 topic 的结构

**Reason**: 索引 + topic 是 MEM2 为突破 8 KiB 引入的复杂度；薄化改为两个固定文件与字符上限，不再有 marker / topic / slug。

**Migration**: 旧索引文件按普通文本注入；需要拆分的内容由人手工处理，CLI `memory split` 一并删除。

### Requirement: 索引模式每轮注入索引与 topic 清单

**Reason**: 索引模式删除后不再有 topic 清单、`Memory dir` 与 lint 摘要；注入只剩一份扁平正文。

**Migration**: 由「记忆按 scope 每轮加载并留下可重放的记录」的冻结注入取代。

### Requirement: topic 可按需读取，检索覆盖索引与 topic

**Reason**: `read(topic)` / 跨 topic `search` 随索引模式一并删除；薄工具没有 topic 概念。

**Migration**: 项目记忆直接 `read MEMORY.md`；用户记忆只有注入快照。

### Requirement: topic 写入与删除维护索引

**Reason**: 没有索引与 topic，`write(topic)` / `delete(topic)` 与索引维护全部删除；写只剩 `add` / `replace` / `remove`。

**Migration**: 由 `add` / `replace` / `remove` 的整文件编辑取代。

### Requirement: 记忆 lint 是确定性的

**Reason**: 没有索引、topic、marker，七类 finding 失去对象；`minihns memory lint` 删除。

**Migration**: 无；文件就是唯一真源，人工用编辑器检查。

### Requirement: 旧单文件可无损拆分

**Reason**: 索引模式删除后 `split` 没有目标形态；`minihns memory split` 删除。

**Migration**: 无；旧文件继续按扁平正文使用。

### Requirement: 索引与 topic 有独立预算

**Reason**: 索引与 topic 删除后只剩两个 scope 的整文件字符上限；4096 / 16384 字节与 32 条不再存在。

**Migration**: 由 project 2200 / user 1375 字符上限取代。
