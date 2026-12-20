# 验证契约：subagent-live-registration

**日期**：2026-12-18。这是人审的那一页；通过后进入 propose 的对齐复核与 apply。基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线）。

## 目标

让 Web 壳能在子会话**还在跑**的时候就看见它：宿主 `GET /sessions` / `GET /sessions/{id}` 从派发成功那一刻起就返回该子会话，收尾后收敛为 `ended`，且不占根会话配额、不留 `running` 残留。

## 可观察行为

1. 派发成功 → 父轮结束前就能从宿主查到该子会话（seam ⑥）
2. 收尾（正常 / 失败 / 父取消）→ 同一条变 `ended`，列表不重复、无 `running` 残留（seam ⑥/⑦）
3. 根配额 `MAX_SESSIONS = 4` 的语义不变，`protocol` / `features` / `capabilities` 一个字都不变（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：`GET /sessions` 里出现 `status=running`、`parent_session_id`=父、`depth=1`、`title`=任务正文；`GET /sessions/{id}` 与列表逐项相同 |
| 1 | seam ⑦：`on_child_started` 在 `create_task` 之前被调用一次，参数是子 `SessionEnv`、父 `tool_call_id` 与委派任务正文（三参：登记早于 `session/start`，标题只能由任务正文派生；`parent_tool_call_id` 只在进程内持有） |
| 1 | seam ⑥：运行中子会话在列表与详情里的键集合都恰为九键（`session_id`/`title`/`status`/`workspace`/`created_at`/`last_seq`/`turns`/`parent_session_id`/`depth`），不含 `parent_tool_call_id`，`turns == 0`（1.1 不加字段、不承诺进度） |
| 2 | seam ⑦：三路收尾各收到一次 started + 一次 finished（计数相等） |
| 2 | seam ⑥：收尾后同一 `session_id` 只有一条且 `status=ended`；父取消后 `running` 为 0 条，子日志尾部是 `session/end` |
| 3 | seam ⑥：4 个根 + 活子会话时列表条数 > 4、第 5 个 `POST /sessions` 仍 429、`capabilities.max_sessions` 仍 4；`/health` 的 `protocol=1`、`features=["delta","chunks"]`、`capabilities` 仍五键 |
| 3 | seam ⑥：父会话 `/events` 帧序列与基线逐帧相同（子 `session_id` 与子 `session/start` 一次都不出现） |

## 坏法清单（变异种子）

1. 回调放在 `create_task` 之后：子会话已开始但宿主还不知道。
2. `finally` 只移除活条目、不调收尾回调：收尾后列表里查不到 `ended`。
3. `finally` 只调收尾回调、不移除活条目：列表出现 `running` + `ended` 两条，或永远 `running`。
4. 把活子会话塞进 `state.sessions`：`active_session_count` 变 8，第 5 个根会话被误拒（或第 1 个就被误拒）。
5. 列表不做去重：同一 `session_id` 两条。
6. 把 `last_seq` 缓成登记时的快照：运行中两次采样相同，壳看到的进度是死的。
7. `ChildEntry.view()` 多吐 `parent_tool_call_id`：1.1 的读面从九键变十键（判据直接按键集合红）。

## 不验什么

- 运行中子会话的实时流、`/events`、`/history/events`、`/projections/*`（属 `subagent-live-visibility`）。
- 对子会话的 `cancel` / `DELETE`。
- 壳的渲染与会话树（属 Phase 1.2 / 2.3）；本 change 只记 §7 F5 的旧壳中间态。
- 宿主重启后恢复成员关系（R-1 已裁为不做，代价见下）。
- 结构化回执字段（属 `subagent-structured-receipt`）。

## 已裁与实施说明

1. **R-1 已裁（2026-12-18）**：不新增 `subagent/catalog` durable 事实，`protocol` 保持 `1`；已知代价是宿主被硬杀重启后那次运行中的子会话完全不可见，**不作为缺陷验、也不写成通过判据**。
2. **R-2 实施说明**：不验宿主强杀后的收尾，「无孤儿」只覆盖父轮取消 / 子收尾 / 干净退出。
3. **R-3 实施说明**：1.1 不给子会话装 `SessionStream`；1.2 的直播只播 durable。
4. **R-4 实施说明**：1.1 接受旧壳的 `running` 行 + 点开 404 中间态，1.2 修。
