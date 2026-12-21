# agent-team-policy-and-roster（C-10）tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：0.1–0.3、1.1–1.4、2.1–2.5、3.1–3.5 已实现；4.1 真实端点与 4.3 变异见 `docs/verification/`；4.2 UAT 待独立代理；4.4 Learning Gate 因收件箱满 15 条未落盘；4.5 归档未做。

## 0. 开工前置

- [x] 0.1 基线对齐：`exp/agent-team-0.1.5@65fd9d98` 已含 C-06（`bc98637`）/ C-07（`4214327`）/ C-08（`3395a10`）；`MAX_MEMBERS`、`[team] enabled`、`Inbox` 与四个 Team 工具都在
- [x] 0.2 F1–F4 裁定落盘（见 design §6）：F1 新增 `TEAM_NAME_TAKEN`；F2 v1 无定时回收；F3 存活在既有回合循环；F4 `team_stop` 等收尾
- [x] 0.3 C-06 的 UAT 三场（U1 的 `idle`、U3、U4）已在本 change 的 UAT 骨架里，C-06 不重复跑

## 1. 创建面与两处接线（seam ⑦ 委派）

- [x] 1.1 `team_spawn` 工具定义 + `preset` 白名单（判据：普通会话工具表里没有它；Team 会话里有；`preset` 走既有 `[subagent]` 白名单）
- [x] 1.2 建成员：`GET /sessions` 立刻 `running` / `depth=1` / 父是 Lead（同一条目十键不变）
- [x] 1.3 **接住风险①**：spawn 前 roster 查重 + 消费 `register_child_started` 的返回值（重名 → `TEAM_NAME_TAKEN`、无新子日志、无 `running` 残留；登记返回假的兜底同样回滚）
- [x] 1.4 **接住风险②**：`MAX_MEMBERS` 成为产品消费者（`DefaultSubagentPolicy.max_active` 默认取它；改上限时第 3 个被拒；第 9 个 `ACTIVATION_LIMIT_REACHED`；`list_agents` 的 `max_members` 同源）

## 2. 存活与回收（seam ① 回合循环）

- [x] 2.1 成员轮收尾后停在 `idle`（条目仍在、末条 `turn/end`、`turns` 不增）
- [x] 2.2 轮边界阻塞等消息并唤醒（消息在 `turn/start` 之后落账、`turns` +1、来源 `agent`）
- [x] 2.3 预算词不被吞（`TEAM_BUDGET_EXCEEDED` 收尾后不再开轮、同词 `session/end`）
- [x] 2.4 `team_stop`：取消 + 等收尾（返回时已 `ended`、无 `running` 残留；未知目标 `TEAM_TARGET_UNKNOWN`）
- [x] 2.5 根会话收尾回收 roster（两个 idle 成员都 `ended`；三条路径，无定时器）

## 3. 边界与冻结面（seam ② 工具管线 / ⑥ 黑盒）

- [x] 3.1 plan 拦截 `team_spawn` / `team_stop`（`DENIED_BY_PLAN` + 「计划模式：」前缀 + 无子日志）
- [x] 3.2 成员不能建成员（成员调 `team_spawn` → `DEPTH_EXCEEDED`）
- [x] 3.3 审批门仍不可用、无 `ask_user`（既有 `test_a_child_approval_is_unavailable` 覆盖同一组合路径；本 change 未加放行开关）
- [x] 3.4 冻结面：`protocol=1`、`GET /sessions` 十键、事件词表无新增 durable 类型（复用既有判据）
- [x] 3.5 普通 subagent 零回归（`tests/test_subagent.py`、`tests/test_team_messaging.py` 逐项通过）

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/agent-team-policy-and-roster-real-endpoint.md`）：真实端点下建成员、观察 `running → idle`、再 `team_stop` 到 `ended`
- [ ] 4.2 UAT 验收（记录 `docs/verification/agent-team-policy-and-roster-uat.md`；独立代理跑与判决，非实现者）
- [x] 4.3 变异测试一轮（记录 `docs/verification/agent-team-policy-and-roster-mutation.md`）：design §5 的八个种子逐个改坏
- [ ] 4.4 Learning Gate：两条候选（「`bool` 被丢弃」「常量无消费者」）已识别，但 `docs/lessons.md` 收件箱恰好 15/15、全文 260/260 行，按预算规则必须先消化再入；留给归档前的 digest，不静默超限
- [ ] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation` / `assistant-tools`），并把 `team` 并进「配置文件只承载设置类字段」的允许键表；`openspec validate --all --strict` 全量重跑
