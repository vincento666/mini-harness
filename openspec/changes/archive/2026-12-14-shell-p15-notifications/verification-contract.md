# shell-p15-notifications：验证契约

## 0. 目标与证据等级

**一句话目标**：让远程离桌的用户在**不盯页面**时，仍能在审批/问答/轮结束三类事件上收到浏览器通知，并把窄屏下的审批操作验收补齐；零宿主协议、零内核改动。

**可观察行为（按 seam）**：

1. core：由 durable 记录差量出「新待决」与「新轮尾」，同一事件只出一次，正文可读、无敏感内容（seam：壳 core 纯函数）。
2. runtime：只在权限 `granted`、页面不在最前时构造通知；同会话同类替换；点击聚焦并选中会话（seam：浏览器线缆，可注入替身）。
3. store：打开会话时以快照 `last_seq` 建立静默基线，历史回放与刷新不重放通知；开关/权限/前台/回放四条件门控（seam：store 集成）。
4. UI：设置面板可开通知、可请求权限、被拒有明确降级；375×812 下审批与问答接管条、左栏状态点可用（seam：组件 + E2E）。
5. 范围：`src/` 零改动，请求集合不新增（seam：diff + E2E 请求白名单）。

**证据等级**：core/runtime/store/组件判据 = 跑到（vitest）；移动审批与通知触发 = 跑到（Playwright + 真实 host/web）；权限弹窗与系统通知观感 = 真实应用复现（UAT 人/独立代理）。

**不验什么**：

- 不验页面关闭后的推送（Web Push / ntfy / 系统原生）——本轮明确不做。
- 不验跨会话待决（宿主无 `pendingInteraction`），也不验多标签页去重。
- 不验通知声音、标题闪烁、页内卡（未实现）。
- 不验系统通知在锁屏/DND 下的真实外观（OS 决定，仅 UAT 观感）。
- 不验宿主协议、日志 schema、事件流形状。

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## 关注事件（core）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 审批差集 | 把已闭合审批也算新事件 | 记录序列第 1 次调用得到 1 条 `approval`；追加 `approval/response` 后再调用得到 0 条 |
| 问答差集 | 审批与问答 key 撞车导致漏报 | `question/asked(question_id="x")` 与 `approval/request(tool_call_id="x")` 同批出现 → 2 条事件，key 分别为 `question:x` / `approval:x` |
| 计划复核 | `exit_plan_mode` 的审批正文写成工具名 | `approval/request(purpose="plan-review", name="exit_plan_mode")` → 正文「需要审批：计划复核」 |
| 轮尾只报一次 | 每次 applyFrame 都报轮尾 | 同一条 `turn/end` 连续调用两次 `attentionEvents` → 第二次 0 条 |
| 完成文案 | 失败轮写成「已完成」 | `stop_reason=MODEL_COMPLETED` → 正文含「本轮已完成」；`PROVIDER_ERROR` / `ABORTED` / `MAX_STEPS` / `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` 各含对应中文原因；未知值 → 「本轮已停止」 |
| 批量顺序 | 差集后顺序被打乱 | 两条未闭合审批 seq 为 3、5 → events 顺序为 seq 3 在前；同批轮尾排最后 |
| 正文不含敏感内容 | 直接把工具参数或路径拼进正文 | 审批事件正文等于「需要审批：<工具名>」，不含 `arguments` 里的任何路径或命令 |
| 标题回退 | 空标题导致空通知标题 | `ctx.title` 为空串 → 事件 title 等于 `sessionId` 前 8 位 |
| 分页截头 | 记录被截头后取不到最后轮尾 | 对截头后的记录调用 `attentionSnapshot`，`lastTurnEndSeq` 仍等于最后一条 `turn/end` 的 seq |

## 浏览器线缆（runtime）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 权限门 | 未授权仍 `new Notification` | stub `Notification.permission="denied"` → 构造计数 0、不抛；`"granted"` → 计数 1 |
| 替换键 | 每条事件一个 tag，七轮堆七条 | 同会话两次 `turn-end` → 两次构造的 `tag` 相等（`<sessionId>:turn-end`）；审批与轮尾的 tag 不相等 |
| 点击 | 点击不聚焦、不选会话 | 触发捕获实例的 `onclick` → `window.focus` 调用 1 次、`onClick` 收到事件里的 `sessionId` |
| 前台风向 | `document.hidden=false` 且 `hasFocus()=true` 仍算「不在最前」 | `pageIsOnTop` 返回 `true`；`hidden=true` 或 `hasFocus()=false` 各返回 `false` |
| 构造抛错 | 系统策略拒绝时抛出打断会话 | stub 构造函数抛 `Error` → `notify` 不抛、后续调用仍可继续 |

## 设置

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 缺省开启 | 缺省 `enabled=false`，与正确性前提冲突 | `loadSettings()` 在空存储下 `notifications.enabled === true`；权限未授予时面板显示「待授权」 |
| 坏存储 | 旧 JSON 缺 `notifications` 时整体回落并丢其它设置 | 旧 JSON（无该键）加载后 `profiles`/`display` 保留，`notifications.enabled === true` |
| 权限拒绝 | denied 时开关保持视觉开启 | `Notification.permission="denied"` 下**打开面板**：开关 `checked === false`、文案「已被浏览器拒绝」；持久值不被改写（再次以 granted 打开 → `checked === true`） |
| 手势内请求 | 页面加载就请求权限 | 未点击任何通知控件时 `requestPermission` 调用 0 次；点击开关或「请求权限」后调用 1 次 |
| unsupported | 无 `Notification` 时崩 | `Notification` 未定义 → 面板显示「不支持」，点击开关不抛 |

## store 与静默基线

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 历史不回放（活会话） | 刷新后对历史轮尾补发通知 | 活会话快照 `last_seq=N`，回放帧 seq ≤ N → notifier 调用 0 次；追加 seq=N+1 的 `turn/end` → 1 次 |
| 首帧播种 | 连接后的第一条新事件被基线吞掉 | `attentionSeen === null` 时首帧 seq=N+1 是 `approval/request` → notifier 调用 1 次（播种用 reduce 之前的投影） |
| 快照缺失 | 无快照时仍通知 | 快照返回 `null` → 该连接 notifier 调用 0 次（这是已接受代价，见 design §7） |
| 断线补提醒 | 重连后对断线期间的新审批静默 | 断线前基线 N，重连时收到 seq>N 的新 `approval/request` → notifier 调用 1 次；更早历史不补发 |
| 回放模式 | 重放模式仍通知 | `replay.active=true` 时追加新事件 → notifier 调用 0 次 |
| 页面在前台 | 页面聚焦时仍通知 | `pageIsOnTop()=true` 时 notifier 调用 0 次 |
| 开关关闭 | 开关关时仍通知 | `enabled=false` 时 notifier 调用 0 次 |
| 历史会话 | 打开已结束会话触发通知 | 已结束会话走 `replayHistory` → notifier 调用 0 次 |
| 会话标题 | 通知标题为空或用 id 当标题 | 列表有条目 → 标题等于条目 `title`；条目为空 → `session_id` 前 8 位 |

## 响应式（E2E）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 审批条在视口内 | 375px 下按钮被挤出 | `approval-bar` 的 `right ≤ 375`；`approval-approve`、`approval-deny` 的 `boundingBox` 右沿 ≤ 375 |
| 问答条换行 | 长问题把提交按钮挤出 | `question-bar` 右沿 ≤ 375；`question-input`、`question-submit` 的 `boundingBox` 右沿 ≤ 375 且 `height ≥ 24` |
| 左栏状态点 | 窄屏展开后状态点不可见/行溢出 | 点「会话」展开后 `session-status-<id>` 可见，所在行 `scrollWidth <= clientWidth` |
| 命中区 | 按钮高度 < 24px | 批准/拒绝/提交按钮 `height ≥ 24` |
| 无横向溢出 | 接管条把页面撑出新宽度 | 接管条自身 `scrollWidth <= clientWidth`；页面级 `documentElement.scrollWidth <= clientWidth + 1`（既有 `right-rail-toggle` 1px，人裁记 R4；若超过 1px 再判本 change） |

## 零协议与门禁

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 零协议 | 新增宿主端点或请求 | `git diff --stat main...HEAD` 中 `src/` 为 0 行；E2E 请求方法+路径集合 ⊆ 既有白名单（`/api/health`、`/api/sessions*`、`/api/commands`、`/history/events`） |
| 门禁 | — | `cd shell && npm run test`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`、`npx --yes openspec validate shell-p15-notifications --strict` 全绿 |
