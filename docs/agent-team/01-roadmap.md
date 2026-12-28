# mini-harness Agent Team 迭代路线（三阶段）

**状态**：v0.4 · 2026-12-25 契约复核：角色寻址拆成两个 change、补 DSH 一手复核（v0.3 于 2026-12-23 按三阶段改写，v0.2 的 Phase 0–4 编号与本版映射见 §8）· **实施基线**：apply 时的 `exp/agent-team-0.1.5` tip（2026-12-25 复核时为 `3673af1`）
**前置文档**：[README](README.md) · [架构与边界](02-architecture-and-boundaries.md) · [决策与风险](03-decisions-and-risks.md)（后两份仍用 Phase 号，读法见 §8）
**口径**：每个阶段由若干 OpenSpec change 构成，仍走 `propose → 人审 → apply → 两轴 code-review → 真实端点 / UAT / 变异 / Learning Gate → sync/archive`。本文的**入口门槛**与**退出判据**是验收口径，不是任务清单；change 名除已落盘者外都是拟定名。

## 1. 目标与全局不变量

**总目标**：让主会话作为 Lead，把任务交给一组命名、可见、可打断的 teammate；成员与 Lead 共享同一套会话、日志、工具围栏与验收机制，同时**不改变普通 `subagent` 的默认契约、不引入第二套运行时、不把审批或模型选择变成隐藏路由**。

**三阶段各解决一件事**：阶段一让「同一批工位能被一句职责叫到」；阶段二把这些事实变成 durable、可重放；阶段三才允许把记忆按角色切开、并交给 UI 形态。

**三个产品模型的落位**

| 模型 | 定位 | 落在哪一阶段 |
| --- | --- | --- |
| **#1 DSH Agent Team 内核派：会话树 + 轻任务板** | 主产品模型。Lead 是根会话，teammate 是命名子会话；任务板是会话树 / 委派状态的投影。 | 阶段一（角色寻址与读面收敛）→ 阶段二（durable 账本） |
| **#2 独立验证门** | #1 的内置验证层，不是另起产品。 | **不进三阶段主线**（BL-09 独立轨道，见 §7） |
| **#3 常驻主对话 + 工位面板** | Web 壳下一形态。 | 阶段三（role-scoped 记忆 + 工位面板） |

**全局不变量（每个 change 都要过）**

1. **普通 subagent 不变**：无 `[team]` 启用时，普通 subagent 仍是同步、one-shot、父日志只有 `tool/call` + `tool/result`、审批门 `UNAVAILABLE`、`sandbox` 只能收窄（ADR-0036/0037）。
2. **单一真相源**：新状态只能落会话事件日志，或明确是只读派生投影；禁止提示词里的任务板、旁路 JSON 充当真相。
3. **协议边界分阶段**：**阶段一 MUST NOT 新增 durable 事件类型、MUST NOT 改 `protocol` 1**（ADR-0060）；阶段二起 durable 事实必须新 ADR + `protocol` +1 + 壳 fail-loud，且逐条 supersede 被取代的旧 ADR。
4. **权限边界**：子代理/成员审批默认 `UNAVAILABLE`；绝不出现「父/Lead 模型代答」；`approval=auto` 只是不问人，不放大沙箱；plan 模式硬拦写与团队编排。
5. **默认关闭 + 可回滚**：Team 策略、模型白名单、后续审批上抛、worktree 全部 opt-in；关掉开关后行为与基线等价。
6. **不做 router**：模型只是部署 preset 的静态属性，不是运行时按任务挑出来的决策；角色只是分工标签，不选模型、不选工具。

## 2. 三阶段总览

```mermaid
flowchart LR
  B["底座（已合入 353ad33）<br/>C-06 roster · C-07 消息 · C-10 team_spawn<br/>BL-01/03/04/05/08 · 1.1–1.3 会话树"]
  B --> S1["阶段一<br/>角色寻址 + 读面收敛<br/>protocol 1"]
  S1 -->|"入口：阶段一真实运行攒出 D5 证据"| S2["阶段二<br/>durable 任务账本 + 角色标签<br/>protocol 2"]
  S2 -->|"入口：阶段二完成 + 记忆实测 + 方案调研（缺一不启动）"| S3["阶段三<br/>role-scoped 记忆 + 工位面板"]
```

| 阶段 | 目的 | change | 入口门槛 | 退出判据 |
| --- | --- | --- | --- | --- |
| **一** | 让「一句职责」能找到工位；把读面与状态对齐 | `agent-team-role-label`（标签与读面）· `agent-team-role-delivery`（按角色投递，依赖前者）· `subagent-live-snapshot-status`（拟名，独立小件） | 底座已在 exp；**没有外挂件前置** | 三件各自四半验收；`protocol` 仍 1；事件词表 / `GET /sessions` 十键 / `session/start` 键集不变 |
| **二** | 把任务板与角色标签变成 durable、可重放 | durable 任务账本 · 角色标签 durable 化 | 阶段一归档合入 **且** D5 证据齐（§4） | `protocol` 2；旧 v1 客户端 fail-loud；CAS 冲突可解释；重启后 roster / 标签 / 任务可重建；`replay` 一致 |
| **三** | 记忆按角色切开，形态交给 UI | role-scoped 记忆 · 工位面板 | 阶段二完成 **且** 记忆实测 **且** 方案调研（§5，缺一不启动） | 立项后才定；门槛未过时本阶段没有判据，也没有排期 |
| **支撑轨 · ACP 外部成员**（另轨，见 [05](05-acp-external-member.md)） | 让外部 ACP 进程承载的只读成员进 roster；只依赖 Phase 1 与 C-06 / C-07 / C-10，不依赖 C-11 与 Phase 3，也不阻塞它们 | `acp-external-member-anchor`（M0）· M1 三支 · `acp-member-backend-spi` → `acp-member-team-tools`（M2a）；M3 按需 | **冻结**：`shell-acp-member-surface`（M2b）等 UI 解冻后再做 | A1–A13（均未拍板） |

> 支撑轨这一行原样取自 #193（`change/acp-external-member-roadmap`），锚点与措辞未改；它的正文 `05-acp-external-member.md` 随 #193 合入。本表改写成三阶段后与 #193 在 git 上仍会冲突，由后合入的一方保留这一行。

## 3. 阶段一 — 角色寻址与读面收敛（protocol 1）

**入口**：底座（C-06 / C-07 / C-10 与 BL-01/03/04/05/08、1.1–1.3）已在 exp。本阶段**不设外部前置**：任何「等 UI」「等预算」「等账本」都不构成开工条件。

**本阶段三件**

1. **角色寻址 1a，拆成两个串行 change**（2026-12-25 契约复核后拆分，每个 apply 不超过 400 行）：
   - **`agent-team-role-label`（标签与读面）**：`team_spawn` 增可选 `role`（缺省 = 生效的 preset id，无 preset 时 `default`），标签只活在进程内活条目上；`list_agents` 的成员行加 `role_label`；`default` 是保留角色值，preset 不得重名，检查落在两张 preset 表共用的校验器上。不新增结果词。判据 L1–L11 见 `openspec/changes/agent-team-role-label/verification-contract.md`。
   - **`agent-team-role-delivery`（按角色投递）**：依赖前者合入。`send_message` 增独立 `role` 字段（与 `to` 二选一，不做魔法串）；选择规则钉死（候选**排除发送方**；首个 `idle` 且收件箱空 → 全忙按同序首个 live → 无可投实例 `TEAM_ROLE_UNKNOWN`）；`ToolOutcome` 从 39 词变 40 词。判据 D1–D12 见 `openspec/changes/agent-team-role-delivery/verification-contract.md`。
   - 两件的 DSH 一手复核在 `docs/verification/agent-team-role-addressing-dsh-review.md`：DSH 没有按角色寻址，角色标签是 mini 自有设计，apply 前立 ADR 记代价。
2. **`subagent-live-snapshot-status`（拟名，独立小 change）**：`GET /sessions/{id}/events?snapshot=1` 的 `status` 现在**写死 `running`**（`src/mini_harness/cli/host.py:1235` 把 `SESSION_RUNNING` 直接放进帧里，规格 `openspec/specs/host-api/spec.md:367`），于是成员停在 `idle` 时快照与 `GET /sessions` 不一致。改为派生状态（`running` / `idle`），delta 只落 `host-api`；**不新增键、不改帧形状、不改根会话行为**。

**边界（写死：这些不许塞进阶段一）**

| 件 | 归属 | 为什么不是阶段一 |
| --- | --- | --- |
| C-11 壳 Team 面板 / 轻任务板 | `shell-agent-team-mvp` | UI 侧；exp 只做底层支撑能力，UI 挂起且不作为阻塞条件 |
| SSE 预算（连接数 / 帧预算） | UI 相位（阶段三的工位面板） | 服务于面板；面板不存在时没有消费者，先做就是猜需求 |
| 团队预算聚合（BL-02，含 C-08 未收口部分） | BL-02 独立轨道（§7） | 预算跟成本口径与账本走；与角色寻址无因果关系 |
| 验证门（BL-09）、模型分级（BL-10）、plan 判定表（BL-06）、人→成员（BL-11）、观测口径（BL-12） | 各自独立轨道（§7） | 都要 D4/D10 或 BL-02 先行，且不阻塞角色寻址 |

**本阶段退出判据**

- 三件 change 各自通过「三半」：mock 四道门禁、真实端点一次、独立 UAT 判决；另加变异一轮与 Learning Gate。
- `protocol == 1`；事件词表快照不变；`GET /sessions` / `GET /sessions/{id}` 十键不变；`session/start` 键集不变。
- 关闭角色标签（不传 `role`）时行为与 `353ad33` 逐点等价；三件工具（`wait_agent` / `interrupt_agent` / `team_stop`）的寻址面与结果词不变。
- 快照件：成员 `idle` 时快照 `status` 是 `idle`，`running` 时是 `running`；根会话快照逐帧不变。

**明确不做**：durable 角色、role → preset / 模型、三工具的 role 语义、任务实体、记忆 scoping、任何壳改动。

## 4. 阶段二 — durable 任务账本 + 角色标签（protocol 2）

**入口门槛（两条都要，缺一不立项）**

1. **阶段一已归档合入**（三件的四半验收全过、delta 已 sync 进主规格）。
2. **D5 证据**：阶段一的真实运行里攒出 ADR-0073 的四条触发证据——① 存在跨轮未决任务且没有活跃成员会话能承载；② 多成员争抢同一任务、只读投影解释不了谁拿到；③ 任务需要重开或释放，而会话生命周期不允许；④ 验收状态必须独立于会话生命周期。每条证据 MUST 指到具体日志或场次编号，不是「看起来像看板」。**没有证据就不立项**（D5 的二次门）。

**本阶段做两件**（同一 change 或两个串行 change，propose 时定）

- **durable 任务账本**：ADR-0073 在 A（日志内 durable 任务事件，`revision` CAS）与 C（独立账本文件）之间选型——触发证据成立时按 ADR-0073 的进入判据选，默认 A。
- **角色标签 durable 化**：把阶段一的进程内标签升级为可重启重建的事实（`session/start` 或 ADR-0071 里点名的 `subagent/descriptor` 等价物，即 BL-13）。

**必须 supersede 的两份 ADR**

| ADR | 被取代的条款 | 新 ADR 要写清 |
| --- | --- | --- |
| **ADR-0071** | 运行中子会话只登记在进程内存、不写 durable 目录事实、重启后不可见 | 新的 durable 归属（谁写、写在哪、如何重建），以及「重启后可见」的代价与回滚 |
| **ADR-0072** | 消息复用 `user/message`、只在轮边界投递、队列只在进程内 | `protocol` 2 下消息的 durable 归属与重放语义；哪些保留「进程内」边界 |

supersede 走 `domain-modeling` 的 `ADR-FORMAT`：旧份标 `superseded`，新份 1–3 句正文 + 判据；**ADR-0073 的四条进入判据全过**才允许动 `protocol`。

**退出判据**：`protocol == 2` 且旧 v1 客户端表现为显式不兼容（壳 fail-loud，不静默降级）；并发 claim 的 CAS 冲突可解释；重启后角色标签与任务可重建、`replay` 一致；阶段一的既有判据不回归。

**明确不做**：记忆 scoping（阶段三）、壳面板（阶段三）、多模型路由（永久不做）、worktree（opt-in 轨道）。

## 5. 阶段三 — role-scoped 记忆与工位面板

**入口门槛（写死，缺一不启动）**

1. **阶段二完成**：durable 账本与角色标签已归档合入，`protocol` 2 已生效。
2. **记忆实测**：基于现有 `project` / `user` 两级记忆架构（`openspec/specs/memory/spec.md:72`；`project` 上限 2200 字符、`user` 上限 1375 字符，`:171-172`）**充分实测团队共享记忆的实践效果**——同队成员共享 `project` 记忆时会不会互相污染、争用字符预算、把别人的结论当事实、把过程当结论；产出一份带场次与读数的实测记录。
3. **方案调研**：对主流 agent team 的记忆方案做**全面调研**（一手资料优先：隔离粒度是角色 / 团队 / 会话哪一级、写入归属、回收与冲突解决、跨重启表现），产出对照表与 `aligned / simplified / deferred` 结论。

三条齐备才可立项。**缺一不启动**——不是「缺一先做能做的部分」，也不是「先写代码再补调研」。

**内容（立项后才拆 change）**：role-scoped 记忆（按角色共享 / 隔离、写入归属、预算切分）；工位面板（常驻主对话 + 角色工位视图，**SSE 预算在这一相位落**）。

**明确不做**：门槛未过前不立 change、不排期、不写代码、不把面板当作阶段二的阻塞条件。

**壳目标形态（R-UI-19，2026-12-28）**：融合原型见 [prototype-agent-team-schedule-2026-12-24.html](../prototype-agent-team-schedule-2026-12-24.html)，融合范围＝壳右栏「日程」面板 + 主区「日程助手」视图 + 内部 Schedule API / SSE `schedule/changed` / `schedule_*` 工具；契约与拆分见 [08-schedule-fusion-contract.md](08-schedule-fusion-contract.md)。UI 仍按 12-21 决策挂起，不阻塞 exp。

## 6. 每阶段完成判据与验证方式

每件 change 仍按仓库既有「三半」验收：mock 四道门禁（`pytest` / 覆盖率地板 / `mypy --strict` / `ruff`）＋ 真实端点一次 ＋ 独立 UAT；并附加以下**跨阶段不变量判据**（写进每个 change 的验收表）：

- 普通 subagent 的既有判据全部保持；关闭 Team 配置时行为与 `353ad33` 基线一致。
- 阶段一：`protocol: 1`、事件词表无新增 durable type、壳对旧日志可回放、`replay` 逐点相等；阶段二起：`protocol: 2`、旧客户端 fail-loud。
- 父会话日志没有子会话的 `model/*` / `tool/*` / delta；父 SSE 不转发子流。
- 子/成员审批门 `UNAVAILABLE` 判据保留；`approval=auto` 不能绕过沙箱；plan 模式拦截团队工具。
- 运行中子会话在宿主可查；取消 / 收尾 / 宿主退出无孤儿；配额超限是结果词且可解释。
- 壳门禁（typecheck / vitest / E2E / 边界扫描）与 `openspec validate --all --strict` 通过（基线失败集合不新增）。

**建议的验证顺序**：先 mock 全链路（含旧 subagent 回归）→ 用例证明「无新增事件 / 协议不变」→ 真实端点跑 Lead + 2 成员的小任务 → 独立 UAT → 变异测试 → Learning Gate。

## 7. 外挂件与归属表（不占三阶段门槛）

| 件 | 归属 | 依赖 / 触发 |
| --- | --- | --- |
| C-11 壳 Team 面板 + 轻任务板 | `shell-agent-team-mvp` | 等 UI 相位解冻；exp 不阻塞 |
| SSE 预算 | 阶段三的工位面板 | 面板立项时一起做 |
| 团队预算聚合 BL-02 | BL-02 独立轨道 | 可在阶段一之后任意时点立项；不阻塞阶段二 |
| 验证门 BL-09 | 独立轨道 | 依赖 D10 拍板与 BL-02 |
| 模型分级 BL-10 | 独立轨道 | 依赖 D4 拍板；与阶段二写域相交，需串行 |
| plan 判定表 BL-06 | 独立轨道 | 依赖 BL-01（已合入） |
| 人 → 成员直接消息 BL-11 | 独立轨道（P4-2 的非 UI 部分） | 要扩 ADR-0072 的「人发消息」一格 |
| 观测口径 BL-12 | 独立轨道 | 依赖 BL-02 与 BL-09 |
| `subagent/descriptor` 等价物 BL-13 | **阶段二的前置** | 角色标签 durable 化的承载者 |

## 8. 与旧路线（v0.2）的对应与偏差

| v0.2 | v0.3 落位 |
| --- | --- |
| Phase 0（决策与 ADR 扩闸） | **已完成**：ADR-0071–0074 已落盘，D1–D11 台账在 `03-decisions-and-risks.md` |
| Phase 1（1.1 活登记 / 1.2 活流 / 1.3 结构化回执） | **已完成，属阶段一的底座**（不是阶段一的内容） |
| Phase 2 的 C-06 / C-07 / C-10 | **已完成，属阶段一的底座** |
| Phase 2 的 C-08 预算 / C-11 壳 | 拆开：C-08 未收口部分归 BL-02；C-11 归 `shell-agent-team-mvp`（都不进阶段一） |
| Phase 2 的轻任务板（会话派生视图） | 阶段二改为 **durable 账本**：会话派生视图解释不了跨轮未决任务（ADR-0073 的四条证据就是它的判据） |
| Phase 3（验证门 / 账本 / 模型分级） | 账本 → 阶段二；验证门 → BL-09；模型分级 → BL-10（都不占三阶段门槛） |
| Phase 4（常驻主对话 + 工位面板） | 阶段三，且加两条写死的入口门槛（记忆实测 + 方案调研） |

**偏差待人裁（L3）**：v0.2 把预算、验证门、模型分级都排在主线阶段里；v0.3 把三件移到独立轨道，主线只留「角色寻址 → durable 账本与标签 → 记忆与面板」。理由是 UI 侧挂起、D4/D10 未拍板、BL-02 未立项；若人要保留 v0.2 的排期，需要同时说明阶段二的入口改成什么。

## 9. 变更记录

- v0.1（2026-12-17 起草）/ v0.2（2026-12-18 入库并修订术语）：Phase 0–4 路线，基线 `integration/nightly-2026-12-18@24db8fe`。
- v0.3（2026-12-23）：按用户裁定改写为三阶段；阶段一 = 角色寻址 + 快照 `status`；阶段二 = durable 账本 + 角色标签（`protocol` 2、supersede ADR-0071/0072、ADR-0073 四证据）；阶段三 = role-scoped 记忆 + 工位面板，入口门槛写死为「阶段二完成 + 记忆实测 + 方案调研」。C-11 / SSE 预算 / 团队预算移出主线，归属见 §7。
- v0.4（2026-12-25）：契约复核。角色寻址 1a 拆成 `agent-team-role-label` 与 `agent-team-role-delivery` 两个串行 change；DSH 一手复核完成（结论 simplified）；`default` 保留值检查落在共用校验器；实施基线改为 apply 时的 exp tip。总览表原样带上 #193 的 ACP 支撑轨一行。
