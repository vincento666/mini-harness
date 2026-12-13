# 验证契约

**日期**：2026-12-13 ｜ **diff 基线**：`70f9e71`（V3 tip）。这是人审的那一页；通过后进入 apply。

## 目标

把「十来个字段始终摊在表单里、且预填与目录无关」换成**项目 + 项目默认值 + 项目组头一句话新建**：项目是壳侧持久实体（localStorage，零协议），侧栏按项目分组，主按钮仍开面板（保留全字段覆盖）。

## 待裁决（人审）

| 分叉 | 建议 | 代价 |
|---|---|---|
| 项目持久化位置 | **壳侧 localStorage**（`shell:projects:1`） | 换浏览器/清缓存丢标题与默认值，会话本身不丢；宿主侧域记 PRD OQ20 / B 账 |
| 项目身份 | **绝对路径去空白去尾斜杠后字符串相等**，不做 `realpath` | 符号链接/大小写不同仍可能生成两个项目或落进「未分组」 |
| 项目默认值粒度 | 预设 + profile + 可选覆盖（provider/model/url/env/proxy/fixture/append_system_prompt/max_steps/window/reserve） | 默认值是快照，改 `Settings.profiles` 不回写项目 |
| 用户级 / 项目级 | **用户级 = 既有 `Settings` 基线，项目级逐键覆盖；解析顺序 项目 → 用户级 → 宿主默认** | 与 Codex 不同：mini 的项目允许覆盖 provider/profile（Codex 项目级明确不许覆盖这两项）；换来「换目录换模型」可用 |
| 「用户级」工作区 | **不传 `workspace`，宿主落到用户目录下的会话目录**；会话 id 记进 `userLevelSessionIds` 认领分组 | 用户级会话各自一个目录（不是同一个共享目录）；换浏览器丢认领集合 → 这些会话落「未分组」 |
| 主按钮语义 | **仍打开面板**（全字段覆盖入口），项目组头「＋」才是零表单 | 两处入口，需要文案区分「新建（用默认值）」与「自定义」 |
| 每组首屏条数 | **5 条 + 显示更多（+5）**，不持久化 | 长列表要多次点击；与 DSH 一致，换取侧栏可扫读 |
| 移除项目语义 | **只解绑**（不删目录、不删会话、不发 `DELETE`） | 用户可能期望「删项目=删东西」，文案必须写明 |
| 预设不可用 | **回落标准 + 项目组头角标给原因**，不静默发会被 400 的请求 | 实际请求体与项目里看到的预设不一致，需角标解释 |

## 可观察行为

1. 项目组头「＋」零表单创建会话：body = `planSessionBody().body`（项目默认值展开 + `workspace=project.path`），空字段不出现。
2. 建好后进入空态、焦点在 composer，没有任何表单展开。
3. 侧栏三段：用户级（恒在首、有「＋」）→ 各项目（`order`）→ 「未分组」（恒在末、无「＋」）；组内 `created_at` 倒序，每组 5 条 + 显示更多。
4. 刷新（重建 store）后项目、顺序、默认项目不变；`localStorage` 被写坏（坏 JSON / 错版本 / 相对路径 / 越界预设）时页面照常启动、非法条目被丢弃。
5. 项目可改名、改默认值、设默认、移除；移除不发 `DELETE`、不删目录，其会话回「未分组」。
6. 面板仍可覆盖全部 `POST /sessions` 字段（含 `fixture`/`append_system_prompt`），覆盖值不写回项目；空字段仍交给宿主默认；零项目时面板内联「先建项目」。
7. 「完全访问」仍受 `health.capabilities` 双开约束；项目默认值不可用时回落标准，组头角标与面板都写明原因。
8. 远程固定工作区导致 `400 INVALID_ARGUMENT` 时，该项目标为不可用、其「＋」禁用、不自动重试（网络里只有一次 `POST`）。
9. 默认值只作用于未来会话：改项目默认模型后，打开旧会话不产生任何创建请求，会话头模型不变。
10. 既有锚点不丢：`new-session-open`、`new-session-panel`、`new-session-submit`、`session-item-*`、`session-group`（含 `data-workspace`）全部保留；既有 vitest 与 44 条 E2E 在按 §6.2 迁移断言后全绿。
11. 两级配置：用户级「＋」的请求体**没有 `workspace` 键**，其余字段来自 `Settings`；项目只写了的键覆盖用户级，没写的键回落用户级；用户级新建的会话刷新后仍在用户级组。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/core/projects.test.ts`：`planSessionBody` 三档展开、空字段不出现、`workspace` 等值、`full` 回落带原因；`tests/stores/projects.test.ts`：`fetch` 收到的 body 与 `planSessionBody().body` 深相等 |
| 2 | `e2e/v4-projects.spec.ts`：点组头「＋」后页面无 `new-session-panel`，且 `document.activeElement` 是 composer 输入框（焦点由 `focusComposerNonce` 驱动，组件测试另断 nonce 变化后 `focus()`） |
| 3 | `tests/core/projects.test.ts`：`groupSessions` 过滤 `depth>0`、用户级恒在首、未分组恒最后、组内倒序、`order` 生效；`SessionSidebar.test.tsx`：7 条先 5 后 7，重挂载回 5 |
| 11 | `tests/core/projects.test.ts`：用户级 body 无 `workspace` 键、项目缺键回落 `Settings`；`tests/stores/projects.test.ts`：用户级会话 id 落进 `userLevelSessionIds` 并在重建后仍归组 |
| 4 | `tests/runtime/prefs.test.ts`：坏 JSON / 错版本 / 相对路径 / 越界 preset 全部丢弃且不抛；`tests/stores/projects.test.ts`：`vi.resetModules()` 重建 store 后顺序与默认项目一致（刷新路径另由 E2E 兜底） |
| 5 | `SessionSidebar.test.tsx`：移除后 `deleteSession` 未被调用、会话在「未分组」；E2E 断言网络里没有 `DELETE` |
| 6 | `NewSessionPanel.test.tsx`：`<details>` 默认关闭、有项目预填项目值、无项目预填 settings、提交后 `projectState` 深相等（未写回）、零项目内联区块未填路径不可提交 |
| 7 | `SessionSidebar.test.tsx` + `NewSessionPanel.test.tsx`：`allow_danger_full_access=false` 时 body 是 `workspace-write`/`ask`，组头角标 `title` 含原因 |
| 8 | `tests/stores/projects.test.ts`：`fetch` 返回 `400 INVALID_ARGUMENT` → `projectErrors` 非空、请求计数为 1；`SessionSidebar.test.tsx`：该组头「＋」禁用 |
| 9 | `tests/stores/projects.test.ts`：`updateProject` 后 `fetch` 未被调用、`sessions` 未变；`SessionSidebar.test.tsx`：旧会话仍显示原模型组合（会话头取自 `session/start`，不读项目默认值） |
| 10 | `cd shell && npm run test`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 三条命令退出码 0 |

## 坏法清单（变异种子）

1. `planSessionBody` 把空字符串字段也放进请求体 —— 行为 1 必红（body 键集合多出空值键）。
2. `preset` 只发 `sandbox` 不发 `approval`（或固定发 `ask`）—— 行为 1 必红。
3. `workspace` 取项目 `title` 而不是 `path` —— 行为 1 必红。
4. 组头「＋」改为打开面板 —— 行为 2 必红（出现 `new-session-panel`）。
5. 组内按 `created_at` 升序 —— 行为 3 必红。
6. 未分组组也渲染「＋」—— 行为 3 必红。
7. 显示更多一次性渲染全部 —— 行为 3 必红（首屏 7 条）。
8. `loadProjects` 不 catch（坏 JSON 直接抛）—— 行为 4 必红（渲染抛错）。
9. `removeProject` 顺手调用 `deleteSession` —— 行为 5 必红（出现 `DELETE`）。
10. 移除项目时把会话从 `sessionState` 删掉而不是靠分组解绑 —— 行为 5 必红（会话从列表消失）。
11. 面板提交后 `updateProject` 写回 —— 行为 6 必红（`projectState` 变了）。
12. `full` 不检查 capabilities 直接发 `danger-full-access` —— 行为 7 必红。
13. `INVALID_ARGUMENT` 后自动重试一次 —— 行为 8 必红（请求计数 2）。
14. `upsertProject` 同路径时换新 `id`/`createdAt` —— 行为 4 必红（重建后 id 变）。
15. `order` 修复缺失（直接按 `projects` 数组顺序渲染）—— 行为 4 必红（手动顺序丢失）。
16. `upsertProject` 整条覆盖 `defaults`（建项目表单只带 `title` 时清空 `max_steps`）—— 行为 4/6 必红（`planSessionBody` 少了 `max_steps`）。
17. `normalizePath` 接受相对路径（只 trim）—— 行为 4 必红（相对路径项目被载入）。
18. `groupSessions` 不再过滤 `depth > 0` —— 左栏出现子会话（既有断言红）。
19. 刷新失败时清空 `sessions` —— 既有「刷新失败不清空列表」判据必红。
20. `planSessionBody` 读 `settings`/全局状态而非入参项目 —— 行为 9 必红（改项目默认值后旧路径行为变化 / 纯度断言红）。
21. 用户级新建也塞 `workspace`（取 `Settings.defaults.workspace` 或 `""`）—— 行为 11 必红（body 出现 `workspace` 键）。
22. `groupSessions` 不认 `userLevelSessionIds`（用户级会话落进「未分组」）—— 行为 3/11 必红。
23. 项目 `defaults` 缺键时用空串/空值填进 body 而不是回落 `Settings` —— 行为 11 必红（body 缺 `provider`）。

## 不做（本 change 外）

宿主侧 `workspace` 域与 `/workspaces` 路由、归档/pin/排序模式、会话 fork、composer 内切模型或审批、项目级技能与记忆作用域、`realpath` 归一、跨设备同步。
