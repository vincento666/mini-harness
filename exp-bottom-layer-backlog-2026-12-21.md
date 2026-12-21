# exp/agent-team-0.1.5 底层能力缺口盘点（非 UI）

**盘点口径**：用户 2026-12-21 新裁定 —— `exp/agent-team-0.1.5` **只做底层支撑能力**；UI 侧一律挂起，且**不得作为 exp 的阻塞条件**，后续再补。
**基线**：`origin/exp/agent-team-0.1.5@7df16aa3af6a44b6445040aef1b7b59545e55761`（远端实拉，只读 worktree）。**性质**：只读盘点，不改代码、不推送、不建分支。
**读过的输入**：`docs/agent-team/{01,02,03,04}`、`openspec/changes/` 下 12 个 agent-team 相关 change、`openspec/specs/*`（`host-api` / `subagent-delegation` / `turn-loop` / `config-layering` / `host-protocol`）、`src/mini_harness/{session/host.py, session/delegation.py, loop/turn_loop.py, loop/settings.py, tools/subagent.py, tools/team_messaging.py, tools/dispatch.py, components.py, cli/host.py}`、`events/vocabulary.py`、`verifier.py`、`tools/command_runner.py`、四份 ADR 0071–0074。

---

## 0. 结论先行

1. **非 UI 缺口 13 条**（含 2 条「规格在、落点已过期」）：其中 **9 条是缺失**，4 条是「部分实现 + 语义未钉死」。真正需要动协议或新 ADR 的只有 2 条（`BL-13` descriptor/冷恢复、`BL-11` 人→成员消息的 `source.kind` 取值），其余都能在既有边界内做完。
2. **最贵的两件是信任层**：`BL-09` 验收门（Phase 3.1，连 propose 都还没有）和 `BL-10` 模型分级（propose 在，但落点与 C-10 冲突）。其余都是 100–250 行量级的收口件。
3. **`exp@7df16aa` 没有被 UI 缺失卡住的实现点**（第 5 节逐条）。只有 2 个纯加法面（`capabilities.agent_team`、`GET /sessions/{id}/team`）没落地，而它们唯一的消费者就是壳 —— 挂起零成本，恢复时约 40 行。
4. **第一优先 = `BL-01` 写作用域租约（单写者）**：它是唯一「Team 一旦开放写就会立刻炸工作区」的洞，且 D6 已给出方向（不做 worktree、用租约），只需一次 L1 定案（粒度=文件级、冲突词复用 `DENIED_BY_FENCE`）就能 propose，不需要 L3、不需要协议变更。
5. **一条必须先做的账务**：Phase 3 的开工门是「Phase 0–3 全部归档」（`04-phase4-exit-criteria.md` G1 / `03` §6），而 1.1–1.3 与 C-02/03/05/06/07/08/10 的归档动作（主规格 sync + UAT 回填）都还挂着。这不是能力，但它挡路（第 6 节）。

---

## 1. 基线与已落地核对

### 1.1 仓库实况

- 本地工作区是 `main@dd45448` 的 **shallow clone**，没有 exp 分支；`docs/agent-team/` 在 main 上不存在。
- 远端 `exp/agent-team-0.1.5` = `7df16aa`（与任务给的短 SHA 一致）。本次按只读方式取用：`git fetch` → 只读 worktree（未切换任何分支、未提交、未推送）。
- 与任务描述的偏差：**零**。C-02/03/05/06/07/08/10、Phase 1.1/1.2/1.3 的代码都在 `7df16aa` 上；C-11 壳侧未开工（符合挂起）。

### 1.2 已落地能力（不重复立项）

| 能力 | 落点 | 状态 |
| --- | --- | --- |
| 1.1 运行中登记 + 会话树元数据 | `session/host.py:275-345`（`ChildEntry`）、`:500-539`（`register_child_started`）、`cli/host.py:603-612`（`/sessions` 三源合并） | 已落地 |
| 1.2 子会话只读活流 | `cli/host.py:1049-1059`、`:1200-1280`（`_child_events`） | 已落地 |
| 1.3 结构化回执（八键） | `tools/subagent.py:444-476`；ADR-0074 | 已落地 |
| C-02 子会话取消通道 | `session/host.py:542-552`（`cancel_child`）、`cli/host.py:900-915` | 已落地 |
| C-03 条目形状（`parent_tool_call_id` / 标题交接） | `session/host.py:564-609` | 已落地 |
| C-05 回执与结果词映射 | `tools/subagent.py:479-508` | 已落地 |
| C-06 成员条目三态 + roster 投影 | `session/host.py:348-400`（`derive_member_status` / `MemberView` / `roster_of`）、`session/delegation.py:20`（`MAX_MEMBERS=8`） | 已落地 |
| C-07 消息四件套 + 轮边界投递 | `tools/team_messaging.py`（369 行）、`session/host.py:1122-1248`（`HostTeamChannel`）、`loop/turn_loop.py:2013-2102` | 已落地 |
| C-08 预算/熔断 + `TEAM_BUDGET_EXCEEDED` | `loop/settings.py:83-99`、`loop/turn_loop.py:1806-1821` | 已落地 |
| C-10 Team profile + `team_spawn`/`team_stop` + 成员后台生命周期 | `tools/team_messaging.py:186-212,263-293`、`components.py:274`、`tools/subagent.py:318-358`、`session/host.py:652-673` | 已落地 |
| C-09 流程复核 | `docs/verification/agent-team-dsh-parity-review.md` | 已落地 |

**各 change 里剩下的未勾选项**（`grep '^\- \[ \]'`）全部是 **UAT 回填 / 主规格 sync / 归档** 三类账务，没有一条是「能力还没写」。所以第 2 节的缺口都是**新能力**，不是漏填的 checkbox。

### 1.3 文档偏差（以仓库实况为准，建议随下一件 docs change 顺手校正）

| # | 偏差 | 证据 |
| --- | --- | --- |
| D-1 | `docs/agent-team/README.md` 的 change 表仍写 C-02/03/05/10「未开工」「`team_spawn`/`team_stop` 仍不存在」 | 该表 vs `tools/team_messaging.py:186-212`、`session/host.py:652-673`（C-10 已于 2026-12-21 合入，`docs/CURRENT.md` 亦如此记） |
| D-2 | `team-model-tiering` 的落点写 `[team.presets.<name>].model` | C-10 最终**不新增** `[team.presets]`，改为复用 `[subagent].presets`（`agent-team-policy-and-roster/proposal.md:25`、`design.md:20-23,187-188`）→ 该 change 的规格落点已过期（见 BL-10） |
| D-3 | C-11 的证据行写「`POST /sessions/{id}/cancel` 只认根会话」并标 `measured` | `cli/host.py:900-915` 已有子会话分支（C-02 已合入）→ 该 measured 断言过期；不影响挂起结论 |
| D-4 | `03-decisions-and-risks.md` §6 的「现状（2026-12-21）」与 `README` §当前状态 都把 1.1 的三项欠账写成未完成 | `agent-team-dsh-parity-review.md` §4 的最新注记：sync 与 UAT 回填已由 1.1 归档包完成，只剩「独立验收人审」 |

---

## 2. 缺口清单（13 条）

**图例**：现状 = 缺失 / 部分 / 规格过期；UI = 是否触碰 UI；规模 = 预估文件数 / 改动行；PR = 能否落在单 PR ≤400 行且 ≤20 文件。

### BL-01 团队写作用域租约（单写者）

- **解决什么问题**：没有 worktree 时，同一共享 checkout 里两个成员（或成员与 Lead）同时改同一文件会互相覆盖，且失败被读成「工具故障」而不是冲突。文档三处声明必须有它（`01-roadmap.md:126`、`02-architecture-and-boundaries.md:72,92,163-164`、`03-decisions-and-risks.md:82`），**代码零实现**（`grep -rn "lease\|write_scope" src/` 无命中）。
- **现状**：**缺失**。围栏只有 `sandbox × approval` 两轴（`tools/fences.py`）；`tools/dispatch.py:40-42` 只有 plan 模式的工具黑名单；成员的沙箱继承父（`tools/subagent.py:146-155`），写权限靠部署给 `--allow-auto-approval` + `workspace-write`。
- **依赖谁**：C-06/C-10（成员存在）、既有 `judge_fence` 与 `DispatchOutcome`（`tools/dispatch.py:26-37`）。**无 UI 依赖**。
- **触碰 UI**：否。
- **可执行验收证据**：新增 `tests/test_team_write_lease.py`——① 两个成员并发 `write` 同一路径，第二个得到显式结果词且文件内容等于先写者，字节级断言；② 先写者收尾（`team_stop` / 自然结束）后租约释放，第三个成员可写；③ 不同路径并行写互不阻塞（两边都 `OK`，耗时断言不做，只看结果词）；④ `[team] write_lease` 关闭时逐点等价基线（同一组调用全 `OK`）；⑤ 子日志 `seq` 连续、无跳号（租约不写日志）；⑥ `bash` 写入是**已声明盲区**（租约只覆盖 `write`/`edit`），要有一条判据把它钉成"不承诺"而不是"以为覆盖"。
- **预估规模**：5 文件 / ~360 行（新增 `session/write_lease.py` ~140、`tools/dispatch.py` ~25、`tools/file_tools.py` ~20、`config/assembly.py` ~25、`tests/test_team_write_lease.py` ~150）。
- **PR 判定**：**可单 PR**，但已用到 90% 预算；建议把「配置开关 + 接线」与「租约核心 + 判据」拆两次提交（同一分支、两个红绿循环），避免一次 400 行贴顶。

### BL-02 团队级预算聚合（根看到成员消耗）

- **解决什么问题**：今天的预算是「每会话各记一本账」，Lead 只能看到自己那本，所以 `[team.budget]` 号称的「根/团队一次运行的三条上限」实际不成立：8 个成员各自 2k token ≠ 团队 2k。规格自己也承认这笔账挂着。
- **现状**：**部分**。判定点 `loop/turn_loop.py:1806-1821`；读数在 `SessionEnv.budget`，子会话各建一份（`tools/subagent.py:249-260` 的注释明写「不记在父的读数上」）；规格原文：「读数按**会话**各记一份……根/团队合计总账**留待后续 change**」（`openspec/changes/agent-team-budget-and-limits/specs/turn-loop/spec.md:65`）。
- **依赖谁**：C-08（词与判定点）、C-10（成员句柄在 `DelegationState.member_tasks`，`session/delegation.py:36-38`）。**无 UI 依赖**。
- **触碰 UI**：否。
- **可执行验收证据**：① 根 + 2 成员、团队 token 上限设成「比根的用量大、比三者之和小」→ 根在步末以 `TEAM_BUDGET_EXCEEDED` 收尾，且根日志里该词的条数恰为 1；② 单成员超限时仍由它自己收尾、根继续（既有判据不回归，`tests/test_team_budget.py` 全绿）；③ 不配置 `[team.budget]` 时零预算分支（用 monkeypatch 计数或 `-k disabled` 断言）；④ `stop_reason` 词表快照不变（`tests/test_event_vocabulary.py`）。
- **预估规模**：5 文件 / ~220 行（`session/delegation.py` ~25、`loop/settings.py` ~10、`loop/turn_loop.py` ~25、`tools/subagent.py` ~10、`tests/test_team_budget_aggregate.py` ~150）。
- **PR 判定**：可单 PR。
- **待裁（L1）**：聚合口径——「根的上限是否包含成员」（建议含）与「成员超限是否算进根的读数」（建议算，否则总账可被绕过）。

### BL-03 成员 `idle` 回收策略

- **解决什么问题**：成员收尾后停在 `idle` **无限期**等消息（`loop/turn_loop.py:2027-2038` 的 `wait_team_message` 没有超时），只有 `team_stop` / 根收尾 / 宿主退出三条回收路径。8 个成员空转就占满 `MAX_MEMBERS`，Lead 再也建不出人，且壳（将来）会看到 8 个永远 `idle` 的行。
- **现状**：**缺失**（刻意留白）。`docs/CURRENT.md` 明写「v1 无定时回收」；开放问题见 `03-decisions-and-risks.md:115`（「停留在 `idle` 多久、何时自动回收、宿主重启后如何显示」）。
- **依赖谁**：C-10。**无 UI 依赖**（回收结果只影响 `list_agents` 与读面状态）。
- **触碰 UI**：否。
- **可执行验收证据**：① 配 `[team] idle_timeout_seconds = N` 后成员在 N 秒后 `ended`、活条目摘除、额度归还（`delegation.active` 回到 0）；② 未配置时行为与基线逐点等价（现存 `tests/test_team_policy_roster.py` 全绿）；③ 取消优先于超时：正在收尾的成员不被超时逻辑二次触发；④ `ended` 后仍可读子日志（`/history/events` 可用）；⑤ 回收不写任何新事件（`protocol=1`、词表快照不变）。
- **预估规模**：5 文件 / ~240 行（`loop/turn_loop.py` ~30、`session/host.py` ~35、`loop/settings.py` ~12、`config/assembly.py` ~20、`tests/test_team_idle_reclaim.py` ~140）。
- **PR 判定**：可单 PR。
- **待裁（L1）**：默认值（建议默认关闭，`0` = 不回收）、超时是「收尾成 `ended`」还是「不回收只告警」（建议前者）。

### BL-04 跨重启语义钉死（幽灵成员 / 队列丢失的显式表现）

- **解决什么问题**：宿主重启后成员从内存表消失，但它们的日志已经写了 `session/end`，于是 `_scan_session_index` 会把它们当普通 `ended` 会话收进列表；`roster_of` 返回空、`list_agents` 返回空、消息全丢。今天没有任何一条判据说明「重启后应当看到什么」，将来接 UI 时 100% 会被当成 bug 反复问。
- **现状**：**部分**。索引扫描 `session/host.py:240-272`；活条目 `HostState.children`（`:1099`）；ADR-0071「已知代价」已承认「硬杀时运行中子会话重启后完全不可见」，但**没有判据**把「重启后成员如何呈现」钉住。
- **依赖谁**：ADR-0071（accepted，语义已定：不承诺恢复）、BL-03（回收后的终态要一起钉）。**无 UI 依赖**。
- **触碰 UI**：否（只要不往读面加新键）。
- **可执行验收证据**：① 重启后 `GET /sessions` 里成员条目是 `ended` 且 `parent_session_id` / `parent_tool_call_id` 保留（十键逐项断言）；② 重启后 `GET /sessions/{root}` 的 roster 为空、`list_agents` 返回空表且 `max_members` 仍在；③ 硬杀（未闭合日志）的成员**不出现**在索引里（与既有 `_scan_session_index` 收尾闭合口径一致），并有一条判据；④ 重启后对旧成员 `POST /cancel` 走 404（与 `cli/host.py:911-915` 的已收尾分支一致）。
- **预估规模**：3 文件 / ~120 行（`session/host.py` ~15 的读面小修 + `tests/test_team_restart_semantics.py` ~90 + spec delta）。
- **PR 判定**：可单 PR（几乎全是判据）。

### BL-05 Lead 轮取消 → 成员取消传播

- **解决什么问题**：`POST /sessions/{id}/cancel` 只置根会话自己的取消位（`session/host.py:1690-1704`），成员是父会话账本里的后台任务（`session/delegation.py:36-38`），**不在这条传播路径上**：人取消 Lead 的轮，成员继续跑、继续烧 token，且没有一条判据说明这是有意还是漏了。路线文档写的是「父取消按既有 M12 语义传播到子会话」（`02-architecture-and-boundaries.md:108`）。
- **现状**：**部分/未串通**。普通 `subagent` 有完整的取消传播（`tools/subagent.py:299-315` 的 `shield` + `CancelledError` → `child_cancel.set()`）；成员没有。另外 `docs/CURRENT.md` 已记「`stop_members` 在根句柄缺失时只取消不等待」（`session/host.py:652-673`）。
- **依赖谁**：C-02（`cancel_child` 通道）、C-10（成员任务句柄）。**无 UI 依赖**。
- **触碰 UI**：否。
- **可执行验收证据**：① 根轮正在跑且有 2 个成员在跑 → `POST /cancel` 后成员按取消路径收尾（子日志末条 `session/end`，`stop_reason=ABORTED`），活条目清零，无 `running` 残留；② 根轮空闲时 cancel 返回 `cancelled: false` 且成员**不受影响**（不误杀）；③ `interrupt_agent` 只命中目标成员、不波及旁支；④ 根句柄缺失（`stop_members` 的退化路径）时行为写死并有判据。
- **预估规模**：3 文件 / ~150 行（`session/host.py` ~40、`session/host.py`/`loop` 测试 ~110）。
- **PR 判定**：可单 PR。
- **待裁（L1）**：两种读法——(a) 级联：取消 Lead 的轮 → 名下成员一起收尾（符合 `02` §5 原文，建议）；(b) 只停根轮、成员继续。选 (b) 的话本件缩成「写一条判据 + 一句规格」，约 40 行。

### BL-06 plan 模式对六个 Team 工具的判定表

- **解决什么问题**：计划模式只拦了 `team_spawn` / `team_stop`（`tools/dispatch.py:40-42`，判据 `tests/test_team_policy_roster.py:332-341`），`send_message` / `interrupt_agent` / `wait_agent` / `list_agents` 在计划模式下仍然可用 —— 也就是说"先交计划"之后，模型还能遥控正在跑的成员。D7 的原话是「`team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`」，而 `team_*` 只覆盖两个工具名。
- **现状**：**部分**。
- **依赖谁**：D7（已收敛）、BL-01（同一个文件 `tools/dispatch.py`，必须串行在其后）。**无 UI 依赖**。
- **触碰 UI**：否。
- **可执行验收证据**：一张六行的判定表逐条落成判据——`team_spawn` / `team_stop` / `interrupt_agent` 在 `plan_active` 下 `DENIED_BY_PLAN`；`send_message` / `wait_agent` / `list_agents` 放行（前者建议也拦：发消息会改变成员的输入）。每条一个 assert，且各带一条「plan 关闭时同调用返回 `OK`」的反向判据。
- **预估规模**：2 文件 / ~80 行（`tools/dispatch.py` 1–3 行 + `tests/test_plan_mode.py` ~70）。
- **PR 判定**：可单 PR（全清单里最小的一件，适合作为并行填充件）。
- **待裁（L1）**：`send_message` 是否算"编排"（建议算，拦）。

### BL-07 preset 成员的 Team 工具面

- **解决什么问题**：带 preset 的成员**拿不到** `send_message` —— `bind_tool` 用 preset 编译表把工具面整体替换（`tools/subagent.py:224-229`），Team 工具只在"父会话有通道"时才继承（`:218-223`），两者相遇时 preset 表赢。后果是 C-10 design §6.6 自己写下的那句：「不带 preset 的成员才有 `send_message`……只是成员不能主动开口」。团队里最需要主动汇报的恰恰是带职责 preset（`implementer` / `explorer`）的成员。
- **现状**：**缺失（有意，但代价是功能缺口）**。
- **依赖谁**：C-07、C-10；BL-10（同一个文件 `tools/subagent.py`，必须串行）。
- **触碰 UI**：否。
- **可执行验收证据**：① preset 成员的工具表含 `send_message` / `list_agents`，且**同一 preset 的普通 subagent**（无 Team 通道）工具表里没有它们；② 普通会话的 `subagent` 工具表逐字不变（快照断言）；③ plan 模式下 preset 成员的 `team_spawn` 仍 `DENIED_BY_PLAN`；④ preset 成员发的消息在 Lead 的下一边界成 `user/message(source.kind=agent)`，`replay` 一致。
- **预估规模**：3 文件 / ~125 行（`tools/subagent.py` ~20、`components.py` ~15、`tests/test_team_preset_tools.py` ~90）。
- **PR 判定**：可单 PR。
- **待裁（L1）**：是"把 Team 能力并入 preset 编译表"还是"preset 之外再叠加一层 Team 工具"（建议前者：工具面仍只有一个作者）。

### BL-08 成员回执口径统一（两套 status 词）

- **解决什么问题**：同一个事实有两套口径。`tool/result.subagent` 的回执是八键、`status` 取 `SubagentStatus`（`tools/subagent.py:444-476`，那是**同步 subagent** 的）；而成员的完成通知是另一条路径，`_member_receipt` 从子日志末条自己再算一次，`status` 只有 `ok` / `failed` 两个值（`session/host.py:616-631`）。将来谁要显示"这个成员是完成 / 需决策 / 阻塞"（Phase 1.3 roadmap 的原目标），拿到的是二值近似。且 `team_stop` / `interrupt_agent` 触发的收尾也会各发一条"成员 X 收尾"通知，批量停下时会刷 Lead 的 Inbox。
- **现状**：**部分**（两套派生并存，没有一条判据钉它们相等）。
- **依赖谁**：C-05（回执形状）、C-07（通知载体）、C-10（停止路径）。**无 UI 依赖**。
- **触碰 UI**：否。
- **可执行验收证据**：① 同一段成员日志，宿主通知里的 `status` 与「按回执八键同一算法算出来的值」逐字相等（表驱动：`MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `ABORTED` / `PROVIDER_ERROR` / `FENCE_DENIED` 五种）；② 未知 `stop_reason` **不**回落成完成态（要有一条判据把它钉成"未识别"）；③ `team_stop` 触发的收尾通知最多一条（不重复投递），Inbox 深度断言；④ 通知正文长度仍受 `NOTICE_SUMMARY_LIMIT` 约束。
- **预估规模**：3 文件 / ~110 行（`session/host.py` ~25、`tests/test_team_notice_status.py` ~80、spec delta）。
- **PR 判定**：可单 PR。

### BL-09 产品验收门（`agent-verification-gate`，Phase 3.1）

- **解决什么问题**：今天的"验收"全在提示词里 —— 没有独立 verifier 会话、没有代码层门、没有证据回执。作者会话可以给自己签发"通过"，Phase 3 的信任层因此完全不成立。
- **现状**：**缺失**（连 `openspec/changes/agent-verification-gate/` 都还没有；`openspec/changes/` 下 `ls | grep -i verific` 为空）。可复用的底座：`src/mini_harness/verifier.py:191` 的 `DefaultVerifier` 只有 outcome 形状可借（E2 评测侧，不进 `SessionComponents`），受控执行缝 `tools/command_runner.py:32-49`（`CommandRunner` 协议 + `default_command_runner(write_deny=...)`）是 D10 那条"跑测试但不给写权限"的现成落点。
- **依赖谁**：D10 拍板（check-runner 接口）、Phase 1–2 归档（`04` G1）、`BL-02`（修复-验收循环上限要挂在预算上）。**触碰 UI？** 本体不碰；但 roadmap 给壳的"验收徽章"属 UI，挂起。
- **触碰 UI**：否（徽章部分挂起）。
- **可执行验收证据**：三件各自成判据——① **verifier preset 与只读检查缝**：verifier 会话的工具表里没有 `write`/`edit`/`team_spawn`，`bash` 被受控检查缝替换或拒（判据要能杀死"临时给写权"这条分支）；② **代码层门**：作者会话调用门 → 结果词固定为 `pass`/`fail`/`needs_human` 三值之一，作者会话无法给自己签发 `pass`（用同一 `session_id` 断言被拒）；③ **超时/不可用不误判**：verifier 超时 → `needs_human`，**不是** `pass`；④ 同一输入两次运行 `replay` 一致；⑤ 无新 durable 事件（`protocol=1`、词表快照）。
- **预估规模**：**必须拆三件**：① 5 文件 / ~300 行（新 `tools/check_runner.py`、`components.py`、`session/assembly.py`、测试）；② 4 文件 / ~250 行（门组件 + 三值结果词 + 门在收口点调用）；③ 4 文件 / ~220 行（证据落 `tool/result.meta` + 人工覆盖留原因与日志）。
- **PR 判定**：**单件可单 PR，整体不可**（一次性做必然 >900 行 / >20 文件）。

### BL-10 静态模型分级（`team-model-tiering`）——规格在，落点已过期

- **解决什么问题**：成员只能跟 Lead 用同一个模型；`[pricing]` 的按模型估算永远只命中一行；验证器与实现者同档，"信任层"缺一半。
- **现状**：**规格过期**。`openspec/changes/team-model-tiering/` 的 proposal/design/tasks 都齐（20 个任务全未勾），但它写的落点是 `[team.presets.<name>].model` + `[team] allowed_models`，而 C-10 已裁定**不新增** `[team.presets]`、复用 `[subagent].presets`（`agent-team-policy-and-roster/proposal.md:25`、`design.md:187-188`）。当前配置层只有 `[team] enabled` 与 `[team.budget]`（`src/mini_harness/config/assembly.py:229-268`），preset 表没有 model 位。
- **依赖谁**：D4 拍板（五条硬边界）、C-10（已合入）、BL-07（同一个文件 `tools/subagent.py`）。
- **触碰 UI**：否（提案已把壳侧写成零改动）。
- **可执行验收证据**：沿用提案 A1–A7，但要**先改落点**：`[subagent.presets.<id>].model` + `[subagent] allowed_models`（或人裁保留 `[team.presets]` 作第二张表，代价是多一份真相）。核心五条：① preset 绑模型 → 子 `model/request.model` 是该值、父不变；② preset 无 model → 继承父；③ `team_spawn`/`subagent` 的 schema 递归扫描无 `model`/`tier`/`auto`；④ 白名单外 → `CONFIG_INVALID_VALUE` + 退出码 2 + 不建日志；⑤ 熔断后的日志里只有一个 model 取值（无 fallback）。
- **预估规模**：4 文件 / ~300 行（`config/assembly.py` ~60、`tools/subagent.py` ~30、`config/load.py` ~10、`tests/test_team_model_tiering.py` ~200）。
- **PR 判定**：可单 PR（改完落点后仍是 300 行量级）。
- **阻塞**：D4 未拍板不得 apply（`03` §6 的 Phase 3 DoR）。

### BL-11 人 → 成员直接消息的宿主准入（P4-2 的非 UI 部分）

- **解决什么问题**：`POST /sessions/{id}/messages` 只认根句柄（`cli/host.py:811-815`），成员不可寻址 —— 人看到某个成员卡住时，唯一的干预手段是停掉它。载体其实已经在（`session/host.py:468-497` 的 `deliver_to_session` + Inbox），缺的是准入规则与路由。
- **现状**：**缺失**（P4-2 只写了判据，没有 change；`04-phase4-exit-criteria.md:34`）。
- **依赖谁**：G1–G5 入口门（Phase 4 gate-in，全部未满足）、ADR-0072（要扩「人发消息」这一格）、BL-05（同一个 `session/host.py`）。**UI 可选**：纯 API 即可验收，输入框属 UI 挂起。
- **触碰 UI**：间接（消息输入框属 UI，挂起；宿主侧可独立完成）。
- **可执行验收证据**：① 对 `running` 成员 POST → 排队不打断，下一边界成为该成员的 `user/message` 并 `replay` 一致；② 对 `idle` 成员 POST → 被唤醒开新轮；③ 对 `ended` 成员 → 固定词（404 或 409，写死一种）；④ `source.kind` 取值裁定后，**会话标题派生不得被这条消息抢走**（`_is_human_message` 的判据要能杀死这条回归）；⑤ 父会话 SSE 不出现成员帧。
- **预估规模**：4 文件 / ~235 行（`cli/host.py` ~45、`session/host.py` ~40、`tests/test_host_member_message.py` ~150）。
- **PR 判定**：可单 PR。
- **待裁（L3）**：人发的消息用 `source.kind="user"` 还是新值 `"human-to-agent"`（后者若新增取值，按 ADR-0072 要先改 ADR）。

### BL-12 团队观测口径（从既有日志派生）

- **解决什么问题**：`03-decisions-and-risks.md:120` 列的五个读数（团队成功率、成员利用率、消息延迟、验收通过率、成本/模型分布）今天一个都取不到；`metering.py` 只按模型计价。没有读数，Phase 3 的"真实使用证据"（`04` G3）也无从统计。
- **现状**：**缺失**（无 count，也无派生函数；`grep` 无命中）。
- **依赖谁**：BL-02（团队成本要先有总账）、BL-09（验收通过率要门先存在）。**无 UI 依赖**（输出进 CLI，不进壳）。
- **触碰 UI**：否。
- **可执行验收证据**：① 同一段日志跑两次派生，结果逐字段相等；② 五个读数各有一条小 fixture 的期望值断言（手算得出）；③ 不新增事件、不写任何日志（对比运行前后 `last_seq` 不变）；④ 缺读数的场景（无成员的普通会话）返回空而不是 0 冒充。
- **预估规模**：3 文件 / ~260 行（新增派生模块 ~90、`cli` 一段 ~60、`tests/test_team_observability.py` ~110）。
- **PR 判定**：可单 PR。

### BL-13 `subagent/descriptor` 等价物（冷恢复 / 重启可发现的前置）

- **解决什么问题**：ADR-0071「已知代价」写死了：宿主被硬杀时运行中的子会话在重启后**完全不可见**（既不在列表也不在详情）。DSH 靠父日志的 `subagent/catalog` + 版本化的 `subagent/descriptor` 换到重启后可发现，mini 两者都没有。P4-3 冷恢复（`04` §2）被这条挡住，且它是**唯一**一条明确写着"前置不存在就不立项"的项。
- **现状**：**缺失**（`events/vocabulary.py` 无 `subagent/*` 类型；ADR-0071 的"再议触发条件"②③ 即本条）。
- **依赖谁**：ADR-0071 再议门、新 ADR、`protocol` +1。**触碰 UI**：是——协议 +1 的验收要求"壳 fail-loud"（`02` §6、`04` §3），UI 挂起期**无法完成这条判据**。
- **可执行验收证据**（若立项）：① descriptor 事实随 `session/start` 落盘、版本位；② 重启后运行中的子会话可被列出且状态为"不可恢复/已中断"而不是假装 `running`；③ `replay` 一致；④ 旧 v1 客户端行为写死（fail-loud）；⑤ `protocol` 版本断言。
- **预估规模**：10–12 文件 / >600 行（事件 + 投影 + 读面 + 壳 fail-loud + 冷恢复）。
- **PR 判定**：**不可单 PR**，必须先 ADR 再拆两件（descriptor 事实 / 冷恢复）。
- **处置建议**：**UI 挂起期不立项**（第 5 节的推论）。

---

## 3. 执行顺序

### 3.1 写域划分（并行准入的唯一依据）

| 写域 | 文件 | 涉及条目 |
| --- | --- | --- |
| **A** 宿主生命周期 | `session/host.py`（+ `session/delegation.py`） | BL-04、BL-05、BL-03、BL-08、BL-11 |
| **B** 工具管线 | `tools/dispatch.py`、`tools/file_tools.py`、新增租约模块 | BL-01、BL-06 |
| **C** 委派与组件 | `tools/subagent.py`、`components.py` | BL-07、BL-10、BL-09① |
| **D** 轮循环与设置 | `loop/turn_loop.py`、`loop/settings.py` | BL-03、BL-02、BL-09② |
| **E** 宿主 HTTP | `cli/host.py` | BL-11、BL-09（若加端点） |
| **F** 配置层 | `config/{assembly,load,layering}.py` | BL-01、BL-03、BL-10 |
| **G** 计量与 CLI | `metering.py`、`cli/`（非 host） | BL-12 |

**硬规则**：同一写域同一时刻只允许一个 change（义同 `写路径单线程`）；A 域是全局最热点，5 条排队串行，是整个盘点的关键路径。

### 3.2 波次表

| 波 | 并行轨 1 | 并行轨 2 | 串行原因 / 说明 |
| --- | --- | --- | --- |
| **W1** | **BL-01 写租约（B+F）** ← 第一优先 | BL-04 跨重启语义（A，仅读面小修 + 判据） | 写域不相交；BL-04 几乎只写测试，与 A 域后续件不抢 |
| **W2** | BL-05 取消传播（A） | BL-06 plan 判定表（B） | 必须等 BL-01 释放 `dispatch.py`；BL-06 体量最小，可作填充件 |
| **W3** | BL-03 idle 回收（A+D+F） | BL-07 preset 工具面（C） | A 域在 BL-05 之后；C 域首次占用，互不相交 |
| **W4** | BL-08 回执口径（A） | BL-12 观测口径（G） | BL-08 依赖 BL-05 的取消终态；BL-12 独立 |
| **W5** | BL-02 预算聚合（A? no → D+C） | BL-10 模型分级（C+F，**需 D4 拍板**） | BL-02 要等 BL-03 改完 `turn_loop` 与 BL-07 改完 `components`；BL-10 要等 BL-07 释放 `subagent.py` |
| **W6** | BL-09① verifier preset + 检查缝（C+新文件） | —（A 域已清空，可并 BL-11 若 G1–G5 齐） | 需 D10 + Phase 1–2 归档（见第 6 节）；三件内部串行 |
| **W7** | BL-09② 代码层门 → BL-09③ 证据与人工覆盖 | BL-11 人→成员消息（A+E） | BL-11 需 G1–G5 与 `source.kind` 裁定 |
| **独立轨** | BL-13 descriptor（需 L3 + 协议 +1） | — | **UI 挂起期不立项**（壳 fail-loud 判据无法完成） |

### 3.3 必须串行的链条（汇总）

1. `BL-01 → BL-06`（同一 `dispatch.py`）
2. `BL-04 → BL-05 → BL-03 → BL-08 → BL-11`（同一 `host.py`，A 域单线程）
3. `BL-07 → BL-10`（同一 `subagent.py`）
4. `BL-03 → BL-02`（同一 `turn_loop.py`）
5. `BL-02 → BL-09②`（门要用预算当循环上限）
6. `BL-07 → BL-09①`（`components.py`）

### 3.4 可并行组（写域互斥即可开）

- `{BL-01, BL-04}`、`{BL-05, BL-06}`、`{BL-03, BL-07}`、`{BL-08, BL-12}`、`{BL-02, BL-10}`。

### 3.5 第一优先：BL-01 现在能不能开工

**能。** 理由：

- 方向已由 D6 的建议值给出（不做 worktree、首版用写作用域租约/单写者，`03-decisions-and-risks.md:17`、`02` §10），不存在需要推翻的既有裁定。
- 只需一次 **L1 定案**（粒度=文件级、冲突结果词**复用** `DENIED_BY_FENCE` 而不新增词）——没碰词表、没碰协议、没碰 ADR，因此不触发 L3。
- 唯一的"减法"是明确声明 `bash` 写入不受租约保护（工具级无法拦截），把它写成判据里的"不承诺"，而不是假装覆盖。
- 若人裁要求"冲突必须有专属新词"，则升格为 L3（`ToolOutcome` 加词），那时再排。

---

## 4. 明确不做的 UI 项

| # | UI 项 | 出处 | 一句话挂起理由 |
| --- | --- | --- | --- |
| U-1 | `shell-agent-team-mvp` 的 Team 面板 + 轻任务板卡（C-11 壳侧） | `01-roadmap.md` 2.3 | 按新口径 UI 一律挂起；面板只投影宿主已有真相，晚做不产生返工（宿主侧无待定形状）。 |
| U-2 | `capabilities.agent_team` 能力键 | `shell-agent-team-mvp/specs/host-api:24` | 唯一消费者是壳的版本协商；壳不在，键加了没人读。 |
| U-3 | `GET /sessions/{id}/team` roster 端点 | 同上 `:22` | 同上；roster 的真相已在 `HostState.children`，端点只是序列化（约 40 行），恢复时一次补。 |
| U-4 | 成员会话打开（运行中直播 + `ended` 后历史回放） | `01-roadmap.md` 2.3 | 底层两条通道（`/events`、`/history/events`）已就绪且可 API 验收，壳的拼装属 UI。 |
| U-5 | 输入框 / 消息发送 UI（人 → 成员） | `04` P4-2 | 宿主准入（BL-11）可独立做完；输入框是纯 UI。 |
| U-6 | 验收徽章与证据视图 | `01-roadmap.md` 3.1 | 门本体（BL-09）是底层，徽章只是它的投影；先做门不会挡 UI。 |
| U-7 | 审批上抛 UI（teammate 审批呈到 Lead 会话） | `04` P4-1 | 只在 UI 上才有意义（"由真人一次性批准"）。宿主侧路由也不做——没有 UI 时"呈到 UI"无处可呈。 |
| U-8 | `shell-agent-workbench`（常驻主对话 + 工位面板） | `01-roadmap.md` Phase 4 | 壳下一形态，独立 ADR，与内核无接口依赖。 |
| U-9 | 壳的"选模型 / 升档"入口 | `team-model-tiering` 明确不做 | 模型分级本身禁止 router，壳上不该有选择入口。 |
| U-10 | 任务板可操作化（认领 / 重开 / 拖拽） | D5 的 A 案 | 触发条件（ADR-0073）未出现，且它要求 `protocol` +1 + 壳 fail-loud——UI 挂起期无法验收。 |

**U-1…U-10 都不进 exp 的完成判据**；`BL-13` 与 D5-A 之所以也不能现在做，正是它们把"壳 fail-loud"写进了验收（见第 5 节末）。

---

## 5. `exp@7df16aa` 有没有被 UI 缺失卡住

### 5.1 逐条排查「为 UI 而留」的字段/端点

| # | 对象 | 是否专为 UI 而留 | 现状 | 卡不卡 |
| --- | --- | --- | --- | --- |
| 1 | `capabilities.agent_team` | 是（C-11 §2） | **未落地** | 不卡：零内核消费者；`_capabilities()` 仍是五键（`cli/host.py:348-360`），既有 `/health` 判据不受影响 |
| 2 | `GET /sessions/{id}/team` | 是（C-11 §1） | **未落地** | 不卡：roster 的进程内投影 `roster_of`（`session/host.py:382-400`）已被 `list_agents` 消费（`session/host.py:1139-1176`），**不是死代码**；缺的只是 HTTP 序列化 |
| 3 | 读面十键里的 `parent_session_id` / `depth` / `parent_tool_call_id` | 主要消费者是壳的会话树 | 已落地（`session/host.py:204-235,327-345`） | 不卡，也**不是空占位**：三者都是派生事实，1.1/C-03 的判据已在用（`GET /sessions/{id}` 可直接断言）；代价只是读面形状已经为 UI 付过一次 |
| 4 | 子会话 `/events` 与 `/history/events`（1.2） | 壳用来"点开成员" | 已落地（`cli/host.py:1049-1059,1200-1280`） | 不卡：这是 API 层能力，headless 也能验收（1.2 的真实端点就是这么跑的） |
| 5 | `POST /sessions/{id}/cancel` 的子会话分支（C-02） | 壳的停止按钮 | 已落地（`cli/host.py:900-915`） | 不卡；反而是 BL-05 的现成通道 |
| 6 | 结构化回执八键（C-05） | 规格说"Lead 与壳都能消费" | 已落地（`tools/subagent.py:444-476`） | 不卡：`meta` 不进模型上下文，但进日志、可回放、可判据；已有一条口径不一致的债 → 记为 BL-08 |
| 7 | `MemberView` 的注释「给 C-11 将来的加法端点」 | 只是注释耦合 | `session/host.py:369-380` | 不卡：`roster_of` 有真实消费者（`list_agents`） |
| 8 | `interrupt_agent` 的"可打断集合=发送方 roster" | 模型面权限，与 UI 无关 | 已落地（`session/host.py:1203-1222`） | 不卡 |
| 9 | `docs/verification/shell-agent-team-mvp-uat.md` 场次骨架 | 是 | 已落盘、未跑 | 不卡；挂起即可，注意它引用的 C-11 判据 A2/A6 依赖壳门禁 |

### 5.2 结论

**没有任何一条底层能力因为 UI 缺席而做不下去。** 具体说：

1. **没有"半截协议"**：`protocol=1`、`features=["delta","chunks"]`、事件词表 28 类（`events/vocabulary.py`）全部是自洽的；UI 专属的两个加法面（能力键 + roster 端点）**根本还没写**，所以不存在"写了但没人读"的悬空形状。
2. **没有"只服务壳的端点"是必需依赖**：唯一只服务壳的已落地面是子会话 `/events` 的 `snapshot=1` 分支与 `/history/events` 的回放，它们同时也是 1.2 真实端点验收的唯一通道，所以有非 UI 消费者。
3. **团队能力在 headless 下自足**：`team_spawn` / `send_message` / `list_agents` / `wait_agent` / `interrupt_agent` / `team_stop` 六个工具 + `state.children` + `roster_of` 构成完整闭环，C-10 的 `running→idle→team_stop→ended` 就是用真实端点、无壳跑通的。
4. **唯一的反向约束在协议侧**：`BL-13`（descriptor，`protocol` +1）与 D5-A（任务账本）都把"壳 fail-loud"写进了验收判据，而 UI 挂起期这条判据无法执行 —— 所以这两条不仅"现在不用做"，**现在也不能做**（会产出无法验收的 change）。这是 UI 挂起对底层的唯一实质影响，且它落在"本来就该等触发条件"的两条上，不影响其余 11 条。

---

## 6. 前置账务（不是能力，但挡 Phase 3）

| # | 欠项 | 现状 | 为什么算前置 |
| --- | --- | --- | --- |
| A-1 | 1.1–1.3、C-02/03/05/06/07/08/10 的主规格 sync + `openspec validate --all --strict` | 各 change 的 tasks 4.5 均未勾（`subagent-live-control` / `team-member-surface` / `agent-team-messaging` / `agent-team-budget-and-limits`） | `04` G1（Phase 0–3 全部归档）与 `03` §6 的 Phase 3 DoR；不归档就不具备 Phase 3 开工条件 |
| A-2 | 1.2 / C-02 / C-06 的 UAT 观察表回填与独立判决 | `subagent-live-visibility/tasks.md:31`、`subagent-live-control/tasks.md:28`、`team-member-surface/tasks.md:33` 均未勾 | 同上；1.1 已完成回填，可作为模板 |
| A-3 | 1.1 的"独立验收人审" | `agent-team-dsh-parity-review.md` §4 的注记：只剩这一项 | 同上 |
| A-4 | `team-model-tiering` 的落点改判（`[team.presets]` → `[subagent].presets`） | BL-10 的阻塞项 | 不改判就 apply 会直接与 C-10 的主规格冲突 |
| A-5 | 三份文档的过期表述（D-1…D-4） | 见 §1.3 | 不挡开工，但会被下一个 agent 照抄；建议随 A-1 的 docs 提交一起校正 |

---

## 7. 方法与未采纳候选

**怎么得出这 13 条**：以 `docs/agent-team/` 四份文档的「明确不做 / 待裁 / 开放问题」为基础，正查代码落点（`grep` 每个声明去找实现），再反查代码里"已经存在但语义没钉死"的地方（`cancel_session`、`_member_receipt`、`PLAN_BLOCKED_TOOLS`、`_post_message`、`bind_tool` 与 `with_team` 的相遇点）。两条路径的交集就是清单。

**评估过但未采纳的候选**：

| 候选 | 为什么不列 |
| --- | --- |
| 回执补 `summary` / `artifacts` / `next_action` | 1.3 的规格已把回执定死为**八键**（`subagent-structured-receipt/specs/subagent-delegation/spec.md`），roadmap 的五个字段是早期草稿；这是"故意收窄"不是缺口 |
| 成员跨重启存活 | ADR-0071 明写"进程内、不承诺"；要做必须走 BL-13 的协议路，已并入该条 |
| 消息队列持久化 | 同上，ADR-0072 已裁"v1 仅进程内、跨重启丢" |
| 任务账本（D5-A） | ADR-0073 的触发条件未出现（无跨轮未决任务、无抢任务、无重开需求的证据），且需协议 +1 → 属"不做"而非"缺" |
| 更深嵌套 / fork / 模型 router / worktree | 仓库级"始终不做/默认不做"清单（`AGENTS.md`、ADR-0035/0065、`02` §12） |
| 独立 Team 子配额（`MAX_SESSIONS` 之外的子会话上限） | Phase 0 R-5 已裁"宿主级上界 4×8 不可达、不加独立配额" |
| 壳侧 `TeamPanel.tsx` / `core/team.ts` | 属 U-1，UI 挂起 |

**口径提醒**：本文件只做候选与排序，不是 proposal。任一条立项前仍要走「先调研 DSH 一手 → 写 propose → 对齐复核 → 人审」的既有流程；本文件里带"待裁"的项必须在 propose 里以显式选项摆出来，不得由 agent 自行定案。

---

## 附：本次落盘注记（2026-12-21，导出时追加，正文保持原样）

- **BL-01 已合入**：`exp/agent-team-0.1.5@7cf9069`（快进无 force，1667 passed / 94.37%）。因此 §3.2 的 W1 第一轨、§3.5 的「第一优先」、§0 第 4 条均已兑现；关键路径从现在起是 **BL-04 → BL-05 → BL-03 → BL-08 → BL-11**（A 域单线程）。
- **BL-04 判据 ④ 事实修正**：原文写「重启后对旧成员 `POST /cancel` 走 404」**是错的**（推断失误）。实测 `cli/host.py:911-914`：已收尾且带 `parent_session_id` 的索引会话返回 **200 `{"cancelled": false}`**；404 只给索引里根本没有的会话。任务卡按实测值写。
- **BL-04 的真实缺口被重新定位**：`_scan_session_index`（`session/host.py:241-273`）**已经**把已收尾成员按 `ended` 索引并保留 `parent_session_id`/`depth`/`parent_tool_call_id`，所以原文判据 ① 是**回归判据**而非新功能。真正的洞是口径不一致：同一条 ended 成员日志，取消面认它是子会话（200 false），恢复面 `resume_session`（`host.py:1776-1778` → `_reassemble_session`）**没有父会话守卫**，会把它当根会话重生。任务卡以此为主目标。
- **BL-05 判据 ③ 事实确认**：`interrupt_agent` 的可打断集合是发送方名下 roster，实测成立（`session/host.py:1206`、`team_messaging.py:290`），卡里作为防回归判据保留。
- 标注约定：本文件与两张任务卡里的事实分 `measured`（在 7cf9069 上跑过/读过代码）/ `inferred`（读规格推得，未跑）/ `guess`（估计值，需实测校正）。
