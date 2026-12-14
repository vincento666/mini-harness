# shell-p15-notifications：proposal

> 基线：`docs/prd-web-shell.md` §5 F7（审批/问答接管）、F14（重连）、§10 OQ17（通知与移动审批，2026-12-09 已裁进 P1.5）与 `docs/roadmap.md` P1.5 行。**本轮只做页面存活的通知与移动端审批可用性验收，零宿主协议改动、零内核改动，只动 `shell/`。**

## 术语

- **关注事件**：当前会话里新出现的未闭合 `approval/request` / `question/asked`，以及新落盘的 `turn/end`。事件源就是既有的 durable 投影，不引入新数据源。
- **页面不在最前**：`document.hidden === true || document.hasFocus() === false`（标签页隐藏、窗口最小化、被其它应用遮住）。与 DSH 生态插件的判定一致。
- **静默基线**：打开会话时先由 `?snapshot=1` 的 `last_seq` 标记「历史已读」，只有 seq 大于该值的帧才可能触发通知；刷新、首屏回放与历史回放都不得把旧事件重放成新通知。
- **移动审批**：窄视口（≤ 720px）下审批/问答接管条仍完整可见、按钮可点、无横向溢出；不做原生 App。

## Why

- **远程单用户场景缺一条召人通道**：审批缺省 300s 超时后塌成 `UNAVAILABLE`（默认拒绝），`--approval-timeout 0` 时轮与队列被无限占用；人离桌时既收不到「需要审批」，也收不到「这一轮完成了/失败了」。PRD OQ17 已明确：通知是无限等待形态的**正确性前提**，不是体验增强。
- **壳现在没有任何注意力机制**：全仓 `Notification` 零命中，页面切到后台后只能靠回来后看左栏状态点。长任务（多轮目标、子代理）跑几十分钟时，用户必须反复回来看。
- **移动端只做了「中栏可用」**：既有「响应式底线」只保证 <720px 左栏收起、中栏 ≥300px，没有覆盖审批/问答接管条的按钮可达性与横向溢出；手机远程批一个审批正是高频动作（分析 D11）。
- **规格层面**：主规格没有「桌面通知」Requirement，「响应式底线」也没写接管条；必须先补规格再动实现。

## What Changes

- **新增 `shell/src/core/notify.ts`（纯 TS，node 环境可测）**：
  - `attentionSnapshot(records)` → `{pending: {key, kind, detail}[], lastTurnEndSeq, lastStopReason}`。`pending` 由既有 `pendingInteractions` 派生（key = `approval:<tool_call_id>` / `question:<question_id>`，detail = 工具名 / 问题首行）；`purpose === "plan-review"` 的审批 detail 用「计划复核」（`exit_plan_mode` 落的就是这种审批）；`lastTurnEndSeq` 取最后一条 `turn/end` 的 seq，`lastStopReason` 取其 `payload.stop_reason`。
  - `attentionEvents(prev, next, ctx)` → 通知列表：`next.pending` 里 `prev` 没有的 key 各一条（`approval` / `question`，按 seq 升序），`next.lastTurnEndSeq !== prev.lastTurnEndSeq` 时在末尾追加一条 `turn-end`。每条含 `kind`、`key`、`tag`、`sessionId`、`title`、`body`；`tag = "<sessionId>:<kind>"`（同会话同类事件替换旧通知，避免多轮任务堆叠），`key` 用于差量去重（`turn-end:<seq>`）。body 为「需要审批：<工具名或计划复核>」「需要回答：<问题首行>」「本轮已完成」或「本轮已停止：<中文原因>」。
  - 只读 durable 记录，MUST NOT 发请求、MUST NOT 读写 localStorage。
- **新增 `shell/src/runtime/attention.ts`（浏览器线缆，可注入替身）**：
  - `notificationPermission()` / `requestNotificationPermission()`：后者只在用户手势里调用；不支持 `Notification` 时返回 `"unsupported"`。
  - `createNotifier({ onClick })` → `{ notify(event): void }`；`notify` 仅在 `Notification.permission === "granted"` 时构造一条 `Notification(title, { body, tag })`，`tag` 用事件里的 `<sessionId>:<kind>`；构造抛错时静默（不阻塞会话）。点击时 `window.focus()` 并回调 `onClick(sessionId)`。
  - `pageIsOnTop()`：`document.hidden || !document.hasFocus()` 的取反，供 store 判定是否静默。
- **`shell/src/runtime/prefs.ts`**：`Settings` 增加 `notifications: { enabled: boolean }`（**缺省 `true`**，坏存储回落 `true`），随既有 `shell:settings:1` 持久化；真正的发送仍要浏览器权限为 `granted`。
- **`shell/src/components/SettingsPanel.tsx`**：新增「通知」区：开关（`notifications-enabled`，缺省开）、权限状态文案（未授权 / 已允许 / 已被浏览器拒绝 / 不支持）、「请求权限」（`notifications-request`，仅在 `default` 时出现）。权限仍是 `default` 时显示「待授权」提示；用户点击开关或「请求权限」后请求，拒绝则开关回落关闭并给出浏览器站点设置指引。MUST NOT 在页面加载时自动弹权限。
- **`shell/src/stores/app.ts`**：`startStream` 重置静默基线；快照到达后记录 `notifyBaselineSeq = snapshot.last_seq`（快照不可得则本轮不通知）；只在 `approval/request` / `approval/response` / `question/asked` / `question/answered` / `question` 以 `tool/result(QUESTION_UNAVAILABLE)` 闭合 / `turn/end` 这几类帧上重算关注事件，避免每个 `assistant/chunk` 全量重扫；只对 `seq > notifyBaselineSeq` 的帧做差量，满足「通知开关开 + 权限已允许 + 页面不在最前 + 非回放」时交给 notifier；点击通知选中对应会话。断线期间新落盘的关注事件在重连后提醒一次（把断线期间当「错过但仍在等」）；历史回放（已结束会话）MUST NOT 通知。
- **响应式验收**：≤720px 下审批/问答接管条与按钮保持在视口内、命中区 ≥24px、页面无横向溢出；左栏展开后状态点可见、行不横向溢出。若现有样式已满足则只补 E2E 判据；问答标题行当前不换行，需最小修（`flex-wrap`）。
- **规格**：ADDED「桌面通知（页面存活）」；MODIFIED「响应式底线」（补接管条约束）。

## 明确不做

- **不做页面关闭后的推送**：Web Push 需要 service worker + VAPID 密钥 + 控制面订阅存储与出站推送循环，属新增服务端依赖与新信任面；DSH 生态里这也是独立插件（`dsh-web-push-notification`）而不是核心。另立 change，本轮记 deferred。
- 不做 ntfy / webhook 出站、不做系统级（Windows 原生）通知、不做声音、不做标签页标题闪烁、不做页内提示卡：页面在前台时接管条与轮尾已可见，本轮只补「不在最前」那一段。
- 不做跨会话通知：宿主 `GET /sessions` 仍无 `pendingInteraction` 字段（B 账），壳只有当前会话的 durable 投影；MUST NOT 伪造其它会话的待决态。
- 不做计划审批的独立事件类：`exit_plan_mode` 在 mini 内核里落的仍是 `approval/request`（`purpose="plan-review"`），本轮按普通审批通知，正文映射为「计划复核」，MUST NOT 新造 `plan-review` 事件类型或端点。
- 不做子代理完成通知（父日志里已有 `tool/result`，跨会话待决同属 B 账）。
- 不做通知历史/未读中心、不做跨标签页去重（每个标签页只对自己打开的会话负责）。
- 不改 `src/`（Python）、不改宿主端点、不加运行时依赖、不新增 ADR（取舍可逆，代价见 design §7）。

## DSH 对齐（一手，2026-12-14 调研；结论只用 aligned / simplified / deferred）

来源是 DSH Web 生态的公开插件 README（npm 一手包页）：

- `dsh-ui-attention`（<https://www.npmjs.com/package/dsh-ui-attention>）：页面不在最前（`document.hidden || !document.hasFocus()`）才提醒；事件是待决交互（工具审批 / 计划审批 / 提问）与轮结束；每个事件一次、点击聚焦窗口并打开会话；权限只在用户手势（测试按钮）里请求；刷新与重连不 re-alert（去重语义）；设置存 localStorage。
- `@lsq64737/dsh-windows-notifications`（<https://www.npmjs.com/package/@lsq64737/dsh-windows-notifications>）：按可见性与焦点决定系统通知还是页内卡；**读 durable `turn/end` 结果而不是从瞬时 running 翻转推断完成**；初始加载/刷新/重连建立静默基线；成败/中断/等待审批分开开关；通知文本含会话标题（隐私提示）。
- `dsh-web-push-notification`（<https://www.npmjs.com/package/dsh-web-push-notification>）：页面关闭形态由**宿主侧**存每设备偏好并推送，是独立插件，不是核心。
- **aligned**：触发条件（待决 + `turn/end`）、判定「不在最前」的公式、点击聚焦并打开会话、用户手势内申请权限、每事件去重、**默认开启**、设置本地持久化、完成态以 durable `turn/end` 为准、刷新/首屏回放不重放旧事件（`dsh-ui-attention`：Refreshing or reconnecting does not re-alert；`@lsq64737/dsh-windows-notifications`：Initial page load, refresh, and reconnect establish a silent baseline）。
- **simplified**：只做浏览器 `Notification`，不做声音 / 标题闪烁 / 页内卡 / 系统原生通知（一手在权限未授予或投递失败时有这三类降级通道，mini 只在设置面板解释）；设置只保留总开关（不单列 `notifyOnDone`）；只覆盖当前会话（DSH 插件能读会话列表的 `pendingInteraction`，mini 宿主没有该字段）；通知 tag 取「同会话同类替换」（一手 web-push 同款），不是逐事件保留。
- **语义差（不是 aligned）**：断线期间新落盘的关注事件，mini 在重连后提醒一次；一手 `dsh-ui-attention` 的重连不 re-alert，`@lsq64737/dsh-windows-notifications` 的重连建立静默基线。mini 选择「错过但仍在等的事件仍提醒」，代价是重连可能补一条旧通知；记入 design §7。
- **deferred**：页面关闭后的 Web Push / ntfy / 系统原生通知；权限被拒后的替代通道（声音 / 标题闪烁 / 页内卡）；跨会话提醒与跨标签页去重；子代理完成通知；通知隐私配置（文本是否带会话标题，本轮固定带标题、正文不含参数内容）。
- **无对照（主动加法）**：正文 MUST NOT 含工具参数/路径/密钥——DSH 一手只写了「文本可含会话标题、锁屏可见」，没写正文脱敏；mini 自加更严约束。
- **语义差**：DSH 插件的 `onlyWhenHidden` 只作用于当前会话、其它会话始终提醒；mini 只有当前会话，故等价于「只在页面不在最前时提醒」，不做「其它会话也提醒」。

## 人裁记录（2026-12-14）

- 页面关闭形态：**只做页面存活通知**，Web Push 另立 change。
- 触发集合：**审批 + 问答 + 轮完成**（完成/失败/取消都通知，文案区分）；不解析目标相位。
- 通知缺省值：**开关缺省开**，权限未授予时设置面板显示「待授权」+ 请求按钮（对齐 DSH 三份一手插件的默认值；不自动弹权限）。
- 静默基线与重连：快照不可得时**本次连接静默**（接受代价，记 design §7 风险）；断线期间新落盘的关注事件**重连后提醒一次**，并把这条记为与 DSH 的语义差。
- 轮完成去重：**同会话同类替换**（`tag = "<sessionId>:<kind>"`），多轮任务不堆叠通知。
- 范围：左栏状态点的窄屏验收**纳入本 change**，与接管条一起做 E2E。
- 四项 simplified（只当前会话、单总开关、无声音/标题闪烁/页内卡降级、tag 同会话同类替换）按建议记账，人已确认；tag 的具体取舍另见上一条。
