# Spec Delta

## ADDED Requirements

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
MUST NOT 包含任何 topic 的正文。记录的 `digest` MUST 覆盖索引字节与 topic 元数据
（name / bytes / mtime），topic 变化后 MUST 重发一次清单。`replay` MUST 仍只使用记录里的 `content`。

#### Scenario: 不注入 topic 正文

- **WHEN** 项目索引有两个 topic，其中一个正文含 `pnpm-lock.yaml`
- **THEN** 首轮 `memory/loaded.content` 不含该正文，只含索引、topic 名与字节数

#### Scenario: 标准文件工具能找到目录

- **WHEN** 索引模式加载一个项目 scope
- **THEN** 注入块含一行 `Memory dir: <绝对路径>`，且该目录下的 topic 可被 `read` 或 `bash cat`
  读到；注入块不出现其他绝对路径

#### Scenario: topic 变化触发清单重发

- **WHEN** 会话进行中某个 topic 被改写
- **THEN** 下一轮出现新的 `memory/loaded`，`topics` 里的 `bytes` / `updated` 是新的

#### Scenario: replay 不读文件

- **WHEN** 加载过索引后把 topic 与索引都改掉，再 `replay` 该会话
- **THEN** 重算上下文与日志里的 `context/assembled` 逐点相等

### Requirement: topic 可按需读取，检索覆盖索引与 topic

系统 SHALL 提供 `memory(action="read", topic=…)` 读取单个 topic；topic 不存在时 MUST 返回
`MEMORY_NOT_FOUND` 并列出可用 topic。topic 文件 MUST 也可用标准文件工具（`read` / `bash`）按注入的
`Memory dir` 读取；`memory` 工具是免路径的等价入口。`search` 在索引模式下 MUST 搜索引与**该 scope 的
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

### Requirement: topic 写入与删除维护索引

系统 SHALL 提供 `memory(action="write", topic, title, summary, content)` 新建或整体替换 topic，
并提供 `memory(action="delete", topic)` 删除 topic。`write` MUST 先做索引容量预检，再写 topic，
最后 upsert 索引行；`delete` MUST 要求本会话先 `read(topic)` 且 digest 一致，先删 topic 文件，
再删索引行。索引更新失败时 MUST 返回 `TOOL_IO_FAILED` 并说明「topic 已写，索引未更新」（或删除时
「索引未更新」），MUST NOT 假装成功。`append` / `replace` MUST 支持 `topic` 参数，CAS 的键为
`<scope>:<topic>`，与索引写的键互不干扰。扁平模式下对 topic 的写操作 MUST 返回 `MEMORY_NOT_INDEXED`，
MUST NOT 自动改写 `MEMORY.md`。

#### Scenario: 新建 topic 并进索引

- **WHEN** 索引模式下调 `write(topic="testing", title="测试", summary="pytest", content="…")`
- **THEN** 生成 `topics/testing.md`，索引出现对应行，后续 `read(topic)` 能读到

#### Scenario: 索引写失败留孤儿

- **WHEN** topic 写成功但索引行写入失败
- **THEN** 结果是 `TOOL_IO_FAILED`，提示 topic 已写、索引未更新；`memory lint` 报孤儿

#### Scenario: 删除先删文件

- **WHEN** 调用 `delete(topic="testing")` 且索引行删除失败
- **THEN** topic 文件已不存在，索引可能留下死链，结果提示索引未更新；lint 报死链

#### Scenario: 扁平模式拒绝 topic 写

- **WHEN** `MEMORY.md` 没有 marker 时调用 `write(topic="testing", …)`
- **THEN** 结果是 `MEMORY_NOT_INDEXED`，文件不变

### Requirement: 记忆 lint 是确定性的

系统 SHALL 提供只读的 `minihns memory lint [--scope project|user] [--json]`，检查：死链、孤儿、
重复标题、索引超过 4096 字节或 32 条、单 topic 超过 16384 字节、有 topics 但缺 marker、非法索引行。
有 finding 时退出码 MUST 为 1，干净为 0，用法错误为 2。每轮加载 SHALL 把 finding 数量压成一行注入
摘要；无 finding 时 MUST NOT 增加这一行。lint MUST NOT 修改任何文件。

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

系统 SHALL 提供 `minihns memory split [--scope project|user] [--dry-run] [--write]`。默认 MUST 是
dry-run，只打印计划不写盘。拆分 MUST 按以下优先级：有 `## ` 分节时每节一个 topic，正文包含该 `## `
标题行；无 `##` 但有列 0 的顶层 bullet 时每条 bullet 一个 topic（缩进续行跟随该条）；两者都没有时
整份作为 `general` topic。条目数超过 32 或索引预估超过 4096 字节时 MUST 拒绝且不写盘。`--write`
MUST 先写全部 topic，再校验「按索引顺序拼接 topic 正文 == 原文」（允许末尾换行归一），最后原子写索引。
校验失败 MUST NOT 改写 `MEMORY.md`。已有 marker 时 MUST 拒绝并返回非零，MUST NOT 重复拆分。

#### Scenario: dry-run 不写盘

- **WHEN** 对一个有 `## A` / `## B` 两节的扁平文件跑 `memory split --dry-run`
- **THEN** 打印两个 slug 与字节数，目录与文件不变

#### Scenario: 无标题按条目拆

- **WHEN** 一个扁平文件只有三条列 0 的 bullet、没有 `##`
- **THEN** dry-run 计划三个 topic，每条 bullet 一个，缩进续行跟着所属条目

#### Scenario: 条目太多拒绝

- **WHEN** 一个扁平文件有 40 条顶层 bullet
- **THEN** `memory split` 返回非零并提示先合并条目或加 `##` 分节，不写盘

#### Scenario: 拆分无损

- **WHEN** 跑 `memory split --write` 后再按索引顺序拼接 topic 正文
- **THEN** 结果与拆分前的 `MEMORY.md` 逐字节相等（末尾换行归一）

#### Scenario: 拒绝重复拆

- **WHEN** 对已有 marker 的 `MEMORY.md` 再跑 `memory split --write`
- **THEN** 返回非零，文件不变

### Requirement: 索引与 topic 有独立预算

索引 MUST 不超过 **4096 字节**与 **32 条**；单 topic MUST 不超过 **16384 字节**；`read` 单次仍受
**64 KiB** 上限。写入超限 MUST 返回 `MEMORY_FULL`，不得写半份。成功写入的结果 MUST 给出
`N/<上限> 字节（P%）`；`P >= 80` 时 MUST 提示合并条目或拆分 topic。加载时索引超限 SHALL 截断并带
marker（`truncated: true`），MUST NOT 静默丢弃条目。

#### Scenario: 索引满拒绝写入

- **WHEN** 再写一条索引行会让索引超过 4096 字节
- **THEN** 结果是 `MEMORY_FULL`，索引与 topic 都不变

#### Scenario: topic 超限

- **WHEN** 一次 `write(topic=…, content=…)` 让该 topic 超过 16384 字节
- **THEN** 结果是 `MEMORY_FULL`，文件保持原样

## MODIFIED Requirements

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

### Requirement: `memory` 工具只能在固定 scope 上读、追加、替换

系统 SHALL 提供 `memory` 工具，`action` 为 `read` / `search` / `append` / `replace` / `write` / `delete`，
`scope` 只能是 `project` / `user`，`topic` 是可选目标；scope 与 topic MUST 映射到固定路径，工具 MUST NOT
接受任意路径。写操作 MUST 要求本会话先读过目标（索引用 `scope` 键、topic 用 `<scope>:<topic>` 键，
否则 `WRITE_WITHOUT_READ`），且目标 digest 与读到的一致（否则 `STALE_EDIT`）。`replace` 的 `old_string`
MUST 恰好出现一次。`write` 用于新建或整体替换 topic，`delete` 用于删除 topic；两者 MUST 维护索引。
写入 MUST 用原子替换，不得让读者看到半份文件。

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
