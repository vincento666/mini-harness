# 验证契约

**日期**：2026-12-13 ｜ **diff 基线**：`70f9e71`（V3 tip）。这是人审的那一页；通过后进入 apply。

## 目标

把「十来个字段始终摊在表单里、且预填与目录无关」换成**工作区 + 工作区默认值 + 零表单新建**：工作区是「一个目录 + 它自己的默认值」的壳侧持久实体（localStorage，零协议），侧栏按工作区分组、「未分组」派生组承接未归类会话（恒排最后、没有任何按钮），顶部「新会话」零表单落到最后一次选中的工作区（未选中落「未分组」）。

## 待裁决（人审）

| 分叉 | 建议 | 代价 |
|---|---|---|
| 工作区持久化位置 | **壳侧 localStorage**（`shell:workspaces:1`） | 换浏览器/清缓存丢标题与默认值，会话本身不丢；宿主侧域记 PRD OQ20 / B 账 |
| 工作区身份 | **绝对路径去空白去尾斜杠后字符串相等**，不做 `realpath` | 符号链接/大小写不同仍可能生成两个工作区或落进「未分组」 |
| 工作区默认值粒度 | 预设 + profile + 可选覆盖（provider/model/url/env/proxy/fixture/append_system_prompt/max_steps/window/reserve） | 默认值是快照，改 `Settings.profiles` 不回写工作区 |
| 全局默认 / 工作区级 | **全局默认 = 既有 `Settings` 基线，工作区级逐键覆盖；解析顺序 工作区 → 全局默认 → 宿主默认；工作区删键回落全局默认** | 与 Codex 不同：mini 的工作区允许覆盖 provider/profile（Codex 的仓库级配置明确不许覆盖这两项）；换来「换目录换模型」可用 |
| 「未分组」组语义 | **派生视图**：会话的 `workspace` 字段不匹配任何工作区即归它；标题「未分组」、恒排最后、**没有任何按钮**（无「＋」、无「…」菜单），点组头 = 取消选中工作区 | 想在该组里新建要先取消选中（点它的组头），显式入口只剩顶部「新会话」与「自定义…」 |
| 顶部「新会话」 | **零表单**，落点 = **最后一次选中的工作区**（`lastSelectedWorkspaceId` 跨刷新保留）；无选中或无工作区时落「未分组」；全字段覆盖走旁边「自定义…」 | 两个入口，文案必须区分「用工作区默认值新建」与「逐字段自定义」 |
| 选中工作区 | **持久化**：`lastSelectedWorkspaceId` 与工作区清单同一份状态；点选组头 / 组头「＋」/ 菜单「设为默认工作区」都写它；点「未分组」组头删键 | 每次点选都落盘（写失败静默，回到未选中） |
| 工作区组头 | **不可折叠**：无 chevron、无 collapse 状态；文件夹图标 + 标题（空取路径末段）+ hover 出「＋」与「…」；图标按钮复用 `IconButton`（`aria-label` + `title`） | 不能一键收起某组，长列表靠每组 5 条 + 显示更多控高 |
| 每组首屏条数 | **5 条 + 显示更多（+5）**，不持久化 | 长列表要多次点击；与 DSH 一致，换取侧栏可扫读 |
| 移除工作区语义 | **只解绑**（不删目录、不删会话、不发 `DELETE`） | 用户可能期望「删工作区=删东西」，文案必须写明 |
| 预设不可用 | **回落标准 + 工作区组头角标给原因**，不静默发会被 400 的请求 | 实际请求体与工作区里看到的预设不一致，需角标解释 |

## 可观察行为

1. 顶部「新会话」零表单创建会话：无选中工作区时 body **没有 `workspace` 键**；上次选中过工作区时 body 的 `workspace` 等于该工作区 `path`（刷新后仍然如此）；都不展开任何表单。
2. 工作区组头「＋」零表单创建会话：先把该工作区写进选中态，body = `planSessionBody(workspace, …).body`（工作区默认值 + `workspace=workspace.path`），空字段不出现。
3. 建好后进入空态、焦点在 composer，没有任何表单展开。
4. 侧栏两段：各工作区（`order`）→「未分组」（恒在末、**没有任何按钮**、点组头取消选中）；组内 `created_at` 倒序，每组 5 条 + 显示更多；工作区组头 `data-selected` 反映当前选中，`data-workspace` 为该工作区路径（「未分组」为空串）。
5. 工作区组头不可折叠：无 chevron、连续点击不改变组的可见性；图标按钮的 `aria-label` 与 `title` 均非空。
6. 刷新（重建 store）后工作区、顺序、`lastSelectedWorkspaceId` 不变；`localStorage` 被写坏（坏 JSON / 错版本 / 相对路径 / 越界预设）时页面照常启动、非法条目被丢弃。
7. 工作区可改名、改默认值、设为默认工作区、移除；移除不发 `DELETE`、不删目录，其会话回「未分组」。
8. 「自定义…」面板仍可覆盖全部 `POST /sessions` 字段（含 `fixture`/`append_system_prompt`），覆盖值不写回工作区；空字段仍交给宿主默认；零工作区时面板内联「先建工作区」。
9. 「完全访问」仍受 `health.capabilities` 双开约束；工作区默认值不可用时回落标准，组头角标与面板都写明原因。
10. 远程固定工作区导致 `400 INVALID_ARGUMENT` 时，该工作区标为不可用、其「＋」禁用、不自动重试（网络里只有一次 `POST`）。
11. 默认值只作用于未来会话：改工作区默认模型后，打开旧会话不产生任何创建请求，会话头模型不变。
12. 既有锚点不丢：`new-session-open`、`new-session-custom`、`new-session-panel`、`new-session-submit`、`session-item-*`、`session-group`（含 `data-workspace`）全部保留；既有 vitest 与 44 条 E2E 在按 tasks §6.2 迁移断言后全绿。
13. 两级配置：工作区只写了的键覆盖全局默认，没写的键回落全局默认（删键同样回落）；全局默认只是配置层，侧栏里没有「用户级」组。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/core/workspaces.test.ts`：`planSessionBody(null, …)` 无 `workspace` 键、`planSessionBody(workspace, …)` 的 `workspace === path`；`tests/stores/workspaces.test.ts`：`createSessionInWorkspace(null)` 的 body 无 `workspace`、`createSessionInWorkspace(id)` 的 body `workspace=path`；`SessionSidebar.test.tsx`：顶部按钮在两种选中态下的 body |
| 2 | `tests/core/workspaces.test.ts`：`planSessionBody` 三档展开、空字段不出现、`full` 回落带原因；`tests/stores/workspaces.test.ts`：`fetch` 收到的 body 与 `planSessionBody().body` 深相等，且「＋」后 `selectedWorkspaceId` 等于该工作区 |
| 3 | `e2e/v4-workspaces.spec.ts`：点组头「＋」后页面无 `new-session-panel`，且 `document.activeElement` 是 composer 输入框（焦点由 `focusComposerNonce` 驱动，组件测试另断 nonce 变化后 `focus()`） |
| 4 | `tests/core/workspaces.test.ts`：`groupSessions` 过滤 `depth>0`、工作区按 `order`、「未分组」组 `key="ungrouped"` 且恒最后、组内倒序；`SessionSidebar.test.tsx`：7 条先 5 后 7，重挂载回 5；`data-selected` 随点击变化 |
| 5 | `SessionSidebar.test.tsx`：组头无 chevron、点击两次后组内仍可见；每个图标按钮 `aria-label` 与 `title` 非空；「未分组」组头 `querySelectorAll("button")` 为空 |
| 6 | `tests/runtime/prefs.test.ts`：坏 JSON / 错版本 / 相对路径 / 越界 preset 全部丢弃且不抛；`tests/stores/workspaces.test.ts`：`vi.resetModules()` 重建 store 后顺序、选中初值与持久化一致（刷新路径另由 E2E 兜底） |
| 7 | `SessionSidebar.test.tsx`：移除后 `deleteSession` 未被调用、会话在「未分组」；E2E 断言网络里没有 `DELETE` |
| 8 | `NewSessionPanel.test.tsx`：`<details>` 默认关闭、按 `planSessionBody` 预填、提交后 `workspaceState` 深相等（未写回）、零工作区内联区块未填路径不可提交 |
| 9 | `SessionSidebar.test.tsx` + `NewSessionPanel.test.tsx`：`allow_danger_full_access=false` 时 body 是 `workspace-write`/`ask`，组头角标 `title` 含原因 |
| 10 | `tests/stores/workspaces.test.ts`：`fetch` 返回 `400 INVALID_ARGUMENT` → `workspaceErrors` 非空、请求计数为 1；`SessionSidebar.test.tsx`：该组头「＋」禁用 |
| 11 | `tests/stores/workspaces.test.ts`：`updateWorkspace` 后 `fetch` 未被调用、`sessions` 未变；`SessionSidebar.test.tsx`：旧会话仍显示原模型组合（会话头取自 `session/start`，不读工作区默认值） |
| 12 | `cd shell && npm run test`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 三条命令退出码 0 |
| 13 | `tests/core/workspaces.test.ts`：工作区缺键回落 `settings`、工作区删键后回到全局默认预设；`SessionSidebar.test.tsx`：无工作区时左栏只有「未分组」组（无「用户级」组） |

## 坏法清单（变异种子）

1. `planSessionBody` 把空字符串字段也放进请求体 —— 行为 1/2 必红（body 键集合多出空值键）。
2. `preset` 只发 `sandbox` 不发 `approval`（或固定发 `ask`）—— 行为 2 必红。
3. `workspace` 取工作区 `title` 而不是 `path` —— 行为 2 必红。
4. 目标为 `null` 时仍塞 `workspace: ""` —— 行为 1 必红（body 出现 `workspace` 键）。
5. 顶部「新会话」忽略 `selectedWorkspaceId`（永远落「未分组」）—— 行为 1 必红。
6. 顶部「新会话」改为打开面板 —— 行为 1 必红（出现 `new-session-panel`）。
7. 组头「＋」改为打开面板 —— 行为 2 必红。
8. 组内按 `created_at` 升序 —— 行为 4 必红。
9. 「未分组」组头被渲染出「＋」—— 行为 4/5 必红（`querySelectorAll("button")` 非空）。
10. 「未分组」组头出现「…」菜单 —— 行为 4/5 必红（多出菜单按钮）。
11. 「未分组」组排在首个工作区之前 —— 行为 4 必红。
12. 顶部「新会话」在无选中时仍带 `workspace`（例如把当前目录或空串塞进请求体）—— 行为 1 必红。
13. `lastSelectedWorkspaceId` 不写进持久化状态（只留内存）—— 行为 1/6 必红（刷新后落「未分组」、`vi.resetModules()` 后选中丢失）。
14. 显示更多一次性渲染全部 —— 行为 4 必红（首屏 7 条）。
15. `loadWorkspaces` 不 catch（坏 JSON 直接抛）—— 行为 6 必红（渲染抛错）。
16. `removeWorkspace` 顺手调用 `deleteSession` —— 行为 7 必红（出现 `DELETE`）。
17. 移除工作区时把会话从 `sessionState` 删掉而不是靠归属解绑 —— 行为 7 必红（会话从列表消失）。
18. 面板提交后 `updateWorkspace` 写回 —— 行为 8 必红（`workspaceState` 变了）。
19. `full` 不检查 capabilities 直接发 `danger-full-access` —— 行为 9 必红。
20. `INVALID_ARGUMENT` 后自动重试一次 —— 行为 10 必红（请求计数 2）。
21. `upsertWorkspace` 同路径时换新 `id`/`createdAt` —— 行为 6 必红（重建后 id 变）。
22. `order` 修复缺失（直接按 `workspaces` 数组顺序渲染）—— 行为 6 必红（手动顺序丢失）。
23. `upsertWorkspace` 整条覆盖 `defaults`（建工作区表单只带 `title` 时清空 `max_steps`）—— 行为 6/8 必红（`planSessionBody` 少了 `max_steps`）。
24. `normalizePath` 接受相对路径（只 trim）—— 行为 6 必红（相对路径工作区被载入）。
25. `groupSessions` 不再过滤 `depth > 0` —— 左栏出现子会话（既有断言红）。
26. 刷新失败时清空 `sessions` —— 既有「刷新失败不清空列表」判据必红。
27. `planSessionBody` 读 `settings`/全局状态而非入参工作区 —— 行为 11 必红（改工作区默认值后旧路径行为变化 / 纯度断言红）。
28. 工作区 `defaults` 缺键时用空串/空值填进 body 而不是回落 `settings` —— 行为 13 必红（body 缺 `provider`）。
29. 点「未分组」组头不取消选中（保留上一个工作区）—— 行为 1/4 必红（顶部「新会话」仍带 `workspace`）。
30. `groupSessions` 把不匹配任何工作区的会话认领进第一个工作区 —— 行为 4 必红（「未分组」组为空/错位）。
31. 工作区组头渲染 chevron 或加了 collapse 状态 —— 行为 5 必红。
32. 图标按钮只用图标不写 `aria-label`/`title` —— 行为 5 必红（可访问名断言红）。

## 不做（本 change 外）

宿主侧 `workspace` 域与 `/workspaces` 路由、归档/pin/排序模式、会话 fork、composer 内切模型或审批、工作区级技能与记忆作用域、`realpath` 归一、跨设备同步、「用户级」工作区与工作区多级树、工作区组头折叠。
