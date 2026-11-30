# memory Specification

## Purpose
规定跨会话记忆的最小形状：项目与用户两份 `MEMORY.md` 的加载、注入、重放与写入。记忆是**事实**层，与 `AGENTS.md` 契约（**指令**层，人写只读）分开。项目记忆锚发现根，用户记忆锚 `$MINIHNS_HOME`；每次注入必须留下可重放的 `memory/loaded`，`replay` 不读当前文件。写入只能经 `memory` 工具发生在两个固定 scope 上，受先读后写、digest CAS、8 KiB 预算与档位/审批约束。不做向量检索、自动抽取与定时巩固（MEM2 另行设计）。
## Requirements
### Requirement: 记忆按 scope 每轮加载并留下可重放的记录

系统 SHALL 在每轮装配前观察项目与用户两份 `MEMORY.md`：内容没变（digest 相等）且上一条
`memory/loaded` 仍可见时 MUST NOT 重复注入；首次出现、内容变化、或被压缩遮蔽之后 SHALL 写一条新的
`memory/loaded`。每条记录 MUST 携带 `scope`、`path`、`digest`、`bytes`、`truncated`、`kind`
（`flat` 或 `index`）、`topics`（索引模式下为 name / bytes / updated 的列表，扁平模式为空）与进上下文的
`content`；文件被删除时 SHALL 写一条 `removed: true` 的退休记录。渲染 MUST 转义正文里的
`</system-reminder>`，且 MUST NOT 注入 `Memory dir` 之外的绝对路径。

#### Scenario: 首轮注入两个 scope

- **WHEN** 项目根与 `$MINIHNS_HOME` 各有一份 `MEMORY.md`
- **THEN** 第一轮装配前写出两条 `memory/loaded`（项目在前、用户在后），两条都进入模型上下文

#### Scenario: 没变就不重发

- **WHEN** 连续两轮之间 `MEMORY.md` 的字节内容与 topic 元数据都没有变化
- **THEN** 第二轮不再写 `memory/loaded`，上下文里仍只有第一条

#### Scenario: 外部改动下一轮可见

- **WHEN** 会话进行中有人直接改了 `MEMORY.md` 或某个 topic
- **THEN** 下一轮装配前出现新的 `memory/loaded`，`digest` 与内容都是新的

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

系统 SHALL 提供 `memory` 工具，`action` 为 `read` / `search` / `append` / `replace` / `write` / `delete`，
`scope` 只能是 `project` / `user`，`topic` 是可选目标；scope 与 topic MUST 映射到固定路径，工具 MUST NOT
接受任意路径。先读后写的键 MUST 按动作区分：`append` / `replace(scope)` 用 `scope`；`append` /
`replace(topic)`、`write` 替换已存在 topic、`delete(topic)` 用 `<scope>:<topic>`；`write` 新建 topic
MUST NOT 要求先读；`write` / `delete` 的索引维护由 store 内部完成，不要求模型读索引。未读目标时 MUST
返回 `WRITE_WITHOUT_READ`，目标 digest 与读到的不一致时 MUST 返回 `STALE_EDIT`。标准文件工具的
`read` / `bash` MUST NOT 满足先读要求。`replace` 的 `old_string` MUST 恰好出现一次。`write` 用于新建或
整体替换 topic，`delete` 用于删除 topic；两者 MUST 维护索引。扁平模式下写入结果超过 **8192 字节**时
MUST 拒绝并返回 `MEMORY_FULL`，不得写半份。写入 MUST 用原子替换，不得让读者看到半份文件。

#### Scenario: 没读就写被拒

- **WHEN** 模型直接调用 `memory(action="append", scope="project", content="…")` 而本会话没读过
- **THEN** 结果是 `WRITE_WITHOUT_READ`，文件不变

#### Scenario: 读后文件被外部改

- **WHEN** 模型 `read` 之后，文件被别人改写，再调用 `append`
- **THEN** 结果是 `STALE_EDIT`，提示重新读取，文件不被覆盖

#### Scenario: 只能写固定目标

- **WHEN** 模型尝试用 `memory` 指定其他路径
- **THEN** 工具没有路径参数；`scope` 与 `topic` 之外的取值在参数校验阶段被拒

#### Scenario: 索引与 topic 的读键互不干扰

- **WHEN** 本会话读过索引但没读过 topic `testing`，随后 `append(topic="testing", …)`
- **THEN** 结果是 `WRITE_WITHOUT_READ`，topic 不变

#### Scenario: 超预算写入被拒

- **WHEN** 一次 `append` 会让扁平 `MEMORY.md` 超过 8192 字节
- **THEN** 结果是 `MEMORY_FULL`，文件保持写入前的字节

#### Scenario: 文件工具读不满足先读

- **WHEN** 本会话只用标准文件工具 `read` 过 topic，没有调用 `memory(action="read", topic=…)`，
  随后 `append(topic=…)`
- **THEN** 结果是 `WRITE_WITHOUT_READ`，topic 不变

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

扁平模式下成功写入的结果 MUST 包含 `N/8192 字节（P%）`，`P >= 80` 时 MUST 追加「接近上限，先合并或删除
旧条目」的提示。索引模式下索引写入的结果 MUST 包含 `N/4096 字节（P%）`，topic 写入 MUST 包含
`N/16384 字节（P%）`；`P >= 80` 时 MUST 提示合并条目或拆分 topic。`read` 返回的扁平正文超过 8192 字节、
或索引正文超过 4096 字节时 MUST 追加提示：注入只含头部，可用 `search` 定位；`read(topic)` 返回超过
16384 字节时 MUST 提示单 topic 超限、建议拆分。`MEMORY_FULL` 的拒绝语义不变。

#### Scenario: 80% 提示

- **WHEN** 一次 `append` 后目标达到其上限的 80% 以上
- **THEN** 结果是 `OK`，正文含百分比与「接近上限」提示

#### Scenario: 超预算读取提示

- **WHEN** `read` 一个 9000 字节的扁平文件
- **THEN** 正文末尾含「注入只含前 8192 字节，可用 search 定位」

#### Scenario: topic 读取提示按 topic 预算

- **WHEN** `read(topic=…)` 返回 17000 字节
- **THEN** 正文完整返回（受 64 KiB 上限），并提示单 topic 上限 16384、建议拆分

### Requirement: 记忆可以是索引加 topic 的结构

系统 SHALL 支持两种记忆形态：**扁平**与**索引**。判定 MUST 只看 `MEMORY.md` 的第一条非空行
（忽略 UTF-8 BOM）：

- 等于 `<!-- mini-memory-index v1 -->` → 索引模式；
- 其他（含空文件）→ 扁平模式，行为与 MEM1b 完全一致。

索引模式下，正文 MUST 存放在固定目录的 topic 文件里：项目 `<发现根>/.minihns/memory/topics/<slug>.md`，
用户 `$MINIHNS_HOME/memory/topics/<slug>.md`。`slug` MUST 匹配 `^[a-z0-9][a-z0-9-]{0,47}$`；
工具 MUST NOT 接受任意路径。索引条目 MUST 是
`- [标题](topics/<slug>.md) — 一句话` 的形式；标题 MUST 唯一（大小写不敏感）。

#### Scenario: 无 marker 走扁平

- **WHEN** `MEMORY.md` 以 `- 项目用 pnpm` 开头
- **THEN** 按扁平模式处理，注入全文，行为与 MEM1b 相同

#### Scenario: 有 marker 走索引

- **WHEN** `MEMORY.md` 第一条非空行是 `<!-- mini-memory-index v1 -->`
- **THEN** 按索引模式处理，`read(scope)` 返回索引正文而不是全部 topic

#### Scenario: 非法 slug 被拒

- **WHEN** 调用 `memory(action="read", topic="../secrets")`
- **THEN** 参数校验失败，不派发工具

### Requirement: 索引模式每轮注入索引与 topic 清单

索引模式下，每个 scope 的 `memory/loaded` MUST 携带 `kind: "index"` 与 `topics` 列表
（每项含 `name`、`bytes`、`updated`）。注入正文 MUST 包含索引正文、一行 topic 清单、一行
`Memory dir: <绝对路径>`（只指向该 scope 的记忆目录）与一行 lint 摘要（无 finding 时省略），
MUST NOT 包含任何 topic 的正文。`Memory dir` MUST 是唯一注入的绝对路径；索引里的 `topics/...`
链接 MUST 被明确为相对 `Memory dir` 解析，而不是相对 `MEMORY.md`。lint 摘要 MUST 是该条记录
发出时的快照。记录的 `digest` MUST 覆盖索引字节与 topic 元数据（name / bytes / mtime），
topic 变化后 MUST 重发一次清单。`replay` MUST 仍只使用记录里的 `content`。

#### Scenario: 不注入 topic 正文

- **WHEN** 项目索引有两个 topic，其中一个正文含 `pnpm-lock.yaml`
- **THEN** 首轮 `memory/loaded.content` 不含该正文，只含索引、topic 名与字节数

#### Scenario: 标准文件工具能找到目录

- **WHEN** 索引模式加载一个项目 scope
- **THEN** 注入块含一行 `Memory dir: <绝对路径>`，索引里的 `topics/...` 被说明为相对该目录；
  该目录下的 topic 可被 `read` 或 `bash cat` 读到；注入块不出现其他绝对路径

#### Scenario: topic 变化触发清单重发

- **WHEN** 会话进行中某个 topic 被改写
- **THEN** 下一轮出现新的 `memory/loaded`，`topics` 里的 `bytes` / `updated` 是新的

#### Scenario: replay 不读文件

- **WHEN** 加载过索引后把 topic 与索引都改掉，再 `replay` 该会话
- **THEN** 重算上下文与日志里的 `context/assembled` 逐点相等

### Requirement: topic 可按需读取，检索覆盖索引与 topic

系统 SHALL 提供 `memory(action="read", topic=…)` 读取单个 topic；扁平模式下 MUST 返回
`MEMORY_NOT_INDEXED`，提示先 `memory split`；索引模式下 topic 不存在时 MUST 返回
`MEMORY_NOT_FOUND` 并列出可用 topic。topic 文件 MUST 也可用标准文件工具（`read` / `bash`）按注入的
`Memory dir` 读取；`memory` 工具是免路径读入口，但标准文件工具的读 MUST NOT 满足写路径的
先读要求。topic 文件存在但未进索引（孤儿）时，`read(topic)` SHALL 仍可读，`search` SHALL 扫该 scope
的 topics 目录下全部 `.md`，不限于索引条目。`search` 在索引模式下 MUST 搜索引与**该 scope 的
全部 topic**，结果 MUST 以 `index:行号:` 或 `topic:行号:` 前缀标注来源；结果 MUST 限制在 4096 字节内，
超出 SHALL 截断并提示缩小 query。`read` 一个 topic MUST 记 `last_read["<scope>:<topic>"] = digest`；
`search` MUST NOT 更新 `last_read`。

#### Scenario: 按索引找正文

- **WHEN** 索引有 `- [测试](topics/testing.md) — pytest`，调用 `read(scope="project", topic="testing")`
- **THEN** 返回该 topic 正文，并记下 topic 的 digest

#### Scenario: 跨 topic 检索

- **WHEN** 两个 topic 都含 `pnpm`，调用 `search(scope="project", query="pnpm")`
- **THEN** 结果同时包含两个 topic 的命中行，分别带各自的 `topic:` 前缀

#### Scenario: topic 不存在

- **WHEN** 调用 `read(scope="project", topic="missing")`
- **THEN** 结果是 `MEMORY_NOT_FOUND`，正文列出当前可用 topic

#### Scenario: 扁平模式读 topic

- **WHEN** `MEMORY.md` 没有 marker，调用 `read(scope="project", topic="testing")`
- **THEN** 结果是 `MEMORY_NOT_INDEXED`，文件不变

#### Scenario: 孤儿 topic 仍可读

- **WHEN** `topics/orphan.md` 存在但索引里没有它
- **THEN** `read(scope="project", topic="orphan")` 返回正文，`search` 能命中它，lint 同时报孤儿

### Requirement: topic 写入与删除维护索引

系统 SHALL 提供 `memory(action="write", topic, title, summary, content)` 新建或整体替换 topic，
并提供 `memory(action="delete", topic)` 删除 topic。`write` 的 `title` MUST 非空且单行，`summary`
MUST 单行；标题按 casefold 重复时 MUST 返回 `MEMORY_DUPLICATE`，不写盘。`write` MUST 先做索引
容量预检，再写 topic，最后 upsert 索引行。新建 topic MUST NOT 要求先读；整体替换已存在的 topic
MUST 要求本会话先 `read(topic)` 且 digest 一致。`delete` MUST 要求本会话先 `read(topic)` 且 digest
一致；删除顺序 MUST 是**先删索引行、再删 topic 文件**——索引行删失败无副作用，文件删失败留下
孤儿（可重试），MUST 返回 `TOOL_IO_FAILED` 并说明「索引已删，topic 未删」。`write` 的索引更新
失败时 MUST 返回 `TOOL_IO_FAILED` 并说明「topic 已写，索引未更新」（孤儿，lint 兜底），MUST NOT
假装成功。`append` / `replace` MUST 支持 `topic` 参数，CAS 的键为 `<scope>:<topic>`；不带 `topic`
的 `append` / `replace(scope)` 针对索引，键为 `scope`，且 MUST 先 `read(scope)`。`write` / `delete`
对索引的自动维护由 store 内部完成，不要求模型先读索引。索引模式下不带 `topic` 的 `append` MUST
返回 `MEMORY_NOT_INDEXED`，提示用 `write(topic)` 新建或 `replace(scope)` 修索引行；`replace(scope)`
仍允许用于修索引行。扁平模式下对 topic 的写操作 MUST 返回 `MEMORY_NOT_INDEXED`，MUST NOT 自动改写
`MEMORY.md`。标准文件工具的 `read` / `bash` MUST NOT 满足上述先读要求（它们不写 `last_read`）。

#### Scenario: 新建 topic 并进索引

- **WHEN** 索引模式下调 `write(topic="testing", title="测试", summary="pytest", content="…")`
- **THEN** 生成 `topics/testing.md`，索引出现对应行，后续 `read(topic)` 能读到

#### Scenario: 新建 topic 不要求先读

- **WHEN** 本会话没有读过 `testing`，直接 `write(topic="testing", …)` 新建
- **THEN** 结果是 `OK`，不需要 `WRITE_WITHOUT_READ`

#### Scenario: 替换已存在 topic 要先读

- **WHEN** `topics/testing.md` 已存在，本会话没读过它，直接 `write(topic="testing", …)`
- **THEN** 结果是 `WRITE_WITHOUT_READ`，文件不变

#### Scenario: 索引写失败留孤儿

- **WHEN** topic 写成功但索引行写入失败
- **THEN** 结果是 `TOOL_IO_FAILED`，提示 topic 已写、索引未更新；`memory lint` 报孤儿

#### Scenario: 删除先删索引行

- **WHEN** 调用 `delete(topic="testing")` 且 topic 文件删除失败
- **THEN** 索引行已删除、topic 文件仍在；结果是 `TOOL_IO_FAILED`，提示「索引已删，topic 未删」；
  lint 报孤儿；再次 `delete` 可重试

#### Scenario: 索引行删除失败无副作用

- **WHEN** 调用 `delete(topic="testing")` 且索引行删除失败
- **THEN** topic 文件仍在、索引行仍在；结果是 `TOOL_IO_FAILED`，文件与索引不变

#### Scenario: 扁平模式拒绝 topic 写

- **WHEN** `MEMORY.md` 没有 marker 时调用 `write(topic="testing", …)`
- **THEN** 结果是 `MEMORY_NOT_INDEXED`，文件不变

#### Scenario: 索引模式拒绝裸 append

- **WHEN** 索引模式下调用 `append(scope="project", content="- [新条目](topics/new.md) — …")`
- **THEN** 结果是 `MEMORY_NOT_INDEXED`，索引不变；提示用 `write(topic)` 或 `replace(scope)`

#### Scenario: 重复标题被拒

- **WHEN** 索引已有标题「测试」，再 `write(topic="testing-2", title="测试", …)`
- **THEN** 结果是 `MEMORY_DUPLICATE`，topic 与索引都不变

### Requirement: 记忆 lint 是确定性的

系统 SHALL 提供只读的 `minihns memory lint [--scope project|user] [--json]`，检查：死链、孤儿、
重复标题、索引超过 4096 字节或 32 条、单 topic 超过 16384 字节、有 topics 但缺 marker、非法索引行。
省略 `--scope` 时 MUST 依次检查 project 与 user，任一有 finding 即退出 1。有 finding 时退出码 MUST
为 1，干净为 0，用法错误为 2。每次发出 `memory/loaded` 时 SHALL 把该次加载的 finding 数量压成
一行注入摘要；无 finding 时 MUST NOT 增加这一行。lint MUST NOT 修改任何文件。

#### Scenario: 报死链与孤儿

- **WHEN** 索引指向 `missing.md`，且 `topics/` 里有一个未索引的 `orphan.md`
- **THEN** lint 同时报 dead link 与 orphan，退出码 1

#### Scenario: lint 不改文件

- **WHEN** 对一个有 finding 的 scope 跑 `memory lint`
- **THEN** `MEMORY.md` 与所有 topic 的字节不变

#### Scenario: 干净时无摘要

- **WHEN** lint 无 finding
- **THEN** `memory/loaded.content` 里没有 `Lint:` 这一行

### Requirement: 旧单文件可无损拆分

系统 SHALL 提供 `minihns memory split --scope project|user [--dry-run] [--write]`；`--scope` MUST
显式给出，省略 MUST 是用法错误（退出码 2）。默认 MUST 是 dry-run，只打印计划不写盘。拆分 MUST 按
以下优先级，并 MUST 保证按索引顺序拼接 topic 正文与原文逐字节相等（允许末尾换行归一）：
① 有 `## ` 分节时每节一个 topic，正文包含该 `## ` 标题行；第一个 `## ` 之前的非空内容作为
`general` topic 排在最前；
② 无 `##` 但有列 0 的顶层 bullet 时每条 bullet 一个 topic，正文从该 bullet 到下一个顶层 bullet
（含缩进续行、空行与中间散文）；第一个 bullet 之前的非空内容作为 `general` topic 排在最前；
③ 两者都没有时整份作为 `general` topic。
`## ` 与顶层 bullet 的识别 MUST 忽略 fenced code block 内部的行。条目数超过 32、索引预估超过
4096 字节、标题 casefold 重复、slug 重复，或目标 topics 目录已存在同名文件时，MUST 拒绝且不写盘。
`--write` MUST 先写全部 topic，再校验拼接，最后原子写索引。校验失败 MUST NOT 改写 `MEMORY.md`；
已写出的 topic 作为孤儿保留，由 lint 报出。已有 marker 时 MUST 拒绝并返回非零，MUST NOT 重复拆分。

#### Scenario: dry-run 不写盘

- **WHEN** 对一个有 `## A` / `## B` 两节的扁平文件跑 `memory split --scope project --dry-run`
- **THEN** 打印两个 slug 与字节数，目录与文件不变

#### Scenario: 无标题按条目拆

- **WHEN** 一个扁平文件只有三条列 0 的 bullet、没有 `##`
- **THEN** dry-run 计划三个 topic，每条 bullet 一个，缩进续行跟着所属条目

#### Scenario: 前言与条目间散文保留

- **WHEN** 扁平文件是「一段前言 + 两条 bullet + 两条之间的一段散文」
- **THEN** dry-run 计划一个 `general` topic（前言）与两个 bullet topic；`--write` 后拼接与原文逐字节相等

#### Scenario: 重复标题拒绝

- **WHEN** 扁平文件有两个 `## Notes` 分节
- **THEN** `memory split --scope project` 返回非零并指出重复标题，不写盘

#### Scenario: 已有 topic 冲突拒绝

- **WHEN** `topics/general.md` 已存在，再对一个散文文件跑 `--write`
- **THEN** 返回非零并指出目标文件已存在，不写盘

#### Scenario: 条目太多拒绝

- **WHEN** 一个扁平文件有 40 条顶层 bullet
- **THEN** `memory split --scope project` 返回非零并提示先合并条目或加 `##` 分节，不写盘

#### Scenario: 拆分无损

- **WHEN** 跑 `memory split --scope project --write` 后再按索引顺序拼接 topic 正文
- **THEN** 结果与拆分前的 `MEMORY.md` 逐字节相等（末尾换行归一）

#### Scenario: 拒绝重复拆

- **WHEN** 对已有 marker 的 `MEMORY.md` 再跑 `memory split --scope project --write`
- **THEN** 返回非零，文件不变

### Requirement: 索引与 topic 有独立预算

索引 MUST 不超过 **4096 字节**与 **32 条**；单 topic MUST 不超过 **16384 字节**；`read` 单次仍受
**64 KiB** 上限。写入超限 MUST 返回 `MEMORY_FULL`，不得写半份。成功写入的结果 MUST 给出
`N/<上限> 字节（P%）`；`P >= 80` 时 MUST 提示合并条目或拆分 topic。索引模式下 `MEMORY.md` 超过
4096 字节时加载 MUST 截断到 4096 字节并置 `truncated: true`；扁平模式仍按 8192 字节截断。每 scope
注入正文（索引 + 清单 + 模板）MUST NOT 超过 8192 字节；清单超出时 SHALL 截断清单并在 `content`
末尾提示。截断 MUST NOT 静默进行。

#### Scenario: 索引满拒绝写入

- **WHEN** 再写一条索引行会让索引超过 4096 字节
- **THEN** 结果是 `MEMORY_FULL`，索引与 topic 都不变

#### Scenario: 手改索引超限后加载截断

- **WHEN** 手工把带 marker 的 `MEMORY.md` 写成 5000 字节
- **THEN** `memory/loaded.truncated` 为 `true`，注入正文不超过 8192 字节，并带截断提示

#### Scenario: topic 超限

- **WHEN** 一次 `write(topic=…, content=…)` 让该 topic 超过 16384 字节
- **THEN** 结果是 `MEMORY_FULL`，文件保持原样

