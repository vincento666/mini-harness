# shell-p15-notifications：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. core 关注事件（`shell/src/core/notify.ts` + `tests/core/notify.test.ts`）

- [x] 1.1 `attentionSnapshot(records)`：pending 复用 `pendingInteractions`，key 加 `approval:` / `question:` 前缀，detail 取工具名 / 「计划复核」（`purpose="plan-review"`）/ 问题首行；`lastTurnEndSeq` 与 `lastStopReason` 取最后一条 `turn/end`（分页截头后仍取最后一条）；先红 → 转绿
- [x] 1.2 `attentionEvents(prev, next, ctx)`：pending 差集各一条（保持 seq 升序）、轮尾 seq 变化时末尾追加一条；`tag = "<sessionId>:<kind>"`、`key`（轮尾 `turn-end:<seq>`）与 `title`（空则 id8）；stop_reason 文案表（六值 + 未知）；先红 → 转绿

判据：空投影、历史多条轮尾、同一事件跨两次调用不重复、批量顺序、计划复核正文。

## 2. 浏览器线缆（`shell/src/runtime/attention.ts` + `tests/runtime/attention.test.ts`）

- [x] 2.1 `notificationPermission` / `requestNotificationPermission` / `pageIsOnTop`：unsupported 与 default/denied 分支；`pageIsOnTop` 对 `document.hidden` 与 `!hasFocus` 各一条；先红 → 转绿
- [x] 2.2 `createNotifier`：仅在 granted 时构造 `Notification`；`tag = "<sessionId>:<kind>"`、`body` 原样；点击回调 `window.focus` 与 `onClick(sessionId)`；未授权时静默且不抛；构造抛错时静默吞掉、后续调用仍可用；先红 → 转绿

## 3. 设置与持久化（`shell/src/runtime/prefs.ts` + `shell/src/components/SettingsPanel.tsx` + `tests/components/Settings.test.tsx`）

- [x] 3.1 `Settings.notifications.enabled` 缺省 `true`、坏存储回落 `true`；旧设置 JSON 缺该键时仍可加载；先红 → 转绿
- [x] 3.2 「通知」区：`notifications-enabled` 开关、`notifications-permission` 状态文案（含「待授权」）、`notifications-request` 仅在 default 时出现；勾选时同一次点击请求权限，granted 才保持开，denied/unsupported 回落关闭并给站点设置指引；**打开面板时开关显示 = 持久值 && 权限 granted**，denied/unsupported 显示为关但不改写持久值；先红 → 转绿

## 4. store 集成（`shell/src/stores/app.ts`）

- [x] 4.1 `startStream` 重置 `notifyBaselineSeq` 与 `attentionSeen`；快照到达记录 `last_seq`；`attentionSeen === null` 时用 reduce **之前**的投影播种；只在 `approval/request`、`approval/response`、`question/asked`、`question/answered`、`tool/result(QUESTION_UNAVAILABLE)`、`turn/end` 上重算；只对 durable 且 `seq > baseline` 的帧做差量，并受「开关 + 权限 + 页面不在最前 + 非回放」四条件约束；快照不可得不通知；断线期间新事件重连后提醒一次；先红 → 转绿
- [x] 4.2 点击通知选中会话（notifier 回调接 `selectSession`）；通知标题取条目 `title`、空则 id8；历史回放（ended 会话）零通知；先红 → 转绿

## 5. E2E（`shell/e2e/p15-notify.spec.ts`，独立配置 `shell/playwright.p15.config.ts`）

- [x] 5.1 后台通知：用 `p15-two-turns.json` 建会话发消息，`addInitScript` 捕获 `Notification` 并令 `document.hidden=true` / `hasFocus=false`；断言一条 `approval` 通知（标题非空、正文含「需要审批」、tag 为 `<id>:approval`），批准后断言一条 `turn-end`「本轮已完成」
- [x] 5.2 点击通知：先选中静态会话，再触发捕获实例的点击，断言 `session-header-id` 回到该会话
- [x] 5.3 静默基线：同一活会话刷新页面（页面仍隐藏），断言历史零通知；再发第二条消息 → 恰一条审批通知（杀掉「基线比较被删/写反」）
- [x] 5.4 前台静默：同一会话把可见性切回前台后，批准第二轮不再产生 `turn-end` 通知
- [x] 5.5 窄屏：375×812 断言 `approval-bar` 右沿 ≤ 375、批准/拒绝按钮高度 ≥ 24px；点「会话」展开左栏后状态点可见、行不横向溢出
- [x] 5.6 窄屏问答：在 `s1-conversation.spec.ts` 的问答用例里把 `question` fixture 改长，375×812 断言问答条 `scrollWidth <= clientWidth`、输入与提交在视口内且高度 ≥ 24px

## 6. 门禁

- [x] 6.1 `cd shell && npm run test && npm run typecheck` 全绿
- [x] 6.2 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿（主套件 51 + P1.5 独立套件 1；后者用独立 host/web，避免共享限流窗口）
- [x] 6.3 `npx --yes openspec validate shell-p15-notifications --strict` 全绿；`git diff --stat main...HEAD` 中 `src/` 为 0

## 7. 收尾四项（change 末尾固定）

- [ ] 7.1 真实端点：host + web 跑一个真实会话，在后台触发一次真实审批，核对通知标题/正文与 `session/start`、`approval/request` 逐项一致；记 `docs/verification/shell-p15-notifications-real-endpoint.md`
- [ ] 7.2 UAT：独立代理跑并独立判决（`docs/verification/shell-p15-notifications-uat.md`；propose 时立骨架）
- [ ] 7.3 变异一轮：至少覆盖「页面在前台仍通知」「基线比较被删/写反导致重放历史」「同一审批重复通知」「轮尾 seq 不比较」「tag 用事件 key 导致七轮堆叠」「权限未授予仍构造 Notification」「denied 仍把开关写为 true」「点击通知不选中会话」「计划复核正文退化成工具名」「问答长文把提交按钮挤出视口」；记录 `docs/verification/shell-p15-notifications-mutation.md`，存活即补测
- [ ] 7.4 Learning Gate：可复用教训写 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
