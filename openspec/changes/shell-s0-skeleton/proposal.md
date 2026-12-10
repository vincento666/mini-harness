# shell-s0-skeleton：proposal

## Why

- 壳的前置已全部就绪：A①–A⑤、`session-stream`、`durable-stream-chunks`、`host-protocol-freeze`、单用户远程安全，以及控制面 C1（`9a01aeb` 已合入 `main`，ADR-0061）。S0 是宿主协议的第一个真实 UI 消费者，只有真实 UI 才会暴露 snapshot 非全量、事件语义与重连的缺口。
- 2026-12-10 人裁：栈用 **React 18 + Vite + TypeScript strict + Tailwind + Zustand**（PRD §8.1 默认栈，ADR-0062）；**不做登录页**，首访或 401 用轻量 token 弹窗；壳代码进本仓库 `shell/`；S0 视觉只做功能骨架 + 基础三栏；npm 管依赖。控制面是唯一浏览器入口（ADR-0061），构建产物由 `minihns web --static-dir` 托管。
- 先落**架构约束**再写实现：`shell/src/core/` 与 `shell/src/runtime/` 框架无关，React 只做组件与适配；边界写入 `shell/ARCHITECTURE.md` 并由门禁扫描钉住（ADR-0062）。

## What Changes

- 新增 `shell/`（React 18 + Vite + TypeScript strict + Tailwind + Zustand）。核心是纯 TS reducer：**UI 只是 durable 事件的投影**，刷新 = 重放，不做自己的状态机（不变量 A）。
- 分层固定为 `components → stores → runtime → core`：副作用（SSE、重连、token、401）只在 `runtime/`，Zustand 只是适配器，React 组件只渲染与派发意图。换 UI 栈时保留 `core/`、`runtime/`、fixtures 与 E2E，只重写组件与适配层。
- S0 范围 = PRD §9 的 F1 / F2 / F3（首屏两段式、seq 去重、轮对齐分页）/ F14（重连状态机）/ F13 事件时间线最小版；另含**已结束会话只读回放**（`/history/events`，人裁 2026-12-10）。
- 首屏两段式：`GET /api/sessions/{id}/events?snapshot=1` 只取 `snapshot` 帧作快速基线，随后主动关闭该连接；再开**不带游标**的 `/events` 单条 durable 回放+直播连接重建完整投影。原因：宿主 snapshot 会忽略 `from`（`_events` 把 `after = last_seq`），且 `/events` 的 `?from=N` 是排他的（`from=0` 会丢 `seq=0`），只有无游标才拿全量。
- 断线：指数退避 1/2/4…30s，带 `Last-Event-ID` 续读；收到 `stream/end` 的任一 reason 都终止自动重连；`session_ended` / `error` / `slow_consumer` / `history_complete` 各有终态横幅，`history_complete` 只属只读回放。
- 事件时间线：会话体第二视图 tab，按 seq 一行（seq / 类型 / 摘要），展开 JSON、类型筛选；未知类型不丢、不崩。
- 测试三层：vitest 纯 reducer；同 fixture 的宿主 `fold` ↔ 壳 reducer 差分；Playwright 真起 `minihns host`（mock fixture）+ `minihns web --static-dir` 的 E2E。
- 壳自成门禁 `scripts/shell-gates.sh`（`npm ci`、typecheck、vitest、build、Playwright），不进四道 Python 门禁；**不改 `src/`、不改宿主协议**。

## 明确不做

- 不做登录页、多用户/账号/会话归属；token 只存 localStorage（OQ8 已知妥协）。
- 不做 F4 流式正文（S0 忽略 `model/delta` / `reasoning/delta`，在 durable `model/response` 到达时一次成文）、F5 的 `/` 与 `@`、队列编辑、取消按钮（S1）。
- 不做 F6 工具卡 / F7 审批问答卡。S0 画布只渲染消息、轮分隔、错误横幅；工具/审批事件在事件时间线里可见但不可操作，S1 补。
- 不做 F8–F12、F16、暗色/木棉/扫光/索引轨（S3）、Electron/Tauri 打包、WebSocket、离线队列。
- 不改 host 与控制面代码、不新增宿主端点或 durable 事件类型、不改 A–F 不变量。

## DSH 对齐（一手：repo `da0d9842537f`）

十项逐条结论见 design §7 与 `docs/verification/shell-s0-skeleton-dsh-review.md`。摘要：

- **aligned**：resident shell 与单 reducer（`packages/client/ui-conversation`；「conversation UI is a projection of the event stream」）；snapshot 只是消息基线、完整 UI 走 durable 回放（`host-stream-sync` 已冻结）；侧栏会话行与状态点（`packages/client/ui-workspace`）；事件/轨迹按 seq 的视图（产品页 view ring）。
- **simplified**：不做插件化 UI slot（DSH 53 个 client-ui 包）；不做桌面壳「令牌不进渲染层」；不做 Work details 四档；S0 不做富工具行。
- **deferred**：思考行、工具五 tab、审批接管 composer 等属 S1+；S0 只冻结事件投影与连接状态机。

## 人裁（2026-12-10 已确认）

React 18 + Zustand（ADR-0062）、`core`/`runtime` 框架无关并把架构约束先落盘、无登录页 + token 弹窗、`shell/` 入仓、npm、含已结束只读回放、画布最小化、右栏预留壳，八项已由用户逐条确认。对齐复核另标出四项 **simplified** 需人一并确认（均已在 PRD 记录）：无离线发送队列、不做插件化 UI、分页折叠不可展开、token 存 localStorage（OQ8）。其余按 `verification-contract.md` 写入，人审可推翻。
