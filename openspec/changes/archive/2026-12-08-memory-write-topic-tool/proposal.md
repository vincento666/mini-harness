# memory-write-topic-tool：把 topic 写入拆成窄工具

## Why

`memory` 一个工具承载 6 个动作，所有字段都可选，由 `model_validator` 在调用之后才判断「这个动作必须给哪些字段」。弱模型据此漏字段：2026-11-30 的演练记录（`fix/weak-model-tool-guidance` 分支的
`docs/verification/weak-model-tool-guidance.md`）里，5 个动作共用一个参数模型时弱模型把正文塞进
`old_string` / `summary`，自然写入只有 **2/10**；同一批样本改成窄接口（一个动作一个工具、字段必填）后
达到 **10/10**，且工具描述更短。

2026-12-08 用当前 `main` + OpenRouter `qwen/qwen3.8-27b` 复跑同形态演练：flat 模式 10/10，但索引模式
（`action="write_topic"`）只有 **4/10**；6 例失败全部是模型给了 `action` / `scope` / `topic` / `title` /
`summary` 却漏 `content`，随后把同一份错误参数原样重试 **8–11 次**。根因不是提示不够长，而是
`write_topic` 的四个必填字段在 JSON schema 里都是 `optional`（全在一个 `MemoryArgs` 上），模型没有
「必填」信号，校验器又只在调用之后说话。

## What Changes

- 新增独立工具 **`memory_write_topic`**，参数 `scope` / `topic` / `title` / `summary` / `content`
  **全部必填**（JSON schema 的 `required` 里可见），只做一件事：索引模式下原子写 topic 再 upsert 索引。
- `memory` 的 `action` 收窄为 `add` / `replace` / `remove` / `consolidate` / `delete_topic` 五个；
  `write_topic` 不再是它的动作，相关字段互斥校验同步删除。
- 写入语义逐点不变：同一 slug 原位替换、同 slug 多行合并、索引含 marker 的 scope 上限、topic
  16 KiB、两次写入之间失败不回滚、flat 模式返回 `MEMORY_INDEX_MODE`、`read-only` / `ask` / 计划模式三态
  围栏、`memory_write_topic` 也进 `PLAN_BLOCKED_TOOLS`。
- `memory` 的 `DESCRIPTION` 去掉 `write_topic` 说明；新工具带一段只讲五字段与索引模式前提的短描述。

## Impact

- 代码：`src/mini_harness/tools/memory.py`（参数模型、工具定义、派发分支）、
  `src/mini_harness/tools/dispatch.py`（`PLAN_BLOCKED_TOOLS`）。
- 规格：`openspec/specs/memory/spec.md` 三处 Requirement 修改 + 一处新增（归档时 sync）。
- 测试：`tests/test_memory_index.py` 的 `action="write_topic"` 调用改为新工具；`tests/test_memory_tool.py`
  与 `tests/test_tool_registry.py` 的工具面断言；新增「schema 必填字段」判据。
- 文档：`docs/reference/memory.md` 动作表。
- 不新增运行时依赖，不改 A–F 不变量。

## Non-goals

- 不拆 `add` / `replace` / `remove`：改名后 flat 演练 10/10，无失败证据。
- 不拆 `delete_topic`：它只有一个必填字段 `topic`，不存在字段错位面。
- 不做 schema 延迟加载、宿主能力裁剪（属于 `host-tool-gating`，待 人裁）。
- 不改巩固、注入、预算、审计语义。

## 人裁项（用户已授权 agent 代裁，理由记此）

1. **工具名**：取 `memory_write_topic` 而不是 `memory_write`。当前 `write` 动作已被
   `memory-thin-tool` 删除，名字里带 `topic` 才能与 `delete_topic` 对齐、避免模型误以为写 `MEMORY.md`。
2. **`delete_topic` 留在 `memory`**：单字段动作没有错位面，单独拆工具只会增加工具数量。
3. **只拆 topic 写入**：2026-12-08 flat 演练 10/10，没有证据支持扩大改造。

## 替代过的分支

本 change 吸收 `fix/weak-model-tool-guidance` 与 `feat/memory-write-tool` 的结论（窄接口 10/10、
描述更短），但不直接合并其代码：它们改的 `action="write"` 已在 `memory-thin-tool` 中被删除。
