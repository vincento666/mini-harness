# team-member-surface（Agent Team C-06）：proposal

> 基线 `change/subagent-live-control-impl@1cd6063`（1.1 活登记 + 1.3 回执 + C-02 取消通道已在该支）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/team-member-surface-uat.md`。

## 术语

- **成员条目**：宿主活登记表（`HostState.children`）里的一条记录，进度与身份都从子会话自己的日志派生。
- **roster**：某个根会话名下成员条目的只读集合；扁平，只有一层。
- **读面九键**：`GET /sessions` / `GET /sessions/{id}` 现有的九个字段，本 change 一个字不加。

## Why

Phase 2 要「有名有姓、能看见状态的队友」，但 1.1 交出来的是**只读快照**：`ChildEntry` 的 `status` 写死 `SESSION_RUNNING`（`src/mini_harness/session/host.py:301`），没有名字、没有 `idle`、`cancel` 还是 C-02 才补的（评审 B-02）。三件事因此没着落：

1. **名字无处安放**：`GET /sessions` 只有 `title`，而 `title` 是派生值（委派任务正文的折叠截断），同名委派必然撞车，不能当成员名用。
2. **状态只有一个值**：`running` 恒成立意味着「跑完了但还活着」与「正在打 provider」在宿主里不可区分；`idle` 是 Phase 2 唯一新增的可观察状态，却没有任何形状承载它。
3. **roster 归属未定**：评审 S-08 指出架构文档一边把 `TeamPolicy` 画在 Host 数据面、一边说它是会话级组件（`docs/agent-team/02-architecture-and-boundaries.md:60`），roster 到底是宿主持有还是策略持有没定，重启语义与 `idle` 回收就都无从落笔。
4. **上限口径打架**：文档拟 `maxMembers` 16，而每父活跃子代理上限是 8（`session/delegation.py:16`）。第 9 个成员会吃 `ACTIVATION_LIMIT_REACHED`，16 是测不到的 dud 值（评审 B-04）。

本 change 只补**成员这一层的数据与服务面**：名字、三态、roster 归属、额度口径。Team 策略本身（开关、preset、`team_*` 工具、跨轮唤醒）是 C-10，消息是 C-07，壳是 C-11。

## What Changes

1. **成员条目加三样内存字段**：`name`、`preset`、`roster_root`（该成员所属根会话 id）。只在进程内，不落盘、不进读面、不进 `view()`。
2. **三态派生**：`status` 从常量改为派生值，取值域直接复用读面已有的 `running` / `idle` / `ended`（`openspec/specs/host-api/spec.md:189` 已定义这三个值），**不新造枚举**：活条目在、子日志末条是 `turn/start` → `running`；活条目在、末条是 `turn/end` → `idle`；无活条目而索引有 → `ended`。
3. **roster 归属钉在宿主**：`HostState.children` 是成员活状态的唯一真相；Team 策略与壳都只做只读投影，MUST NOT 另存一份 roster。
4. **名字的唯一性是登记期约束**：名字由创建方传入，同一 roster 内唯一；重复名 MUST 使登记失败（不产生条目），具体结果词留给 C-10 的 `team_spawn`（建议 `TEAM_NAME_TAKEN`）。
5. **`maxMembers` 钉为 8**：与 `MAX_ACTIVE_SUBAGENTS` 同源，成员计入同一份额度（`DelegationState.active`），**不新增独立计数器、不抬 ADR-0036 的默认值**；超限沿用既有 `ACTIVATION_LIMIT_REACHED`。
6. **零面变更**：不新增端点、不新增响应字段、不加 `capabilities` 键、不新增 durable 事件，`protocol` 仍 `1`。

## 明确不做

- C-10 的 Team 开关 / preset / `team_*` 工具 / 跨轮唤醒 / `idle` 回收策略——本 change 只交付**派生函数**，端到端 `idle` 的生产者是 C-10。
- C-07 的消息与寻址、C-08 的预算熔断、C-11 的壳面板（壳拿名字的加法端点由 C-11 自己定）。
- 改名、成员重命名、名字的持久化（重启后成员本就不存在，见 1.1 的 R-1）。
- 改 `GET /sessions` 九键、改 `protocol`、改普通 subagent 的默认路径。
- 动 `turn_loop.py`：三态全部由「活登记表 + 子日志末条」推导，不需要新钩子。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| 1.1 活登记（`ChildEntry` / `on_child_started` / 读面合并） | 已合入基线 | 本 change 的底座；它写的「`status` 在运行期间恒为 `running`」由本 change 的 delta 取代 |
| C-02 `subagent-live-control`（取消句柄） | 基线内含，UAT PASS | 成员条目的 `cancel` 就是它登记的句柄，不另造 |
| C-03 `subagent-live-entry-shape`（条目标题稳定） | 未开工 | 同写面（`ChildEntry` 字段）；本 change **串行**在其后，apply 前 rebase |
| C-04 `subagent-live-visibility`（只读流） | 未开工 | 同样改 `ChildEntry` 与宿主读面；串行，后合者 rebase |
| C-10 `agent-team-policy-and-roster` | 已批准范围、未 propose | 消费本 change 的条目与 roster；`team_spawn` 的 `name` 参数与结果词在 C-10 定 |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/team-member-surface/**` 与 `docs/verification/team-member-surface-uat.md`。`src/**`、`openspec/specs/**`、`shell/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支，列出来供人审范围）：`src/mini_harness/session/host.py`（`ChildEntry` 与登记/派生函数）、`src/mini_harness/cli/host.py`（若读面需要复用派生状态）、`tests/test_host_children.py` 或 `tests/test_subagent.py`。本分支是该 change 目录的唯一写者。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 起跑后立刻查询：`status == "running"`；子日志出现 `turn/end` 后同一成员变 `"idle"`；`session/end` 后从活条目消失、索引里 `status == "ended"` | `uv run pytest tests/ -k member_status` |
| A2 | 派生是纯函数：同一份日志前缀重算两次结果逐字相同；`replay` 不因本 change 变化 | 同上 |
| A3 | 读面九键：`GET /sessions` 每项的键集合与改动前逐项相同，成员的名字/roster 不出现在任何响应里 | `uv run pytest tests/test_cli_host_protocol_surface.py` |
| A4 | 重名登记被拒：同 roster 内两个同名成员，第二个不产生条目、不影响第一个 | `uv run pytest tests/ -k member_name_taken` |
| A5 | 额度：`maxMembers == 8` 且与 `MAX_ACTIVE_SUBAGENTS` 相等；第 9 个并发成员返回 `ACTIVATION_LIMIT_REACHED`，不产生条目 | `uv run pytest tests/ -k max_members` |
| A6 | 零回归：不登记成员时所有既有判据一行不改、全绿；`protocol=1`、`features` 两项、`capabilities` 五键 | 四道门禁 + `tests/test_cli_host_protocol_surface.py` |

## 回滚

`git revert` 整支 change：`ChildEntry` 的字段消失、`status` 回到常量、派生函数删除。没有 durable 格式、没有协议面、没有配置项、没有迁移；已写下的子日志仍是合法记录。

## 可逆性

**完全可逆**。唯一持久痕迹是子会话自己的日志（本 change 不写任何新记录）。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `ChildEntry.view()` 的 `status` 是常量 `SESSION_RUNNING`（`session/host.py:301`） | measured（读码，基线 `1cd6063`） |
| 读面 `status` 的取值域已是 `idle` / `running` / `ended`（`openspec/specs/host-api/spec.md:189`） | measured（读规格） |
| 每父活跃上限 8（`session/delegation.py:16`），第 9 个吃 `ACTIVATION_LIMIT_REACHED` | measured（读码 + 既有 `深度与容量是结果词` 判据） |
| 「`idle` 在 C-10 之前没有生产者」 | inferred（子会话是 one-shot，`turn/end` 之后紧跟 `session/end`；由 C-10 的跨轮成员产生 `idle`） |
| 成员名不进读面是必要约束（避免动九键与 C-02 的冻结面判据） | judged（本 change 的取舍，见 design §6 F1） |

## DSH 对齐

一手出处均为 `fcc0ad46`，逐条对照见 `docs/verification/agent-team-dsh-parity-review.md`：

- **aligned**：成员有名字、可按名字寻址、可打断——`packages/subagent/tool-subagent-control/README.zh.md`：`send_message` / `interrupt_agent` 把 `agent` 解析成 Session id，且「该映射不授予权限」；名字在同一创建者的子级间唯一、`lead` 保留。mini 把名字放在**成员条目**上，不进读面九键。
- **aligned**：成员状态分「是否活着」与「过程状态」两层——`docs/subsystems/subagent.zh.md` 的 `list_agents` 用 `running` / `inactive`，任务完成另算；mini 的 `running` / `idle` / `ended` 由活登记表 + 子日志末条 + 索引判定。
- **simplified**：`packages/subagent/subagent/src/descriptor.ts`（v3）记录冷恢复所需的组合；mini 没有这个 durable 事实（ADR-0071 的已知代价），成员只活在宿主进程内，`ended` 之后不可恢复。
- **aligned**：容量只有一套账——`maxActiveSubagents` 每树 8、根不占名额，`maxMembers` 配置项在 DSH 已移除；mini 的 `maxMembers` 就是这 8 的 Team 视图，不独立计数（用户 2026-12-20 已裁定不突破 ADR-0036 默认）。
- **deferred**：成员的 `idle` 回收与 `wait_agent` 语义（C-10 / C-07）；DSH 的 `wait_agent` 等的是调用者收件箱，任务变更不结束等待。
