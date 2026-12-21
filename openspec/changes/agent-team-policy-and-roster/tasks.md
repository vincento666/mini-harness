# agent-team-policy-and-roster（C-10）tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：propose 已落盘，**未开工**；等 C-06/C-07/C-08 合入、F1–F4 裁定。

## 0. 开工前置

- [ ] 0.1 基线对齐：C-06（`bc98637`）、C-07（`4214327`）、C-08（`3395a10`）已合入同一基线；`MAX_MEMBERS`、`[team] enabled`、`Inbox` 与四个 Team 工具都在。按当时的 `openspec/specs/subagent-delegation/spec.md` 复核本 delta（C-06 的四条 ADDED 已 sync 的话，本 change 只加消费者侧）
- [ ] 0.2 F1–F4 裁定落盘（**F2「idle 是否自动回收」是 `03` §7 的开放问题 2，必须人裁**）；未裁定的不进入 apply
- [ ] 0.3 确认 C-06 的 UAT 三场（U1 的 `idle`、U3、U4）已转进本 change 的 UAT 骨架，C-06 不重复跑

## 1. 创建面与两处接线（seam ⑦ 委派）

- [ ] 1.1 `team_spawn` 工具定义 + `preset` 枚举（判据：普通会话工具表里没有它；Team 会话里 `preset` 的枚举恰是白名单）；先红 → 转绿
- [ ] 1.2 建成员：`GET /sessions` 立刻 `running` / `depth=1` / 父是 Lead（判据：三条字段一起断言）；先红 → 转绿
- [ ] 1.3 **接住风险①**：spawn 前 roster 查重 + 消费 `register_child_started` 的返回值（判据：重名 → `TEAM_NAME_TAKEN`、无新子日志、无 `running` 残留；登记返回假的兜底路径同样收尾）；先红 → 转绿
- [ ] 1.4 **接住风险②**：`MAX_MEMBERS` 成为产品消费者（判据：改常量为 2 时第 3 个被拒；第 9 个仍是 `ACTIVATION_LIMIT_REACHED`；两套入口共用额度）；先红 → 转绿

## 2. 存活与回收（seam ① 回合循环）

- [ ] 2.1 成员轮收尾后停在 `idle`（判据：`status == "idle"`、条目仍在、末条 `turn/end`、`turns` 不增）；先红 → 转绿
- [ ] 2.2 轮边界阻塞等消息并唤醒（判据：给 `idle` 成员发消息后开新轮、`turns` +1、消息在 `turn/start` 之后落账）；先红 → 转绿
- [ ] 2.3 预算词不被吞（判据：`TEAM_BUDGET_EXCEEDED` 收尾后不再开轮、同词 `session/end`）；先红 → 转绿
- [ ] 2.4 `team_stop`：取消 + 等收尾（判据：返回时该成员已 `ended`、无 `running` 残留；未知目标 `TEAM_TARGET_UNKNOWN`）；先红 → 转绿
- [ ] 2.5 根会话收尾回收 roster（判据：带 2 个 `idle` 成员的 Lead 收尾后两个都 `ended`、无新增记录证明无定时器参与）；先红 → 转绿

## 3. 边界与冻结面（seam ② 工具管线 / ⑥ 黑盒）

- [ ] 3.1 plan 拦截 `team_spawn` / `team_stop`（判据：`DENIED_BY_PLAN` + 「计划模式：」前缀 + 无子日志；`exit_plan_mode` 不受影响）；先红 → 转绿
- [ ] 3.2 成员不能建成员（判据：成员调 `team_spawn` → `DEPTH_EXCEEDED`）；先红 → 转绿
- [ ] 3.3 审批门仍不可用、无 `ask_user`（判据：成员工具表与 `turn/start` 的审批事实；`approval=auto` 不放大沙箱）；先红 → 转绿
- [ ] 3.4 冻结面：`protocol=1`、`GET /sessions` 十键、事件词表无新增 durable 类型、`features` 两项（复用既有判据）；先红 → 转绿
- [ ] 3.5 普通 subagent 零回归（判据：三类路径的 `tool/result` 与文本逐字不变）；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/agent-team-policy-and-roster-real-endpoint.md`）：真实端点下跑「Lead 建两个带名字的成员 → 查 roster 三态（running / idle / ended）→ 其中一个收尾后 roster 只剩一个活成员 → `team_stop` 另一个」；**并回填 C-06 转来的 U1 `idle` / U3 命名查重 / U4 额度三场**，mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/agent-team-policy-and-roster-uat.md`；独立代理跑与判决，非实现者；需人的场次先问人）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/agent-team-policy-and-roster-mutation.md`）：按 design §5 的八个种子逐个改坏，确认每个都至少被一条判据杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（「`bool` 被丢弃」与「常量无消费者」两条至少要进判断类），没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation` / `assistant-tools`），并把 `team` 并进「配置文件只承载设置类字段」的允许键表；`openspec validate --all --strict` 全量重跑
