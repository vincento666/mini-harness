# mem4-transcript-recall：会话流水召回（默认关闭）

## Why

记忆侧已让事实可写（MEM1/1b）、可索引（MEM2b）、可巩固（MEM3）；但「上次那个项目怎么做的」「上次那条命令是什么」仍只能靠当前上下文。会话日志是不变量 A 的唯一真源，跨会话线索本来就在 `sessions/*.jsonl` 里，只是没有模型可用的只读入口。

**触发现状：未满足。** roadmap 要求「≥ 2 次真实『想不起上次』」；本机未记录到这类场次（0/2）。本 change 按 MEM2b 先例，以「人裁提前」为进入条件，效果由真实端点与 UAT 补证。

**隐私前置：未过审。** 跨会话检索会读到用户原文与工具输出。本提案把项目过滤、脱敏、默认关闭、可搜字段列为可审项，人批后才进入 apply。

## What Changes

- **新工具 `recall(query, limit=5)`**（只读）：扫描当前会话目录的 JSONL，返回 `session_id#seq + 片段`。不建索引、不向量化、不把整段流水注入上下文。
- **项目锚**：`session/start.payload` 新增 `project_root`（绝对发现根）。`recall` 只认 `project_root` 与当前会话相等的日志；旧日志没有该字段则跳过，不倒别的项目。
- **过滤与脱敏**：只扫当前 `session_dir`；排除当前会话；命中片段先过密钥/令牌正则，空白折叠后截到 200 码点；工具输出只回片段与 seq，不回整块。
- **默认关闭**：`[memory] recall = false`。关闭时工具不进工具表；开启时 `session/start.tools` 含 `recall`，可审计。无 CLI flag。
- **明确不做**：SQLite / FTS5 / 向量索引、跨项目或跨用户检索、UI 内容搜索与防抖、分页游标、相关性排序模型、自动摘要、删除或归档日志、把命中写回记忆。
- **DSH 对照**：DSH 有 `@deepseek-ai/dsh-session-query-sqlite`（`searchSessions` / `searchEvents`，FTS5；出厂配置 `openAt: never`，搜索返回 `SESSION_QUERY_SEARCH_DISABLED`；**无调用方授权**，由模型工具面自己控权）。mini 取「默认关闭 + 后端只回命中 + 工具强制项目边界」，简化掉 FTS5 索引、相关性排序与游标，代价记 ADR 0054（线性扫描 + 时间倒序 + 上限 20）。出处：<https://www.npmjs.com/package/@deepseek-ai/dsh-session-query-sqlite>（0.0.1-rc.1，2026-12-06 核）。

## Impact

- 代码：新增 `src/mini_harness/recall.py`（扫描/过滤/脱敏/片段）与 `src/mini_harness/tools/recall.py`；`config/{load,layering,assembly}.py` 加 `[memory] recall`；`loop/turn_loop.py` 写 `project_root`；`session/assembly.py` 传开关。
- 规格：`memory` ADDED 一条；`cli` MODIFIED `session/start` 参数（顺带把滞后的 `goal_policy` 版本从 `"v2"` 修正为 `"v3"`）；`config-layering` MODIFIED 可配键表。
- 文档：`docs/reference/memory.md`、`docs/roadmap.md` MEM4 行、ADR 0054。
- 测试：`tests/test_recall.py`（seam ②，纯逻辑经工具）；`test_cli_run.py` 的 payload 键集合；`test_session_assembly.py`；配置校验。

## Non-goals

SQLite / FTS5 / 向量、跨项目、跨用户、UI 搜索、分页、语义排序、自动摘要、日志删除/归档、把命中注入为记忆、对 `recall` 做审批（只读）。

## 人裁（2026-12-06 已决）

1. **进入方式**：**人裁提前**，进入 apply。**不记为「触发条件已满足」**：本机真实「想不起上次」证据仍是 0/2，作为已知缺口保留；裁决理由是生产级同规格机制（DSH `dsh-session-query-sqlite`）把内容搜索默认关闭（`openAt: never`，搜索返回 `SESSION_QUERY_SEARCH_DISABLED`）且明写无调用方授权，说明该能力需要「默认关闭 + 工具层强制项目边界」的安全实现。效果由真实端点与 UAT 补证。
2. **可搜字段**：三类都搜——`user/message`、`tool/result`、`model/response`。
3. **项目定义**：**发现根 = 启动目录**，不是 git root；共同父目录启动共享边界，记入 ADR 0054 与 UAT 场次 7。
4. **简化**：接受线性扫描 + 时间倒序 + 200 份上限，相对 DSH FTS5 / 相关性排序的代价记 ADR 0054。
5. **开关与脱敏**：`[memory] recall = false` 默认关闭；脱敏按本 proposal 的六类正则执行，best-effort、不承诺完整。
