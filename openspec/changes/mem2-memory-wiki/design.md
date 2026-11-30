# 设计

## D1 布局与模式检测

| 内容 | 项目 scope | 用户 scope |
|---|---|---|
| 索引 | `<发现根>/MEMORY.md` | `$MINIHNS_HOME/MEMORY.md` |
| topic | `<发现根>/.minihns/memory/topics/<slug>.md` | `$MINIHNS_HOME/memory/topics/<slug>.md` |

- **检测**：读 `MEMORY.md` 的第一条非空行（去 BOM）；等于 `<!-- mini-memory-index v1 -->` 即索引模式。
  否则扁平模式，行为与 MEM1b 完全一致。
- **不猜**：不靠「文件里有没有 Markdown 链接」判断，手写的链接清单不会被误当成索引。
- **不迁移发现根**：项目 topic 跟着项目记忆走，仍在发现根下；默认模式下发现根是启动目录，
  工作区是 `$MINIHNS_HOME/workspaces/<id>/`，所以 topic **不在工作区内**，bash 读不到（见 D4）。
- 用户 scope 的 topic 目录与 `$MINIHNS_HOME/MEMORY.md` 同级，不与契约文件混放。

## D2 索引格式、slug 与预算

索引：

```markdown
<!-- mini-memory-index v1 -->
- [包管理器](topics/package-manager.md) — pnpm；锁文件 pnpm-lock.yaml
- [测试策略](topics/testing.md) — pytest + 四道门禁 + 变异种子
```

- 解析：`^- \[(.+?)\]\(topics/([a-z0-9][a-z0-9-]{0,47})\.md\)(?: — (.*))?$`；不匹配的行原样保留，
  由 lint 报「非法索引行」。
- slug：小写 ASCII、数字、连字符；中文标题由模型给 slug，给不出用 `t-<6 位 hex>`（标题 sha256 前 6 位）。
- 预算：**4096 字节 / 32 条**。写入前先算「新索引长度」，超了在写 topic 之前就拒绝（不产生半成品）。
- 索引模式下的 `read(scope)` 返回索引正文；扁平模式返回全文。

## D3 注入与 digest

`memory/loaded` 增两个字段，`fold` 不改：

```json
{
  "kind": "index",
  "topics": [{"name": "package-manager", "bytes": 1420, "updated": "2026-11-30T12:00:00Z"}],
  "content": "<system-reminder>…索引 + 清单 + lint 摘要…</system-reminder>"
}
```

- 注入正文模板：

```
<system-reminder>
# 项目记忆索引（1.2 KiB / 32 条上限）
<!-- mini-memory-index v1 -->
…索引正文…
Topics (2): package-manager.md 1.4 KiB (2026-11-30); testing.md 2.1 KiB (2026-11-29)
Lint: 1 orphan, 1 dead link — run minihns memory lint
Read a topic with memory(action="read", scope="project", topic="testing").
</system-reminder>
```

- 扁平模式 `kind: "flat"`，`topics: []`，正文与 MEM1b 一致。
- **digest**：`sha256(索引字节 + 排序后的 "name\0bytes\0mtime_ns" 列表)`。topic 内容变化会重发清单；
  `replay` 只读日志里的 `content`，不重算 digest。
- 文件删除仍走 `removed: true` 退休记录。

## D4 读与检索

- `read(scope, topic=…)`：topic 必须存在，否则 `MEMORY_NOT_FOUND`（沿用现有结果词）并列出可用 topic；
  返回正文，记 `last_read["<scope>:<topic>"] = digest`。
- `read(scope)`：索引模式返回索引（不满足 topic 的先读要求）；扁平模式同 MEM1。
- `search(scope, query)`：
  - 索引模式：先搜索引（`index:行号:`），再按 slug 排序搜每个 topic（`topic:行号:`）；
  - 4096 字节上限，超出加「结果已截断，缩小 query」；
  - 大小写不敏感子串；不做正则、不做语义。
- **bash 不是主路径**：默认模式发现根 ≠ 工作区，`read`/`rg` 会被围栏拒绝；判据不依赖 bash。
  显式 `--workspace` 时两者重合，模型用 bash 读是额外便利，不是契约。

## D5 写、删除与索引维护

| 动作 | 目标 | 顺序 | 失败语义 |
|---|---|---|---|
| `append` | 索引或 topic | 先读目标（CAS），再原子写 | `WRITE_WITHOUT_READ` / `STALE_EDIT` / `MEMORY_FULL` |
| `replace` | 索引或 topic | 同上，`old_string` 恰好一次 | `EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS` |
| `write(topic, title, summary, content)` | topic + 索引行 | ① 读索引并预检容量 ② 写 topic ③ upsert 索引行 | ② 失败 → `TOOL_IO_FAILED`，无副作用；③ 失败 → `TOOL_IO_FAILED` + 「topic 已写，索引未更新」，lint 报孤儿 |
| `delete(topic)` | topic + 索引行 | ① 读 topic 校验 digest ② 删文件 ③ 删索引行 | ② 失败无副作用；③ 失败留孤儿，报 `TOOL_IO_FAILED` |

- **顺序的理由**：孤儿（文件在、索引没指）只是 lint 噪音；死链（索引指、文件没了）会把模型送到空处。
  所以写是 topic → 索引，删是文件 → 索引。
- **扁平模式拒绝 topic 写**：返回 `MEMORY_NOT_INDEXED`，提示 `minihns memory split --dry-run`；
  不自动升级（自动改写用户的 MEMORY.md 太突然）。
- `last_read` 的键：索引写用 `scope`，topic 写用 `scope:topic`；两套互不干扰。
- 预算：索引 4096；单 topic 16384；`read` 单次仍 64 KiB。写结果给 `N/上限 字节（P%）`，≥80% 提示合并 / 拆分。
- 审批与档位：`read` / `search` 只读；`append` / `replace` / `write` / `delete` 都算写，走既有
  `read-only` 拒绝、`ask` 问人、计划模式拒绝。

## D6 lint

确定性检查，不需要模型：

| 检查 | 判据 |
|---|---|
| 死链 | 索引行的 slug 无对应文件 |
| 孤儿 | topics 目录里有 `.md` 未被索引 |
| 重复标题 | 索引标题 casefold 后重复 |
| 索引超限 | 字节 > 4096 或条数 > 32 |
| topic 超限 | 单文件 > 16384 字节 |
| 缺 marker | 有 topics 目录但 `MEMORY.md` 无 marker |
| 非法行 | 索引里不是合法条目、也不是空行 / 标题 / marker |

- CLI：`minihns memory lint [--scope project|user] [--json]`；有 finding 退出码 1，干净 0，用法错 2。
- 每轮注入：只放一行摘要（`Lint: 2 findings — run minihns memory lint`）；干净时不显示。
- 不做 `--fix`：修索引是写操作，先让人看见；确定性修复留给 MEM3 的 consolidate 或后续 change。

## D7 split 迁移

`minihns memory split [--scope …] [--dry-run] [--write]`：

1. 读 `MEMORY.md`；有 marker → 报 `MEMORY_ALREADY_INDEXED`，退出 1。
2. 按 `^## ` 切节；**每节正文包含它自己的 `## 标题` 行**。无 `##` → 整份一个 `general` topic。
3. 每个 topic：slug 由标题派生（ASCII 小写；中文 → `t-<hash>`），summary 取节内第一条非空 bullet，
   截 60 字符。
4. `--dry-run`：打印 `section → slug (bytes)` 表后退出，不写盘。
5. `--write`：① 写全部 topic ② 校验拼接（按顺序把 topic 正文拼起来，与原文逐字节比较，允许末尾换行归一）
   ③ 最后原子写索引（marker + 条目）。②失败则不动 `MEMORY.md`，原有内容仍在。
6. 重复执行：有 marker 即拒绝。

- 不做启发式聚类：没有标题就整份进一个 topic，不按 bullet 猜主题。

## D8 结果词

- 新增 `MEMORY_NOT_INDEXED`：扁平模式下写 topic、或 `read(topic)` 时使用。
- `MEMORY_NOT_FOUND` 复用（topic 不存在）。
- `TOOL_OUTCOMES` 计数与 `tests/test_vocabulary_reachability.py` 同步（新增一次 topic 写在扁平模式下的用例）。
- `MemoryArgs.per_call_mutates` 不变；`mutates()` 文案从「action 不是 read/search」扩展为
  `action in {append, replace, write, delete}`。

## D9 兼容与 replay

- `memory/loaded` 只加字段，不改既有字段；旧日志的 `content` 仍能折叠。
- 扁平模式完全不变；索引模式改变的是 `content` 的内容，`fold` / `replay` 仍只用记录。
- `MemoryDocument` 增 `kind` / `topics`；`MemoryState` 的 `last_digest` 语义不变（值是复合 digest）。
- `me` 的 `display` 不写绝对路径（沿用 MEM1 的脱敏规则）。

## D10 组件边界

`memory.py` 增：

- `TopicInfo`（name / bytes / updated / digest）；
- `MemoryStore` Protocol：`load` / `read` / `write` / `search` / `list_topics` / `read_topic` /
  `write_topic` / `delete_topic` / `lint` / `split`；
- `IndexDocument`（index 正文 + entries）；
- `lint_memory(store, scope)`：纯函数式检查，CLI 与 turn_loop 共用；
- `split_memory(store, scope, dry_run)`：返回计划或执行结果。

turn_loop 只调 `load` / `lint`，不碰路径；`write_topic` 的「topic + 索引」顺序封装在 store 里，
工具层不复制一遍。
