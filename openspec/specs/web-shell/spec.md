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

Composer SHALL 在输入为空时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages`）。非空发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」且保留草稿可见性；`429 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复。Enter SHALL 发送、Shift+Enter SHALL 换行。会话 `ended` 或只读回放时 Composer SHALL 禁用并说明原因。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `429 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容仍在 Composer 中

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

