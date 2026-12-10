# shell-s0-skeleton：design

## 0. 架构约束（先于形状，UI 栈可替换）

持久约束写在 [`shell/ARCHITECTURE.md`](../../../shell/ARCHITECTURE.md)，本节只摘实现必须遵守的部分：

```
components (React) → stores (Zustand adapter) → runtime (controller/http/sse) → core (pure TS)
```

- `src/core/**`：纯 TS，无 React/Zustand/DOM/`fetch`/定时器/`localStorage`；只有 `reduce` 解释 durable 事件。
- `src/runtime/**`：框架无关的副作用边界——`fetch`、`AbortController`、重连定时器、token 读写、两段式连接、401 归一。
- `src/stores/**`：Zustand 只做订阅/选择器/意图转发，不写业务规则。
- `src/components/**`：只渲染与派发意图，不 fetch、不解析帧、不设定时器。

`scripts/shell-gates.sh` 用源码扫描钉住边界：core 无框架/DOM/副作用；runtime 无框架 import；components 无 fetch/EventSource/timer、不越层 import `core/reduce` 或 `runtime/controller`；stores 无取数/定时器；全树禁 `dangerouslySetInnerHTML`/`innerHTML`；运行时代码无 `19410/19420`。换 UI 栈时保留 `core/`、`runtime/`、fixtures、差分与 E2E，只重写 `components/`、`stores/`、组件测试与构建插件。

## 1. 形状（数据与接口）

**代码位置**：本仓库 `shell/`（与 `src/` 平级，OQ1 已裁）。`shell/` 自己不碰 Python；构建产物 `shell/dist/` 由 `minihns web --static-dir shell/dist` 托管。

```
shell/
  ARCHITECTURE.md       # 分层与边界约束（先于实现）
  package.json          # React 18 / Vite / TS strict / Tailwind / Zustand / vitest / Playwright
  package-lock.json     # npm，锁文件入库
  vite.config.ts        # dev proxy /api -> MINIHNS_WEB_ORIGIN || http://127.0.0.1:19420
  tsconfig.json         # strict + jsx: react-jsx
  tailwind.config.js
  index.html
  src/
    main.tsx
    App.tsx                     # 三栏壳：左 240px / 中自适应 / 右可折叠
    runtime/                    # 框架无关的副作用边界
      http.ts                   # fetch 包装：Bearer、401 归一、错误信封
      sse.ts                    # fetch + ReadableStream 手写 SSE 解析（EventSource 带不了 header）
      controller.ts             # 两段式连接 / 重连定时器 / token 读写 / 会话操作
      types.ts                  # 帧与错误信封的 TS 类型（只描述已冻结形状）
    core/                       # 纯 TS，无框架/DOM/副作用，vitest 直测
      events.ts                 # EventRecord / Frame / Snapshot 类型与守卫
      reduce.ts                 # reduce(state, frame) -> state（唯一投影入口）
      transcript.ts             # 从投影状态派生画布行（消息 / 轮分隔 / 错误）
      paging.ts                 # 轮对齐分页（>2000 业务事件时裁头）
      connection.ts             # 连接状态的纯转移（backoff / cursor / stream-end）
    stores/
      app.ts                    # Zustand adapter：token、health、sessions、currentSession、connection
    components/
      SessionSidebar.tsx        # 列表 / 分组 / 状态点 / 新建 / 删除 / 设置占位
      NewSessionPanel.tsx       # F2 新建任务面板（模型组合 / 工作区 / 权限预设 / 高级）
      SessionCanvas.tsx         # 消息、轮分隔、错误横幅、回到最新
      Composer.tsx              # 基础发送、Enter/Shift+Enter、queued/429
      EventTimeline.tsx         # F13 最小版：seq/类型/摘要、展开 JSON、类型筛选
      TokenModal.tsx            # 首访/401 的轻量令牌弹窗（不是登录页）
      RightRail.tsx             # 可折叠右栏壳（S0 空态）
  tests/                        # vitest：core / runtime / 组件（React Testing Library）
    fixtures/                   # 捕获的 SSE 帧 JSONL + 内核 fold 期望投影
  e2e/                          # Playwright：真起 host + web
    fixtures/                   # mock turns.json（hello / slow-tool）
scripts/shell-gates.sh          # npm ci + typecheck + vitest + build + playwright + 边界扫描
```

**网络面**：壳只认相对 `/api`。开发期由 Vite proxy 转到控制面 `19420`；生产期同源。壳不直连 host `19410`，不读环境变量里的 token。

**令牌**：`localStorage["minihns.web.token"]`；只在 `Authorization: Bearer` 头里出现，MUST NOT 进 URL、日志或错误正文。

**帧形状**（照 `host-protocol` / `host-stream-sync`，壳不扩展）：

- durable：`id=<seq>`、`event=<type>`、`data=<整行 JSON>`；`assistant/chunk` 也是 durable。
- `snapshot`：`{session_id, status, last_seq, messages}`。
- ephemeral：`model/delta` / `reasoning/delta`（无 `id`）；S0 解析但**不渲染**。
- `stream/end`：`{reason: "error"|"session_ended"|"slow_consumer"|"history_complete", code?}`。
- `session/projection`：S0 忽略（todos 投影属 S2）。

## 2. 机制（谁在何时做什么）

### 2.1 启动与鉴权

1. 读 localStorage token；没有 → 渲染 token 弹窗，不拉数据。
2. 有 token → `GET /api/health`；401 → 清空内存态、弹窗；`protocol !== 1` → fail-loud 横幅（显示收到的 protocol / features），不渲染会话。
3. health 通过 → `GET /api/sessions`，渲染列表；页面可见时每 5s 刷新一次列表（只读、幂等）。

401 是**全局归一**：任意请求 401 都进入 token 弹窗并暂停自动重试；用户提交新 token 后重新走 health。

### 2.2 打开活会话：两段式

```
A: GET /events?snapshot=1  --收到 snapshot--> 记 baseline、last_seq，立即 abort A
B: GET /events             --durable 回放（无游标 = 从 seq 0）--> reducer 追平 baseline 的 last_seq --> 原子切换到 reducer 投影
                            --之后--> 直播
```

- **为什么必须两条连接**：宿主 `snapshot=1` 把 `after` 设为 `last_seq` 并忽略 `from`（`src/mini_harness/cli/host.py::_events`），单连接无法同时拿 snapshot 与全量。
- **为什么 B 不带 `from=0`**：`/events` 的 `?from=N` 是排他的（`_cursor` → `_events` 只发 `seq > N`），`?from=0` 会丢 `seq=0` 的 `session/start`；只有不带游标（`NO_CURSOR=-1`）才从第一条开始。PRD F3 原文写 `from=0`，此处按宿主实现纠正，并记入 §8。
- A 只用于「先画出消息骨架」。B 的 reducer 初始游标是 **-1**（MUST NOT 用 `snapshot.last_seq` 初始化，否则丢掉 snapshot 之前的工具/审批事件）；追平 `snapshot.last_seq` 之前画布显示 baseline，追平后丢弃 baseline，改用 reducer 投影。两段之间不合并消息，避免同一条消息出现两次。
- A 失败或 3s 内无 snapshot → 直接开 B，画布显示加载态；B 失败按 §2.4 重连。
- B 的每帧按 `seq` 去重：`seq <= lastSeq` 的 durable 帧丢弃；无 `id` 的帧不移动游标。
- 以上连接生命周期全部在 `runtime/controller.ts`；React 组件只通过 store 订阅投影状态，**不得在 `useEffect` 里自己开流**。

### 2.3 投影规则（S0 最小）

- `turn/start`：轮序号 +1（按出现次序，不依赖 payload），画布插入 `轮 n` 分隔行。
- `user/message`：只把对话消息进画布——`source` 缺省或 `source.kind ∈ {user, goal, queued, command}`；`source` 为 `workspace-instructions` / `skill-catalog` 的注入消息**只进事件时间线**。
- `model/response`：`purpose` 存在（压缩等）时**不进画布**；否则把 `blocks` 中的文本按序拼成一条 assistant 消息；`interrupted: true` 时加「被打断」标记。S0 不消费 delta，故文本在 durable 帧到达时一次出现。
- `turn/end`：关闭当前轮。
- `session/end` / `error/*`：终态/错误横幅；`error/*` 的 `code` + `detail` 原样按文本渲染。
- 其他 durable 类型（tool/approval/goal/todo/memory/command/compaction…）：**保留在事件状态里**，画布不渲染；不丢、不崩。
- 任何画布元素都带来源 `seq`（消息行可点开到事件时间线对应行）。

### 2.4 连接状态机

```
idle -> connecting(A->B) -> live
live --网络错误/abort--> reconnecting(backoff 1,2,4,...,30s) --成功--> live
任意 --收到 stream/end--> ended(reason)   # 不自动重连
```

- 重连带 `Last-Event-ID: lastSeq`，URL 不带 `from` 查询（`_cursor` 里 `?from` 覆盖 `Last-Event-ID`）；没有 lastSeq 时用无游标首连。
- `core/connection.ts` 只做纯转移（输入：当前状态 + 事件/失败/时钟刻度；输出：下一状态 + 待执行动作），`runtime/controller.ts` 才真正持有定时器与 AbortController。
- `stream/end` 的 reason → 横幅：`session_ended`=「会话已结束」、`error`=「连接终止（code）」、`slow_consumer`=「服务器因消费过慢断开」、`history_complete`=「回放完成」（只读）。
- 页面卸载**不** DELETE 会话；显式关闭只走左栏菜单。

### 2.5 已结束会话只读回放

打开 `status == "ended"` 的会话：`GET /api/sessions/{id}/history/events?from=0`，有限帧 → reducer 投影 → `stream/end(history_complete)` 后停止；composer 禁用并显示「会话已结束（只读）」。MUST NOT 自动重连，MUST NOT 调 `/events`、`/resume`、`/messages`。

### 2.6 轮对齐分页

计数口径按 PRD D9：**durable 业务事件**（带 `id`，`assistant/chunk` 不计）。当计数 > **2000** 时，从最早的 `turn/start` 起整轮丢弃，直到 ≤2000；保留至少最新一轮；画布顶部显示一行「更早的 M 轮已折叠」摘要（S0 不可展开）。分页只影响壳的内存投影，不动日志、不影响事件时间线的计数口径；刷新后重放仍得到同一结果。

### 2.7 发送与排队

Composer 非空才发；`POST /messages` 202 → 本地乐观 user 气泡，durable `user/message` 到达后按内容/seq 收口（不重复）。202 且 `queued: true` → 显示「已排队」。429 `SESSION_BUSY` → 输入框抖动 + 「上一条还在跑」，**不丢草稿**。空白输入不发。composer 在 `ended` / 只读时禁用。

## 3. 语义（默认值、边界、错误）

- 默认端口/目标：dev proxy `http://127.0.0.1:19420`；可用 `MINIHNS_WEB_ORIGIN` 覆盖（仅开发期构建脚本读）。
- token 弹窗：输入框 `type=password`；提交只写 localStorage 并重试 health；无「注册/找回」入口。
- 会话列表：按 `workspace` 分组，组内 `created_at` 倒序；`depth > 0` 的子会话不进左栏（父会话目录属 S1）；状态点 `running` 蓝、`idle` 灰、`ended` 淡灰。列表刷新失败不清空已有列表，只显示顶部提示。
- 新建面板：字段与 `POST /sessions` 请求体一致（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`）；空字段 = 交给宿主默认。权限预设三档映射双轴：标准=`workspace-write`+`ask`、只读=`read-only`+`ask`、完全访问=`danger-full-access`+`auto`。`capabilities` 未允许时对应预设禁用并写明原因；400 错误信封在面板内呈现。
- 删除：二次确认，文案是「关闭会话（日志仍留在磁盘）」；`DELETE` 只写 `session/end`、保留句柄与日志，所以成功后刷新列表该项仍在、状态转为 `ended`（不得假定消失）；若为当前会话，选中态回到空态。
- 只读回放不写任何日志；结束会话的列表项可打开但不能续聊（resume 属 S1/S4）。
- 安全：所有 payload 按纯文本渲染，禁用 `dangerouslySetInnerHTML` / `innerHTML`；事件 JSON 进 `<pre>`；token 不落任何 console 输出。

## 4. 与既有规格的关系

- **不变量 A**：壳无自有状态机；唯一入口 `reduce`，刷新幂等。
- **不变量 F**：事件时间线 + 消息来源 seq，界面元素可追溯到日志。
- **host-protocol v1 冻结（ADR-0060）**：壳只读已冻结的帧；遇到未知 durable 类型保留并展示，未知 ephemeral 帧忽略；`protocol != 1` fail-loud。
- **控制面（ADR-0061）**：壳只连控制面 `/api`；静态由控制面托管；不改双令牌拓扑。
- **OQ8**：token 存 localStorage 是纯浏览器壳的已知妥协，不在本 change 解决。

## 5. seam 边界与测试策略

壳测试**不进**四道 Python 门禁，自成三层（PRD §8.2）；不新增 Python 缝。

1. **vitest core/runtime 单测**（`shell/tests/core/*`、`shell/tests/runtime/*`）：帧序列 → 投影快照；覆盖去重、注入消息过滤、purpose 过滤、轮序号、paging、连接状态纯转移；`runtime` 用假 fetch/假时钟测两段式、退避与 401。
2. **宿主 ↔ 壳投影差分**：用真实 host + mock fixture 捕获**无游标** `/events` 的帧到 `shell/tests/fixtures/*.jsonl`；用 `uv run python shell/tests/kernel_projection.py <log>` 调内核 `fold` 输出规范化消息 JSON；vitest 对同一帧喂壳 reducer，断言两边消息序列一致。**内核 `fold` 是权威侧**，不手写期望值。
3. **React Testing Library**（`shell/tests/components/*`）：只断言用户可见输出与 `data-testid`，不测内部 state；组件里的 `fetch`/定时器一律视为违规。
4. **Playwright E2E**（`shell/e2e/*`）：真起 `minihns host`（loopback、服务令牌）与 `minihns web --static-dir shell/dist`（用户令牌），浏览器只打控制面。覆盖：token 弹窗与 401、建会话/发消息/收答、刷新幂等、`context.setOffline(true)` 断线重连（无重复无丢失、`Last-Event-ID` 正确）、`stream/end` 不重连、已结束只读回放、事件时间线按 seq。

**门禁**：`scripts/shell-gates.sh` 顺序跑 `npm ci` → `npm run typecheck` → `npm run test` → `npm run build` → `npm run e2e`，再跑 `shell/ARCHITECTURE.md` 的边界扫描；任一步非零即失败。README 记录同一组命令。

## 6. 成本与收益

**收益**：① 宿主协议有了真实消费者，契约缺口在 S0 暴露；② 纯 reducer 把「日志 → UI」的映射固化成可单测资产，S1 加富行只改投影；③ 壳只连控制面，浏览器面职责单一；④ `core`/`runtime` 与 UI 框架解耦，换栈只重写组件与适配层。

**代价**：① 引入 Node 工具链与锁文件，仓库变重；② S0 正文不流式（等 durable `model/response`），观感弱于 CLI，S1 必须补；③ 两段式需要两条 SSE 连接，瞬时占用连接配额（计入 host 的 8/4 上限）；④ token 存 localStorage 已知不安全（OQ8）；⑤ 分页折叠在 S0 不可展开，早期轮只能靠事件时间线已载入部分；⑥ 多一层 store 适配与边界门禁，写起来比「hooks 里直接 fetch」多几步。

## 7. DSH 十项对齐

**一手出处**：`deepseek-ai/deepseek-harness` repo `da0d9842537f` 的 `packages/client/ui-conversation/README`、`packages/client/ui-workspace/README`、`packages/client/ui-tool/README` 与官方产品页；`docs/dsh-reference/` 只作索引，冲突以一手为准。npm 包可能滞后该 commit，不以旧包描述现状。

| # | 项 | DSH（一手） | mini S0 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | client 消费 durable 事件 + snapshot（`ui-conversation`） | 同左；帧形状照冻结协议 | aligned |
| 2 | 机制 | resident shell、单 store、事件驱动（React） | 三栏壳 + 单 Zustand adapter + 单 reducer | aligned |
| 3 | 语义 | `stream/end` 终止语义见 `host-protocol`；fail-loud 无 DSH 赋值点（对照只覆盖协议段） | `protocol!=1` 拒渲染；stream/end 不重连 | aligned |
| 4 | 不变量 | 无对照（A/F 是 mini 自身不变量，不是 DSH 机制） | 刷新重放、无编辑历史 | aligned（按 mini 不变量自证） |
| 5 | 面 | 官方产品页可见 trajectory 视图；无源码赋值点 | 事件时间线 + 来源 seq | aligned（声明级，无赋值点） |
| 6 | 失败 | 无一手对照（未找到断线重连/离线队列的赋值点） | 指数退避；slow_consumer 终态 | simplified：无离线队列 |
| 7 | 组合 | repo README 声明 UI 按域拆包、slot 注册（`packages/client/ui-*`） | 固定组件，不插件化 | simplified（mini 不做插件 UI） |
| 8 | 资源 | 无一手对照（未见虚拟化赋值点） | 2000 业务事件轮对齐折叠 | simplified：不可展开 |
| 9 | 信任 | 桌面壳令牌不进渲染层（二手：本地逆向报告，无一手赋值点） | token localStorage + 头 | simplified（OQ8 已知妥协） |
| 10 | 回放 | 无一手对照（客户端回放义务由 mini/PRD 自定） | snapshot 基线 + durable 回放；不回读原始日志 | deferred（无对照，S1 再核） |

## 8. 撤回与简化记录

- **撤回**：初稿考虑单连接 `?snapshot=1&from=0` 做两段式——不可行，宿主 snapshot 分支忽略 `from`，记录于此避免下一个人再试。
- **纠正 PRD 口径**：PRD F3 写 `from=0` 全量回放，但宿主 `/events` 的 `from` 排他、会丢 `seq=0`；壳改用无游标首连（`NO_CURSOR=-1`），只有只读回放 `/history/events` 才用 `from=0`（含 0）。
- **简化**：S0 忽略 ephemeral delta（S1 补流式）；画布不渲染工具/审批（S1）；分页折叠不可展开；不做离线发送队列。
- **无对照收窄**：DSH 无「纯浏览器 + localStorage token」形态，安全项记 simplified 而非 aligned。
