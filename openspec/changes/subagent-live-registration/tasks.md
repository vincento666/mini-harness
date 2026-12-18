# subagent-live-registration：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**2026-12-18 起按用户指令进入 apply**；proposal 的 DSH 一手对齐复核仍欠（`<change-id>-dsh-review.md`），不因 apply 而视为已做。

## 1. 回调成对（seam ⑦ 委派）

- [x] 1.1 `DelegationState` 加 `on_child_started`；`spawn` 在 `create_task` 之前调用它，参数是子 `SessionEnv` 与父 `tool_call_id`；回调抛异常被吞、派发照常（判据：正常派生一次 → 收到一次回调，父轮结果不变）；先红 → 转绿
- [x] 1.2 `finally` 里按「`drop_child` → `on_child_finished`」顺序成对发生；正常收尾、子会话失败、父轮取消三条路径都各收到一次 started 与一次 finished（判据：两种回调计数相等，且取消路径子日志仍是 ABORTED 收尾）；先红 → 转绿

## 2. 运行中可查（seam ⑥ CLI 黑盒，真实 host 子进程）

- [x] 2.1 `GET /sessions` 在父轮结束前就能列出该子会话：`status == "running"`、`parent_session_id` 是父、`depth == 1`、`title` 是委派任务正文的折叠截断；父轮结束后同一条变 `ended` 且只出现一次；先红 → 转绿
- [x] 2.2 `GET /sessions/{id}` 对运行中子会话返回与列表逐项相同的一条（含 `title`）；`last_seq` 随子日志增长（两次采样不同），且查询本身不写任何记录；先红 → 转绿
- [x] 2.3 反例：未被派发的随机 id 仍是 404 `SESSION_NOT_FOUND`；子会话收尾且索引登记失败时 `running` 不得残留（用坏日志夹具构造）；先红 → 转绿

## 3. 配额、取消与冻结面（seam ⑥）

- [x] 3.1 4 个根会话都在跑、各自带一个活子会话时：`GET /sessions` 条数大于 4、第 5 个 `POST /sessions` 仍是 429 `TOO_MANY_SESSIONS`、`/health` 的 `capabilities.max_sessions` 仍是 4；先红 → 转绿
- [x] 3.2 父会话 `POST /cancel` 后：不残留 `running` 子条目、`ended` 条目在、子日志尾部是 `session/end`；先红 → 转绿
- [x] 3.3 冻结面：父会话 `/events` 帧序列与基线逐帧一致（子 `session_id` 与子 `session/start` 一次都不出现）；`protocol` 仍 `1`、`features` 仍是 `["delta","chunks"]`、`capabilities` 仍五键；独立端点清单不新增路径（同路径错方法仍 405、未知路径仍 route-missing 404）；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/subagent-live-registration-real-endpoint.md`）：**BLOCKED**——本沙箱没有 provider 密钥（`minihns run --provider deepseek` 返回 `DEEPSEEK_API_KEY 未设置或为空`），留给有凭据的场次补跑；mock 全绿不算完成
- [x] 4.2 UAT 验收（记录 `docs/verification/subagent-live-registration-uat.md`，独立代理跑与独立判决）：**PASS**——S1–S4 共 12 项观察全符，无 ISSUES / BLOCKED，0 个人专场次
- [x] 4.3 变异测试一轮（记录 `docs/verification/subagent-live-registration-mutation.md`）：按 design §5 的六个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [x] 4.4 Learning Gate：本轮教训并入 `docs/lessons.md` 的 L-181（采样窗口 + 跨来源去重判据）与 L-193（`create_task` 前后的等价改法是 dud）；收件箱已 15 条，不新增条目，避免超限
