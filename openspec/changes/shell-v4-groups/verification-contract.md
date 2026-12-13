# 验证契约

**日期**：2026-12-13 ｜ **diff 基线**：`70f9e71`（V3 tip）。这是人审的那一页；通过后进入 apply。

## 目标

把「十来个字段始终摊在表单里、且预填与目录无关」换成**分组 + 分组默认值 + 零表单新建**：分组是「一个工作区目录 + 它自己的默认值」的壳侧持久实体（localStorage，零协议），侧栏按分组分组、「默认」组承接未归类会话，顶栏「新建会话」零表单落到「选中分组 / 默认」。

## 待裁决（人审）

| 分叉 | 建议 | 代价 |
|---|---|---|
| 分组持久化位置 | **壳侧 localStorage**（`shell:groups:1`） | 换浏览器/清缓存丢标题与默认值，会话本身不丢；宿主侧域记 PRD OQ20 / B 账 |
| 分组身份 | **绝对路径去空白去尾斜杠后字符串相等**，不做 `realpath` | 符号链接/大小写不同仍可能生成两个分组或落进「默认」 |
| 分组默认值粒度 | 预设 + profile + 可选覆盖（provider/model/url/env/proxy/fixture/append_system_prompt/max_steps/window/reserve） | 默认值是快照，改 `Settings.profiles` 不回写分组 |
| 全局默认 / 分组级 | **全局默认 = 既有 `Settings` 基线，分组级逐键覆盖；解析顺序 分组 → 全局默认 → 宿主默认；分组删键回落全局默认** | 与 Codex 不同：mini 的分组允许覆盖 provider/profile（Codex 的仓库级配置明确不许覆盖这两项）；换来「换目录换模型」可用 |
| 「默认」组语义 | **派生视图**：`workspace` 不匹配任何分组即归它；标题「默认」、恒排最后、无菜单但「＋」常显；在它里面新建**不传 `workspace`**（宿主落到用户目录下的会话目录） | 这些会话各自一个目录（不是同一个共享目录）；分组路径若恰好等于该目录，它们会归到那个分组 |
| 顶栏「新建会话」 | **零表单**，落点 = 当前选中分组；无选中时落「默认」；全字段覆盖走旁边「自定义…」（打开既有面板） | 两个入口，文案必须区分「用分组默认值新建」与「逐字段自定义」 |
| 选中分组 | **仅内存**，初值 = `defaultGroupId`；点「默认」组头 = 无选中；刷新后回到初值 | 刷新不保留临时点选，但不多一个持久化键 |
| 每组首屏条数 | **5 条 + 显示更多（+5）**，不持久化 | 长列表要多次点击；与 DSH 一致，换取侧栏可扫读 |
| 移除分组语义 | **只解绑**（不删目录、不删会话、不发 `DELETE`） | 用户可能期望「删分组=删东西」，文案必须写明 |
| 预设不可用 | **回落标准 + 分组组头角标给原因**，不静默发会被 400 的请求 | 实际请求体与分组里看到的预设不一致，需角标解释 |

## 可观察行为

1. 顶栏「新建会话」零表单创建会话：无选中分组时 body **没有 `workspace` 键**；选中分组时 body 的 `workspace` 等于该分组 `path`；都不展开任何表单。
2. 分组组头「＋」零表单创建会话：body = `planSessionBody(group, …).body`（分组默认值 + `workspace=group.path`），空字段不出现。
3. 建好后进入空态、焦点在 composer，没有任何表单展开。
4. 侧栏两段：各分组（`order`）→「默认」（恒在末、无菜单、「＋」常显）；组内 `created_at` 倒序，每组 5 条 + 显示更多；分组组头 `data-selected` 反映当前选中。
5. 刷新（重建 store）后分组、顺序、默认分组不变；`localStorage` 被写坏（坏 JSON / 错版本 / 相对路径 / 越界预设）时页面照常启动、非法条目被丢弃。
6. 分组可改名、改默认值、设默认、移除；移除不发 `DELETE`、不删目录，其会话回「默认」。
7. 「自定义…」面板仍可覆盖全部 `POST /sessions` 字段（含 `fixture`/`append_system_prompt`），覆盖值不写回分组；空字段仍交给宿主默认；零分组时面板内联「先建分组」。
8. 「完全访问」仍受 `health.capabilities` 双开约束；分组默认值不可用时回落标准，组头角标与面板都写明原因。
9. 远程固定工作区导致 `400 INVALID_ARGUMENT` 时，该分组标为不可用、其「＋」禁用、不自动重试（网络里只有一次 `POST`）。
10. 默认值只作用于未来会话：改分组默认模型后，打开旧会话不产生任何创建请求，会话头模型不变。
11. 既有锚点不丢：`new-session-open`、`new-session-custom`、`new-session-panel`、`new-session-submit`、`session-item-*`、`session-group`（含 `data-workspace`）全部保留；既有 vitest 与 44 条 E2E 在按 tasks §6.2 迁移断言后全绿。
12. 两级配置：分组只写了的键覆盖全局默认，没写的键回落全局默认（删键同样回落）；全局默认只是配置层，侧栏里没有「用户级」组。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/core/groups.test.ts`：`planSessionBody(null, …)` 无 `workspace` 键、`planSessionBody(group, …)` 的 `workspace === path`；`tests/stores/groups.test.ts`：`createSessionInGroup(null)` 的 body 无 `workspace`、`createSessionInGroup(id)` 的 body `workspace=path`；`SessionSidebar.test.tsx`：顶栏按钮在两种选中态下的 body |
| 2 | `tests/core/groups.test.ts`：`planSessionBody` 三档展开、空字段不出现、`full` 回落带原因；`tests/stores/groups.test.ts`：`fetch` 收到的 body 与 `planSessionBody().body` 深相等 |
| 3 | `e2e/v4-groups.spec.ts`：点组头「＋」后页面无 `new-session-panel`，且 `document.activeElement` 是 composer 输入框（焦点由 `focusComposerNonce` 驱动，组件测试另断 nonce 变化后 `focus()`） |
| 4 | `tests/core/groups.test.ts`：`groupSessions` 过滤 `depth>0`、分组按 `order`、「默认」组 `key="default"` 且恒最后、组内倒序；`SessionSidebar.test.tsx`：7 条先 5 后 7，重挂载回 5；`data-selected` 随点击变化 |
| 5 | `tests/runtime/prefs.test.ts`：坏 JSON / 错版本 / 相对路径 / 越界 preset 全部丢弃且不抛；`tests/stores/groups.test.ts`：`vi.resetModules()` 重建 store 后顺序、默认分组与 `selectedGroupId` 初值一致（刷新路径另由 E2E 兜底） |
| 6 | `SessionSidebar.test.tsx`：移除后 `deleteSession` 未被调用、会话在「默认」；E2E 断言网络里没有 `DELETE` |
| 7 | `NewSessionPanel.test.tsx`：`<details>` 默认关闭、按 `planSessionBody` 预填、提交后 `groupState` 深相等（未写回）、零分组内联区块未填路径不可提交 |
| 8 | `SessionSidebar.test.tsx` + `NewSessionPanel.test.tsx`：`allow_danger_full_access=false` 时 body 是 `workspace-write`/`ask`，组头角标 `title` 含原因 |
| 9 | `tests/stores/groups.test.ts`：`fetch` 返回 `400 INVALID_ARGUMENT` → `groupErrors` 非空、请求计数为 1；`SessionSidebar.test.tsx`：该组头「＋」禁用 |
| 10 | `tests/stores/groups.test.ts`：`updateGroup` 后 `fetch` 未被调用、`sessions` 未变；`SessionSidebar.test.tsx`：旧会话仍显示原模型组合（会话头取自 `session/start`，不读分组默认值） |
| 11 | `cd shell && npm run test`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 三条命令退出码 0 |
| 12 | `tests/core/groups.test.ts`：分组缺键回落 `settings`、分组删键后回到全局默认预设；`SessionSidebar.test.tsx`：无分组时左栏只有「默认」组（无「用户级」组） |

## 坏法清单（变异种子）

1. `planSessionBody` 把空字符串字段也放进请求体 —— 行为 1/2 必红（body 键集合多出空值键）。
2. `preset` 只发 `sandbox` 不发 `approval`（或固定发 `ask`）—— 行为 2 必红。
3. `workspace` 取分组 `title` 而不是 `path` —— 行为 2 必红。
4. `group=null` 时仍塞 `workspace: ""` —— 行为 1 必红（body 出现 `workspace` 键）。
5. 顶栏「新建会话」忽略 `selectedGroupId`（永远落「默认」）—— 行为 1 必红。
6. 顶栏「新建会话」改为打开面板 —— 行为 1 必红（出现 `new-session-panel`）。
7. 组头「＋」改为打开面板 —— 行为 2 必红。
8. 组内按 `created_at` 升序 —— 行为 4 必红。
9. 「默认」组也渲染「＋」或分组菜单 —— 行为 4 必红。
10. 「默认」组排在分组之前 —— 行为 4 必红。
11. 显示更多一次性渲染全部 —— 行为 4 必红（首屏 7 条）。
12. `loadGroups` 不 catch（坏 JSON 直接抛）—— 行为 5 必红（渲染抛错）。
13. `removeGroup` 顺手调用 `deleteSession` —— 行为 6 必红（出现 `DELETE`）。
14. 移除分组时把会话从 `sessionState` 删掉而不是靠分组解绑 —— 行为 6 必红（会话从列表消失）。
15. 面板提交后 `updateGroup` 写回 —— 行为 7 必红（`groupState` 变了）。
16. `full` 不检查 capabilities 直接发 `danger-full-access` —— 行为 8 必红。
17. `INVALID_ARGUMENT` 后自动重试一次 —— 行为 9 必红（请求计数 2）。
18. `upsertGroup` 同路径时换新 `id`/`createdAt` —— 行为 5 必红（重建后 id 变）。
19. `order` 修复缺失（直接按 `groups` 数组顺序渲染）—— 行为 5 必红（手动顺序丢失）。
20. `upsertGroup` 整条覆盖 `defaults`（建分组表单只带 `title` 时清空 `max_steps`）—— 行为 5/7 必红（`planSessionBody` 少了 `max_steps`）。
21. `normalizePath` 接受相对路径（只 trim）—— 行为 5 必红（相对路径分组被载入）。
22. `groupSessions` 不再过滤 `depth > 0` —— 左栏出现子会话（既有断言红）。
23. 刷新失败时清空 `sessions` —— 既有「刷新失败不清空列表」判据必红。
24. `planSessionBody` 读 `settings`/全局状态而非入参分组 —— 行为 10 必红（改分组默认值后旧路径行为变化 / 纯度断言红）。
25. 分组 `defaults` 缺键时用空串/空值填进 body 而不是回落 `settings` —— 行为 12 必红（body 缺 `provider`）。
26. `selectedGroupId` 写进 `GroupState` 落盘 —— 行为 5 必红（刷新后选中不回 `defaultGroupId`，且持久化内容多出键）。
27. `groupSessions` 把 `workspace` 不匹配的会话认领进第一个分组 —— 行为 4 必红（「默认」组为空/错位）。

## 不做（本 change 外）

宿主侧 `workspace` 域与 `/workspaces` 路由、归档/pin/排序模式、会话 fork、composer 内切模型或审批、分组级技能与记忆作用域、`realpath` 归一、跨设备同步、「用户级」分组与分组多级树。
