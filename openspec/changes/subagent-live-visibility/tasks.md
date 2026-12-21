# subagent-live-visibility：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21，4.1 补跑后）**：1–3 已实施且 mock 判据绿（壳侧 vitest 有 1 条环境失败）；4.1 真实端点 **PASS**；4.3 / 4.4 / 4.5 / 4.6 完成；4.2 UAT 观察表已填满但仍有「场次缺口」子项——**本 change 尚不具备归档条件**（4.2 的 `turns` 跨轮增长子项未验证）。
>
> **前置**：1.1 `subagent-live-registration` 必须先归档（本 delta 里「运行中子会话的活登记」是对 1.1 那条 ADDED 要求的 MODIFY，主规格里还没有它时 `openspec validate` 会报「要求不存在」）。归档顺序在 tasks 4.6 里点名。

## 1. 子会话直播面（seam ⑥ CLI 黑盒）

- [x] 1.1 `GET /sessions/{id}/events` 对运行中子会话返回 200，首帧（`?snapshot=1`）`status` 是 `running`、`last_seq` 与列表一致，随后送 `id == data.seq` 的 durable 帧（判据：慢子会话在跑时连流，收到子会话的 `session/start` 与至少一条后续记录）；先红 → 转绿
- [x] 1.2 这条流**没有** `model/delta` / `reasoning/delta` / `assistant/chunk` 帧，子日志里也没有 `assistant/chunk`（判据：整条流的 `event` 集合是 durable 类型子集）；先红 → 转绿
- [x] 1.3 收尾收口：子会话写完 `session/end` 后流以 `stream/end{reason:"session_ended"}` 结束；随后同 id `/events` 是 404、`/history/events?from=0` 能读全量（判据：收尾前后两次请求的状态码与帧尾）；先红 → 转绿
- [x] 1.4 边界：未知 id 仍 404；运行中子会话的 `/history/events` 与 `/projections/*` 仍 404 `SESSION_NOT_FOUND`；子日志写坏时流以 `stream/end{reason:"error",code:"LOG_UNREADABLE"}` 结束（判据：三种路径各自的码）；先红 → 转绿
- [x] 1.5 查询不写：连流前后子日志字节相同、`last_seq` 只因写入方增长、`protocol` 仍是 `1`（判据：字节相等 + health 三元不动）；先红 → 转绿

## 2. 进度量（seam ⑥）

- [x] 2.1 运行中子会话的 `turns` 现算：两次采样随子日志 `turn/start` 增长，且等于条数（判据：值相等而不是「大于 0」）；先红 → 转绿（替换 1.1 的 `turns == 0` 判据）
- [x] 2.2 已收尾子会话的 `turns` 与运行中口径一致（同一日志同一算法，不清零）；先红 → 转绿
- [x] 2.3 **UAT 观察项 O1**：同一子会话的 `created_at` 在 `running` → `ended` 之间 MUST NOT 变值（统一取子日志首条记录的 `ts`，活条目与索引登记同源）；判据：运行中采样一次、收尾后再采样一次，两次相等（先红：现实现活条目用 `datetime.now()`、索引读 `records[0].ts`，实测漂移约 3.5 ms）

## 3. 壳（seam ⑥ 黑盒；不新增缝）

- [x] 3.1 打开运行中子会话走直播：请求 `/events?snapshot=1`（不是 `/history/events`），画布出现子会话记录，composer 只读，不发 `POST /messages` / `POST /resume`；先红 → 转绿
- [x] 3.2 子会话收尾后同一条目变 `ended`、点开回落只读回放（`/history/events`），不再有 1.1 的「`running` 行点开 404」中间态；先红 → 转绿
- [x] 3.3 侧栏父子关系：父会话行下有它的子会话行（一层），子行不进工作区分组；先红 → 转绿

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/subagent-live-visibility-real-endpoint.md`）：接真实端点跑一次「父派子、运行中打开子会话看它写、收尾收敛」；mock 全绿不算完成（本机缺 key 时标 BLOCKED，等用户给）
  - 2026-12-21：**PASS**——OpenRouter `qwen/qwen4-35b-a3b`，父 `f365ff0d…` 派子 `104ceb65…`，七条判据 C1–C7 全过（`/events?snapshot=1` 200、snapshot `running/last_seq=6`、后续帧 `7…15` 无缺口、`stream/end{session_ended}` 后 404、history 16/16、`turns=1` 与 `turn/start=1` 一致、查询前后字节不变）。未验证项（`LOG_UNREADABLE`、运行中 `/history` 与 `/projections` 404、`turns` 跨轮增长、裸 `/events`、壳侧 UAT）已在文档 §4 明列，不推定。
- [ ] 4.2 UAT 验收（记录 `docs/verification/subagent-live-visibility-uat.md`，独立代理跑与独立判决，非实现者；场次骨架已随 propose 落盘）
  - 2026-12-21：观察表**已填满**（U1 / U5 独立代理判决 PASS；U2 / U3 / U4 / U6 按同一轮证据 `u1-u5.json` 读数回填，判决栏注明「非该场单独委派判决」）。**仍不整条勾选**：U3 的「`turns` 单调增长」子项**未验证（场次缺口）**；4.1 真实端点已于 2026-12-21 改判 **PASS**，不构成阻塞。
- [x] 4.3 变异测试一轮（`docs/verification/subagent-live-visibility-mutation.md`）：M1–M7 逐个改坏，6 个被杀、1 个 dud（与 M3 同轴），还原后复跑基线
- [x] 4.4 Learning Gate：两条判断折进既有条目（L-187 收口类判据、L-189 同一派生量同一算法），收件箱 15/15、全文 260/260，`scripts/check-lessons.py` EXIT=0
- [x] 4.5 DSH 对齐复核（`docs/verification/subagent-live-visibility-dsh-review.md`）：catalog/descriptor 形状、activity 是观察值、收尾后语义、`turns` 现算、壳嵌套与打开五面逐条对一手源码；结论 `aligned ×1 + simplified ×4 + deferred ×1`
- [x] 4.6 归档时 sync delta 进主规格：**先**确认 1.1 已 sync（`openspec/specs/host-api` 有「运行中子会话的活登记」），再 sync 本 change 的两条 MODIFY；`openspec validate --all --strict` 全绿后归档；本机无 `openspec` CLI 时不得手改主规格假绿
  - 2026-12-21：**已 sync**（`npx -y @fission-ai/openspec@2.4.1`）。`openspec/specs/host-api/spec.md` 的三条 MODIFIED 已按 delta 落地：事件流补「运行中子会话」整段与四个 Scenario（直播 / 无增量帧 / `stream/end` 收口 / 查询不激活不写）；会话列表补 `turns` 现算与子会话 `created_at` 同源两段与两个 Scenario；活登记把 `turns` 恒 `0` 改为现算口径、`parent_tool_call_id` 去掉「等 1.2 再定」。`validate --all --strict` 由 **17 passed / 32 failed（49 items）** 变 **18 passed / 31 failed（49 items）**，失败集合逐项比对只少一行 `change/subagent-live-visibility`（本 change 由失败转通过），**无新增失败**。1.1 的 delta 同步补上本 change 的两段与两个 Scenario（防它归档时回滚），改后 1.1 的 MODIFIED / ADDED 块与主规格逐字相等。归档模拟（临时副本）：`archive subagent-live-visibility --yes` 报「Specs already in sync; no files changed」、`archive subagent-live-registration --yes` 同样「already in sync」，两次后主规格与本 head 逐字节相同——**单独归档不回滚**。change 目录仍在 `changes/`，移入 `archive/` 留给合入步骤。

## 切片 → 提交对照（2026-12-19 回填）

| 切片 | 提交 |
| --- | --- |
| 1.2 无增量帧（含 O2 骨架修正） | `d39a012d` |
| 1.3 收尾收口 | `c3ee3294` |
| 1.4 四条边界 | `35ed595c` |
| 1.5 查询不写 | `62aa933a`（同一文件内，与 2.1 判据一同落地） |

## UAT 观测项（2026-12-19，独立代理提出，暂不处理）

- **R3**：打开子会话时壳会请求 `/api/commands?session_id=<child>` 并拿到 `404`。不影响阅读（命令清单与子会话无关），但会多一条失败请求；等壳侧把该请求限定在根会话时再修。
- **R5**：`stream/end{reason:"error", code:"LOG_UNREADABLE"}` 这条路径在 UAT 里**未被独立复现**（只有单测覆盖），记备查；真实端点场次（4.1）一并看。
- 两条都**不改判据**：R3 属壳的请求范围，R5 属证据缺口。
