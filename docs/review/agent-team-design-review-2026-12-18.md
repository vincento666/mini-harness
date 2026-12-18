# Agent Team 四份设计文档 · 全量评审（2026-12-18）

> **性质**：只读评审。没有改任何源码、没有提交、没有推分支；本文件是唯一新增文件，未跟踪、未提交。
> **基线**：`integration/nightly-2026-12-18@24db8fe`；Phase 1.1 代码 `change/subagent-live-registration@b273797`；Phase 0 ADR 与评审包 `exp/agent-team-0.1.5@4b7f77c`（ADR-0071/0072/0073）。
> **行号口径**：正文里标 `b273797:#L` 的行号以该提交为准；未标行号的引用指工作树（`main@dd45448`）的同一段代码，未逐行核对偏移。

**被评文档与引用文件**（代码链接指向工作树，行号仍以各分支提交为准）：

| 简称 | 路径 |
| --- | --- |
| README / 01 / 02 / 03 | [README.md](file:///workspace/mini-harness-ft7dlh6l/.attachments/file_th0sqouxcfsf1f-9abb1d64/file_th0sqouxcfsf1f_README.md) · [01-roadmap.md](file:///workspace/mini-harness-ft7dlh6l/.attachments/file_yr61l3ps-wjymj-c4c27e35/file_yr61l3ps-wjymj_01-roadmap.md) · [02-architecture-and-boundaries.md](file:///workspace/mini-harness-ft7dlh6l/.attachments/file_zk3b51ns8ocm-4-357597d1/file_zk3b51ns8ocm-4_02-architecture-and-boundaries.md) · [03-decisions-and-risks.md](file:///workspace/mini-harness-ft7dlh6l/.attachments/file_1qzyd1qqs1f-fh-f200146f/file_1qzyd1qqs1f-fh_03-decisions-and-risks.md) |
| 委派 / 宿主 / 端点 | [delegation.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/session/delegation.py) · [session/host.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/session/host.py) · [cli/host.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/cli/host.py) |
| 消息消费者 | [goals.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/goals.py) · [tools/goal.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/tools/goal.py) · [tools/memory.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/tools/memory.py) · [fold.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/events/fold.py) · [writer.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/events/writer.py) |
| 轮循环 / 组件 | [turn_loop.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/loop/turn_loop.py) · [components.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/components.py) · [subagent.py](file:///workspace/mini-harness-ft7dlh6l/src/mini_harness/tools/subagent.py) |
| 壳 | [SubagentDirectory.tsx](file:///workspace/mini-harness-ft7dlh6l/shell/src/components/SubagentDirectory.tsx) · [workspaces.ts](file:///workspace/mini-harness-ft7dlh6l/shell/src/core/workspaces.ts) |
| 基线文档（仅分支） | `docs/agent-team-phase0-2026-12-18.md`、`openspec/changes/subagent-live-registration/*`、`docs/verification/subagent-live-registration-{uat,mutation,real-endpoint}.md`（均在 `b273797` / `exp/agent-team-0.1.5`，工作树无） |

## 0. 结论先行

**方向成立。** 三条主结论（一套运行时两套策略面、Phase 1 先补运行中可见、Phase 3 才上验证门与账本）与 ADR-0071/0072/0073 的收窄结论一致，没有发现需要推翻路线的地方。

**但四处假设与已落地代码对不上，会让 Phase 1.2 / Phase 2 按错的形状开工**：

1. **「停止子会话」没有任何 change 承载**。Phase 1 的产品承诺里写了、1.2 写了「复用既有取消能力」，但既有取消只认根会话，1.1 又明确不做子会话取消。这是最硬的一处断链（B-01）。
2. **1.1 的活条目是只读快照，文档却当成可复用句柄**。`ChildEntry` 没有 cancel、没有 idle、`status` 是常量、名字要另加；文档反复写的 `SessionHandle` 与 `AgentSession` 在 `src/` 里根本不存在（B-02）。
3. **团队消息会同时破坏日志单点 `seq` 与「目标权威」**。`message_source_of` 对未知 kind 一律回落成人类，队友消息开启的轮会被判成 `human_driven=True`，从而让 Lead 获得创建/改写 `goal` 的权威；ADR-0072 列的四处消费者漏了这一处（B-03）。
4. **`maxMembers 16` 与「每父 8 活子」互相打脸**，而预算/熔断被排到 Phase 3——先放开并发、后装刹车（B-04）。

**另有两处治理问题**：四份文档只以 `.attachments/` 上传残留躺在 `origin/exp/agent-team` 上（不在 `docs/`）、`docs/roadmap.md` 与 `docs/CURRENT.md` 对这条轨零提及（B-05）；Phase 1.1 不满足归档判据（真实端点 BLOCKED、缺 DSH 对齐复核与两轴 code-review 记录），而 Phase 2 的 DoR 写着「Phase 1 已归档」（B-06）。

**量级**：阻断 6、应改 12、建议 6；对应 9 个 change 提案（其中 3 个是对既有拟立 change 的范围修订）；另有 10 项**明确不需要改**，列在 §6，避免过度返工。

---

## 1. 评审范围、方法与证据等级

**评了什么**：四份文档逐节对读（术语、阶段编号、依赖、完成判据、决策、风险）；与 ADR-0071/0072/0073、`docs/agent-team-phase0-2026-12-18.md`、Phase 1.1 的 proposal/design/spec delta/tasks/verification 对读；与 `b273797` 的实现逐点核对；与工作树里受影响的既有消费者（`goals.py` / `memory.py` / `fold.py` / `turn_loop.py` / `cli/host.py` / 壳投影）核对「文档说 A、代码做 B」。

**证据等级**（按团队「只认可执行证据」的口径自助标注）：

| 判断 | 证据 |
| --- | --- |
| 代码事实（行号、类型不存在、上限值、消费者行为） | **measured**：`git show b273797:<file>`、`git ls-tree`、`grep` 逐条核对 |
| 1.1 的验收状态 | **measured**：`tasks.md` 4.1–4.4、`real-endpoint.md` 判决 BLOCKED、`mutation.md` 6 种子、`uat.md` 12 项观察 |
| DSH 对齐度 | **inferred / 二手**：沙箱内无 DSH 一手仓库，只有 `docs/dsh-reference/`（二手）与 proposal 的转述；本报告只评「文档的归属与证据等级」，**不代替**一手逐条复核（那正是 C-09） |
| 产品取舍（是否该做、优先级） | **judge**：按 route/ADR 既定边界给的判断，不越界扩大 |

**没有做的事**：不重跑门禁（工作树不是评审基线）；不评判壳的视觉；不评判 1.1 的代码质量（那是两轴 code-review 的范围，且它缺失，见 B-06）。

---

## 2. 阻断（6 条）

### B-01 「停止子会话」无人拥有，1.2 引用的能力不存在

- **文档位置**：`01-roadmap.md` §3 阶段表（Phase 1 行「停止子会话」）、§4「1.2 `subagent-live-visibility`」目标句「可调用既有取消/停止能力」；`02-architecture-and-boundaries.md` §11 复用表（「`HostState` / `SessionHandle` / …取消与超时语义」）。
- **代码事实**：`_cancel_session` 与 `_delete_session` 都只查 `state.sessions`（`b273797:src/mini_harness/cli/host.py#L897`、`#L913`），运行中子会话不在该表 → 404；子会话的 `cancel` 是 `spawn` 内的局部 `asyncio.Event`，没有句柄外露；1.1 的 `ChildEntry` 又刻意不持有 `HostSession`（`b273797:src/mini_harness/session/host.py#L276`）。1.1 的 proposal「明确不做」里已写明「不做对子会话的 cancel / DELETE（停止仍只靠父轮取消传播）」。
- **影响**：Phase 1 验收表里的「可见、可看、**可停**」三件只落了前两件；1.2 会按「复用既有能力」开工，然后发现要动宿主控制面并返工；Phase 2 的 `interrupt_agent` 与 Phase 4 的「人直接打断成员」全都坐在同一条不存在的缝上。
- **建议动作**：立 `subagent-live-control`（C-02），把「运行中子会话的取消通道」作为独立 change 补齐；1.2 的措辞改成「调用本 change 新增的取消能力」。

### B-02 1.1 的活条目形状与 Phase 2 的成员控制面冲突，且被文档描述成「复用 SessionHandle」

- **文档位置**：`01-roadmap.md` §4「2.1」的「复用同一 `AgentSession`、`SessionHandle`、装配与日志」；`02` §11 复用表；1.1 的 spec delta「`status` 在运行期间恒为 `running`」；`01` §4「2.1」的「命名、**持久**、可交互」。
- **代码事实**：`ChildEntry` 只有 `log` + 6 个标量，`status` 写死 `SESSION_RUNNING`（`b273797:session/host.py#L276-307`）；没有名字、没有 `idle`、没有 cancel、没有队列；`SessionHandle` 与 `AgentSession` 在 `src/` 全域 grep **零命中**（实际类型是 `SessionEnv` / `HostSession`，Phase 0 评审包 §4 偏差 #1 已记过，四份文档未改）。
- **影响**：2.1 不是「复用」，而是（a）要改写 1.1 刚写进主规格的「恒为 running」条款，（b）要新建第二张注册表或把 `ChildEntry` 升级成可控制条目，（c）「持久」这个词在 R-1 下不成立——成员只活在宿主进程内，重启即消失；如果产品文案按「持久」卖，Phase 2 交付的是虚假承诺。Phase 4 的「teammate 冷恢复」同样被这条 shape 挡住：DSH 那边靠 `subagent/descriptor`（子会话内、模型不可见、记录 one-shot/continuable 与冷恢复所需组合）+ `subagent/catalog`（父会话），见 `docs/dsh-reference/DSH运行时架构剖析.html`，mini 这两个都没有。
- **建议动作**：立 `team-member-surface`（C-06）把 `ChildEntry` 升成成员条目并定 roster 归属；文档把「持久」改成「跨轮存活（进程内）」，并把重启语义写成明文。

### B-03 团队消息载体与 `turn_loop`、目标权威、日志单点 `seq` 三处冲突

- **文档位置**：ADR-0071「两个策略面的差异只允许出现在策略实现与其暴露的工具面里，**不得渗进 `turn_loop`**」；`02` §4「轮循环」行的「成员消息在**步/轮边界**投递」；ADR-0072 的「现有消费者必须逐条核对」四处清单；`01` §4「2.2」。
- **代码事实**（逐条）：
  1. **边界投递必须在 `turn_loop` 里落钩子**。`_dispatch_batch` 在每步开头重读日志并构造 `DispatchContext`（`turn_loop.py#L351-382`），消息在步边界投递只能挂在这里或其上游——这与 ADR-0071 的「不得渗进」措辞直接冲突。这里不是「重写」，但确实是改。
  2. **目标权威泄漏**。`message_source_of` 只认 `goal`，其余一律回落 `{"kind": "user"}`（`goals.py#L343-350`）；`opened_by_human` 据此判定轮是否由人开启（`goals.py#L327-340`）。于是「队友消息唤醒 Lead 的轮」→ `human_driven=True` → `goal` 的 `create` / `update` 人专属动作放行（`tools/goal.py#L80-90`、`#L120-130`，判据是「只有人类开口的段才能创建/改写目标」）。这等于把目标权威发给 teammate，与 D2/D7 的「父/Lead 模型不得代答、不得自批」同族。
  3. **记忆证据池**。`memory._evidence_texts` 把 `user/message` 当记忆证据（`tools/memory.py#L254-260`）——队友消息可以成为「用户说过」的证据。
  4. **壳投影说假话**。`fold._body_message` 把每条 `user/message` 渲染成 `role=user`（`events/fold.py#L191-193`）——Lead 会话里队友的话会显示成用户气泡，除非壳按 `source.kind` 单独渲染；2.3 没有这条要求。
  5. **写者与 `seq`**。`EventLog.append` 在实例内存里分配 `seq`（`events/writer.py#L104-126`）。消息必须经**接收方自己的 `EventLog` 实例**落账（子会话在 `ChildEntry.log`、根会话在 `handle.log`），另开实例或另开文件句柄会撞 `seq`；而且只能经 `run_turn(user_message=…, message_source=…)` 在轮边界落账（`turn_loop.py#L1247-1252`），工具执行中预写会把 `user/message` 写到 `turn/start` 之前，`opened_by_human` 与轮归属全错。ADR-0072 只写了「写接收方日志」，没写这两条纪律。
- **影响**：按现文档实现 2.2，会同时踩 A 不变量（日志单点 `seq`）、权限语义（目标权威）与「不变量 F 可观测」（UI 无法区分人与队友）。这四条都属于「用新机制扩大旧名词外延」的典型盲区——AGENTS.md 要求逐条找赋值点，ADR-0072 只找了四处。
- **建议动作**：修订 ADR-0072（C-07）：补消费者清单（`message_source_of`/`opened_by_human`、`memory._evidence_texts`、壳投影、`recall`）、补单写者与边界落账纪律、补与人消息队列（`QUEUE_DEPTH=1`）的仲裁；同时把 ADR-0071 的「不得渗进 turn_loop」改成「不得新增第二条循环；允许一个边界投递钩子」。

### B-04 `maxMembers 16` 与「每父 8 活子」冲突，且预算被排到 Phase 3

- **文档位置**：`01` §4「2.1」的拟定上限「`maxMembers` 16」；`02` §3 的「`maxMembers` 初值建议 16」；Phase 0 评审包 §3 R-5「上界是 4×8=32，不可达，不加常量…若 Phase 2 把 `maxMembers` 抬到 16，乘积变 64，届时单独立项」；`01` §3 把预算放在 Phase 3。
- **代码事实**：`MAX_ACTIVE_SUBAGENTS = 8`（`session/delegation.py#L16`，按父并发活跃计）、`MAX_DEPTH = 1`（`#L14`）、`MAX_SESSIONS = 4`（只数根）。若 Team 复用 `DelegationState.active`（ADR-0071 的结构暗示「同一底座」），第 9 个成员就会吃 `ACTIVATION_LIMIT_REACHED`，**16 是不可达值**；若 Team 另计，则「每父 8」的既有口径失效，4 根 × 16 = 64 个并发子会话、每个都在打 provider，而预算/熔断要到 Phase 3 才有。
- **影响**：2.1 的默认值写死会被结果词打回，验收表里「Lead 可建两个并发 teammate」能过，但「上限 16」永远测不到（又一个 dud 常量，和 Phase 0 R-5 反对加总配额的理由同源）。顺序上也反了：先放开并发、后装刹车。
- **建议动作**：C-06 定口径（`maxMembers ≤ max_active` 或 Team 独立计数并同时改 `MAX_SESSIONS` 的容量账），C-08 把「运行级预算/熔断 + 成员并发上限」提前到 Phase 2 末尾。

### B-05 四份文档不在 `docs/`，只以 `.attachments/` 上传残留躺在一条实验分支上；仓库 roadmap/CURRENT 对这条轨零提及

- **文档位置**：四份文档只在本次评审的附件里；仓内唯一副本在 `origin/exp/agent-team` 的 `.attachments/file_*/…`（四个文件都在，`git ls-tree` 核对），**不在 `docs/`**，也不在 `exp/agent-team-0.1.5` 或 `change/subagent-live-registration` 上。`docs/agent-team-phase0-2026-12-18.md` §1 说「本文把它们锚成可评审的仓内条目」，但实际只锚了 ADR 与 proposal，指向的四份文档在仓内是断链。
- **代码/仓库事实**：`docs/CURRENT.md` 与 `docs/roadmap.md` 对「Agent Team / agent-team / live-registration / 团队」零命中（grep 核对）。
- **影响**：AGENTS.md 规定「已完成到哪、下一件是什么一律看 `docs/CURRENT.md` 与 `docs/roadmap.md`」——新接手的 agent 按规程永远发现不了这条轨；`.attachments/` 是上传残留路径，分支一删文档就没，且与「不提交附件」的常规相反；文档与 ADR 之间的「见 README / 01」在 `docs/` 内不可解析；编号漂移已经发生过一次（文档写「当前最新 ADR-0067」，0.1.5 线实际到 0070）。这不是文风问题，是「下一个 agent 会照抄错误」的结构问题。
- **建议动作**：C-01 把四份文档落到 `docs/agent-team/`（或单文件 `docs/roadmap-agent-team.md`）并从 `.attachments/` 删除副本；`docs/roadmap.md` 与 `docs/CURRENT.md` 各加一行指针（说明本轨不占 M 编号）。

### B-06 1.1 不满足归档判据，而 Phase 2 的 DoR 要求「Phase 1 已归档」

- **文档位置**：`03-decisions-and-risks.md` §6「Phase 2 可开工：D3/D7/D9 拍板；**Phase 1 已归档**」。
- **证据**：
  - `docs/verification/subagent-live-registration-real-endpoint.md` 判决 **BLOCKED（缺密钥）**，`tasks.md` 4.1 未勾；
  - 缺 `subagent-live-registration-dsh-review.md`（proposal 自己写着「apply 前的阻塞项」）；
  - 缺 `subagent-live-registration-code-review.md`（`docs/verification/` 里其它 change 都有两轴 code-review 记录）；
  - Phase 0 的出口判据是「D1–D10 有明确结论」，而评审包 §2 记 D1/D2/D4/D5/D6/D8/D9/D10 **仍待用户确认**，`tasks.md` 又写「2026-12-18 起按用户指令进入 apply」——人的指令被当成了 D1/D8 的结论，但结论没有落盘。
- **影响**：按文档自己的顺序，Phase 2 现在不能开工；强行开工就是第二次「文档写 A、流程做 B」。补齐成本不高（对齐复核 + 两轴记录 + 一次有凭据场次），但缺了就直接进 2.x，后面每个 change 都要背这个缺口。
- **建议动作**：C-09（补对齐复核与两轴 code-review、补跑真实端点）；D1/D8 的裁定按仓库习惯落成一行决策记录（谁、哪天、结论、范围），或在 C-01 里把 03 §6 的 DoR 改成人裁后的实际口径。

---

## 3. 应改（12 条）

### S-01 基线与 ADR 编号过期
- **位置**：四份文档抬头「代码基线 `main@dd45448`」；`01` §4「Phase 0」的「当前最新 ADR-0067」。
- **事实**：评审基线是 `integration/nightly-2026-12-18@24db8fe`；0.1.5 线已到 ADR-0070，本轮草案占 0071–0073。
- **影响**：所有「文件:行号」引用与编号引用都失真；已经导致过一次编号顺延（Phase 0 §0 第 3 条）。
- **动作**：C-01 全量换基线、换编号；文档头部加「基线 + 核对日期」。

### S-02 术语指向不存在的类型
- **位置**：`02` §1/§2/§3/§11 的 `AgentSession`；`01` §4 1.1「复用 `SessionHandle`」；`02` §2 图与 §11 表。
- **事实**：`src/` 全域无 `AgentSession`、无 `SessionHandle`；实际是 `SessionEnv`（会话运行时环境）与 `HostSession`（宿主句柄）。
- **影响**：2.1/2.2 会照抄出不存在类型；Phase 0 已记偏差 #1 但文档未改，等于把已知错误又往下传了一层。
- **动作**：C-01 全量替换，或在文档开头加「概念名 ↔ 代码名」对照表并声明以代码名为准。

### S-03 1.1 的目标写了三件代码没做的事
- **位置**：`01` §4「1.1」的「宿主能定位到它的**实时句柄**」「子会话有**独立配额与回收**」「复用 … `SessionStream`」。
- **事实**：1.1 明确不建句柄（design F2）、不加任何配额（proposal「明确不做 … 不加宿主级子会话总配额」，Phase 0 R-5 同结论）、子 `SessionEnv` 不传 `stream`（R-3）。
- **影响**：1.2 会按「有句柄、有流」设计；2.1 会按「独立配额」算容量。1.2 的「直播」在 R-3 下只能是 durable，不是 ephemeral。
- **动作**：C-01 改措辞；真正的能力缺口拆到 C-02（取消）与 C-04（只读流）。

### S-04 条目形状随状态变化，树的「挂回 tool/call」的边在收尾时断掉
- **位置**：1.1 spec delta「ADDED 运行中子会话的活登记」的「额外带 `parent_tool_call_id`」；UAT 观察表 S2「收尾后不再带 `parent_tool_call_id`」。
- **事实**：运行中 10 键、收尾后 9 键。而 `session/start.payload.parent_tool_call_id` 本来就是 durable 字段（`turn_loop.py#L1159-1160`），索引侧完全可以带上却丢了。另：spec delta 写「按同一来源顺序解析（根 → 索引 → 活子）」，design F3 与实现是「根 → 活子 → 索引」（`b273797:cli/host.py#L599-607`、`#L640-650`）。
- **影响**：壳把子节点挂回父会话那次 `tool/call` 的边在收尾时消失，树会「跳一下」；列表与详情「逐项相同」只在同一状态下成立；来源顺序的口径差在「刚收尾」窗口会产生 spec 与实现的不一致判据。
- **动作**：C-03（把 `parent_tool_call_id` 在收尾条目里保留、校准 spec 的来源顺序）。

### S-05 决策缺默认值与触发条件（D1–D10 不闭合）
- **位置 / 缺口**：
  - **预算/熔断没有决策编号**：`01` §4「3.3」写了 token/时间/步数上限与「不能静默 kill 后看起来完成」的结果词，`03` 的 D1–D10 里没有对应项（D4 只管模型）。`TEAM_BUDGET_EXCEEDED` 是结果词还是 `error/*` 事件没定。
  - **消息溢出/仲裁无非默认**：D9 只定「进程内」，没定队列满（`maxPendingMessagesPerMember 64`）时是拒绝 `send_message`、丢最旧、还是阻塞；也没定成员消息与**人**消息在 `QUEUE_DEPTH=1` 下的优先级。
  - **D10 没有默认值**：建议栏是「check-runner 缝 **或** 独立沙箱二选一」，等于把决策留给 design，与「每个决策有默认值」的要求不符。
  - **D1 的影响阶段漏 Phase 2**：D1 的重开范围包含「团队预设」，但影响阶段只写 Phase 0/1。
  - **`01` §3 的决策门列漏 D8**（03 里 D8 影响 Phase 0/2）。
- **影响**：Phase 2/3 的 proposal 会在这些点上现编；预算与溢出尤其容易变成「实现里顺手加一个」。
- **动作**：C-01 补 D11（预算/熔断，含结果词）、给 D10 钉默认、把 D9 的溢出与仲裁补成默认值；C-08 落预算实现。

### S-06 连接预算与「壳分别订阅再拼树」不可行
- **位置**：`02` §2 说明「Web 壳按 `seq` 分别订阅，再在视图层拼成会话树」；`01` §4「2.3」的 16 成员面板；`02` §4 只说「复用 `EventQueue`（1024）」。
- **事实**：`MAX_STREAMS = 8`（全局）、`MAX_SESSION_STREAMS = 4`（每会话），超出即 429 `TOO_MANY_STREAMS`（`b273797:cli/host.py#L91-92`、`#L972-981`）。Lead + 打开的成员 = 2 条没问题；「树里每个成员一条流」在 16 成员时必然 429。
- **影响**：如果不写死「只订阅当前打开的成员、树状态靠 `/sessions` 轮询」，2.3 会在联调时才发现，然后要么改宿主上限（capabilities 面）、要么改壳。
- **动作**：C-04 把「只订阅打开的成员」写进判据，并把 429 的优雅降级写进壳门禁。

### S-07 1.3 回执的五值状态有两个无生产者，且与既有词表并行
- **位置**：`01` §4「1.3」的 `status`（至少 `completed` / `blocked` / `needs_decision` / `failed` / `cancelled`）。
- **事实**：子会话没有 `ask_user`、没有人工通道（`02` §3 自己写了「v1 不支持」），`blocked` / `needs_decision` 在 v1 没有任何生产者；既有词表是 `SubagentStatus`（`components.py#L219-227`：ok/invalid_args/denied_by_approval/denied_by_fence/io_failed/depth_exceeded/activation_limit）+ `stop_reason`（`turn_loop.py#L93-100`：MODEL_COMPLETED/TOOL_CALLS/MAX_STEPS/PROVIDER_ERROR/ABORTED/FENCE_DENIED/CONTEXT_WINDOW_EXCEEDED）。另立五值枚举＝第二套词表，违反不变量 B 与 lessons Active #1「每个值都可达」。
- **影响**：验收时会写出不可达值的 Scenario（M1 的 `ABORTED` 写过却不可达，正是这条教训）；壳按第二套词表做徽章，之后又要跟 `stop_reason` 对账。
- **动作**：C-05（`status` 从既有两套值映射；`blocked`/`needs_decision` 标记为「Phase 2 消息到位后才有生产者」，v1 不出现）。

### S-08 「状态真相」分层没写清，`TeamPolicy` 画在 Host 又说成会话级组件
- **位置**：`02` §2 图（`TeamPolicy` 在 Host 数据面 subgraph 内）；`02` §4「组件」行与 §11（说是 `SessionComponents` 的会话级策略）；`02` §5「每个节点状态由 durable 事件折叠得出」。
- **事实**：1.1 已经证明 `running` 不来自日志——它来自进程内的 `state.children`；`idle` 在 Phase 2 必须靠「活注册表 + 日志最后一条 `turn/end`」联合判定，单靠日志无法区分「idle」与「宿主崩了」。
- **影响**：2.1 会在 Host 与组件之间摇摆；roster 的状态归属不定，重启语义（R-1）与 `idle` 回收策略（03 §7 开放问题 2）就无法定案。`SessionComponents` 也没有地方放 roster。
- **动作**：C-01 把原则改成「liveness 来自宿主注册表、过程状态来自日志」并修图；C-06 定 roster 归属。

### S-09 标题从父日志回读：多一次全量解析、失败时标题跳变
- **位置**：`b273797:session/host.py#L310-335`（`_delegated_task`）。
- **事实**：每次 spawn 都对**父日志**做一次全量 `read_events`（`_dispatch_batch` 每步已经读过一次，这是第二份）；父不在 `state.sessions`（非宿主入口/已删）或读失败时回落 `session_id[:8]`，收尾后改成任务正文——同一会话的标题会在收尾时跳变，违反 spec delta 里「同一日志重算结果相同」的精神。
- **影响**：长父会话每次派发多一次同步全量解析（阻塞事件循环）；树节点标题在收尾时改写。
- **动作**：C-03：标题直接由 `SubagentRequest.task` 传入（spawn 手里就有），不读父日志；把「父不可定位」写成显式已知缺口。

### S-10 design 里的因果是错的，且已被自己的变异测试证伪
- **位置**：1.1 `design.md` §3「为什么回调放在 `create_task` 之前：放在之后会漏掉『子会话已经开始但回调还没跑』的窗口」。
- **事实**：`docs/verification/subagent-live-registration-mutation.md` 的 M1a 把回调移到 `create_task` 之后，结论是「`create_task` 只是排程、不 yield，外部行为等价 → dud」。也就是说那个「窗口」不存在，理由不成立（位置本身无害）。
- **影响**：AGENTS.md 明确要求「会被下一个 agent 照抄的『为什么』」不得错。下一个人会据此认为顺序是判据，甚至为它写一条不可观测的测试。
- **动作**：C-01 / C-03 把理由改成真实理由（可读性/成对性），或直接删掉该段。

### S-11 DSH 归属缺一手证据，且漏了 `subagent/descriptor`
- **位置**：`02` §12「只取共同内核形状（共享底座、扁平 roster、消息在边界、任务板投影）」；`02` §10「与 DSH Agent Team 的取舍一致（DSH 团队共享 checkout，写作用域只是 advisory）」；`01` 产品模型 #1「DSH Agent Team 内核派：会话树 + 轻任务板」。
- **事实**：proposal 的一手引用只支撑四件事——父级投影可发现已完成子会话、查询不激活、容量先预留后归还、「create 时向父 Session 追加 `subagent/catalog`」、以及 `drainDescendants`。「轻任务板」「消息在步边界」「扁平 roster」「共享 checkout」在 proposal 与 ADR 里都**没有一手引用**；而仓内二手资料明确提到 DSH 有 `subagent/descriptor`（子会话内、记录 one-shot/continuable 与冷恢复组合）——mini 两侧都没有，Phase 4 却承诺「teammate 冷恢复」。
- **影响**：D5（任务板）与 D6（worktree）的「与 DSH 一致」论据其实是推断；Phase 4 会以为冷恢复只差一个开关，实际要先补两类 durable 事实 + 协议 +1。
- **动作**：C-09：逐条标 `aligned / simplified / deferred / **mini 自定**`；把没有一手依据的形状明确写成「mini 的设计选择」；在 ADR-0071 的再议条件里点明 descriptor 这一半。

### S-12 1.1 与 1.2 之间的「旧壳破窗」被当成可接受中间态
- **位置**：1.1 proposal/design F5 与 Phase 0 评审包 R-4；`01` §3 把 1.1、1.2 列为两个独立 change。
- **事实**：1.1 合入后 `SubagentDirectory` 会列出 `running` 子会话（`shell/src/components/SubagentDirectory.tsx:12-16` 只按 `parent_session_id` 过滤，不按 `status`），点开走 `/events` → 404（`b273797:cli/host.py#L1036-1040`）。
- **影响**：Phase 1 的产品承诺是「点开看运行中」，但先合 1.1 的用户拿到的是「能看见、点开报错」。这不是内部中间态，是直接给用户看的。
- **动作**：C-04 要求 1.1+1.2 同批上线；若必须分批，1.1 里加一行「目录只列 `ended`」并补一条壳判据（成本一个前端文件）。

---

## 4. 建议（6 条）

- **A-01 编号命名空间**：本轨用 Phase 0–4 + 1.1/1.2 + D1–D10，与仓库的 M/H/E/MEM 并行。建议在 README 头部声明「本轨编号独立、不占 M 编号」，否则 `docs/roadmap.md` 的「下一件是什么」会出现两套坐标系。
- **A-02 工具名统一**：`team_spawn` 只出现在 `02` §5/§8，`01` §4 2.1 没点名创建工具，2.2 列的是 `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`。建议在 2.1 一次列全控制面工具名（含创建/停止），后面全部引用同一张表。
- **A-03 「永久不复用」措辞**：`01` 2.1「成员命名永久不复用（release 后不可被新成员复用同一 caller 可见名）」——「release」未定义，且在 R-1 下跨重启本就不保留。建议改成「成员结束后名字不复用，直到宿主进程重启」。
- **A-04 运行中字段口径**：`turns` 运行期恒 0、`created_at` 取登记时刻（收尾后取首条记录 `ts`）。建议在 spec 里写明「运行中 `turns` 允许为 0」，并把 `created_at` 统一取 `session/start.ts`（或接受毫秒级差异），免得壳按 `created_at` 排序时抖动。
- **A-05 四象限兼容检查**：`02` §6 只写了「新壳 + 旧宿主优雅退化」。建议在 03 §5 检查表补一行四象限（新/旧壳 × 新/旧宿主），旧壳+新宿主那格就是 R-4 的 404。
- **A-06 先钉预算结果词**：`TEAM_BUDGET_EXCEEDED` 是结果词、`error/*` 事件还是 `turn/end.stop_reason`，建议先钉「值」再写实现（C-08 的 spec 里定，不要留到 design）。

---

## 5. Change 提案（9 个）

原则：每个 change 只做一件事；C-04/C-05/C-07 是对既有拟立 change 的**范围修订**（id 沿用路线图），其余为新增。依赖写成「必须先于」；「阻塞」指按 03 §6 的 DoR 会卡住后续阶段的开工。

| id | 类型 | 一句话范围 | 依赖 | 阻塞后续？ |
| --- | --- | --- | --- | --- |
| `agent-team-roadmap-baseline` | docs-only | 四份文档从 `.attachments/` 迁到 `docs/agent-team/`；术语/基线/编号/口径/决策缺口一次修完；roadmap 与 CURRENT 加指针 | 无 | 不阻塞 1.2；**阻塞 Phase 2 全部 propose** |
| `subagent-live-control` | code | 运行中子会话的取消/停止通道（宿主 → 子 `cancel`），结果语义沿用既有词 | 1.1 | **阻塞 1.2 验收**；阻塞 2.2 `interrupt_agent` |
| `subagent-live-entry-shape` | code（小） | 条目形状稳定：`parent_tool_call_id` 收尾后保留；标题改由 spawn 入参传入；spec 来源顺序校准 | 1.1、C-01 | **阻塞 1.2**（树的边） |
| `subagent-live-visibility`（范围修订） | code + shell | 只读 durable 流；壳会话树 + 运行中查看 + 停止按钮；只订阅打开的成员；与 1.1 同批上线 | C-02、C-03 | **阻塞 Phase 1 交付**；阻塞 2.3 |
| `subagent-structured-receipt`（范围修订） | code | 回执字段从 `SubagentStatus` + `stop_reason` 映射，禁新词表 | 1.1 | 阻塞 2.2（完成通知） |
| `team-member-surface` | code | `ChildEntry` → 可控成员条目（idle/名字/cancel/roster 归属）+ `maxMembers` 口径 | C-02、D3/D7 | **阻塞 Phase 2 全部** |
| `agent-team-messaging`（范围修订） | code + ADR | ADR-0072 修订（消费者/权威/单写者/队列仲裁）+ `turn_loop` 边界钩子 | C-06、D9 | 阻塞 2.2 收尾、Phase 3 通知 |
| `agent-team-budget-and-limits` | code | 运行级预算/熔断 + 结果词 + 成员并发上限（Phase 2 末） | C-06、D11 | 不阻塞 2.1；**阻塞「放开成员上限」与 Phase 3** |
| `agent-team-dsh-parity` | 流程 | 1.1 补 dsh-review + 两轴 code-review + 真实端点；0071–0073 与 2.x 三形状逐条一手复核 | 无 | **阻塞 1.1 归档与 2.x propose** |

### 5.1 逐条要点（能直接拿去立 change）

**`agent-team-roadmap-baseline`**（对应 B-05、S-01/02/03/05/08/10）
- **范围**：四份文档从 `.attachments/` 迁到 `docs/agent-team/` 并从原处删除；抬头换基线（`nightly-2026-12-18@24db8fe`）与核对日期；`AgentSession`→`SessionEnv`、`SessionHandle`→`HostSession`；删「实时句柄/独立配额/复用 SessionStream」三句；`02` 图把 `TeamPolicy` 的层级与「liveness 来自注册表」写清；补 D11（预算）与 D10 默认；D1 影响阶段补 Phase 2；`01` §3 决策门补 D8；`01` 2.1「持久」改「跨轮（进程内）」；`design §3` 的错误因果删掉；`docs/roadmap.md` + `docs/CURRENT.md` 各加一行指针。
- **非目标**：不改任何 ADR 的结论；不重写 Phase 2/3 的技术方案。
- **验收**：文档内不再出现 `AgentSession`/`SessionHandle`/「当前最新 ADR-0067」；`docs/roadmap.md` grep 得到本轨；四份文档有稳定路径且被 Phase 0 文档引用。
- **体积**：只改 `docs/**`，符合自动合并白名单的形态（仍需 PR + 三端 gates）。

**`subagent-live-control`**（对应 B-01）
- **范围**：宿主侧对 `depth>0` 的活子会话提供取消/停止（`POST /sessions/{id}/cancel` 接受子会话，或复用父轮取消语义的决定写进 design 并二选一裁掉）；把取消投到子会话的 `cancel` 事件；结果：子日志 `ABORTED` 收尾、父 `tool/result` 仍是既有词、列表不留 `running`；不含壳。
- **非目标**：不做成员消息、不做审批上抛、不做跨进程信号。
- **依赖**：1.1；C-01 的措辞。
- **验收**：对运行中子会话 `POST /cancel` 返回 202、子日志尾部 `session/end(ABORTED)`、`GET /sessions` 无 `running` 残留；对已收尾子会话仍是 404/409 且可解释；父会话流帧不变。

**`subagent-live-entry-shape`**（对应 S-04、S-09）
- **范围**：`parent_tool_call_id` 从 `session/start.payload` 带进收尾条目（`_scan_session_index` 与 `register_child_session` 两处）；标题由 `spawn` 直接把 `request.task` 传给 `register_child_started`，不再读父日志；spec delta 的来源顺序改成与 design F3/实现一致。
- **非目标**：不改状态词、不加 idle。
- **验收**：同一子会话在 running 与 ended 两态都有 `parent_tool_call_id` 且相等；`_delegated_task` 删除后无孤儿 import；标题在收尾前后逐字相同（含父会话不可定位的反例）；列表与详情九/十字段逐项相同。

**`subagent-live-visibility`（范围修订）**（对应 S-06、S-12、B-01 的壳侧）
- **范围**：运行中子会话的只读 durable 事件访问（复用 `/events` 帧形状，不装 `SessionStream`）；壳：会话树、点开运行中只读查看、停止（调 C-02 的能力）；**只订阅当前打开的成员**，树状态靠 `/sessions` 轮询；1.1+1.2 同批上线。
- **非目标**：不把子帧混进父 SSE；不做 ephemeral delta；不做 Team 面板。
- **验收**：`seq` 正确回放；父 SSE 逐帧不变；16 成员场景下连接数 ≤2 且 429 有降级；旧壳 `SubagentDirectory` 不再出现点开 404 的条目；壳门禁全绿。

**`subagent-structured-receipt`（范围修订）**（对应 S-07）
- **范围**：`tool/result` 载荷加 `status`（从 `SubagentStatus` + `stop_reason` 映射）、`summary`、`artifacts`、`evidence`、`next_action`；`blocked`/`needs_decision` 标记为「v1 无生产者」并在 spec 的 Scenario 里明确不出现；旧文本结果不变。
- **验收**：每个 `status` 值都有可达场景（或明确标注不可达）；错误/围栏/取消的映射逐项对既有表；旧日志仍可读；`replay` 相等。

**`team-member-surface`**（对应 B-02、B-04 的上限部分、S-08）
- **范围**：`ChildEntry` 升级为成员条目：`status` 由「活注册表 + `turn/end`/`session/end`」派生（running/idle/completed/failed/cancelled 中 v1 可实现子集）、成员名、cancel 通道引用、roster 归属定案（HostState 持状态、`SessionComponents` 只读投影）；`maxMembers` 与 `MAX_ACTIVE_SUBAGENTS` 二选一：≤8，或 Team 独立计数并同步重算 4×N 与 `MAX_SESSIONS` 的容量账；改写 1.1 的「恒为 running」条款。
- **非目标**：不做消息投递、不做验证门、不做模型分级。
- **依赖**：C-02；D3/D7 拍板。
- **验收**：开关关闭零回归；两成员并发、独立日志；成员 `idle` 可被观察且可从日志+注册表复算；第 N+1 个成员超限是显式结果词；`protocol: 1`。

**`agent-team-messaging`（范围修订）**（对应 B-03）
- **范围**：ADR-0072 修订（`message_source_of` 增 `agent` 分支且不授予 `human_driven`、`memory._evidence_texts` 的取舍、壳投影按 `source.kind` 渲染、队列仲裁与溢出）；`turn_loop` 的单点边界钩子（明确「不新增第二条循环」）；写入只经接收方 `EventLog` 实例、只在轮边界经 `run_turn(message_source=…)` 落账。
- **非目标**：不新增 `message/*` 事件；不做持久队列；不做 mid-step steer。
- **依赖**：C-06；D9 拍板；ADR-0072 修订先于实现。
- **验收**：队友消息开启的轮 `human_driven=False`，`goal` 工具返回 `GOAL_AUTHORITY_REQUIRED`（新增一条反例判据）；消息在边界可见且 `replay` 一致；人消息与队友消息竞争时行为可解释；`seq` 连续无重复。

**`agent-team-budget-and-limits`**（对应 B-04 的预算部分、S-05 的 D11）
- **范围**：根/团队级 token、时间、步数、成员数上限；超限显式失败（结果词或既有 error 形状先钉值）；成员并发上限与 C-06 的口径对齐；把 `01` 3.3 拆成「预算（Phase 2 末）」与「模型分级（Phase 3）」。
- **依赖**：C-06；D11 拍板。
- **验收**：超限可审计、不会被读成「完成」；预算不改变沙箱/审批/工具；`protocol: 1`（除非结果词要求新事件，那就走 ADR）。

**`agent-team-dsh-parity`**（对应 B-06、S-11）
- **范围**：为已落地的 1.1 补 `subagent-live-registration-dsh-review.md`（六项 + 十项，结论只用 `aligned/simplified/deferred`）与 `-code-review.md`（两轴）；补跑真实端点并回填 `-real-endpoint.md`；对 0071–0073 与 Phase 2 的三个形状（成员条目、消息载体、任务板）逐条找一手依据，没有依据的改成「mini 设计选择」；把 `subagent/descriptor` 写进 ADR-0071 的再议条件。
- **非目标**：不改实现；不因为复核结论去扩大 Phase 2 的范围（发现偏离只记录，由人裁）。
- **验收**：1.1 的三份缺失记录齐；每条 DSH 归属都有 URL + commit 或明确标「mini 自定」；真实端点记录有命令原文与观察值。

### 5.2 问题 ↔ change 映射（保证覆盖）

| 问题 | change |
| --- | --- |
| B-01 | C-02（+ C-04 的壳侧） |
| B-02 | C-06（+ C-01 改口径） |
| B-03 | C-07 |
| B-04 | C-06（上限）+ C-08（预算） |
| B-05 | C-01 |
| B-06 | C-09 |
| S-01 / S-02 / S-03 / S-05 / S-08 / S-10 | C-01 |
| S-04 / S-09 | C-03 |
| S-06 / S-12 | C-04 |
| S-07 | C-05 |
| S-11 | C-09 |

### 5.3 建议执行顺序

```
C-01（文档，立即） ─┬─> C-02 ─> C-03 ─> C-04（Phase 1 收口）
                    │
C-09（对齐复核，并行启动，卡 1.1 归档）
                    │
                    └─> C-05 ─> C-06 ─> C-07 ─> C-08（Phase 2）
```

硬约束：**C-06 必须先于 2.1/2.2 的 propose**；**C-09 必须先于 1.1 归档**；**C-08 必须先于任何把成员上限抬到 8 以上的决定**。C-04 与 1.1 同批上线，不接受「先给用户一个点开 404 的中间态」。

---

## 6. 明确不需要改（10 项）

避免过度返工。以下都逐条核过，结论是**保持现状**：

1. **ADR-0071 的成对回调**（`on_child_started` / `on_child_finished` + `suppress` 口径）：唯一新增面是一个通知缝，没有第二套运行时，变异 M2/M3 能杀。不要改成事件或钩子框架。
2. **ADR-0072 的载体选择**：`source` 本来就是 dict（`{"kind":"user"}` / `{"kind":"goal"}`，`turn_loop.py#L1247-1252`），`kind:"agent"` 是真正的加法，**不需要协议 +1**。要改的是消费者分支，不是载体。
3. **ADR-0073 的门控**：B 方案 + 四条触发 + 四条进入判据，写得比大多数 ADR 硬；不要提前选型。
4. **不加宿主级子会话总配额**：4×8=32 上界在当前 `MAX_SESSIONS=4` 下不可达，加了就是 dud。Phase 0 R-5 的判断成立。
5. **子会话不装 `SessionStream`**（R-3）：只读查看用 durable 足够；装了会改子日志内容与 `seq`，反而破坏「父流逐帧不变」。
6. **把活子会话并进 `GET /sessions`、不另起树投影端点**：壳的 `workspaces.ts:213` 已按 `depth>0` 过滤，侧栏不会被刷屏；`02` 的「列表与树分离」在实现上由壳承担，效果等价，不必再动接口。
7. **不加 capabilities 键（F6）**：五键冻结，`status` 自描述；保持。只需把旧壳降级写进 spec（S-12）。
8. **`parent_tool_call_id` 进条目**：方向对，只需延伸到期条目（S-04），不要撤掉。
9. **`02` §12 负清单、`03` §3 越界护栏表、`03` §5 检查表**：直接沿用，不需要重写；只在 §5 补一行四象限（A-05）。
10. **1.1 的三条边界**（不改父 SSE、不改 `protocol`、不占根配额）：全部实测成立，不要动。

---

## 7. 未验证 / 评审边界

1. **DSH 一手资料**：本沙箱只有二手 `docs/dsh-reference/`，没有上游仓库。S-11 只判「文档有没有一手依据」，不判「DSH 到底怎么做」。真正的逐条复核是 C-09。
2. **门禁**：工作树不是评审基线，没有重跑 ruff/mypy/pytest/coverage；1.1 的 mock 门禁数字取自 `real-endpoint.md` 的转述（1551 passed / TOTAL 94.10%）。
3. **Phase 1.1 代码质量**：不在本报告范围（两轴 code-review 缺失，已列 B-06）。
4. **产品取舍**（#1/#2/#3 三个模型怎么排、Phase 4 要不要做）：本报告不越界，只指出「文档内部与代码不一致」与「决策未闭合」的地方。
