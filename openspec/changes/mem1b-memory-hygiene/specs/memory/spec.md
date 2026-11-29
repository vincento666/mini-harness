# Spec Delta

## ADDED Requirements

### Requirement: 记忆可按行检索

系统 SHALL 提供 `memory(action="search")`：对指定 scope 的正文做大小写不敏感的子串匹配，按行返回
`行号: 原文`（行号从 1 开始）。结果 MUST 限制在 **40 条匹配、4096 字节**以内，超出 SHALL 截断并提示
缩小 query。`query` MUST 非空且不超过 200 字符；工具 MUST NOT 支持正则。`search` MUST 是只读操作：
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
- **THEN** 最多返回 40 条匹配与 4096 字节，并带「结果已截断」提示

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

## MODIFIED Requirements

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
