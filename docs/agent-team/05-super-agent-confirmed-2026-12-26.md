# 05 · exp 之上补 Super-Agent：确认项与落盘清单（修订稿）

**日期**：2026-12-26（初稿与 R1–R27）· 2026-12-27（R28 实况回写） · **当前基线**：`origin/exp/agent-team-0.1.5` @ `defec11b`（`main` 是 exp 祖先；R1–R27 原基线为 `d2ac6d34`，旧行号在括注里保留）
**状态**：已与用户逐条确认 8 项决策（2026-12-26 原稿）及后续 R19–R27 裁决；05 与 06 已随 PR #218 合入 exp（合并提交 `6565b774`），此后 PR #219（S3-C2 PR1 运行中成员收件箱 + 每轮回执）与 #221（判据补强，替代未合并关闭的 #220）已合入 exp，exp head 到 `defec11b`。本次 R28 为只改 `docs/**` 的状态与行号回写，不改代码、不改裁决。
**定位**：补充 `origin/exp/agent-team-0.1.5:docs/agent-team/01–04` 之下的「Super-Agent 化」缺口与决策；不重写 01–04。旧 `docs/roadmap-agent-team/01–03`（12-17 草案）仍作背景，冲突以本文与 exp 实况为准。

**证据标注**：`measured` = 本次在 `defec11b` 源码/日志或 GitHub API 上实测（旧基线 `d2ac6d34` 测得处另注）；`inferred` = 由实测推断；`待核` = 未能核实，需人确认。标「修订」的行是本稿相对原稿改过或新增的。

## 0. 一句话结论

exp 已把上一轮「5 个硬卡点 + 4 个增量」的底座（异步派单、树内消息、运行时回执、人话优先唤醒）做掉；**Super-Agent 化还差三件**：①任务账本 + 依赖 DAG（重开 ADR-0073 选 A）；②回执合并 + 代码层自动排程器 + 对账；③成员问题通道（成员 `ask_lead` → Lead 分流，Lead 不能决时用自己的 `ask_user` 上人）与壳层双入口 / 项目总览投影。**ACP 后置**。

**修订**：原稿此处写「`protocol` +1」。实况是协议 2 不是 D-1 单独引入的新前置：1a 契约分支（PR #169 @ `0306a6bd`）的路线图已把「durable 任务账本 + 角色标签」定为它的阶段二（对应 exp 的 Phase 3，映射见 §3.6）、退出判据 `protocol == 2`，而 1a 自己的两个 change 保持 `protocol == 1`（measured，见 §3.1）。D-1 的 `task/changed` 是 Phase 3 协议 2 阶段的一项事件类型，不是 D-1 新引入的前置基线；旧壳兼容是既有的 1a 议题（处理方式已裁决，见 §3.1）。

## 1. exp 已交付基线（行号核对 `defec11b`；括注保留 `d2ac6d34` / `360780c2` 旧值）

| 能力 | 落点 | 备注 |
| --- | --- | --- |
| 异步派单 `team_spawn` + 后台 `member_tasks` | `session/delegation.py`、`tools/subagent.py:400/436` | 普通 `subagent` 按 ADR-0071 保留同步 one-shot（`spawn` / `spawn_member` 行号核对一致，measured） |
| spawn 即登记 `HostState.children`、roster、8 上限、不占 `MAX_SESSIONS=4` | `session/host.py:545`（`register_child_started`；`d2ac6d34` 时为 `501`）、`host.py:76/1196`（`MAX_SESSIONS` / `children`；原 `children` 在 `1120`） | 运行中成员 `GET /sessions/{id}` 可见（measured；成员上限在 `session/delegation.py:21`，取值沿用 `MAX_ACTIVE_SUBAGENTS`） |
| 团队工具面 6 件（send_message / list_agents / wait_agent / interrupt_agent / team_spawn / team_stop） | `tools/team_messaging.py`、`session/host.py:1221` 起（`HostTeamChannel`；原 `1146-1272`） | inbox 深度 64（`tools/team_messaging.py:32` `AGENT_INBOX_DEPTH`）、进程内（`host.py:1198` `self.inboxes`，原 `1122-1123`） |
| 运行时回执：`child_finished → notify_lead → deliver_to_session`（成员会话终态回执）+ 成员**每轮**轮末回执 `member_turn_receipt`（#219 新增） | `session/host.py:640-740`（`child_finished:640`、`_member_receipt:661`、`notify_lead:683`、`member_turn_receipt:705`；原 `596-658`）、`loop/turn_loop.py:2038/2105`（`emit_member_turn_receipt` 及调用点） | 终态回执文本 `status=…; stop_reason=…;` + 摘要≤600（`NOTICE_SUMMARY_LIMIT=600`，`host.py:658`）；每轮回执正文形如 `成员 <name> 第 N 轮收尾：stop_reason=…，累计 K 步；<摘要>`；两者都投 Lead 同一 Inbox、**不合并**（BL-08 待 Step 2 D-2 处理） |
| 根会话轮末唤醒优先级：人话 > 回执/Team 消息 > goal 续轮 | `session/host.py:1783-1795`（`elif handle.queue:` 在 `:1783`，`take_team_message` 在 `:1786`；原 `1704-1716`） | 根会话队列在人话分支优先（`host.queue` 深度 1，`:80` 起注释）；成员自己的循环不走 `host.queue`，走单一 Inbox（`HumanMessage` 与 `AgentMessage` 同一 deque，FIFO 人话不插队，`host.py:528-542`），`take_team_message` 每次 `popleft` 一条（`loop/turn_loop.py:2013`、`turn_loop.py:2113`） |
| 取消级联（BL-05）、idle 回收（BL-03，默认 0，`config/assembly.py:635`，`d2ac6d34` 时为 `551`）、重启语义（BL-04）、写租约（BL-01，`DENIED_BY_FENCE`）、预算熔断（会话级 `TEAM_BUDGET_EXCEEDED`）、plan 收口（BL-06 / ADR-0077） | 见 exp 归档 change 与 ADR | 写租约冲突为拒绝不是排队；预算不是团队共享池 |
| tiering P1–P4 代码（`[team.presets.*].model`、`TeamPresetCatalog`/`rejected`、派生期按 model 克隆 live provider） | `config/assembly.py:431/557`（`d2ac6d34` 时为 `353/473`，#216 合入后行号后移）、`tools/subagent.py:366`（`rebind_model` 调用点；函数定义在 `provider/__init__.py:20`，measured） | **修订**：P4 线路生效已随 PR #212 合入 exp（2.5 已勾）；`team-model-tiering/tasks.md` 仍是 12 勾 / 14 未勾，逐条性质见 §7 |

> 补充注记（2026-12-27，P-3 裁决交叉引用）：用户已拍板成员模型支持**运行实例级热切**（`next_turn` 轮边界替换 `env` 生效，不改 `[team.presets.*].model` 派生默认模板）。这需要在 tiering「派生期静态快照」上开一个仅人工 UI 可触发的 ADR 例外口子；内核增量 `member-model-hot-swap` 尚未立项实施，交互与边界详见 `07-ui-shell-design-2026-12-27.md` §3.3 第 3 条。

**未做 / 缺口**：`agent-verification-gate`、`team-task-ledger`（ADR-0073 仍 `proposed` 的 B 案）、P4-1 审批上抛、P4-2 人→成员中的「已结束成员续聊」部分（运行中成员收人话已随 #219 落地）、P4-3 冷恢复、worktree、壳 Team 面板（`shell/src` 无 team 组件，measured）、成员 `ask_user` 被裁 + `approval_gate=UNAVAILABLE`（`tools/subagent.py:315/370`，行号核对一致）、ACP。

**修订（原稿有误）**：原稿把「运行中成员无 `/events` 活流（`cli/host.py:648-651`）」列为缺口，不符合实况。`cli/host.py:1080` 起的 `_events` 对活子会话走 `_child_events`（`cli/host.py:1231`；`d2ac6d34` 时分别为 `1049-1059` / `1200`），后端活流已由 `subagent-live-visibility`（C-04）交付，该 change 只剩 4.2 UAT 未勾；`cli/host.py:650` 那行注释是过时注释。真正缺的是壳侧消费（C-11 `shell-agent-team-mvp` 为 0 勾 / 21 未勾）。

**流程态**：`openspec/changes/` 下有 18 个未归档 change 目录（另有 `archive/` 113 项，measured），原稿「十多个」改为确数。exp 的合入状态见 §3.2。

## 2. 已确认的 8 项决策

### D-1 任务账本走 A 案（durable 任务事件，`protocol` 2）

- **结论**：重开 ADR-0073，从 B 案转 A 案；不选 C。DAG 自动排程器 + 重启恢复任务记录必须有独立于会话生命周期的任务实体，B 案做不到。
- **形状**：只加 **1 个** durable 事件类型 `task/changed`（`action: created|updated|removed` + 完整 task 快照 + `revision` CAS），挂在所属 Lead 根会话日志（`originSessionId`）。字段：`id / title / originSessionId / assignee / status(pending|ready|running|blocked|done|failed|interrupted) / dependsOn[] / writeScopes[] / attempts / lastError / revision`。
- **归属**：每任务唯一 `originSessionId`；**v1 禁止跨 Lead 依赖**；项目看板只读聚合；host 级写租约跨 Lead 互斥。
- **修订（协议基线归属）**：标题由「`protocol` +1」改为「`protocol` 2」。1a 路线图 §4 的阶段二（对应 exp Phase 3）已定 `protocol == 2`，1a 自身的两个 change 暂冻结在 `protocol == 1`；D-1 的 `task/changed` 属于协议 2 阶段的一项事件类型，不是 D-1 新引入的前置基线。详见 §3.1。
- **代价**：
  1. `protocol` 1→2：新壳兼容旧日志（无事件=空板）；兼容矩阵测试。**修订**：原稿写「旧壳读到 `task/changed` 必须 fail-loud」，实测不是这样——现壳投影入口不读 `protocol` 字段，对 `task/changed` 静默忽略，真正的风险是静默丢事件而不是崩溃。这是既有的 1a 议题，处理方式已裁决，见 §3.1；壳渲染不是本 change 的阻塞项。
  2. 单写者重裁：调度器任务服务写 Lead 根日志必须走宿主唯一串行写入通道（ADR 写清），并测与轮循环追加的先后。
  3. 事件消费面全套：词表快照、`fold`、`projection`、`replay` 相等、壳渲染器、`recall`/压缩收录——逐项判据 + 变异种子。
  4. 崩溃对账与幂等：先落 `running` + `attempts+1` 再 spawn；重启对账规则见 D-8。
  5. 跨 Lead 聚合读成本（本项目看板要扫项目内全部根会话日志）；缓存/增量投影按需。
  6. 至少拆两个 change（任务账本+协议 → 调度器），流程成本（ADR/真实端点/UAT/变异/Learning Gate）与壳改动。**修订**：按 PR 体积约束实际要拆更多，见 §3.3。

### D-2 回执合并（推翻 BL-08「不合并」）

- **两层**：①**忙时零定时器**——轮末一次 drain inbox，把全部回执并成一条；②**空闲时**——短静默窗口 300ms–1.5s（可配），首个回执触发窗口，窗口内到齐的并入同一条。
- **批次形态**：`user/message(source.kind="agent", batch=[{from_session_id, from_name, status, stop_reason, summary, task_id}])`；`status`/任务号永不截断，摘要限长。
- **保留**：不抑制失败回执；人话优先（人话立即开轮，批次留队到下一轮末，不延迟人）。
- **代价**：ADR-0072 增量修订 `source` 形状；窗口定时器与边界竞态（窗口内来新回执/来人话）；窗口内崩溃丢批（与现状丢消息同质，但一批更多）；审计靠成员日志 + 账本。

### D-3 双心智双入口（按推荐落，可并存）

- **结论**：两个入口、一个实体——普通根会话 + Team 开关，不新增实体类型。
- **TRAE 入口**：点项目标题 → 打开/直达项目默认 Lead「团队助理」根会话；不存在则自动新建（项目 presets 共享）。「项目默认团队助理」指针放项目/工作区元数据（**非核心事件日志**），附指针失效回退规则（找项目内 team-enabled 最近根会话，否则新建）；提供「设为项目团队助理」。
- **DSH 入口**：任意普通会话开启 Team → 该会话自己成为 Lead（独立 roster/inbox/本队任务）。
- **项目任务总览**：项目级**只读聚合投影**，扫描项目内全部根会话日志的 `task/changed`，每条带所属 Lead 标签（`originSessionId` + 会话标题）；「本队」视图只收自己。
- **约束**：roster/inbox 按 `roster_root` 隔离（等价 DSH `rootOf`）；host 级写租约跨 Lead 互斥；v1 禁跨 Lead 依赖；两入口共用同一套右栏团队 tab / 任务总览 / 成员会话视图；`MAX_SESSIONS=4` 仍限多 Lead 并存。
- **默认**：产品默认走 TRAE 单入口，DSH 开关作为进阶入口保留。
- **修订（分层）**：D-3 拆成「内核/协议部分」（默认团队助理指针的存储与回退规则、项目级只读聚合投影、按 `roster_root` 隔离）与「壳层部分」（入口交互、右栏 tab、成员视图）。前者属底层支撑能力，可进 exp；后者属 UI，按 12-21 决策挂起且不阻塞，见 §3.1。
- **代价**：默认 Lead 指针的持久位置与回退；两入口共用渲染；根名额 4 的限制；项目看板跨日志聚合成本；用户对「点项目标题多出一个会话」的认知——用命名「团队助理」+「设为项目团队助理」缓解。

### D-4 成员问题分流 B1（尽量少审批）

> **状态：已被取代（superseded），2026-12-27 用户裁决**。本条原文保留作历史记录，不再作为 Step 3 的依据。它拆成两半，分别由 §3.7 的两件承接：
> - **审批部分 → S3-A**：成员的 `approval_gate` 复用根会话的解析端点。
> - **问题部分 → S3-B**：成员 `ask_lead` → Lead 用 `ask_user` 上人。
>
> **成员不再有 `ask_user` 目标形态**：下面「机制」一条里「成员工具面放开 `ask_user`」不是目标。

- **机制**：成员工具面放开 `ask_user`（现被 `subagent.py:315` 一段逻辑剔除），但成员卡片一律**跨会话投影**到 Lead 根会话 UI；成员 → Lead 技术分歧走 `send_message`，Lead 自动协调，任务级往返上限 3（可配），超限升级真人卡 + 任务 `blocked`。
- **卡来源**：代码门（超预算/轮次、`exit_plan_mode`、`NEEDS_APPROVAL`）＋成员 `ask_user`（改范围/外部承诺、硬卡点、权限放宽请求）；多卡折叠「还有 N 项待拍板」。
- **裁决**：真人 → 调**成员会话**的 `resolve_question` / `resolve_approval`，不经 Lead 模型；超时 fail-closed；Lead 永不代批。
- **auto 下常规审批≈0**：越界直接 `DENIED_BY_FENCE` 回模型改道，只读写的写直接 `DENIED`，只剩上述四类。
- **代价**：跨会话投影 + 成员取消/超时竞态；Lead 在环的 token/延迟/误判；上限可配；测试须杀死「Lead 代答」路径；变异面大。
- **配套**：一并处理 ADR-0077 的 G-1（plan 期 `send_message` 仍可投递）与 G-4（成员无 plan）。两条在 `docs/adr/0077` 正文第 11 行可查（measured）。

### D-5 重启语义（TRAE 式：容器关了重派）

- 重启后 roster/inbox 清空，成员不可续；**任务账本从日志 `fold` 恢复**；`running/claimed` 无活成员 → `interrupted`（`attempts+1`、`lastError=INTERRUPTED`）→ 回 `ready` 由调度器重派新 attempt（新 `session_id`、新上下文，brief 带任务正文 + 上次 attempt 摘要/session_id），或 `blocked` 等真人。
- **不自动续跑旧上下文**；不重开 ADR-0071 的 roster 持久化 / P4-3 冷恢复；ADR-0072 inbox 仍进程内。
- 配套：任务切小、成员在关键节点更新任务/回执当 checkpoint。
- **修订（已裁决）**：本条与 1a 路线图阶段二曾有出入。`0306a6bd:docs/agent-team/01-roadmap.md` §4 写明阶段二「必须 supersede 的两份 ADR」是 ADR-0071（运行中子会话只在进程内）与 ADR-0072（inbox 进程内），并含「角色标签 durable 化」。**用户裁决：D-5 / D-8 保留「roster / inbox 进程内」，1a 阶段二整段后置。** 不引入持久 roster。

### D-6 写作用域升级为调度器级排队互斥

- **准入级预约 + 运行时 `WriteLeaseTable` 兜底**（误声明/越界仍 `DENIED_BY_FENCE` 回模型，不再承担排队）。
- **严格裁决**：`ready` = 依赖全 `done`；拓扑序 +（优先级、创建时间）；scope 冲突留 `ready/waiting_scope`、不阻塞无冲突任务；持有者收尾释放后重算；**无 hold-and-wait**（running 持锁不等待、等待者不持锁）；DAG 建图防环；FIFO 防饿死。
- **待 design 定稿**：任务必须声明 `writeScopes`；空值语义（推荐只读）；运行中扩 scope 与在跑冲突 → 新写面阻塞；scope 路径规范化与粒度进 ADR。

### D-7 idle 回收：两步走 + 记账

- 先落调度器 → 默认 `[team] idle_timeout_seconds` 从 0 改为较大正值（建议 1800s，可配）→ 观察真实运行 → 再评估调度器统一回收。
- **记账**：不改 `stop_reason` 词表、不新增事件；任务 attempt 记录 `idle_reclaimed`/空闲时长；宿主日志结构化一行；观察表统计回收次数 / 重派次数 / 失败率 / 成本。
- 后续调度器统一回收：该 preset 有 `ready` 任务就保热，队列空再回收。

### D-8 持久化边界与「对账依赖设计」（重点）

| 层 | 载体 | 跨重启 | 溯源/恢复 |
| --- | --- | --- | --- |
| ① 任务账本（任务、DAG、attempts） | Lead 根日志 `task/changed`（D-1） | 保留 | `fold` 出任务板；attempt 记 `member_session_id` |
| ② 成员会话日志（过程、工具、回执） | 成员自己的 `EventLog`，spawn 起逐条落盘 | 保留 | 按 `session_id` 读历史（TRAE 式成员任务会话实例可溯源） |
| ③ 成员 live 实例（roster/名字寻址/上下文/取消句柄） | `HostState.children` 进程内（`HostState.children` 在 `host.py:1196`；`d2ac6d34` 时为 `1120`） | 不保留 | 按任务重派新 attempt；可从 ①+索引派生只读「历史成员」投影 |
| ④ 在途消息 inbox | `HostState.inboxes` 进程内（`host.py:1198`，经 `state.inbox(...)` 访问；`d2ac6d34` 时为 `1122`） | 不保留 | 已落账的 `user/message` 在接收方日志；未落账即丢，靠账本重排而非重放消息 |

**硬约束（inbox 不持久化下的对账依赖设计）：**

1. **任务终态落账不依赖 Lead 读消息**：代码层在成员终态时直接从成员会话日志按 `_member_receipt`（`host.py:661`，原 `:617`）同表推导并写 `task/changed`；回执消息降级为「通知/提示」，丢了可由账本 + 成员日志补算。
2. **派单顺序**：先落 `running` + attempt（含 `member_session_id` / name / preset）再 spawn；崩溃窗口可对账。
3. **启动对账**：`fold` 任务账本 → 对每个 `running` attempt 查成员日志尾部：已闭合（`session/end` / 末轮 `turn/end`）按同表落终态；未闭合判 `interrupted` → `ready`（或 `blocked`）；**不重放旧 inbox 消息**。
4. **attempt 字段**：`attempt_no / member_name / member_session_id / status / stop_reason / summary / started_at / ended_at / idle_reclaimed`。
5. **单写者**：任务事件写 Lead 根日志走宿主唯一串行写入通道（ADR 写清），与轮循环追加顺序有测试。
6. **审计边界**：发送方 `tool/call` + `tool/result` 已落盘（含 `to_session_id / queued / depth`）；丢的是「未在接收方轮首落账」的在途消息；人话 `handle.queue`（深度 1）同为进程内，属既有语义。
7. **禁项**：不建旁路队列文件、不新增 `message/queued` 事件；将来若重开 ADR-0071 冷恢复，才另议 ack/幂等/重投/过期。

## 3. 要补的内容与落地次序（修订版）

| 步 | 内容 | 依赖/产出 |
| --- | --- | --- |
| **Step 0 收口 exp** | **修订**：未归档 change 逐个 sync/archive；补 `team-model-tiering` 剩余判据与收尾四项；在途 PR 按顺序收口（见 §7）；**当前暂不合并 `main`**。合入目标与前置不变：按 change 拆 PR、三端 `gates` 全绿 + 独立验收（新会话）PASS + 用户人审合并，agent 不合并；触发合并的条件是「功能与产品壳稳定」。壳不稳定不阻塞 exp 内部推进，只阻塞 exp → `main` 合入。合入单位待设计评审确定，默认按 change 拆分 | 否则后续全压在未验收分叉上；前置条件见 §3.2 |
| **Step 1 任务账本 + ADR** | 新 ADR 重开 0073 选 A；`task/changed` 事件、`protocol` 2、单写者仲裁、词表/fold/replay、attempt 记录与启动对账 | 拟定 change：`team-task-ledger`（**修订**：须再拆，见 §3.3） |
| **Step 2 调度器 + 回执合并 + 对账** | ready 重算、DAG 拓扑派单、写作用域排队互斥（D-6）、回执两层合并（D-2）、成员终态由代码层落账（D-8）、idle 默认调整观察（D-7） | 拟定 change：`team-task-scheduler`（**修订**：须拆成至少 4 件，见 §3.3） |
| **Step 3 成员问题分流 + 审批上抛** | **修订（范围已确认，见 §3.7）**：S3-A 审批通道复用、S3-B 问题通道（`ask_lead` / `answer_question`）、成员续聊一条内核两支 PR——PR1 运行中成员收件箱 + 每轮回执**已随 #219 / #221 合入**（`972fb9de` / `defec11b`），只剩 PR2 已结束成员 resume 保留团队归属 + 消息端点支持已结束成员——以及 S3-D Lead 会话的引用定向回复与追问定位（设计要点见 §3.7） | 各按 400 行核；S3-B 的任务 `blocked` 依赖 Step 2；S3-D 保持 `protocol: 1`、不新增事件类型 |
| **Step 4 壳层收口** | **修订**：原「运行中成员只读活流端点」已由后端交付，删除；剩余为壳侧：Team 面板 / 任务总览 / 项目聚合看板 / 任务 tab；双入口与默认团队助理指针（D-3）。按 §3.1 拆成「内核/协议部分」（可进 exp）与「壳渲染部分」（UI，挂起、不阻塞）；接入 v10.1 原型口径（`docs/prototype-agent-team-schedule-2026-12-24.html`） | 拟定 change：`shell-agent-team-super`（**修订**：拆两个，见 §3.1、§3.3） |
| **Step 5 ACP（后置）** | 按 `/Users/vincento/Downloads/acp-external-member-mvp-roadmap (1).md`：M0 定锚 ADR（A1–A13）→ M1 AcpDriver → M2 进 Team | 本轮不动 |

（change 名均为拟定名，以 OpenSpec 提案为准。）

### 3.1 与「exp 只做底层支撑能力、UI 挂起」的关系（修订新增）

**决策依据**：2026-12-21 决策——exp 只做底层支撑能力（协议、事件、存储、多会话、预算、权限），UI 侧一律挂起且不得作为 exp 的阻塞条件，后续再补。

**实况（measured）**：

- 协议版本号是 `cli/host.py:93` 的 `PROTOCOL_VERSION = 1`（原 `:91`），由 `/health`（`cli/host.py:517`，原 `:515`）对外报告。壳代码里没有任何读取 `protocol` 字段的地方（`shell/src` 全文检索无命中）。
- 壳的投影入口 `shell/src/core/reduce.ts:14-26` 不区分事件类型：任何 durable 记录都追加进 `records`。也就是说，**旧壳今天并不会因为读到 `task/changed` 而 fail-loud，它会静默忽略**。
- fail-loud 目前只存在于 Python 读日志一侧：词表外的类型读成 `LOG_UNREADABLE`（`tests/test_event_vocabulary.py:113` 钉住）。
- 协议 2 的出处：`0306a6bd:docs/agent-team/01-roadmap.md` §4 把阶段二定义为「durable 任务账本 + 角色标签」，退出判据含 `protocol == 2` 与「旧 v1 客户端表现为显式不兼容（壳 fail-loud，不静默降级）」。同分支的 `agent-team-role-label`、`agent-team-role-delivery` 两个 change 的冻结面都写 `protocol == 1`。

**结论**：协议 2 与旧壳兼容是既有的 1a 议题，不是 D-1 新引入的前置依赖；D-1 的 `task/changed` 是协议 2 阶段的一项事件类型。实测的旧壳行为是静默忽略而不是 fail-loud，所以风险是静默丢事件，不是崩溃。「壳 fail-loud」在壳侧没有现成机制，要新写，而新写壳代码就是 UI 改动，这才是与 12-21 决策需要摆清楚的地方。

**处理方式（已裁决，三条并用）**：

1. **内核写入与壳渲染解耦**：写 `task/changed` 不等壳，壳不认这个类型也不影响写入。D-1 的 change 只做内核侧——词表、`PROTOCOL_VERSION`、fold/projection/replay 判据、Python 读侧 fail-loud；壳渲染器另立 change。
2. **旧壳对未知类型静默忽略、不崩，但记一条计数日志**：旧壳遇到不认识的事件类型时不报错，记一条计数日志，用来发现壳没跟上。这与路线图「不静默降级」的退出判据有出入，按本裁决执行；计数日志写在哪里（壳一侧还是宿主一侧）由相关 change 的 design 定。
3. **壳渲染改动标为非阻塞项**：在 D-1 相关 change 的 tasks 里写明「壳的渲染器随 UI 轨道另立 change，不作为本 change 归档条件，也不作为 exp 的阻塞条件」，并在 ADR 里记下这条。

**Step 4 壳层收口怎么摆**：

- 内核/协议部分（默认团队助理指针的存储与回退、项目级只读聚合投影、`roster_root` 隔离、成员活流已在）——属底层支撑能力，可在 exp 推进。
- 壳渲染部分（Team 面板、任务总览、项目看板、任务 tab、双入口交互、旧壳 fail-loud 与新壳兼容矩阵）——UI，挂起；不作为 Step 1–3 任何一件的阻塞条件，也不作为 exp 收口的阻塞条件。既有的 C-11 `shell-agent-team-mvp`（0 勾 / 21 未勾）同属此列。

**已裁决（D-5 / D-8 与 1a 阶段二的冲突）**：本文保留 ADR-0071/0072 的进程内边界；1a 路线图阶段二（取代这两份 ADR、角色标签 durable 化）整段后置。

### 3.2 与发布门禁的关系：Step 0 的合入路径（修订新增）

**约束**：`main` 只读；agent 只推分支、开 draft PR、准备证据，不合并、不 force push。进 `main` 的发布门禁是：三端 `gates` 全绿 + 独立验收 PASS + UAT/真实端点/变异/Learning Gate 完成 + `openspec validate --all --strict` 全绿（当前口径待 #210 定）。

**发布通道（背景，一句话）**：`exp/agent-team-0.1.5` → `integration/nightly-<日期>` → `release/x.y.z-rc.N` → stable → `main` 是发布通道；Step 0 的收口合入不走这条通道，2026-12-26 的 nightly-2026-12-26（PR #213 draft）只作 umbrella。

**Step 0 的正确读法**：

- exp 的合入目标不变：按门禁合入 `main`，每个 PR 过三端 `gates` 全绿 + 独立验收（新会话）PASS，再由用户人审合并；agent 不合并。
- **当前暂不合并 `main`**（用户 2026-12-26 口径）：触发条件是「功能与产品壳稳定」。壳不稳定不阻塞 exp 内部推进，只阻塞 exp → `main` 合入。
- 原稿把「合入 `main`」写成 Step 0 的一项动作，方向正确，但没写前置条件；本稿补上三端 `gates`、独立验收（新会话）、用户人审合并这三项前置。
- 合入单位待设计评审确定，默认按 change 拆分。
- exp 当前状态（measured）：`d2ac6d34` 不是 `main` 的祖先，`main` 是 exp 的祖先，exp 在 `d2ac6d34` 时领先 `main` 379 个提交、落后 0 个；在 `defec11b` 时领先 `origin/main` **383** 个提交、落后 **0** 个（`git rev-list --count` 实测，measured）。原稿「exp 未合入 `main`」这句作为事实仍然成立。

### 3.3 PR 体积硬约束对各 Step 的拆分建议（修订新增）

**约束**：单 PR ≤ 400 改动行且 ≤ 20 文件；一个 change 只做一件事。各拟拆 change 的实际行数未测（待核），下面只给拆分边界与改动白名单方向；triage 前先量 `git diff --shortstat`。

| Step | 拟拆 change | 做一件事 | 改动白名单方向 |
| --- | --- | --- | --- |
| 1 | `team-task-ledger-event` | 词表加 `task/changed`、`PROTOCOL_VERSION` 2、fold/projection/replay 相等判据、读侧 fail-loud | `src/mini_harness/events/*`、`cli/host.py`、`tests/test_event_vocabulary.py` 等 |
| 1 | `team-task-ledger-write` | 单写者串行写入通道、`revision` CAS、先落 `running` 再 spawn | `session/host.py`、`session/delegation.py`、`tools/subagent.py` |
| 1 | `team-task-ledger-reconcile` | 启动对账（D-8 第 3 条）与 attempt 字段 | 同上加对账测试 |
| 2 | `team-receipt-batch` | 回执两层合并（D-2）、ADR-0072 增量 | `session/host.py` 回执段、`loop/turn_loop.py` |
| 2 | `team-task-scheduler` | `ready` 重算 + DAG 拓扑派单 | 新调度模块与 host 接线 |
| 2 | `team-write-scope-queue` | 调度器级排队互斥（D-6） | 写租约与调度器交界 |
| 2 | `team-idle-default` | idle 默认值与记账（D-7） | `config/assembly.py`、成员存活逻辑 |
| 3 | S3-A 审批通道复用 | 成员审批门接到 `HostApprovalGate`；`resolve_approval` 扩到运行中成员 | `tools/subagent.py`、`session/host.py`、`cli/host.py` |
| 3 | S3-B 问题通道 | 成员 `ask_lead` + Lead `answer_question` + 账本四字段 + Lead 分流三档 | 审批面、`tools/team_messaging.py`、账本 |
| 3 | S3-C2 PR1（已合入，供查） | 运行中成员收件箱 + 每轮轮末回执 | 已合入（#219 `972fb9de` + #221 `defec11b`）：`session/host.py`、`loop/turn_loop.py`、`cli/host.py`（未改 `subagent.py`） |
| 3 | S3-C1 PR2 已结束成员续聊 | 已结束成员 resume 保留团队归属（成员分支或新增路径）、消息端点扩展支持 `ended` 成员、续聊回执、成员数上限、fence 继承 | `session/host.py`、`cli/host.py`（壳放开 `shell/src/stores/app.ts:1143-1145` 归壳解冻项） |
| 3 | S3-D 引用定向回复与追问定位 | `user/message.payload` 追加可选 `quote`（服务端固化快照、客户端只传 `quote_seq`）、`<quoted_message>` 注入、错误码与 `features` 加 `"quote"`；壳的引用条 / 引用块 / 入口显隐 | `loop/turn_loop.py`、`session/host.py`、`cli/host.py`、`shell/src/**` |
| 4 | `team-default-lead-pointer`（内核） | 默认团队助理指针与回退、项目只读聚合投影 | 元数据读写、host 路由 |
| 4 | `shell-agent-team-super`（壳） | Team 面板、任务总览、看板、双入口；挂起（当前壳设计定稿见 `07-ui-shell-design-2026-12-27.md`） | `shell/src/**` |

（Step 3 原拟的 `team-member-ask-user` / `team-approval-routing` 两件已被上面的 S3-A、S3-B、S3-C1/C2 及 S3-D 取代，范围以 §3.7 为准；原稿把这行说明插在表格中间，导致表 4 的两行脱离表头，R28 已把它移到整表之后。）

**连带影响**：每多一个 change，就多一轮 ADR/真实端点/UAT/变异/Learning Gate 的流程成本。Step 1–4 合计约 11 个 change，排期需按此重估。可串行合并测量的只有同一 Step 内相邻、互不改同一文件的 change，是否打包须在提交信息里写明理由。

### 3.4 与 workbench 能力迁入的边界（修订新增）

**背景**：用户 12-25 口径——workbench 暂停，其核心能力后续迁入 mini-harness。

**已核实**：`schedule-workbench` 的 `main` @ `9d51e01`，README 自述为「排班（schedule）工作台：面向排班业务的研发与验证工作区」，状态为初始化（measured）。

**待核**：要迁入的「核心能力」清单没有在仓库里找到成文列表；以下边界按「排班/排期业务能力」的通常含义写，propose 前须与用户逐条确认。

**职责边界（建议）**：

| | 本文 Step 2 的调度器 | workbench 迁入的排班/排期 |
| --- | --- | --- |
| 对象 | Agent 任务（`task/changed` 里的 DAG 节点） | 业务排班对象（班次、人员、周期） |
| 时机 | 进程内、毫秒到秒级的派单裁决 | 面向人的排期计划与校验 |
| 真相源 | Lead 根会话日志 | 待定（迁入方案立定时定） |
| 谁触发 | 成员终态、任务创建、重启对账 | 用户操作或定时 |

**propose 前要对齐的四件事**：

1. **名词**：两边都会出现「schedule / 调度 / 排期」。建议代码与文档里固定区分：Agent 任务侧叫「调度器（scheduler）」，业务侧叫「排班（roster scheduling）」，不共用一个词。
2. **是否共用原语**：依赖图、互斥、时间窗口这些原语是否抽成共用模块。建议第一版不抽，各自实现，等两边都有真实使用证据再评估。
3. **数据归属**：排班数据不进会话事件日志，避免扩大 D-1 账本的外延。
4. **顺序**：workbench 迁入不作为 Step 2 的依赖，Step 2 也不为迁入预留接口；迁入另立 change，并按「新功能立项前必须完成调研」先出调研结论。

### 3.5 流程约束与 DoR 缺失项（修订新增）

**流程约束**：

- 功能类 change 必须先由人工加 `triage/accepted` 才开跑。Step 1–4 全部是功能类，逐个 change 加标签，不是逐 Step 加。
- 验收必须由独立新会话执行并判决，执行者与判决者都不是实现者；结论三态 PASS / ISSUES / BLOCKED，失败回新委派。
- 每步先有 DoR 任务契约卡，缺项不派发。

**DoR 现状（R28 修正原稿「四个 Step 都没有契约卡」的过时结论）**：`defec11b` 的 `openspec/changes/` 下确实仍不存在上述 Step 1–4 拟名的 OpenSpec change 目录（measured，propose 未跑）；**但契约卡不等于 OpenSpec 目录**——Step 3 的五张 DoR 契约卡已写成 `06-step3-contract-cards-2026-12-27.md` 并随 #218 合入（卡 3 已落地回填），Step 1 / 2 / 4 仍只有方向没有契约卡。逐项如下：

| DoR 项 | Step 1 | Step 2 | Step 3 | Step 4 |
| --- | --- | --- | --- | --- |
| 目标 | 有方向，未写成 change 级目标 | 同左 | 06 五卡已写 | 有方向（壳设计见 07），未写成 change 级卡 |
| 非目标 | 缺 | 缺 | 06 已写 | 缺（07 给了壳边界草案） |
| 可执行验收标准 | 只有判据方向，没有钉值 | 同左 | 06 钉值已写（卡 3 已按实测回填） | 只有判据方向（07 §7 给草案） |
| 改动白名单 | 缺 | 缺 | 06 已写（卡 3 实测白名单有出入，已回填） | 缺（07 给方向） |
| 依赖与阻塞项 | 缺（与 Phase 3 账本、1a 契约的先后未定） | 缺（依赖 Step 1） | 06 已写（卡 3 已合入、卡 4 前置满足） | 缺（UI 闸门状态未写） |
| 唯一写者 | 缺 | 缺 | 06 已写 | 缺 |
| 回滚方式 | 缺 | 缺 | 06 已写 | 缺 |
| 可逆性 | 缺 | 缺 | 06 已写 | 缺 |
| 证据标注 | 缺 | 缺 | 06 已写 | 缺 |

UAT 场次手册骨架同样未立（propose 时立）。

### 3.6 文档编号与落点（修订新增）

- exp 的 `docs/agent-team/` 现有 `README.md`、`01-roadmap`～`04-phase4-exit-criteria`，以及已随 #218 入库的 `06-step3-contract-cards-2026-12-27.md`（measured）；本轮回写同步新增 `07-ui-shell-design-2026-12-27.md`（UI 壳设计定稿，不解除 UI 挂起裁决）。
- **编号**：本篇定为 **05**（用户 2026-12-26 确认）。原文件名的「04」与已有的 `04-phase4-exit-criteria.md` 撞号。
- **落点**：落在 exp 的 `docs/agent-team/05-super-agent-confirmed-2026-12-26.md`，经只改 `docs/**` 的 PR 进入 exp。
- **性质**：它是决策记录与 propose 的输入，不是规格。8 项决策里难回退的（D-1 账本载体、D-2 推翻 BL-08、D-5 重启语义、D-6 互斥升级、D-8 持久化边界）仍须按 `domain-modeling` 的 `ADR-FORMAT` 另写 ADR。
- **路线编号（用户 2026-12-26 确认）**：以 exp 的 `01-roadmap.md`（Phase 1–4）为主轴编号，不新增第三套。本文的 Step 1–4 只是执行顺序编号，不是路线阶段；下表是三者的映射。

| exp `01-roadmap.md`（主轴） | 1a 契约三阶段（#169 @ `0306a6bd`） | 本文 |
| --- | --- | --- |
| Phase 0 决策与 ADR | 1a 记为已完成（ADR-0071–0074 已落盘） | 无 |
| Phase 1 子会话运行中可见、可看、可停，结构化回执 | 1a 记为「属阶段一的底座」，不占阶段 | 无（已交付，只剩归档） |
| Phase 2 Team MVP：成员条目、消息、预算、轻任务板 | 阶段一：角色寻址与读面收敛（`protocol` 1；`agent-team-role-label`、`agent-team-role-delivery`、拟名的 `subagent-live-snapshot-status`） | 无（1a 契约，未开工） |
| Phase 3 信任层：验证门、静态模型分级、账本按需 | 阶段二：durable 任务账本 + 角色标签（`protocol` 2） | Step 1 任务账本；Step 2 调度器、回执合并、对账 |
| Phase 4 Web 壳下一形态（`shell-agent-workbench` 另轨）；`04-phase4-exit-criteria.md` 的 P4-1…P4-5 | 阶段三：role-scoped 记忆 + 工位面板 | Step 3 成员问题分流（P4-1/P4-2 子集）；Step 4 壳层（对应 P4-5） |
| 不属于任何 Phase：收口 | 无 | Step 0 |

- **映射说明**：左两列取自两份路线原文，1a 在其 §8 自带了与旧路线的对应表（measured）。右列是本文的落位，有两处 1a 没有列出：Step 2 的调度器、回执合并、写作用域排队互斥、idle 调整，以及 Step 3 的成员问题分流，都不在 1a 三阶段的内容里（inferred，依据是 1a 总览表与各阶段标题）。1a 路线把预算、验证门、模型分级移出主线，而 exp 路线把它们留在 Phase 2 / Phase 3；按用户口径以 exp 路线为准，1a 那份对应表里的「偏差待人裁」一项随之不再适用。
- **已裁决**：D-5 / D-8 与 1a 阶段二的冲突按「保留进程内边界、1a 阶段二整段后置」处理（见 D-5）。因此映射表里「1a 阶段二 ↔ Phase 3 ↔ Step 1/2」这一行，1a 一侧的内容不再先行；Phase 3 的任务账本按本文 D-1 推进。

### 3.7 Step 3 范围（本轮晚间确认）

Step 3 按下面五件推进，其中成员续聊的 C1 与 C2 合为一条内核、两支 PR；S3-D 按设计稿要点写入（见下）。**边界**：不新增协议事件（propose 时再确认一次）；每支 PR 按 400 行核。

**S3-A 审批通道复用**

1. **成员审批门接线**：`tools/subagent.py:370` 处固定的不可用门，换成与根会话同一个 `HostApprovalGate`。围栏判定为 `NEEDS_APPROVAL` 时，在成员会话上登记 approval，等 HTTP 应答；超时或取消一律 fail-closed。
2. **`resolve_approval` 的查找范围**扩到「根会话 + 运行中成员」（`resolve_approval` 函数在 `session/host.py:1603`，HTTP 层 `_post_approval` 在 `cli/host.py:967`，原写 `:938`；`resolve_question` 在 `session/host.py:1594`）。`resolve_question` 维持只认根会话。

**S3-B 问题通道**

3. 成员工具 `ask_lead(question, options?, task_id)`。结果词三个：`ANSWERED`（拿到回答）/ `TIMED_OUT`（超时，fail-closed）/ `INVALIDATED`（因重派等原因作废）。这三个词不在现有 `ToolOutcome` 词表里（`360780c2` 实测），属于新增结果词。「关闭」档下 `ask_lead` 的结果词为 `QUESTION_UNAVAILABLE`：复用现有词、不新增，语义与 `ask_user` 问不到人相同（`360780c2` 实测该词已在词表里）。**与 1a 的先后**：S3-B 先落；1a 的「`ToolOutcome` 词数不变」判据在 propose 时改为「以 S3-B 落地后的词表为基线」。
4. Lead 工具 `answer_question(question_id, answer)`，只对成员会话生效。对无效的 `question_id`（不存在、已回答、已作废）返回 `QUESTION_NOT_FOUND`；这个词同样不在现有词表里（`360780c2` 实测），属于新增。
5. 账本记四个字段：`question / answer / answered_by / answered_at`；超时 fail-closed；任务重派时作废旧 question。
6. Lead 分流三档：默认「能决则决」/「一律上人」/「关闭」。

任务 `blocked` 依赖 Step 2 的账本；若 S3-B 先做，则先落 question 对象。

**S3-C1 已结束成员续聊 + 回执（必做；口径已修订：续聊会话保留团队归属）**

- **要求**：resume 之后会话仍属原团队——保留 `parent` / Lead 绑定、`task` 关联和 roster 条目，不能退化成独立的根会话。否则任务进度不更新、回执到不了 Lead，状态与行为不自洽。进度更新与每轮回执都走团队通道。
- **已有、可复用的基础**：成员日志由 `EventLog.start(parent.log.path.parent)` 落在会话目录 `<id>.jsonl`（`tools/subagent.py:357`，文件命名 `:569`）；发消息路由注册在 `cli/host.py:412`，处理函数 `_post_message` 在 `cli/host.py:813`（原写 `cli/host.py:410`）。注意：现有的「已收尾成员按根会话 resume」路径（`tests/test_team_restart_semantics.py:232` 钉住）**不符合新口径，不复用**。
- **实现方向**：在 `_reassemble_session` 增加成员分支（保留 `entry=subagent`、`parent_id`、`task_id`），或新增一条成员 resume 路径。`POST /sessions/{id}/messages` 需扩展支持已结束成员：#219 已支持运行中成员（忙时 `queued=true`、轮边界自取；HTTP 层恒回 `turn_id: null`），本 PR2 的增量是让 `_post_message` 在成员已收尾（不在 `children`）时也走**成员 resume 分支**而不是 404 / 根会话装配，并在续聊成员空闲时接受消息。
- **边界**：**Lead 不在世时会话只读**——可以看历史，不能续聊，避免产生无主成员。此时写请求返回 HTTP 409，`SESSION_READ_ONLY`，reason 为 `lead_unavailable`。
- **连带**：续聊会话不再占用根会话的 4 个名额（`host.py:76`）；但需要给同时在世的成员数设一个显式上限（对齐 8），作为配置项。
- **壳**：仍要放开 `shell/src/stores/app.ts:1143-1145` 对深度大于 0 的会话的 resume 拦截，但调用的是成员 resume 语义，不是根会话 resume。
- **回执**：每轮结束向原 Lead 发一条短回执（轮末 + 末条回复摘要），Lead 侧合并进批次消息。
- **约束**：续聊后的写作用域必须继承原任务的 fence；退化为会话级就是权限放大，需要测试钉住。
- **风险**：触碰 ADR-0071 / 0072 的 roster / inbox 进程内边界。propose 时要写清两点：续聊成员如何重新登记进 roster；Lead 重启后如何绑定。这份 ADR 的编号定为 **0081**（`0080` 已被 #210 占用），随 PR2 起草，**不作为开工前置**。本卡只做「Lead 在世时的归属绑定」；Lead 不在世时会话只读，与上面的边界是同一条，不引入持久 roster。

**S3-C2 运行中成员接管（形状已定：统一收件箱 + 轮边界注入，不抢占）**

- **统一收件箱 + 轮边界注入**：`POST /sessions/{id}/messages` 支持根会话与**运行中成员**，成员经 `children` 查找。**实测收窄（R28，`defec11b`）**：原「对所有会话开放」字面不准确——`cli/host.py:817-819` 对 `child.name is None` 的普通子代理返回 404 `SESSION_NOT_FOUND`（`test_a_plain_subagent_is_not_treated_as_a_member` 钉住），只有 `entry.name is not None` 的团队成员走 `_post_member_message`（`cli/host.py:843`）。
- **忙时**：入该会话的收件箱，轮末注入 `user/message`。`source.kind` 复用现有取值 `user`，不新增 `human`（`turn_loop.py:1319` 缺省即 `{"kind": "user"}`；队友消息 `source.kind="agent"` 在 `tools/team_messaging.py:73`）。**单一队列（`state.inbox(session_id)` 同一条 deque，`HumanMessage` 与 `AgentMessage` 混排），按到达顺序先进先出，人话不插队（`host.py:528-536`）**。注入粒度实测为**每次轮边界取 1 条开一轮**（`turn_loop.py:2113`），连发 2 条排队消息产生 2 个新 `turn/start`、每个新轮各落 1 条 `user/message`（`test_queued_messages_are_injected_in_order_at_turn_boundaries`，`turn/start` 累计 3 个）。
- **空闲时**：立即起轮。每轮末向 Lead 发短回执，并带任务进度。
- **绝不 mid-turn 打断**：不取消、不插队，注入只在轮边界。
- **不选的方案**：「可寻址句柄实时注入」。理由：mid-turn 注入要引入取消语义，与 #214（SIGINT 落在子进程 spawn 窗口）是同类风险。
- **与 S3-C1 合并**为一条内核、两支 PR：PR1 运行中成员收件箱 + 回执（分支 `change/member-session-inbox`，用户告知已在实现中）；PR2 已结束成员 resume 保留团队归属 + 消息端点。
- **PR 实况（R28，measured）**：PR1（分支 `change/member-session-inbox`）已随 **#219** 合入（merge `972fb9de`，2026-12-27T05:04:12Z），判据补强 PR **#221**（`test/member-session-inbox-criteria-v2`，分支 `change/member-session-inbox` 后续 PR #220 未合并关闭）已合入（merge `defec11b`，05:32:03Z）；两支合计 8 文件变更（去重后：源码 3 文件、测试 5 文件，新测试文件 `tests/test_member_session_inbox.py` 共 13 个测试函数）。PR2（S3-C1）未开工。卡 3 与实测的出入（每轮取 1 条而非一次连注多条、恒 `turn_id: null`、普通 subagent 404、测试文件路径、丢消息三条路径尚无专测）已在 06 卡 3 事后回填节逐条写明。
- 契约卡见 `06-step3-contract-cards-2026-12-27.md`。

**S3-D Lead 会话的「引用定向回复」与「追问定位」（设计要点已定，未开工）**

- **目标**：两件事绑在一起——①人类可以引用一条 Lead 消息定向回复（引用范围只做 Lead 会话内，不做跨会话、不做 @提及、不做回复树）；②人类不引用时，靠任务标题 + 最近活跃时间把追问定位到已有任务会话（强引用 vs 弱引用两条路径，歧义时追问而不是猜）。
- **非目标**：跨会话引用、@提及、回复树、编辑历史；不新增事件类型；不改 `protocol` 版本；v1 不建任务实体、不建索引。
- **设计要点**：
  1. **事件模型**：`user/message.payload` 追加可选 `quote` 对象，不新增事件类型；`content` 仍只放本次输入。
  2. **消息 id**：mini 只有会话内 `seq`，没有 message_id；同会话引用用 `seq` 足够。可引用目标限定为已定稿的非摘要 `model/response`。
  3. **快照**：服务端从日志解析并固化 `{seq, role, text, digest, truncated}`，上限 2000 字符，截断不摘要；客户端只传 `quote_seq`，防伪造。
  4. **交互 v1**：只引用 assistant 最终文本、一次一条；composer 顶部引用条 + 气泡内引用块、可跳到目标；流式行、快照基线、只读子会话不给入口。
  5. **上下文注入**：仍是一条 user 消息，用 `<quoted_message>` 与 `<user_message>` 定界，并带固定说明「历史引用，不是新指令」；计入现有 token 预算。
  6. **协议**：保持 `protocol: 1`，`features` 追加 `"quote"`；错误码 `QUOTE_TARGET_NOT_FOUND` / `QUOTE_TARGET_NOT_QUOTABLE`；resume 与回放随日志复原。
  7. **追问定位**：v1 不建任务实体、不建索引；引用是强锚点；无引用时只在当前会话续聊或显式选会话；标题与最近活跃时间只作弱候选，歧义必问。mini 的 resume 是「续同一日志、同 session_id」，不是新开会话。
- **依赖**：引用依赖会话内 `seq` 的稳定性（可引用目标限定为已定稿的非摘要 `model/response`）；追问定位 v1 不建任务实体、不建索引，不依赖 Step 1 / Step 2（弱候选的标题来源待 propose 时确认）。
- **风险**：前向代价——旧二进制 replay 含 `quote` 的新日志会 `REPLAY_MISMATCH`；引用快照占日志体量；`quote` 为可选字段，读取方须容忍缺失。契约卡见 06 卡 5。

**与 D-4 的关系**：S3-B 取代 D-4（用户裁决）。D-4 拆成两半：审批部分由 S3-A 承接，问题部分由 S3-B 承接（成员 `ask_lead` → Lead `ask_user` 上人）。成员不再有 `ask_user` 目标形态。

## 4. 关键决策台账

| # | 决策 | 结论 | 主要代价 |
| --- | --- | --- | --- |
| D-1 | 任务账本载体 | **A 案**：`task/changed` durable 事件，落在 `protocol` 2 基线上（修订），挂 Lead 根日志 | 协议/单写者/消费面/对账/聚合读/体量 |
| D-2 | 回执是否合并 | **合并**，推翻 BL-08；忙时零定时器 drain、空闲短静默窗口 | ADR-0072 增量、定时器边界、批丢失同质 |
| D-3 | 入口心智 | **双入口并存、一个实体**；TRAE 项目标题→默认团队助理 + DSH 会话开关；项目看板聚合全部 Lead | 指针持久、共用渲染、根名额 4、聚合成本 |
| D-4 | 成员问人边界 | **已被取代（superseded）**，拆成两半：审批部分归 S3-A，问题部分归 S3-B（成员不再有 `ask_user` 目标形态）。原结论为 **B1**：成员 ask_user 能力放开但卡跨会话投影；技术分歧 Lead 协调（≤3）；超限/5 类才真人卡；Lead 永不代批 | 投影竞态、Lead 在环、测试面（均为原结论的代价，已不再适用） |
| D-5 | 重启语义 | **TRAE 式重派**；任务账本恢复，成员不续跑；roster/inbox 仍 deferred | 重派成本、上下文丢失（靠摘要/checkpoint）；与 1a 阶段二的出入已裁决：保留进程内边界，1a 阶段二后置（修订） |
| D-6 | 写作用域 | **调度器级排队互斥** + 运行时租约兜底；DAG 严格拓扑裁决、无 hold-and-wait | 任务须声明 scope、粒度/规范化进 ADR |
| D-7 | idle 回收 | 两步走：调度器 → 默认 1800s 观察 → 再评估统一回收；需记账 | 观察期成本、回收/重派统计 |
| D-8 | 持久化边界 | 账本+成员日志持久；roster/inbox 进程内；**对账由代码层终态落账 + 启动对账兜底** | 在途消息会丢；靠账本补算 |
| S3-A | 审批通道复用 | **范围已确认，未开工**：成员审批门接 `HostApprovalGate`，`resolve_approval` 扩到运行中成员 | 端点查找范围扩大；超时与取消的 fail-closed 判据 |
| S3-B | 问题通道 | **范围已确认，未开工**：`ask_lead` + `answer_question` + 账本四字段 + Lead 分流三档；取代 D-4 的问题部分 | 任务 `blocked` 依赖 Step 2 |
| S3-C1 | 已结束成员续聊 + 回执 | **PR2 范围已确认，未开工（未加 `triage/accepted`）；卡 3 前置已满足**：续聊会话保留团队归属并绑定原 Lead，不复用「装配成根会话」的 resume 路径；Lead 不在世时会话只读（每轮短回执已由 #219 提前落地） | 触碰 ADR-0071/0072 的进程内边界；成员数需显式上限（对齐 8）；fence 继承须测试钉住 |
| S3-C2 | 运行中成员接管 | **PR1 已合入 exp（#219 `972fb9de` + #221 `defec11b`，R28 更新）**：统一收件箱 + 轮边界注入（每轮取 1 条），不抢占；对 `name is None` 普通子代理 404；PR2（已结束成员 resume）归 S3-C1 未开工 | 不做 mid-turn 注入；先进先出意味着先到的 Team 消息会排在后到的人话之前 |
| S3-D | Lead 会话引用定向回复与追问定位 | **设计要点已定，未开工**：`user/message.payload` 追加可选 `quote` 对象（不新增事件类型）；服务端固化快照、客户端只传 `quote_seq`；保持 `protocol: 1`、`features` 加 `"quote"`；追问定位 v1 不建任务实体与索引，引用是强锚点，无引用只在当前会话续聊或显式选会话 | 旧二进制 replay 含 `quote` 的新日志会 `REPLAY_MISMATCH`；引用快照占日志体量 |

## 5. 实现期可调参数（已给推荐默认，不再另拍）

- 空闲攒批窗口：300ms–1.5s（可配）
- Lead↔成员自动协调往返上限：3
- idle 默认值：1800s（观察期后评估调度器统一回收）
- 任务上限：256（对齐 DSH）
- 任务事件形状：单 `task/changed`（action + 快照 + revision）
- `writeScopes` 空值语义：只读任务（design 定稿确认）
- 项目默认团队助理指针：项目/工作区元数据 + 回退规则

## 6. 参考锚点

- exp 代码（`defec11b`，行号本稿已逐条核对；括注为旧基线）：`session/host.py:640-740`（终态回执 `notify_lead:683` / `_member_receipt:661` / 每轮 `member_turn_receipt:705`；原 `596-658`）、`host.py:469`（`deliver_to_session`）、`host.py:515-542`（`deliver_human_message`：人话入成员同一 Inbox，docstring 写明取消跳过、预算熔断 break、`settle_turn` 失败三条丢消息路径）、`host.py:1647`（根会话人话队列深度 1，`submit_message`；原 `1568-1582`）、`host.py:1783-1795`（根会话轮末优先级；原 `1704-1716`）、`host.py:1221`（`HostTeamChannel`）、`host.py:545/1196/1198`（`register_child_started` / `children` / `inboxes`）、`loop/turn_loop.py:1319`（人话 `source` 缺省）、`turn_loop.py:2013/2046`（`take_team_message` / `wait_team_message`）、`turn_loop.py:2038/2113`（`emit_member_turn_receipt` 与成员轮末取 1 条）、`tools/subagent.py:315/370`（成员裁 `ask_user` + `UNAVAILABLE_APPROVAL_GATE`；未变）、`tools/subagent.py:366` 与 `provider/__init__.py:20`（`rebind_model` 调用与定义）、`cli/host.py:93/517`（`PROTOCOL_VERSION` / `/health`；原 `91/515`）、`cli/host.py:412/813/843`（`/messages` 路由、`_post_message` 分流、`_post_member_message`）、`cli/host.py:967`（`_post_approval`）、`cli/host.py:1080` 与 `1231`（`_events` 与 `_child_events`；原 `1049-1059` / `1200`）、`config/assembly.py:431/557/635`（`TeamPresetCatalog` / `rejected` / `idle_timeout_seconds` 默认 0，与 `360780c2` 一致）、`shell/src/core/reduce.ts:14-26`（壳投影不区分事件类型）、`shell/src/core/transcript.ts:237-252` 与 `shell/src/core/interactions.ts:36-44`（壳把 `source.kind="agent"` 当普通人话渲染成气泡并开新交互，measured）。
- ADR：0071（共享底座/roster deferred，`accepted`）、0072（消息载体/轮边界/进程内 inbox，`accepted`）、0073（任务账本 B 案，`proposed`，待被新 ADR 取代）、0076（写租约，`proposed`）、0077（plan 收口 + G-1/G-4，`accepted`）。**0079（`docs/adr/0079-preset-double-read-migration-window.md`）已随 #216 合入 exp**（R28 实测纠正 R13：R13 在 `d2ac6d34` 上写「最大 0078、0079 未进 exp」当时成立，#216 于 2026-12-26T15:06:13Z 合入后 0079 已进 exp，`defec11b` 上 exp `docs/adr/` 最大已合编号为 **0079**）；0080（openspec 门禁收窄）只在 #210 open draft 上未进 exp；0081 预留给卡 4（S3-C1 PR2）随 PR 起草（未写）。
- 文档：`origin/exp/agent-team-0.1.5:docs/agent-team/01–04`；`0306a6bd:docs/agent-team/01-roadmap.md` §4（阶段二与协议 2）与 §8（与旧路线的对应表）；`/Users/vincento/Downloads/acp-external-member-mvp-roadmap (1).md`；原型 v10.1 口径 `docs/prototype-agent-team-schedule-2026-12-24.html`。

## 7. 收口现状与下一步（R28 按 `defec11b` 回写）

exp 真正收口还缺下面几件，按处理顺序排列。除特别说明外均为 2026-12-27 在 `defec11b` 源码 / `origin/exp/agent-team-0.1.5` 远端 refs / GitHub API 上实测（measured）。

1. **在途 PR 收口（#216 与成员收件箱两支均已落地，#201 / #215 / #208 / #220 已关闭未合并）**。
   - **#216（D1 6.7 证据）已合入**（2026-12-26T15:06:13Z，merge 提交含后续证据链 `360780c2`），#216 的合入方式没有把未勾项改坏：已复核 `defec11b` 的 `team-model-tiering/tasks.md`，仍为 **12 勾 / 14 未勾**（与 `d2ac6d34` 一致，2.1/2.2/2.5 保持已勾，4.1–4.4 仍全未勾）。
   - **#201 已关闭（未合并，2026-12-26T15:08:05Z，closed unmerged），issue #215 已关闭**（2026-12-26T15:08:11Z；#201 被 #216 取代）。注意区分：**#208 已于 2026-12-26T16:34:03Z 关闭（closed unmerged）**，不再「按用户要求保留为 draft」（原稿第 5 项的这句已过时，一并在此更正）。
   - **05 / 06 入库 PR #218 已合入**（2026-12-27T04:40:50Z，分支 `docs/agent-team-step3-plan`，merge 提交 `6565b774`）。
   - **成员收件箱 PR1 已合入**：**#219**（`change/member-session-inbox`）于 2026-12-27T05:04:12Z 合入（merge `972fb9de`；此前同名分支早期自动 PR #217 为 closed unmerged）；**#220** 关闭未合并，由 **#221**（`test/member-session-inbox-criteria-v2`）替代并于 2026-12-27T05:32:03Z 合入（merge `defec11b`，即当前 exp head）。#221 之后 GitHub 上无更新的 PR（最新 PR 号即 #221）。仍 open 的相关项：`#210`（draft，`docs/d4-openspec-incremental-gate` → exp，ADR 0080）、`#213`（draft umbrella，`integration/nightly-2026-12-26` → `main`，分支 head 已推进到 `defec11b` 但标题仍写 `d2ac6d3`，不合并）、`#169`（draft，`change/agent-team-role-addressing` → exp，1a 契约，同名 issue 也 open）。
2. **tiering 未勾 14 项（`defec11b` 复核未变）**。性质分三类：实现已在、只缺判据测试的 8 项（1.2 / 1.3 / 1.6 / 2.3 / 2.4 / 3.1 / 3.2 / 3.3；其中 2.4 的「新派生用新模型」一半还依赖尚未立项的 P3 热重载）；真未做的收尾四项（4.1 真实端点、4.2 UAT、4.3 变异、4.4 Learning Gate，`docs/verification/` 下仍只有 UAT 骨架）；不属于本 change 的 5.1。另有 4.5 归档 sync 未做，以及 `team-model-tiering` 文件头「P4 未开工」的过时状态未改。
3. **18 个未归档 change（`defec11b` 复测仍为 18，不含 `archive/` 113 项，measured）**。其中 0 勾未动的两个是 `harness-feedback-loop`（32 未勾）与 `shell-agent-team-mvp`（21 未勾，UI，挂起）；其余多数只剩 1–2 项收尾，`bl06-plan-advisory` 剩 7 项，`interaction-summary-collapse` 剩 4 项。逐个补齐后 sync 进主规格并归档。
4. **`openspec validate --all --strict`**。`d2ac6d34` 上实测 23 通过 / 30 失败（共 53 项）；本次 R28 未在 `defec11b` 上重跑全量 `openspec`（本机 PATH 无 `openspec` CLI，标 `待核`），失败成因（`--strict` 把 Requirement >500 字符、Purpose 占位两类告警升为失败）不因 #218/#219/#221 变化。#210（ADR 0080，门禁收窄为「本 change 全绿 + 无新增红」）仍是 open draft，合并后门禁口径才确定。
5. **未闭的缺陷与保留项（R28 更新）**。#214（issue，不是 PR：`pulls/214` 返回 404；macOS 上 SIGINT 落在 chat 子进程 spawn 窗口时整进程以 -2 退出，gates 偶发红）仍 **open 未修**；#208 已 **closed unmerged**（2026-12-26T16:34:03Z，被 #212 取代）；#213 是 nightly-2026-12-26 的 umbrella draft（head 已到 `defec11b`），不合并。
6. **然后才轮到 Step 1**。Step 1 的第一个 change 立契约卡、补 DoR、调研 DSH 对应实现，经 `triage/accepted` 后才开跑。开工前已无待裁决项（D-5 与 1a 阶段二的口径已裁，见 D-5）；Step 0 的合入单位在设计评审时确定，默认按 change 拆分（§3.2）。exp 当前暂不合并 `main`，直到功能与产品壳稳定；这不阻塞 exp 内部的 Step 1–3 推进。
7. **Step 3 实况（R28 更新：PR1 已完成，不再「在实现中」）**。范围见 §3.7，契约卡见 `06-step3-contract-cards-2026-12-27.md`（已随 #218 入库）：
   - **S3-C2 PR1（卡 3）已合入 exp**（#219 + #221，`defec11b`）。它原就无代码硬前置；`triage/accepted` 标签属立项流程标记，事后补查不能替代已合入事实，记录在案。卡 3 判据与落地实现的实测差异已在 06 卡 3 事后回填表写明，核心四点：
     1. 开放对象是 **`children` 里 `name is not None` 的团队成员**，普通子代理（`name=None`）404（卡 3 原写「对所有会话开放」过宽）；
     2. 轮末注入粒度是**每轮边界取 1 条开一轮**（I2 原写「`turn/end` 后先连落 3 条 `user/message` 再开下一个 `turn/start`」不成立；实测 3 个 `turn/start` 依次携带正文，`bodies == ["第二条", "第三条"]` 只断言人话部分按序）；
     3. 成员 POST 响应恒为 `202 {"turn_id": null, "cursor": ..., "queued": ...}`（I3 原写「`turn_id` 非空」不成立：成员轮由它自己的 `run_session_env` 协程在轮边界开，不走根会话 `_begin_turn`，所以 `turn_id` 无根句柄可填，`queued=false` 表示投递时已停在轮边界、下一 poll 间隔自取）；
     4. **丢消息边界（直接对应 D-8 对账纪律，UI 壳与测试都须知道）**：`deliver_human_message` 的 docstring（`session/host.py:515-523`）明写三条「入队了但最终未注入」路径——① 入队后成员被取消（`cancel.is_set()`，`turn_loop.py:2113` 跳过取件）；② `TEAM_BUDGET_EXCEEDED` 在取件前 `break`（`turn_loop.py:2108`）；③ `settle_turn` 失败提前返回（`turn_loop.py:2101-2102`）——这三条路径上消息随进程内 Inbox 丢弃、不重投、不回报给投递方。卡 3 原 I7（取消丢消息断言）在 #219/#221 新增测试中**未单独成测**（现有测试 `_stop` 里的 `cancel.set()` 是收尾清理，不是断言排队消息被丢弃，measured），列为卡 3 剩余测试缺口；预算与 settle 失败丢弃同属未专测缺口。
   - **S3-C1 PR2（卡 4）硬前置「卡 3 先合入」已满足**，但未开工、未加 `triage/accepted`；ADR-0081 随 PR2 起草不作开工前置。它只剩两件事：已结束成员的成员 resume 分支（Lead 在世保留归属、Lead 不在世 409 `SESSION_READ_ONLY` / `lead_unavailable`）+ `/messages` 端点对已结束成员走该 resume，外加壳 `app.ts:1143` 一处解冻。每轮短回执已由 PR1 交付，不再属于 PR2 新增量。
   - **S3-A / S3-B / S3-D**：未开工、未加 `triage/accepted`（远端无对应 change 分支或合并 PR，measured）。S3-D 设计要点见 §3.7、契约卡见 06 卡 5。

## 8. 修订记录

（任务书称「§7 修订记录」；因「收口现状与下一步」占了 §7，本节编为 §8。）

| # | 位置 | 补/改了什么 | 为什么 |
| --- | --- | --- | --- |
| R1 | §0、D-1、台账 D-1、§3.1 | 「`protocol` +1」改为「`protocol` 2」：1a 路线图 §4 阶段二已定 `protocol == 2`，1a 自身两个 change 暂冻结在 `protocol == 1`，D-1 的 `task/changed` 是协议 2 阶段的一项事件类型；「旧壳 fail-loud」改为实测事实（现壳不读 `protocol`、对 `task/changed` 静默忽略，风险是静默丢事件），并标明属既有 1a 议题 | 核实 `0306a6bd:docs/agent-team/01-roadmap.md` §4 与 `shell/src/core/reduce.ts:14-26`；避免把既有议题写成 D-1 引入的新冲突 |
| R2 | §1 缺口段、Step 4、§6 | 删除「运行中成员无 `/events` 活流」，改为后端已交付、缺的是壳侧消费 | `cli/host.py:1049-1059` 对活子会话走 `_child_events`；原引用的 648-651 行是过时注释 |
| R3 | §1 tiering 行、§7 第 2 项 | 补 P4 线路生效已随 #212 合入；未勾项按「缺判据 / 真未做 / 不属本 change」分类 | exp head 的 2.5 已勾，原稿表述滞后；分类后才知道收口要补的是测试而不是实现 |
| R4 | §1 流程态 | 「十多个」改为 18 个未归档 change | 实测目录数 |
| R5 | D-3、§3.1 | D-3 拆成内核/协议部分与壳层部分；给出协议写入与壳渲染解耦、过渡期旧壳容忍、壳改动标不阻塞三条处理建议 | 2026-12-21 决策：UI 挂起且不得作为 exp 阻塞条件；壳侧目前没有 fail-loud 机制，要做就是 UI 改动 |
| R6 | D-5 | 标出与 1a 阶段二「必须 supersede ADR-0071/0072」的出入，标「待用户裁决」 | 两份文档对 roster/inbox 是否保持进程内说法相反，propose 前须统一 |
| R6b | D-5、§3.6、台账 D-5 | D-5/D-8 与 1a 阶段二的冲突改标「待用户裁决」 | 用户要求保留在文内、不等裁决，用统一标记便于后续检索 |
| R7 | D-8 表第 ③④ 行 | 给 ③ 补行号（children 在 `host.py:1120`），④ 的 inbox 精确到 `host.py:1122`（原写 1122-1123，1123 是 Team 通道字段） | 核对 `HostState.__init__` 后逐字段对应 |
| R8 | Step 0、§3.2、§7 第 6 项 | Step 0 的合入目标与三项前置不变（按 change 拆 PR、三端 gates、独立验收新会话、用户人审合并；agent 不合并）；写明当前暂不合并 `main`，触发条件为「功能与产品壳稳定」，壳不稳定只阻塞 exp → `main` 合入、不阻塞 exp 内部推进；合入单位写为「待设计评审确定，默认按 change 拆分」；nightly/RC/stable 只作发布通道背景一句带过 | `main` 只读，agent 不合并；用户 2026-12-26 口径 |
| R9 | D-1 代价 6、§3.3 | Step 1–4 拆成约 11 个 change，给出各自的改动白名单方向 | 单 PR ≤ 400 行且 ≤ 20 文件、一个 change 一件事；原稿「至少两个 change」不够 |
| R10 | §3.4 | 新增 workbench 迁入与 Step 2 调度器的职责边界表和四件待对齐事项 | 用户 12-25 口径；两边都涉及「调度/排期」，名词与数据归属须先分开 |
| R11 | §3.5 | 新增流程约束说明与 DoR 缺失项矩阵 | 四个 Step 均无契约卡，功能类 change 须先 `triage/accepted`，验收须独立新会话 |
| R12 | 标题、§3.6 | 文档编号定为 05，落点 exp 的 `docs/agent-team/`；新增 1a 三阶段 ↔ exp Phase 1–4 ↔ 本文 Step 1–4 的映射表，路线阶段改用 Phase 表述，Step 只作执行顺序编号 | 用户 2026-12-26 确认：04 与 `04-phase4-exit-criteria.md` 撞号；路线以 exp `01-roadmap.md` 为主轴，不新增第三套编号 |
| R13 | §6 | ADR 状态按实况标注；0079、0080 标为未进 exp | exp head 上 `docs/adr/` 最大编号是 0078 |
| R14 | §7 | 新增「收口现状与下一步」 | 任务书要求；按处理顺序列出六项缺口 |
| R15 | §3 表 Step 3 行、§3.3 Step 3 行、§3.7（新增）、§4 台账、§7 第 7 项 | 写入本轮晚间确认的 Step 3 范围：S3-A 审批通道复用、S3-B 问题通道、S3-C1 已结束成员续聊 + 回执（必做）、S3-C2 运行中成员接管（只设计）；§3.3 里 Step 3 的两件拟拆改为这三支 PR；台账加 S3-A / S3-B / S3-C1 / S3-C2 四行并标状态；§7 加第 7 项 | 用户确认 Step 3 范围；其余章节的既有结论未改，S3-B 与 D-4 的关系标为待用户裁决 |
| R16 | D-4、§3.7 末段、§3.7 S3-C1 约束、台账 D-4 与 S3-B | D-4 原文保留并标「已被取代」，写明拆成两半：审批部分归 S3-A，问题部分归 S3-B（成员 `ask_lead` → Lead `ask_user` 上人），成员不再有 `ask_user` 目标形态；删去「落地形态还是替代，待用户裁决」一句；S3-C1 补一条约束：续聊成员必须单独计数，不计入根会话的 4 个名额（`host.py:76`） | 用户裁决 S3-B 取代 D-4；续聊成员若占用根会话名额会把新会话挤掉 |
| R17 | §0 | 「成员问题分流（P4-1/P4-2 子集）」改为 S3-B 的表述：成员 `ask_lead` → Lead 分流，Lead 不能决时用自己的 `ask_user` 上人 | 与 D-4 已被 S3-B 取代保持一致 |
| R18 | §1 两处行号 | `config/assembly.py` 的行号按 `360780c2` 更新（`TeamPresetCatalog` 与 `rejected` 由 353/473 改为 431/557，idle 默认值由 551 改为 635），并保留旧值 | #216 合入后该文件行号后移，原行号是 `d2ac6d34` 时测的 |
| R19 | §3.3 S3-C1 行、§3.7 S3-C1、台账 S3-C1、§7 第 7 项 | S3-C1 口径改为「续聊会话保留团队归属、绑定原 Lead」：不复用装配成根会话的 resume 路径，改为成员分支或新增成员 resume 路径；消息端点支持成员且只在 idle / finished 时接受；Lead 不在世时会话只读；不占根会话 4 个名额，另设成员数上限（对齐 8）；删除「保留成员身份是后续可选项」 | 用户修订口径：退化成独立根会话会造成任务进度不更新、回执到不了 Lead |
| R20 | §3 表 Step 3 行、§3.7 引言与 S3-C2、台账 S3-C2、§7 第 7 项 | S3-C2 形状定为「统一收件箱 + 轮边界注入，不抢占」：消息端点对所有会话开放，成员经 `children` 查找；忙时入队、轮末注入；空闲立即起轮；绝不 mid-turn 打断。与 S3-C1 合为一条内核两支 PR（`change/member-session-inbox`；已结束成员 resume + 消息端点）；去掉「只设计」标记 | 用户拍定 S3-C2 形状；mid-turn 注入要引入取消语义，与 #214 同类风险 |
| R21 | §3.7 的 S3-B、S3-C1、S3-C2，台账 S3-C2 | 写入五项裁决：`source.kind` 复用 `user`（代码现值实测为 `user`）；成员轮末单一队列、先进先出、人话不插队；Lead 不在世的拒绝码为 `SESSION_READ_ONLY`、reason `lead_unavailable`；PR2 的 ADR 编号 0081；`ask_lead` 结果词为 `ANSWERED / TIMED_OUT / INVALIDATED` | 用户裁决；其中三个结果词不在现有 `ToolOutcome` 词表里，已在文中标明是新增 |
| R22 | §3.7 的 S3-B、S3-C1 | 写入四项裁决：关闭档结果词、无效 `question_id` 的结果词 `QUESTION_NOT_FOUND`、只读拒绝的 HTTP 状态 409、S3-B 先于 1a 落地及 1a 判据的改法。另标出一处与实测不符：`UNAVAILABLE` 不在现有词表里，现有的同义词是 `QUESTION_UNAVAILABLE`，待用户确认 | 用户裁决；`UNAVAILABLE` 一项的前提与 `360780c2` 实测不符，按实测如实标注，没有替用户选定 |
| R23 | §3.7 的 S3-B | 关闭档结果词由待确认改为已定：`QUESTION_UNAVAILABLE`（复用现有词，语义同 `ask_user` 问不到人） | 用户在看到实测结果后确认 |
| R24 | D-5、§3.1、§3.6、§3.7 S3-C1、台账 D-5、§7 第 6 项 | D-5 / D-8 与 1a 阶段二的冲突由待裁决改为已定：保留「roster / inbox 进程内」，1a 阶段二整段后置；S3-C1 只做 Lead 在世时的归属绑定，Lead 不在世只读，不引入持久 roster；ADR-0081 随 PR2 起草，不作为开工前置 | 用户裁决；至此 05 / 06 冻结 |
| R25 | §0、D-1 代价第 1 条、§3.1 | 旧壳对 `task/changed` 的处理由「三选一的建议，待用户裁决」改为「已裁决，三条并用」：内核写入与壳渲染解耦；旧壳对未知类型静默忽略、不崩，但记一条计数日志；壳渲染改动标为非阻塞项，不作为 exp 的阻塞条件 | 用户裁决；这是 05 里最后一处待裁决标记 |
| R26 | §3 表 Step 3 行、§3.3、§3.7、§4 台账、§7 第 7 项；06 卡 5 与汇总 | 新增 **S3-D** 占位条目「Lead 会话的引用定向回复与追问定位」：05 在 §3.7 加小节骨架（目标、非目标、依赖、待补设计稿）并同步各处；06 加第 5 张契约卡十项骨架，验收标准留空待补 | 用户要求先占位，设计稿要点待用户给出；本轮只做结构与占位，不臆造设计细节 |
| R27 | §3 表 Step 3 行、§3.3、§3.7、§4 台账、§7 第 7 项；06 卡 5 与汇总 | S3-D 由占位填实：05 §3.7 写成正文（目标、非目标、七条设计要点、依赖、风险）；06 卡 5 补十项，给出验收标准 Q1–Q11、行数估计与分支名 `change/lead-quote-reply` | 用户给出 S3-D 设计稿要点（2026-12-27），照此写、不扩 |
| R28 | 头部基线、§1、D-8、§3 Step 3 行、§3.1–3.3、§3.5、§3.6、§3.7 S3-A/S3-C1/S3-C2、§4 台账、§6、§7、06 卡 3/卡 4/汇总；新增 07 壳设计文档 | 基线回写到 `defec11b`：#216、#218（05/06 入库）、#219（S3-C2 PR1）、#221（判据，替代 #220）合入状态；#201、#208、#215、#217、#220 关闭未合并与 #214/#210/#213/#169 仍 open 的状态更正；S3-C2 PR1「在实现中」改为已合入并写明 I2/I3/目标范围/丢消息测试缺口四处实测出入；刷新 `host.py` / `cli/host.py` 等源码行号（保留旧值）；修正 §3.3 表中断段、§3.5「四个 Step 都没有契约卡」过时句与 §6 R13「0079 未进 exp / 最大 0078」（#216 合入后 0079 已在 exp，最大编号 0079）；新增 `07-ui-shell-design-2026-12-27.md` 定当前 UI 壳设计（仍受 UI 挂起裁决约束） | 用户指出 05 §7 第 1、7 项已过时（#216/#201/#215 已收口，#219 与 #221 已进 exp，PR1 不在实现中），并要求顺带定当前 UI 壳设计；其余为同一批合入连带造成的行号、状态与卡 3 事后契约回填 |
