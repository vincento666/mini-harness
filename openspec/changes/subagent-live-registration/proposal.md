# subagent-live-registration：proposal

> 基线 `main@dd45448`。路线出处见 `docs/agent-team-phase0-2026-12-18.md`（Phase 1.1）；结构决策见 ADR-0068。**本 proposal 是草案**：D1/D8 未最终拍板前不进 apply；DSH 对齐复核（一手逐条核对）未做，见 §DSH 对齐末行。

## 术语

- **运行中子会话**：由 `subagent` 派出、已建日志、尚未写 `session/end` 的子会话。
- **活登记表**：宿主进程内存里的一张子会话表（`HostState.children`），**不是**新日志、不是新事件类型、不落盘。
- **根配额**：`MAX_SESSIONS = 4`，只数宿主自己创建的根会话（`HostState.sessions`）。

## Why

子会话现在只在**收尾**时登记，运行期间宿主不认识它：

- `src/mini_harness/tools/subagent.py:252-258` 的 `finally` 才调 `DelegationState.on_child_finished`；`src/mini_harness/session/host.py:194`（`register_child_session`）把条目写成 `status=ended`。
- 因此 `GET /sessions`（`src/mini_harness/cli/host.py:573`）与 `GET /sessions/{id}`（`src/mini_harness/cli/host.py:601`）在子会话运行期间看不到它；壳的 `SubagentDirectory` 只能列已收尾子会话（`shell/src/components/SubagentDirectory.tsx`）。
- 这个行为已被主规格写死两处：`openspec/specs/host-api`「会话列表与状态」（"在收尾时出现"）与 `openspec/specs/subagent-delegation`「Host 视图带父子字段」。不改规格就动实现＝两轴不一致。

Web 壳的会话树因此无法表达「正在跑」。这是 Phase 1 的第一块砖，也是 Team 面板（Phase 2）的前置。

## What Changes

- **回调成对**：`DelegationState` 补 `on_child_started`（与既有 `on_child_finished` 成对，ADR-0068）。`DefaultSubagentPolicy.spawn` 在子日志建好、`create_task` 之前通知宿主；`finally` 里保证「移除活条目 → 登记索引」成对发生。
- **活登记表**：`HostState.children: dict[str, dict[str, object]]`，条目复用 `_session_entry` 形状，另加 `parent_tool_call_id`；`status` 恒为 `running`，`title` 由委派任务正文按既有 `derive_title` 派生，`last_seq` 取该子日志当前值（可能为 `-1`）。
- **读面合并**：`GET /sessions` 与 `GET /sessions/{id}` 依次查「活根会话 → 磁盘索引 → 活子会话」，同一 `session_id` 只出现一次；子会话收尾后由既有 `register_child_session` 写索引并从 `children` 移除。
- **配额口径**：活子会话 MUST NOT 计入 `MAX_SESSIONS`；每父活跃上限仍是 `SubagentPolicy.max_active`（8），深度仍是 `MAX_DEPTH`（1），`ACTIVATION_LIMIT_REACHED` / `DEPTH_EXCEEDED` 结果词不变。`capabilities` 五键与 `protocol: 1` 不动。
- **清理口径**：正常收尾、异常收尾、父轮取消（`asyncio.shield` + `child_cancel`）三条路径走同一个 `finally`；活条目 MUST 在任何登记失败下也被移除，`running` 不得残留。
- **测试**：seam ⑦ 判回调成对与取消路径，seam ⑥ 判运行中可查、配额、父流不变。

## 明确不做

- 不做子会话的只读直播流与壳的会话树/点开查看（`subagent-live-visibility`）。
- 不做结构化回执（`subagent-structured-receipt`）。
- 不做对子会话的 `cancel` / `DELETE`（停止仍只靠父轮取消传播）。
- 不做 `/events`、`/history/events`、`/projections/*` 对**运行中**子会话的支持（1.2 定）。
- 不做宿主重启后的成员关系重建（需新 durable 事实 → 协议 +1，见 §待裁决第 1 条）。
- 不加宿主级子会话总配额（当前上界 4×8=32，不可达，见 design §6）。
- 不改 `turn_loop`、不改 `subagent` 的同步等待与结果形状、不改 `session/start` 字段。

## DSH 对齐（一手，commit `fcc0ad46`）

来源：`packages/subagent/subagent/README.zh.md`（`https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad46/packages/subagent/subagent/README.zh.md`），2026-12-18 取。

- **aligned**：发现走投影而不是"问运行中的对象"——"直接列表读取一个父级投影，因此已完成的本地工作流子级仍可被发现、打开或继续"，且"查询不会激活 Session"；容量"在让出执行前预留"，"资源释放完成后才归还"，"正在停止的 activation 仍计入容量"——对应 mini 的 `delegation.active += 1` / `finally` 里 `-= 1`。
- **simplified**：DSH 把成员关系写成**父日志里的 durable 事实**（"本地创建成功后……都会向父 Session 追加 `subagent/catalog` 事实"，且"目录仅在创建时记录一次成员关系，不携带执行状态"），所以重启后仍可发现；mini 不用新事件，只在进程内登记 → **重启后不可发现**，代价见 §待裁决 1。
- **simplified**：DSH 的 `listDescendants()` 递归读每个可达 Session 并"报告不可读分支而不激活 Agent"；mini 只有一层（`MAX_DEPTH = 1`），只做平表合并。
- **deferred**：DSH 要求"宿主必须在释放根句柄前等待 `drainDescendants([root])`"；mini 无等价物，见 §待裁决 2。
- **无对照（主动加法）**：`parent_tool_call_id` 进会话条目，让壳能把子会话挂回那次 `tool/call`；一手 README 未提 catalog 是否带对应字段。
- **未做**：本文引用均来自一手 README 的转述，**逐条对齐复核（`subagent-live-registration-dsh-review.md`）未做**，是 apply 前的阻塞项（见 `docs/process/devops-loop.md` §0.4）。

## 待裁决（3 条）

见 `docs/agent-team-phase0-2026-12-18.md` §3：① 重启后可发现性要不要付 `protocol +1`；② 宿主退出是否补 `drainDescendants`；③ 子会话是否装 `SessionStream`（属 1.2，但决定 1.1 的登记形状）。
