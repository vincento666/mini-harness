# mini-harness 网络异常处理审计（发送 / 接收 / provider / 恢复）

- **审计基线**：`integration/nightly-2026-12-18` @ `24db8fe4c7a796a719b05400f5f79d68056c0195`
- **方式**：只读。用临时 worktree 检出该 commit 逐行读代码；未改代码、未推分支、未在审计分支上提交。
- **证据等级**：`measured(code)` = 逐行读实现；`measured(test)` = 仓库内已有判据；`inferred` = 由代码路径可推出、但没有直接执行证据。
- **说明**：本报告按用户两次追加的口径定稿：① 发送失败的消息要能在原气泡下方「重新发送 / 编辑」；② 编辑是**原地内联编辑**并就地替换，不是把内容放回 composer；③「产物回退」是明确非目标；④ 断线后必须能补拉，不能把这一轮判死。
- **行号说明**：工作区当前 checkout 是 `main`，与 nightly 有 100 个文件差异；本报告所有行号都来自上述 commit 的临时 worktree，链接指向该 commit 的 GitHub 快照，不要拿本地 `main` 的行号对照。

---

## 0. 结论先行

| 能力 | 结论 | 一句话证据 |
|---|---|---|
| 发送侧重试 | **没有** | `requestSendMessage` 只发一次 `fetch`，无重试、无 `AbortSignal`、无幂等键 |
| 发送幂等键 | **没有** | `POST /messages` 只读 `content` / `attachments`；`submit_message` 直接起轮或入队 |
| 发送退避 / 上限 | **没有** | 不存在发送重试循环，自然也没有退避与上限 |
| 发送失败保留草稿与附件 | **部分** | 同页内存里保留（Composer 只在 2xx 清空）；刷新后草稿与附件列表都丢；没有失败气泡 |
| SSE 自动重连 | **有** | `connectLiveSession` 无限重连，1/2/4…30s 退避 |
| SSE cursor 续传 | **有** | 重连带 `Last-Event-ID: <lastSeq>`，URL 不带 `from` |
| 重连去重 | **有** | reducer 按 `seq` 去重，`seq <= lastSeq` 丢弃 |
| 断线期间事件是否丢 | **部分** | durable 事件不丢；但收到 `stream/end(slow_consumer)` 后壳按终态处理，不再补拉 |
| `NETWORK_ERROR` 立即停轮 | **有** | `PROVIDER_TRANSPORT` / `PROVIDER_TIMEOUT` 命中即 `step/end` + `stop_reason=NETWORK_ERROR`，不续步 |
| provider 重试与退避 | **部分** | 429/5xx 立即重发一次；超时/连接重置**不重试**；无 `Retry-After`、无退避 |
| 重试是否重复计费 / 重复工具副作用 | **部分** | 自动重试发生在工具派发之前，不重复执行工具；失败尝试的 usage 不入账；但手动重发整条消息会重跑工具，且 provider 侧无幂等键 |
| 客户端刷新后恢复 | **部分** | 会话内容可 snapshot + 全量回放补齐；未发送的草稿/附件/失败消息不能恢复 |
| 宿主重启后恢复 | **部分** | 优雅退出会写 `session/end`，可 `resume`；硬杀留下未闭合日志，重启后**不进列表、不能 resume、不能 `/history/events`** |
| 未完成的轮能否继续 | **没有** | `resume` 只把会话置回 idle；没有步级检查点，不能续跑在途轮，只能重发新消息 |
| 用户可见失败状态 | **部分** | 发送失败只有一行红字（网络错误固定「请求失败」）；轮失败有错误行与「无法联网」；没有重试按钮/倒计时；断线只有「连接中断，正在恢复…」 |

**一句话结论**：接收侧的 durable 续传已经做对，宿主也有 `Last-Event-ID` / `?from` 游标；真正的缺口集中在**发送侧没有幂等与失败消息模型**、**终态 `slow_consumer` 把仍在跑的轮判死**、**provider 传输层没有退避**、**硬杀日志不可见**，以及**失败态没有可操作的出口**。

---

## 1. 发送侧：`POST /sessions/{id}/messages`

### 1.1 网络失败（连接重置、超时、5xx）时壳是否重试

**结论：没有。**

- 发送只有一个出口，单次 `fetch`，没有任何重试循环：
  - [`shell/src/runtime/controller.ts:116-132`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/controller.ts#L116-L132) `requestSendMessage` → `requestJson` → `request`。
  - [`shell/src/runtime/http.ts:61-68`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/http.ts#L61-L68) 唯一的 `fetch` 包装，没有重试、没有超时、没有 `AbortSignal`。
- 调用方失败即返回 `"error"`，不做第二次尝试：
  - [`shell/src/stores/app.ts:1086-1098`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L1086-L1098)。
- 控制面反代同样不重试：上游连接失败直接 502：
  - [`src/mini_harness/cli/web.py:350-358`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/web.py#L350-L358)。

### 1.2 有没有幂等键防重复入队

**结论：没有。**

- 请求体只有 `content` 与可选 `attachments`，没有客户端消息 id / 幂等键：
  - [`shell/src/runtime/controller.ts:121-131`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/controller.ts#L121-L131)。
  - [`src/mini_harness/cli/host.py:984-1024`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L984-L1024) 只解析 `content` / `attachments`。
- 宿主侧 `submit_message` 没有去重表：空闲就 `_begin_turn`，忙且队列空就入队，队列满就 429：
  - [`src/mini_harness/session/host.py:984-1002`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L984-L1002)。
- 因此「服务端已落 `user/message`，但 202 响应在网络上丢了」这种经典场景无法区分：用户点重试就会再起一轮或再入队一条，**重复入队真实存在**。队列深度只有 1，忙时第二次会 429（`session/host.py:994-999`），但首轮很快结束时第二次会真的再跑一轮。
- 还有一条同源的重复路径：Composer 在发送在途时没有 busy 标志，也不禁用输入（`Composer.tsx:411-465`），连续按 Enter 会在 202 返回前发出两次；没有幂等键时这就是两条消息。
- 乐观气泡的对账也只按正文匹配：`reconcilePending` 找「seq 在基线之后、`content` 相同」的 `user/message`（[`core/pending.ts:16-30`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/core/pending.ts#L16-L30)）。同一正文连发两次会互相收口，无法区分两条消息；引入 clientId 后对账应改成按 id。

### 1.3 重试上限与退避

**结论：没有。** 不存在发送重试循环，所以没有上限、没有退避、没有 `Retry-After`。

### 1.4 失败后草稿与附件是否保留

**结论：部分。**

- **同页内存保留**：Composer 只在 `sent` / `queued` 时清空正文与附件：
  - [`shell/src/components/Composer.tsx:459-464`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/components/Composer.tsx#L459-L464)。
  - 附件在组件本地 state（[`Composer.tsx:117`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/components/Composer.tsx#L117)），失败后仍带 `remoteId`，再次提交不会重复上传（`Composer.tsx:368-409`）。
- **刷新后丢失**：草稿存在 zustand 内存（[`shell/src/stores/app.ts:246`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L246)、`setDraft` 在 `1191-1193`），store 是普通 `create`，没有 persist 中间件（[`app.ts:360`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L360)）；`runtime/prefs.ts` 的持久化键只有右栏/布局/设置/工作区/归档，没有 drafts。
- **没有失败气泡**：乐观气泡只在 202 之后创建（[`app.ts:1054-1078`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L1054-L1078)），失败路径只写 `composerError`；画布只渲染已受理的 `pending`（[`SessionCanvas.tsx:656-671`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/components/SessionCanvas.tsx#L656-L671)）。所以「发送失败的消息」目前**没有可挂按钮的载体**。
- **附件过期**：上传成功后宿主只在**内存句柄**里登记附件（[`host.py:954-982`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L954-L982)）；跨重启只从 **`user/message` 记录**回填（[`session/host.py:1305-1330`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L1305-L1330)）。如果消息发送失败、附件从未进入 `user/message`，宿主重启后该 id 不在登记表里，重发会 400：
  - [`host.py:1016-1022`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1016-L1022) 返回 `INVALID_ARGUMENT: 附件 … 不是本会话上传过的 id`。
  - 附件 id 是内容 sha256，重新上传同一份字节会得到同一个 id（[`attachments.py:30-31`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/attachments.py#L30-L31)、`114-119`），所以「提示重新上传」在协议上是可行的。

---

## 2. 接收侧：`GET /sessions/{id}/events`（SSE）

### 2.1 断线后是否自动重连

**结论：有，且无上限。**

- [`shell/src/runtime/controller.ts:480-517`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/controller.ts#L480-L517)：`for (;;)` 循环，非 401 的异常一律 `attempt += 1`、`connectionLost`、`wait(backoff)` 后重来。
- 退避是 1/2/4/8/16/30… 上限 30s： [`shell/src/core/connection.ts:20-25`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/core/connection.ts#L20-L25)。
- 只有 `stream/end`、401 或主动 abort 会退出循环（`controller.ts:499-515`）。

### 2.2 重连是否带 cursor 续传

**结论：有。**

- 重连请求带 `Last-Event-ID: <lastSeq>`，且 URL 不带 `from`：
  - [`controller.ts:354-366`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/controller.ts#L354-L366)。
  - 游标来源是投影的 `lastSeq`： [`stores/app.ts:444-452`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L444-L452)。
- 宿主 `_cursor` 优先 `?from`，其次 `Last-Event-ID`，都是从该 seq **之后**开始（半开）：
  - [`src/mini_harness/cli/host.py:357-366`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L357-L366)。
- 注意 `?from=0` 也是排他的，会丢 `seq=0`；壳规避了这一点（无游标首连 + `Last-Event-ID` 重连）。
- **实测判据**：E2E 断线场景验证了重连请求不带 `from`、带 `Last-Event-ID: <cursor>`，恢复后消息不重不漏：
  - [`shell/e2e/session-stream.spec.ts:164-204`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/e2e/session-stream.spec.ts#L164-L204)（`measured(test)`）。

### 2.3 是否去重、顺序保证

**结论：有按 seq 去重；顺序依赖到达顺序。**

- reducer 唯一入口：`seq <= lastSeq` 丢弃，`lastSeq` 只增：
  - [`shell/src/core/reduce.ts:13-40`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/core/reduce.ts#L13-L40)。
- 宿主按 `read_events` 的日志顺序发送 backlog，再按订阅队列顺序发送增量（[`host.py:1298-1371`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1298-L1371)），所以正常路径是升序。
- reducer 不做乱序缓冲：如果真出现「先到 seq=5、后到 seq=4」，4 会被当旧帧丢弃。当前传输路径不会制造这种乱序，这是防御性缺口，不是现网故障。

### 2.4 断线期间的事件会不会丢

**结论：durable 事件不丢；但终态断线后壳不再补拉，这才是真缺口。**

- 所有正文/工具片段都以 durable `assistant/chunk` 落盘（[`session/stream.py:3-4`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/stream.py#L3-L4)、`107-121`；[`cli/main.py:432`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/main.py#L432)），重连从 cursor 回放能补齐。
- todos 投影在重连时从 backlog 重算（[`host.py:1293-1317`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1293-L1317)）。
- **真缺口**：宿主对慢消费者会主动发 `stream/end(slow_consumer)` 并断开（[`host.py:1330-1345`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1330-L1345)；队列上限 1024，[`session/host.py:75`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L75)、`653-671`）。这个 `stream/end` **不是轮结束**，会话通常还在跑；但壳把它当终态：
  - `onEnd` → `connectionEnded`（[`controller.ts:375-379`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/runtime/controller.ts#L375-L379)、`499-503`）；
  - 画布显示「服务器因消费过慢断开」（[`SessionCanvas.tsx:36-49`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/components/SessionCanvas.tsx#L36-L49)）；
  - 不会自动重连，也不会退回 `/history/events` 补拉；用户点同一个会话也不会重启流（`selectSession` 同 id 直接 return，[`app.ts:846-848`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L846-L848)）。
  - 结果：**这一轮在界面上被判死，直到用户切走再切回或刷新**。

### 2.5 「连接中断，正在恢复…」背后的真实行为

- 文案在 [`shell/src/components/SessionCanvas.tsx:551-554`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/components/SessionCanvas.tsx#L551-L554)。
- 真实行为：无限指数退避重连，`Last-Event-ID` 续读；**没有次数上限、没有倒计时、没有放弃按钮、没有错误原因**。端点长期 404/429/500 时，用户会永久看到这句话（前次审计 S-06 已记账：`docs/review/full-audit-2026-12-16.md:386-393`）。
- 另外 `onOpen` 会把 `attempt` 清零（`controller.ts:493-496`），如果服务端接受连接后立刻断，退避会一直停在 1s，而不是继续退到 30s。

---

## 3. Provider 请求：`NETWORK_ERROR` 与重试

### 3.1 `NETWORK_ERROR` 当前是否立即停轮

**结论：是。** 但它只停这一轮，不杀会话。

- 传输层/超时失败码命中 `NETWORK_FAILURE_CODES`：
  - [`src/mini_harness/loop/turn_loop.py:123-124`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/loop/turn_loop.py#L123-L124)。
- `_provider_error` 直接写 `error/model` + `step/end` 并返回 `TurnOutcome(stop_reason=NETWORK_ERROR)`，不续步：
  - [`turn_loop.py:809-855`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/loop/turn_loop.py#L809-L855)。
- `NETWORK_ERROR` 在 `STOP_REASONS` 词表内（`turn_loop.py:102`），所以宿主不会把会话标成 `ended`，只回到 idle：
  - [`src/mini_harness/session/host.py:1085-1105`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L1085-L1105)。

### 3.2 有没有重试与退避

**结论：部分。429/5xx 立即重发一次；超时/连接重置不重试。**

- 可重试判定只有 429 与 5xx：
  - [`src/mini_harness/provider/openai_compat.py:200-202`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/provider/openai_compat.py#L200-L202)。
- 非流式：第一次 429/5xx 后立刻再 POST，第二次仍可重试就返回 `PROVIDER_HTTP_STATUS`：
  - [`openai_compat.py:596-624`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/provider/openai_compat.py#L596-L624)。
- 流式：第一次 429/5xx（且本步还没有 attempt）递归重发一次；400 不认 `stream_options` 时还有一次「去掉该字段」的回退（不是错误重试）：
  - [`openai_compat.py:643-690`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/provider/openai_compat.py#L643-L690)。
- 超时与传输错误直接塌成失败，没有重试：
  - [`openai_compat.py:776-787`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/provider/openai_compat.py#L776-L787)。
- httpx 超时是 120s（[`openai_compat.py:45`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/provider/openai_compat.py#L45)）；它是连接/读/写各阶段的超时，流式下是「每次读」的上限，不是整条流的总时长。
- 全仓 `src` 没有读取 `Retry-After`；只有 CLI 限流响应会写这个头（`cli/host.py:282-285`、`cli/web.py:313`）。
- 重试之间**没有 sleep**：`model/retry` 事件只带 `step_id` / `attempt` / `status`（[`turn_loop.py:639-646`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/loop/turn_loop.py#L639-L646)），不带等待时长，所以壳也无法显示倒计时。

### 3.3 哪些错误码可重试，哪些不该重试

| 类别 | 现状 | 证据 |
|---|---|---|
| 429 | 可重试，一次，立即 | `openai_compat.py:200-202`、`596-624`、`670-687` |
| 5xx | 可重试，一次，立即 | 同上 |
| 超时 | **不重试**，直接 `PROVIDER_TIMEOUT` | `openai_compat.py:776-779` |
| 连接重置 / 传输错误 | **不重试**，直接 `PROVIDER_TRANSPORT` | `openai_compat.py:780-781` |
| 400 / 401 / 402 / 404 等 4xx | 不重试 | `_retryable` 只认 429/5xx |
| 400 `stream_options` 不认 | 一次性回退（去掉字段再试） | `openai_compat.py:647-667` |
| 上下文超限 | 压缩后重试一次（上限 1） | `turn_loop.py:970-1047` |

### 3.4 重试是否会重复计费或重复产生工具副作用

**结论：自动重试不会重复工具副作用；但计费与手动重发有风险。**

- 自动重试发生在 `model/response` 解析之前，工具派发在解析之后（[`turn_loop.py:1721-1734`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/loop/turn_loop.py#L1721-L1734)），所以不会因为 429/5xx 重发而多执行一次工具。
- 失败尝试的 usage 不写进 `model/retry`，也不进 `model/response`；壳侧的「每个 step 都有响应」完整度判断会看到这一步最终只有一次成功响应（前次 s5 审计已记录这条简化）。
- **计费**：provider 侧没有幂等键；一次 5xx 可能已经被上游计费，重发会再发一次请求。失败尝试的 token 不在迷你日志的 usage 里，无法对账。
- **手动重发整条消息**：会从 `turn/start` 重新跑一轮，之前的工具副作用不会回滚，工具可能再执行一次。这是「不续跑在途轮、只重发」的必然代价（见第 4 节）。

---

## 4. 会话恢复：宿主重启 / 客户端刷新 / `resume` 覆盖范围

### 4.1 客户端刷新

**结论：会话内容可补齐；未发送的东西不能。**

- 刷新后重新打开会话：先 `GET /events?snapshot=1` 拿消息基线，再开无游标 `/events` 全量回放 + 直播：
  - [`shell/src/stores/app.ts:425-457`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/shell/src/stores/app.ts#L425-L457)。
- 回放按 `seq` 去重，刷新前后消息序列一致（规格 `openspec/specs/web-shell/spec.md:213-240` 有判据；E2E `session-stream.spec.ts:150-161`）。
- 刷新会丢：Composer 草稿（内存 store）、未发送的附件列表（组件 state）、失败消息（根本没有持久化模型）。

### 4.2 宿主优雅重启

**结论：已结束会话可恢复；在途轮不能续跑。**

- `SIGINT` / `SIGTERM` 会触发 `shutdown(state)`（[`cli/host.py:1524-1539`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1524-L1539)、`1588-1597`）。
- `shutdown` 会取消在途轮、等它写完收尾记录，再为每个会话写 `session/end`：
  - [`session/host.py:1333-1368`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L1333-L1368)。
- 下次启动只索引「末条是 `session/end`」的日志（[`session/host.py:221-252`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L221-L252)），所以优雅重启后这些会话可列出、可 `resume`。
- 在途轮在 `shutdown` 里被取消，收尾后会话是 idle/ended；`resume` 只是把会话置回 idle 或从日志重装配，**不会接着跑被取消的那一轮**（`session/host.py:1182-1205`）。

### 4.3 宿主硬杀 / 崩溃

**结论：未闭合日志在 Web 壳里不可见，这是最硬的一处恢复缺口。**

- 索引只收尾部闭合的日志；硬杀留下的日志末条不是 `session/end`，直接跳过（[`session/host.py:221-252`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/session/host.py#L221-L252)）。
- `GET /sessions` 只合并索引与活句柄（[`cli/host.py:662-667`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L662-L667)），所以这类会话**不出现在列表里**。
- `GET /events` 只认活句柄，否则 404（[`host.py:1241-1245`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1241-L1245)）。
- `GET /history/events` 对不在索引里的 id 也 404（[`host.py:1203-1209`](https://github.com/vincento666/mini-harness/blob/24db8fe4c7a796a719b05400f5f79d68056c0195/src/mini_harness/cli/host.py#L1203-L1209)）。
- 唯一出口是 CLI 的 `--resume` 缺口处理（代码注释明说 `session/host.py:1185-1189`），Web 壳没有。
- 如果宿主只是重启而会话已结束（优雅退出、无在途轮），则没有这个问题；**「未完成的轮」在硬杀场景下既不能继续，也不能补拉**。

### 4.4 `resume` 覆盖到什么程度

**覆盖：**
- 同进程已结束的会话置回 idle（`session/host.py:1191-1202`）。
- 跨重启：从 `session/start` 恢复工作区/围栏/模型设置，以最后一条 `model/request` 覆盖模型选择、以最后一条 `turn/start` 覆盖权限（`session/host.py:1208-1302`）。
- 从日志恢复 turns/steps 计数（`session/host.py:1295-1297`）。
- 从 `user/message` 回填附件登记（`session/host.py:1305-1330`）。
- 恢复标题（`session/host.py:1299-1301`）。

**不覆盖：**
- 在途轮本身（没有步级检查点）。
- 在途审批/问答的等待者（宿主重启后 future 不存在；优雅退出时已塌成 `UNAVAILABLE`）。
- 客户端草稿、未发送附件、失败消息。
- 硬杀造成的未闭合日志（直接 404）。

---

## 5. 用户可见状态

| 场景 | 界面给了什么 | 证据 |
|---|---|---|
| 发送网络失败 | 一行红字 `请求失败`（非 `ApiError` 固定文案），没有错误码、没有重试按钮、没有倒计时；正文仍在 composer | `app.ts:90-93`、`1096-1097`；`Composer.tsx:546-550` |
| 发送业务失败 | `CODE: detail` 一行红字（如 `SESSION_BUSY` 显示「上一条还在跑」） | `app.ts:1092-1096` |
| provider 429/5xx 重试 | 状态行「正在重试（第 N 次）」；成功后留一条静态「已重试（第 N 次）」；**没有倒计时** | `shell/src/core/phases.ts:207-215`、`core/transcript.ts:323-327` |
| provider 最终失败 | 画布错误行（含 code/detail）+ 轮尾「无法联网」/「模型出错」；没有重试按钮 | `core/transcript.ts:469-477`、`core/groups.ts:188-205` |
| SSE 断线 | 黄条「连接中断，正在恢复…」；没有次数、没有原因、没有放弃/重试按钮 | `SessionCanvas.tsx:551-554` |
| `stream/end` | 终态标签（会话已结束 / 服务器因消费过慢断开 / 连接终止（code））；没有重新连接按钮 | `SessionCanvas.tsx:36-49`、`557-565` |
| 自动 resume 失败 | `resumeError` 一行 + 「重试」按钮（这是壳里少见的可操作重试） | `Composer.tsx:530-543`、`app.ts:1313-1323` |
| 整页 bootstrap 失败 | 全屏错误 + 「重试」 | `shell/src/App.tsx:390-404` |

`notify.ts` 只在页面不在前台且有通知权限时发桌面通知（`本轮已停止：无法联网`），不是页面内可操作状态（`shell/src/core/notify.ts:38-39`）。

---

## 6. 用户追加的两条「必须补」：现状、改动面、日志层处理

### 6.1 必须补 A：发送失败气泡 +「重新发送」+ 原地内联「编辑」

#### 现状核对

| 要求 | 现状 | 证据 |
|---|---|---|
| 失败消息有气泡 | **没有**：失败时只写 `composerError`，没有本地消息实体 | `app.ts:1086-1098`；`SessionCanvas.tsx:656-671` |
| 气泡下有「重新发送」 | **没有** | 全仓 `shell/src` 无 `重新发送` / `resend` |
| 气泡下有「编辑」 | **没有** | 全仓 `shell/src` 无消息编辑 |
| 重新发送用同一正文与附件 | **没有入口**；Composer 里再按一次 Enter 会重新走 `uploadAll`（附件已带 `remoteId` 不会重传），但不是同一条消息的语义 | `Composer.tsx:368-409`、`459-464` |
| 带幂等键 | **没有** | 见 1.2 |
| 附件过期提示重传 | **没有**：只显示后端原始 400 文案 | `host.py:1016-1022`；`app.ts:1096` |
| 失败态刷新后仍可见 | **没有**：草稿/附件/失败消息都不持久化 | `app.ts:246`、`360`；`Composer.tsx:117` |
| 编辑后不追加新气泡 | **没有编辑功能**；且当前 `pending` 只按内容对账，没有 client id | `core/pending.ts:3-30` |

#### 内联编辑需要的前端状态

建议新增一个**本地 outbox**（只在壳侧，不写日志）：

```ts
type FailedMessage = {
  clientId: string;          // UUID；同时是幂等键的载体
  sessionId: string;
  content: string;
  attachments: Array<{
    id: string;              // 宿主附件 id（sha256）
    name: string;
    mime: string;
    bytes: number;
    file?: File;             // 仅同页内存；刷新后没有
  }>;
  error: { code: string | null; detail: string };
  createdAt: number;
  status: "failed" | "sending";
  replacedSeq?: number;      // 若原消息其实已落盘，用它隐藏旧气泡
};
```

- Store：`failedOutbox: Record<sessionId, FailedMessage[]>`；只有一条 `editing: { clientId, text }`（同时只编辑一条）。
- 持久化：`shell:outbox:<sessionId>:1` 写 localStorage（正文 + 附件元数据 + 宿主 id；`File` 不可序列化，刷新后只能提示重传）。现有 `runtime/prefs.ts` 已是唯一的 localStorage 边界，照它的 schema 模式加即可。
- 渲染：`SessionCanvas` 在 `pending` 之后追加失败气泡；气泡内是普通只读态（正文 + 附件 tag + 错误行 + 两颗按钮），点「编辑」在同一位置展开 `textarea`（带原正文与附件 tag）和「保存 / 取消」。**不跳回底部 Composer**。
- 重新发送：用同一个 `clientId` / 幂等键、同一份 `content` 与附件 id 重发；成功后把该条从 `failed` 改为 `sending`，**复用同一个气泡位置**，不另建 `pending` 条目；等 durable `user/message` 到达后收口。
- 编辑保存：用新正文 + 新幂等键（内容变了，不能复用旧键）；`clientId` 不变、气泡位置不变；成功后同样原地转 `sending`，不追加第二个气泡。
- 附件过期：捕获 400 `INVALID_ARGUMENT` 且 detail 含附件 id（或新增专用错误码），把对应附件标 `needsReupload`，显示「附件已过期，请重新上传」+ 文件选择器；正文不清空。因为附件 id 是内容 sha256，重传同一份字节会得到同一个 id，重传后可以直接重发。
- 刷新恢复：从 localStorage 水合 outbox；`status === "sending"` 的条目在加载时按「未知结果」处理——有幂等键就可以安全地自动重发一次，服务端返回原受理结果；没有幂等键就只能提示用户手动重试（会重复入队）。

#### 与现有 `POST /messages` 幂等能力的关系

**现状是零幂等**。要做「重新发送不重复入队」，必须给 `POST /messages` 加幂等：

1. 客户端为每条待发消息生成 `clientId`（UUID），首次发送就带上；失败后持久化在 outbox 里。
2. 传输：`Idempotency-Key: <clientId>` 请求头（或 body 里的 `client_message_id`）。
3. 宿主：`_post_message` 在**解析/校验附件之前**先查 `(session_id, key)` 表；命中就直接返回原来的 `{turn_id, cursor, queued}` 202，不再 `submit_message`。
4. 持久化：`user/message.payload` 追加可选 `client_message_id`（加法字段，protocol 仍为 1；见 `openspec/specs/host-protocol/spec.md:54,61-64`）。启动/`resume` 时扫 `user/message` 重建 key 表，参照 `_seed_attachments` 的做法（`session/host.py:1305-1330`）。
5. 冲突：同一个 key、不同内容 hash → `409 IDEMPOTENCY_CONFLICT`（新增错误码属于加法兼容）或复用 `INVALID_ARGUMENT`。
6. 注意顺序：必须先查 key 再校验附件；否则「第一次已成功、宿主重启后附件登记丢失」的重试会在幂等命中之前被 400 挡住。

最小可行范围：只给 `POST /messages` 加，不动 `/commands`、`/approvals`、`/questions`（它们不是重复入队的同一类风险）。

#### 与「不追加新气泡」冲突时，日志层怎么处理

- 日志只追加（不变量 A），所以**重发/编辑成功必然写入一条新的 `user/message`**；不新增 durable 事件类型。
- 新增的只是 `user/message.payload` 的可选字段（`client_message_id`，可选 `replaces`）。按 `host-protocol` 的版本策略，这是加法变化，`protocol` 保持 `1`，旧日志缺字段仍合法（`openspec/specs/host-protocol/spec.md:54,61-64`）。
- 壳侧用 `client_message_id` 把 durable 记录映射回原气泡：原失败气泡在**同一位置**被替换成新消息，而不是在末尾再长一个。在「只编辑失败消息」的范围内，失败消息位于本地 outbox 的末尾，本地渲染位置与替换位置一致；如果失败发生时上一轮还在输出，durable 记录会先出现在它上方，替换时以 `clientId` 定位而不是按「最后一行」定位。
- 如果第一次其实已落盘、只是响应丢了：日志里会有一条旧 `user/message` 和一条编辑后的新 `user/message`。按「不做产物回退」的非目标，**不重写模型上下文**：旧记录仍在上下文里，壳用 `replacedSeq` 隐藏旧气泡，并在编辑后的气泡上标注「此前的回复/工具结果可能基于旧内容生成」。若以后要让模型只看到编辑后的版本，才需要 `fold` 跳过 `replaces` 目标——那是上下文重写，和产物回退同族，另立决策。
- 如果原消息从未落盘：日志里只有编辑后的一条，壳不存在「旧气泡」冲突。
- 因为范围限定在**发送失败**的消息，绝大多数情况下这一轮根本没有跑过，也就不存在下游产物；只有「其实已受理、只是响应丢了」的边界情形才会有旧记录与旧产物，这时才需要那句 UI 标注。
- 不建议为编辑新增 `message/edited` 之类的 durable 事件：会让 `protocol` 必须升到 2（`host-protocol` 明确「新增 durable 事件类型」是破坏性变化），而 UI 只需要本地状态。

### 6.2 必须补 B：回传失败但日志已有后续事件时，必须能补拉

#### 现状核对

| 问题 | 现状 | 证据 |
|---|---|---|
| `/events` 是否支持 `Last-Event-ID` / cursor | **支持**；`?from` 覆盖 header，都是半开（只发 `> N`） | `cli/host.py:357-366` |
| `/events` 对未登记 id | **404** | `cli/host.py:1241-1245` |
| `/history/events` 的游标语义 | `?from=N` **含 N**（方便 `from=0` 拿全量）；`Last-Event-ID: N` 是半开 | `cli/host.py:369-384` |
| 壳流中断后走重连还是全量回放 | **重连 `/events` 带 cursor**；只有已结束/子代理会话才走 `/history/events` 全量回放 | `app.ts:387-417`、`425-457` |
| 去重与顺序 | 按 `seq` 去重；顺序依赖到达顺序 | `core/reduce.ts:13-40` |
| 断线期间 durable 事件能否补齐 | **能**（E2E 已验证） | `shell/e2e/session-stream.spec.ts:164-204` |
| 会不会重复触发工具副作用 | **不会**：回放只重放 `tool/call` / `tool/result` 记录，工具不重新执行 | `cli/host.py:1298-1317`；`turn_loop.py:1721-1734` |
| `slow_consumer` 后是否补拉 | **不补**：壳按终态处理，会话可能还在跑 | `controller.ts:499-503`；`SessionCanvas.tsx:36-49` |
| 硬杀后能否补拉 | **不能**：未闭合日志不进索引，`/events` 与 `/history/events` 都 404 | `session/host.py:221-252`；`cli/host.py:1203-1209`、`1241-1245` |

**结论**：游标语义宿主已经够用，**缺口主要在壳**（终态处理与 404/429 的无出口重试）；硬杀未闭合日志是**宿主侧缺口**，不是游标语义缺失。

#### 最小改动面（不改协议）

**壳侧（必须）**：

1. `shell/src/runtime/controller.ts` + `shell/src/core/connection.ts`
   - 把 `stream/end` 的 reason 分成「真终态」与「可恢复」：`session_ended` / `history_complete` 终态；`slow_consumer` 按「连接丢失」处理，带回 cursor 重连；`error`（如 `LOG_UNREADABLE`）显示错误 + 手动重试，不再无限「正在恢复」。
   - 给重连加**有界次数/时长**与终态错误摘要（S-06），例如连续 N 次或 T 秒后显示「连接失败：<最后一次错误>」+「重新连接」按钮；`UnauthorizedError` 仍按现有 401 路径。
   - 重连仍带 `Last-Event-ID`，不要退回 `/history/events` 全量重放。
2. `shell/src/stores/app.ts`
   - `onConnection` 对 `slow_consumer` 不清空 `projection`，保留 `lastSeq`，并允许手动「重新连接」。
   - 对 `/events` 的 404 / 429 做一次 `POST /resume` 或提示，不要无限重试；`selectSession` 同 id 时如果 `connection.status === "ended"`，允许重新开流。
3. `shell/src/components/SessionCanvas.tsx`
   - `slow_consumer` 文案改成「连接被服务器断开，正在补拉…」并给「重新连接」按钮；错误终态给「重试」。
4. 测试
   - `shell/tests/core/connection.test.ts` 现在把 `slow_consumer` 钉成 `connectionEnded` 终态（`tests/core/connection.test.ts:30-33`），这条判据要改；补「`slow_consumer` 可恢复」的状态转移。
   - `shell/e2e/session-stream.spec.ts` 补「`stream/end(slow_consumer)` 后仍在跑的一轮能补拉并接着显示」。
   - 补「404 / 429 达到上限后显示错误 + 重试按钮」。

**宿主侧（硬杀场景，可选但建议）**：
- `src/mini_harness/session/host.py:221-252`：把「未闭合尾日志」也登记为**只读**条目（例如 `status` 仍用 `ended`，或加一个加法字段 `truncated: true`），让 `GET /sessions` 能看到、`GET /history/events` 能读；`POST /resume` 仍拒绝，避免半条日志被静默续写。
- 这是宿主能力补齐，不改 `/events` 的游标语义，也不改 `stream/end` 的 reason 词表。

---

## 7. 对照：Codex CLI / Claude Code / ChatGPT 网页版

> `measured` = 官方文档/仓库可查；`inferred` = 公开文档没有写，按产品行为或实现惯例推断。

| 维度 | Codex CLI | Claude Code | ChatGPT 网页版 |
|---|---|---|---|
| 发送/请求重试 | **measured**：每个 provider 可配 `request_max_retries`（示例 4）、`stream_max_retries`（示例 10）、`stream_idle_timeout_ms`（示例 300000） | **measured**：瞬时失败最多 10 次指数退避（默认 `CLAUDE_CODE_MAX_RETRIES=10`，上限 15）；只重试「任何回复流出之前」的 5xx/过载/超时，以及「思考完但还没开始正文/工具调用」的 5xx/过载；**不总是重试**已经流出部分回复的失败 | **inferred**：网页端没有公开的重试次数/退避契约；官方错误页让用户「重新生成」或刷新 |
| 退避细节 | **inferred**：按 provider 的 request/stream 两套预算做重连/重发，具体状态码集合无官方逐条说明 | **measured**：529 过载退避起始 500ms、上限 32000ms；`API_TIMEOUT_MS` 默认 600000ms（每次尝试等响应头）；支持 `Retry-After`（SDK 层） | **inferred**：无公开参数 |
| 幂等 / 防重复入队 | **inferred / 未知**：没有公开的 `Idempotency-Key` 契约；TUI 单写者，重发语义由客户端自己保证 | **inferred**：CLI 单写者，没有 HTTP 入队接口；没有公开幂等键 | **inferred**：服务端会话模型，客户端没有公开幂等键；编辑/重发由服务端生成新消息 |
| 流式断线续传 | **inferred**：有独立的 stream 重试预算与 idle timeout；公开文档没有说明是否按事件序号续传，第三方观测是「Reconnecting… n/m」后重发该轮 | **measured**：明确区分「回复流出前」与「流出中」；流出中的失败不保证重试；`system/api_retry` 事件带 `attempt` / `max_retries` / `retry_delay_ms` / `error_status` | **measured**：官方错误文案包含「连接到 WebSocket 时发生错误」（说明网页端至少有一条 WebSocket 连接）；**inferred**：生成流本身走 WebSocket/SSE、断线后按会话/消息 id 重新拉取，不是公开的 cursor 契约 |
| 断点恢复 | **measured**：`codex resume` 按 ID 或最近会话继续 | **measured**：`claude -c` 继续最近会话，`claude -r "<session>"` 按 ID/名字恢复 | **measured**：刷新页面/重开应用后会话仍在（官方排障步骤让用户刷新或重开）；**inferred**：在途生成是否续跑无公开保证 |
| 用户可见状态 | **inferred**：`Reconnecting…` / `stream disconnected before completion` 等文案；有重连状态，不保证有倒计时 | **measured**：`Waiting for API response · will retry in`（等待并显示下次重试时间）；重试耗尽后显示错误 | **measured**：错误页给出「重新生成」按钮；网络错误给排查步骤；**inferred**：编辑用户消息后从该点重新生成 |
| 编辑用户消息 | **inferred**：TUI 没有内联编辑历史消息的公开契约 | **inferred**：CLI 没有内联编辑历史消息的公开契约 | **inferred**：网页端有编辑用户消息并重新生成的交互（产品行为，无公开协议文档） |

**来源**：

- Codex 配置参考（`request_max_retries` / `stream_max_retries` / `stream_idle_timeout_ms`）：<https://developers.openai.com/codex/config-advanced>
- Codex CLI 参考（`codex resume`）：<https://developers.openai.com/codex/cli/reference>
- Claude Code 错误参考（自动重试、`CLAUDE_CODE_MAX_RETRIES`、529 退避、`API_TIMEOUT_MS`、`Waiting for API response · will retry in`）：<https://code.claude.com/docs/en/errors>
- Claude Code CLI 参考（`-c` / `-r`）：<https://code.claude.com/docs/en/cli-reference>
- Claude Code 监控（重试耗尽、`attempt`）：<https://code.claude.com/docs/en/monitoring-usage>
- Claude Code headless（`system/api_retry` 字段）：<https://code.claude.com/docs/en/headless>
- ChatGPT 错误排障（WebSocket 错误、重新生成、刷新恢复）：<https://help.openai.com/zh-hans-cn/articles/7996703-排查-chatgpt-错误信息>
- Claude API 错误与 SDK 重试（SDK 默认 2 次、指数退避、遵守 `retry-after`）：<https://platform.claude.com/docs/en/api/errors>

---

## 8. 差距清单

### 8.1 必须补

| # | 缺口 | 为什么必须 | 最小改动面 |
|---|---|---|---|
| M1 | 发送失败消息没有本地实体，因此没有「重新发送 / 编辑」 | 用户明确要求；也是失败态唯一可操作出口 | `shell/src/core/pending.ts` 加 `FailedMessage`；`stores/app.ts` 加 outbox 与动作；`SessionCanvas.tsx` 加失败气泡与内联编辑器；`runtime/prefs.ts` 持久化 |
| M2 | `POST /messages` 没有幂等键 | 响应丢失时重发会重复入队/重复起轮；M1 的「重新发送」没有它就不安全 | `cli/host.py:_post_message` 先查 key；`session/host.py` 存 key 表并从日志回填；`user/message.payload` 追加 `client_message_id`（加法，protocol 1） |
| M3 | 附件过期只回原始 400，没有重传提示 | 宿主重启后未进 `user/message` 的附件 id 失效；用户会反复失败 | `host.py:1016-1022` 可加专用错误码；壳侧捕获并把附件标 `needsReupload`，给文件选择器 |
| M4 | `slow_consumer` / 非终态断线被壳判死 | 服务器只是断开慢读者，轮还在跑；用户会以为任务失败 | `controller.ts` + `connection.ts` 把 `slow_consumer` 归入可恢复；`app.ts` 保留 cursor 重连；`SessionCanvas.tsx` 加「重新连接」 |
| M5 | 重连/发送失败没有终态与手动出口（S-06） | 端点长期 404/429/500 时永久「正在恢复…」，用户无法行动 | `controller.ts` 加有界重试与错误摘要；`connection.ts` 加 `failed` 状态；`SessionCanvas.tsx` 加「重试」 |
| M6 | provider 传输层没有退避；429/5xx 只是立即重发一次，超时/连接重置不重试 | 限流窗口通常大于一次 RTT，立即重发基本不会成功；瞬时超时直接判死一轮 | `openai_compat.py` 加有界指数退避 + 抖动 + `Retry-After`（有上限），把等待写进 `model/retry`；`turn_loop.py` 的 `model/retry` payload 加法扩展 |
| M7 | 硬杀后未闭合日志在 Web 壳不可见、不可回放 | 用户问的「宿主重启后未完成的轮」在这条路径上完全丢失 | `session/host.py:_scan_session_index` 登记只读未闭合条目；`/history/events` 已能读，`resume` 仍拒绝 |

> M6 的口径需要人裁：`AGENTS.md` 写「始终不做多模型路由与重试策略」，前次审计把「单端点传输层退避」认定为不等同于多模型 fallback（`docs/review/full-audit-2026-12-16.md:288,439`）。在裁决前，M6 只能记缺口，不能自行实现。

### 8.2 可以补

| # | 缺口 | 触发条件 |
|---|---|---|
| S1 | 离线自动重发队列 | M2 落地后可以安全自动重发；否则只能手动 |
| S2 | 重连上限可配 + 抖动 | 出现真实弱网/代理抖动、或 30s 固定上限不够时 |
| S3 | `requestSendMessage` 加 `AbortSignal`，并在 `await` 后检查 `currentSessionId` | 切会话时发送请求仍在途，成功后可能把旧会话的 pending 写到新会话 |
| S4 | 已成功消息的编辑 | 需要替换语义/上下文重写，和「产物回退」同族；当前明确非目标 |
| S5 | 重连的乱序缓冲 | 当前服务端按序发送，不会触发；做防御性缓冲只增加复杂度 |
| S6 | 发送失败自动重试（不点按钮） | 有幂等键后可做；但用户要求的是显式「重新发送」，自动重试不是必须 |

### 8.3 不必补

| # | 项 | 理由 |
|---|---|---|
| N1 | 断线默认走 `/history/events` 全量回放 | `/events` + `Last-Event-ID` 已经能只补缺口；全量回放更贵且会重复渲染（虽有 seq 去重） |
| N2 | 原生 `EventSource` 重连 | 壳用 `fetch` 手写 SSE 就是为了带 `Authorization` / `Last-Event-ID`；换回 `EventSource` 会丢鉴权 |
| N3 | provider 请求幂等键 | 供应商不保证支持；自动重试发生在工具派发之前，真正需要防的是「用户手动重发整轮」 |
| N4 | 工具副作用回滚 / 产物回退 | 用户明确非目标；只做 UI 标注 |
| N5 | 多模型 fallback / routing | `AGENTS.md` 始终不做 |
| N6 | WebSocket mux | `docs/CURRENT.md` 不抄清单 |
| N7 | 断线期间 ephemeral delta 补齐 | `assistant/chunk` 已 durable，重连能补齐 |
| N8 | 服务端离线队列 | 本地单用户壳；客户端 outbox 足够 |

---

## 9. 最小改动面汇总（按文件）

| 文件 | 改动 | 对应项 |
|---|---|---|
| `shell/src/core/pending.ts` | 新增 `FailedMessage` 类型与 outbox 对账；`PendingMessage` 可加 `clientId` | M1 |
| `shell/src/stores/app.ts` | `failedOutbox`、`resendFailed`、`saveEdit`、`discardFailed`；`sendMessage` 接受 `clientId`；`onConnection` 区分可恢复/终态；同会话 ended 可重开流 | M1/M4/M5 |
| `shell/src/components/SessionCanvas.tsx` | 失败气泡、内联编辑器（textarea + 保存/取消）、重新发送/编辑按钮、附件重传提示、终态错误 + 重试 | M1/M3/M4/M5 |
| `shell/src/runtime/controller.ts` | `Idempotency-Key` 头；重连有界与终态错误；`slow_consumer` 可恢复 | M1/M2/M4/M5 |
| `shell/src/core/connection.ts` | 增加 `failed` 状态与重试上限常量 | M4/M5 |
| `shell/src/runtime/prefs.ts` | 新增 outbox 持久化（正文 + 附件元数据 + clientId） | M1 |
| `src/mini_harness/cli/host.py` | `_post_message` 幂等查表；附件未知用专用错误码（可选） | M2/M3 |
| `src/mini_harness/session/host.py` | 幂等表 + 从 `user/message` 回填；未闭合日志只读登记 | M2/M7 |
| `src/mini_harness/provider/openai_compat.py` | 429/5xx/超时/连接重置的有界退避；`Retry-After` | M6（待口径） |
| `src/mini_harness/loop/turn_loop.py` | `model/retry` payload 追加等待时长（加法） | M6（待口径） |
| `openspec/specs/web-shell/spec.md` | 失败气泡/内联编辑/重连终态/重试按钮的 Scenario | M1/M4/M5 |
| `openspec/specs/host-protocol/spec.md` | 追加 `Idempotency-Key` / `client_message_id` 的加法说明 | M2 |

**测试面（最小）**：
- `shell/tests/core/pending.test.ts`：失败 outbox 对账、编辑替换、clientId 去重。
- `shell/tests/core/connection.test.ts`：`slow_consumer` 可恢复；重试上限后进入 `failed`。
- `shell/e2e/session-stream.spec.ts`：`slow_consumer` 后补拉；404/429 有界失败 + 重试按钮。
- 新增发送失败 E2E：模拟 `POST /messages` 断网/500 → 出现失败气泡 → 重新发送（同 key）只入队一次；编辑后就地替换。
- 宿主单测：同 key 重复 POST 返回同一 `turn_id` 且只写一条 `user/message`；重启后从日志回填 key 表。

---

## 10. 非目标与待裁决策

### 非目标（本轮明确不做）

- **产物回退**：编辑后不回滚已生成的产物或工具副作用；只在编辑后的气泡上标注「后续轮次可能基于旧内容生成」。
- **在途轮续跑**：不做步级检查点；宿主重启后在途轮只能取消/收尾，用户重发新消息。
- **工具副作用幂等**：不为工具结果做重放去重或补偿。
- **多模型 fallback / routing**：`AGENTS.md` 始终不做。

### 待裁决策

| 级别 | 决策 | 说明 |
|---|---|---|
| L3 | 是否允许 `POST /messages` 加 `Idempotency-Key`，并给 `user/message.payload` 追加 `client_message_id` | 加法兼容，`protocol` 仍为 1（`openspec/specs/host-protocol/spec.md:54,61-64`）；但这是协议面扩展，按团队规则需人裁 |
| L3 | 单端点传输层退避是否算「重试策略」 | 前次审计 R6 已提出，尚未裁决（`docs/review/full-audit-2026-12-16.md:288,439`） |
| L2/L3 | 硬杀未闭合日志是否进入 `GET /sessions` | 可见性 vs. 半条日志被误当完整历史；建议只读展示 + 禁止 `resume` |
| L3 | 已成功消息的编辑是否在范围内 | 需要上下文替换/产物回退语义；当前只做失败消息 |

---

## 11. 审计方法与可复现命令

```bash
git fetch origin 'refs/heads/integration/nightly-2026-12-18:refs/remotes/origin/integration/nightly-2026-12-18'
git worktree add --detach /tmp/mh-audit 24db8fe
# 逐项读文件；行号均来自该 worktree
git worktree remove /tmp/mh-audit --force
```

未修改 `src/`、`shell/`，未提交，未推分支。本报告是唯一新增文件（未跟踪）。
