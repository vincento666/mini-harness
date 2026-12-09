# host-history-access：proposal

## Why

- **S4 回看在 host 重启后整体失效**（PRD v0.8 D2/OQ15）：`resume_session` 只查 `state.sessions`（同进程句柄），磁盘索引会话直接 `SESSION_NOT_FOUND`（`src/mini_harness/session/host.py`）；`/events` 只对活句柄开放（`src/mini_harness/cli/host.py`）。v1 定位常驻远程 host，重启是运维常态，届时左栏历史会话既不能续聊也不能回放。
- **规格-实现对齐缺口**：`session-resume` 规格「`--resume` 重新装配已有 session」已写「Host 的 resume 路径 SHALL 从已有日志装配 `SessionEnv`」，但实现未覆盖跨重启路径；`docs/reference/storage-resume-and-cache.md` 明写「完全重启后的 Host resume 仍需把 index 条目重新装配」。本 change 澄清并补齐。
- **多用户故障转移的共同前置**：host 崩溃后路由到重新装配的进程依赖跨重启 resume（分析报告 §3.3）；只读回放亦是历史审计面。

## What Changes

1. **新增 `GET /sessions/{id}/history/events`**：只读 SSE，对任意有日志的会话（活/已结束/跨重启索引）按游标逐条送 durable 记录；送完现存记录发 `stream/end(reason=history_complete)` 收尾；零写入、不注册活句柄、不发 ephemeral/snapshot。
2. **跨重启 resume 重装配**：`POST /sessions/{id}/resume` 对磁盘索引中已结束会话从日志重装配 `SessionEnv` 并登记活句柄；重装配零写盘；工作区与围栏设置从日志 `session/start` 恢复。
3. **`stream/end` 增加 reason `history_complete`**：只读回放的业务终止信号，壳 F14 见之不重连。
4. **澄清「不提供原始日志下载」边界**：逐条、按游标的 durable SSE（含已结束会话）≠ 按路径读原始 JSONL / 批量导出；后者仍禁止。

## DSH 对齐（propose 阶段结论）

一手来源：npm `@deepseek-ai/dsh-session-persistence` README（四读面契约）；官方产品页 deepseek.com/harness/en（「Resume, fork, search, and replay all operate on the same event stream」）。

- **形状**：DSH persistence 暴露四读面——`prepare(id)`（resume 所有权事务、提交恢复）、`load(id)`（平衡逻辑视图、提交恢复、不发布活会话）、`inspect(id)`（冷历史/查询/fork 源、不恢复不发布）、`readFrom(id, seq)`（物理后缀增量读）。mini 的 `history/events` ≈ `inspect`+`readFrom` 合流（冷读、游标后缀、不发布活会话）；跨重启 resume ≈ `prepare` 减去恢复闭合。
- **机制**：DSH `readFrom` 有 seek 后端只读后缀、否则全前缀切片；mini v1 复用 `read_events` 全量读后按游标过滤（**simplified**，代价 O(文件)/连接，偏移索引 deferred 到性能 change）。
- **语义**：DSH cold `load` 对硬杀日志补合成收尾事件、live `load` 拒绝开放轮；mini 索引只收有 `session/end` 的日志，故重装配**不需要合成闭合**（**simplified**）；硬杀未闭合日志不进索引、host 路径 404，缺口处理留在 CLI `--resume`（规格既有）。
- 结论：`aligned`（游标后缀读、读不发布活会话、读不转移所有权）；`simplified`（无恢复闭合、全量读 v1）——**待人裁后记账**；`deferred`（偏移索引、chunk 打包）。

## 人裁项

1. **契约划界**：只读逐条 SSE 与「不提供原始日志下载／审计与 replay 留在 Host 本机」的关系——建议按「逐条 durable SSE 是日志投影的合法读面，批量/按路径读仍禁止」澄清并 MODIFIED 该 Requirement（devops-loop §1.1 第 3 类：公开契约）。
2. **`stream/end` 新 reason `history_complete`**：公开帧语义新增（同上第 3 类）；备选是回放完直接关连接，但壳 F14 会把 EOF 当物理断线重连风暴，不推荐。
3. **重装配零写盘 vs DSH `prepare` 提交恢复**：mini 索引只含干净收尾日志，建议零写盘（simplified）；若将来索引收硬杀日志须重议。
4. **活会话是否也开 history/events**：建议开（只读后缀含开放轮的 durable 记录，与 DSH live `inspect` 可含开放轮同构）；仅 ended 亦可，壳 F13 活会话仍走 `/events`。

## 非目标

- 不做日志批量下载/导出、不做按路径读日志（契约不变）。
- 不做子会话运行中登记与父 SSE 多路复用（OQ13①②，B 账）。
- 不做 fork、不做 history 端点的 snapshot（消息基线仍走活会话 `/events?snapshot=1`）。
- 不做偏移索引/组提交等性能优化（分析报告 §3.4，另立触发式 change）。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起真实 host）为主；④ 日志追加与折叠（零写入断言）。
- 规格：`host-api`（ADDED 只读回放；MODIFIED 日志下载边界、stream/end reason）、`session-resume`（MODIFIED resume 重装配）。
- 无新增运行时依赖；不改 A–F 不变量（读面不写日志，A 保持）。