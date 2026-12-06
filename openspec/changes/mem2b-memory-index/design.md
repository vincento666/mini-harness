# Design: mem2b 记忆索引与按需读取

## 1. 形状（数据与接口）

### 1.1 两种模式

- **flat（默认）**：现状。`MEMORY.md` 全文注入，`add` / `replace` / `remove` / `consolidate` 可用。
- **index（opt-in）**：`MEMORY.md` 首行恰为 `<!-- mini-memory-index v1 -->`。首行之后是索引行：
  `- [标题](topics/<slug>.md) — 一句话`。

### 1.2 路径与常量

| scope | 索引文件 | topic 目录 |
|---|---|---|
| project | `<发现根>/MEMORY.md` | `<发现根>/.minihns/memory/topics/` |
| user | `$MINIHNS_HOME/MEMORY.md` | `$MINIHNS_HOME/memory/topics/` |

- `slug`：`^[a-z0-9][a-z0-9-]{0,47}$`。
- `title`：非空、单行、≤ 60 字符、不含 `[` / `]` / `(` / `)`。
- `summary`：非空、单行、≤ 120 字符。
- `content`：非空；UTF-8 字节数 ≤ **16 KiB**。
- 索引正文：沿用 `CHAR_LIMITS[scope]`（2200 / 1375 字符），不新增字节预算与条数上限。

### 1.3 工具参数

```python
class MemoryArgs(ToolArgs):
    action: Literal[
        "add", "replace", "remove", "consolidate", "write_topic", "delete_topic"
    ]
    scope: Literal["project", "user"]
    content: str | None = None
    old_string: str | None = None
    new_string: str | None = None
    operations: list[ConsolidationOperation] | None = None
    topic: str | None = None      # write_topic / delete_topic
    title: str | None = None      # write_topic
    summary: str | None = None    # write_topic
```

校验（`model_validator(mode="after")`）：

- `write_topic` 必填 `topic` / `title` / `summary` / `content`，MUST NOT 给 `old_string` /
  `new_string` / `operations`。
- `delete_topic` 必填 `topic`，MUST NOT 给正文类字段与 `operations`。
- 其余四个动作保持现有校验，且 MUST NOT 给 `topic` / `title` / `summary`。
- slug / title / summary 的形状在参数校验阶段拒（`TOOL_ARGS_INVALID`）。

审批详情：`write_topic {scope} topics/{topic}.md`、`delete_topic {scope} topics/{topic}.md`。

## 2. 机制（谁在何时做什么）

### 2.1 读侧与注入

1. `load` 读 `MEMORY.md` 原始字节，判断首行 marker；`MemoryDocument` 只增一个内部字段
   `indexed: bool`，不改变 `content` / `digest` / `bytes` / `truncated` 的语义。
2. index 模式的注入正文 = 去掉 marker 行后的索引正文 + `\n\nMemory dir: <绝对路径>`；**不读也不注入
   topic 正文**。flat 模式的渲染逐字节不变。
3. `memory/loaded` payload 在 index 模式多两个字段：`kind: "index"`、`dir: <绝对路径>`；flat 模式不加
   字段，旧日志与 `_adopt_memory` 无需改动。`fold` 仍只读 `content`。
4. 冻结、`absent`、压缩遮蔽后重读重发一次，全部沿用现逻辑；重发时若模式已变，按当前文件重新渲染。
5. `MemoryState` 不变。

### 2.2 写侧（索引模式）

`write_topic`：

1. 校验 slug / title / summary / 16 KiB；读当前 `MEMORY.md`，若没有 marker → `MEMORY_INDEX_MODE`。
2. 生成索引行 `- [title](topics/<slug>.md) — summary`；若已有同一 `topics/<slug>.md` 的行，原位替换，
   否则追加到索引末尾（保持已有换行风格）。识别以 `](topics/<slug>.md)` 子串为准；同一 slug 出现
   多行时合并为一行，保留首个位置。
3. 预算：写入后的完整索引文件（含 marker 行）> `CHAR_LIMITS[scope]` → `MEMORY_FULL`，不写任何文件。
4. 先原子写 topic（`_atomic_write`），再原子写索引。索引写失败 → `TOOL_IO_FAILED`，详情明确「topic
   已写入，索引未更新」；不回滚（与 MEM3 审计失败同口径）。
5. 成功结果：`OK 已写入 topics/<slug>.md（<N> 字节）；索引 <M>/<上限> 字符（P%）`；`P >= 80` 追加
   「接近上限，先 delete_topic 或收缩索引」。

`delete_topic`：

1. 读索引；没有 marker → `MEMORY_INDEX_MODE`；找不到 `topics/<slug>.md` 行 → `EDIT_TARGET_NOT_FOUND`。
2. 先删索引行并原子写回，再删 topic 文件；文件已不存在视为成功（只清理索引行）；其它删除失败 →
   `TOOL_IO_FAILED`，详情「索引已更新，topic 删除失败」，不回滚。

两个动作都按改动处理：`read-only` → `DENIED_BY_FENCE`，`ask` → 审批，计划模式 → `DENIED_BY_PLAN`。

### 2.3 模式互斥

- flat 下 `write_topic` / `delete_topic` → `MEMORY_INDEX_MODE`。
- index 下 `add` / `replace` / `remove` / `consolidate` → `MEMORY_INDEX_MODE`。
- `MEMORY_INDEX_MODE` 是新增结果词；详情说明当前模式与应使用的动作。参数校验仍先于模式判断，参数本身
  非法的调用返回 `TOOL_ARGS_INVALID`。

### 2.4 与 MEM3 的关系

`consolidate` 继续只作用于 flat 的单一正文：证据池、批内唯一匹配、预算、审计都原样。索引模式暂不支持
topic 级巩固（deferred），避免把「一条操作作用于哪个 topic」塞进 MEM3 的原子批次语义。

## 3. 语义（默认值、边界、错误）

- 没有 marker 永不进入索引模式；误加的 `topics/` 目录不影响 flat。
- 索引行以外的手写文本不解析、不整理；只做「同 slug 行替换 / 追加」，不做 lint。
- 索引模式的索引正文超限（外部手改）会被 `load` 按字符截断并带 `truncated: true`；写操作按完整正文
  判预算，超限拒绝。
- `Memory dir` 是绝对路径；读不受围栏约束，写仍只能走 `memory` 工具（用户 scope 在围栏外）。
- topic 文件是普通 Markdown；子目录与符号链接不特殊处理，slug 已排除路径分隔符。

## 4. 提示面

- `DESCRIPTION` 增加：flat 用四个动作；首行 marker 时是索引模式，用 `write_topic` / `delete_topic`，
  按注入的 `Memory dir:` 用文件工具读 topic，不把 topic 正文注入上下文。
- 80% 提示在索引模式下改为「先 delete_topic 或收缩索引」。

## 5. 测试策略（seam）

| 切片 | seam | 判据 |
|---|---|---|
| 存储 / 渲染 | ③ | marker 识别、索引渲染、`Memory dir`、flat 渲染逐字节不变、topic 16 KiB |
| 注入 | ① | flat payload 不加字段；index payload 带 `kind` / `dir`；冻结 / 遮蔽重发 / `replay` 不变 |
| 工具 | ② | write_topic / delete_topic 成功与失败顺序；模式互斥；预算；档位 / 审批 / 计划 |
| 回归 | ② | flat 的 add / replace / remove / consolidate 字节与事件序列不变 |

用例覆盖：无 marker、marker 非首行、已有 slug 替换、追加新 slug、删除不存在、索引超限、topic 超限、
slug / title / summary 非法、topic 写成功但索引失败、索引成功但文件删除失败、只读 / ask / 计划模式。

## 6. 风险与对策

- **假过**：只测「索引行存在」会漏注入 topic 正文。判据必须断言注入 `content` 不含 topic 正文。
- **半写**：topic 与索引是两次原子写，中间失败会留孤儿 / 索引漂移；结果文案必须说清，不假装原子。
- **复杂度回涨**：只加两个动作，不加 lint / split / CAS / read；出现这些需求就停。
- **MEM3 回归**：index 模式拒绝 consolidate 是刻意限制；测试固定 `MEMORY_INDEX_MODE` 文案。
- **路径暴露**：`Memory dir` 把用户记忆目录交给模型；`bash` 本来就能读围栏外，读路径不构成新增提权，
  但会提高可见性——由规格与 UAT 记录。

## 7. 延后（deferred）

topic 级 `consolidate`、lint、split / 迁移 CLI、CAS、`memory` 只读动作、按相关性排序 / 检索、自动整理、
向量、索引条数硬上限、跨 scope 批量、索引变更的重注入（本 change 仍冻结，压缩后才重发）。
