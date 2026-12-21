# subagent-live-registration：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21，归档三缺项补齐后）**：1–3 已实施且 mock 判据绿；`-dsh-review.md` / `-code-review.md` / `-real-endpoint.md` 三份记录均已落盘并带「按 `cc714f1` 重核」；**4.1 真实端点已 PASS（2026-12-21 补跑）**；**4.2 观察表已按 `evidence/subagent-live-registration-uat@afe73fc` 回填（4 场 mock 全 PASS）**；**4.5 主规格已 sync**——`openspec/specs/host-api/spec.md` 已含「派发成功即登记」「活登记不占配额」「收尾清理」与「父 SSE 只镜像父日志」，`npx -y @fission-ai/openspec@2.4.1 validate --all --strict` 由 13 passed / 32 failed 变为 **14 passed / 31 failed（45 items）**，失败项集合逐项相同（1.1 自身由失败转通过，无新增失败）；change 目录仍在 `changes/`，移入 `archive/` 留给合入步骤（临时副本实跑 `archive` 报「Specs already in sync」，即 sync 幂等）。

## 1. 回调成对（seam ⑦ 委派）

- [x] 1.1 `DelegationState` 加 `on_child_started`；`spawn` 在 `create_task` 之前调用它，参数是子 `SessionEnv`、父 `tool_call_id` 与委派任务正文（活登记表要用它派生标题，见 design §4）；回调抛异常被吞、派发照常（判据：正常派生一次 → 收到一次回调，父轮结果不变）；先红 → 转绿
- [x] 1.2 `finally` 里按「`drop_child` → `on_child_finished`」顺序成对发生；正常收尾、子会话失败、父轮取消三条路径都各收到一次 started 与一次 finished（判据：两种回调计数相等，且取消路径子日志仍是 ABORTED 收尾）；先红 → 转绿

## 2. 运行中可查（seam ⑥ CLI 黑盒，真实 host 子进程）

- [x] 2.1 `GET /sessions` 在父轮结束前就能列出该子会话：`status == "running"`、`parent_session_id` 是父、`depth == 1`、`title` 是委派任务正文的折叠截断；父轮结束后同一条变 `ended` 且只出现一次；先红 → 转绿
- [x] 2.2 `GET /sessions/{id}` 对运行中子会话返回与列表逐项相同的一条（含 `title`）；`last_seq` 随子日志增长（两次采样不同），且查询本身不写任何记录；先红 → 转绿
- [x] 2.3 反例：未被派发的随机 id 仍是 404 `SESSION_NOT_FOUND`；子会话收尾且索引登记失败时 `running` 不得残留（用坏日志夹具构造）；先红 → 转绿
- [x] 2.4 冻结读面：运行中子会话的列表条目与详情条目**恰为九键**、不含 `parent_tool_call_id`、`turns == 0`（1.1 不加字段，字段形状留 1.2）；先红 → 转绿

## 3. 配额、取消与冻结面（seam ⑥）

- [x] 3.1 4 个根会话都在跑、各自带一个活子会话时：`GET /sessions` 条数大于 4、第 5 个 `POST /sessions` 仍是 429 `TOO_MANY_SESSIONS`、`/health` 的 `capabilities.max_sessions` 仍是 4；先红 → 转绿
- [x] 3.2 父会话 `POST /cancel` 后：不残留 `running` 子条目、`ended` 条目在、子日志尾部是 `session/end`；先红 → 转绿
- [x] 3.3 冻结面：父会话 `/events` 帧序列与基线逐帧一致（子 `session_id` 与子 `session/start` 一次都不出现）；`protocol` 仍 `1`、`features` 仍是 `["delta","chunks"]`、`capabilities` 仍五键；独立端点清单不新增路径（同路径错方法仍 405、未知路径仍 route-missing 404）；先红 → 转绿（既有判据复用，零改动）

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/subagent-live-registration-real-endpoint.md`）：接真实端点跑一次「父派一个子会话，运行中查到、收尾后收敛」；mock 全绿不算完成。**2026-12-21 由 C-09 补跑：DeepSeek 真实端点 PASS**——脚本退出码 0 + R1–R3 十五项判据全 PASS（原文与证据 JSON 在该记录里）
- [x] 4.2 UAT 验收（记录 `docs/verification/subagent-live-registration-uat.md`，独立代理跑与独立判决，非实现者；需人的场次先问人）。**2026-12-21 回填**：4 场 mock（S1–S4）由独立代理跑并判 PASS，读数与证据副本按 `evidence/subagent-live-registration-uat@afe73fc` 落进观察表；4.1 已由 C-09 改判 PASS，原「总判决 BLOCKED」的唯一成因消失；未覆盖的场次（重启不伪造 `running`、查询不写日志的 UAT 场次）在表里记「未验证（场次缺口）」。
- [x] 4.3 变异测试一轮（记录 `docs/verification/subagent-live-registration-mutation.md`）：按 design §5 的七个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [x] 4.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [x] 4.5 归档时 sync delta 进主规格：`openspec/specs/host-api/spec.md` 已按 delta 同步（「会话列表与状态」补三处来源 / 同一 id 只出现一次 / 派发成功即出现 / 父 SSE 只镜像父日志；新增「运行中子会话的活登记」「活登记不占根会话配额」「子会话收尾的清理」三条与九个 Scenario）；`npx -y @fission-ai/openspec@2.4.1 validate --all --strict` = **14 passed / 31 failed（45 items）**，失败项集合与基线（13 / 32）逐项相同、无新增；临时副本实跑 `archive` 报「Specs already in sync」。1.2 的 delta 同步了同一条父 SSE 措辞与 Scenario，避免它归档时把主规格回滚成旧措辞。
