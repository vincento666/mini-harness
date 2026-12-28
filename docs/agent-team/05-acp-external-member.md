# ACP 外部成员支撑轨：定稿路线（M0–M3）

**状态**：定稿 roadmap v1.0 · 2026-12-24 · **待 L3 裁决**（§6 的 A1–A13 与 §8 的开放问题均未拍板；拍板前除 M0 外不得 propose 任何 ACP change，M0 里的 ADR 在裁决前保持 `proposed`）· docs-only，不改仓库行为。
**基线**：`exp/agent-team-0.1.5@3da2602f`。§1 的核对以该提交的 `src/` 为准，行号即该提交的行号。
**出处**：立项输入文档《通过 ACP 接入外部 harness agent 作为团队一等成员——最小 MVP 路线图》v2（2026-12-24）。本文是它按代码实况校正后的定稿，**不替代 ADR**；输入文档里与代码不符的陈述以 §1 为准。
**与本目录其它文档的关系**：同 [04](04-phase4-exit-criteria.md) 的做法——只新增本文件，不改 [01](01-roadmap.md)–[03](03-decisions-and-risks.md) 的既有判据与阶段顺序；入口与 change 排序登记在 [README](README.md) 的 change 表与 01 §3。

## 0. 结论

- **MVP 一句话**：Lead 用 `team_spawn(name, task, preset)` 指定一个 ACP preset，起一个由外部 ACP 进程承载的**只读**成员；它在 roster 里有一行，能被 `send_message` / `wait_agent` / `interrupt_agent` / `team_stop` 寻址，结束后 Lead 收到与本地成员同通道的完成通知。单实例、不跨重启。
- **定位**：**独立支撑轨**。它消费 Phase 1 与 C-06 / C-07 / C-10 已落地的内核件（活登记、三态推导、消息通道、`team_spawn`），**不依赖 C-11（壳）与 Phase 3，也不阻塞它们**；排在 main 核心之后、durable 角色实体之前（合流点见 §2）。
- **四条硬约束**（贯穿 M0–M3，任一条触发即停下问人）：
  1. **exp 只做底层支撑能力；UI 侧一律挂起，不得作为 exp 的阻塞条件**。因此 M2b（壳）单列并**冻结**，M2a 与 M3 的验收判据不引用壳、不引用 `GET /sessions/{id}/team`（该端点尚未实现，见 §1 第 15 行）。
  2. **protocol 1 加法为默认**。发现需要新 durable 事件或改字段语义 → 即停，走 ADR + protocol 2（即停清单见 §4）。
  3. **权限默认拒绝，Lead 模型永不代答**，与 D2 / ADR-0077 同向。
  4. 新增运行时依赖、网络暴露、密钥处理 → 停下问人。

## 1. 代码核对：输入文档 §2.1 的转述 vs `3da2602f` 实况

| # | 输入文档的陈述 | 代码实况（`src/mini_harness/` 下） | 对路线的影响 |
| --- | --- | --- | --- |
| 1 | 8 成员上限 | **属实**。`MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS = 8`（[delegation.py:18-21](../../src/mini_harness/session/delegation.py#L18-L21)），部署改不了；与普通 `subagent` **共用同一份额度** `delegation.active`（[subagent.py:271](../../src/mini_harness/tools/subagent.py#L271)） | A7 的「共用名额」在代码里已是唯一口径；外部成员必须同样 `active += 1`，否则第 9 个挡不住 |
| 2 | roster 不重建 | **属实但需补一句**：唯一真相是进程内活登记表 `HostState.children`（[host.py:383-401](../../src/mini_harness/session/host.py#L383-L401)），只投影、不另存；**只列活着的成员**，`ended` 即摘条目。重名只在活登记表内查（[host.py:523-526](../../src/mini_harness/session/host.py#L523-L526)），所以 `ended` 后名字可复用、跨根互不影响 | 外部成员必须走同一个 `register_child_started`，不另建 roster |
| 3 | （输入文档未提） | **成员名字不落盘**：`team_member_name` 只在设置与活条目里（[settings.py:162](../../src/mini_harness/loop/settings.py#L162)、[host.py:295-299](../../src/mini_harness/session/host.py#L295-L299)），`session/start.payload` 里没有它 | 给代理会话的 payload 加 `backend` 等字段，是**第一次把成员身份写进日志**；M0 须裁定加哪几个键，不顺带给本地成员补名字（只改必须改的） |
| 4 | 三态由日志推导 | **属实**。`derive_member_status`：子日志末条是 `turn/end` → `idle`，其它 → `running`（[host.py:349-366](../../src/mini_harness/session/host.py#L349-L366)）；`ended` 来自索引 | 代理会话每个 prompt 必须成对写 `turn/start` / `turn/end`，否则 `idle` 不可达、`wait_agent` 不返回（它轮询同一谓词） |
| 5 | 子会话快照 status 写死 running（已知缺陷） | **属实**：子会话直播 `?snapshot=1` 的帧写死 `SESSION_RUNNING`（[cli/host.py:1235](../../src/mini_harness/cli/host.py#L1235)）；而 `ChildEntry.view()` 用的是派生值 | 该帧只有壳在消费 → 修复归入 **M2b**，不进 M2a |
| 6 | `team_spawn` 只认 preset 白名单 | **部分不符**。签名是 `team_spawn(name, task, preset?)`，`name` 与 `task` 必填、`preset` 可选（[team_messaging.py:186-203](../../src/mini_harness/tools/team_messaging.py#L186-L203)）；成员的 preset 源是 `[team.presets.*]`，未知 preset → `TOOL_ARGS_INVALID`（[subagent.py:279-291](../../src/mini_harness/tools/subagent.py#L279-L291)），重名 → `TEAM_NAME_TAKEN` | ACP preset 必须是 `[team.presets.*]` 里的一行，`team_spawn` 不新增参数；不能照输入文档写成 `team_spawn(preset)` |
| 7 | 没有 `TeamPresetCatalog` | **不符**：`TeamPresetCatalog` 存在（[assembly.py:353-483](../../src/mini_harness/config/assembly.py#L353-L483)），按配置文件字节哈希懒重载，失败保留旧表 | ACP preset 的字段校验要进同一套校验器；命令行、环境变量白名单这类字段**改了就要换 revision** |
| 8 | 回执八键 | **键属实，承载点不符**。八键（`receipt` / `child_session_id` / `status` / `stop_reason` / `turns` / `steps` / `duration_ms` / `failure_code`）只出现在普通 `subagent` 的 `tool/result.meta.subagent`（[subagent.py:574-590](../../src/mini_harness/tools/subagent.py#L574-L590)）。`team_spawn` 只回 `{member: {session_id}}`；成员给 Lead 的是**文本**完成通知 `成员 X 收尾：status=…；stop_reason=…；…`（[host.py:639-658](../../src/mini_harness/session/host.py#L639-L658)），且只在成员**结束**时发 | 「回执折成八键」在 Team 路径上没有承载点：M1（`subagent` 层）可以直接用八键，M2a 要么沿用文本通知、要么新增结构化字段——后者是 M0 的核对项（§5） |
| 9 | 28 事件、39 工具词、protocol 1 | **属实**。28 个具体事件类型 + 6 个 `error/*`（[vocabulary.py:6-51](../../src/mini_harness/events/vocabulary.py#L6-L51)）；`ToolOutcome` 39 个；`PROTOCOL_VERSION = 1`（[cli/host.py:91](../../src/mini_harness/cli/host.py#L91)） | 无 |
| 10 | `MAX_STREAMS = 8`，超限 429 | **属实**：宿主全局（[cli/host.py:95](../../src/mini_harness/cli/host.py#L95)） | M2a 不新开流；流式转发随 M2b 冻结 |
| 11 | （输入文档列了五个 Team 工具） | 实际是**六个**：另有 `team_stop(name)`——让成员进入 `ended` 的直接手段（[team_messaging.py:296-369](../../src/mini_harness/tools/team_messaging.py#L296-L369)） | 外部成员的回收路径必须接上 `team_stop`，验收判据要覆盖它 |
| 12 | `send_message` 在途时拒绝（`AGENT_BUSY`） | **不符**：本地语义是**排队**，每接收方至多 64 条，满了回 `TEAM_QUEUE_FULL`（[host.py:469-498](../../src/mini_harness/session/host.py#L469-L498)）；词表里没有 `AGENT_BUSY` | A10 与现状相反 → 列入 §8 需裁决；建议对齐本地语义，见 §6 |
| 13 | `cancel` 后成员保持 `idle` 可复用（A12） | **与本地语义相反**：`interrupt_agent` 只置取消位，成员随后按取消路径**收尾成 `ended`**（`error/abort` → `session/end`，条目摘除、收件箱丢弃），判据见 [test_team_messaging.py:722-749](../../tests/test_team_messaging.py#L722-L749) | A12 → 列入 §8 需裁决；建议对齐本地语义，见 §6 |
| 14 | 无定时回收器 | **已过时**：`[team] idle_timeout_seconds` 存在，默认 `0` = 关闭（[assembly.py:543-555](../../src/mini_harness/config/assembly.py#L543-L555)、[turn_loop.py:2027-2047](../../src/mini_harness/loop/turn_loop.py#L2027-L2047)）；写作用域租约也已实现（[delegation.py:52-113](../../src/mini_harness/session/delegation.py#L52-L113)，ADR-0076） | 外部成员沿用同一开关与同一张租约表；R10「当前无文件锁」改述为「已有进程内租约、无 worktree」 |
| 15 | 已有 `GET /sessions/{id}/team` 规格 | **未实现**：`src/` 与 `shell/` 里都没有这条路由；它只写在 C-11 `shell-agent-team-mvp` 的 proposal 里，该 change 任务 0/21 | 该端点属 UI 侧 → M2a 的验收改用 `list_agents` 的 `meta.agents` 与 `GET /sessions` 条目 |
| 16 | 预算每会话一份 | **属实**：`[team.budget]` 的 `max_tokens` / `max_wall_seconds` / `max_steps`（[assembly.py:514-540](../../src/mini_harness/config/assembly.py#L514-L540)），熔断词 `TEAM_BUDGET_EXCEEDED` 进 `stop_reason`（D11） | 外部进程不产生 token 读数；墙钟 / 次数上限另设，见 A5 |
| 17 | （输入文档未提） | 子会话**没有** `SessionStream`，不发 delta / chunk（[cli/host.py:1205-1206](../../src/mini_harness/cli/host.py#L1205-L1206)） | 「`session/update` 转 ephemeral 帧」没有现成通道，是宿主流的加法；UI 冻结期间**不做**，归 M2b |
| 18 | 仓库无 ACP 实现 | **属实**：ACP 只出现在调研文档里 | 无 |

## 2. 定位、依赖与唯一合流点

```text
Phase 1（活登记 / 取消通道 / 八键回执）──┐
C-06 成员条目 · C-07 消息 · C-10 team_spawn ─┴─> M0 定锚 ─> M1 AcpDriver 闭环 ─> M2a 内核与工具面 ─┬─> M3 硬化（按需）
                                                                                      └─> M2b 壳（冻结，UI 解冻后）
```

- **依赖**：只依赖内核侧（Phase 1、C-06、C-07、C-10；C-10 在基线上 22/22 已完成）。**C-11 与 Phase 3 不是前置**，本轨也不阻塞它们。
- **唯一合流点**：durable 角色实体落地时（输入文档称「档 2」，事件形如 `role/created`），给角色事件加 `backend` 字段，外部成员才能按角色派单、跨重启续跑；那一步天然是 protocol 2 + 独立 ADR。在此之前本轨不碰角色、任务账本与跨重启恢复。
- **术语待确认**：仓库里没有叫「档 2」的载体；与 durable 角色最接近的既有条目是 Phase 3 条件项 `team-task-ledger`（D5）与 P4-3 `teammate-cold-resume`。「档 2」指哪一个需用户确认（§8 第 8 条）。

## 3. 里程碑、change 粒度、DoR 与验收判据

每个 change 都按仓库流程走完四道门禁、真实端点、独立 UAT、变异一轮、Learning Gate；单个 change 不超过 400 改动行、20 个文件，所以下面按「一件事一个 change」拆分。**所有 change 名都是拟定名。**

| 段 | change（拟定名） | 前置 | 交付 | 可执行验收判据 |
| --- | --- | --- | --- | --- |
| **M0 定锚** | `acp-external-member-anchor`（docs + ADR，不写代码） | 用户确认 §1 的核对结论 | ADR 草案（§5 的 9 条）+ 事件映射核对表；7 个开放问题有裁决 | ADR 合入；核对表每一行都有「现有事件可表达 / 需新事件」的结论；后者不为零则本轨停在 M0 |
| **M1 AcpDriver 闭环** | `acp-transport-stdio` | M0 | `AcpTransport` 协议 + `StdioTransport`（spawn、进程组收尸、stderr 单独收集）+ 假 ACP 服务端 fixture | 假对端能收发单行 JSON 帧；关闭后进程组内无存活进程；stderr 不混入 stdout |
| | `acp-client` | `acp-transport-stdio` | 协议状态机：`initialize` / `session/new` / `session/prompt` / `session/update` / `session/cancel` / `request_permission` | 六类 fixture 场景（正常、权限请求、取消、超时、崩溃、假死）各有显式结果词；`clientCapabilities` 不含 fs / terminal |
| | `acp-subagent-one-shot` | `acp-client` | 配置里声明 ACP preset；普通 `subagent` 按 preset 的 backend 分派；回执映射 | ① 只读问题返回八键回执，`receipt = 1`；② 未知 preset / 非 stdio transport 在装配期被拒；③ 权限请求被拒并出现在回执里；④ 四道门禁全绿、`protocol = 1`、Team 代码零改动；⑤ 一个真实 adapter 的手工 smoke 记录（不进 CI） |
| **M2a 内核与工具面** | `acp-member-backend-spi` | M1 全部验收 | `MemberBackend` 五方法；`LocalDriver` 薄封装现有逻辑 | 关掉 ACP 配置时，既有 Team 与 subagent 测试逐条不变；本地成员行为零回归（以基线测试为准） |
| | `acp-member-team-tools` | `acp-member-backend-spi` | `team_spawn` 按 preset 的 backend 分派；代理会话写路径；`send_message` / `wait_agent` / `interrupt_agent` / `team_stop` 按成员行路由；上限与收尸 | 见下方「M2a 验收」 |
| **M2b 壳**（**冻结**，UI 解冻后） | `shell-acp-member-surface` | UI 闸门解冻 + C-11 合入 + M2a 验收 | 成员卡片 backend 徽标；代理会话在列表里只读并标「外部」；修 `cli/host.py:1235` 的写死状态；`session/update` 的 ephemeral 转发 | 壳门禁全绿；未启用时界面与基线一致。**不是 M2a、M3 的前置** |
| **M3 硬化**（按需立项） | 远程 transport、孤儿清理、写类成员、合流 | 各自独立 ADR | SSH 透传 → WebSocket / HTTP；`ACP_DISCONNECTED` 恢复；合流点 | 立项时再定 |

**各段 DoR（缺项不派发）**

- **M0**：用户确认 §1 的 18 行核对结论。
- **M1**：M0 的 ADR 已 `accepted`；核对表没有「需新事件」；A3 / A8 / A11 / A13 与 §8 第 5 条（首个 adapter）已裁。
- **M2a**：M1 五条判据全过；A5 / A7 / A10 / A12 已裁；基线含 C-10（已满足）。**不要求 C-11。**
- **M2b**：UI 闸门解冻；C-11 已合入；M2a 已验收。
- **M3**：每项各自有 ADR 与真实使用证据。

**M2a 验收**（全部不依赖壳）

1. `team_spawn(name, task, preset=<ACP preset>)` 返回 `OK` 且 `meta.member.session_id` 非空；`list_agents` 的 `meta.agents` 里该行 `preset` 等于该 ACP preset，状态为 `running`。
2. 外部进程答完一轮后该行状态为 `idle`；`send_message` 投递后状态回到 `running`；在途时再投的行为与 A10 的裁决一致，并有一条判据钉住。
3. `wait_agent` 在该成员本轮收尾后返回 `OK`；超时返回 `TOOL_TIMEOUT`。
4. `team_stop` 与 `interrupt_agent` 之后该行从 `list_agents` 消失、`GET /sessions` 里对应会话为 `ended`，且 fixture 进程组内无存活进程；Lead 收到完成通知，其中带有可分辨的失败或取消词。
5. 外部进程崩溃或超时：成员进入 `ended`，通知里带显式结果词，调用方不挂起。
6. 本地成员与外部成员合计第 9 个被拒为 `ACTIVATION_LIMIT_REACHED`；`list_agents.max_members` 仍为 8。
7. 权限请求全部被拒并留痕（留痕载体按 M0 核对表）。
8. 宿主退出后无孤儿进程。
9. 重启后 `list_agents` 为空，历史代理会话在 `GET /sessions` 里为 `ended`，不拉起外部进程。
10. 事件类型集合仍为 28 个 + `error/*`，`protocol = 1`，既有测试全绿。

## 4. protocol 1 的即停清单

出现下列任一情况，当前 change 停在 propose 之前，先立 ADR 并评估 protocol 2：

- 核对表里任一行结论为「现有事件无法表达」。
- 需要新增 durable 事件类型，或给 `error/*` 之外新增事件名。
- 需要改既有字段的语义（只加键不算）。
- 需要让宿主流出现新的帧类型（ephemeral 也算，归 M2b 一并评估）。
- 需要让外部成员的状态绕过日志、由驱动直接写入读面。

## 5. M0 产出：ADR 清单与事件映射核对表

**ADR 清单**（按 `domain-modeling` 技能的 `ADR-FORMAT`；一份还是多份在 M0 定，编号落笔时扫描 `docs/adr/` 最大号 +1）

1. **真相边界**：不镜像外部 transcript；日志只记「谁在什么时候被派了什么、回了什么、何时结束」。
2. **协议**：MVP 压在 protocol 1 加法内；以下核对表附在 ADR 里。
3. **权限与只读**：默认拒绝一切权限请求；按 adapter 用只读 / plan 启动参数；Lead 模型永不代答；不声明 client fs / terminal 能力。
4. **身份**：一个外部成员 = 一条代理会话 = roster 一行；名字同根唯一，沿用 `TEAM_NAME_TAKEN`。
5. **上限**：单 prompt 墙钟超时、单成员 prompt 次数上限、并发外部进程上限；不承诺 token 精确。
6. **传输 seam**：`AcpClient` 只依赖 `AcpTransport`；MVP 只允许 `transport = "stdio"`；远程化的前提（工作目录在远端、生命周期、认证、断线）写进「未来兼容性」，不立项。
7. **配置**：ACP preset 显式声明在配置里（preset 名、`backend`、命令、参数、`cwd`、透传的环境变量**名**、只读启动参数、超时、次数上限）；`team_spawn` 只接受 preset 名，不接受命令拼接。
8. **协议版本**：MVP 只支持 ACP v1 最小子集；协商不符 → `ACP_PROTOCOL_ERROR`；登录态缺失 → `ACP_AUTH_REQUIRED`，不做交互登录。
9. **隔离与失败**：未知消息忽略并记日志；stderr 不进日志真相源。

**事件映射核对表**（「初判」只是建议，结论由 M0 裁定）

| 代理会话要表达的事实 | 现有承载 | 初判 |
| --- | --- | --- |
| 成员启动 | `session/start`，payload 可加键 | 可表达；加 `backend` / `agent_id` / `external_session_id` / `preset`（加哪几个键待裁，见 §1 第 3 行） |
| 收到一条派发 | `user/message`，`source.kind = "agent"` | 可表达，沿用 C-07 |
| 一轮开始 / 结束 | `turn/start` / `turn/end` | 可表达，且**必须写**（三态推导依赖末条） |
| 外部 agent 的最终答复 | 成员日志里没有对应的既有事件；`model/response` 是 provider 响应的真相，代写会与 `model/request` 失配 | **最大风险点**；候选是把答复只经 `user/message(agent)` 投给 Lead，成员日志不存答复正文。需裁 |
| 完成通知 / 回执 | 文本通知 `成员 X 收尾：status=…；stop_reason=…` | 可表达；是否加结构化字段待裁 |
| 成员结束 | `session/end`，带 `stop_reason` | 可表达 |
| 外部失败词（超时 / 断连 / 协议错） | `stop_reason` 词表；先例是 D11 的 `TEAM_BUDGET_EXCEEDED`（加词、不加事件，已获 L3 裁定） | 初判可沿用该先例；是否算 protocol 1 加法需裁 |
| 崩溃类内部故障 | `error/*` 命名空间是开放的 | 初判可表达；是否需要声明新的具体错误类型需裁 |
| 权限被拒的留痕 | 没有独立事件；`approval/request` + `approval/response` 是宿主审批门的成对事件 | 需裁：写进通知 / `session/end` payload，还是另寻载体 |
| 流式输出 | 子会话没有 `SessionStream` | 新增 ephemeral 帧 → 归 M2b；M2a 不做 |

## 6. 决策锚点 A1–A13（全部**需用户裁决**；「建议默认」只是建议）

| # | 锚点 | 建议默认 | 核对后的说明 |
| --- | --- | --- | --- |
| A1 | 外部 transcript 不镜像，只存生命周期、派发与回复内容、回执 | 采用 | — |
| A2 | MVP 压在 protocol 1 | 是 | 以 §5 核对表为准 |
| A3 | 权限：默认拒绝 + 只读 / plan 启动 + 不声明 fs / terminal | 采用 | 与 D2 同向 |
| A4 | 写能力：MVP 只读 | 采用 | 进程内写作用域租约已存在（§1 第 14 行），放写前另议 |
| A5 | 预算：墙钟 + 次数 + 并发进程数，不做 token 精确 | 采用 | 建议 2 个并发进程、上限写成模块常量而非新配置项（不加没被要求的可配置性） |
| A6 | 外部会话引用只存在 `session/start.payload`，重启即失 | 采用 | — |
| A7 | 外部成员占 8 成员名额，另设并发进程上限 | 采用 | 代码里名额不可配置，且与 `subagent` 共用 |
| A8 | ACP 版本：v1 最小子集，协商不符即 `ACP_PROTOCOL_ERROR` | 采用 | — |
| A9 | 同一 checkout、只读；`cwd` 默认工作区根，可配置但不越界 | 采用 | 远程形态下该前提不成立，写进 ADR |
| A10 | `send_message` 在途时拒绝（`AGENT_BUSY`）而非排队 | **建议改为排队** | 本地成员是排队（64 条，满则 `TEAM_QUEUE_FULL`）；对齐可不新造结果词，Lead 的行为也与本地成员一致。保持拒绝则两种成员语义不同，需在工具说明里写明 |
| A11 | 认证：`ACP_AUTH_REQUIRED` 显式失败，不做交互登录 | 采用 | — |
| A12 | 崩溃 = `ended`；cancel 后保持 `idle` | **建议改为 cancel 也进入 `ended`** | 本地成员被 `interrupt_agent` 后即 `ended`（§1 第 13 行）；对齐则驱动只需实现一条收尾路径。「保持 idle 可复用」可留到 M3，前提是真实 adapter 实测支持（§8 第 7 条） |
| A13 | 远程传输：MVP 只留接口，只允许 stdio | 采用 | 远程立项时另立 ADR |

## 7. 风险登记（在输入文档 R1–R12 基础上按核对结果修订）

| # | 风险 | 本轨做法 |
| --- | --- | --- |
| R1 | 外部进程失控或留孤儿 | 进程组收尸 + 超时强杀 + stdin EOF 退出约定；宿主被 SIGKILL 的场景归 M3 |
| R2 | 权限逃逸 | 默认拒绝 + 只读启动参数；不声明 fs / terminal；preset 白名单，禁止命令拼接 |
| R3 | 协议漂移、adapter 能力不一致 | `initialize` 协商结果记日志；锁定被测版本；adapter 矩阵在 M1 的真实 smoke 里产出 |
| R4 | 把墙钟上限误当成本可控 | 文档写明「不精确」；usage 只作参考 |
| R5 | 日志膨胀或第二真相源 | `session/update` 不落 durable；stderr 单独存放 |
| R6 | 壳上被误解为可回放 / 可续聊 | M2b 解冻后在壳上标注；M2a 阶段只在 `list_agents` 与通知文本里体现 |
| R7 | 事件映射对不上 | M0 先核对；对不上即停（§4） |
| R8 | 在途并发 | 同一成员同一时刻只允许一个在途 prompt；在途时的投递行为按 A10 裁决 |
| R9 | 长任务挂死 | 每 prompt 墙钟超时 → cancel + 强杀 → 显式结果词 |
| R10 | 共享 checkout 写冲突 | 只读 MVP 不触发；进程内写作用域租约已存在，无 worktree |
| R11 | 既有缺陷被放大 | `cli/host.py:1235` 写死状态归 M2b 修；M2a 的状态判据走 `list_agents` 与 `GET /sessions`，不经过该帧 |
| R12 | 环境变量泄漏给外部进程 | 只透传配置里列出的变量名；密钥不写配置；日志脱敏 |
| R13 | **新增**：外部成员与本地成员语义分叉（投递、打断） | A10 / A12 建议对齐本地语义；若用户选择保留输入文档的口径，两条差异必须写进工具说明与 ADR |

## 8. 仍需用户裁决的条目

以下均**未拍板**，M0 的 ADR 在裁决前保持 `proposed`。

| # | 问题 | 建议默认 |
| --- | --- | --- |
| 1 | 事件映射核对：现有事件能否表达代理会话的答复、回执、终态、失败？（§5 核对表） | 由 M0 逐行裁定；任一行需新事件则提前进 protocol 2 |
| 2 | `interrupt_agent` 之后外部成员是 `ended` 还是保持 `idle`？（A12） | `ended`，与本地成员一致 |
| 3 | `send_message` 在途时拒绝还是排队？（A10） | 排队，与本地成员一致 |
| 4 | 外部成员是否与本地成员共用 8 成员名额？（A7） | 共用 |
| 5 | 首个支持的 adapter 选哪一个？ | 待定（影响只读启动参数与能力矩阵；仓库内无依据，不建议代选） |
| 6 | 壳上外部成员的最小展示面 | 随 M2b 解冻时再裁；当前冻结 |
| 7 | 真实 adapter 的权限请求行为是否稳定到足以保证不改文件？ | M1 用真实 adapter 实测后再答 |
| 8 | 「档 2」对应仓库里的哪一份载体？ | 待确认（§2 末条） |
| 9 | 代理会话的 `session/start.payload` 加哪几个键？成员名字是否随之落盘？ | 只加 `backend` / `agent_id` / `external_session_id` / `preset`，不写名字 |
| 10 | 外部失败词走 `stop_reason` 词表（沿 D11 先例）是否成立？ | 成立，但需 L3 确认这算 protocol 1 加法 |

## 9. 本文件自身的验收方式

docs-only：人审 + `openspec validate --all --strict`。不跑四道门禁，不立 UAT（无运行行为变更）。本 PR 不建 `openspec/changes/` 目录——第一个 ACP change 目录在 M0 获得裁决后由 `acp-external-member-anchor` 创建。
