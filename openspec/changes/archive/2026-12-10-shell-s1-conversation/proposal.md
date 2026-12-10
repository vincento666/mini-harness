# shell-s1-conversation：proposal

## Why

- S0 已把「日志 → durable 事件流 → 壳投影」的骨架跑通（`shell-s0-skeleton`，2026-12-10 合入 `main`），但画布只在 `model/response` 落盘时一次成文，工具与审批事件只进事件时间线、不可见也不可操作。S1 是壳第一次让「过程」可见：正文/思考流式、工具卡、审批与问答接管、轮结束折叠。
- 壳前协议已把 S1 需要的全部事实冻结：`assistant/chunk`（P3 durable，带 `seq` 可回放，ADR-0058）、`tool/call` / `tool/result` / `tool/cancelled`、`approval/request|response`、`question/asked|answered`、`model/attempt|retry`、`GET /commands` 与 `POST /sessions/{id}/commands`、`POST /cancel`、capabilities 的 `approval_timeout_seconds`（OQ18）。**本 change 预期零 `src/` 改动**，只新增壳侧投影与组件。
- 2026-12-10 人裁（见「人裁」）：S1 用一个 change 承载 F4/F5/F6/F7；F4 行为语义优先、动效留 S3；`/` 命令面板进 S1 最小可用；F6 子代理按固定栏目式落地。

## What Changes

- **流式正文与思考（F4）**：壳只消费 durable `assistant/chunk`（`text-delta` / `reasoning-delta` / `block-start` / `tool-call-delta`）建流式缓冲；`model/response` 到达时用 `blocks` 原子定稿并丢弃缓冲。**忽略 ephemeral `model/delta` / `reasoning/delta` / 无 `id` 的 chunk 帧**（宿主同时推送 durable 与 ephemeral，二者都渲染会重复；durable-only 还能重连补过程）。
- **过程状态行（F4）**：等首 token 状态行（首 chunk 即退场）、`model/retry` 折叠为一行、`model/attempt` 的 `partial_blocks` 作为 interrupted 呈现、完成后保留「已重试」静态行。相位文案按当前最新未完成事件推导；重试倒计时因 payload 无 delay 字段降级为「第 n 次 + 已等待」，记录为 simplified。
- **轮完成折叠（F4）**：`turn/end` 后把该轮过程区（思考行、工具卡、状态行）折叠为一行摘要（`turn/end.steps` / `turn_calls` + 时长 + 过程统计），回答正文不折叠；手动展开按轮记住、手动操作过的轮不再自动折叠。
- **滚动跟随（F4）**：位于底部时流式自动跟随；用户上滚即暂停，右下出现「↓ 回到最新」与未读计数；点击回底恢复跟随，流式结束不强制拉回。
- **Composer（F5）**：草稿按会话保留并在切换/审批接管后恢复；发送焦点纪律；运行中显示停止按钮（`POST /cancel`），已流出内容按 interrupted 呈现；`/` 唤起命令面板（`GET /commands?session_id`），选中后插入 `/<name> `，Enter 路由到 `POST /commands`；目录外 `/` 行明确报「未知命令」、**不静默降级为普通消息**（对齐 DSH `matchEnter` 语义）。
- **工具卡（F6）**：`tool/call` + `tool/result` + `tool/cancelled` 投影为统一卡片模型（terminal / read / diff / search / generic），人话摘要（`命令已执行…` / `已读取…` / `已编辑 1 个文件`），运行/成功/失败/取消四态同高同密度；行内展开参数与结果，独立按钮打开右栏详情；详情四 tab（Summary / Payload / Result / Timing），**Schema tab 因无工具描述协议来源不进 S1**。
- **审批与问答（F7）**：`approval/request` / `question/asked` **原位接管 composer**（不占画布卡），durable 应答到达恢复 composer 与草稿；审批条显示命令/路径与一次性批准/拒绝；超时按 `capabilities.approval_timeout_seconds` 倒计时（`0` = 正计时 + 无限等待 + 取消入口），`UNAVAILABLE` 是 fail-closed 拒绝、不是自动批准；404 竞态优雅退场，不弹错误横幅；同一时刻只显示一个待决（按 seq 串行）。
- **子代理呈现（F6）**：`subagent` 工具卡显示目标摘要 + 耗时 + 最终文本；会话头新增子代理目录，按 `GET /sessions` 的 `parent_session_id` 过滤（只读跳转）。运行中的子会话尚未登记，目录只显示收尾后的子会话——OQ13 三件套不做。
- **测试与门禁**：壳三层测试（vitest core/runtime、组件 RTL、Playwright E2E）扩到 S1 判据；`scripts/shell-gates.sh` 原样作为门禁。**不改 `src/`、不改宿主协议、不新增 Python 缝**。

## 明确不做

- 不做 F8 目标/Todo、F9 diff 全览、F10 工件、F12 计量、F16 设置、`@` 路径提示与 inline mention（S2/S3）。
- 不做点阵木棉、扫光、暗色、索引轨、Turn/Step 轨迹导航（S3 视觉 UAT；本 change 只用中性静态样式）。
- 不做审批条的 write/edit diff 预览（F9）、审批「重新发起」按钮（宿主无重发 API，只给文字引导）、右栏 Schema tab（宿主无工具描述端点）。
- 不做队列编辑/删除/Steer（OQ9/OQ11）、多设备待决归属、通知与移动审批（P1.5）。
- 不做 Trae 式父画布内嵌子会话实时流；运行中子会话不登记，目录只列收尾后的子会话。
- 不改宿主端点/事件/durable 形状，不给 `subagent` 结果补 `session_id` 字段；不改 A–F 不变量。

## DSH 对齐（一手：npm 包 `0.1.0-rc.5` 与本机安装包源码）

十项逐条结论见 design §7 与 `docs/verification/shell-s1-conversation-dsh-review.md`。摘要：

- **aligned**：思考行三段式（`ReasoningRow.tsx`：running 用最新非空行、展开移除跟随、settle 回首行）；重试折叠行（`MessageItem.tsx` / README：连续 retry 节点聚成一行、倒计时锚客户端收包、成功后保留静态行）；审批接管 composer（README：`ApprovalPanel` 占 composer、amber strip、一次性 allow/refuse、durable 应答恢复）；工具纯卡片模型与渲染意图（`ui-tool` README）；命令目录与 `matchEnter` 不静默降级（`ui-commands` README）；子代理固定目录（`ui-subagent` README）。
- **simplified**：无 Queue 编辑/删除/Steer（mini 队列深度 1）；无权限芯片切换（会话级不可变，只读展示）；重试无精确倒计时（payload 无 delay）；工具详情无 Schema tab（无协议）；子代理目录只列收尾后子会话（OQ13 未做）；无思考行视觉动效（S3）。
- **deferred**：木棉/扫光/reduced-motion 视觉、轮级 Work details 分档、审批持久授权（DSH 也只有一次性）、内嵌子会话实时流。

## 人裁（2026-12-10 已确认）

- 单个 change `shell-s1-conversation`；F4 行为语义优先、动效留 S3；`/` 命令面板进 S1 最小可用；F6 子代理固定栏目式落地。

## 待确认的简化（按建议执行，人审可推翻）

1. 流式只消费 durable `assistant/chunk`，忽略 ephemeral delta（避免重复、可重连）。
2. 重试行无倒计时（`model/retry` 只有 `attempt` / `status`），显示「第 n 次」。
3. 工具详情只做四 tab，Schema 留空/隐藏。
4. 审批条不做 diff 预览，只显示路径与 `+n −n`；超时后的「重新发起」只有文字引导。
5. 左栏待决状态点只对当前打开的会话生效（`/sessions` 无 pendingInteraction 字段）；其他会话不显示。
6. 子代理卡不显示子会话 id/跳转锚点（`tool/result` 无结构化 session_id）；会话头目录列收尾后的子会话。
