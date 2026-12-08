# Design: memory-write-topic-tool

## 形状

```python
class WriteTopicArgs(ToolArgs):
    scope: Literal["project", "user"]
    topic: str      # ^[a-z0-9][a-z0-9-]{0,47}$
    title: str      # 非空、单行、≤60、不含 []()
    summary: str    # 非空、单行、≤120
    content: str    # 非空、≤16 KiB（UTF-8）

ToolDefinition(
    name="memory_write_topic",
    description="向索引模式记忆写一个 topic 文件并维护索引行；要求 MEMORY.md 首行是索引 marker。",
    args_model=WriteTopicArgs,
    mutates=True,
    run=_memory_write_topic,
)
```

- 五个字段都没有默认值，pydantic 生成的 JSON schema 会把它们放进 `required`；这是与现状唯一的
  结构性差别，也是本 change 的全部目的。
- `approval_detail()` 返回 `write_topic {scope} topics/{topic}.md`（沿用现状文案，审批锚点不变）。
- `mutates()` 恒 `True`；`per_call_mutates` 不设（该工具只有写）。
- `memory` 的 `MemoryArgs.action` 收窄为 `add | replace | remove | consolidate | delete_topic`，
  删除 `write_topic` 的字段互斥分支；`topic` / `title` / `summary` 字段保留给 `delete_topic`。
- `PLAN_BLOCKED_TOOLS` 加入 `"memory_write_topic"`。

## 机制

1. 模型看到两个工具：`memory`（五个动作）与 `memory_write_topic`（五字段必填）。
2. `memory_write_topic` 派发：取 `session.components.memory`，读当前 `MEMORY.md`；非索引模式返回
   `MEMORY_INDEX_MODE` 与同一句 flat 提示；索引模式走既有 `_write_topic`（先原子写 topic，再 upsert
   索引并原子写回）。
3. 参数缺失或非法在 JSON 校验阶段失败，结果仍是 `TOOL_ARGS_INVALID`；区别是 schema 已把必填项
   显式告知模型，模型的第一次调用就有依据。
4. `memory(action="write_topic")` 现在在参数校验阶段被拒（`Literal` 不含该值），错误里会列出允许值；
   `delete_topic` 行为不变。

## 语义与边界（默认值、错误、顺序）

| 情形 | 结果 |
|---|---|
| flat 模式调用 | `MEMORY_INDEX_MODE`，详情同现状，不写盘 |
| topic 超 16 KiB | `MEMORY_FULL`，topic 与索引都不变（先判，再写） |
| 写完 topic、索引写失败 | `TOOL_IO_FAILED`，详情说明 topic 已写、索引未更新，不回滚 |
| 同 slug 已有一行 | 原位替换 |
| 同 slug 多行 | 合并成一行，保留首个位置 |
| slug / title / summary 非法 | `TOOL_ARGS_INVALID` |
| 缺任一必填字段 | `TOOL_ARGS_INVALID`（schema `required` 已列出） |
| `--sandbox read-only` | `DENIED_BY_FENCE` + `SANDBOX_DENIES_WRITE`，不写 |
| `approval=ask` | 先 `approval/request`，拒绝则 `DENIED_BY_APPROVAL` |
| 计划模式 | `DENIED_BY_PLAN` |

预算、原子写、索引行格式、`Memory dir:` 注入、`replay` 不动。

## 与 DSH 的关系

DSH（`deepseek-ai/deepseek-harness@47f9438`）没有 memory 子系统（`mem3-memory-consolidation` 的
proposal 已按一手仓库核对并记为 `deferred`），本 change 是 mini 自有扩展，无 DSH 对应实现可抄；
工具面拆分的依据是本地演练读数，不是 DSH 形状。结论：`deferred`。

## 测试缝

- ② 工具注册与管线：新工具出现在注册表与模型面；`memory_write_topic` 的 JSON schema
  `required == {scope, topic, title, summary, content}`；`memory` 不再接受 `write_topic`；
  派发语义（flat / 超限 / 两笔失败 / 围栏）沿用既有断言。
- ⑥ CLI 黑盒：`run` 的工具列表里出现两个工具（若既有黑盒断言枚举工具面）。
- 真实端点：10 条自然提示的索引模式演练，判据 10/10；flat 10 条回归 10/10。

## 坏法清单

- 只加新工具但 `memory` 仍保留 `write_topic` → 模型继续走旧路，演练不改善；
- 新工具字段仍带默认值 → schema 的 `required` 为空，本 change 失效；
- 把 `memory_write_topic` 漏出 `PLAN_BLOCKED_TOOLS` → 计划模式可写；
- 抽公共函数时改变两笔写入顺序或错误文案 → 既有半写判据变红；
- 把 flat 提示换成新文案 → 规格与测试的 `MEMORY_INDEX_MODE` 详情漂移。
