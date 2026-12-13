# Tasks

> diff 基线 `70f9e71`（V3 tip）。每个红绿循环一次提交，提交信息带 task 编号。

## 1. 核心纯函数（core，node 环境）

- [ ] 1.1 写 `tests/core/projects.test.ts`：`normalizePath`（绝对路径、相对路径 → `null`、尾斜杠、根 `/`、空白）；先红 → 实现 `normalizePath` 转绿
- [ ] 1.2 同文件补 `upsertProject`（同路径保留 `id`/`createdAt` 且 `defaults` 按键合并——已有 `max_steps=8` 不被只带 `title` 的表单清空；不同路径新增并追加 `order`）、`removeProject`（清 `defaultProjectId`）、`setDefaultProject`；先红 → 转绿
- [ ] 1.3 同文件补 `planSessionBody`：三级逐键解析（项目 → 用户级 `Settings` → 宿主默认）、三档预设展开双轴、空字段不出现、项目不出现 `workspace` 键时（用户级）不生成该键、`fixture`/`append_system_prompt` 可传递、`full` 在 capabilities 未双开时回落 `standard` 且 `fallbackReason` 非空；先红 → 转绿（`PRESET_AXES` 从 `NewSessionPanel` 移入本模块）
- [ ] 1.4 同文件补 `classifyCreateError`（`"INVALID_ARGUMENT: …"` → 码 + 人话；未知码 → `UNKNOWN`）与 `groupSessions`（过滤 `depth>0`、用户级组按 `userLevelSessionIds` 认领且恒在首、项目按 `order`、未分组恒最后、组内倒序）、`sliceGroup`；先红 → 转绿

## 2. 持久化（runtime）

- [ ] 2.1 写 `tests/runtime/prefs.test.ts`：`loadProjects` 对坏 JSON / `version` 错 / 相对路径 / 越界 `preset` 的丢弃、`order` 修复、往返一致、`setItem` 抛错不抛；先红 → 实现 `loadProjects` / `saveProjects` 转绿

## 3. 状态切片（stores）

- [ ] 3.1 写 `tests/stores/projects.test.ts`：启动装载、`createProject`（id 由 `crypto.randomUUID` 注入）落盘、`updateProject` 不换 `id` 且不发请求、`removeProject` 后会话回「未分组」、`vi.resetModules()` 后重载与持久化一致；先红 → 实现切片转绿
- [ ] 3.2 同文件补 `createSessionInProject` 与 `createSessionUserLevel`：两者 `fetch` body 分别深等于 `planSessionBody(project, …)` / `planSessionBody(null, …)`；用户级 body 无 `workspace` 键且返回 id 记入 `userLevelSessionIds`；`400 INVALID_ARGUMENT` → `projectErrors[id]` 非空、只发一次；成功时 `focusComposerNonce` 递增；先红 → 转绿

## 4. 侧栏分组与项目组头

- [ ] 4.1 改 `SessionSidebar.test.tsx`：用户级 + 两项目 + 未分组的四段顺序与标题（用户级恒在首、未分组恒在末）、组内倒序、未分组无「＋」而用户级有、`data-workspace` 为项目路径（用户级/未分组为空串）；先红（现按 workspace 分组）→ 接入 `groupSessions` 转绿
- [ ] 4.2 同文件补「显示更多」（7 条先 5、点后 7、重挂载回 5）与两个「＋」的零表单创建（项目组头断言 body 含 `workspace`；用户级组头断言 body 无 `workspace` 且 id 记入 `userLevelSessionIds`、无 `new-session-panel`）；先红 → 转绿
- [ ] 4.3 同文件补项目菜单：改名、改默认值、设默认、移除（不调用 `deleteSession`、会话回「未分组」）；回落角标与 `projectErrors` 挂组头且 `title` 含原因；先红 → 转绿

## 5. 面板与焦点

- [ ] 5.1 新增 `tests/components/NewSessionPanel.test.tsx`：`<details>` 默认折叠、有项目时预填项目默认值、无项目时预填 `Settings`、提交 body 含项目字段、覆盖值不写回项目、零项目内联「先建项目」区块且未填路径不可提交；先红 → 改组件转绿
- [ ] 5.2 改 `tests/components/Settings.test.tsx`：预填断言改为「无项目时回落 settings」；转绿
- [ ] 5.3 新增 `tests/components/NewProjectPanel.test.tsx`：已知工作区下拉去重与手输、相对路径拒绝、重复路径提示复用；先红 → 实现组件转绿
- [ ] 5.4 `Composer` 接 `focusComposerNonce`（`useEffect` 里 focus），组件测试断言 nonce 变化后输入框获得焦点；先红 → 转绿

## 6. 浏览器判据与门禁

- [ ] 6.1 写 `e2e/v4-projects.spec.ts`：建项目 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 刷新后分组/顺序/默认项目不变 → 移除项目后会话回「未分组」且网络无 `DELETE`
- [ ] 6.2 迁移既有 E2E：`e2e/sessions.spec.ts`（主按钮仍开面板，锚点不变；`session-group[data-workspace]` 语义改为项目路径/空串）与 `e2e/s3-view.spec.ts`（同上）逐条改断言至绿
- [ ] 6.3 `scripts/shell-gates.sh` 增一条规则：`core` 禁止 import `runtime` / `stores` / `components`（本 change 的 `core/projects.ts` 自带类型）；跑一次确认零命中
- [ ] 6.4 `cd shell && npm run test && npm run typecheck` 全绿；`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`（含既有 44+ 条 E2E 与新增）全绿
- [ ] 6.5 文档同步：`shell/ARCHITECTURE.md` 的分组描述改项目分组；PRD §4.7 回填 apply 期间的裁决（如有）

## 7. 收尾（四项，缺一不得归档）

- [ ] 7.1 真实端点验收：host + web 起真实会话，在项目默认值下零表单新建并跑一轮真实回答（`docs/verification/shell-v4-projects-real-endpoint.md`）
- [ ] 7.2 UAT 验收：独立代理跑并独立判决（`docs/verification/shell-v4-projects-uat.md`，骨架已在 propose 时立；涉及观感的场次先问人由谁跑）
- [ ] 7.3 变异测试一轮（`docs/verification/shell-v4-projects-mutation.md`；每个变异必须改变可观察行为）
- [ ] 7.4 Learning Gate（`docs/lessons.md`：可执行项必须带 Executor，判断类写 `Why not executable`；无可复用项写 `NO-PROMOTION`）
