# 设计

## D1 工具形状

```text
memory(action="add" | "replace" | "remove", scope="project" | "user", ...)
```

| action | 必填 | 语义 | 结果词 |
|---|---|---|---|
| `add` | `content` | 追加一条；与现有正文的完整行/块完全相同时拒绝 | `MEMORY_DUPLICATE` |
| `replace` | `old_string` / `new_string` | 把唯一出现的 `old_string` 换成 `new_string`（可为空串） | 0 次 `EDIT_TARGET_NOT_FOUND`；多次 `EDIT_TARGET_AMBIGUOUS` |
| `remove` | `old_string` | 删掉唯一出现的 `old_string`（原样删除，不整理空行） | 同上 |

- `scope` 只映射两个固定文件，工具没有路径参数：项目 `<发现根>/MEMORY.md`，用户 `$MINIHNS_HOME/MEMORY.md`。
- 三个动作都是写：`read-only` → `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`）；`ask` → 先审批；计划模式 → `DENIED_BY_PLAN`。
- 不再有只读动作，因此 `mutates()` 恒真；`per_call_mutates = True`。
- 成功结果：`已写入/已更新 <display>：N/<上限> 字符（P%）`；`P >= 80` 追加「先 remove 旧条目」。

## D2 预算与截断

- 常量：`PROJECT_CHAR_LIMIT = 2200`、`USER_CHAR_LIMIT = 1375`，按 Unicode 码点计数。
- `FileMemoryStore.write` 在 `len(content) > limit` 时抛 `MemoryTooLarge`；`remove` 走缩短写入，允许在仍超限时继续收缩（安全阀，避免手改坏的文件只能靠 shell）。
- `load` 按字符截断：`content = text[:limit]`，`truncated = len(text) > limit`；`bytes` 仍记截断后正文的 UTF-8 字节数。
- 注入正文不再提示 search/read；截断提示只说「已截断到 N 字符，用 remove 删旧条目」。注入正文没有绝对路径。

## D3 冻结注入

- `MemoryState` 只留 `last_seq: dict[scope, int]` 与 `absent: set[scope]`；删 `last_digest` / `removed` / `last_read`。
- `_maybe_emit_memory(env, turn_id)` 每个 turn 装配前调用：
  1. 读一次事件日志（沿用现有 `_catalog_shadowed` 判断遮蔽）。
  2. 每个 scope：已在 `absent` → 跳过。
  3. `load` 为 `None` → 标记 `absent` 并跳过（会话开始不存在的文件，会话中新建也不注入）。
  4. 已有 `last_seq` 且未被遮蔽 → 跳过（冻结：内容变化、文件删除都不重发）。
  5. 无 `last_seq` 或被遮蔽 → 用当前文件写一条 `memory/loaded`，更新 `last_seq`；遮蔽时文件已不存在则跳过（保持冻结）。
- 遮蔽后重读当前文件，而不是回放启动快照；压缩已经改变了前缀，重发一次当前事实更可用。
- `_adopt_memory`（resume）：逆序只看最后一条 `memory/loaded`；`removed: true`（旧日志）视为未注入，其余记录 `last_seq`。旧 payload 的 `kind` / `topics` 多出来也不影响。
- payload：`turn_id` / `scope` / `path` / `digest` / `bytes` / `truncated` / `content`。`digest` 继续记原始字节 sha256，供审计与 replay 比对；不再驱动重发。
- `replay` 仍只读日志里的 `content`，不读当前文件。

## D4 两个 scope 与围栏

| scope | 路径 | 文件工具读 | 文件工具写 | 默认写路径 |
|---|---|---|---|---|
| project | `<发现根>/MEMORY.md` | 可以（读不受边界轴约束） | 仅当围栏工作区覆盖发现根（显式 `--workspace`） | `memory` 工具 |
| user | `$MINIHNS_HOME/MEMORY.md` | 路径不在工作区内，不提供入口 | 拒绝 | `memory` 工具 + 审批 |

- 默认会话模式的工作区是 `$MINIHNS_HOME/workspaces/<session_id>/`，发现根是启动目录，两者不重合；因此「项目记忆用文件工具随便写」只在显式 `--workspace` 时成立。这条边界写进规格与 ADR-0048，不把项目记忆搬进会话工作区（会变成会话级记忆，违背人裁的「只做项目级与用户级」）。

## D5 删除面与旧日志兼容

- 删除索引 / topic / lint / split 的实现与规格；删除 `memory` 的 read/search/write/delete 与 `topic` 参数。
- 旧日志里的 `memory/loaded` 可能带 `kind` / `topics` / `removed`：`fold` 只读 `content`，`_adopt_memory` 容错；不迁移旧日志。
- 旧 `MEMORY.md` 若首行是 `<!-- mini-memory-index v1 -->`，现在按普通文本注入；不再解释 `topics/` 链接。迁移由人手工完成，不提供 split。

## D6 测试策略（seam）

| 切片 | seam | 判据 |
|---|---|---|
| store / render | ③ 文件工具契约 | 字符上限、截断、digest、原子写、渲染无 search/read 提示 |
| 工具 | ② 工具注册与管线 | add/replace/remove 的命中与失败、预算、档位/审批/计划 |
| 注入 | ① 回合循环 | 首轮冻结、中途改动不重发、遮蔽重发、resume、replay |
| CLI | ⑥ CLI 黑盒 | `minihns memory lint|split` 消失、帮助不列 memory |
| 项目记忆普通文件 | ③ | 文件工具可读；显式 workspace 可写；用户 scope 不可写 |
