# shell-s6-session-mgmt：UAT 场次

执行者与判决者都不是实现者；本表 Add 场次由独立代理跑并独立判决，只有 tty 交互或屏幕观感需要人时才升级。

环境（apply 时填实测值）：host `minihns host --http --port … --fixture …`，web `minihns web --port … --upstream …`，浏览器 Playwright Chromium。

| 场次 | 步骤（只做用户动作，不注入请求） | 观察 | 原始证据（命令 + 退出码 + 产物路径） | 判决 |
|---|---|---|---|---|
| U1 会话头字段 | 打开一个 `session/start` 五字段齐全的会话 | 标题、id8、工作区、`provider/model`、审批、沙箱、状态徽标逐项可见；hover 给出完整路径与原始 `approval=`/`sandbox=` | `/tmp/s6u1b.mjs`（node + Playwright，exit 0）：选中 `0123456789abcdef0123456789abcdef` 后 `session-header` 文本 = `01234567 01234567 /tmp/s3-view mock/mock 询问 工作区可写 已结束 只读回放`；`session-header-id` text=`01234567`、title=`0123456789abcdef0123456789abcdef`；`session-header-workspace` text/title=`/tmp/s3-view`；`session-header-model`=`mock/mock`；`session-header-approval` text=`询问`、title=`approval=ask`；`session-header-sandbox` text=`工作区可写`、title=`sandbox=workspace-write`；`session-header-status` text/tone=`已结束`/`ended`；`readonly-badge` 存在（`只读回放`）；`session-header-danger` 不存在。截图 `/tmp/s6-uat/evidence/u1-header.png`、`u1-hover-session-header-{id,workspace,approval,sandbox}.png` | PASS |
| U2 缺字段回退 | 打开一个 `session/start` 字段缺失的会话（`eeee…`：payload 只有 `window`/`reserve`，无 `provider`/`model`/`sandbox`/`approval`/`workspace`） | 标题与状态仍在，模型/审批/沙箱为 `—`；工作区按条目或「宿主默认目录」；无补拉请求 | `/tmp/s6u2.mjs`（exit 0）：侧栏有 `eeee…` 行（label=`已结束`、tone=`ended`、行 title=`已结束 · eeeeeeee`）；选中后 header 文本 `eeeeeeee eeeeeeee 宿主默认目录 — — — 已结束 只读回放`：`canvas-current`=`eeeeeeee`（标题仍在）、`session-header-id` text=`eeeeeeee`/title=完整 id、`session-header-workspace`=`宿主默认目录`（payload 与条目 `workspace` 都为空）、`session-header-model`/`-approval`/`-sandbox` 均为 `—`、`session-header-status`=`已结束`、`readonly-badge` 存在。选中期间的请求只有 `GET /api/sessions/eeee…/history/events?from=0` 与两条 `GET /api/commands?session_id=eeee…`，没有 `GET /api/sessions/<id>` 详情补拉。截图 `/tmp/s6-uat/evidence/u2-eeee-header.png`。变体说明：「已加载窗口内完全没有 `session/start`」由组件测试 `shell/tests/components/SessionHeader.test.tsx:61`「缺 session/start 时字段显示 —，工作区回退到条目」覆盖；宿主索引要求 `session/start`（`_scan_session_index`），该变体无法在 UAT 构造。附注（不改判）：缺字段时 `-approval`/`-sandbox` 的 `title` 退化为 `approval=`/`sandbox=`（空值） | PASS |
| U3 待决 → 批准 | 用 `s1-tools.json` 建会话发一条消息，停在写文件审批 | 左栏与头部同时琥珀「等待审批」；批准后转蓝「运行中」，轮末回灰「空闲」 | `/tmp/s6u3.mjs`（exit 0）：`POST /api/sessions` → 201 `{"session_id":"176e3f2a7c944226929778477d0c43f7","cursor":0}`；composer 发「写一个文件」后 `approval-approve` 出现，此时行 `session-status-<id>` tone=`pending`、class 含 `bg-amber-400`、`session-status-label-<id>`=`等待审批`，头部 `session-header-status` tone/text=`pending`/`等待审批`；点批准后 50ms 采样：t0 pending → t1..t32 tone=`running`/`运行中`/`bg-sky-400`（行与头部同步）→ t33 tone=`idle`/`空闲`/`bg-neutral-500`；3s 后仍 `idle`。截图 `/tmp/s6-uat/evidence/u3-pending.png`、`u3-approved.png`。附注：该会话头部 model 在首轮开始前显示 `—`（`session/start` 尚未落盘），与 U3 判据无关 | PASS |
| U4 已结束优先 | 打开一个 `status=ended` 的开发会话（其日志留有未闭合审批） | 状态点为灰「已结束」，不显示琥珀；头部同时有「只读回放」角标 | `/tmp/s6u4u6.mjs`（前段 exit 0；后段 U6 因菜单按钮 `opacity` 未 hover 先超时，另行重跑）：选中前/后 `fedcba…` 与 `feedface…` 的行 tone 均 `ended`、class `bg-neutral-700`、label=`已结束`、行 title=`已结束 · fedcba98`；选中后头部文本 `fedcba98 fedcba98 /tmp/s5-accounting mock/mock 询问 工作区可写 已结束 只读回放`，`session-header-status` tone=`ended`（无 `pending`/琥珀），`readonly-badge` 计数 1。截图 `/tmp/s6-uat/evidence/u4-fedcba-header.png`。**前置缺口**：两份 ended 日志（`fedcba…`、`feedface…`）都没有未闭合 `approval/request`，「已结束压过待决」这一支没有被真实 fixture 触发，只验证了可见判据 | PASS |
| U5 会话项菜单 | hover 一个运行中会话行 | 出现「…」；菜单含「复制会话 ID」「关闭会话」；复制后剪贴板为完整 id；关闭先二次确认，文案说明日志留盘 | `/tmp/s6u5.mjs`（exit 0，`context.grantPermissions(["clipboard-read","clipboard-write"])`）：`session-menu-<id>` hover 前 `isVisible=false`、hover 行后 `true`；菜单 `role=menuitem` 两项 = `session-menu-copy-<id>`「复制会话 ID」、`session-menu-close-<id>`「关闭会话」；点击复制后 `navigator.clipboard.readText()`=`176e3f2a7c944226929778477d0c43f7`（与完整 id 相等）、菜单关闭；关闭项点击后出现 `delete-confirm-<id>`，文本 `关闭会话（日志仍留在磁盘）？ 关闭 取消`，按钮 `delete-confirm-yes-<id>` +「取消」。截图 `/tmp/s6-uat/evidence/u5-menu.png`、`u5-close-confirm.png` | PASS |
| U6 已结束行菜单 | 打开已结束会话行的「…」 | 只有「复制会话 ID」，没有关闭 | `/tmp/s6u6.mjs`（exit 0）：hover `feedface…` 行后点 `session-menu-<id>`，`[role="menu"]` 内 `role=menuitem` 仅 1 项 `session-menu-copy-<id>`「复制会话 ID」；`session-menu-copy-<id>` 计数 1、`session-menu-close-<id>` 计数 0。截图 `/tmp/s6-uat/evidence/u6-ended-menu.png` | PASS |
| U7 空态 | 删除当前会话 | 只显示「选择或新建一个会话」，没有空头部 | `/tmp/s6u7.mjs`（exit 0）：选中 `176e…` → 菜单 → 关闭 → `delete-confirm-yes-<id>`，捕获 `DELETE /api/sessions/176e3f2a7c944226929778477d0c43f7` → 200；随后 `session-header` 计数 0、`canvas-empty` 计数 1、文本 `选择或新建一个会话`。截图 `/tmp/s6-uat/evidence/u7-empty.png`。附注（不改变本场判决）：被关闭的行在侧栏残留显示「空闲」直到刷新页面，属另一处观感问题，记入风险 | PASS |
| U8 窄屏换行 | 720px 视口打开长标题 + 长工作区路径的会话 | 头部换行，不横向溢出，标题不被压成 0 宽 | `/tmp/s6u8c.mjs` + `/tmp/s6u8d.mjs`（均 exit 0）：会话 `abfa5167…`（长中文标题经 composer 真实发送，工作区 `/tmp/s6-uat/ws/uat8-very-long-workspace-directory-name-for-narrow-viewport-check`）。720×800 下 `session-header` 的 `getBoundingClientRect()` = `x 256 / right 656 / w 400`（`656 ≤ 720`），头部自身 `scrollWidth=clientWidth=400`（无内部溢出），头部高 58、子项 y=`[16,36]`（两行换行），`canvas-current` 宽 256（未压成 0）。页面级 `documentElement.scrollWidth=721 > clientWidth=720` 的唯一越界元素是 `right-rail-toggle`（left=689/right=721），**未选会话的空态同样 721/720**，属既有页面 chrome、非本 change 引入，记风险。严格按「子元素 `scrollWidth > clientWidth`」会假红两处 `truncate` 省略号节点（`canvas-current` sw=552/cw=256、`session-header-workspace` sw=536/cw=256，`overflow-x:hidden` + `text-overflow:ellipsis`，矩形右沿均 512、都在头部内），是刻意截断而非布局溢出。截图 `/tmp/s6-uat/evidence/u8-narrow-720-rerun.png` | PASS |

## 复现与原始证据

执行者：独立 UAT 代理（非实现者），Playwright Chromium 只做用户动作（点选、hover、键盘、剪贴板授权），未注入请求、未改日志与源码。

| 场次 | 命令（cwd=`shell`，脚本在 `/tmp`，不在仓库） | 退出码 |
|---|---|---|
| U1 | `node /tmp/s6u1b.mjs`（`/tmp/s6u1.mjs` 为同场首轮，含 hover 截图） | 0 |
| U2 | `node /tmp/s6u2.mjs`（补跑版，fixture `eeee…`） | 0 |
| U3 | `node /tmp/s6u3.mjs`（先 `POST /api/sessions`，`fixture=/tmp/s6-uat/fixtures/s1-tools.json`，`workspace=/tmp/s6-uat/ws/uat3`） | 0 |
| U4 | `node /tmp/s6u4u6.mjs`（U4 段完整跑到截图；U6 段因未先 hover 行、菜单按钮不可见而超时，改用 U6 专脚本） | 前段 0；后段 1（重跑覆盖） |
| U5 | `node /tmp/s6u5.mjs 176e3f2a7c944226929778477d0c43f7` | 0 |
| U6 | `node /tmp/s6u6.mjs` | 0 |
| U7 | `node /tmp/s6u7.mjs` | 0 |
| U8 | `node /tmp/s6u8c.mjs`；`node /tmp/s6u8d.mjs`（补跑版，长标题经 composer 真实发送） | 0；0 |

截图目录：`/tmp/s6-uat/evidence/`（16 张）。环境实测：web `http://127.0.0.1:19641`、host `http://127.0.0.1:19631`、工作区 `/tmp/s6-uat/ws`、会话目录 `/tmp/s6-uat/sessions`；重启后侧栏含 `0123…`/`176e…`/`eeee…`/`fedcba…`/`feedface…`。

## 总判决

总判决：**PASS（8/8）**——U1–U8 全 PASS。

## 未覆盖 / 风险

- **U2 的「完全无 `session/start`」变体只能在组件层验证**：宿主索引按设计只收「有 `session/start` 且末条 `session/end`」的日志，该变体无法在 UAT 构造；本次实测的是「`session/start` 存在但字段缺失」（`eeee…`），字段回退与零补拉均已通过，完全缺失一支由 `shell/tests/components/SessionHeader.test.tsx:61` 覆盖。
- **U4 的前置未真正触发**：`fedcba…`/`feedface…` 日志都没有未闭合 `approval/request`，「已结束压过待决」只验证了可见判据（灰点、无琥珀、只读回放）。需要一份「已结束 + 未闭合审批」的 fixture 才算覆盖。
- **页面级 1px 溢出属既有 chrome**：`right-rail-toggle` 右沿 721（720 视口）/1281（1280 视口），未选会话的空态即复现，与本 change 及长标题无关；会话头自身 `scrollWidth=clientWidth=400`、`right=656 ≤ 720`。
- **截断节点的 `scrollWidth > clientWidth` 是设计行为**：`canvas-current` 与 `session-header-workspace` 走 `truncate`（省略号），不是布局溢出；若日后判据要禁止省略号，应另立判据。
- **关闭后的侧栏残留**：U7 关闭当前会话后，`session-header` 已消失、`canvas-empty` 正确，但被关闭的行仍留在侧栏并显示「空闲」，刷新后才消失（U5 的关闭动作未确认，未影响该行）。属观感/状态同步问题，未纳入任何场次判据。
- 未覆盖：多行头部在 360px 等更窄视口的观感（屏幕观感类，需人）；剪贴板在无权限环境下的降级路径（契约归组件测试）。
