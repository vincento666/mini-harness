# MEM3 前置：日常使用演练，积累真实 topic（2026-11-30）

**目的**：MEM3（离线巩固）的进入条件之一是「MEM2 归档且真实 topic ≥ 10」。本演练用真实端点跑一组
日常主题会话，让模型自己往记忆里写 topic，把条件攒够，同时记录真实使用暴露的问题。

**环境**：`.tmp/mem3-drill/project`（gitignored 的演练项目，索引模式起步，预置 `project-overview`），
真实端点 `openrouter / qwen/qwen3.8-27b`，每轮独立 `--session-dir`，共 25 个会话目录（含失败重试）。
**回读验证**：另起新会话问「测试与门禁约定」，session `ac3af4731c9747ddba755bad702e1db6`。

## 结果

- **10 个真实 topic**，索引 `MEMORY.md` **1270 字节 / 10 条**（上限 4096 / 32），`memory lint` 退出码 **0**。
- topic 清单与字节：`package-manager` 102、`testing-gates` 93、`commit-conventions` 148、`database-policy` 76、
  `docs-process` 66、`context-budget` 82、`release-process` 66、`logging-policy` 80、`secrets-policy` 76、
  `dependency-policy` 198、`project-overview` 81（注：共 11 个文件，其中 `dependency-policy` 为追加的一条，
  索引 10 条对应 10 个 topic）。
- **回读会话**：`memory/loaded` `kind=index`、`bytes=1270`、`topics=10`；模型 `read(testing-gates)`、
  `read(release-process)`、`search("门禁")`，并用 `grep` 直接搜 `Memory dir`；回答正确（pytest + pytest-asyncio、
  95% 地板、四道门禁全绿、main 受保护），并**如实指出记忆里没写四道门禁的明细**，没有编造。

## 演练暴露的问题（未在本轮改代码）

1. **`write` 的 `content` 容易被漏掉**：首轮 12 次里 6 次返回
   `TOOL_ARGS_INVALID … write 需要 content`。日志显示模型改用 `replace` 的字段
   （`old_string` / `new_string`），把事实写进 `summary`；换更明确的提示后仍有 2 次失败，
   给严格 JSON 示例也未纠正。最后用首轮成功的短提示补到 10 条。
   **根因假设**：`MemoryArgs` 把五个 action 合在一个模型里，`content` 在 schema 上可选（`append` 用），
   description 没点名「write 必填、且不是 old_string/new_string」。建议后续小 change 收口：
   按 action 强调必填字段，或给 write 单独字段名/参数校验提示。
2. **一次 `PROVIDER_TRANSPORT`**（release-process 首次），重试即过——端点侧偶发，不是 harness 缺陷。
3. 模型会主动用 `grep` 搜 `Memory dir`，说明「Memory dir 是唯一绝对路径」的注入形状可用。

## 结论与下一步

- MEM3 进入条件「MEM2 已归档 + 真实 topic ≥ 10」**已满足**（MEM2 于 2026-11-30 归档并合入 `main`）。
- 是否现在开 MEM3 由人裁；演练库 `.tmp/mem3-drill/` 可保留给 MEM3 的巩固/对账测试复用。
- 问题 1 已记入 `docs/lessons.md` 收件箱（L-110），等排期决定是并入 MEM3 前置小修还是独立 change。
