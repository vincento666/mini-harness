# host-history-access：proposal

## Why

- **S4 回看在 host 重启后整体失效**（PRD v0.8 D2/OQ15）：`resume_session` 只查 `state.sessions`（同进程句柄），磁盘索引会话直接 `SESSION_NOT_FOUND`（`src/mini_harness/session/host.py`）；`/events` 只对活句柄开放（`src/mini_harness/cli/host.py`）。v1 定位常驻远程 host，重启是运维常态，届时左栏历史会话既不能续聊也不能回放。
- **规格-实现对齐缺口**：`session-resume` 规格「`--resume` 重新装配已有 session」已写「Host 的 resume 路径 SHALL 从已有日志装配 `SessionEnv`」，但实现未覆盖跨重启路径；`docs/reference/storage-resume-and-cache.md` 明写「完全重启后的 Host resume 仍需把 index 条目重新装配」。本 change 澄清并补齐。
- **多用户故障转移的共同前置**：host 崩溃后路由到重新装配的进程依赖跨重启 resume（分析报告 §3.3）；只读回放亦是历史审计面。

## What Changes

1. **新增 `GET /sessions/{id}/history/events`**：只读 SSE，对任意有日志的会话（活/已结束/跨重启索引）按游标逐条送 durable 记录；送完现存记录发 `stream/end(reason=history_complete)` 收尾；零写入、不注册活句柄、不发 ephemeral/snapshot。
2. **跨重启 resume 重装配**：`POST /sessions/{id}/resume` 对磁盘索引中已结束会话从日志重装配 `SessionEnv` 并登记活句柄；重装配零写盘；工作区与围栏设置从日志 `session/start` 恢复（远程固定根冲突语义见 design §1.2 与人裁项 6）。
3. **`stream/end` 增加 reason `history_complete`**：只读回放的业务终止信号，壳 F14 见之不重连。
4. **澄清「不提供原始日志下载」边界**：逐条、按游标的 durable SSE（含已结束会话）≠ 按路径读原始 JSONL / 批量导出；后者仍禁止。
5. **错误表增 `WORKSPACE_MISSING` 409**（复核 A：基线 host-api 错误信封表无此码，而 session-resume 规格已有 CLI 退出码 1 语义；Host 信封映射须进表）。

## DSH 对齐（propose 阶段结论；独立复核 A 纠锚后）

一手来源：repo `deepseek-ai/deepseek-harness` master `da0d9842537f`（2026-12-05）：

1. `packages/session/session-persistence` README + `src/index.ts` / `src/handle.ts`：**handle-based** seam——服务面 `create / open(id,'write'|'read') / stat / list / flush`；读写一律经 `SessionHandle.read(offset?,length?) / append / flush / close`，**无 id-addressed append/load**。
2. note `2026-08-27-handle-based-session-persistence`：该 redesign 的所有权模型与取代理由。
3. web session-query 公开读面（复核 A 一手核实）：`listSessions / readSession / readTitleSnapshots / listEvents / readSurface / readEvent / observeSession`——读面与订阅面（observe）分离。

**版本 skew 与撤锚声明**：初稿锚 npm `@deepseek-ai/dsh-session-persistence@0.0.1-rc.1`（约 2026-08 发布）包文档的 id-addressed 四读面 `prepare/load/inspect/readFrom`；该 API 已被来源 2 的 handle-based redesign 取代，master 源码无此四标识符（复核 A 核实）。官方产品页「Resume, fork, search, replay 同事件流」引句本轮未能一手核实，**撤下不再作锚**。本 change 以 master 形状为准。

- **形状**：mini `history/events` ≈ `open(id,'read')` + `handle.read(offset?,length?)`（只读观察、不取写所有权、切片读）；索引/元信息 ≈ `stat`/`list`（免读日志）；跨重启 resume ≈ `open(id,'write')` 单写者认领（mini 简化：零写盘、只收干净收尾日志）。读面与订阅面分离与来源 3 同向 → **aligned**。
- **机制**：DSH shipped JSONL backend **全读后按逻辑 offset 切片**（无物理 byte seek；seek 后缀仅 SQLite `loadStoredFrom`）→ mini `read_events` 全量后按游标过滤对 JSONL 后端 **aligned**（初稿误标 simplified）；**simplified** 仅指无 revision token / 无偏移索引（代价 O(文件)/连接，deferred 到性能 change）。
- **语义**：handle-based 的冷恢复闭合在 provider open 路径；mini 索引只收含 `session/end` 的日志 → 重装配不需要合成闭合（**simplified**，代价：硬杀日志不可经 Host resume，留 CLI）；读不发布活会话、读不转移所有权 **aligned**。
- 结论：`aligned`（读面形状 / JSONL 全读 / 读不发布）；`simplified`（无恢复闭合、无 revision/偏移索引）；`deferred`（偏移索引、chunk 打包）——**待人裁后记账**。

## 人裁项

**裁决（2026-12-09，用户全按建议通过）**：1 契约划界同意（逐条 durable SSE 是合法读面，批量/按路径仍禁）；2 `history_complete` 同意；3 重装配零写盘同意；4 活会话也开 history/events；5 错误表增 `WORKSPACE_MISSING` 409 同意；6 远程固定根冲突 400、不静默改根同意。下列原条目留档。

1. **契约划界**：只读逐条 SSE 与「不提供原始日志下载／审计与 replay 留在 Host 本机」的关系——建议按「逐条 durable SSE 是日志投影的合法读面，批量/按路径读仍禁止」澄清并 MODIFIED 该 Requirement（devops-loop §1.1 第 3 类：公开契约）。
2. **`stream/end` 新 reason `history_complete`**：公开帧语义新增（同上第 3 类）；备选是回放完直接关连接，但壳 F14 会把 EOF 当物理断线重连风暴，不推荐。
3. **重装配零写盘 vs DSH provider 冷恢复闭合**：mini 索引只含干净收尾日志，建议零写盘（simplified）；若将来索引收硬杀日志须重议。
4. **活会话是否也开 history/events**：建议开（只读后缀含开放轮的 durable 记录，与 DSH 读者 handle 可观察活日志同构）；仅 ended 亦可，壳 F13 活会话仍走 `/events`。
5. **错误表增 `WORKSPACE_MISSING` 409**（复核 A 缺口）：公开错误码映射新增（第 3 类）。
6. **远程固定工作区与日志 workspace 冲突**（复核 A 缺口）：远程可达模式重装配以启动固定根为围栏根，日志值不同 → `400 INVALID_ARGUMENT`（与 `POST /sessions` 换根同口径），MUST NOT 静默改根；loopback 模式按日志值恢复。
7. **Host 硬杀日志收窄（记账，不另裁）**：Host 索引与 resume 路径只收含 `session/end` 的干净日志，硬杀未闭合日志 `404`、缺口处理留 CLI `--resume`。这是既有索引边界的显式化（复核 m2 要求单列），若将来索引收硬杀日志须重开人裁并补合成闭合语义。

## 非目标

- 不做日志批量下载/导出、不做按路径读日志（契约不变）。
- 不做子会话运行中登记与父 SSE 多路复用（OQ13①②，B 账）。
- 不做 fork、不做 history 端点的 snapshot（消息基线仍走活会话 `/events?snapshot=1`）。
- 不做偏移索引/组提交等性能优化（分析报告 §3.4，另立触发式 change）。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起真实 host）为主；④ 日志追加与折叠（零写入断言）。
- 规格：`host-api`（ADDED 只读回放；MODIFIED 日志下载边界、stream/end reason、错误信封表）、`session-resume`（MODIFIED resume 重装配 + 远程固定根冲突）。
- 无新增运行时依赖；不改 A–F 不变量（读面不写日志，A 保持）。
- 独立复核产物：`docs/verification/host-history-access-dsh-review.md`（落盘后归档；本稿为第一轮修正，依据复核 A 已报告结论 + 提案者独立一手核实）。