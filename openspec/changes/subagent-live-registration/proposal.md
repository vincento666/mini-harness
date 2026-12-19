# subagent-live-registration：proposal

> 基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线；实验分支自该提交切出，不走 `main@dd45448`）。路线出处见 `docs/agent-team-phase0-2026-12-18.md`（Phase 1.1）；结构决策见 ADR-0071（**status: accepted**）。**状态（2026-12-18）**：R-1 已裁（见 §已知代价）；DSH 一手对齐复核已落盘 `docs/verification/subagent-live-registration-dsh-review.md`；`parent_tool_call_id` 按「进程内持有」降级——1.1 的 HTTP 读面仍是九键，直播面再暴露（§What Changes 与 delta spec 同口径）。

## 术语

- **运行中子会话**：由 `subagent` 派出、已建日志、尚未写 `session/end` 的子会话。
- **活登记表**：宿主进程内存里的一张子会话表（`HostState.children`），**不是**新日志、不是新事件类型、不落盘。
- **根配额**：`MAX_SESSIONS = 4`，只数宿主自己创建的根会话（`HostState.sessions`）。

## Why

子会话现在只在**收尾**时登记，运行期间宿主不认识它：

- `src/mini_harness/tools/subagent.py:254-260` 的 `finally` 才调 `DelegationState.on_child_finished`；`src/mini_harness/session/host.py:253`（`register_child_session`）把条目写成 `status=ended`。
- 因此 `GET /sessions`（`src/mini_harness/cli/host.py:599`）与 `GET /sessions/{id}`（`src/mini_harness/cli/host.py:635`）在子会话运行期间看不到它；壳的 `SubagentDirectory` 只能列已收尾子会话（`shell/src/components/SubagentDirectory.tsx`）。
- 这个行为已被主规格写死两处：`openspec/specs/host-api`「会话列表与状态」（`spec.md:195`，"在收尾时出现"）与 `openspec/specs/subagent-delegation`「Host 视图带父子字段」（`spec.md:77`）。不改规格就动实现＝两轴不一致。

Web 壳的会话树因此无法表达「正在跑」。这是 Phase 1 的第一块砖，也是 Team 面板（Phase 2）的前置。

## What Changes

- **回调成对**：`DelegationState` 补 `on_child_started`（与既有 `on_child_finished` 成对，ADR-0071）。`DefaultSubagentPolicy.spawn` 在子日志建好、`create_task` 之前通知宿主；`finally` 里保证「移除活条目 → 登记索引」成对发生。
- **活登记表**：`HostState.children: dict[str, ChildEntry]`，条目复用 `_session_entry` 的**九键**形状（`session_id` / `title` / `status` / `workspace` / `created_at` / `last_seq` / `turns` / `parent_session_id` / `depth`）；`status` 恒为 `running`，`turns` 恒为 `0`（1.1 不承诺进度，1.2 再定），`title` 由委派任务正文按既有 `derive_title` 派生，`last_seq` 取该子日志当前值（可能为 `-1`）。`parent_tool_call_id` **只在进程内**留在 `ChildEntry` 上，**1.1 的 `GET /sessions` 与 `GET /sessions/{id}` 不加该字段**（不新增键）；到 1.2 直播面再暴露给客户端。
- **读面合并**：`GET /sessions` 与 `GET /sessions/{id}` 依次查「活根会话 → 磁盘索引 → 活子会话」，同一 `session_id` 只出现一次；子会话收尾后由既有 `register_child_session` 写索引并从 `children` 移除。
- **配额口径**：活子会话 MUST NOT 计入 `MAX_SESSIONS`；每父活跃上限仍是 `SubagentPolicy.max_active`（8），深度仍是 `MAX_DEPTH`（1），`ACTIVATION_LIMIT_REACHED` / `DEPTH_EXCEEDED` 结果词不变。`capabilities` 五键与 `protocol: 1` 不动。
- **清理口径**：正常收尾、异常收尾、父轮取消（`asyncio.shield` + `child_cancel`）三条路径走同一个 `finally`；活条目 MUST 在任何登记失败下也被移除，`running` 不得残留。
- **测试**：seam ⑦ 判回调成对与取消路径，seam ⑥ 判运行中可查、配额、父流不变。

## 明确不做

- 不做子会话的只读直播流与壳的会话树/点开查看（`subagent-live-visibility`）。
- 不做结构化回执（`subagent-structured-receipt`）。
- 不做对子会话的 `cancel` / `DELETE`（停止仍只靠父轮取消传播）。
- 不做 `/events`、`/history/events`、`/projections/*` 对**运行中**子会话的支持（1.2 定）。
- 不在 1.1 的会话读面新增任何字段：`parent_tool_call_id` 不进列表、不进详情（`protocol: 1` 的九键形状不动），直播面到 1.2 再暴露。
- 不做宿主重启后的成员关系重建（需新 durable 事实 → 协议 +1，见 §已知代价）。
- 不加宿主级子会话总配额（当前上界 4×8=32，不可达，见 design §6）。
- 不改 `turn_loop`、不改 `subagent` 的同步等待与结果形状、不改 `session/start` 字段。

## DSH 对齐（一手，commit `fcc0ad46`）

来源：`packages/subagent/subagent/README.zh.md`（`https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad46/packages/subagent/subagent/README.zh.md`），2026-12-18 取。

- **aligned**：发现走投影而不是"问运行中的对象"——"直接列表读取一个父级投影，因此已完成的本地工作流子级仍可被发现、打开或继续"，且"查询不会激活 Session"；容量"在让出执行前预留"，"资源释放完成后才归还"，"正在停止的 activation 仍计入容量"——对应 mini 的 `delegation.active += 1` / `finally` 里 `-= 1`。
- **simplified**：DSH 把成员关系写成**父日志里的 durable 事实**（"本地创建成功后……都会向父 Session 追加 `subagent/catalog` 事实"，且"目录仅在创建时记录一次成员关系，不携带执行状态"），所以重启后仍可发现；mini 不用新事件，只在进程内登记 → **重启后不可发现**，这条代价已裁（见 §已知代价）。
- **simplified**：DSH 的 `listDescendants()` 递归读每个可达 Session 并"报告不可读分支而不激活 Agent"；mini 只有一层（`MAX_DEPTH = 1`），只做平表合并。
- **deferred**：DSH 要求"宿主必须在释放根句柄前等待 `drainDescendants([root])`"；mini 无等价物，见 §实施说明。
- **无对照（主动加法）**：`ChildEntry` 在进程内多持一个 `parent_tool_call_id`，让 1.2 的直播面能把子会话挂回那次 `tool/call`；一手 README 的 catalog 载荷清单（v0–v3：`mode` 与子级名称）未载该字段，故不作「已对齐」记账。**1.1 不把它写进 HTTP 读面**（九键不变），字段形状等 1.2 定。
- **已复核**：`docs/verification/subagent-live-registration-dsh-review.md` 按十项逐条对上一手 README（`packages/subagent/subagent/README.zh.md` @ `fcc0ad46`），结论只用 `aligned / simplified / deferred`；apply 前置项已消除。

## 已知代价与实施说明

**已知代价（R-1，2026-12-18 已裁）**：运行中子会话只登记在宿主进程内存里，不新增 `subagent/catalog` durable 事实，`protocol` 保持 `1`。宿主被硬杀时正在跑的子会话日志尾部不闭合，重启后既不在 `index` 也不在内存 → **那次子会话在宿主里完全不可见**（列表与详情都没有）。这是刻意的边界，不写成 bug；再议条件见 `docs/agent-team-phase0-2026-12-18.md` §3 R-1。

**实施说明（不是裁决项，apply 时按此写）**：① R-2：宿主退出没有 `drainDescendants` 等价物，「无孤儿」只覆盖父轮取消 / 子收尾 / 干净退出，进程级强杀不在判据内；② R-3：子会话不装 `SessionStream`，1.2 的直播只播 durable；③ R-4：旧壳会列出 `running` 子会话而点开得到 404，1.1 接受降级、1.2 修。
