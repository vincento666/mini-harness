# web-shell Specification

## Purpose
TBD - created by archiving change shell-s0-skeleton. Update Purpose after archive.
## Requirements
### Requirement: 令牌门禁与协议 fail-loud

壳 SHALL 是纯静态 SPA，只访问同源 `/api`，MUST NOT 直连宿主端口或读取环境变量。启动时 SHALL 从 `localStorage["minihns.web.token"]` 取用户令牌：缺失时 MUST 显示轻量令牌弹窗且不拉取任何数据；有令牌时 SHALL 先请求 `GET /api/health`。任意 `/api` 请求返回 `401` SHALL 使壳暂停自动重试并显示令牌弹窗（可在其中提交新令牌后重试），MUST NOT 把令牌放进 URL、日志或错误正文。`health.protocol` 不是整数 `1` 时 SHALL 显示「协议不兼容」终态并拒绝渲染会话，MUST NOT 猜测兼容。

#### Scenario: 首访没有令牌

- **WHEN** localStorage 里没有令牌就打开壳
- **THEN** 显示令牌弹窗，且没有任何 `/api` 数据请求发出

#### Scenario: 错令牌进入弹窗且不泄漏

- **WHEN** 保存一个错误令牌
- **THEN** `GET /api/health` 返回 `401` 后重新显示弹窗并提示令牌无效；页面 URL、控制台与错误文案中都不出现令牌字符串

#### Scenario: 协议不符拒绝渲染

- **WHEN** `GET /api/health` 返回 `protocol: 2`
- **THEN** 壳显示协议不兼容横幅（含收到的 protocol 与 features），且不渲染会话列表与画布

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏：按 `workspace` 分组、组内按 `created_at` 倒序，每项显示 `title` 与状态点（`running` / `idle` / `ended`）。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。新建任务面板 SHALL 把 `POST /api/sessions` 的请求体字段原样暴露（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错。关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。

#### Scenario: 列表分组与状态

- **WHEN** 两个不同 `workspace` 的会话与一个已结束会话存在
- **THEN** 左栏按 workspace 分成两组，组内倒序，已结束会话仍可见且状态点为 ended

#### Scenario: 缺省字段交给宿主

- **WHEN** 面板只填 `provider: "mock"` 与 `fixture`，其余留空后创建
- **THEN** 壳发出的请求体不含空字段，`POST /api/sessions` 返回 `201` 后进入该会话

#### Scenario: 能力未允许时预设禁用

- **WHEN** `health.capabilities.allow_danger_full_access` 为 `false`
- **THEN**「完全访问」预设不可选，并显示需要宿主启动 flag 的原因

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

### Requirement: 首屏两段式与幂等投影

打开活会话时，壳 SHALL 分两段取数：先 `GET /api/sessions/{id}/events?snapshot=1` 只取首个 `snapshot` 帧作为消息基线并立即关闭该连接；再开 **不带 `from` 与 `Last-Event-ID` 的** `GET /api/sessions/{id}/events` 作为唯一的 durable 回放与直播连接。壳 MUST NOT 用 `?from=0` 取全量——宿主 `/events` 的 `from` 是排他的（只发 `seq > N`），会丢掉 `seq=0` 的 `session/start`；只有无游标才从第一条开始。壳 MUST NOT 假定 snapshot 含完整 UI（工具/审批/错误不在其中），MUST 用 durable 回放重建完整投影。两段之间 MUST NOT 合并消息：回放 reducer 的初始游标 SHALL 是「无游标」，MUST NOT 用 `snapshot.last_seq` 初始化（否则会丢掉 snapshot 之前的工具/审批等 UI 事件）；当回放的 durable 游标追平 `snapshot.last_seq` 后，壳 SHALL 原子丢弃基线并只显示 reducer 投影。所有 durable 帧 SHALL 按 `seq` 去重：`seq <= 已处理最大 seq` 的帧 MUST 忽略；无 `id` 的帧 MUST NOT 移动游标。刷新页面 SHALL 得到与刷新前一致的消息序列，MUST NOT 出现重复消息。

#### Scenario: snapshot 只是骨架

- **WHEN** 会话里已有工具与错误事件后打开会话
- **THEN** 先显示 snapshot 的消息骨架，随后由无游标全量回放补齐；画布不把 snapshot 当作工具/审批/错误的完整历史

#### Scenario: 全量回放含 seq 0

- **WHEN** 打开一个已有 `session/start`（`seq=0`）的会话
- **THEN** 事件时间线包含 `seq=0` 的行，且不因使用 `?from=0` 而丢失

#### Scenario: 两段不重复

- **WHEN** snapshot 的 `last_seq` 为 42，回放把 0 到 42 及以后全部送到
- **THEN** 追平后画布中的每条消息恰好出现一次，基线与投影不同时显示

#### Scenario: 重复帧被丢弃

- **WHEN** 同一条 `seq=7` 的 durable 帧被送到 reducer 两次
- **THEN** 投影结果与只送一次相同，游标仍为 7

#### Scenario: 刷新幂等

- **WHEN** 在一个已有多轮消息的会话上刷新页面
- **THEN** 消息序列、轮分隔与事件时间线的 seq 集合与刷新前一致

### Requirement: 轮对齐分页

壳 SHALL 按「durable 业务事件」计数（带 `id` 的帧，`assistant/chunk` 不计）。当计数超过 `2000` 时，壳 SHALL 从最早的 `turn/start` 起整轮丢弃内存投影，直到不超过 `2000`，并 SHALL 保留至少最新一轮。被折叠的轮 SHALL 在画布顶部显示一行「更早的 M 轮已折叠」摘要。分页 MUST NOT 写日志、MUST NOT 改变 `seq` 或游标语义，刷新后 SHALL 得到同一折叠结果。

#### Scenario: 超阈值按轮截断

- **WHEN** 回放产生 2500 条 durable 业务事件、跨越 100 轮
- **THEN** 壳只保留满足 ≤2000 的最近整轮，并在画布顶部显示被折叠的轮数

#### Scenario: chunk 不计入阈值

- **WHEN** 某轮包含大量 `assistant/chunk`，业务事件总数仍 ≤2000
- **THEN** 不触发折叠

#### Scenario: 至少保留最新一轮

- **WHEN** 最新一轮自身的业务事件就超过 2000 条
- **THEN** 仍保留该轮，不把画布清空

### Requirement: 事件时间线最小版

会话体 SHALL 提供「对话 / 事件」两个视图 tab。事件视图 SHALL 按 `seq` 一行显示 `seq`、事件类型与摘要，点击一行 SHALL 展开该帧 JSON；SHALL 提供按事件类型筛选。未知的 durable 类型 SHALL 照样显示（不丢弃、不使视图崩溃）；无 `id` 的 ephemeral 帧 MUST NOT 进入事件时间线，`stream/end` 只作为连接状态呈现。画布中的每条消息 SHALL 可跳到事件视图中对应的 `seq` 行。

#### Scenario: 按 seq 展示全部 durable 类型

- **WHEN** 会话含 `session/start`、`user/message`、`turn/start`、`tool/call`、`tool/result`、`approval/request`、`error/*` 与一个未注册类型
- **THEN** 事件视图按 seq 逐行列出全部 durable 类型，未注册类型也可展开 JSON

#### Scenario: 来源可追溯

- **WHEN** 点击画布中某条用户消息的来源动作
- **THEN** 事件视图切换到该消息对应的 `seq` 行并展开

#### Scenario: 直播追加

- **WHEN** 事件视图打开时新的 durable 帧到达
- **THEN** 新行按 seq 追加在末尾，已有行的展开状态不被重置

### Requirement: 活会话发送与排队

Composer SHALL 在输入为空时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages` 或 `/commands`）。非空普通发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」并保留草稿可见性；`409 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复。Enter SHALL 发送、Shift+Enter SHALL 换行、Cmd/Ctrl+Enter SHALL 与 Enter 等价。草稿 SHALL 按会话保留并在切换会话、审批/问答接管后恢复。会话 `ended` 或只读回放时 Composer SHALL 禁用并说明原因；审批/问答接管期间 SHALL 复用禁用姿态并把原因写进 placeholder，MUST NOT 用弹窗报错。会话 `running` 时 SHALL 显示停止按钮（语义见「取消、跨会话草稿与命令面板」）。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `409 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容仍在 Composer 中

#### Scenario: 不可发送用 placeholder

- **WHEN** 当前没有选中会话
- **THEN** 输入区禁用，placeholder 写「先新建或选择一个会话」，不弹窗

### Requirement: 断线重连与终止语义

活会话的 durable 连接中断时，壳 SHALL 保留 `lastSeq` 并指数退避重连（1s / 2s / 4s … 上限 30s），重连 SHALL 带 `Last-Event-ID: <lastSeq>`，且 URL MUST NOT 带 `from` 查询（宿主 `?from` 会覆盖 `Last-Event-ID`，导致整日志从头重放）；期间 SHALL 显示「连接中断，正在恢复…」。收到 `stream/end` 后壳 MUST NOT 自动重连；SHALL 按 `reason` 显示终态：`session_ended` = 会话已结束、`error` = 连接终止并显示 `code`、`slow_consumer` = 服务器因消费过慢断开、`history_complete` = 回放完成。重连恢复后消息 MUST NOT 重复或丢失（以 `seq` 去重）。页面卸载 MUST NOT 触发 `DELETE`。

#### Scenario: 断线后从游标续读

- **WHEN** 直播连接在已处理到 `seq=20` 时断开，随后恢复
- **THEN** 重连请求带 `Last-Event-ID: 20`，恢复后 `seq=21` 起逐条呈现，消息无重复无缺口

#### Scenario: session_ended 不重连

- **WHEN** 壳收到 `stream/end` 且 `reason` 为 `session_ended`
- **THEN** 画布显示「会话已结束」终态，3 秒内不再发起新的 `/events` 请求

#### Scenario: 慢消费者终态

- **WHEN** 收到 `stream/end` 且 `reason` 为 `slow_consumer`
- **THEN** 显示「服务器因消费过慢断开」终态，不自动重连

### Requirement: 已结束会话只读回放

打开 `status == "ended"` 的会话时，壳 SHALL 使用 `GET /api/sessions/{id}/history/events?from=0` 做有限只读回放，收到 `stream/end(history_complete)` 后停止。壳 MUST NOT 对已结束会话调用 `/events` 的活流、`/resume` 或 `/messages`；Composer SHALL 禁用并显示「会话已结束（只读）」。回放结果 SHALL 与打开活会话时同一段 durable 帧的投影一致（消息与轮分隔）。

#### Scenario: 结束会话可回看不可续聊

- **WHEN** 点击列表里一个 `ended` 会话
- **THEN** 画布回放出消息与轮分隔，顶部显示只读终态，Composer 禁用，且没有 `/events`、`/resume`、`/messages` 请求

#### Scenario: 回放完成即停止

- **WHEN** 只读回放收到 `stream/end(history_complete)`
- **THEN** 壳停止读取并不再发起新请求

### Requirement: 静态托管与部署边界

壳的生产形态 SHALL 是 `shell/dist/` 的静态构建产物，由 `minihns web --static-dir shell/dist` 托管；壳的所有 API 调用 SHALL 使用相对 `/api` 前缀，MUST NOT 出现宿主 `19410` 或控制面 `19420` 的硬编码。开发期 Vite SHALL 把 `/api` 代理到控制面（缺省 `http://127.0.0.1:19420`，可用 `MINIHNS_WEB_ORIGIN` 覆盖）。壳 MUST NOT 修改宿主/控制面代码、MUST NOT 新增宿主端点或 durable 事件类型。

#### Scenario: 构建产物可直接被控制面托管

- **WHEN** 执行壳构建后以 `minihns web --static-dir shell/dist` 启动并访问 `/`
- **THEN** 返回壳的 `index.html`，随后的 `/api/*` 请求同源发往控制面

#### Scenario: 源码不硬编码端口

- **WHEN** 在 `shell/src` 里搜索 `19410` 或 `19420`
- **THEN** 只允许出现在 Vite 开发代理配置的缺省值里，运行时代码中没有硬编码

### Requirement: 框架无关核心与 UI 适配边界

壳 SHALL 固定依赖方向 `components → stores → runtime → core`。`shell/src/core/**` SHALL 是纯 TypeScript：MUST NOT import React / Zustand 或任何 UI 框架，MUST NOT 使用 `fetch`、`EventSource`、`setTimeout`、`setInterval`、`localStorage`、`window`、`document`。`shell/src/runtime/**` SHALL 承担全部副作用（HTTP、SSE、重连定时器、token 读写、401 归一），且 MUST NOT import UI 框架。`shell/src/stores/**` SHALL 只做订阅、选择器与意图转发，MUST NOT 直接 `fetch`、开流或设定时器，MUST NOT 承载投影或业务规则。`shell/src/components/**` MUST NOT 直接 `fetch`、解析 durable 帧、设置定时器、做去重/分页，也 MUST NOT 绕过 store 直接 import `core/reduce` 或 `runtime/controller`。

换 UI 栈时 SHALL 只需重写 `components/`、`stores/`、组件测试与构建插件；`core/`、`runtime/`、`/api` 类型、fixtures、内核差分与 E2E 场景 SHALL 原样保留。`scripts/shell-gates.sh` SHALL 对上述边界做源码扫描（含 core 的框架/DOM/副作用、runtime 的框架 import、components 的取数/定时器/越层 import、stores 的取数/定时器、全树的原生 HTML 注入、运行时端口硬编码），任一违规 SHALL 使门禁非零退出。

#### Scenario: core 引入框架即红

- **WHEN** 在 `shell/src/core/` 的任一文件加入 `import { useState } from "react"`
- **THEN** `scripts/shell-gates.sh` 的边界扫描非零退出，并指出文件与违规规则

#### Scenario: 组件内私自取数即红

- **WHEN** 在 `shell/src/components/` 的文件里出现 `fetch(`、`setInterval`，或直接 import `core/reduce`
- **THEN** 边界扫描非零退出

#### Scenario: runtime 被框架污染即红

- **WHEN** 在 `shell/src/runtime/` 的文件里出现 `import ... from "react"` 或 `"zustand"`
- **THEN** 边界扫描非零退出

#### Scenario: store 私自取数即红

- **WHEN** 在 `shell/src/stores/` 的文件里出现 `fetch(`、`EventSource` 或 `setTimeout`
- **THEN** 边界扫描非零退出

#### Scenario: core 在无 DOM 环境可测

- **WHEN** 以 `environment: "node"` 运行 `shell/tests/core/*` 的 vitest
- **THEN** 全部通过，不加载 React、jsdom 或任何浏览器全局

### Requirement: 投影可追溯与安全渲染

壳的所有可见对话内容 SHALL 只由 durable 事件经纯函数 reducer 派生；MUST NOT 由组件私下 fetch 补状态或维护第二真源。事件 payload SHALL 按纯文本渲染（禁用 `dangerouslySetInnerHTML` / `innerHTML`，不把 Markdown 原始 HTML 注入 DOM）；令牌 MUST NOT 出现在任何渲染文本、错误正文或控制台输出里。

#### Scenario: 无第二真源

- **WHEN** 在会话打开、刷新与重连三种路径下观察同一段日志
- **THEN** 三种路径得到的消息与轮分隔完全一致

#### Scenario: payload 不注入 HTML

- **WHEN** 某条事件 payload 的 `detail` 含 `<img src=x onerror=...>`
- **THEN** 它作为纯文本显示，DOM 中没有新增 `img` 元素

### Requirement: 流式正文与思考投影

壳 SHALL 只把 durable `assistant/chunk`（带 `seq`）作为流式增量来源，MUST NOT 渲染 ephemeral `model/delta` / `reasoning/delta` 或无 `id` 的 chunk 帧。`text-delta` / `reasoning-delta` SHALL 按 `(step_id, block_index)` 分别累积到正文缓冲与思考缓冲；`block-start` SHALL 为该 block 建立空缓冲，`block-end` SHALL 结束该 block 的流式态；`tool-call-delta` SHALL 只用于「规划中」相位判断，MUST NOT 生成工具卡。`model/response` 到达时，壳 SHALL 用其 `blocks` 的文本原子替换同一步的流式缓冲，并 MUST 保证同一段文字最终只出现一次（流式缓冲与定稿消息不得并存）。`model/response.interrupted === true` SHALL 把该条 assistant 消息标记为「被打断」并保留已定稿内容。`model/attempt` 的 `partial_blocks` SHALL 作为临时 interrupted 内容显示；同一 `step_id` 的下一次 `model/attempt` 或定稿到达时 SHALL 移除该临时内容。重连或刷新后，壳 SHALL 能仅凭 durable 回放重建相同正文与思考，MUST NOT 依赖 ephemeral 帧。

#### Scenario: 流式增量逐段出现

- **WHEN** 同一 `step_id` 依次收到 `block-start(kind=text)`、两条 `text-delta` 与 `block-end`
- **THEN** 画布正文在 `model/response` 前显示两段拼接文本，且不出现第二份副本

#### Scenario: 定稿替换而非追加

- **WHEN** 流式缓冲为「你好，世」后收到含「你好，世界」的 `model/response`
- **THEN** 画布只显示一条「你好，世界」，不出现「你好，世你好，世界」

#### Scenario: 重连补过程

- **WHEN** 直播在收到若干 `assistant/chunk` 后断开并按游标重连
- **THEN** 重连回放的 chunk 让正文恢复到断线前的文本，刷新后仍相同

#### Scenario: 取消保留已流出内容

- **WHEN** 一轮已流出部分正文后 `POST /cancel` 成功，日志写入 `model/response(interrupted: true)`
- **THEN** 画布保留该部分正文并显示「被打断」，不清空该轮

#### Scenario: attempt 的部分内容

- **WHEN** 某步写入 `model/attempt(status="error", partial_blocks=[...])` 后重试
- **THEN** 重试前显示带 interrupted 标记的部分内容，下一次尝试到达时不与最终回答重复

### Requirement: 过程状态行与轮完成折叠

壳 SHALL 在「已见 `model/request` 且该步尚无任何 `assistant/chunk` / `tool/call`」时显示一行等首 token 状态行；首个 chunk 或 `tool/call` 到达后 SHALL 立即移除，MUST NOT 与思考行/正文并存。等首 token 超过 10s SHALL 追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接。连续 `model/retry` SHALL 折叠为一行状态行，显示「正在重试（第 n 次）」与已等待时长；后续尝试成功后 SHALL 保留静态「已重试」，MUST NOT 残留多个重试行。S1 MUST NOT 显示重试倒计时（`model/retry` 无 delay 字段）。

`turn/end` 到达后，壳 SHALL 把该轮过程区（思考行、工具卡、状态行）折叠为一行摘要：`已完成 · 用时 {s}s · {steps} 步 · {tool_calls} 次工具调用`；运行中的轮 SHALL 显示 `进行中 · {s}s…`；回答正文 MUST NOT 折叠。摘要右侧 SHALL 按该轮 `tool/call` 聚合人话统计（已编辑 N 个文件 / 已读取 N 个文件 / 已执行 N 条命令，零项省略；编辑按路径去重）。用户手动展开过的轮 SHALL 保持展开，且不再被后续自动折叠；展开状态只存客户端，不写日志。折叠/展开 MUST NOT 改变事件时间线或来源 `seq`。

#### Scenario: 首 chunk 退场

- **WHEN** 收到 `model/request` 后 5 秒内收到第一条 `reasoning-delta`
- **THEN** 等首 token 状态行出现后由思考行接管并消失，两者不同时显示

#### Scenario: 重试折叠为一行

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** 画布只有一行重试状态，成功后变为静态「已重试」

#### Scenario: 轮结束折叠过程不折叠回答

- **WHEN** 一轮含 3 步、5 次工具调用并收到 `turn/end`
- **THEN** 思考行与工具卡收起为一行摘要，回答正文仍完整可见；摘要数字取 `steps` / `tool_calls`

#### Scenario: 手动展开不再自动折叠

- **WHEN** 用户在轮结束后展开该轮过程，随后新轮结束
- **THEN** 已手动展开的轮保持展开，新轮按默认折叠

#### Scenario: 过程统计去重

- **WHEN** 同一轮对同一路径调用两次 `write`
- **THEN** 摘要显示「已编辑 1 个文件」，读取与命令按调用次数计

### Requirement: 滚动跟随与回到最新

壳 SHALL 在用户位于画布底部时跟随新的流式增量、工具行与轮摘要；用户向上滚动离开底部后 MUST NOT 抢滚动条，暂停跟随。暂停且有屏外新内容时 SHALL 在右下显示「↓ 回到最新」与未读计数；点击 SHALL 平滑回到底部并恢复跟随。流式结束 MUST NOT 强制拉回。未读计数以「暂停后新增的可见行」计，回底后清零。

#### Scenario: 上滚不被抢

- **WHEN** 用户向上滚动后新的 `text-delta` 到达
- **THEN** 视口保持不动，出现「↓ 回到最新」与未读计数

#### Scenario: 回底恢复跟随

- **WHEN** 用户点击「↓ 回到最新」
- **THEN** 画布平滑滚到底部，未读计数清零，后续增量继续跟随

### Requirement: 取消、跨会话草稿与命令面板

Composer SHALL 在会话 `running` 时显示停止按钮，点击走 `POST /api/sessions/{id}/cancel`：`202 {cancelled: true}` 后显示取消中，`200 {cancelled: false}` 时恢复空闲姿态；MUST NOT 在会话 `ended` / 只读回放 / 审批或问答接管期间提供发送。草稿 SHALL 按会话保存在客户端 store，切换会话或审批/问答接管后恢复原文本与光标；发送成功后焦点留在 composer（清空但不 blur）。

输入以 `/` 开头且不是空白时 SHALL 打开命令面板，数据源为 `GET /api/commands?session_id=<id>`，只列宿主目录中的命令（名称 + 描述）。选中命令 SHALL 在 composer 插入 `/<name> ` 并保持焦点；按 Enter 时，若首 token 命中目录内命令，壳 SHALL 走 `POST /api/sessions/{id}/commands`（`name` + 剩余文本作 `arguments`），`202` 按排队消息处理、`200` 显示命令输出；若首 token 不在目录内，壳 MUST NOT 发送该行，SHALL 显示「未知命令」并保留草稿。普通文本 Enter 仍走 `POST /messages`；Shift+Enter 换行。

#### Scenario: 取消在跑的一轮

- **WHEN** 会话运行中点击停止
- **THEN** 发出 `POST /cancel`，返回 202 后显示「正在取消」，durable `turn/end` 到达后恢复空闲

#### Scenario: 草稿跨会话保留

- **WHEN** 在会话 A 输入草稿后切到 B 再切回 A
- **THEN** A 的草稿仍在，光标位置不重置

#### Scenario: 审批接管后恢复

- **WHEN** composer 有草稿时 `approval/request` 接管，随后批准
- **THEN** durable `approval/response` 到达后 composer 恢复原草稿与焦点

#### Scenario: 命令面板执行

- **WHEN** 输入 `/`，选中目录中的 `help` 并回车
- **THEN** 壳发出 `POST /api/sessions/{id}/commands`（`name: "help"`），不发出 `POST /messages`，并显示命令输出

#### Scenario: 未知斜杠不静默降级

- **WHEN** 输入 `/not-a-command` 并回车
- **THEN** 不发任何请求，显示「未知命令」，草稿仍在

#### Scenario: 空白与排队不丢草稿

- **WHEN** 输入只有空白按 Enter，或发送时收到 `409 SESSION_BUSY`
- **THEN** 空白不发；409 时显示「上一条还在跑」且草稿保留

### Requirement: 工具卡片与详情

壳 SHALL 从 `tool/call` + `tool/result` + `tool/cancelled` 投影工具卡，生命周期四态（运行中 / 成功 / 失败 / 取消）只来自这三类 durable 事件。卡片 SHALL 使用统一纯模型并归入渲染意图：`bash` → terminal、`read` → read、`write` / `edit` → diff、`memory`/`grep`/`glob` → search、未注册工具名 → generic。折叠行 SHALL 给图标、工具名与人话摘要：成功 `bash` = 「命令已执行 {首行}」、`read` = 「已读取 {路径}」、`write`/`edit` = 「已编辑 N 个文件」；失败 = 「命令执行失败」/「编辑失败 N 个文件」，失败卡与成功卡同高同密度。展开 SHALL 显示 `tool/call.arguments` 全文与 `tool/result.content` 全文；`tool/result.outcome !== "OK"` SHALL 显示失败色，`tool/cancelled` SHALL 显示取消戳。工具名 MUST NOT 从卡片中消失（详情与来源仍可指认）。

每张卡 SHALL 有一个独立的「详情」按钮，点击在右栏打开工具详情，含四个 tab：Summary（人话摘要）、Payload（`tool/call.arguments`）、Result（`tool/result.outcome` + `content` + meta）、Timing（该 `step_id` 的 `step/start.ts` → `step/end.ts` 时长；未结束显示「进行中」）。S1 MUST NOT 显示 Schema tab（无工具描述协议来源）。右栏由独立按钮打开，点击摘要/chevron 只做行内展开。

#### Scenario: 每种工具都有渲染样例

- **WHEN** 依次回放 `bash`、`read`、`write`、`edit`、`grep`、`memory`、`goal`、`todo`、`ask_user`、`subagent`、未注册工具的 `tool/call` + `tool/result`
- **THEN** 每种至少渲染一张卡，未注册工具落通用卡，均不崩溃

#### Scenario: 失败同等可见

- **WHEN** `tool/result.outcome` 为非 `OK`（如 `PATH_NOT_FOUND`）
- **THEN** 卡片显示失败文案与失败色，高度与成功卡一致，结果全文可展开

#### Scenario: 取消戳

- **WHEN** 同一 `tool_call_id` 先有 `tool/call` 后有 `tool/cancelled`
- **THEN** 卡片显示取消态，不显示为成功

#### Scenario: 详情四 tab

- **WHEN** 点击某工具卡的「详情」按钮
- **THEN** 右栏显示 Summary / Payload / Result / Timing 四个 tab，且没有可编辑控件

### Requirement: 审批与问答接管 composer

`approval/request` 到达时，壳 SHALL 用审批条原位替换 composer 输入区（不新增画布占位卡）：显示被审工具名、命令或路径参数、理由标题与一次性 [批准] / [拒绝]；画布内对应工具卡 SHALL 只盖状态戳。点批准/拒绝 SHALL 走 `POST /api/sessions/{id}/approvals/{tool_call_id}`（`decision: "approve" | "deny"`）；durable `approval/response` 到达后 SHALL 恢复 composer 与原草稿、焦点。提交返回 `404`（其它客户端已裁决）时 MUST NOT 弹错误横幅，SHALL 让接管条优雅退场并以 durable 应答为准。审批期间 MUST NOT 允许发送普通消息。

审批条 SHALL 按 `health.capabilities.approval_timeout_seconds` 显示剩余时间：正整数倒计时，`0` 时正计时并显示「无限等待」与取消入口（`POST /cancel`）。倒计时归零 MUST NOT 视为批准；壳 SHALL 等待 durable `approval/response(UNAVAILABLE)` 并把工具卡标为「审批已超时，工具被拒」，同时显示「可再次发消息让模型重试」的文字引导（宿主无重发审批 API，S1 MUST NOT 提供假按钮）。`question/asked` 到达时 SHALL 用同款接管条显示问题与选项（或自由输入），提交走 `POST /api/sessions/{id}/questions/{question_id}`；`question/answered` 到达后答案 SHALL 以人类消息/结果定稿呈现。审批与问答的接管条一次只显示一个待决，按 `seq` 串行；前一个定稿后才显示下一个。

#### Scenario: 批准后恢复 composer

- **WHEN** 审批条显示时点击批准
- **THEN** 发出 `POST /approvals/{tool_call_id}`，`approval/response(APPROVED)` 到达后 composer 恢复先前草稿与焦点

#### Scenario: 拒绝不终止会话

- **WHEN** 点击拒绝
- **THEN** 工具卡标为被拒（`tool/result` 为 `DENIED_BY_APPROVAL`），该轮按宿主围栏以 `FENCE_DENIED` 收尾，会话仍可继续发消息

#### Scenario: 超时不是自动批准

- **WHEN** `approval_timeout_seconds` 为 5 且无人应答
- **THEN** 倒计时结束后不显示「已批准」；`approval/response(UNAVAILABLE)` 到达后工具卡显示「审批已超时，工具被拒」

#### Scenario: 无限等待有出口

- **WHEN** `approval_timeout_seconds` 为 0
- **THEN** 审批条显示正计时与「无限等待」，提供取消入口，不显示倒计时归零

#### Scenario: 竞态优雅退场

- **WHEN** 两个客户端同时批准同一 `tool_call_id`，本端提交收到 404
- **THEN** 接管条退场，不弹错误横幅，结果以 durable `approval/response` 为准

#### Scenario: 问答提交

- **WHEN** 收到 `question/asked` 并提交非空答案
- **THEN** 发出 `POST /questions/{question_id}`，`question/answered` 到达后答案只出现一次

### Requirement: 子代理呈现与父会话目录

`subagent` 工具调用 SHALL 渲染为专用工具卡：折叠行显示任务摘要（`tool/call.arguments.task` 首行）、耗时与状态；展开显示 `tool/result.content`（子会话最终文本）或失败原因。子代理会话 MUST NOT 出现在左栏（S0 已定），父会话头 SHALL 提供「子代理」目录：数据来自 `GET /api/sessions` 中 `parent_session_id` 等于当前会话 id 的条目，显示标题与状态，点击 SHALL 打开该子会话的只读回放（`/history/events`）。运行中的子会话不在 `/sessions` 中（宿主收尾才登记），目录 MUST NOT 伪造运行中条目；S1 MUST NOT 提供父画布内嵌实时流，也 MUST NOT 从工具事件推断子会话 id。

#### Scenario: 子代理卡显示最终文本

- **WHEN** 回放一次成功的 `subagent` 调用
- **THEN** 卡片折叠行显示任务首行，展开显示 `tool/result.content` 的最终文本

#### Scenario: 目录列出收尾后的子会话

- **WHEN** 当前父会话有两个已收尾子会话
- **THEN** 会话头目录显示两条，点击进入只读回放，且左栏仍不列它们

#### Scenario: 运行中子会话不伪造

- **WHEN** 子会话正在运行、尚未登记
- **THEN** 目录不显示它，也不出现「加载中」假行

### Requirement: Todo 计划条

壳 SHALL 把 `todos` 渲染为 composer 上方的计划条。唯一数据源是 durable 事件：`todo/updated` 到达时 SHALL 用其 `items` 整表替换（不合并），`turn/start` SHALL 清空为 `[]`。壳 MUST NOT 依赖 `session/projection` 帧（无 `id`/`seq`，属 ephemeral），MUST NOT 为 Todo 另发 `GET /projections/todos` 请求；只读回放同样只靠 durable 事件重建。空表 SHALL 自动隐藏整条计划条。非空时默认折叠为标题行 + 按状态计数，格式为「{completed} 完成 · {in_progress} 进行中 · {pending} 待办」，计数为 0 的段 MUST NOT 渲染；展开后逐项显示 `id` 与 `text`。

单项状态 SHALL 只用形状与字重区分：`pending` 空心圆环；`in_progress` 旋转指示器且该项文字加一档字重；`completed` 实心勾形且文字 muted、正常字重。MUST NOT 使用绿色勾或删除线；除错误态外 MUST NOT 引入语义色。计划条 MUST NOT 占用画布滚动的 DOM 身份，也 MUST NOT 在轮结束时自动展开全文。

#### Scenario: 空表自隐藏

- **WHEN** 当前轮的 `todos` 为 `[]`
- **THEN** composer 上方不出现计划条，也不留空白占位

#### Scenario: 计数与零段省略

- **WHEN** `todos` 含 1 个 completed、2 个 in_progress、0 个 pending
- **THEN** 折叠头显示 `1 完成 · 2 进行中`，不出现「0 待办」

#### Scenario: 整表替换而非累加

- **WHEN** 先收到含 3 项的 `todo/updated`，再收到含 1 项的 `todo/updated`
- **THEN** 计划条只显示后一份的 1 项，不残留前一份的 2 项

#### Scenario: 回放零投影请求

- **WHEN** 刷新页面并按游标重放，或打开一个已结束会话
- **THEN** 计划条计数与刷新前相同，网络记录里没有 `GET /projections/todos` 请求

### Requirement: Goal 目标区与轮次

壳 SHALL 从最后一条 `goal/updated` 派生当前目标快照（缺 `goal` 键表示没有目标，`null` 表示清除）；右栏 SHALL 提供可折叠的目标摘要条，显示 `objective`、`phase`、`rounds_started/max_rounds` 进度。目标轮次 SHALL 在画布内显示 `[轮 n/cap]` 分隔线，`n` 取该轮 `user/message.source.round`（`source.kind == "goal"`），`cap` 取生成该轮时快照的 `max_rounds`（按 `source.revision` 匹配；找不到当期快照时回落最新值）。壳 MUST NOT 把 `goal/updated` 的 `revision` 当作轮次。`source.kind == "goal"` 的 `user/message` MUST NOT 渲染为用户气泡，也 MUST NOT 把 `<goal_round>…</goal_round>` 正文当普通消息显示；只显示轮次分隔线（可附 objective）。

终态 SHALL 以画布轮末横幅呈现：`phase == "paused"` 显示「目标已暂停」；`phase == "blocked"` 且 `blocked_reason.code == "round-limit"` 显示「已用尽」+ `blocked_reason.message`；`phase == "blocked"` 且 `blocked_reason.code == "model-reported"` 显示「目标已阻塞」+ `blocked_reason.message`；`phase == "complete"` 显示「目标已完成」。MUST NOT 把 `blocked` 渲染成成功，MUST NOT 为进程内 `stalled` 编造 durable 横幅。

#### Scenario: 轮分隔逐轮递增

- **WHEN** 回放一个含 7 个 goal 轮次的会话，各轮 `round` 为 1..7
- **THEN** 画布依次出现 `[轮 1/8]` … `[轮 7/8]`，不跳号、不重复

#### Scenario: 进度取快照而非事件条数

- **WHEN** 同一 `revision` 内 `rounds_started` 从 2 推进到 3
- **THEN** 目标区进度显示 `3/8`，且不因 `revision` 未变而停在 2

#### Scenario: 额度用尽横幅

- **WHEN** `goal/updated` 的 `phase` 为 `blocked` 且 `blocked_reason.code` 为 `round-limit`
- **THEN** 显示「已用尽」与 `rounds_started/max_rounds`，不显示完成态样式

#### Scenario: 清除目标

- **WHEN** 收到 `goal/updated` 且 `goal` 为 `null`
- **THEN** 目标摘要条与轮次进度消失，后续普通轮不显示 `[轮 n/cap]`

#### Scenario: goal 轮不冒充用户消息

- **WHEN** 回放一个 `user/message.source.kind == "goal"` 的目标轮次
- **THEN** 画布只出现 `[轮 n/cap]` 分隔线，不出现用户气泡，也不出现 `<goal_round>` 原文

### Requirement: 文件变更与 Diff

壳 SHALL 只把**完整读取**的成功 `read` 结果作为 before 基线：`tool/call.arguments.offset` 缺省或为 `1`，且结果不含 `(Output capped…)` 截断尾注、单行未被截断。路径键 SHALL 做词法归一（去掉开头的 `./`、折叠重复 `/`）；壳只做词法归一，不复制宿主的 realpath/casefold。只有基线存在时才计算 Diff：`write` 用 `arguments.content` 作为 after；`edit` 在 before 上按 `old_string` → `new_string` 替换，`arguments.replace_all === true` 时替换全部，否则只允许唯一匹配（多处匹配时宿主已返回 `EDIT_TARGET_AMBIGUOUS`，壳 MUST NOT 生成 diff）。工具行 SHALL 对 write/edit 显示该文件的 `+n −n` 行级统计，并展开显示摘要 Diff。

右栏「代码变更」页 SHALL 提供三层视图：本次任务/轮的全部变更文件（路径 + 单文件 `+n −n`）→ 选中文件 → 完整行级 Diff。变更集合只来自 `read` / `write` / `edit` 事件，MUST NOT 把 `bash` 的写入算进统计；页面顶部 SHALL 常驻「bash 修改不计入变更统计」。**没有完整 read 基线时 MUST NOT 伪造 before**：显示「没有读取基线，无法比较」，只看 after 的增行。单文件超过 2000 行时 SHALL 截断并提示「Diff 已截断」，MUST NOT 冻结 UI。Diff MUST NOT 渲染工作区外路径的内容：以 `session/start.workspace` 为根做前缀判定，越界只显示路径。

#### Scenario: write 基于 read 基线

- **WHEN** 先 `read` 同一路径得到 3 行，再 `write` 5 行内容，其中 2 行相同
- **THEN** 行内统计与右栏 Diff 显示相应 `+3 −1`，旧 3 行来自 read 缓存

#### Scenario: 无基线不猜旧文

- **WHEN** 未经 `read` 直接 `write` 一个新路径
- **THEN** Diff 显示「没有读取基线，无法比较」，after 全部按新增行计，不显示任何虚构的删除行

#### Scenario: edit 的 before/after

- **WHEN** 先 `read` 含 `foo` 的文本，再 `edit` 把 `foo` 替换为 `bar`
- **THEN** Diff 中该行显示 `-foo` / `+bar`，未改动行保持不变

#### Scenario: bash 盲区提示

- **WHEN** 一轮里只有 `bash` 写入而没有任何 read/write/edit
- **THEN** 代码变更页为空，但顶部仍显示「bash 修改不计入变更统计」，不显示空白错误页

### Requirement: 围栏教学卡

壳 SHALL 把两类来源渲染为画布内独立教学卡：① `error/fence` 事件（`code ∈ OUTSIDE_WORKSPACE | SANDBOX_DENIES_WRITE | SANDBOX_UNAVAILABLE | APPROVAL_DENIED | APPROVAL_UNAVAILABLE`）；② `tool/result` 的 `outcome ∈ WRITE_WITHOUT_READ | STALE_EDIT`（这两者不落 `error/fence`）。卡片显示 `code`、`path`（缺失时用 `raw_path`）、`detail`。码→文案逐条固定：`OUTSIDE_WORKSPACE`→「只能读写会话工作区内的路径」；`SANDBOX_DENIES_WRITE`→「当前只读档位不允许写」；`SANDBOX_UNAVAILABLE`→「没有可用的受限执行器」；`APPROVAL_DENIED`→「人拒绝了这次操作」；`APPROVAL_UNAVAILABLE`→「问不到人，按拒绝处理」；`WRITE_WITHOUT_READ`→「先 read 再 write/edit」；`STALE_EDIT`→「文件已变，先重新 read」。围栏卡 MUST NOT 替换或隐藏配对的工具卡；同一 `tool_call_id` 的工具卡 SHALL 显示失败态，围栏卡与工具卡可同时存在。围栏卡 MUST NOT 触发全局 `error-row` 横幅。

#### Scenario: 写前必读不落 fence

- **WHEN** `write` 返回 `WRITE_WITHOUT_READ`，日志只有配对的 `tool/result`、没有 `error/fence`
- **THEN** 工具卡失败态保留，旁边出现教学卡并显示「先 read 再 write/edit」

#### Scenario: 越界写

- **WHEN** `write` 被拒并落 `error/fence(code=OUTSIDE_WORKSPACE, raw_path="../x")`
- **THEN** 教学卡显示该路径与「只能读写会话工作区内的路径」，不渲染工作区外文件内容，`data-testid="error-row"` 数量为 0

### Requirement: 工件与文件浏览

`present/artifact` SHALL 渲染为内联工件卡，显示 `title` 与 `path`；点击 SHALL 自动展开右栏并切到「工件」页。工件内容 SHALL 经控制面 `GET /api/sessions/{id}/artifacts/{path}`（携带用户 Bearer，路径按 `/` 分段逐段 `encodeURIComponent`）读取：图片（png/jpg/jpeg/webp/gif）以 object URL 显示并适应面板宽度；Markdown、纯文本、HTML/SVG SHALL 以只读源码呈现（端点统一返回 `text/plain`）；未知扩展名 MUST NOT 渲染源码，只显示「不支持的类型，在终端打开」。MUST NOT 把 HTML/SVG 注入 `innerHTML` 或同源 iframe。已结束会话的工件同样可读（宿主从会话索引取工作区）。

`read` / `write` / `edit` / `present` 的卡片 SHALL 提供「打开文件」，在右栏「文件」页只读显示当前内容；文件页头部显示工作区相对路径，正文等宽、只读，MUST NOT 提供接受/拒绝、回滚或保存按钮。错误文案逐字固定：400→「路径越界」、403→「拒绝访问」、404→「文件不存在」、415→「不支持的类型，在终端打开」；都在右栏内显示，MUST NOT 弹全局错误。

#### Scenario: present 工件可读

- **WHEN** 会话落一条 `present/artifact(path="out/report.md", title="报告")`，该文件存在
- **THEN** 画布出现「报告」卡，点击后右栏工件页显示文件源码，路径与标题一致

#### Scenario: 未知类型降级

- **WHEN** 打开一个扩展名不受支持的工件（端点 415）
- **THEN** 右栏逐字显示「不支持的类型，在终端打开」，不渲染任何源码

#### Scenario: 图片不走 innerHTML

- **WHEN** 工件是 png
- **THEN** 通过鉴权 fetch 得到 blob 并以 object URL 渲染 `<img>`，页面不出现该图片的 data URI 注入到 HTML 元素

#### Scenario: 文件不存在

- **WHEN** 点击一个已被删除的路径
- **THEN** 右栏显示「文件不存在」与该路径，画布与其他面板不受影响

### Requirement: 正文内链

壳 SHALL 只把显式 Markdown 链接 `[text](target)` 识别为可点击链接。`target` 为工作区相对路径（可带 `#L<行号>`）时，点击 SHALL 打开右栏文件页并滚动到该行；`target` 不存在时右栏显示「文件不存在」与路径，不弹全局错误。`http(s)` 链接 SHALL 在新标签打开并带 `rel="noopener noreferrer"`；`file://`、`javascript:`、`data:` SHALL 不渲染为可点击链接。裸路径文本 MUST NOT 自动变成链接。

#### Scenario: 相对路径内链

- **WHEN** 回答包含 `[看这里](docs/a.md#L10)` 且文件存在
- **THEN** 点击后右栏文件页打开 `docs/a.md` 并定位到第 10 行

#### Scenario: 危险协议

- **WHEN** 回答包含 `[x](javascript:alert(1))`
- **THEN** 该文本不渲染为链接，点击不执行脚本

#### Scenario: 外部链接

- **WHEN** 回答包含 `[官网](https://example.com)`
- **THEN** 点击在新标签打开，`rel` 同时含 `noopener` 与 `noreferrer`

### Requirement: `@` 路径提示

composer 在光标前的 token 以 `@` 开头时 SHALL 弹出说明浮层：「输入工作区内相对路径，模型会用 read 读取」。提示 SHALL 只做说明与高亮，MUST NOT 发起文件列举请求、MUST NOT 插入补全项；继续输入或按 Escape SHALL 关闭浮层且不清空草稿。

#### Scenario: 输入 @ 只提示

- **WHEN** 用户在空 composer 输入 `@`
- **THEN** 出现说明浮层，网络面板没有新的文件列举/搜索请求

#### Scenario: Escape 关闭保留草稿

- **WHEN** 输入 `@docs/a.md` 后按 Escape
- **THEN** 浮层关闭，composer 仍保留 `@docs/a.md`

### Requirement: 右栏页签与自动展开

右栏 SHALL 默认折叠，提供「文件 / 代码变更 / 工件 / 工具详情」四个页签，目标摘要条位于页签上方并可折叠。点击「打开文件」「查看变更」「工件卡」「工具详情」SHALL 自动展开右栏并切到对应页签；展开状态与选中页按会话持久化（由 `runtime` 层写 localStorage，`stores` MUST NOT 直接访问 localStorage），切换会话 MUST NOT 强行关闭。摘要行/chevron 点击 MUST 只做行内展开，MUST NOT 打开右栏；右栏只由独立按钮或卡片动作打开。S2 MUST NOT 提供拖拽调宽、跨平台快捷键与移动抽屉（S3）。

#### Scenario: 工件卡切页签

- **WHEN** 右栏折叠且用户点击画布工件卡
- **THEN** 右栏展开并选中「工件」页，其他页签内容不被销毁

#### Scenario: 展开状态按会话保存

- **WHEN** 会话 A 展开右栏后切到会话 B，再切回 A
- **THEN** A 的右栏仍为展开，B 保持自己的状态

