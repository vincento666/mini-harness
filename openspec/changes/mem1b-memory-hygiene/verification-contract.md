# 验证契约

**日期**：2026-11-30。这是人审的那一页；通过后进入 apply。

## 目标

记忆长大之后仍可用：能按行找、不重复堆、预算压力可见、截断有下一步。

## 可观察行为

1. `search` 返回匹配行与行号，大小写不敏感，有上限；只读且不替代 `read`（seam ② 工具）
2. 完全相同的 `append` 返回 `MEMORY_DUPLICATE`，文件不变（seam ②）
3. 写结果给百分比，≥80% 提示；`read` 超 8192 字节给注入预算提示（seam ②）
4. 截断 marker 指向 `search` / `read`（seam ④ 上下文装配与 `memory/loaded`）
5. 工具描述包含「只记隐性规则 / 不记临时状态 / 一行一条 / 更新用 replace」（seam ② 模型可见描述）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/test_memory_tool.py`：行号、大小写、40 条 / 4096 字节、空 query 校验失败、search 后 append 为 `WRITE_WITHOUT_READ`、read-only 与 plan 放行 |
| 2 | 同一行与同一多行块二次 `append` → `MEMORY_DUPLICATE`；改述 → `OK`；文件字节不变 |
| 3 | `append` 到 80% → 结果含 `（8x%）` 与「接近上限」；`read` 9000 字节 → 含「注入只含前 8192 字节」 |
| 4 | `tests/test_memory.py`：`render_memory` 的 marker 含 `memory(action="search")` 与 `memory(action="read")` |
| 5 | `memory_tool_definitions()[0].description` 含四个关键短语 |

## 坏法清单（变异种子）

1. `search` 去掉 40 条 / 4096 字节上限
2. `search` 更新 `last_read`（于是能绕过先读后写）
3. 去掉重复检测
4. 80% 阈值写成 100%（永不提示）
5. 截断 marker 丢下一步提示

## 不验什么

- 语义检索 / 向量 / 图记忆（MEM2/MEM3 另行设计）
- topic 文件与索引注入（MEM3）
- 重复的语义相似（改述）识别（留给 MEM2 的 `MERGE`）
- 历史日志检索（MEM4 待评估）

## 待裁决

- `search` 上限：40 条 / 4096 字节（推荐）或别的值
- 重复判定：精确行 / 块（推荐）或加空白折叠
- 新结果词 `MEMORY_DUPLICATE`（推荐）或静默 `OK`
