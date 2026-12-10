# 验证契约

**日期**：2026-12-10。这是人审的那一页；通过后进入 propose。

## 目标

用户能在浏览器里经控制面看到真实事件日志投影出的会话：首屏先见消息骨架、随后补齐完整历史与直播，断线能续读、结束会话能只读回看，且刷新不重复不丢失。

## 可观察行为

1. 冷启动无令牌时只见令牌弹窗；错令牌/协议不符不泄漏数据、不渲染会话（Playwright）。
2. 左栏按 workspace 分组、状态点正确、子会话不入列；新建会话空字段不发送、权限预设按 capabilities 禁用；关闭后该项仍在且转 ended（Playwright）。
3. 打开活会话先见 snapshot 基线，再由**无游标** `/events` 全量回放（含 `seq=0`）补齐；刷新前后消息与轮分隔一致、无重复（Playwright）。
4. 断线后只带 `Last-Event-ID` 续读，恢复无重复无缺口；`stream/end` 后不再自动重连（Playwright + 网络事件）。
5. 已结束会话只读回放，收到 `history_complete` 即停，Composer 禁用且不打 `/events`、`/resume`、`/messages`；事件时间线可按 seq 追溯来源（Playwright）。
6. 壳 reducer 与内核 `fold` 对同一 fixture 的消息投影逐条相等（vitest + `uv run python shell/tests/kernel_projection.py`）。

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | 无 token 时零 `/api` 数据请求；错 token 的 401 回弹窗且令牌不在 URL/正文；`protocol: 2` 显示不兼容且无会话 DOM | 拟跑到（Playwright） |
| 2 | 分组/状态点/子会话过滤符合；空字段不出现在请求体；未允许的预设禁用；关闭后列表项仍在且 `ended` | 拟跑到（Playwright） |
| 3 | snapshot 后无游标 `/events` 追平，消息出现次数恒为 1，事件 seq 集合含 0；刷新前后相等 | 拟跑到（Playwright） |
| Composer | 空白不发；Enter 发送/Shift+Enter 换行；`queued: true` 显示已排队且不重复；`429` 保留草稿；ended 禁用 | 拟跑到（Playwright + vitest） |
| 4 | 重连请求带 `Last-Event-ID: <lastSeq>` 且 URL 无 `from`；恢复后消息序列等于不中断基线；`session_ended` 后 3s 内零新 `/events` | 拟跑到（Playwright + 网络事件） |
| 5 | 只读会话只发一次 `/history/events?from=0`，收到 `history_complete` 后零新请求；Composer 禁用；事件视图含全部 durable 类型且消息可跳 seq | 拟跑到（Playwright） |
| 6 | 同一 `*.jsonl` 下，壳 reducer 消息数组与内核 `fold` 规范化消息数组逐条相等 | 拟推到（vitest + 内核 fold） |
| 部署/安全 | `npm run build` 后 `minihns web --static-dir shell/dist` 的 `/` 返壳、`/api/*` 同源；`shell/src` 运行时无 `19410/19420`、无 `dangerouslySetInnerHTML`/`innerHTML`；payload 含 HTML 时按文本渲染 | 拟跑到（E2E + 源码扫描） |
| 架构约束 | 边界扫描对违规样例（core import `react`、runtime import `zustand`、component `fetch(` / 越层 import `core/reduce`、store `setTimeout`、全树 `dangerouslySetInnerHTML`）分别非零，对合法树为零；core 测试在 node 环境通过 | 拟跑到（shell-gates 红证 + vitest） |

## 坏法清单（变异种子）

1. 用 `seq <= lastSeq` 写成 `seq < lastSeq`（或不去重）：tasks 1.3 的 reducer 单测红；行为 3 的刷新幂等也会暴露。
2. 首次全量用 `?from=0`：丢掉 `seq=0` 的 `session/start`，行为 3 红。
3. 重连带 `?from=` 查询而不是只带 `Last-Event-ID`：`from` 压过 header、整日志从头重放，行为 4 红。
4. 收到 `stream/end(session_ended)` 后仍按退避重连：3 秒内出现新 `/events` 请求，行为 4 红。
5. 把 snapshot 的 `messages` 与 durable 投影合并而非原子替换，或用 `snapshot.last_seq` 初始化回放游标：消息重复或工具/审批历史缺失，行为 3 红。
6. 分页按事件条数任意截断而不对齐 `turn/start`：tasks 1.7 的 paging 单测红（端到端不造 >2000 fixture）。
7. 只读回放误用 `/events`：收不到 `history_complete`（连接以 `session_ended` 终止），行为 5 红。
8. Composer 在 `429` 时清空草稿，或在 `queued` 后不去重：Composer 判据红。

## 不验什么

- 不验 F4 流式正文（S0 忽略 ephemeral delta）、F5 `/` `@`、取消按钮、队列操作。
- 不验工具卡/审批卡/目标/Todo/工件/计量/设置（S1–S3）。
- 不验视觉细节（木棉、扫光、暗色、索引轨）与 Electron/Tauri 打包。
- 不验多用户、账号、会话归属；不验 token 存 localStorage 之外的安全方案（OQ8）。
- 不验宿主协议变更（本 change 零 `src/` 改动）。

## 待裁决

已由人裁（2026-12-10）：React 18 + Zustand（ADR-0062）、`core`/`runtime` 框架无关并把架构约束先落盘、无登录页 + token 弹窗、`shell/` 入仓、npm、含已结束只读回放、画布最小化、右栏预留壳。对齐复核另标四项 simplified 需确认：无离线发送队列、不做插件化 UI、分页折叠不可展开、token 存 localStorage（OQ8）。若人审推翻任一项，先改本契约再改规格。

## Attention

交付前证据审计结论在 `docs/verification/shell-s0-skeleton-audit.md`；归档前必须给出 `Attention` 段（证据最弱、被跳过或事后看冒险之处）。
