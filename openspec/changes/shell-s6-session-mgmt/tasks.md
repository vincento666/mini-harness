# shell-s6-session-mgmt：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. core 会话视图（`shell/src/core/session-view.ts` + `tests/core/session-view.test.ts`）

- [ ] 1.1 `sessionBadge(status, phase)`：`ended` 优先；`approval` → 琥珀「等待审批」、`question` → 琥珀「等待回答」、`running` → 蓝「运行中」、其余 → 灰「空闲」；`detail` 取相位首行；先红 → 转绿
- [ ] 1.2 `deriveSessionHeader(records, session)`（`session` = 会话条目，避免与 `session/start.payload.entry` 撞名）：取第一条 `session/start` 的 `provider`/`model`/`sandbox`/`approval`/`workspace`；工作区回退 `payload → session.workspace → null`；标题回退 `session.title → id8 → 「会话」`；缺失一律 `null`；先红 → 转绿

判据：状态优先级全表与字段回退全表各一条；无 `session/start` 时不抛、不猜。

## 2. 会话头组件（`shell/src/components/SessionHeader.tsx` + `tests/components/SessionHeader.test.tsx`）

- [ ] 2.1 渲染标题、`id` 前 8 位、工作区、`provider/model`、审批/沙箱中文标签、状态徽标；每个字段的 `title` 给原文/全值；`sandbox === "danger-full-access"` 时另出红色「完全访问」徽标（`session-header-danger`）；先红 → 转绿
- [ ] 2.2 缺失字段渲染 `—`、工作区缺失渲染「宿主默认目录」、标题三档回退（`title` → id8 → 「会话」）、无 `session/start` 时仍渲染标题与状态；`currentSessionId === null` 时不渲染头部；先红 → 转绿
- [ ] 2.3 接入 `SessionCanvas`：取代现有「会话 <title>」行但保留 `canvas-current` 与 `readonly-badge`；放在 tablist 之上；头部只读 `projection.records`（MUST NOT 用回放裁剪的 `shownRecords`）与 `decidedApprovals`；切换会话后头部字段随新会话变化，画布与 composer 的 DOM 节点不重建（同一 `canvas-scroll` 与 composer 输入框）；先红 → 转绿

判据：组件测试覆盖齐全/缺失/回退；头部零 fetch。

## 3. 侧栏状态与菜单（`shell/src/components/SessionSidebar.tsx` + `tests/components/SessionSidebar.test.tsx`）

- [ ] 3.1 状态点接 `sessionBadge`：当前会话用 `derivePhase(projection.records, decidedApprovals)`，其它行 `phase=null`；`data-tone` 与颜色类（pending 琥珀 / running 天蓝 / 其余中性）、`session-status-label-<id>` 读屏文案；行 `title` 含状态文案（把既有 `title === "多轮任务"` 断言改为 `toContain`）；状态槽位常驻（jsdom 只断言槽位存在，行高由 E2E 量）；先红 → 转绿
- [ ] 3.2 会话项菜单：`session-menu-<id>`（`IconButton` more，`aria-label` = 「<标题>」会话菜单，标题空时用 id8）开合、Esc/点外关闭、同一时刻只开一个；行容器 `group-hover` + `group-focus-within`；「复制会话 ID」写完整 id、成功与失败都关闭菜单且失败无错误 UI；「关闭会话」仅非 ended、点击后进入既有 `delete-confirm-<id>`；退役 `session-close-<id>`；先红 → 转绿

判据：状态优先级与已结束优先各有断言；菜单动作用 mock clipboard 与 `fetch` 计数断言。

## 4. E2E（`shell/e2e/s6-session.spec.ts`）

- [ ] 4.1 seed 一个 mock 会话：断言会话头的标题、id8、workspace、`mock/mock`、询问、工作区可写、空闲徽标；实际请求集合 ⊆ 白名单常量（`/api/health`、`/api/sessions`、`/api/sessions/{id}/events`（含 `snapshot=1`）、`/api/commands?session_id=`、`/history/events`），头部与状态点不新增请求
- [ ] 4.2 seed `s1-tools.json`（write 需审批）并发送一条消息：断言左栏与头部同时转琥珀「等待审批」（`expect.poll`，超时 12s，容忍列表 ≤10s 轮询）；点批准后转蓝「运行中」，`turn/end` 后回灰「空闲」
- [ ] 4.3 会话项菜单：复制会话 ID 写剪贴板（授权 `clipboard-write`）、关闭会话需确认、已结束行菜单无关闭，Esc 关闭、Tab 到触发器可见菜单；断言 `session-close-<id>` 不存在；量 `boundingBox` 断言 idle → pending → running 三态下同一行行高与状态点横坐标不变（running 窗口在点批准后、`turn/end` 前抓取）
- [ ] 4.4 迁移既有 E2E：`sessions.spec.ts` 中通过 `session-close-<id>` 关闭会话的步骤改为先 hover 行再走菜单路径；`v3-render.spec.ts:79,161`、`v1-visual.spec.ts:52`、`v2-groups` / `s4-history` 只做确认（`canvas-current` 锚点保留，若引用了旧 testid 再改）

## 5. 门禁

- [ ] 5.1 `cd shell && npm run test && npm run typecheck` 全绿
- [ ] 5.2 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿（含既有 E2E）
- [ ] 5.3 `npx --yes openspec validate shell-s6-session-mgmt --strict` 全绿；`git diff --stat main...HEAD` 中 `src/` 为 0

## 6. 收尾四项（change 末尾固定）

- [ ] 6.1 真实端点：host + web 跑一个真实会话，核对头部 `provider/model`、审批/沙箱、workspace 与 `session/start.payload` 逐项相等；记 `docs/verification/shell-s6-session-mgmt-real-endpoint.md`
- [ ] 6.2 UAT：独立代理跑并独立判决（`docs/verification/shell-s6-session-mgmt-uat.md`；propose 时立骨架）
- [ ] 6.3 变异一轮：至少覆盖「待决优先反转」「ended 不优先」「非当前会话伪造待决」「字段回退顺序」「头部用全局默认补值」「菜单对 ended 也给关闭」「复制截断 id」「pending 仍用中性色」「头部改用回放裁剪记录」；记录 `docs/verification/shell-s6-session-mgmt-mutation.md`，存活即补测
- [ ] 6.4 Learning Gate：可复用教训写 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
