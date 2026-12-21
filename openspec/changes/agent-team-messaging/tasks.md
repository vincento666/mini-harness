# agent-team-messaging：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-20）**：propose 已落盘，**未开工**；等 C-06 合入、F1–F4 裁定与人审后再 apply。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [ ] 0.1 C-06 已合入：名字与 roster 投影可用（寻址依赖它）
- [ ] 0.2 F1–F4 裁定落盘（ADR-0071 的读法、两个结果词、完成通知方式）；ADR-0072 状态已转 `accepted`
- [ ] 0.3 归档序复核：本 change 的 delta 在 apply 前一天按当时的 `openspec/specs/{subagent-delegation,goal,memory}/spec.md` 复核一次

## 1. 来源识别与权威（seam ① 回合循环）

- [ ] 1.1 `message_source_of` 认 `agent`：返回含 `from_session_id` / `from_name` 的 dict；未知 kind 仍回落 `user`（判据：agent 载荷原样返回、旧日志不带 `source` 仍读成 user）；先红 → 转绿
- [ ] 1.2 `opened_by_human` 改 `== "user"`：agent 轮 `human_driven == False`、goal 轮仍 False、人轮仍 True（判据：三类各一条）；先红 → 转绿
- [ ] 1.3 权威结果：agent 轮里 `create_goal` / `update_goal`(edit/pause/resume) 返回 `GOAL_AUTHORITY_REQUIRED`、日志无 `goal/updated`；`complete` / `blocked` 不受影响；先红 → 转绿

## 2. 载体与投递（seam ④ 日志 / ⑦ 委派）

- [ ] 2.1 `Inbox` + `deliver_agent_message`：接收方不在跑时只入队、不写日志（判据：入队后接收方日志条数不变）；先红 → 转绿
- [ ] 2.2 轮首落账：接收方轮首把队首消息经**自己的** `run_turn(user_message=…, message_source=agent)` 写入，`turn/start` 在其之前（判据：`source.kind=="agent"`、`from_session_id` 正确、`replay` 逐点相等）；先红 → 转绿
- [ ] 2.3 单写者：接收方日志 `seq` 连续；发送方日志只有自己的 `tool/call` + `tool/result`（判据：不出现跳号/重复；发送方日志无接收方记录）；先红 → 转绿
- [ ] 2.4 轮内到达的消息留队到本轮收尾（判据：工具执行期间接收方日志不新增 `user/message`）；先红 → 转绿
- [ ] 2.5 完成通知：成员收尾给 Lead 发一条 agent 消息（判据：Lead 下一边界可见、`content` 含回执 `summary`）；先红 → 转绿

## 3. 队列、优先权与工具面（seam ② 工具管线 / ⑥ CLI 黑盒）

- [ ] 3.1 人优先：人在跑一轮时两条 agent 消息入队，人的下一条仍按 `QUEUE_DEPTH=1` 放行（判据：人的消息不丢、顺序不变）；先红 → 转绿
- [ ] 3.2 队列满：第 65 条 `send_message` 得到 `TEAM_QUEUE_FULL`（或裁定值），不丢已有消息；先红 → 转绿
- [ ] 3.3 未知目标：不存在的名字/id 返回 `TEAM_TARGET_UNKNOWN`（或裁定值），不写任何日志；先红 → 转绿
- [ ] 3.4 工具面：四个 Team 工具只在 Team preset 出现，普通 preset 的 schema 里没有；普通 subagent 的工具表不变；先红 → 转绿
- [ ] 3.5 证据池：`agent` 来源的消息不进记忆证据（判据：只有 agent 消息时会话的证据校验不通过）；先红 → 转绿
- [ ] 3.6 冻结面：`protocol=1`、九键、无新端点、事件词表快照不变；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/agent-team-messaging-real-endpoint.md`）：真实端点下 Lead + 1 成员互发两条消息、成员收尾通知回 Lead，`replay` 相等；mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/agent-team-messaging-uat.md`；独立代理跑与判决，非实现者；需人的场次先问人）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/agent-team-messaging-mutation.md`）：按 design §5 的七个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（「`message_source_of` 的回落规则」至少进判断类），没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格：`subagent-delegation`（三条 ADDED）、`goal`（一条 MODIFIED + 一条 ADDED）、`memory`（一条 ADDED），`openspec validate --all --strict` 全量重跑；不手改主规格假绿
