# host-approval-timeout：proposal

## Why

- PRD OQ18（2026-12-09 已裁为「可配置超时」）：远程单用户 + 人离桌的形态需要「无限等待」这一选项，桌面有人形态保持有界。现在 `APPROVAL_TIMEOUT_SECONDS = 300.0` 写死（`src/mini_harness/session/host.py:58`），`HostApprovalGate` / `HostQuestionGate` 用 `asyncio.timeout(self._timeout)` 等 HTTP 回程（同文件 `:444` / `:471`）。
- A⑤ 已把 `approval_timeout_seconds` 放进 `/health.capabilities`，但只是常量快照；`HostState.approval_timeout_seconds` 已存在却未被 `_wire_handle` 传给门（`session/host.py:380-402`），所以 `0` 现在既不生效也不可配置。
- `0` 时轮被无限占用，空闲 SSE 连接可能被反代按 idle timeout 掐断；PRD 要求同一 change 内补传输层心跳（OQ18 ㋑）。
- 改动面小：一个新 CLI flag、一次 gate 构造透传、一个 SSE 注释帧；无新路由、无新依赖。

## What Changes

- `minihns host` 新增 `--approval-timeout SECONDS`：整数 `>= 0`，缺省 `300`；`0` 表示无限等待；负数/非整数在 bind 之前以退出码 2 拒绝且不建日志。该 flag 只属于 `host`；`run` / `chat` / `serve` 仍以未知参数退出 2。
- `_wire_handle` 把启动值传给两道门：`> 0` 保持现有 `asyncio.timeout(seconds)`；`0` 以无 deadline 等待（`asyncio.timeout(None)`）。超时后的行为逐点不变：审批 → `UNAVAILABLE`（不自动批准），问答 → `None`（fail-closed）。
- `/health.capabilities.approval_timeout_seconds` 如实报告启动值（int；缺省 300、`0` 表无限）；`protocol` 仍为 `1`。主规格已写好该语义，本 change 只兑现。
- `GET /sessions/{id}/events` 增加 SSE 注释心跳：连接空闲超过固定间隔（建议 15 s）时写 `: keepalive\n\n`；无 `id` / `event` / `data`、不落日志、不参与游标；`/history/events` 有界回放不发；`serve` 不变。
- 无人值守：当前**唯一等待 HTTP 回程**的审批门在 `host`，flag 只挂在这里（`run` / `chat` 的门读 stdin，不适用秒数）；规格明写未来无人值守入口 MUST NOT 接受 `0`，且该条是前瞻约束、当前无对应入口可测。

## 明确不做

- 不改缺省 300 s、不改队列深度 1 与 `SESSION_BUSY` 语义（等待期间第一条额外消息 202 `queued`、队列满后的第二条 429）。
- 不做配置键、不做 per-session 请求体覆盖、不做运行中改值、不做自动批准。
- 不给 `serve` 或 `/history/events` 加心跳；不做通知/移动审批（OQ17，P1.5）。
- 不升 `protocol`、不新增 durable 事件类型、不触碰 A–F 不变量。

## DSH 对齐（一手：master `841f76d3c51966375ebed9b25512ebce4ac02079`）

一手来源：
- `packages/interaction/user-approval/src/index.ts`：`ApprovalService.Config` 只有 `policy`（无 timeout 字段）；`ApprovalRequest.signal` 的 JSDoc 写明 abort 撤回；`decide()` 与 signal 竞速，没有计时器。
- `.agents/notes/archived/feature/2026-07-23-web-permission-and-approval.md`：pending registry 跨客户端断线存活，`respond` 按 rpcId 路由；原句「the ask's abort signal withdraws the question as cancelled」。
- `packages/api/gateway/src/index.ts:138,148-149` 与 `packages/api/gateway/src/stream-server.ts:37,124-141`：WebSocket mux 每 `2000 ms` Ping，连续 `MAX_MISSED_HEARTBEATS = 2` 个未响应即 terminate。

十项结论（`aligned / simplified / deferred`）：

| # | 项 | DSH 一手 | mini 本 change | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 待审批是 live registry（rpcId + requested/resolved），结果 `allowed-once / rejected / cancelled / unavailable` | `tool_call_id → Future`，结果 `APPROVED / DENIED / UNAVAILABLE` | simplified（无 `cancelled`，本 change 不扩） |
| 2 | 机制 | `decide()` 与 abort signal 竞速，无计时器 | 超时 / HTTP / stopping 三路收尾 | simplified（归因更粗） |
| 3 | 语义 | 无 answerer 立即 unavailable；有 answerer 无限等 | 缺省 300 s fail-closed；`0` 无限 | simplified（见下代价） |
| 4 | 不变量 | 结果 fail-closed、abort 明确 | A：心跳不落日志；B：超时仍是工具结果；C–F 不触碰 | aligned |
| 5 | 面 | 模型看 outcome，日志记 asked/decided，Wire 有 requested/resolved | 模型看 `tool/result`，日志记 request/response，Wire 有 `approval/request` | simplified（无 live pending 重放） |
| 6 | 失败降级 | 缺 answerer / abort → unavailable / cancelled | 404、超时、取消、stopping → `UNAVAILABLE`；SSE 断线不影响 future | simplified（无 `cancelled`；双方都不承诺跨重启） |
| 7 | 组合 | answerer 是 waterfall 插件，按 agent 作用域 | 两道门在 `_wire_handle` 固定装配，host 级 flag | simplified（既有架构差异，本 change 未恶化） |
| 8 | 资源约束 | 审批无 deadline；WS mux 心跳 2 s 可配置 + 死连接检测 | 审批 300 s / `0`；SSE 注释心跳 15 s 固定、仅空闲 | simplified（无死连接检测；心跳载体与间隔不同） |
| 9 | 信任授权 | owner-scoped answerer、`ask`/`never`、缺 answerer fail-closed | 单用户 Bearer、审批只走 HTTP、`0` 不改变谁能批准 | aligned（本 change 的信任边界） |
| 10 | 回放确定性 | asked/decided durable；requested transient 重放 | request/response durable；心跳不落日志、不进游标 | aligned |

**简化代价**：缺省 300 s 会丢失「人稍后回来」的决策机会；`0` 会无限占住轮与槽位，需要取消入口与召人手段——PRD OQ17 的通知在 `0` 下是正确性前提，OQ17 落地前 `0` 只适合有人值守。触发条件：远程离桌成为主形态时，先落 OQ17 再推荐 `0`。心跳 15 s 无死连接检测：反代 idle timeout 小于 15 s 时仍会断，触发条件是部署出现短 idle timeout（DSH 的 2 s + 2 次未响应 terminate 是对照方案）。

## 人裁项

**裁决（2026-12-09，用户未改建议，按推荐执行）**：1 仅 `host`；2 始终按 15 s 空闲心跳；3 `0` 同时作用于审批门与问答门；4 以「flag 只在 host + 规格禁令」为显式拒绝。下列原条目留档。

1. **flag 范围**：仅 `host`（推荐；其它入口未知参数退出 2）vs `host` + `chat`。
2. **心跳策略**：始终按固定间隔（15 s）在空闲时发送（推荐）vs 仅 `0` 或超 1 h 时开启。
3. **`0` 的作用范围**：同时作用于审批门与 `ask_user` 问答门（推荐，两门现共用同一常量）vs 只管审批门。
4. **无人值守拒绝口径**：以「flag 只存在于 host + 规格禁令」作为显式拒绝（推荐，无新增入口）vs 现在新增 `--unattended` 标记并在其时拒绝 `0`。

若人裁选另一支，规格、判据与 UAT 场次在同一切片内同步改，不先写死。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起 host 判 flag/审批/health），外加 in-process SSE 心跳判据。
- 规格：`cli` ADDED「host 的审批等待超时」；`host-api` MODIFIED「审批应答是 HTTP 回程」、ADDED「事件流空闲心跳」；`host-protocol` MODIFIED「宿主协议 v1 的冻结面」（注释心跳为加法帧）；`fences` MODIFIED「非 CLI 入口的 approval 门由入口提供」（host 门等待上限跟随配置）。
- 无新增运行时依赖；不改 A–F；不新增 durable 事件类型；`protocol` 保持 `1`。
