# bl06-plan-advisory：proposal

> 基线：`exp/agent-team-0.1.5@353ad33`（`git rev-parse` 与远端 head 一致）。决策：**A 案（团队特化）**——计划模式从「硬拦写类工具」收敛为「硬拦编排类工具 + 提示段引导」。本 change 只出规格与路线，不含实现；分支 `change/bl06-plan-advisory`。

## 决策状态

用户已定稿（2026-12-23）：plan 下只保留 `subagent` / `team_spawn` / `team_stop` 三条硬拦；`write` / `edit` / `bash` / `memory` / `memory_write_topic` 不再受 plan 约束；`DENIED_BY_PLAN` 保留；新增由 `plan/mode` 推导的提示段；明确 plan 不跨会话继承。

**已签机制口径 D-1（2026-12-23 人裁）**：为了让**改动前**含 `plan/mode` 的旧日志继续逐点重放相等（ADR-0029 的先例），`/plan` 写入的 `plan/mode` 增加 `policy` 版本位，值固定 `"v1"`，折叠只在 `active=true` 且版本可识别时注入提示段。不加该位，旧日志会 `REPLAY_MISMATCH`；更关键的是**删掉写入侧字段等于关掉注入条件**——折叠永远读不到可识别版本，新会话也不会出现提示段，功能失效（推导见 design §3.3）。这是机制而非语义；`"v1"` 是唯一可识别值，改文案才升 `v2`。

**本文件依 2026-12-23 对齐复核（GAPS：1 blocker / 5 major / 6 minor）修订**：词表计数改 39、ADR 走「新开 ADR-0077 + supersede 0041」、提示段补三句、拒绝文案改准确表述、replay 判据加防空过断言；复核报告随本分支落在 `docs/verification/bl06-plan-advisory-dsh-review.md`。

## 做什么

- **硬拦收敛为三条**：`subagent`（子会话继承工具表）、`team_spawn`（新建可写执行体）、`team_stop`（终止执行体）。三者 `mutates=False`，审批轴与 `read-only` 档位都看不见它们，plan 是唯一闸。被拒仍是 `DENIED_BY_PLAN`，内容以「计划模式：」开头，副作用不发生。
- **拒绝文案改准确**：三条硬拦都不是写类，`DENIED_BY_PLAN` 的内容从「再执行写操作」改成「计划模式：先提交计划并获批准，再派生或终止执行体。」；spec 把整句钉成可断言的字面量。
- **释放五类写操作**：`write` / `edit` / `bash` / `memory` / `memory_write_topic` 在 plan 下照常进入派发，强制力交给 approval、`read-only` 档位、工作区边界、写前必读 + CAS、写作用域租约；`bash` 仍只受档位轴约束（ADR-0008）。
- **提示段由 `plan/mode` 推导**：进入计划模式后的下一次装配在受保护头部注入一段计划规则；`plan/mode {"active": false}` 后的下一次装配消失。提示段 MUST NOT 写进 `session/start`，MUST NOT 改变 `session/start.tools`（工具目录在两种模式下相同）。
- **提示段最小内容**：工具目录不变（写类工具仍在目录里，只是受审批与档位约束）；`exit_plan_mode` 必须是该条回复中唯一且最后的工具调用；不得用 `todo` 跟踪规划阶段；**留在计划模式直到用户批准或用户自己切走**；**不得把最终计划当普通回复贴出来、也不得用散文或 `ask_user_question` 问「要不要继续」**；**优先复用既有功能与模式，不新造机制**。另含「对话式同意不算批准」「复核不可用时留在计划模式请人手动切」。
- **作用域写清**：plan 只约束当前会话；`plan/mode` 不写进子会话日志，子会话 `plan_active` 恒为 false，父会话进入 plan 不改变已派生成员的派发判定。
- **词表不缩**：`ToolOutcome` 保持 39 词（`OK` + 38 个非 OK），`DENIED_BY_PLAN` 保留且仍可达（由 `subagent` 走到）。
- **ADR 走推翻路径**：新开 `docs/adr/0077-plan-mode-only-blocks-orchestration.md` 承接本决策；`docs/adr/0041-plan-mode-blocks-writes-before-dispatch.md` **保留原文**、只把 frontmatter 改成 `status: superseded by ADR-0077`（本仓 5 例推翻都是这个做法，ADR-FORMAT 也要求「推翻就新开一份并在旧份标 superseded」）。

## 不做什么

- **不给成员任务会话提供 plan（non-goal，用户 2026-12-23 裁）**：成员会话没有会话级 plan；将来若要可见性，挂在**任务账本的任务字段**上（ADR-0073），不给成员加 plan 状态。理由：成员的审批门恒不可用，`exit_plan_mode` 无人可批，等于死锁；且零拦截下 plan 对成员只剩提示词。
- **不做显式 `plan_allowed` 策略闸（判为独立 change）**：根会话与成员会话 `plan_allowed=False`、`/plan` 直接拒，位置参照 `session/host.py:712` 的「运行中会话拒绝」（`SESSION_BUSY`）逻辑。它改的是 host（serve）面行为，要自己的一场真实端点与 UAT，另立 `bl07-plan-allowed-gate`；本 change 只把它写成非目标（见 design §3.5）。
- 不拦 `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`（A 案只留三条）。`send_message` 在计划期仍能投递、能让 idle 成员开新轮——这是**已知代价**，写进 ADR-0077 的 Consequences，触发条件出现再裁。
- 不改 `exit_plan_mode` 的审批形状、`plan/mode` 的整值替换语义、`/plan` 与 `/plan off` 的命令面；不新增事件类型、不改 `protocol`、不改 host 端点。
- 不做 DSH 的「`exit_plan_mode` 渐进披露」（mini 的该工具始终在目录里，属既有简化），不改 `todo` 投影的轮作用域。
- 不把 plan 状态塞进 `SessionSettings` 或向子会话传播；不做 fork（ADR-0035）。
- 不重写团队编排、记忆存储、审批实现；不为「计划期试跑只读命令」新增专用工具。

## DSH 对照（一手包源码，measured）

- `@deepseek-ai/dsh-plan-mode@0.3.0-rc.2` `src/index.ts:1-6`、`README.md:12,32`：「Sandbox mode and approval policy enforce restrictions independently and **do not read or write plan state**」；「**every tool stays callable**」。→ **DSH 不拦任何工具**，mini 的三条硬拦是**有意偏离**，不是对齐项。
- `@deepseek-ai/dsh-base@0.3.0-rc.2` `cordis.patch.yml:355-375`：「The tool catalog stays the same across modes for request-cache stability … those tools remain listed to keep the tool catalog unchanged」「Do not use todo_write to track this planning phase」「Make exit_plan_mode the only and final tool call in that assistant response」。→ 提示段内容与 mini 一致，**本 change 直接照抄语义**。
- 「一个都不拦」不照抄：mini 没有 DSH 那种把 sandbox/approval 与编排动作绑起来的策略层，`subagent` / `team_spawn` 会派生不受本会话 plan 约束的执行体。这是 mini 的**必要加强**，代价与边界见 ADR-0077。

## 风险与代价

- 安全性弱于「全拦」：`approval=auto` + `workspace-write` 下，模型可在计划期直接写文件。这是 A 案的选择——plan 不再重复执法，真正的闸是审批与档位；提示段把「先探索再提交」变成软约束。
- 计划期可 `send_message` 指挥已存在的成员干活（成员自身 `plan_active=False`）；本 change 只记账不拦。
- 旧日志：无 `policy` 版本位的 `plan/mode` 折叠后**没有**提示段（头部逐字节不变，重放照旧）；改动前的计划会话不会获得新提示。
- 文案一进日志就是 durable：提示段文本冻结，改文案必须升 `PLAN_POLICY_VERSION`。

## 规模

- 代码：`tools/dispatch.py` 集合一行 + 两处拒绝文案；`events/fold.py` 提示段常量 + `fold_plan_state` + `protected_header` 参数；`commands.py` 一行回执文案；`cli/main.py` 与 `session/host.py` 两个写入点加 `policy`。
- 判据：改写 `test_plan_mode.py`、`test_team_policy_roster.py`、`test_vocabulary_reachability.py`、memory 三处期望；新增 `tests/test_plan_policy.py`；`test_cli_replay.py` 补两场。
- 规格：`assistant-tools` 2 改 4 增、`memory` 1 删 1 增 1 改。
- 文档：新增 ADR-0077、ADR-0041 标 superseded、`docs/reference/plan-and-todo.md`、三份参考文档的计划口径、UAT 骨架、复核报告。
