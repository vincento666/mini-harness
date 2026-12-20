# subagent-live-control：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-20）**：propose 已落盘，**未开工**；等 proposal / design / specs 人审 + F1 / F2 / F4 / F5 裁定后再 apply。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑：本 change `validate subagent-live-control --strict` = **valid**；`validate --all --strict` 仓库全量仍是 **9 passed / 31 failed**（既有规格的 >500 字与占位 Purpose 警告，非本 change 引入）。归档时 sync delta 进主规格后，需在有 CLI 的环境重跑 `--all --strict` 全绿，**不手改主规格假绿**。

## 1. 取消句柄（seam ⑦ 委派）

- [x] 1.1 `DelegationState.on_child_started` 加第四参（子会话的 `asyncio.Event`），`spawn` 把 `child_cancel` 一起交出去（判据：起跑回调收到的句柄被 `set()` 一次后，子日志最后一条是 `session/end` 且 `stop_reason == "ABORTED"`；回调仍只来一次）；先红 → 转绿
- [x] 1.2 宿主侧登记：`ChildEntry.cancel` + `register_child_started` 收第五参并写入条目（判据：登记完成那一刻起，从 `state.children[sid]` 取到的句柄就是子会话在等的那个；`view()` 仍是九键、不含 `cancel`）；先红 → 转绿
- [x] 1.3 父结果不带回执：`stop_reason == "ABORTED"` 时 `tool/result` 没有 `subagent` 键（判据：`payload` 键集合不含 `subagent`、`outcome == "OK"`、`content` 含 `（ABORTED）`；成功委派的八键回执逐字不变）；先红 → 转绿

## 2. 宿主取消通道（seam ⑥ CLI 黑盒，真实 host 子进程）

- [x] 2.1 `POST /sessions/{child}/cancel` 命中活子会话 → `set()` + `202 {"cancelled": true}`，**不等**子日志闭合（判据：慢 fixture 下响应先回、子日志后闭合；响应体恰为 `{"cancelled": true}`、无新字段）；先红 → 转绿
- [x] 2.2 收尾收敛：取消后 `GET /sessions` 里该 `session_id` 只有一条且 `status == "ended"`、无 `running` 残留；子日志尾是 `session/end(ABORTED)`；索引条目 `parent_session_id` 仍是父、`depth == 1`；先红 → 转绿
- [x] 2.3 父轮不取消：取消子会话后父 `turn/end.stop_reason == "MODEL_COMPLETED"`、父日志没有 `error/abort`、父会话还能继续 `POST /messages` 跑下一轮；先红 → 转绿
- [x] 2.4 三态：运行中子 `202`、已收尾子 `200 {"cancelled": false}`、空闲根 `200 {"cancelled": false}`（现状不变）、未知 id `404 SESSION_NOT_FOUND`；先红 → 转绿

## 3. 边界与冻结面（seam ⑥ / ⑦）

- [x] 3.1 派发后立刻取消（子会话还没写出 `session/start`）：子日志仍闭合（`session/start` … `session/end(ABORTED)`）、列表无 `running` 残留、`on_child_started` 与 `on_child_finished` 计数相等；先红 → 转绿
- [x] 3.2 重复取消同一个子会话：仍命中活条目则 `202`、已收尾则 `200 {"cancelled": false}`，两者都不多写记录（子日志恰一条 `error/abort` 与 `session/end`）；先红 → 转绿
- [x] 3.3 冻结面：`protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、`capabilities` 仍五键、`GET /sessions` 九键、独立端点清单不新增路径、父 SSE 帧序列与基线逐帧一致（复用既有判据，零改动）；先红 → 转绿
- [x] 3.4 普通 subagent 零回归：不调取消时，成功 / 失败 / 派发前失败三类委派的 `tool/result` 与三段文本逐字不变，父子日志形状与基线一致；先红 → 转绿

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/subagent-live-control-real-endpoint.md`）：接真实端点跑一次「父派一个子会话 → 宿主取消它 → 父轮正常跑完、子日志 `ABORTED` 闭合」；mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/subagent-live-control-uat.md`，实现阶段落盘；独立代理跑与独立判决，非实现者；需人的场次先问人。场次骨架作为独立后续素材，不随本 propose 提交）
- [x] 4.3 变异测试一轮（记录 `docs/verification/subagent-live-control-mutation.md`）：按 design §5 的八个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [x] 4.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（design §8 第 2 条「`ABORTED` → `OK` 的语义欠账」至少要进判断类），没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格：`openspec/specs/host-api`（「取消只结束当前轮」MODIFIED + 四条 ADDED）与 `openspec/specs/subagent-delegation`（两条 ADDED）；本 change 本身在 `openspec 2.4.1` 下 `validate --strict` 已是 valid，但 `--all --strict` 全量仍红（既有规格的 >500 字警告与占位 Purpose），归档时要在能跑 CLI 的环境把 sync 后的全量重跑到全绿；在那之前**不手改主规格**
