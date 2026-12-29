# Agent Team 路线文档（已入库）

**日期**：2026-12-17 起草 · 2026-12-18 入库并修订术语 · **实施基线**：`exp/agent-team-0.1.5@7f23008`（起草时为 `main@dd45448`）· **状态**：草案 v0.2；本目录只写方案，不改变仓库行为。

本目录把「一对多编排 / Agent Team」的讨论收敛为五份可评审文档（外加本 README）：

1. [01-roadmap.md](01-roadmap.md) —— 迭代路线：阶段、拟立 change、Web 壳交付、退出判据与决策门。
2. [02-architecture-and-boundaries.md](02-architecture-and-boundaries.md) —— 架构与边界：复用/补齐/重构清单、数据流、权限与协议边界、模型分级与任务板取舍。
3. [03-decisions-and-risks.md](03-decisions-and-risks.md) —— 决策台账（D1–D11）、ADR 对照、风险登记与评审检查表。
4. [04-phase4-exit-criteria.md](04-phase4-exit-criteria.md) —— Phase 4 的入口触发条件与退出判据（proposal 草案，等人审）。
5. [05-acp-external-member.md](05-acp-external-member.md) —— ACP 外部成员支撑轨的定稿路线（M0–M3）：代码核对、change 粒度、DoR、验收判据与待裁决清单（A1–A13 未拍板）。

**Super-Agent 化与壳层后续文档（2026-12-26 起）**：

5. [05-super-agent-confirmed-2026-12-26.md](05-super-agent-confirmed-2026-12-26.md) —— Super-Agent 化的 8 项裁决与 Step 0–4 范围、拆分与实况回写（PR #218 入库，R28 回写至 `defec11b`）。
6. [06-step3-contract-cards-2026-12-27.md](06-step3-contract-cards-2026-12-27.md) —— Step 3 五张 DoR 契约卡（卡 3 已合入并做事后回填）。
7. [07-ui-shell-design-2026-12-27.md](07-ui-shell-design-2026-12-27.md) —— 当前 UI 壳设计定稿（与 `defec11b` 接口对齐；仍受 12-21 UI 挂起裁决约束，含待拍板的 W0+W1 小豁免申请）。

**评审记录**：2026-12-18 的全量设计评审（`docs/review/agent-team-design-review-2026-12-18.md`）**不在本分支**，因此这里不给它的链接（正文里提到它的地方是历史出处，不是可点开的文件）；本分支上可直接复核的是 [Phase 0 评审包](../agent-team-phase0-2026-12-18.md) 与 [C-09 对齐复核](../verification/agent-team-dsh-parity-review.md)。

**三句话结论**

- **一套运行时、两套策略面**：普通 subagent 保持现状（同步、one-shot、无人工通道、审批门不可用）；Agent Team 是同一 `SessionEnv` 底座上的 opt-in 策略层，默认关闭。不建第二套 `TeamSession` / `TeamLoop`。
- **先让子会话在运行中可见、可看、可停**（Phase 1），再上 Team MVP（Phase 2：roster、消息、轻任务板＝会话树投影），再补验证门与可选的持久任务账本 / 静态模型分级（Phase 3）；「常驻主对话 + 工位面板」留给 Web 壳下一形态（Phase 4）。
- **Phase 1–2 不新增 durable 事件、不改宿主协议 v1**；任何新 durable 事件（如 Phase 3 的任务账本）必须单独立 ADR、协议 +1、壳 fail-loud。子代理审批永远不能由父/Lead 模型代答；模型分级只是部署侧 preset 静态绑定，不做 router/fallback。

**开工前需要拍板**：D1–D11（见 [03-decisions-and-risks.md](03-decisions-and-risks.md) §1）。截至 2026-12-21，D3 / D7 / D9 / D11 已拍板（D9 经 ADR-0072 `accepted` 落地），D2 / D4 / D5 / D6 / D8 / D10 仍待拍板；Phase 1.1 是经用户指令按默认值先行落地的，不等于 D1 / D8 已出结论。

## 当前状态（2026-12-21）

- **本分支（`exp/agent-team-0.1.5@7f23008`）实况**：C-02 / C-03 / C-05 / C-06 / C-07 / C-08 的代码已在本分支（各自的 `openspec/changes/<id>` 仍在、未归档，主规格尚未 sync）；`team_spawn` / `team_stop` 仍不存在（C-10 未开工），所以 `idle` 端到端仍不可达。下表「状态」列记的是各 change 的**立项状态**，本分支的代码实况以 `openspec/changes/<id>` 与 `src/` 为准。
- **Phase 1.1 `subagent-live-registration` 已落地、未归档**：代码在 `change/subagent-live-registration@b273797`（基线 `exp/agent-team-0.1.5`）。mock 四道门禁、独立 UAT（12 项观察全 PASS）、变异 6 种子（5 杀 1 dud）、三份记录（`-dsh-review` / `-code-review` / `-real-endpoint`）均已完成；**真实端点 2026-12-21 由 C-09 补跑 PASS**（DeepSeek，脚本 + R1–R3）。仍差：4.5 主规格 sync、UAT 观察表回填（证据在 `evidence/subagent-live-registration-uat@afe73fc`）、独立验收人审——详见 `docs/verification/agent-team-dsh-parity-review.md` §4。
- **Phase 0 的三份 ADR**：`docs/adr/0071`（proposed）、`0072`（**accepted，2026-12-20**）、`0073`（proposed）；`0074` 是 1.3 回执的 accepted ADR。
- **C-10 / C-11 与 Phase 3 的 propose 状态（2026-12-21）**：C-10 `agent-team-policy-and-roster`、C-11 `shell-agent-team-mvp` 与 Phase 3 的 `team-model-tiering` 已有 proposal / design / tasks / spec delta，各自 `validate --strict` valid，未开工。C-10 接住 C-06 验收留下的两处未接线（`register_child_started` 的返回值被丢弃、`MAX_MEMBERS` 无消费者）；C-11 复用 C-06 的十键条目形状与 C-08 的失败态映射。
- **已拍板的五个 L3 裁定**：① 新增 C-10 / C-11，2.3 不并进 C-06；② `maxMembers` 保持 8，不突破 ADR-0036 默认；③ 预算/熔断结果词允许进入 `stop_reason` 词表（D11）；④ 补 D11；⑤ ADR-0072 转 `accepted`。

## Change 提案与依赖顺序

依赖写作「必须先于」；「阻塞」指会卡住后续阶段按 03 §6 的 DoR 开工。C-01 之外的细节与依据见评审报告 §5（该报告不在本分支，见上文「评审记录」）。

| # | change id | 类型 | 范围 | 依赖 | 阻塞后续 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| C-01 | `agent-team-roadmap-baseline` | docs-only | 四份文档入库 `docs/agent-team/`；术语、基线、ADR 编号修正；roadmap / CURRENT 加入口；change 成表 | — | 不阻塞 1.2；**阻塞 Phase 2 全部 propose** | **已落地**（`change/agent-team-roadmap-baseline@0c9b51a`） |
| C-02 | `subagent-live-control` | code | 运行中子会话的取消/停止通道（宿主 → 子 `cancel`），结果语义沿用既有词 | 1.1 | **阻塞 1.2 验收**；阻塞 2.2 `interrupt_agent` | 未开工 |
| C-03 | `subagent-live-entry-shape` | code（小） | 条目形状稳定：`parent_tool_call_id` 收尾后保留；标题由 spawn 入参传入；spec 来源顺序校准 | 1.1、C-01 | **阻塞 1.2**（会话树的边） | 未开工 |
| C-04 | `subagent-live-visibility`（原 1.2，范围修订） | code + shell | 只读 durable 流；壳会话树 + 运行中查看 + 停止按钮；只订阅打开的成员；与 1.1 同批上线 | C-02、C-03 | **阻塞 Phase 1 交付**；阻塞 2.3 | 未开工 |
| C-05 | `subagent-structured-receipt`（原 1.3，范围修订） | code | 回执字段从 `SubagentStatus` + `stop_reason` 映射，禁新词表 | 1.1 | 阻塞 2.2（完成通知） | 未开工 |
| C-06 | `team-member-surface` | code | `ChildEntry` → 可控成员条目（三态 / 名字 / `cancel` / roster 归属）+ `maxMembers = 8` 口径 | C-02、D3/D7 | **阻塞 Phase 2 全部** | **propose 已落盘**（2026-12-20） |
| C-07 | `agent-team-messaging`（原 2.2，范围修订） | code + ADR | ADR-0072 修订（消费者 / 权威 / 单写者 / 队列仲裁）+ 轮边界投递 | C-06、C-05、D9 | 阻塞 2.2 收尾、Phase 3 通知 | **propose 已落盘**（2026-12-20） |
| C-08 | `agent-team-budget-and-limits` | code | 运行级预算/熔断 + 结果词（D11）；成员并发上限不抬（仍 8，口径由 C-06 定） | C-06、D11 | 不阻塞 2.1；**阻塞 Phase 3** | **propose 已落盘**（2026-12-20） |
| C-09 | `agent-team-dsh-parity` | 流程 | 1.1 补 dsh-review + 两轴 code-review + 真实端点；0071–0073 与 2.x 三形状逐条一手复核 | — | 已收口（1.1 仍差 sync / UAT 回填 / 人审） | **完成（2026-12-21）**：真实端点 PASS，6 行改判，11 处标 mini 设计选择，见 `docs/verification/agent-team-dsh-parity-review.md` |
| C-10 | `agent-team-policy-and-roster` | code + config | Team profile（默认关）+ 扁平 roster + `team_*` 工具面 + 成员生命周期（跨轮存活、`idle` 回收）；消费 C-06 的条目与 roster，接住它的两处未接线（登记返回值、`MAX_MEMBERS` 消费者） | C-06、D3/D7 | **阻塞 2.1 与 C-11** | **propose 已落盘**（2026-12-21） |
| C-11 | `shell-agent-team-mvp` | code + shell | Web 壳 Team 面板 + 轻任务板（会话树派生）+ 打开成员会话 + 打断；只投影宿主已有真相 | C-04、C-10 | 不阻塞内核；阻塞「壳上有团队」 | **propose 已落盘**（2026-12-21） |
| — | `team-model-tiering`（Phase 3 §3.3） | code + config | `[team.presets.<name>].model` 静态绑定 + 精确白名单；工具面零模型字段、无 fallback；`model/request` 仍是每调用真相 | C-10、C-08、D4 | 阻塞 Phase 3 收口 | **propose 已落盘**（2026-12-21；D4 未拍板） |
| — | `acp-external-member-anchor`（ACP M0） | docs + ADR | ADR 草案 + 事件映射核对表；不写代码。详见 [05 §3](05-acp-external-member.md) | C-10；A1–A13 经 L3 裁决 | **阻塞 ACP M1 起全部** | **拟定，未立项**（2026-12-24） |
| — | `acp-transport-stdio` → `acp-client` → `acp-subagent-one-shot`（ACP M1） | code | `AcpTransport` + stdio 实现 → ACP 协议状态机 → 普通 `subagent` 按 preset 的 backend 分派 | ACP M0 | 阻塞 ACP M2a | **拟定，未立项**（2026-12-24） |
| — | `acp-member-backend-spi` → `acp-member-team-tools`（ACP M2a） | code | `MemberBackend` SPI + `LocalDriver` 薄封装 → `team_spawn` 分派、代理会话、工具路由与进程收尸；验收不依赖壳 | ACP M1 | 阻塞 ACP M3 | **拟定，未立项**（2026-12-24） |
| — | `shell-acp-member-surface`（ACP M2b） | code + shell | 壳上外部成员的展示与流式转发；修 `cli/host.py` 子会话快照写死状态 | UI 解冻、C-11、ACP M2a | 不阻塞任何内核 change | **冻结**（UI 侧挂起；2026-12-24） |

**2026-12-20 的范围裁定**：2.1 拆成 C-06（成员条目与 roster 归属）与 C-10（Team 策略与工具面）；2.3 独立为 C-11，**不并进 C-06**——C-06 只碰宿主数据面，壳的加法端点与渲染是 C-11 的事。

**建议顺序**：

```
C-01（本 change） ─┬─> C-02 ─> C-03 ─> C-04（Phase 1 收口）
                   │
C-09（并行启动，卡 1.1 归档）
                   │
                   └─> C-05 ─> C-06 ─┬─> C-07 ─> C-08（Phase 2 内核）
                                     └─> C-10 ─> C-11（Team 形态与壳）
```

硬约束：C-06 必须先于 C-07 / C-10 的 propose；C-09 必须先于 1.1 归档；C-08 必须先于任何把成员上限抬到 8 以上的决定（**上限本轮已裁定保持 8**）；C-04 与 1.1 同批上线，不接受「点开 404」的中间态；C-10 必须先于 C-11（没有成员生产者，面板永远为空）；`team-model-tiering` 先于 Phase 3 收口，且 D4 未拍板不得进入 apply。

**ACP 支撑轨的顺序**（独立于 C-01–C-11，只消费内核侧的 C-06 / C-07 / C-10）：`acp-external-member-anchor`（M0）→ M1 三支 → M2a 两支 → M3（按需）；`shell-acp-member-surface`（M2b）在 UI 解冻后单独立项，**不是 M2a 与 M3 的前置**。A1–A13 拍板之前，不得 propose M0 之后的任何 ACP change。

## 与仓库其它轨的关系

- **ACP 外部成员是一条独立支撑轨**（[05](05-acp-external-member.md)）：排在 main 核心之后、durable 角色实体之前；与后者只有一个合流点——角色事件加 `backend` 字段，届时 protocol 2 + 独立 ADR。
- 本轨**不占 M 编号**，也不是 E1/E2 支撑轨：它是「委派策略 + Web 壳团队形态」的一条独立演进线，编号 Phase 0–4 只在本目录内使用。
- 与 M12（委派）的关系：复用 `SubagentPolicy` / `DelegationState` / 既有结果词，不改普通 `subagent` 的同步 one-shot 默认（ADR-0036/0037）。
- 入口：`docs/roadmap.md` 的执行顺序与 `docs/CURRENT.md` 的「现在」各有一条指针指向本目录。
