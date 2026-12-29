# shell-agent-team-mvp（Agent Team C-11）：proposal

> 基线 `exp/agent-team-0.1.5@7f23008`（原 `change/agent-team-c09-dsh-parity@6deba49`，已 rebase 到 exp）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/shell-agent-team-mvp-uat.md`。
> 范围取 `docs/agent-team/README.md` 的 C-11 行与 `01-roadmap.md` 2.3：**Web 壳 Team 面板 + 轻任务板（会话树派生）+ 打开成员会话 + 打断**；只投影宿主已有真相。

## 术语

- **十键条目**：`GET /sessions` 每项的会话形状（九键 + C-03 的 `parent_tool_call_id`，见 `team-member-surface/tasks.md` 0.1）。本 change 一个字不加。
- **成员投影**：C-06 的 `MemberView`（`name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`），进程内只读。
- **轻任务板**：每张卡 = 一个成员/委派会话；状态由宿主三态、父日志回执与 `stop_reason` 派生，不是可编辑账本。

## Why

C-06 交了成员与 roster，C-07 交了消息与打断，C-04 让壳能点开运行中子会话——但「团队」在壳上仍然不存在：

1. **名字没有出口**：C-06 刻意把 `name` 留在进程内（F1：九键冻结面不动），`MemberView` 只给进程内消费者。壳今天拿到的最多是一棵 `parent_session_id` 父子树，**没有名字、没有 preset**，Team 面板无从画起。C-06 明写「壳要显示名字时由 C-11 自己加**加法**端点并声明能力」。
2. **状态只有两个值可用**：`running` / `idle` / `ended` 来自宿主活条目，但「这一趟交没交成」只有父日志的回执（C-05 八键）说得清；壳若不接回执，就只能把「跑完」显示成「完成」——而 C-08 的 `TEAM_BUDGET_EXCEEDED` 正是「跑完但失败」。
3. **打断只在模型侧**：C-07 的 `interrupt_agent` 是模型工具；C-02 的 `POST /sessions/{id}/cancel` 只认根会话。人在壳上没有停止按钮。

## What Changes

1. **加法端点 `GET /sessions/{id}/team`**：返回该根会话 roster 的只读投影。每一行 = **十键条目原样** + 一个 `member` 子对象（复用 C-06 `MemberView` 的六个字段名），并带 `max_members`（来自 `MAX_MEMBERS`）。MUST NOT 往十键条目里加第 11/12 个键，MUST NOT 改 `GET /sessions`。
2. **能力声明**：`capabilities` 加一键 `agent_team`（加法）；旧宿主没有这个键时壳 SHALL 完全不显示 Team 形态。
3. **壳 Team 面板**：启用 Team 的根会话显示 Lead/团队标识与 roster（名字、preset、状态、最近活动、生效模型——模型从成员自己日志的 `model/request` 来，壳不猜）。
4. **轻任务板 v1 = 会话树派生**：每卡 = 一个成员/委派会话；状态按固定优先级派生——宿主活条目三态 → 父日志回执 `status` → `stop_reason` 词表；**未知 `stop_reason` MUST 显示「未识别结束原因」，MUST NOT 回落成「已完成」**（C-08 的失败态映射在此复用，不另立状态词）。
5. **打开成员**：走 C-04 的运行中只读直播；`ended` 后回落历史回放；composer 只读，不发 `/messages` / `/resume` / `DELETE`。
6. **打断**：人点停止 → 复用既有 `POST /sessions/{id}/cancel`（对运行中子会话生效，宿主已有 `cancel_child`）；根会话行为不变。
7. **零协议变更**：`protocol` 仍 `1`、`features` 仍两项、事件词表无新增；不新增 durable 事件，不建壳侧第二真相。

## 明确不做

- 可自由建/认领/重开/释放的持久任务账本（D5 的 A 案；触发条件未满足）。
- 验收徽章与证据视图（Phase 3 的 `agent-verification-gate`）。
- 人 → 成员直接对话（Phase 4）、审批上抛 UI（Phase 4）、worktree。
- 模型选择/升档入口（Phase 3 的 `team-model-tiering` 明确拒绝 router）。
- 成员的重命名、resume、delete；嵌套团队的面板。
- 在壳里推断子会话 id 或伪造运行中条目（既有 S0/S1 约束继续成立）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-04 `subagent-live-visibility` | 本分支已含子会话事件/历史分支（代码在，未归档） | 提供「点开运行中子会话的只读直播」；**本 change 串行其后** |
| C-10 `agent-team-policy-and-roster` | 同步 propose | 提供成员生产者；**没有它面板永远为空**，本 change 串行其后 |
| C-06 `team-member-surface` | 本分支已含（代码在，未归档） | 提供 `MemberView` 与 `MAX_MEMBERS`；十键形状按 C-03 合并后的基线读 |
| C-05 结构化回执 / C-08 失败态 | 本分支已含（代码在，未归档） | 卡片的终态与失败态直接消费它们，MUST NOT 新造状态词 |
| C-07 `agent-team-messaging` | 本分支已含（代码在，未归档） | 打断走宿主既有取消通道；消息输入框不在本 change |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/shell-agent-team-mvp/**` 与 `docs/verification/shell-agent-team-mvp-uat.md`。`src/**`、`shell/**`、`tests/**`、`openspec/specs/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支）：`src/mini_harness/cli/host.py`（`GET /sessions/{id}/team`、`capabilities.agent_team`、`POST /sessions/{id}/cancel` 的子会话分支）、`src/mini_harness/session/host.py`（roster 投影序列化）、`shell/src/core/team.ts`（新增：派生卡片状态）、`shell/src/runtime/*`（取端点）、`shell/src/stores/app.ts`（selector）、`shell/src/components/TeamPanel.tsx`（新增）、`shell/tests/…`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 端点形状：`GET /sessions/{id}/team` 每行恰是十键 + `member` 六字段 + 顶层 `max_members`；`GET /sessions` 十键逐项不变 | `uv run pytest tests/test_cli_host_protocol_surface.py` |
| A2 | 能力协商：`GET /health` 的 `capabilities` 多一个 `agent_team`；`protocol=1`、`features` 两项不变；前端在无该键时不发团队请求、不渲染面板 | `npx vitest run shell/tests/…` |
| A3 | 面板与宿主同源：roster 的名字/preset/状态/`last_seq` 与 `GET /sessions/{root}/team` 逐项相等；不出现壳侧推断的成员 | 壳用例 |
| A4 | 卡片状态：`running` / `idle` / `ended` + 回执 `status` + `stop_reason` 三级派生；`TEAM_BUDGET_EXCEEDED` 显示失败态 | `shell/tests/core/team.test.ts` |
| A5 | 未知词不冒充完成：`stop_reason` 不在词表里时显示「未识别结束原因」，MUST NOT 出现「已完成」 | 同上 |
| A6 | 打开成员：`running` 走 `/events?snapshot=1`、`ended` 走 `/history/events`；composer 只读、不发任何变更请求 | 壳用例 |
| A7 | 打断：点停止后成员 `ended`、无 `running` 残留；根会话的 `POST /cancel` 行为与基线逐帧一致 | `uv run pytest tests/ -k cancel` |
| A8 | 回退与门禁：host 未开 Team → 界面与既有无 Team 形态逐像素同构（快照）；壳门禁（typecheck / vitest / E2E / 边界扫描）全绿 | `scripts/shell-gates.sh` + `npm run typecheck` |

## 回滚

`git revert` 整支 change：端点、能力键、面板与 `core/team.ts` 一起消失；旧壳对旧宿主仍是 `protocol: 1`（它没见过 `agent_team` 键，也不会请求该端点）。没有 durable 格式、没有事件、没有配置迁移。

## 可逆性

**完全可逆**。唯一副作用是一个只读端点与一个能力键的加法；壳的版本兼容按「缺键即不显示」处理，不需要数据迁移。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `name` / `preset` 不进读面九键（C-06 F1），壳要名字须自加加法端点 | measured（`team-member-surface/design.md` §6 F1、`docs/agent-team/02-architecture-and-boundaries.md:87`） |
| 十键 = 九键 + `parent_tool_call_id`（C-03 已合入 C-06 基线） | measured（`team-member-surface/tasks.md` 0.1、`docs/verification/team-member-surface-real-endpoint.md` R4） |
| 壳对未知 `stop_reason` 回落「已完成」 | measured（`shell/src/core/groups.ts:188-200`、`shell/src/core/notify.ts:119`，`7f23008`） |
| `POST /sessions/{id}/cancel` 只认根会话；宿主已有 `cancel_child` | measured（`session/host.py:539-549`、`cli/host.py` 的取消路由） |
| 壳的会话头已按 `model/request` 显示模型 | measured（`openspec/specs/web-shell/spec.md:161`） |
| 轻任务板只能会话派生（账本未触发） | judged（D5 的触发条件未出现；`02` §7、ADR-0073） |

## DSH 对齐

一手出处见 `docs/verification/agent-team-dsh-parity-review.md` §3（`fcc0ad46`）；本 change 不新增 DSH 断言：

- **deferred（mini 设计选择）**：任务板走「会话派生只读」，DSH 走 `TeamTaskSnapshot` 持久任务 DAG；代价是不能自由建任务，触发条件与进入判据在 ADR-0073。
- **simplified**：DSH 的会话层级有面包屑切换器与 hover card 度量，mini 只做 roster 面板 + 打开成员。
- **aligned（方向）**：成员关系是父级目录事实、执行状态读子会话自身——mini 的十键条目 + 活条目三态是这个分工的同一形状。
