# subagent-live-registration DSH 对齐复核（一手）

**日期**：2026-12-20（重建稿；原落盘 2026-12-18）。**按 `cc714f1` 重核**：2026-12-21（C-09）。**复核对象**：`openspec/changes/subagent-live-registration/` 的 proposal / design / `specs/host-api/spec.md`（delta）/ `verification-contract.md`，以及同一 change 的实现（`session/delegation.py`、`session/host.py`、`tools/subagent.py`、`cli/host.py`）；另核 ADR-0071–0073 与 Phase 2 三形状。

**重建说明**：原提交 `17ab62b` 在本 sandbox 已丢失；本文件从 `edba530` 重建，内容按 1.1 归档证据同口径重新落盘，不冒充原提交。原提交的 `17ab62b` 只作为来源说明，不作为本文件的 head。

**复核边界（2026-12-21 更正）**：原稿写「DSH Agent Team 的独立一手文档不在可复核范围内」，**该判断作废**——`fcc0ad46` 上有一手 Team 文档与代码：`docs/subsystems/agent-team.zh.md`、`.agents/notes/implemented/architecture/2026-10-1{3,5,9}*-team-*.zh.md`、`.agents/notes/implemented/architecture/2026-10-20-session-team-mode.zh.md`、`.agents/notes/implemented/simplification/2026-10-29-team-task-only-projection.zh.md`、`packages/team/{agent-team,tool-agent-team}/README.zh.md`。因此本稿的 ADR-0071–0073 与三形状表按一手重判；仍然指不到赋值点的，一律明写「mini 设计选择」。


| 标记 | 一手来源（URL + commit） | 用途 |
| --- | --- | --- |
| [S] | `packages/subagent/subagent/README.zh.md` @ `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent/README.zh.md>） | `subagent/catalog`、`subagentCatalog` 投影、`listDescendants()`、成员关系 |
| [C] | `packages/subagent/tool-subagent-control/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/tool-subagent-control/README.zh.md>） | manager、成对事件、取消、所有权 |
| [T] | `packages/subagent/tool-subagent/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/tool-subagent/README.zh.md>） | 工具面、结果交付 |
| [P] | `packages/subagent/subagent-spawn-in-process/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent-spawn-in-process/README.zh.md>） | 进程内 spawn、句柄与生命周期（原稿路径 `packages/subagent/spawn-in-process/` 在该 commit 上 404，2026-12-21 更正） |
| [D] | `packages/subagent/subagent/src/descriptor.ts` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent/src/descriptor.ts>） | `subagent/descriptor` 的持久形状（v3；`mode` 为 `one-shot` / `continuable`，冷恢复只从 descriptor 重建子级组合） |
| [S2] | `docs/subsystems/subagent.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/docs/subsystems/subagent.zh.md>） | `subagent/start`「Paired with `subagent/end`」、`send_message` 的 `source.kind='agent-message'` 与运行中 Steer、`drainDescendants`、`maxActiveSubagents` |
| [A] | `docs/subsystems/agent-team.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/docs/subsystems/agent-team.zh.md>） | Team 持久类型：`TeamTaskSnapshot`（`revision` CAS / `blockedBy` / `writeScopes`）、`TeamProjection`、历史名册与邮箱只解码 |
| [N] | `.agents/notes/implemented/architecture/2026-10-15-agent-teams-as-subagents.zh.md`、`.agents/notes/implemented/architecture/2026-10-19-team-task-board-inbox.zh.md`、`.agents/notes/implemented/architecture/2026-10-20-session-team-mode.zh.md`、`.agents/notes/implemented/simplification/2026-10-29-team-task-only-projection.zh.md` @ `fcc0ad46` | 队友是子代理（无第二套名册）、任务板复用 subagent 等待、按 Session 选 Team（默认关）、投影只留任务与模式 |
| [K] | `packages/team/agent-team/README.zh.md`、`packages/team/tool-agent-team/README.zh.md` @ `fcc0ad46` | 任务板服务与四个任务工具、`maxTasks=256`、`defaultEnabled=false`、`maxMembers` 已移除 |


**结论口径**：只用 `aligned / simplified / deferred`。指不到一手赋值点的，按 `docs/process/devops-loop.md` §0.4 ⑥ 写「**mini 设计选择**」，不冒充 `aligned`；`simplified` 写代价，`deferred` 写触发条件。

## ADR 复核（0071–0073）

### ADR-0071 共享委派底座，两套策略面

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 71-1 | 派发成功即成对登记：spawn 起点一个通知、收尾一个通知 | [S]「本地创建成功后，无论结果交付给谁，都会向父 Session 追加 `subagent/catalog` 事实」；[S2] `subagent/start` 的 JSDoc 写「Paired with `subagent/end`」 | `DefaultSubagentPolicy.spawn` 在 `create_task` 之前调 `on_child_started`，`finally` 先 `drop_child` 再 `on_child_finished`；两者都 `suppress(Exception)` | aligned（成对性落在同一位置；判据 S1/S2）。原稿引 [C]「manager 发布成对事件」为转述，实际原文在 [S2] |
| 71-2 | 只共用 `AgentSession` / `SessionEnv` / `EventLog` 底座，禁止第二套 `TeamSession` / `TeamLoop` / 独立消息总线 | [N] `2026-10-15-agent-teams-as-subagents.zh.md`：「队友已经使用子代理运行时完成创建、Session 身份、目录成员关系、容量、冷恢复、结算和中断。独立 Team 成员列表重复了身份、创建恢复和释放职责」；「Team 不创建 agent」 | 只给既有 `DelegationState` 加一个回调；没有新会话类型、没有新总线 | aligned（结构同向，且 DSH 是显式决策而非默认）；「两套策略面由 `SubagentPolicy` 承载」是 **mini 设计选择**（DSH 用独立 Team 领域包 + 步骤准备时求值的条件工具） |
| 71-3 | Team 策略 opt-in、默认关、不热插拔 | [N] `2026-10-20-session-team-mode.zh.md`：根 Session 保存的选择控制整棵树、**新 Session 默认关闭**、关闭保留日志与子代理；[K] `defaultEnabled` 默认 `false`；工具在步骤准备时确定可用性 | ADR 只立结构；Team 策略留给 Phase 2 的 change，默认关 | **aligned**（原稿判 `deferred` + 无依据，2026-12-21 按一手改判）。「不热插拔」与 DSH 的「已准备好的步骤保留其工具选择」同粒度 |
| 71-4 | 普通 subagent 的同步 one-shot 契约不变；Team 只加策略面 | [S] `startActivation()`「仅在子级已接受且句柄可取消该次执行后返回」；[S2] 取消与所有权由 manager 收口 | 父轮仍 `asyncio.shield` 等待最终结果；新回调只是通知，不改结果形状、不改默认值 | aligned（普通路径逐点不变） |
| 71-5 | 不写 durable `subagent/catalog`，运行中子会话只在宿主进程内存 | [S] catalog 是父日志里的 durable 事实，重启后仍可发现；`listDescendants()` 每行带 `path` | `HostState.children` 平表，硬杀后那次子会话完全不可见（R-1） | simplified（代价：重启后不可发现；再议条件已写入 ADR-0071） |
| 71-6 | 冷恢复需要 `subagent/descriptor` 等价物 | [D] `subagent/descriptor` 是 v3 的 durable 会话事件，`mode` 分 `one-shot` / `continuable`；冷恢复**只从 descriptor 重建子级组合**，并要求确切存活的树根授权；[S] catalog 只记成员关系 | mini 两者都没有；1.1 只做进程内活登记 | deferred（触发条件：出现冷恢复 / 跨重启继续那次子会话的真实需求，另立 ADR 并协议 +1；前置已写进 ADR-0071 再议条件 ③ 与 P4-3①） |

### ADR-0072 团队消息复用 `user/message`，在步边界投递

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 72-1 | 成员与 Lead 的消息写进接收方既有 `user/message`，payload 加法 `source.kind="agent"` | [S2] `AgentMessageSource`：`{kind:'agent-message', form:'relay', senderSessionId}`，是「one model-authored message between Agents」的 durable 归属；`user/message` 是 `source` 的必经槽（`packages/session/session-format-v3-to-v4/src/message-sources.ts` 的 `assertV4MessageSources`），运行中注入另有 `agent/inbox/spliced` | ADR-0072 只立载体与语义，未实现 | **aligned**（原稿判 deferred + 无依据，改判）：同「既有消息槽 + 只加 `source`」机制；`kind` / 字段名差异属命名层 |
| 72-2 | 只在步 / 轮边界投递；运行中接收方排队到最近边界；v1 不做 mid-step steer | [S2]「运行中目标接收 Steer」且 `agent/inbox/spliced` 是 durable 事件——DSH **做** mid-turn steer | 设计选择：只在轮边界投递（`QUEUE_DEPTH=1`） | **simplified**（**mini 设计选择**，原稿判 deferred + 无依据）：代价是运行中无法改向，只能等边界或打断 |
| 72-3 | 不新增 `message/*` durable 事件，`protocol` 保持 `1` | [S2]/[A]：DSH 也没有 `message/*`；历史 `team-message` source 只解码、不再投递 | 设计选择：复用 `user/message`，零协议变更 | aligned（与 DSH 同向：消息随既有消息事件落接收方日志） |
| 72-4 | 队列只在宿主进程内，跨重启不承诺并在 UI 明示 | [S2] 消息随 `user/message` 落目标会话日志，durable；冷恢复后仍可读 | 设计选择：进程内队列，跨重启丢失 | simplified（**mini 设计选择**；代价：跨重启丢未投递消息；触发条件：出现跨重启消息需求） |
| 72-5 | 人直接向 teammate 发消息走同一载体，不另开旁路 | 一手没有「人→成员」的直接入口；`send_message` 是模型侧工具，历史 direct-inbox 已被 `.agents/notes/archived/simplification/2026-09-26-team-direct-inbox.zh.md` 决策取代 | 设计选择：同一 `user/message`，不另开旁路 | deferred（**mini 设计选择**；触发条件：Phase 4 决定是否做该入口） |

### ADR-0073 任务账本按触发条件门控，Phase 2 只用会话派生视图

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 73-1 | Phase 2 任务板 = 会话树只读派生；每个委派 / 成员会话就是一张任务卡 | [A] 任务板是**持久任务实体**的投影：`TeamTaskSnapshot`（`id` / `revision` / `status` / `ownerId` / `blockedBy` / `writeScopes`），根 Session 的 `agentTeam` 投影按 `TeamId` 重放任务记录；[K]「Lead 日志拥有任务和子级目录事实」 | 设计选择：任务卡由会话状态与结构化回执派生 | **simplified**（**mini 设计选择**，原稿写「派生面与 DSH 同向」不成立）：DSH 的投影是从任务记录派生，不是从会话树派生；代价是任务不能跨轮、不能有依赖与 CAS 归属 |
| 73-2 | 不引入任务实体、不新增 `task/*` durable 事件 | [A] DSH 的每次任务变更都追加带完整快照的 task event，`revision` 是 compare-and-set 值 | 设计选择：不新增事件、不新增实体 | deferred（**mini 设计选择**；原稿「一手没有任务实体」作废；触发条件：73-3 的四条任一成立） |
| 73-3 | 只有触发条件与进入判据同时成立，才另立 ADR 在 A / C 之间选型 | DSH 已选 A（日志内 durable 任务事件 + 快照）；其 `maxTasks` 默认 256、超出报类型化错误 | ADR 只冻结触发条件与判据，不选型 | deferred（**mini 设计选择**；触发条件：跨轮未决任务、争抢、重开 / 释放、验收独立于会话生命周期四类证据出现） |

## Phase 2 三形状复核

| # | 形状 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 2-1 | Team profile + 扁平 roster + 生命周期（默认关，Lead 建 / 停成员） | [N] `2026-10-20-session-team-mode.zh.md`：Team 是根 Session 的选择、默认关、关闭保留任务与子代理；[K] 成员由 `subagent` / `subagent_fork` 创建，名字在同一创建者的子级间唯一；容量是 `maxActiveSubagents` 每树 8、根不占名额（[S]）；**没有独立名册**，`TeamMemberSnapshot` 只供历史解码 | Team profile opt-in；roster 扁平、进程内、不跨重启；`maxMembers` 8 是同一额度 | **Profile/生命周期 aligned**；**扁平 roster simplified（mini 设计选择）**——DSH 已删独立名册，mini 保留一份只读投影，代价是重启即消失（1.1 R-1） |
| 2-2 | 成员与 Lead 的消息、等待、打断（步边界投递） | [S2] `send_message` 按名字寻址、写接收方 `user/message` + `source`；运行中目标收 Steer；[N] `2026-10-19-team-task-board-inbox.zh.md`：`wait_agent` 等收件箱，任务提交不结束等待 | 设计选择见 ADR-0072；未实现 | 载体 aligned / **投递时机 simplified（mini 设计选择）**；`wait_agent` 的语义有一手对照，mini 未实现 → deferred（C-07/C-10） |
| 2-3 | 轻任务板 = 会话树派生投影，不是可自由建 / 领 / 重开的持久账本 | [A] 持久任务 DAG + CAS + `blockedBy`/`writeScopes`；[K] 任何成员可建、可认领、可释放、可重开；[N] `2026-10-29-team-task-only-projection.zh.md`：投影只留任务与模式 | 设计选择见 ADR-0073；Phase 2 只做只读派生 | **deferred**（**mini 设计选择**）：DSH 走 A 案、mini 走 B 案；触发条件与进入判据见 ADR-0073 |


## 十项对照

| # | 项 | DSH 一手（原文 / 赋值点） | mini（本 change） | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 形状 | 成员关系是**父日志里的会话事件**：`subagent/catalog` + `subagentCatalog` 投影；「目录仅在创建时记录一次成员关系，不携带执行状态」。载荷 v0–v3 记录 `mode` 与子级名称；`listDescendants()` 每行带 `path` | 不新增事件、不新增投影：进程内 `HostState.children` 平表，条目是会话视图的**九键**，另在进程内多持一个 `parent_tool_call_id` | simplified（代价：重启后不可发现，R-1 已裁）；`parent_tool_call_id` 见下行 |
| 1b | 形状（主动加法） | [S] 的 catalog 载荷字段清单（v0–v3：`mode`、子级名称）**没有**「父会话里那次 `tool/call` 的 id」 | 进程内 `ChildEntry.parent_tool_call_id`，**1.1 不出读面**（列表 / 详情仍九键），直播面字段形状留 1.2 | deferred（**mini 设计选择**；触发条件：1.2 直播面需要把子会话挂回那次 `tool/call`）。**已兑现**：`subagent-live-entry-shape` 按该触发条件加了第十键 `parent_tool_call_id`（见下「按 exp 重核」） |
| 2 | 机制 | [S]「本地创建成功后，无论结果交付给谁，都会向父 Session 追加 `subagent/catalog` 事实」；「直接列表读取一个父级投影」；[C] `startActivation()`「仅在子级已接受且句柄可取消该次执行后返回」；manager「发布成对事件」 | `DefaultSubagentPolicy.spawn`：建子日志 → `on_child_started`（`create_task` **之前**）→ 起跑；`finally` 先摘活条目再 `on_child_finished`；读面合并「活根 → 活子 → 磁盘索引」 | aligned（「派发成功即登记」落在 DSH「创建成功即写事实」的同一位置；成对回调对成对事件） |
| 3 | 语义 | 目录「不携带执行状态」；容量耗尽以 `ACTIVATION_LIMIT_REACHED` 拒绝，不排队 | 条目 `status` 恒 `running`；`turns` **在 1.1 当时**恒 `0`，按 `cc714f1` 重核已由 1.2 的 `ChildEntry.live_turns()` 现算（见下「按 cc714f1 重核」） | simplified（代价：读面只区分「在跑 / 已收尾」；进度口径由 1.2 接手） |
| 4 | 不变量 | 「查询不会激活 Session」；`listDescendants()`「报告不可读分支而不激活 Agent」 | 查询只读 `EventLog.last_seq`，不写日志、不激活子会话；A（日志唯一真源）与 F（全程可观测）不动 | aligned（判据：两次 `GET` 前后子日志字节相等） |
| 5 | 面 | catalog 是宿主 / UI 面的事实，不进模型历史 | 活登记只出现在 HTTP 读面；父会话 SSE 帧序列与子 `session/start`、模型上下文一字不变 | aligned（判据 S6 逐帧一致 + `capabilities` 五键） |
| 6 | 失败与降级（退出） | [S]「宿主必须在释放根句柄前等待 `drainDescendants([root])`，以停止所有成员并等待正在启动的工作」 | 无等价物；父轮取消靠 `asyncio.shield` + `child_cancel` 传播，进程级强杀不在判据内 | deferred（触发条件：宿主需要「退出即收干净全部成员」或 Phase 2 出常驻成员；风险 R-2 已写进 proposal §实施说明） |
| 6b | 失败与降级（重启） | catalog 是父日志里的 durable 事实 → 重启后仍可发现已创建子级 | 只登记在进程内存；硬杀后那次子会话「完全不可见」（列表与详情都没有） | simplified（代价即 R-1，ADR-0071「已知代价」已裁并写再议条件） |
| 7 | 组合与扩展 | [S]/[C] 一个服务 + 具名提供方（spawn / fork / ACP / SDK / Codex / Claude Code），共享受理、取消、所有权与发现 | 只有 `DefaultSubagentPolicy`（preset 已在 M14 落），无提供方维度 | deferred（触发条件：需要外部后端时另立 change；本 change 不新增提供方） |
| 8 | 资源与约束 | `maxActiveSubagents` 每树默认 `8`、根不占名额；新建与冷恢复「在让出执行前预留」、释放后归还；「正在停止的 activation 仍计入容量」；「名额仅存在于当前进程」 | 每父 `MAX_ACTIVE_SUBAGENTS = 8`、深度 `MAX_DEPTH = 1`；根配额 `MAX_SESSIONS = 4` 只数 `state.sessions`，活子会话不入该表 | aligned（判据 S4：4 根各带活子 → 列表 8 条、第 5 个 `POST /sessions` 仍 429） |
| 9 | 信任与授权 | 消息与中断按 Session id 授权，「父级或 global 授权不意味着子级访问权」 | 本 change 不新增路径、方法或授权面；读面沿用 Bearer + Host / Origin / `Sec-Fetch-Site` 栅栏；子会话仍无 `cancel` / `DELETE` | aligned（零新增授权面；旧壳点开 `running` 子会话仍是 404，R-4） |
| 10 | 回放与确定性 | catalog 进父日志，回放可取；activation 的在线状态只在当前进程 | 运行中子会话不进任何日志，回放看不到；收尾后由既有 `register_child_session` 写索引（基线语义） | simplified（与 R-1 同一代价，不重复记账） |

## 六项契约复核（§0.4）

| 项 | 结论 | 依据 |
| --- | --- | --- |
| ① 可追溯 | PASS | 三条 ADDED + 一条 MODIFIED 每条都有可观察行为；行为到判据的映射在 `verification-contract.md` 的表格里，判据落在 seam ⑥/⑦ 的测试函数 |
| ② 可证伪 | PASS | 每条判据都能被写坏：回调挪到 `create_task` 之后、只摘不登记、只登记不摘、塞进 `state.sessions`、不去重、`last_seq` 缓存、`view()` 多吐键（design §5 七个种子） |
| ③ 坏法覆盖 | PASS | 7 个「做完但不对」的样子，覆盖时序、成对性、配额、去重、活性、字段面 |
| ④ 范围 | PASS | 「明确不做」与「不验什么」都列了：直播、`cancel`/`DELETE`、重启重建成员关系、总配额、壳渲染 |
| ⑤ 可读 | PASS | 三条 Requirement 的目标句是「派发成功即可查 / 不占根配额 / 收尾清理」，非实现者可直接读 |
| ⑥ 对齐 | PASS（11 处标「mini 设计选择」，计数见收口 review §1） | 十项每条都有结论；`parent_tool_call_id`、`SubagentPolicy` 两策略面、扁平 roster、轮边界投递、进程内队列、会话派生任务板等 11 处明写「mini 设计选择」，未当成 aligned；Team 侧已有 [A]/[N]/[K] 一手，原「不可复核」的 6 行改判 |

## 复核发现并已修掉的矛盾（GAPS → 已修）

1. **ADDED 与 MODIFIED 自相矛盾**：ADDED 要求条目「额外带 `parent_tool_call_id`」，MODIFIED 的条目清单是九键、不含该字段。→ 降级为「只在进程内持有，1.1 的读面不加字段」，并补判据 S7 / 任务 2.4（`tests/test_cli_subagent.py::test_a_running_child_view_stays_nine_keys`；把 `view()` 改回多吐一个键即变红）。
2. **design 与实现签名不一致**：design §2.1 写两参 `(env, tool_call_id)`、§2.2 的 `register_child_started` 缺第三参，实现与 tasks 1.1 是三参。→ 统一为 `(env, parent_tool_call_id, task)`，并写明第三参的必要性：登记发生在子日志写出 `session/start` 之前，标题只能由委派任务正文派生。
3. **运行中 `turns` 未写死**：1.1 当时实现恒 `0`，规格没写。→ delta spec / design / verification-contract 三处都写死「`turns` 恒 `0`，1.1 不承诺进度，1.2 再定」；1.2 已按该条款接手（`62aa933` 改现算，见「按 `cc714f1` 重核」）。
4. **design 内部合并顺序矛盾**：§2.2 与 §7 F3 的顺序写法互相打架，且与实现不符。→ 按实现写成 `sessions → children → index`（详情逐层查；列表 dict 覆盖、`children` 最后写，因此最高优先），并保留「刚收尾不显示旧 `ended`」的理由。

## 未消除的缺口（不进「已对齐」）

- **主规格未 sync**：`openspec/specs/host-api/spec.md` 仍是基线（「在收尾时出现」），delta 只在 change 目录；`sync delta` 与 `validate --all --strict` 待归档时在 1.1 自己的分支上执行（tasks 4.5），不手改主规格假绿。
- **真实端点**：**2026-12-21 已补跑并 PASS**（`docs/verification/subagent-live-registration-real-endpoint.md`：脚本退出码 0 + R1–R3 十五项判据全 PASS）。本文件不重复记账。
- **UAT 记录在仓库里仍是未填骨架**：`docs/verification/subagent-live-registration-uat.md` 只有场次表；实际判决在独立证据分支 `evidence/subagent-live-registration-uat`（`a9545876` / `afe73fc8`，4 场 mock 全 PASS、总判决 BLOCKED），未合入产品分支。归档时必须在 PR 里给出该分支链接或把观察表填回，不得把骨架当已跑。
- **变异与 Learning Gate**：变异一轮已落盘（`docs/verification/subagent-live-registration-mutation.md`，7 个种子，M4/M5 补判据后杀死）；Learning Gate 已记，但归档前仍需按流程复核。
- **R-1 / R-2 / R-4** 是已裁或已记账的代价，不作为缺陷验，也不写成通过判据。
- **独立性**：本复核是重建稿，仍由实现者同一上下文执行，不满足「复核者与撰写者不共享上下文」。独立契约复核与独立判决仍由测试工程师在新会话补做（PR 内留结论）。

## 按 `cc714f1` 重核（2026-12-21）

1. **`turns` 已不是常量 `0`**：1.2 的 `62aa933`（`change/subagent-live-visibility`）把 `ChildEntry.turns` 改成 `live_turns()`——数子日志里的 `turn/start`，与收尾登记同一算法（`src/mini_harness/session/host.py:276-282`）。真实端点实测：运行中条目 `turns=1`，与该子日志的 1 条 `turn/start` 相等。**1.1 冻结的九键形状与「不含 `parent_tool_call_id`」不变**；原稿「`turns` 恒 `0`」只对 1.1 当时的实现成立，不改原结论。
2. **行号漂移**（结论不变）：`children` 在 `host.py:806`（原稿 `:760`）；`ChildEntry.started_at()` 在 `:288-294`（原稿 `:324`）；`register_child_started` 的 `datetime.now(UTC)` 在 `:332`（原稿 `:300`）；两处 `M12 design D7` docstring 在 `:319` / `:357`。
3. **一手可达性变了**：`fcc0ad46` 上 Team 的子系统文档、Agent Note 与两个 Team 包 README 都可读，原稿「Team 独立一手文档不在可复核范围」作废；据此改判 6 行：71-3 → `aligned`，72-1 / 72-3 → `aligned`，72-2 → `simplified`，73-1 → `simplified`（原「派生面同向」不成立），2-1 / 2-2 / 2-3 按一手重写。
4. **一手链接修正**：`[P]` 的路径改为 `packages/subagent/subagent-spawn-in-process/README.zh.md`（原 `packages/subagent/spawn-in-process/README.zh.md` 在 `fcc0ad46` 上 404）。
5. **未改**：1.1 的三条 Requirement、九键读面、成对回调与配额判据均不受影响；本重核只改「依据与结论词」，不改行为结论。

## 按 `exp/agent-team-0.1.5@6ad2b75` 重核（2026-12-21）

本 change 的交付树是 exp，而上面那轮重核是对 `cc714f1` 做的；在 exp 上另有三处**加法**，都不推翻 1.1 的结论：

1. **条目变十键**：`subagent-live-entry-shape` 按 1b 的触发条件把 `parent_tool_call_id` 加进 `GET /sessions` 与 `GET /sessions/{id}`（十键，根会话该键为 `null`）。真实端点实测：运行中与收尾后的子条目都带该键。1.1 的「九键」是那一版的判据，**不是当前读面的形状**；本 change 不把十键写成 1.1 的结论。
2. **行号整体下移**（结论不变）：`live_turns()` 在 `host.py:306`、`started_at()` 在 `:315`、两处 `M12 design D7` docstring 在 `:507` / `:562`、`_scan_session_index` 在 `:237`、活登记表 `state.children` 在 `:382` 起。
3. **真实端点已在 exp 树上重跑**：15/15 PASS，父/子 id、条目字段、父 SSE 零子帧均记录在 `docs/verification/subagent-live-registration-real-endpoint.md`。

## 判决

对齐复核 **PASS**：十项都有结论，`aligned` 没有冒认（71-3、72-1、72-3 的改判都带一手 URL + commit）；五处无一手赋值点的形状明写「mini 设计选择」并给 `deferred` 触发条件。**1.1 仍不达归档条件**：主规格未 sync（4.5）、UAT 观察表未回填、独立验收未做人审；真实端点这一项已于 2026-12-21 补齐。
