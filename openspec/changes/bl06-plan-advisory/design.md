# bl06-plan-advisory：design

## 1. 范围与分层

改动只落在五处，团队编排与记忆存储本身一行不碰：

- **派发层**（`src/mini_harness/tools/dispatch.py`）：`PLAN_BLOCKED_TOOLS` 从八名收敛为 `{subagent, team_spawn, team_stop}`；plan 拦截只剩一处（参数校验前的按名整只拦），原先按 `per_call_mutates` 判的第二处随 A 案删除，因为集合收窄后已无可达成员；`exit_plan_mode` 的反向闸（非计划模式调用 → `TOOL_ARGS_INVALID`）保留；拒绝文案从「再执行写操作」改为「再派生或终止执行体」。
- **折叠层**（`src/mini_harness/events/fold.py`）：新增冻结的 `PLAN_POLICY_VERSION` / `PLAN_POLICY_SECTIONS`、`fold_plan_state(events) -> (active, policy)`；`protected_header` 增加 `plan_policy` 参数，把提示段拼进**同一条** system 消息（goal 政策段之后、`append_system_prompt` 之前）。
- **写入层**（`src/mini_harness/cli/main.py:995-996`、`src/mini_harness/session/host.py:736-737`）：`plan_active is True` 时给 `plan/mode` 多写一个 `policy: PLAN_POLICY_VERSION`；退出只写 `{"active": false}`。
- **命令文案**（`src/mini_harness/commands.py:238`）：进入计划模式的回执改为「写类工具仍可用，受审批与档位约束」。
- **判据**：`tests/test_plan_policy.py`（新）、`test_plan_mode.py`、`test_team_policy_roster.py`、`test_vocabulary_reachability.py`、memory 三处、`test_cli_replay.py`。

零改动：`events/vocabulary.py`、`ToolOutcome` 词表、`protocol`、host 端点、`session/start` 的键集、`SessionSettings`、子会话派生、`todo` 投影。

## 2. 现状（measured，均在 `353ad33` 读码核过）

| # | 事实 | 赋值点 |
|---|---|---|
| 1 | 拦截集合是八个名字，含五个写类工具与三个编排工具 | `tools/dispatch.py:41-43` |
| 2 | 拦截对 `per_call_mutates=False` 的工具在参数校验前判，对 `per_call_mutates=True` 的在 `mutates()` 之后判 | `dispatch.py:72-84`、`:109-120` |
| 3 | `subagent`、`team_spawn`、`team_stop`、`send_message`、`list_agents`、`wait_agent`、`interrupt_agent` 全部 `mutates=False` | `tools/subagent.py:431`、`tools/team_messaging.py:300-365` |
| 4 | 因此审批轴（只对 `mutates` 询问）与 `read-only` 档位（`judge_fence` 对 `not mutates` 直接 ALLOWED）都看不见这三条 | `tools/fences.py:367-377`；`dispatch.py:130-180` |
| 5 | `exit_plan_mode` 非计划模式调用直接 `TOOL_ARGS_INVALID`，不触发审批 | `dispatch.py:124-128` |
| 6 | 受保护头部只从 `session/start` 取事实；`plan/mode` 当前不参与头部 | `events/fold.py:122-149`、`:151-183`、`:306-312` |
| 7 | `fold_plan_mode` 取最后一条 `plan/mode`，缺省 false；它只供派发判定 | `events/fold.py:405-411`、`loop/turn_loop.py:377` |
| 8 | 重放按「该装配点之前的前缀」重算 `fold(prefix)` 并与 `context/assembled` 逐字节比较 | `cli/main.py:1272-1286` |
| 9 | `plan/mode` 只在 CLI 命令结果、host 命令结果与批准退出三处写，payload 恰 `{active}`（本 change 只给前两处的 `active: true` 加 `policy`） | `cli/main.py:995-996`、`session/host.py:736-737`、`loop/turn_loop.py:550` |
| 10 | 子会话写自己的 `session/start`，日志里没有 `plan/mode`；子会话的 `plan_active` 由自己的前缀折出，恒 false | `loop/turn_loop.py:1126-1188`、`:434` |
| 11 | `ToolOutcome` 共 39 词（`OK` + 38 个非 OK），`DENIED_BY_PLAN` 是其一 | `tools/registry.py:39-78` |
| 12 | 现有 plan 判据把四类写工具都断成 `DENIED_BY_PLAN`；`team_stop` 零判据 | `tests/test_plan_mode.py:55-84`、`tests/test_team_policy_roster.py:331-343` |

## 3. 语义

### 3.1 硬拦三条（形状、默认值、错误）

| 面 | 值 |
|---|---|
| 集合 | `frozenset({"subagent", "team_spawn", "team_stop"})`，编译期常量 |
| 判定时点 | 参数校验之前，按名整只拦（不看 `per_call_mutates`，三条都是 `False`） |
| 结果 | `DENIED_BY_PLAN`，内容恰为「计划模式：先提交计划并获批准，再派生或终止执行体。」；不触发审批、不派发、不产生副作用（无子日志、roster 不变） |
| 拒绝内容 | 唯一的拦截分支用同一句，以「计划模式：」开头——三条硬拦都不是写操作，旧文案「再执行写操作」是误导 |
| 默认值 | `plan_active` 缺省 false（`DispatchContext`），即不拦 |
| 错误路径 | 与现状一致，不新增结果词 |

判据理由（写进 ADR）：这三条是**执行体的存续**——新建（`subagent` / `team_spawn`）与终止（`team_stop`）——而且审批与档位都看不见它们。`send_message` / `list_agents` / `wait_agent` / `interrupt_agent` 不拦：A 案只留三条；投递的绕行口作为已知代价记账。

### 3.2 释放五类写操作

`write` / `edit` / `bash` / `memory` / `memory_write_topic` 在 plan 下不再被 plan 判据拒，改由既有机制执法：

| 机制 | 计划期行为 | 依据 |
|---|---|---|
| `read-only` 档位 | 会改动的调用 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`） | `fences.py:370-377` |
| `approval=ask` | 先 `approval/request`；拒绝/问不到人是 `DENIED_BY_APPROVAL` | `dispatch.py:130-180` |
| 工作区边界 | `workspace-write` 下越界写 `DENIED_BY_FENCE`（`OUTSIDE_WORKSPACE`） | `fences.py:385-393` |
| 写前必读 + CAS | 既有 `WRITE_WITHOUT_READ` / `STALE_EDIT` | `file_tools` |
| 写作用域租约 | 冲突 `DENIED_BY_FENCE`（无 `error/fence`） | `write-scope-lease` |

`bash` 没有目标路径，仍只受档位轴与审批约束（ADR-0008），本次不改。

### 3.3 提示段：形状、推导、版本位

| 面 | 值 |
|---|---|
| 常量 | `PLAN_POLICY_VERSION = "v1"`；`PLAN_POLICY_SECTIONS: dict[str, str]`，文本冻结 |
| 事件形状 | 全 change 只有一份口径：`/plan` 写 `plan/mode {"active": true, "policy": "v1"}`；`/plan off` 与批准退出写 `{"active": false}`（不带 `policy`）；`--resume` 不写 `plan/mode` |
| 折叠 | `fold_plan_state(events) -> (active, policy)`：取最后一条合法 `plan/mode` 的 `active` 与可选 `policy`；`fold_plan_mode` 保留（返回 active），派发侧不改 |
| 注入条件 | `active is True` 且 `policy in PLAN_POLICY_SECTIONS`（`"v1"` 是唯一入表值）；否则不注入 |
| 位置 | 同一条 system 消息内：`SYSTEM_PROMPT` → persona → 工具目录 → 运行环境 → 委派声明 → goal 政策段 → **计划段** → `append_system_prompt` |
| 指纹 | 计划段进出会改变 `header_fingerprint` 与 `context/assembled`，这是有意的可观察变化 |
| 旧日志 | `policy` 缺失或未知 → 不注入；头部与改动前逐字节相同 |
| 恢复 | `--resume` 不重写 `session/start`；下一次装配用同一前缀折出同一段 |

提示段文本（v1）至少覆盖：工具目录不变、写类工具仍可用但受审批/档位/边界/CAS/租约约束、先只读探索、不写文件/不跑会改受版控文件的格式化或代码生成/不提交、**留在计划模式直到用户批准或用户自己切走**、**不得把最终计划当普通回复贴出来、也不得用散文或 `ask_user_question` 问「要不要继续」**、**优先复用既有功能与模式，不新造机制**、对话式同意不算批准、计划要决策完备、`exit_plan_mode` 唯一且最后、正文以 `#` 标题开头、复核被拒就改再交、不可用时留在计划模式请人手动切、不得用 `todo` 跟踪规划阶段、可发现事实先查证再问人。文本不写进本 design 的代码块，由实现时按这些条款冻结。

后三句（加粗那三句）对应一手原文 `dsh-base` 的 `Stay in plan mode until the user approves your plan … or switches the session mode`、`Do not paste the final plan as a plain reply or ask "should I proceed?" through prose or ask_user_question`、`Prefer existing functions and patterns over new machinery`；段文本一进日志就是 durable，现在补是零成本，将来补要升 `PLAN_POLICY_VERSION`。

**为什么删掉写入侧 `policy` 等于取消功能（D-1，2026-12-23 已签）**：注入条件是「`active` 为真**且**版本可识别」，而版本只有 `/plan` 这一个写入点能写。若把写入侧字段删掉、只保留读侧判断，折叠永远读到「无版本」→ 条件恒假 → 连新会话也不出现提示段，功能整体失效；这不是「更小的实现」，是把功能删掉。反过来只按 `active` 无条件注入，则改动前那些 `plan/mode {"active": true}` 的旧日志会折出与记录不同的头部，`replay` 必 `REPLAY_MISMATCH`（ADR-0029 的先例正是为避免这一类破坏）。两条路都不可取，所以版本位是**必要机制**：代价只是 durable 形状多一键，收益是新旧日志同时成立。

### 3.4 走出计划模式的反向闸

`exit_plan_mode` 在 `plan_active=False` 时 MUST 返回 `TOOL_ARGS_INVALID`（「计划模式未开启，不能提交计划」），MUST NOT 触发审批、MUST NOT 写 `plan/mode`。这是本次唯一保留的「反向」判据，防止提示段让模型在非计划模式误交计划。

### 3.5 作用域：只约束当前会话

- `plan/mode` 只写进发起命令的那个会话日志；子会话的 `session/start` 不含它。
- 子会话的 `plan_active` 由自己的前缀折出，恒 false；父会话进入 plan **不**改变已派生成员的派发判定。
- 父进 plan 后 `subagent` / `team_spawn` 被拒，所以不会产生「带着父 plan 状态的新成员」；已存在的成员照常按自身上下文派发。
- 子会话的 `exit_plan_mode` 仍会因自身 `plan_active=False` 被反向闸拒绝——与 DSH「子代理不能开复核」同向。
- **非目标（用户 2026-12-23 裁）：成员任务会话不提供 plan**。成员审批门恒不可用，`exit_plan_mode` 无人可批，给成员开 plan 等于死锁；零拦截下它也只剩提示词。将来若要计划的可见性，挂在**任务账本的任务字段**上（ADR-0073），不给成员加会话级 plan 状态。
- **非目标（判为独立 change `bl07-plan-allowed-gate`）：显式 `plan_allowed` 策略闸**。根会话与成员会话 `plan_allowed=False`、`/plan` 直接拒，落点参照 `session/host.py:712` 的「运行中会话拒绝」（`SESSION_BUSY`）。它改的是 host（serve）面行为、要自己的一场真实端点与 UAT，本 change 只写非目标，不动 `run_command`。

### 3.6 词表与文案

- `ToolOutcome` 仍是 39 词（`OK` + 38 个非 OK），不删 `DENIED_BY_PLAN`；可达性由 `subagent` 在 plan 下走到。
- `DENIED_BY_PLAN` 的拒绝内容改为「计划模式：先提交计划并获批准，再派生或终止执行体。」；spec 把整句钉成可断言的字面量，两处拦截分支共用同一句。
- `/plan` 回执改为「已进入计划模式：写类工具仍可用，受审批与档位约束」；`/plan off` 不变。
- `commands.py` 的命令描述不动（「进入计划模式」）。

## 4. 重放与恢复：为什么逐点相等

1. 实时装配与 `replay` 走同一个 `fold(prefix)`；计划段只依赖前缀里的 `plan/mode`，不读进程内状态、不读全量日志、不读当前注册表。
2. `fold_range` 用 `len(protected_header())` 切头部；`protected_header` 始终返回**一条** system 消息，所以计划段不会改变切片长度。
3. 新日志：`plan/mode` 带 `policy`，前缀重算与记录逐字节相等（含 `header_fingerprint`）。
4. 旧日志：`plan/mode` 不带 `policy`，折叠不注入 → 与记录逐字节相等。
5. `--resume`：不写新的 `session/start`，下一次装配的前缀含最后一条 `plan/mode`，段与中断前相同。
6. 唯一会破的情形：把段改成「每轮注入」或「从进程状态取」——两者都在判据里被 replay 与旧日志两场杀掉。

## 5. 测试策略（只在这几个 seam 上）

| seam | 判据 | 文件 |
|---|---|---|
| ② 工具注册与管线 | plan 下 `write` 走审批并成功；`read-only` 拒绝；`subagent`/`team_spawn`/`team_stop` 拒绝且审批未被询问、拒绝内容是新句；非 plan 调 `exit_plan_mode` 反向闸 | `test_plan_mode.py`、`test_team_policy_roster.py` |
| ④ 日志追加与折叠 | 段随 `plan/mode` 出现/消失；最小内容（含新增三句）；顺序在 append 之前；旧日志无段；`fold_plan_state` 的版本门 | `test_plan_policy.py` |
| ⑥ CLI 黑盒 | 含 plan 开关的日志 `replay` 逐点相等，且输出至少一条 `verified seq=`；`--resume` 后段仍在且指纹相同 | `test_cli_replay.py`、`test_cli_chat.py` |
| ⑦ 委派与目标 | 子会话日志无 `plan/mode`、`plan_active` 恒 false；父进 plan 前派生的成员写文件不被拒 | `test_plan_policy.py`、`test_team_policy_roster.py` |

memory 侧只改期望：`test_memory_tool.py`、`test_memory_consolidation.py`、`test_memory_index.py` 从 `DENIED_BY_PLAN` 改为「按档位/审批判定」，并新增一条「计划模式下 `approval=ask` 先问人」。

## 6. 变异种子（apply 收尾跑一轮，记录到 `docs/verification/bl06-plan-advisory-mutation.md`）

| # | 改法 | 期望被杀于 | 备注 |
|---|---|---|---|
| M1 | 把 `write` 加回 `PLAN_BLOCKED_TOOLS` | ②：plan 下 `write` 走审批并成功 | 核心 A 案判据 |
| M2 | 把 `edit` 加回集合 | ②：plan 下 `edit` 命中 CAS/成功而非 `DENIED_BY_PLAN` | 与 M1 不同工具，防「只测 write」 |
| M3 | 从集合删 `subagent` | ②/⑦：`subagent` 仍被拒且无子日志 | 用户点名 |
| M4 | 从集合删 `team_stop` | ②：`team_stop` 仍被拒 | 现零判据，须新增 |
| M5 | 删 `exit_plan_mode` 的反向闸 | ②：非 plan 调用仍是 `TOOL_ARGS_INVALID` 且不触发审批 | 用户点名 |
| M6 | 把 `subagent` 的拒绝结果词改成 `OK` | ④：`DENIED_BY_PLAN` 可达性 | 词表不缩 |
| M7 | 从 `ToolOutcome` 删 `DENIED_BY_PLAN` | ④：39 词计数与可达性 | 直接红 |
| M8 | `fold` 不传 `plan_policy`（永不注入） | ④：进入后段出现 | 用户点名 |
| M9 | 注入条件反相（plan 关时注入） | ④：出现/消失 | 用户点名 |
| M10 | 删 `policy` 版本门（无条件按 active 注入） | ④：旧日志头部不变 | replay 兼容 |
| M11 | 段文本删「唯一且最后」那一句 | ④：最小内容 | 用户点名 |
| M12 | 段文本删「不用 todo」那一句 | ④：最小内容 | 用户点名 |
| M13 | 把段拼在 `append_system_prompt` 之后 | ④：顺序判据 | 防被覆盖 |
| M14 | 让子会话从父会话继承 plan（写 `plan/mode` 或读父状态） | ⑦：子日志无 `plan/mode`、成员写不被拒 | 作用域 |
| M15 | 把 `memory` 加回硬拦 | ②/内存判据：plan 下按审批/档位走 | 释放五类 |
| M16 | `/plan` 写入不带 `policy` | ④：新日志段出现 | 写入层 |

判据要求：每个变异必须改变**可观察行为**；只改段内标点、或只改不影响断言的同义句，是 dud，不算存活；同一处有两条守卫（版本门 + `active`）时各改一次。

## 7. 一手引用核验（本次 propose 前实测）

| # | 语义 | 来源（一手） | 原文 | 标注 |
|---|---|---|---|---|
| S1 | 不读 plan state | `@deepseek-ai/dsh-plan-mode@0.3.0-rc.2` `src/index.ts:1-6`、`README.md:12,32` | 「Sandbox mode and approval policy enforce restrictions independently and do not read or write plan state.」 | `measured` |
| S2 | 工具目录不变 | `@deepseek-ai/dsh-base@0.3.0-rc.2` `cordis.patch.yml:355-375` | 「The tool catalog stays the same across modes for request-cache stability … those tools remain listed to keep the tool catalog unchanged.」 | `measured` |
| S3 | `exit_plan_mode` 唯一且最后 | 同上 | 「Make exit_plan_mode the only and final tool call in that assistant response」 | `measured` |
| S4 | 不用 todo 跟踪规划 | 同上 | 「Do not use todo_write to track this planning phase」 | `measured` |
| S5 | 软引导、不拦工具 | `src/index.ts:1-20`、`README.md:32` | 「every tool stays callable」 | `measured` |
| S6 | 子代理不能开复核 | `README.md:188-190` | 「Subagents cannot open the review」 | `measured` |

**取证方式**：`curl registry.npmjs.org/@deepseek-ai/dsh-plan-mode/-/dsh-plan-mode-0.3.0-rc.2.tgz`、同法取 `dsh-base@0.3.0-rc.2`；`0.3.0-rc.4` 与 rc.2 除 `package.json` 外逐文件相同（`diff -rq` 只报 version）。仓库索引（`docs/dsh-reference/`）本次只作索引，不作证据。**本仓无 `inferred` 的 dsh 语义**；唯一 `inferred` 是「提示段对模型的约束力」——它不构成可观察行为，判据只钉段文本与装配点。

**apply 前置**：无（三条语义均已 `measured`）。对齐复核仍按流程由子代理独立跑一遍，产物 `<change-id>-dsh-review.md`。

## 8. 开放决策与已知缺口

- **D-1（已签，2026-12-23）**：`plan/mode` 增加 `policy` 版本位，值固定 `"v1"`。收益是新会话有段、旧日志零破坏；代价是 durable 形状多一键。删掉写入侧字段会让注入条件恒假、功能失效（推导见 §3.3）。
- **G-1 `send_message` 绕行口**：计划期仍可向成员投递并让其开新轮。本 case 不拦；触发条件：出现「计划期指挥成员动手」的真实事故，或团队面下一次评审。
- **G-2 父进 plan 不约束已派生成员**：成员按自身 `plan_active=False` 派发。这是**有意语义**（plan 是会话级），不是缺口；规格写清并由判据守住。
- **G-3 DSH 渐进披露未对齐**：mini 的 `exit_plan_mode` 始终在目录里，DSH 在首次进入 plan 时加入。属既有简化，本 change 不改；提示段用「唯一且最后」补上体验差。
- **G-4 成员会话无 plan（非目标）**：交办给任务账本的任务字段，不在本 change 开；显式 `plan_allowed` 策略闸另立 `bl07-plan-allowed-gate`。
