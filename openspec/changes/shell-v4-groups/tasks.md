# Tasks

> diff 基线 `70f9e71`（V3 tip）。每个红绿循环一次提交，提交信息带 task 编号。

## 1. 核心纯函数（core，node 环境）

- [ ] 1.1 写 `tests/core/groups.test.ts`：`normalizePath`（绝对路径、相对路径 → `null`、尾斜杠、根 `/`、空白）；先红 → 实现 `normalizePath` 转绿
- [ ] 1.2 同文件补 `upsertGroup`（同路径保留 `id`/`createdAt` 且 `defaults` 按键合并——已有 `max_steps=8` 不被只带 `title` 的表单清空；不同路径新增并追加 `order`）、`removeGroup`（清掉指向它的 `defaultGroupId`）、`setDefaultGroup`；先红 → 转绿
- [ ] 1.3 同文件补 `planSessionBody(group | null, settings, capabilities)`：两级逐键解析（分组 → 全局默认 `Settings` → 宿主默认）、三档预设展开双轴、空字段不出现、`group=null` 时不生成 `workspace` 键、分组时 `workspace === group.path`、`fixture`/`append_system_prompt` 可传递、`full` 在 capabilities 未双开时回落 `standard` 且 `fallbackReason` 非空；先红 → 转绿（`PRESET_AXES` 从 `NewSessionPanel` 移入本模块）
- [ ] 1.4 同文件补 `classifyCreateError`（`"INVALID_ARGUMENT: …"` → 码 + 人话；未知码 → `UNKNOWN`）与 `groupSessions`（过滤 `depth>0`、分组按 `order`、`workspace` 不匹配的会话归 `key="default"` 且恒在末、组内倒序）、`sliceGroup`；先红 → 转绿

## 2. 持久化（runtime）

- [ ] 2.1 写 `tests/runtime/prefs.test.ts`：`loadGroups` 对坏 JSON / `version` 错 / 相对路径 / 越界 `preset` 的丢弃、`order` 修复、`defaultGroupId` 指向不存在分组时丢弃、往返一致、`setItem` 抛错不抛；先红 → 实现 `loadGroups` / `saveGroups`（键 `shell:groups:1`）转绿

## 3. 状态切片（stores）

- [ ] 3.1 写 `tests/stores/groups.test.ts`：启动装载、`createGroup`（id 由 `crypto.randomUUID` 注入）落盘、`updateGroup` 不换 `id` 且不发请求、`removeGroup` 后会话回「默认」、`selectGroup` 只改内存不落盘、`vi.resetModules()` 后重载与持久化一致且 `selectedGroupId` 回到 `defaultGroupId`；先红 → 实现切片转绿
- [ ] 3.2 同文件补 `createSessionInGroup(groupId | null)`：`fetch` body 分别深等于 `planSessionBody(group, …)` / `planSessionBody(null, …)`（后者无 `workspace` 键）；`400 INVALID_ARGUMENT` → `groupErrors[groupId ?? "default"]` 非空、只发一次；成功时 `focusComposerNonce` 递增；先红 → 转绿

## 4. 侧栏分组与分组组头

- [ ] 4.1 改 `SessionSidebar.test.tsx`：两分组 + 「默认」组的顺序（「默认」恒在末）、组内倒序、「默认」组「＋」常显且无菜单、`data-workspace` 为分组路径（「默认」为空串）、组头 `data-selected` 随点击变化；先红（现按 workspace 分组）→ 接入 `groupSessions` 转绿
- [ ] 4.2 同文件补「显示更多」（7 条先 5、点后 7、重挂载回 5）与两条零表单入口：顶栏「新建会话」在无选中时断言 body 无 `workspace`、选中分组时断言 body 含 `workspace=<path>` 且无 `new-session-panel`；组头「＋」（`group-new-session-<id>`）断言 body 含 `workspace`；先红 → 转绿
- [ ] 4.3 同文件补分组菜单：改名、改默认值、设默认、移除（不调用 `deleteSession`、会话回「默认」）；回落角标与 `groupErrors` 挂组头且 `title` 含原因；先红 → 转绿

## 5. 面板与焦点

- [ ] 5.1 新增 `tests/components/NewSessionPanel.test.tsx`：`<details>` 默认折叠、按 `planSessionBody` 预填目标分组默认值、无分组时预填全局默认 `Settings`、提交 body 含分组字段、覆盖值不写回分组、零分组内联「先建分组」区块且未填路径不可提交；先红 → 改组件转绿
- [ ] 5.2 改 `tests/components/Settings.test.tsx`：预填断言改为「无分组时回落全局默认 settings」；转绿
- [ ] 5.3 新增 `tests/components/NewGroupPanel.test.tsx`：已知工作区下拉去重与手输、相对路径拒绝、重复路径提示复用；先红 → 实现组件转绿
- [ ] 5.4 `Composer` 接 `focusComposerNonce`（`useEffect` 里 focus），组件测试断言 nonce 变化后输入框获得焦点；先红 → 转绿

## 6. 浏览器判据与门禁

- [ ] 6.1 写 `e2e/v4-groups.spec.ts`：建分组 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 顶栏「新建会话」在未选中分组时建「默认」组会话（body 无 `workspace`）→ 刷新后分组/顺序/默认分组不变 → 移除分组后会话回「默认」且网络无 `DELETE`
- [ ] 6.2 迁移既有 E2E：`e2e/sessions.spec.ts`（`new-session-open` 现在零表单新建，原本要打开面板的用例改点 `new-session-custom`；`session-group[data-workspace]` 语义改为分组路径/「默认」空串）与 `e2e/s3-view.spec.ts`（同上）逐条改断言至绿
- [ ] 6.3 `scripts/shell-gates.sh` 增一条规则：`core` 禁止 import `runtime` / `stores` / `components`（本 change 的 `core/groups.ts` 自带类型）；跑一次确认零命中
- [ ] 6.4 `cd shell && npm run test && npm run typecheck` 全绿；`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`（含既有 44+ 条 E2E 与新增）全绿
- [ ] 6.5 文档同步：`shell/ARCHITECTURE.md` 的分组描述改按分组；PRD §4.7 回填 apply 期间的裁决（如有）

## 7. 收尾（四项，缺一不得归档）

- [ ] 7.1 真实端点验收：host + web 起真实会话，在分组默认值下零表单新建并跑一轮真实回答（`docs/verification/shell-v4-groups-real-endpoint.md`）
- [ ] 7.2 UAT 验收：独立代理跑并独立判决（`docs/verification/shell-v4-groups-uat.md`，骨架已在 propose 时立；涉及观感的场次先问人由谁跑）
- [ ] 7.3 变异测试一轮（`docs/verification/shell-v4-groups-mutation.md`；每个变异必须改变可观察行为）
- [ ] 7.4 Learning Gate（`docs/lessons.md`：可执行项必须带 Executor，判断类写 `Why not executable`；无可复用项写 `NO-PROMOTION`）
