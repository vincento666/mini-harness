# shell-p15-notifications：UAT 场次

执行者与判决者都不是实现者；本表由独立代理跑并独立判决，只有系统通知的真实观感、浏览器权限弹窗等确实需要人的场次才升级（先问人「继续代跑还是人来跑」）。

环境（实测）：host `minihns host --http --port 19531 --fixture …`（`/tmp/p15-uat/host.log`）、web `minihns web --port 19541 --upstream http://127.0.0.1:19531`（`/tmp/p15-uat/web.log`），浏览器 Playwright Chromium 159.0.8154.6（headed）+ Node v23.11.0，驱动 `/tmp/p15-uat/uat3.cjs`，证据 `/tmp/p15-uat/evidence/evidence2.json`（本轮全量跑，退出码 0）。

| 场次 | 步骤（只做用户动作，不注入请求） | 观察 | 原始证据（命令 + 退出码 + 产物路径） | 判决 |
|---|---|---|---|---|
| U1 设置里开启通知 | 打开设置 → 通知区：默认应已勾选并显示「待授权」，点「请求权限」，接受浏览器权限提示 | 权限状态变「已允许」；开关保持打开；刷新后仍为开 | `uat3.cjs` U1 段（`NODE_PATH=/tmp/uat-run/node_modules node uat3.cjs`，退出码 0，9/9 断言过）。默认：`checked=true`、`权限：待授权`、`Notification.permission=default`、请求按钮 1 个、`localStorage shell:settings:1=null`；点请求后权限仍 `default`（原生气泡未决）；浏览器层接受权限后再点请求：`权限：已允许`、`granted`、`checked=true`、请求按钮 0、落盘 `notifications.enabled=true`；刷新后 `权限：已允许`、`checked=true`。截图 `evidence/u1-settings-default.png`、`evidence/u1-settings-granted.png` | PASS |
| U2 后台审批通知 | 页面切到其它标签页，在会话里发一条会触发写文件审批的消息 | 收到一条浏览器通知：标题为会话标题，正文含「需要审批」与工具名；不重复 | U2 段（同命令，10/10 过）。`document.hidden=true / hasFocus=false`（见「观测口径」）；通知恰 1 条、2.5s 后仍 1 条：`title=90bd3e6e`（=发消息前 UI 的会话标题）、`body=需要审批：write`、`tag=90bd3e6e…:approval`、`onclick` 已挂载、`Notification` 构造未抛错；审批接管条仍可见。截图 `evidence/u2-background-approval.png` | PASS |
| U3 点击通知回到会话 | 点击 U2 的通知 | 窗口聚焦并回到该会话，接管条仍在 | U3 段（4/4 过）。点击前会话 `8278a06d` → 点击后 `90bd3e6e`；`window.focus` 调用 0→1；接管条 15s 内出现且可见；`session-item` 的 `data-selected=true`。截图 `evidence/u3-after-notification-click.png` | PASS |
| U4 前台静默 | 页面保持前台聚焦，再发一条触发审批的消息 | 不发通知，接管条照常出现 | U4 段（3/3 过）。`hidden=false / hasFocus=true`（发消息与审批时各测一次）；审批出现后与批准后通知数均为 0。截图 `evidence/u4-foreground-silent.png` | PASS |
| U5 轮完成通知 | 在后台批准 U2 的审批，等本轮结束 | 收到「本轮已完成」通知；若取消或失败，正文给出对应停止原因 | U5 段（5/5 过）。批准后仍 `hidden=true / hasFocus=false`；通知 2 条，第 2 条 `body=本轮已完成`、`tag=…:turn-end`、`title=写一个文件`（=结束时 API 标题）；会话 `status=idle`。截图 `evidence/u5-turn-end-notification.png` | PASS |
| U6 多轮不堆叠 | 页面在后台，让目标自动续跑多轮（或连续发多轮） | 每轮通知各出现一次，但系统通知区同一会话只保留最近一条 | U6 段（6/6 过，用 `p15-two-turns.json` 连发两轮）。构造 4 次：`approval, turn-end, approval, turn-end`；两条审批 `tag` 全等、两条轮尾 `tag` 全等（同 tag ⇒ 系统侧替换），两个轮尾正文都是「本轮已完成」。「系统通知区只保留最近一条」本身不可读（PWF，见风险 R3）。截图 `evidence/u6-two-rounds.png` | PASS |
| U7 静默基线 | 刷新页面后打开一个已有多轮历史的活会话（页面在后台），再发一条消息跑一轮 | 刷新与回放期间零通知；新一轮只收到一条轮尾通知 | U7 段（6/6 过）。第一轮前台 0 条；`reload` 后回放+打开历史 3s 内 0 条；新一轮共 2 条（`approval` 1 条 + `turn-end` 1 条，轮尾正文「本轮已完成」，tag `…:turn-end`）。截图 `evidence/u7-history-silent.png`、`evidence/u7-new-turn.png` | PASS |
| U8 移动审批可用 | 375×812 视口打开一个停在审批的会话 | 接管条与批准/拒绝按钮完整可见、可点，接管条不横向溢出 | U8 段（7 项 6 过）。接管条 `right=323 ≤375`；批准 `48×26 @x262`、拒绝 `50×26 @x204`，右沿均 ≤375，批准按钮可点；接管条完整可见（`evidence/u8-mobile-approval.png`）。页面级 `documentElement.scrollWidth=376 > clientWidth=375`：唯一越界元素是 `data-testid=right-rail-toggle`（`left=344 / right=376`），未打开任何会话的基线同样 376，属既有右栏图标按钮（`shell/src/components/RightRail.tsx`，`ec1967a` 起），非本 change 引入。**人裁（2026-12-14）：本 change 判据收窄为「接管条自身不溢出」，页面级 1px 记 R4 与 B 账，U8 改判 PASS** | PASS |
| U9 移动问答与左栏 | 375×812 打开一条长问题问答；点「会话」展开左栏 | 问题与选项换行、输入与提交在视口内；左栏状态点可见、行不横向溢出 | U9 段（10/10 过）。问答条 `right=323`；问题文本高 60（换行，`scrollWidth=clientWidth=285` 不横向溢出）；A/B 选项 `26×26` 均在视口内；输入框 `229×26`、提交 `48×26`，底部 787 ≤812；左栏状态点 `visible`、会话行 `scrollWidth-clientWidth=0`、左栏 `239=239` 不溢出。截图 `evidence/u9-mobile-question.png`、`evidence/u9-mobile-sidebar.png`。附注：页面级 `scrollWidth=376` 与 U8 同源（right-rail-toggle），不属本场次判据 | PASS |
| U10 权限被拒降级 | 在浏览器站点设置里撤销通知权限，再打开设置 | 状态显示「已被浏览器拒绝」，开关显示为关（持久值不被改写）；恢复权限后重新打开面板，开关恢复为开，会话不受影响 | U10 段（8/8 过；站点权限经 CDP `Browser.setPermission` 改，等价于站点设置里的人操作）。撤销后 `Notification.permission=denied`；重开面板 `checked=false`、`权限：已被浏览器拒绝`、面板出现「到站点设置里恢复权限…」文案、`localStorage` 仍为 `notifications.enabled=true` 且与撤销前逐字节相同；恢复后 `granted`、重开面板 `checked=true`、`权限：已允许`；打开会话正常（`session-header-id=265cfa2a`）。截图 `evidence/u10-denied.png`、`evidence/u10-restored.png` | PASS |

## 观测口径（哪些是自动化断言的，哪些是 PWF）

- **应用层判据全部由自动化断言**：通知是否构造、构造参数（标题/正文/tag）、去重与静默、轮尾文案、权限状态与开关、持久值、窄屏布局。系统通知的真实外观无法读回，只能读 `new Notification(...)` 的构造参数——本表所有「收到通知」都指「构造了一次通知」，不是「肉眼看到横幅」。
- **后台态是模拟的**：实测 Playwright 的 Chromium 恒报 `visibilityState=visible`、`hasFocus=true`——切第二个标签页、切另一个窗口、用 `osascript` 切到 Finder 都试过，均拿不到真实后台（Playwright 会持续开启焦点仿真）。故 U2/U5/U6/U7 用页面内只读替身覆盖 `document.hidden` / `document.hasFocus()` 的返回值来模拟「不在最前」，其余（事件流、审批、`Notification` 构造、UI）都是真的。**「真实切标签页」这一步未被人或自动化观察到**，见风险 R1。
- **U1 的原生权限气泡**由 Chrome 自己绘制，页面截图里没有它，Playwright 也点不到浏览器 UI；本表用「浏览器层授予权限 + 再点『请求权限』」验证应用的授权成功分支（落盘 `enabled=true`、文案转「已允许」、按钮消失），气泡本身的人手点击见风险 R2。
- **U3 的通知点击**：系统横幅点击无法自动化，这里调用的是应用挂在通知上的同一个 `onclick`（`window.focus()` + 切会话），不是另写一条路径。

## 复现与原始证据

执行者：独立 UAT 代理（非实现者）。复现步骤：

1. host：`uv run minihns host --http --port 19531 --fixture <fixture库>`；web：`uv run minihns web --port 19541 --upstream http://127.0.0.1:19531`（web token `p15-uat-web-…`）。
2. `cd /tmp/p15-uat && NODE_PATH=/tmp/uat-run/node_modules node uat3.cjs`（headed Chromium；脚本只点按/输入/切窗口，用 `POST /api/sessions` 只为 seed 会话）。
3. 断言与截图落 `/tmp/p15-uat/evidence/`：`evidence2.json`（每个场次的 expected/actual）、`u1-…png` 到 `u10-…png`；控制台摘要 `/tmp/p15-uat/uat-run6.log`。

本轮结果：U1 9/9、U2 10/10、U3 4/4、U5 5/5、U4 3/3、U6 6/6、U7 6/6、U8 6/7、U9 10/10、U10 8/8，退出码 0。

## 总判决

**通过（10/10）**：U1–U7、U9、U10 全过；U8 初判 FAIL（页面级 1px 来自既有 `right-rail-toggle`，未开会话基线同样 376/375），人裁后把本 change 判据收窄为「接管条自身不溢出」，改判 PASS 并记 R4 / B 账。

计数：PASS 10 / FAIL 0 / PWF 0 场次（另有 4 处子观察只能 PWF：R1 真实后台、R2 原生权限气泡、R3 系统通知区替换、R5 通知外观与锁屏）。

## 未覆盖 / 风险

- **R1 真实后台标签页未观测**：Playwright 的 Chromium 恒报 `visible`/`focused`（含 `osascript` 切 App 的尝试），U2/U5/U6/U7 的「不在最前」是替身模拟的 `document.hidden` / `hasFocus` 返回值。真机切标签页后是否同样只发一条通知，需人或真实 Chromium 手工确认一次。
- **R2 原生权限气泡**：Chrome 自绘的权限气泡无法截图与点击，U1 用「浏览器层授予权限」替代人手接受，气泡的观感与「用户点拒绝」两条路径未跑。
- **R3 系统通知区的堆叠/替换**：只能断言 tag 相同（构造层），「同一会话只保留最近一条」「替换而非叠加」由操作系统决定，本轮未读回系统通知中心（U6）。
- **R4 375 宽下 1px 横向滚动**：`right-rail-toggle`（32px 图标按钮在 40px 宽、`p-2` 的右栏内）右沿到 376，基线即存在，非本 change 引入；U8 因此判 FAIL，U9 的页面级同源但不在其判据内。
- **R5 通知外观与点击手感**：系统横幅/锁屏显示、点击后窗口聚焦的真实行为、通知在勿扰模式下的投递，自动化只能断言构造参数与 `window.focus()` 调用次数（U2/U3/U5/U6）。
- **R6 停止原因的其它取值**：U5 只跑到 `MODEL_COMPLETED`（「本轮已完成」）；`MAX_STEPS`、`ABORTED`、`FENCE_DENIED`、`CONTEXT_WINDOW_EXCEEDED`、`PROVIDER_ERROR` 的正文由单测覆盖，UAT 未逐条跑。
- 页面关闭后的推送（Web Push）不在本 change，UAT 不覆盖。
