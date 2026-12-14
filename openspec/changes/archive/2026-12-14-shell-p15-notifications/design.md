# shell-p15-notifications：design

## 1. 数据形状（core，纯 TS）

```ts
// shell/src/core/notify.ts
import type { EventRecord } from "./events";

export interface AttentionItem {
  key: string;                    // `approval:<tool_call_id>` / `question:<question_id>`
  kind: "approval" | "question";
  detail: string;                 // 工具名 / 「计划复核」 / 问题首行
}

export interface AttentionSnapshot {
  pending: AttentionItem[];
  lastTurnEndSeq: number | null;
  lastStopReason: string | null;  // turn/end.payload.stop_reason
}

export interface AttentionContext {
  sessionId: string;
  title: string;                  // 会话标题，空时用 id 前 8 位
}

export type AttentionKind = "approval" | "question" | "turn-end";

export interface AttentionEvent {
  kind: AttentionKind;
  key: string;                    // 差量去重键：`approval:<id>` / `question:<id>` / `turn-end:<seq>`
  tag: string;                    // 通知替换键：`<sessionId>:<kind>`
  sessionId: string;
  title: string;                  // 会话标题（不是会话 id）
  body: string;                   // 「需要审批：bash」等
}

export function attentionSnapshot(records: readonly EventRecord[]): AttentionSnapshot;
export function attentionEvents(
  prev: AttentionSnapshot,
  next: AttentionSnapshot,
  ctx: AttentionContext,
): AttentionEvent[];
```

- `pending` 复用 `core/pending.ts::pendingInteractions`（未闭合审批/问答，按 seq 升序），key 加类型前缀避免审批与问答 id 撞车；`PendingApproval` 本身不带 `purpose`，`attentionSnapshot` 另扫一遍 `approval/request` 建 `tool_call_id → purpose` 映射，`purpose === "plan-review"`（`exit_plan_mode`）的 detail 用「计划复核」。
- `lastTurnEndSeq` 取最后一条 `turn/end` 的 `seq`；重启/续聊后新轮一定产生更大 seq，因此不会把旧轮当新事件。
- `attentionEvents` 只做差集：`next.pending` 里 `prev.pending` 没有的 key 各一条（保持 seq 升序），`lastTurnEndSeq` 变化时在末尾追加一条 `turn-end`。同一事件在两次调用间不会重复产生，天然去重。
- 轮完成正文：`MODEL_COMPLETED` → 「本轮已完成」；`MAX_STEPS` → 「本轮已停止：达到步数上限」；`PROVIDER_ERROR` → 「本轮已停止：模型请求失败」；`ABORTED` → 「本轮已停止：已取消」；`FENCE_DENIED` → 「本轮已停止：被围栏拒绝」；`CONTEXT_WINDOW_EXCEEDED` → 「本轮已停止：上下文超出窗口」；未知值 → 「本轮已停止」。缺 `stop_reason` 按未知值。
- 正文只含工具名 / 「计划复核」/ 问题首行与原因词，不含工具参数、路径或密钥。

## 2. 浏览器线缆（runtime/attention.ts）

```ts
export type PermissionState = "granted" | "denied" | "default" | "unsupported";

export function notificationPermission(): PermissionState;
export function requestNotificationPermission(): Promise<PermissionState>;  // 只在点击处理里调

export function pageIsOnTop(): boolean;   // !document.hidden && document.hasFocus()

export interface Notifier {
  notify(event: AttentionEvent): void;
}
export function createNotifier(onClick: (sessionId: string) => void): Notifier;
```

- `notify` 先查 `Notification.permission === "granted"`，否则静默（不抛错、不提示）。
- `new Notification(event.title, { body: event.body, tag: event.tag })`：同一会话同一类事件共用一个 `tag`，后到的通知替换前一条（多轮任务不堆叠）；`key` 只用于差量去重，不进浏览器。
- `notification.onclick = () => { window.focus(); onClick(event.sessionId); }`。
- `new Notification` 仍可能被系统/企业策略拒绝，构造抛错时静默吞掉，MUST NOT 阻塞会话或弹窗。
- 模块加载时不请求权限；`requestNotificationPermission` 只由设置面板的点击处理调用。
- 测试注入：`createNotifier` 内部用全局 `Notification` 构造，组件/store 测试用 `vi.stubGlobal`；纯函数 `attentionEvents` 在 node 环境测，不碰浏览器。

## 3. store 集成与静默基线

模块级状态（与 `activeStream` 同层）：

```ts
let notifyBaselineSeq: number | null = null;  // 打开会话时的 snapshot.last_seq
let attentionSeen: AttentionSnapshot | null = null;
```

- `startStream(sessionId)`：重置两者为 `null`。已结束会话走 `replayHistory`，没有快照 → 基线恒 `null` → 不通知。
- 快照到达：`notifyBaselineSeq = snapshot.last_seq`（快照返回 `null` 时保持 `null`，本轮静默；代价见 §7）。
- `applyFrame(frame)`：`reduce` 之后，若 `attentionSeen === null` 先用**该帧 reduce 之前**的投影播种（不是用新帧之后的投影，避免把连接后的第一条新事件吞进基线）；否则：
  - `frame.kind !== "durable"`（`model/chunk` 等 ephemeral）直接跳过；
  - 只在 `approval/request`、`approval/response`、`question/asked`、`question/answered`、`tool/result`（`outcome === "QUESTION_UNAVAILABLE"`）、`turn/end` 这几类帧上重算快照（避免每个 `assistant/chunk` 全量重扫）；
  - `frame.record.seq <= notifyBaselineSeq` 或 `notifyBaselineSeq === null`：只更新 `attentionSeen`，不通知；
  - 否则计算 `next = attentionSnapshot(projection.records)`，取 `attentionEvents(seen, next, ctx)`，更新 `attentionSeen`；
  - 仅在 `settings.notifications.enabled === true`、`notificationPermission() === "granted"`、`!pageIsOnTop()`、`replay.active === false` 时逐条 `notifier.notify`。
- `ctx.title` 取 `sessions[]` 里该会话的 `title`；为空（刚建会话、列表未刷新）时回退 `session_id` 前 8 位，因此通知标题永远非空（契约与 tasks 引用此处，不另立第二套回退）。
- 点击通知：`selectSession(sessionId)`（若该会话已不在列表则忽略）。notifier 在 store 初始化时构造一次，回调读 `get().selectSession`。
- 重连：`notifyBaselineSeq` 不变，续读帧 seq 已大于基线，因此断线期间新出现的待决/轮尾会在重连后提醒一次；这与「事件仍在等人」的语义一致，不做额外抑制（与 DSH 的静默重连是语义差，见 §7）。
- 用户在前台且聚焦时完全静默——接管条和轮尾本来就在眼前。

## 4. 设置与权限

- `Settings.notifications.enabled` 缺省 `true`；`loadSettings` 里坏值回落 `true`（与 `display.showCodes` 同款，但默认方向相反）。
- 设置面板「通知」区（`settings-notifications`）：
  - 复选框 `notifications-enabled`（缺省勾选）；
  - 状态文案 `notifications-permission`：`已允许` / `待授权` / `已被浏览器拒绝` / `不支持`；
  - 权限为 `default` 时显示按钮 `notifications-request`「请求权限」；点击后请求并刷新文案。
- 勾选开关时：若权限 `default`，在同一 click 里请求；`granted` 才保持开启；`denied` / `unsupported` 把 `enabled` 回落 `false` 并显示说明（提示到浏览器站点设置里恢复）。
- **打开面板时**：持久值可能仍是开（默认值或老用户），但浏览器权限可能已被撤销。面板显示开关 = `settings.notifications.enabled && permission === "granted"`；`denied` / `unsupported` 时显示为关、写明原因，MUST NOT 改写持久值（恢复权限后重新打开面板即按原设置生效）；`default` 时显示为开 + 「待授权」。
- 权限状态不是持久化设置，每次打开设置面板现查 `Notification.permission`。

## 5. 移动审批（响应式）

- 审批接管条已是 `flex-wrap` + `p-3`；问答标题行（`Composer.tsx` 的 `flex items-center gap-2`）不换行，需补 `flex-wrap`（最小修）：
  - 375×812 下 `approval-bar` / `question-bar` 的 `getBoundingClientRect()` 右沿 ≤ 视口宽；
  - `approval-approve` / `approval-deny` / `question-input` / `question-submit` 均在视口内且命中区高度 ≥ 24px；
  - `documentElement.scrollWidth <= clientWidth`（若失败，先定位越界元素是既有 chrome 还是本 change 引入）。
- 左栏：375×812 点「会话」展开后，`session-status-<id>` 状态点可见、行不横向溢出。
- 若量出其它真实缺口，最小修：按钮 `min-h-[24px]` 或接管条允许纵向换行；MUST NOT 重排 composer。
- 规格修改「响应式底线」，补一句接管条在 ≤720px 的约束与一条 Scenario。

## 6. 测试接缝

- ① core：`shell/tests/core/notify.test.ts`（node）覆盖 pending 差集、key 前缀、轮尾 seq 变化、stop_reason 文案表、计划复核 detail、批量顺序、空投影、分页截头后仍取最后一条轮尾。
- ② 组件：`shell/tests/components/Settings.test.tsx` 扩「通知」区（默认开、请求权限、拒绝回落、unsupported）；`shell/tests/runtime/attention.test.ts` 用 stub 全局 `Notification` 断言 `tag`、`body`、onclick 回调、权限不足静默与构造抛错静默。
- ③ E2E：`shell/e2e/p15-notify.spec.ts`（真实 host + web，mock provider，Chromium `grantPermissions(["notifications"])` + `addInitScript` 注入通知捕获与 `document.hidden/hasFocus` 替身）：
  - 该 spec 用独立配置 `shell/playwright.p15.config.ts`（独立 host/web 端口与 `.e2e-p15` 目录），由 `scripts/shell-gates.sh` 在主套件之后单独跑：共享宿主的变更用量上限（120 次/60s）会被主套件挤满，通知用例需要干净的限流窗口；主配置 `testIgnore` 同时排除它，避免重复计入。
  - 后台 + 审批 → 一条 `approval` 通知；批准后轮结束 → 一条 `turn-end`；点击触发 `selectSession`；
  - 前台聚焦 → 同流程零通知；
  - 活会话有历史轮尾：刷新后零通知；再跑一轮 → 恰一条 `turn-end`（不是每条历史都补发）；
  - 375×812 审批条几何判据。
- ④ 零协议：`git diff --stat main...HEAD` 中 `src/` 为 0；请求集合 ⊆ 既有白名单。

## 7. 关键取舍与代价

1. **只做页面存活**：页面关闭后仍然收不到。代价：手机锁屏/关标签页时审批仍可能超时。缓解：P1.5 的 Web Push 另立 change（需 service worker + VAPID + 控制面订阅存储）；DSH 生态里同样是独立插件而非核心。
2. **只覆盖当前会话**：宿主 `/sessions` 没有 `pendingInteraction`，跨会话提醒做不了。代价：后台跑的其它会话等审批时不会有通知；规格显式写清，MUST NOT 伪造。缓解：B 账的宿主字段落地后自然扩展。
3. **静默基线用快照 `last_seq`**：快照不可得时本轮不通知（宁可不提醒，也不把整段历史重放成通知）。代价是极少数快照失败场景整条连接丢提醒，且没有恢复路径——这是人已裁决接受的代价；日志与事件流无副作用。
4. **重连补提醒（与 DSH 的语义差）**：断线期间新落盘的待决/轮尾在重连后提醒一次。好处是不会漏掉「仍有人在等」的事件；代价是重连可能补一条旧通知。DSH 的 `dsh-ui-attention` 明确「reconnecting does not re-alert」、windows 插件重连建立静默基线；mini 不复刻这一点，已记人裁。
5. **通知文本带会话标题**：方便离开页面时识别，但锁屏可见。本轮不做隐私开关，DSH 插件同样默认带标题；记 deferred。
6. **不做声音/标题闪烁/页内卡**：只保留一种注意力通道，避免过度打扰；权限被拒或投递失败时仅在设置里解释、构造抛错静默。DSH 一手在权限未授予时有声音+标题闪烁兜底，mini 记为 simplified。
7. **同一会话同类替换**：`tag = "<sessionId>:<kind>"`，多轮目标不会堆七条；代价是看不到前几轮通知的历史（轮尾内容以画布为准）。
8. **不新增 ADR**：以上取舍可逆、离开本 change 上下文不易误导，代价已在本节写明。
