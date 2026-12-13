# Tasks

> diff 基线 `70f9e71`（V3 tip）。每个红绿循环一次提交，提交信息带 task 编号。本 change 的实体叫**工作区**（`Workspace`），未归类会话归**「未分组」**派生组；文中「会话的 `workspace` 字段」专指宿主返回的目录字符串。

## 1. 核心纯函数（core，node 环境）

- [x] 1.1 写 `tests/core/workspaces.test.ts`：`normalizePath`（绝对路径、相对路径 → `null`、尾斜杠、根 `/`、空白）；先红 → 实现 `normalizePath` 转绿
- [x] 1.2 同文件补 `upsertWorkspace`（同路径保留 `id`/`createdAt` 且 `defaults` 按键合并——已有 `max_steps=8` 不被只带 `title` 的表单清空；不同路径新增并追加 `order`）、`removeWorkspace`（清掉指向它的 `lastSelectedWorkspaceId`）、`workspaceForSession`（会话的 `workspace` 字段 → 工作区实体，不匹配返回 `null`）；先红 → 转绿
- [x] 1.3 同文件补 `planSessionBody(workspace | null, settings, capabilities)`：两级逐键解析（工作区 → 全局默认 `Settings` → 宿主默认）、三档预设展开双轴、空字段不出现、目标为 `null` 时不生成 `workspace` 键、目标为工作区时 `workspace === workspace.path`、`fixture`/`append_system_prompt` 可传递、`full` 在 capabilities 未双开时回落 `standard` 且 `fallbackReason` 非空；先红 → 转绿（`PRESET_AXES` 从 `NewSessionPanel` 移入本模块）
- [x] 1.4 同文件补 `classifyCreateError`（`"INVALID_ARGUMENT: …"` → 码 + 人话；未知码 → `UNKNOWN`）与 `groupSessions`（过滤 `depth>0`、工作区按 `order`、`workspace` 字段不匹配的会话归 `key="ungrouped"` 且恒在末、组内倒序）、`sliceGroup`；先红 → 转绿

## 2. 持久化（runtime）

- [x] 2.1 写 `tests/runtime/prefs.test.ts`：`loadWorkspaces` 对坏 JSON / `version` 错 / 相对路径 / 越界 `preset` 的丢弃、`order` 修复、`lastSelectedWorkspaceId` 指向不存在工作区时丢弃、往返一致、`setItem` 抛错不抛；先红 → 实现 `loadWorkspaces` / `saveWorkspaces`（键 `shell:workspaces:1`）转绿

## 3. 状态切片（stores）

- [x] 3.1 写 `tests/stores/workspaces.test.ts`：启动装载、`createWorkspace`（id 由 `crypto.randomUUID` 注入）落盘、`updateWorkspace` 不换 `id` 且不发请求、`removeWorkspace` 后会话回「未分组」、`selectWorkspace(id)` 写 `lastSelectedWorkspaceId` 并落盘、`selectWorkspace(null)` 删键、`vi.resetModules()` 后重载与持久化一致且 `selectedWorkspaceId` 回到 `lastSelectedWorkspaceId`；先红 → 实现切片转绿
- [x] 3.2 同文件补 `createSessionInWorkspace(workspaceId | null)`：`fetch` body 分别深等于 `planSessionBody(workspace, …)` / `planSessionBody(null, …)`（后者无 `workspace` 键）；`400 INVALID_ARGUMENT` → `workspaceErrors[workspaceId ?? "ungrouped"]` 非空、只发一次；成功时 `focusComposerNonce` 递增；先红 → 转绿

## 4. 侧栏工作区与组头

- [x] 4.1 改 `SessionSidebar.test.tsx`：两工作区 + 「未分组」组的顺序（「未分组」恒在末）、组内倒序、`data-workspace` 为工作区路径（「未分组」为空串）、`data-selected` 随点击变化、`data-ungrouped` 仅「未分组」组有；先红（现按会话 `workspace` 字段分组）→ 接入 `groupSessions` 转绿
- [x] 4.2 同文件补「未分组」组头：**不渲染任何按钮**（无「＋」、无「…」菜单），点组头后选中被清空；再补组头**不可折叠**：不渲染 chevron、连续点击不改变组的可见性（没有 collapse 状态）；先红 → 转绿
- [x] 4.3 同文件补「显示更多」（7 条先 5、点后 7、重挂载回 5）与两条零表单入口：顶部「新会话」在无选中时断言 body 无 `workspace`、在选中工作区时断言 body 含 `workspace=<path>` 且无 `new-session-panel`；组头「＋」（`new-session-in-<id>`）断言 body 含 `workspace` 且同时把该工作区写进选中态；先红 → 转绿
- [x] 4.4 同文件补工作区菜单：改名、改默认值、设为默认工作区（写 `lastSelectedWorkspaceId`）、移除（不调用 `deleteSession`、会话回「未分组」）；回落角标与 `workspaceErrors` 挂组头且 `title` 含原因；图标按钮的 `aria-label` 与 `title` 均非空；先红 → 转绿

## 5. 面板与焦点

- [x] 5.1 新增 `tests/components/NewSessionPanel.test.tsx`：`<details>` 默认折叠、按 `planSessionBody` 预填目标工作区默认值、无工作区时预填全局默认 `Settings`、提交 body 含工作区字段、覆盖值不写回工作区、零工作区内联「先建工作区」区块且未填路径不可提交；先红 → 改组件转绿
- [x] 5.2 改 `tests/components/Settings.test.tsx`：预填断言改为「无工作区时回落全局默认 settings」；转绿
- [x] 5.3 新增 `tests/components/NewWorkspacePanel.test.tsx`：已知工作区下拉去重与手输、相对路径拒绝、重复路径提示复用；先红 → 实现组件转绿
- [x] 5.4 `Composer` 接 `focusComposerNonce`（`useEffect` 里 focus），组件测试断言 nonce 变化后输入框获得焦点；先红 → 转绿

## 6. 浏览器判据与门禁

- [x] 6.1 写 `e2e/v4-workspaces.spec.ts`：建工作区 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 顶部「新会话」在未选中工作区时建「未分组」会话（body 无 `workspace`）→ 刷新后工作区/顺序/选中态不变 → 移除工作区后会话回「未分组」且网络无 `DELETE`
- [x] 6.2 迁移既有 E2E：`e2e/sessions.spec.ts`（`new-session-open` 现在零表单新建，原本要打开面板的用例改点 `new-session-custom`；`session-group[data-workspace]` 语义改为工作区路径/「未分组」空串）与 `e2e/s3-view.spec.ts`（同上）逐条改断言至绿
- [x] 6.3 `scripts/shell-gates.sh` 增一条规则：`core` 禁止 import `runtime` / `stores` / `components`（本 change 的 `core/workspaces.ts` 自带类型）；跑一次确认零命中
- [x] 6.4 `cd shell && npm run test && npm run typecheck` 全绿；`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`（含既有 44+ 条 E2E 与新增）全绿
- [x] 6.5 文档同步：`shell/ARCHITECTURE.md` 的工作区描述改按工作区；PRD §4.7 回填 apply 期间的裁决（如有）

## 7. 收尾（四项，缺一不得归档）

- [ ] 7.1 真实端点验收：host + web 起真实会话，在工作区默认值下零表单新建并跑一轮真实回答（`docs/verification/shell-v4-workspaces-real-endpoint.md`）
- [ ] 7.2 UAT 验收：独立代理跑并独立判决（`docs/verification/shell-v4-workspaces-uat.md`，骨架已在 propose 时立；涉及观感的场次先问人由谁跑）
- [ ] 7.3 变异测试一轮（`docs/verification/shell-v4-workspaces-mutation.md`；每个变异必须改变可观察行为）
- [ ] 7.4 Learning Gate（`docs/lessons.md`：可执行项必须带 Executor，判断类写 `Why not executable`；无可复用项写 `NO-PROMOTION`）
