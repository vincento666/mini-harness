# shell-v4-workspaces：design

## 1. 边界

纯壳改动：`shell/src/{components,core,stores,runtime}`、`shell/tests/**`、`shell/e2e/**`、`scripts/shell-gates.sh`（新增一条「core 禁止 import runtime/stores/components」，不加例外）。零 `src/`（Python）、零协议、零依赖。**diff 基线 = V3 tip `70f9e71`**（V3 未归档；本 change 只允许触及下列文件，评审与归档时以「相对 `70f9e71` 的 diff」为准）。分层：纯函数在 `core/workspaces.ts`，持久化在 `runtime/prefs.ts`，状态与意图在 `stores/app.ts`，渲染在 `components/`。

## 2. 数据形状（`core/workspaces.ts`，自带类型，不 import `runtime/types`）

```ts
export type Preset = "standard" | "readonly" | "full";

export interface WorkspaceDefaults {
  preset: Preset;
  profile?: string;
  provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
  fixture?: string; append_system_prompt?: string;   // mock 会话与追加提示
  max_steps?: number; window?: number; reserve?: number;
}

export interface Workspace {
  id: string; path: string; title: string;
  defaults: WorkspaceDefaults;
  createdAt: string;
}

export interface WorkspaceState {
  version: 1;
  workspaces: Workspace[];
  order: string[];                    // 工作区在侧栏的显示顺序
  lastSelectedWorkspaceId?: string;   // 最后一次选中的工作区；跨刷新保留。删键 = 未选中
}

/** preset → 双轴；capabilities 未双开时回落 standard。fallbackReason 非空即需要提示。 */
export interface SessionBodyPlan {
  body: {
    sandbox: "read-only" | "workspace-write" | "danger-full-access";
    approval: "ask" | "auto";
    provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
    fixture?: string; append_system_prompt?: string;
    max_steps?: number; window?: number; reserve?: number;
    workspace?: string;               // 只有在目标工作区非 null 时出现，且恒等于 workspace.path
  };
  fallbackReason: string | null;
}

export function normalizePath(raw: string): string | null;   // trim + 去尾斜杠；非 `/` 开头 → null
export function upsertWorkspace(state: WorkspaceState, next: Workspace): WorkspaceState;  // 同 path：保留 id/createdAt，defaults 按键合并
export function removeWorkspace(state: WorkspaceState, id: string): WorkspaceState;       // 顺带清掉指向它的 lastSelectedWorkspaceId
export function workspaceForSession(state: WorkspaceState, sessionWorkspace: string): Workspace | null;
/** 两级解析：工作区 defaults → 全局默认 Settings（profiles[0] + defaults）→ 宿主默认；workspace 为 null = 「未分组」。 */
export function planSessionBody(
  workspace: Workspace | null,
  settings: Settings,
  capabilities: Capabilities | null,
): SessionBodyPlan;
export function classifyCreateError(message: string): { code: string; human: string };
export function groupSessions(sessions: SessionEntry[], state: WorkspaceState): Array<{
  key: string;               // 工作区 id；「未分组」组恒为 "ungrouped"
  title: string;             // 工作区标题；「未分组」组恒为 "未分组"
  path: string | null;       // 工作区 path；「未分组」组为 null
  items: SessionEntry[];
  total: number;
}>;   // 过滤 depth>0；工作区按 order → 末尾「未分组」组；组内 created_at 倒序
export function sliceGroup<T>(items: T[], limit: number): T[];   // 纯切片，不是 durable 分页
```

- **「未分组」组是派生视图**，不进 `WorkspaceState`：会话的 `workspace` 字段不匹配任何工作区 `path`（含没有该字段的会话）即归「未分组」。它没有 `id`、没有「＋」、没有「…」菜单（**一个按钮都没有**），恒排最后（`order` 里没有它）；点它的组头 = 取消选中工作区（删 `lastSelectedWorkspaceId`）。
- **两个「工作区」必须分清**：`Workspace` / `WorkspaceState` / `workspaceState` 是壳侧实体与状态；`SessionEntry.workspace` 是宿主返回的会话字段（目录字符串）。归属判定 = 两者的规范化字符串相等；`workspaceForSession` 的第二个参数命名为 `sessionWorkspace`。
- `defaults` 按键合并：`upsertWorkspace` 收到的 `next.defaults` 里只覆盖**出现过的键**（建工作区表单只带 `preset`/`profile`），其余保留；清空某字段用显式 `undefined` 表达不到，故表单不提供「清空」，需要时改值（删键 = 回落全局默认）。
- `planSessionBody` 不产生空字符串键；`workspace` 仅当目标工作区非 `null` 时出现并恒等于其 `path`；目标为 `null`（「未分组」）时**不出现该键**，由宿主落到用户目录下的会话目录。
- `groupSessions` 接收**未过滤**的会话数组，`depth > 0` 的过滤在它内部完成（唯一落点）。
- `classifyCreateError` 解析既有 `"CODE: detail"` 形态（`stores/app.ts` 的 `messageOf`），未知码归 `UNKNOWN`；store 只转发，不写业务规则。
- `id` 由 store 用 `crypto.randomUUID()` 生成、`createdAt` 用 `new Date().toISOString()`；`core` 不取时钟/随机数。

## 3. 持久化（`runtime/prefs.ts`）

- `loadWorkspaces()` / `saveWorkspaces(state)`，键 `shell:workspaces:1`；逐字段校验（`version !== 1`、`path` 非绝对路径、`preset` 越界 → 丢弃该条），整体非法 → 空集合；写失败静默。
- 读取时修复 `order`：丢弃不存在的 id、把缺失的工作区追加到尾部；`lastSelectedWorkspaceId` 指向不存在的工作区时丢弃该键（= 未选中，顶栏落「未分组」）。
- 不迁移旧键；`shell:settings:1` 只作为**全局默认**（无工作区覆盖时的基线），不再有「用户级会话认领集合」。

## 4. 状态与意图（`stores/app.ts`）

- 新切片：`workspaceState: WorkspaceState`、`workspacesLoaded: boolean`、`selectedWorkspaceId: string | null`（**内存镜像**，初值 = `workspaceState.lastSelectedWorkspaceId ?? null`；每次变更同时写回 `workspaceState.lastSelectedWorkspaceId` 并落盘，故刷新后选中态保留）、`workspaceErrors: Record<string, string>`（**仅内存，不持久化**；「未分组」用键 `"ungrouped"`）、`focusComposerNonce: number`，以及 `createWorkspace(input)`、`updateWorkspace(id, patch)`（含改默认值）、`removeWorkspace(id)`、`selectWorkspace(id | null)`（`null` = 取消选中，删持久化键）、`createSessionInWorkspace(workspaceId: string | null): Promise<boolean>`。
- `createSessionInWorkspace`：`workspace = workspaceId ? workspaceState.workspaces.find(...) ?? null : null` → `planSessionBody(workspace, settings, health?.capabilities)` → **直连 `runtime` 的 `requestCreateSession`**（`createSession` 已把错误压成字符串，拿不到错误码）；成功走与 `createSession` 相同的收尾（`stopStream`、选会话、`focusComposerNonce++`）；失败用 `classifyCreateError` 得到码与人话，`INVALID_ARGUMENT` 时写 `workspaceErrors[workspaceId ?? "ungrouped"]`，不重试。
- 选中语义：点工作区组头 = `selectWorkspace(id)`；点「未分组」组头 = `selectWorkspace(null)`；顶部「新会话」= `createSessionInWorkspace(selectedWorkspaceId)`；工作区组头「＋」= `selectWorkspace(id)` 再走同一路径（等价于「选中该工作区 + 顶部新会话」）。
- `selectedWorkspaceId` 与 `lastSelectedWorkspaceId` 是**同一个值的两面**（内存镜像 + 持久化字段），不是两套状态：`selectWorkspace` 一次写两处。菜单「设为默认工作区」也写 `lastSelectedWorkspaceId`，因此与点选组头同效；它在菜单里保留是因为它是显式命名的动作。
- 启动时 `loadWorkspaces()` 一次；每次变更 `saveWorkspaces`。

## 5. 渲染

- **`SessionSidebar`**：顶部工具条 `new-session-open`（文案「新会话」）+ `new-session-custom`（「自定义…」）；下方 `groupSessions` 渲染「各工作区（`order`）→「未分组」」。工作区组头：**文件夹图标 + 标题（空则路径末段）**，**不可折叠**（不渲染 chevron、不持有 collapse 状态、不加 `aria-expanded`）；保留 `data-workspace` 属性（工作区 `path` / 「未分组」为空串）与既有 `session-group`、`session-item-*` 锚点；带 `data-selected="true|false"`；「未分组」组另带 `data-ungrouped="true"`。
- 组头右侧 **hover 才出现**「＋」（`new-session-in-<id>`）与「…」菜单：改名、改默认值、设为默认工作区、移除（文案「只解除归属，不删目录与会话」）。两个按钮都走既有 `IconButton`（组件的 `label` 同时落 `aria-label` 与 `title`），不新造 popover 组件。回落角标（`fallbackReason` 非空时）与不可用原因（`workspaceErrors`）都挂组头，`title` 给全文。
- **「未分组」组没有按钮**：不渲染「＋」、不渲染「…」菜单、不渲染任何图标按钮；点组头 = 取消选中工作区。它的组内会话只能经「自定义…」面板显式创建（请求体不带 `workspace`）。
- 每组 `sliceGroup(items, limit)` + 「显示更多（共 N 条）」，`limit` 是组件 state（起 5，每次 +5，不持久化）；这是**列表切片**，与主规格禁止的「durable 投影分页」无关（后者是对事件流的历史截断）。
- **顶部按钮**：「新会话」= 零表单新建到「最后一次选中的工作区；未选中则「未分组」」，不打开任何表单；「自定义…」才打开 `NewSessionPanel`（`new-session-panel`）。两处文案必须区分「用工作区默认值新建」与「逐字段自定义」。
- **`NewSessionPanel`**：既有 `new-session-panel` / `new-session-submit` 锚点保留；目标工作区初值 = `selectedWorkspaceId`（无则「未分组」），字段按 `planSessionBody(target, settings, capabilities)` 同源预填；顶部显示「将使用：<工作区标题 / 未分组> · <预设> · <模型或宿主默认>」，`fallbackReason` 与 `workspaceErrors` 在此显示。没有任何工作区时面板内联「先建工作区」区块（绝对路径 + 标题 + 预设），未填路径不能提交。
- **`NewWorkspacePanel`（新组件，面板内联与侧栏入口共用）**：`path`（已知工作区下拉去重 + 手输，校验绝对路径）、`title`、`preset`、可选 `profile`；重复路径提示「已存在，将复用该工作区」。
- **焦点**：`createSessionInWorkspace`/`createSession` 成功后 `focusComposerNonce++`，`Composer` 用 `useEffect` 在 nonce 变化时 `focus()`；组件不自行判断「是否刚建会话」。
- 文案全部中文；「未分组」「显示更多」「移除工作区（不删目录与会话）」「新会话」「自定义…」。

## 6. 规格 delta 摘要

- **MODIFIED**「会话列表、新建与关闭」：按工作区分组 + 「未分组」恒末且无任何按钮、每组 5 条 + 显示更多、`depth>0` 过滤落点、顶部「新会话」零表单落「最后一次选中的工作区 / 未分组」、组头「＋」零表单、组头不可折叠、图标按钮必带 `aria-label` 与 `title`、「自定义…」打开全字段面板（零工作区时内联建工作区）、回落角标、工作区移除只解绑。
- **ADDED**「工作区与工作区默认值」：实体形状、绝对路径与规范化、按键合并、两级配置（工作区 `defaults` → 全局默认 `Settings` → 宿主默认，删键回落）、「未分组」是派生视图且不带 `workspace`、选中态持久化、默认值只作用于未来会话、坏存储降级、零日志/零事件。
- **ADDED**「工作区内新建会话」：请求体 = 工作区默认值 + `workspace=workspace.path`（未分组不传 `workspace`）、焦点落 composer、`INVALID_ARGUMENT` 的呈现与不重试。
- 其余 **38** 条 requirement 不动。

## 7. 测试策略（seam 映射）

| 层 | 文件 | 断言 |
|---|---|---|
| core（node） | `tests/core/workspaces.test.ts` | `normalizePath` 绝对/相对/尾斜杠/根；`upsertWorkspace` 同路径保留 id/createdAt 且按键合并（`max_steps` 不被清空）；`removeWorkspace` 清 `lastSelectedWorkspaceId`；`order` 修复；`planSessionBody`（工作区 → 全局默认 `Settings` → 宿主默认逐键取第一个有值者、`workspace=null` 不出现 `workspace` 键、工作区出现 `workspace=path`、双轴展开、空字段不出现、`full` 未双开回落带原因）；`classifyCreateError` 解析 `INVALID_ARGUMENT: …` 与未知码；`groupSessions` 过滤 `depth>0`、工作区按 `order`、「未分组」恒最后且 `key="ungrouped"`、组内倒序；`sliceGroup` 纯切片 |
| runtime（jsdom） | `tests/runtime/prefs.test.ts` | 坏 JSON / 错版本 / 相对路径 / 越界 preset 的丢弃；`order` 修复往返；`lastSelectedWorkspaceId` 指向不存在工作区时丢弃；`setItem` 抛错不抛 |
| stores（jsdom） | `tests/stores/workspaces.test.ts` | `createSessionInWorkspace(id)` 与 `(null)` 的 `fetch` body 分别深等于 `planSessionBody(workspace, …)` / `planSessionBody(null, …)`（后者无 `workspace` 键）；`400 INVALID_ARGUMENT` → `workspaceErrors[id \| "ungrouped"]` 非空且只发一次；`updateWorkspace` 不触发 fetch；`selectWorkspace` 写 `lastSelectedWorkspaceId` 并落盘、`selectWorkspace(null)` 删键；`vi.resetModules()` 后重新装载与持久化一致且 `selectedWorkspaceId` 回到 `lastSelectedWorkspaceId` |
| 组件（jsdom） | `SessionSidebar.test.tsx` | 两工作区 + 「未分组」顺序；组头「＋」仅在 hover 出现且仅在工作区组；「未分组」组头没有任何按钮（无「＋」、无菜单）；组头无 chevron、点击（双击）不改变展开态（没有 collapse 状态）；图标按钮 `aria-label` 与 `title` 均非空；顶部「新会话」在未选中时 body 无 `workspace`、在选中工作区时 body 含 `workspace=path`（含刷新后的选中态）；显示更多 5→7→重挂载回 5；移除后会话回「未分组」且未调用 `deleteSession`；回落角标与 `title`；`data-workspace` / `data-selected` / `data-ungrouped` 取值 |
| 组件（jsdom） | `NewSessionPanel.test.tsx`（**新增**） | 高级默认折叠、按 `planSessionBody` 预填、提交 body 含工作区字段、覆盖值不写回、零工作区内联「先建工作区」区块、`unavailableReason` 时禁用提交 |
| 组件（jsdom） | `Settings.test.tsx`（迁移） | 预填断言改为「无工作区时回落全局默认 settings」 |
| E2E | `e2e/v4-workspaces.spec.ts` | 建工作区 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 顶部「新会话」在未选中工作区时建「未分组」（body 无 `workspace`）→ 刷新后工作区/顺序/选中态不变 → 移除工作区后会话回「未分组」且网络无 `DELETE` |
| E2E（迁移） | `e2e/sessions.spec.ts`、`e2e/s3-view.spec.ts` | `new-session-open` 改为零表单新建（断言不再出现面板），需要面板的用例改点 `new-session-custom`；`session-group[data-workspace]` 语义改为工作区路径（「未分组」为空串），断言相应更新 |

## 8. 风险与取舍

- **localStorage 即真相（单浏览器）**：换设备/清缓存丢工作区与默认值，会话本身不丢（回到「未分组」）。PRD OQ20 已裁；宿主侧持久化记 B 账。
- **「未分组」不传 `workspace`**：每次会话落到用户目录下各自的会话目录（不是同一个共享目录），因此刷新后这些会话只能靠「会话的 `workspace` 字段不匹配任何工作区」归组；一旦某工作区把 `path` 建成了那个目录，它们会归到该工作区。可接受，代价写进 UAT。
- **绝对路径但非 `realpath`**：相对路径被拒绝（避免按宿主进程 cwd 解析），符号链接/大小写不同仍可能生成两个工作区或落进「未分组」。缓解：已知工作区下拉优先 + 重复路径提示；不自动合并。
- **选中态持久化**：`lastSelectedWorkspaceId` 与工作区清单同键同份，刷新后选中态保留（人裁）；代价是「点一下就落盘」——写失败静默，回到未选中，不影响交互。取消选中（点「未分组」组头）会删键。
- **组头不可折叠**：没有 chevron 与 collapse 状态，长列表靠「每组首屏 5 条 + 显示更多」控高（人裁）；代价是不能一键收起某组。
- **「未分组」无按钮**：显式新建只能从顶部「新会话」（落最后一次选中）或「自定义…」进入；代价是想在「未分组」里新建要先取消选中（点它的组头）。
- **组头菜单键盘可达性**：用现有 `:focus-visible`，不新造 popover；E2E 只验 hover 与 click。
- **默认值是值快照**：改 `Settings.profiles` 不回写工作区；面板顶部「将使用」如实显示；工作区删键才回落全局默认。
- **「一次配置、长期复用任意目录」是行为变化**：工作区 `path` 会成为后续所有该工作区新建会话的 `workspace`。围栏不变（越权仍由宿主判定，远程形态宿主强制固定工作区），但需在 S（已写）与 UAT 明示。

## 9. DSH 十项对齐

出处：DSH 上游 `master`（本次调研读到 `bb6cdc3`）：`packages/workspace/workspace/README.md`、`docs/subsystems/workspace.md`、`packages/client/ui-workspace/README.md`、`packages/core/agent-default-model/README.md`、`packages/client/ui-permission-presets/README.md`；Codex `developers.openai.com/codex/config-reference` 与 `/cli/reference`；WorkBuddy `codebuddy.ai/docs/workbuddy/.../Task-Bar`；TRAE `docs.trae.cn/solo_trae-solo-quickstart`。本机无 `re/` 副本，逐句原文以这些 URL 为准。

| 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | `Workspace{id, path(realpath), title, sessionIds[]}` + 全局状态（order / archived / pinned / defaultWorkspaceId）；配置分全局（`~/.codex/config.toml`）与仓库级 | `Workspace{id, path(absolute), title, defaults}` + `{workspaces, order, lastSelectedWorkspaceId?}`；「未分组」是派生视图不进状态；配置分全局默认（`Settings`）与工作区级（`Workspace.defaults`），逐键覆盖 | simplified（无 sessionIds/archived/pinned、无 `realpath`；触发条件：需要归档或 pin 时另立 change） |
| 2 机制 | 工作区由 Host 持久化，Web 只投影 + 命令 | 壳侧 localStorage，无命令面 | simplified（跨端不一致，PRD OQ20；触发条件：第二台设备日常使用） |
| 3 语义 | 未选工作区 composer 禁用；同目录重复创建复用；删除工作区只解绑；全局配置只在没有工作区时生效 | 未选中工作区时顶部「新会话」落「未分组」且不传 `workspace`（学 TRAE）；工作区覆盖全局默认、缺键回落；同路径复用且按键合并；移除只解绑 | aligned |
| 4 不变量 | 工作区列表不进会话日志 | 同：工作区零日志、零事件、不影响 replay（S 已写） | aligned |
| 5 面 | 模型/权限默认值只作用于未来会话 | 同（只在新建时读） | aligned |
| 6 失败与降级 | 持久化失败不阻塞 UI | 坏存储 → 空集合；写失败静默；建会话失败按错误码分类呈现 | aligned |
| 7 组合与扩展 | 工作区可注册 preset / 视图 | 无注册面 | deferred（触发条件：引入插件化 UI 时再议） |
| 8 资源与约束 | 每组首屏 5 条 + Show more；排序模式可切 | 5 条 + Show more（不持久化）；排序固定 `created_at` | simplified（触发条件：宿主在 `GET /sessions` 提供 `last_updated` 再加 Last updated / Manual） |
| 9 信任与授权 | 工作区路径是越权判定基准 | 工作区 `path` 只作为请求体 `workspace`，越权仍由宿主判定；「完全访问」仍受 capabilities 双开；只接受绝对路径 | aligned（不放宽） |
| 10 回放与确定性 | 工作区顺序由 Host 持久化 | `order` 与 `lastSelectedWorkspaceId` 壳侧显式存储、读取时修复；`id`/`createdAt` 由 store 注入，core 无时钟随机 | aligned |
