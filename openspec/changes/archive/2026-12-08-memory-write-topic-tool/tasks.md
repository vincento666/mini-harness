# Tasks: memory-write-topic-tool

## 1. 工具面（切片 1，seam ②）

- [x] 1.1 红：`memory_write_topic` 的 JSON schema `required` 含 `scope/topic/title/summary/content`；缺任一字段返回 `TOOL_ARGS_INVALID`；`memory` 的 `action` 不再接受 `write_topic`（参数校验阶段拒绝，允许值里没有它）；`PLAN_BLOCKED_TOOLS` 含新工具
- [x] 1.2 绿：`WriteTopicArgs`、`ToolDefinition`、`_memory_write_topic`、`MemoryArgs` 收窄与校验分支删除、`dispatch.PLAN_BLOCKED_TOOLS`

## 2. 语义回归（切片 2）

- [x] 2.1 红：新工具在 flat 下 `MEMORY_INDEX_MODE`；超 16 KiB / 索引超限 `MEMORY_FULL` 且不写半份；同 slug 原位替换与多行合并；两笔写入之间失败文案；read-only / ask / 计划模式三态
- [x] 2.2 绿：复用 `_write_topic`，不改写入顺序与文案

## 3. 测试与文档迁移（切片 3）

- [x] 3.1 把 `tests/test_memory_index.py` 里 `action="write_topic"` 的调用改为 `memory_write_topic`（断言正文不变）
- [x] 3.2 同步 `tests/test_memory_tool.py` / `tests/test_tool_registry.py` 的工具面与词表断言（另含 `test_cli_config.py`、`test_cli_run.py`、`test_session_assembly.py` 的精确工具清单）
- [x] 3.3 更新 `DESCRIPTION`、`docs/reference/memory.md` 动作表（`docs/reference/memory-track.md` 同步）

## 4. 收尾（固定四项）

- [x] 4.1 真实端点：OpenRouter `qwen/qwen3.8-27b`，索引模式 10 条自然提示 **10/10**、flat 10 条回归 10/10，记录 `docs/verification/memory-write-topic-tool-real-endpoint.md`
- [x] 4.2 UAT（独立代理跑、独立判决）：S1 PASS · S2 PASS WITH FINDINGS · S3/S4/S5 PASS，无 FAIL；记录 `docs/verification/memory-write-topic-tool-uat.md`
- [x] 4.3 变异一轮并记录 `docs/verification/memory-write-topic-tool-mutation.md`：6/6 全杀，还原前逐轮看 `git status`
- [x] 4.4 Learning Gate：`NO-PROMOTION`（收件箱仍超 15 条，先消化；本件无新增可执行教训）
