# bl06-plan-advisory：proposal

> 基线：`exp/agent-team-0.1.5@353ad33`（`git rev-parse` 与远端 head 一致）。决策：**A 案（团队特化）**——计划模式从「硬拦写类工具」收敛为「硬拦编排类工具 + 提示段引导」。本 change 只出规格与路线，不含实现；分支 `change/bl06-plan-advisory`。

## 决策状态

用户已定稿（2026-12-23）：plan 下只保留 `subagent` / `team_spawn` / `team_stop` 三条硬拦；`write` / `edit` / `bash` / `memory` / `memory_write_topic` 不再受 plan 约束；`DENIED_BY_PLAN` 保留；新增由 `plan/mode` 推导的提示段；明确 plan 不跨会话继承。

**待人审签署的机制口径 D-1**：为了让**改动前**含 `plan/mode` 的旧日志继续逐点重放相等（ADR-0029 的先例），`/plan` 写入的 `plan/mode` 增加可选 `policy` 版本位，折叠只在 `active=true` 且版本可识别时注入提示段。不加该位，旧日志会 `REPLAY_MISMATCH`。这是机制而非语义；若人裁「旧日志可以破一次」，删掉版本位即可，语义不变。

## 做什么

- **硬拦收敛为三条**：`subagent`（子会话继承工具表）、`team_spawn`（新建可写执行体）、`team_stop`（终止执行体）。三者 `mutates=False`，审批轴与 `read-only` 档位都看不见它们，plan 是唯一闸。被拒仍是 `DENIED_BY_PLAN`，内容以「计划模式：」开头，副作用不发生。
- **释放五类写操作**：`write` / `edit` / `bash` / `memory` / `memory_write_topic` 在 plan 下照常进入派发，强制力交给 approval、`read-only` 档位、工作区边界、写前必读 + CAS、写作用域租约；`bash` 仍只受档位轴约束（ADR-0008）。
- **提示段由 `plan/mode` 推导**：进入计划模式后的下一次装配在受保护头部注入一段计划规则；`plan/mode {active:false}` 后的下一次装配消失。提示段 MUST NOT 写进 `session/start`，MUST NOT 改变 `session/start.tools`（工具目录在两种模式下相同）。
- **提示段最小内容**：工具目录不变（写类工具仍在目录里，只是受审批与档位约束）；`exit_plan_mode` 必须是该条回复中唯一且最后的工具调用；不得用 `todo` 跟踪规划阶段。另含「对话式同意不算批准」「复核不可用时留在计划模式请人手动切」。
- **作用域写清**：plan 只约束当前会话；`plan/mode` 不写进子会话日志，子会话 `plan_active` 恒为 false，父会话进入 plan 不改变已派生成员的派发判定。
- **词表不缩**：`ToolOutcome` 保持 38 词（`OK` + 37 个非 OK），`DENIED_BY_PLAN` 保留且仍可达（由 `subagent` 走到）。
- **ADR-0041 改写**：从「mini 选择相反」改为本 case 的依据与代价，状态 `proposed → accepted`。

## 不做什么

- 不拦 `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`（A 案只留三条）。`send_message` 在计划期仍能投递、能让 idle 成员开新轮——这是**已知代价**，写进 ADR-0041 的 Consequences，触发条件出现再裁。
- 不改 `exit_plan_mode` 的审批形状、`plan/mode` 的整值替换语义、`/plan` 与 `/plan off` 的命令面；不新增事件类型、不改 `protocol`、不改 host 端点。
- 不做 DSH 的「`exit_plan_mode` 渐进披露」（mini 的该工具始终在目录里，属既有简化），不改 `todo` 投影的轮作用域。
- 不把 plan 状态塞进 `SessionSettings` 或向子会话传播；不做 fork（ADR-0035）。
- 不重写团队编排、记忆存储、审批实现；不为「计划期试跑只读命令」新增专用工具。

## DSH 对照（一手包源码，measured）

- `@deepseek-ai/dsh-plan-mode@0.3.0-rc.2` `src/index.ts:1-6`、`README.md:12,32`：「Sandbox mode and approval policy enforce restrictions independently and **do not read or write plan state**」；「**every tool stays callable**」。→ **DSH 不拦任何工具**，mini 的三条硬拦是**有意偏离**，不是对齐项。
- `@deepseek-ai/dsh-base@0.3.0-rc.2` `cordis.patch.yml:355-375`：「The tool catalog stays the same across modes for request-cache stability … those tools remain listed to keep the tool catalog unchanged」「Do not use todo_write to track this planning phase」「Make exit_plan_mode the only and final tool call in that assistant response」。→ 提示段内容与 mini 一致，**本 change 直接照抄语义**。
- 「一个都不拦」不照抄：mini 没有 DSH 那种把 sandbox/approval 与编排动作绑起来的策略层，`subagent` / `team_spawn` 会派生不受本会话 plan 约束的执行体。这是 mini 的**必要加强**，代价与边界见 ADR-0041。

## 风险与代价

- 安全性弱于「全拦」：`approval=auto` + `workspace-write` 下，模型可在计划期直接写文件。这是 A 案的选择——plan 不再重复执法，真正的闸是审批与档位；提示段把「先探索再提交」变成软约束。
- 计划期可 `send_message` 指挥已存在的成员干活（成员自身 `plan_active=False`）；本 change 只记账不拦。
- 旧日志：无 `policy` 版本位的 `plan/mode` 折叠后**没有**提示段（头部逐字节不变，重放照旧）；改动前的计划会话不会获得新提示。
- 文案一进日志就是 durable：提示段文本冻结，改文案必须升 `PLAN_POLICY_VERSION`。

## 规模

- 代码：`tools/dispatch.py` 集合一行；`events/fold.py` 提示段常量 + `fold_plan_state` + `protected_header` 参数；`commands.py` 一行文案；`cli/main.py` 与 `session/host.py` 两个写入点加 `policy`。
- 判据：改写 `test_plan_mode.py`、`test_team_policy_roster.py`、`test_vocabulary_reachability.py`、memory 三处期望；新增 `tests/test_plan_policy.py`；`test_cli_replay.py` 补两场。
- 规格：`assistant-tools` 2 改 4 增、`memory` 1 删 1 增 1 改。
- 文档：ADR-0041、`docs/reference/plan-and-todo.md`、UAT 骨架。
