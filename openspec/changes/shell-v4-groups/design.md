# shell-v4-groups：design

## 1. 边界

纯壳改动：`shell/src/{components,core,stores,runtime}`、`shell/tests/**`、`shell/e2e/**`、`scripts/shell-gates.sh`（新增一条「core 禁止 import runtime/stores/components」，不加例外）。零 `src/`（Python）、零协议、零依赖。**diff 基线 = V3 tip `70f9e71`**（V3 未归档；本 change 只允许触及下列文件，评审与归档时以「相对 `70f9e71` 的 diff」为准）。分层：纯函数在 `core/groups.ts`，持久化在 `runtime/prefs.ts`，状态与意图在 `stores/app.ts`，渲染在 `components/`。

## 2. 数据形状（`core/groups.ts`，自带类型，不 import `runtime/types`）

```ts
export type Preset = "standard" | "readonly" | "full";

export interface GroupDefaults {
  preset: Preset;
  profile?: string;
  provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
  fixture?: string; append_system_prompt?: string;   // mock 会话与追加提示
  max_steps?: number; window?: number; reserve?: number;
}

export interface Group {
  id: string; path: string; title: string;
  defaults: GroupDefaults;
  createdAt: string;
}

export interface GroupState {
  version: 1;
  groups: Group[];
  order: string[];
  defaultGroupId?: string;            // 启动时的初始选中分组；不设 = 不选中（顶栏落「默认」）
}

/** preset → 双轴；capabilities 未双开时回落 standard。fallbackReason 非空即需要提示。 */
export interface SessionBodyPlan {
  body: {
    sandbox: "read-only" | "workspace-write" | "danger-full-access";
    approval: "ask" | "auto";
    provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
    fixture?: string; append_system_prompt?: string;
    max_steps?: number; window?: number; reserve?: number;
    workspace?: string;               // 只有在 group 非 null 时出现，且恒等于 group.path
  };
  fallbackReason: string | null;
}

export function normalizePath(raw: string): string | null;   // trim + 去尾斜杠；非 `/` 开头 → null
export function upsertGroup(state: GroupState, next: Group): GroupState;  // 同 path：保留 id/createdAt，defaults 按键合并
export function removeGroup(state: GroupState, id: string): GroupState;   // 顺带清掉指向它的 defaultGroupId
export function setDefaultGroup(state: GroupState, id: string): GroupState;
export function groupForSession(state: GroupState, workspace: string): Group | null;
/** 两级解析：分组 defaults → 全局默认 Settings（profiles[0] + defaults）→ 宿主默认；group 为 null = 「默认」组。 */
export function planSessionBody(
  group: Group | null,
  settings: Settings,
  capabilities: Capabilities | null,
): SessionBodyPlan;
export function classifyCreateError(message: string): { code: string; human: string };
export function groupSessions(sessions: SessionEntry[], state: GroupState): Array<{
  key: string;               // 分组 id；「默认」组恒为 "default"
  title: string;             // 分组标题；「默认」组恒为 "默认"
  path: string | null;       // 分组 path；「默认」组为 null
  items: SessionEntry[];
  total: number;
}>;   // 过滤 depth>0；分组按 order → 末尾「默认」组；组内 created_at 倒序
export function sliceGroup<T>(items: T[], limit: number): T[];   // 纯切片，不是 durable 分页
```

- **「默认」组是派生视图**，不进 `GroupState`：`workspace` 不匹配任何分组 `path`（含无 `workspace` 字段的会话）即归「默认」。它没有 `id`、没有菜单，但有新建会话的「＋」（`default-new-session`，**常显**、不靠 hover），恒排最后（`order` 里没有它）。
- `defaults` 按键合并：`upsertGroup` 收到的 `next.defaults` 里只覆盖**出现过的键**（建分组表单只带 `preset`/`profile`），其余保留；清空某字段用显式 `undefined` 表达不到，故表单不提供「清空」，需要时改值（删键 = 回落全局默认）。
- `planSessionBody` 不产生空字符串键；`workspace` 仅当 `group !== null` 时出现并恒等于 `group.path`；`group === null`（「默认」组）时**不出现该键**，由宿主落到用户目录下的会话目录。
- `groupSessions` 接收**未过滤**的会话数组，`depth > 0` 的过滤在它内部完成（唯一落点）。
- `classifyCreateError` 解析既有 `"CODE: detail"` 形态（`stores/app.ts` 的 `messageOf`），未知码归 `UNKNOWN`；store 只转发，不写业务规则。
- `id` 由 store 用 `crypto.randomUUID()` 生成、`createdAt` 用 `new Date().toISOString()`；`core` 不取时钟/随机数。

## 3. 持久化（`runtime/prefs.ts`）

- `loadGroups()` / `saveGroups(state)`，键 `shell:groups:1`；逐字段校验（`version !== 1`、`path` 非绝对路径、`preset` 越界 → 丢弃该条），整体非法 → 空集合；写失败静默。
- 读取时修复 `order`：丢弃不存在的 id、把缺失的分组追加到尾部；`defaultGroupId` 指向不存在的分组时丢弃该键。
- 不迁移旧键；`shell:settings:1` 只作为**全局默认**（无分组覆盖时的基线），不再有「用户级会话认领集合」。

## 4. 状态与意图（`stores/app.ts`）

- 新切片：`groupState: GroupState`、`groupsLoaded: boolean`、`selectedGroupId: string | null`（**仅内存，不持久化**，初值 = `groupState.defaultGroupId ?? null`）、`groupErrors: Record<string, string>`（**仅内存，不持久化**；「默认」组用键 `"default"`）、`focusComposerNonce: number`，以及 `createGroup(input)`、`updateGroup(id, patch)`（含改默认值）、`removeGroup(id)`、`setDefaultGroup(id)`、`selectGroup(id | null)`、`createSessionInGroup(groupId: string | null): Promise<boolean>`。
- `createSessionInGroup`：`group = groupId ? groupState.groups.find(...) ?? null : null` → `planSessionBody(group, settings, health?.capabilities)` → **直连 `runtime` 的 `requestCreateSession`**（`createSession` 已把错误压成字符串，拿不到错误码）；成功走与 `createSession` 相同的收尾（`stopStream`、选会话、`focusComposerNonce++`）；失败用 `classifyCreateError` 得到码与人话，`INVALID_ARGUMENT` 时写 `groupErrors[groupId ?? "default"]`，不重试。
- 选中语义：点分组组头 = `selectedGroupId = id`；点「默认」组头 = `selectedGroupId = null`；顶栏「新建会话」= `createSessionInGroup(selectedGroupId)`。`defaultGroupId` 只影响**启动时的初始选中**，MUST NOT 覆盖用户当次点击。
- 启动时 `loadGroups()` 一次；每次变更 `saveGroups`。

## 5. 渲染

- **`SessionSidebar`**：顶部工具条 `new-session-open`（文案「新建会话」）+ `new-session-custom`（「自定义…」）；下方 `groupSessions` 渲染「各分组（`order`）→「默认」」。分组组头：`title` 空则路径末段；保留 `data-workspace` 属性（分组 path / 「默认」组为空串）与既有 `session-group`、`session-item-*` 锚点；带 `data-selected="true|false"`；「默认」组另带 `data-default-group="true"`。组头右侧 hover 出「＋」（`group-new-session-<id>`）与分组菜单：改名、改默认值、设为默认分组、移除（文案「只解除归属，不删目录与会话」）。回落角标（`fallbackReason` 非空时）与不可用原因（`groupErrors`）都挂组头，`title` 给全文。「默认」组无菜单，但「＋」常显（`default-new-session`），且请求体不带 `workspace`。每组 `sliceGroup(items, limit)` + 「显示更多（共 N 条）」，`limit` 是组件 state（起 5，每次 +5，不持久化）；这是**列表切片**，与主规格禁止的「durable 投影分页」无关（后者是对事件流的历史截断）。
- **顶栏按钮**：「新建会话」= 零表单新建到「选中分组；未选中则「默认」」，不打开任何表单；「自定义…」才打开 `NewSessionPanel`（`new-session-panel`）。两处文案必须区分「用分组默认值新建」与「逐字段自定义」。
- **`NewSessionPanel`**：既有 `new-session-panel` / `new-session-submit` 锚点保留；目标分组初值 = `selectedGroupId`（无则「默认」），字段按 `planSessionBody(target, settings, capabilities)` 同源预填；顶部显示「将使用：<分组标题 / 默认> · <预设> · <模型或宿主默认>」，`fallbackReason` 与 `groupErrors` 在此显示。没有任何分组时面板内联「先建分组」区块（绝对路径 + 标题 + 预设），未填路径不能提交。
- **`NewGroupPanel`（新组件，面板内联与侧栏入口共用）**：`path`（已知工作区下拉去重 + 手输，校验绝对路径）、`title`、`preset`、可选 `profile`；重复路径提示「已存在，将复用该分组」。
- **焦点**：`createSessionInGroup`/`createSession` 成功后 `focusComposerNonce++`，`Composer` 用 `useEffect` 在 nonce 变化时 `focus()`；组件不自行判断「是否刚建会话」。
- 文案全部中文；「默认」「显示更多」「移除分组（不删目录与会话）」「新建会话」「自定义…」。

## 6. 规格 delta 摘要

- **MODIFIED**「会话列表、新建与关闭」：按分组分组 + 「默认」组恒末、每组 5 条 + 显示更多、`depth>0` 过滤落点、顶栏「新建会话」零表单落「选中分组 / 默认」、组头「＋」零表单、「自定义…」打开全字段面板（零分组时内联建分组）、回落角标、分组移除只解绑。
- **ADDED**「分组与分组默认值」：实体形状、绝对路径与规范化、按键合并、两级配置（全局默认 `Settings` → 分组覆盖，删键回落）、「默认」组是派生视图且不带 `workspace`、默认值只作用于未来会话、坏存储降级、零日志/零事件。
- **ADDED**「分组内新建会话」：请求体 = 分组默认值 + `workspace=group.path`（「默认」组不传 `workspace`）、焦点落 composer、`INVALID_ARGUMENT` 的呈现与不重试。
- 其余 **38** 条 requirement 不动。

## 7. 测试策略（seam 映射）

| 层 | 文件 | 断言 |
|---|---|---|
| core（node） | `tests/core/groups.test.ts` | `normalizePath` 绝对/相对/尾斜杠/根；`upsertGroup` 同路径保留 id/createdAt 且按键合并（`max_steps` 不被清空）；`removeGroup` 清默认；`order` 修复；`planSessionBody`（分组 → 全局默认 `Settings` → 宿主默认逐键取第一个有值者、`group=null` 不出现 `workspace` 键、分组出现 `workspace=path`、双轴展开、空字段不出现、`full` 未双开回落带原因）；`classifyCreateError` 解析 `INVALID_ARGUMENT: …` 与未知码；`groupSessions` 过滤 `depth>0`、分组按 `order`、「默认」组恒最后且 `key="default"`、组内倒序；`sliceGroup` 纯切片 |
| runtime（jsdom） | `tests/runtime/prefs.test.ts` | 坏 JSON / 错版本 / 相对路径 / 越界 preset 的丢弃；`order` 修复往返；`defaultGroupId` 指向不存在分组时丢弃；`setItem` 抛错不抛 |
| stores（jsdom） | `tests/stores/groups.test.ts` | `createSessionInGroup(id)` 与 `createSessionInGroup(null)` 的 `fetch` body 分别深等于 `planSessionBody(group, …)` / `planSessionBody(null, …)`（后者无 `workspace` 键）；`400 INVALID_ARGUMENT` → `groupErrors[id \| "default"]` 非空且只发一次；`updateGroup` 不触发 fetch；`selectGroup` 不改持久化；`vi.resetModules()` 后重新装载与持久化一致且 `selectedGroupId` 回到 `defaultGroupId` |
| 组件（jsdom） | `SessionSidebar.test.tsx` | 两分组 + 「默认」顺序；组头「＋」仅在分组组；「默认」组「＋」常显且无菜单；顶栏「新建会话」在无选中时 body 无 `workspace`、选中分组时 body 含 `workspace=path`；显示更多 5→7→重挂载回 5；移除后会话回「默认」且未调用 `deleteSession`；回落角标与 `title`；`data-workspace` 与 `data-selected` 取值 |
| 组件（jsdom） | `NewSessionPanel.test.tsx`（**新增**） | 高级默认折叠、按 `planSessionBody` 预填、提交 body 含分组字段、覆盖值不写回、零分组内联「先建分组」区块、`unavailableReason` 时禁用提交 |
| 组件（jsdom） | `Settings.test.tsx`（迁移） | 预填断言改为「无分组时回落全局默认 settings」 |
| E2E | `e2e/v4-groups.spec.ts` | 建分组 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 刷新后分组/顺序/默认分组不变 → 移除分组后会话回「默认」且网络无 `DELETE` |
| E2E（迁移） | `e2e/sessions.spec.ts`、`e2e/s3-view.spec.ts` | `new-session-open` 改为零表单新建（断言不再出现面板），需要面板的用例改点 `new-session-custom`；`session-group[data-workspace]` 语义改为分组路径（「默认」组为空串），断言相应更新 |

## 8. 风险与取舍

- **localStorage 即真相（单浏览器）**：换设备/清缓存丢分组与默认值，会话本身不丢（回到「默认」）。PRD OQ20 已裁；宿主侧持久化记 B 账。
- **「默认」组不传 `workspace`**：每次会话落到用户目录下各自的会话目录（不是同一个共享目录），因此刷新后这些会话只能靠「`workspace` 不匹配任何分组」归组；一旦某分组把 `path` 建成了那个目录，它们会归到该分组。可接受，代价写进 UAT。
- **绝对路径但非 `realpath`**：相对路径被拒绝（避免按宿主进程 cwd 解析），符号链接/大小写不同仍可能生成两个分组或落进「默认」。缓解：已知工作区下拉优先 + 重复路径提示；不自动合并。
- **选中即内存态**：刷新后选中回到 `defaultGroupId`（未设则不选中 → 顶栏落「默认」），不新增持久化键。
- **组头菜单键盘可达性**：用现有 `:focus-visible` 与 `aria-expanded`，不新造 popover；E2E 只验 hover 与 click。
- **默认值是值快照**：改 `Settings.profiles` 不回写分组；面板顶部「将使用」如实显示；分组删键才回落全局默认。
- **「一次配置、长期复用任意目录」是行为变化**：分组 `path` 会成为后续所有该组新建会话的 `workspace`。围栏不变（越权仍由宿主判定，远程形态宿主强制固定工作区），但需在 S（已写）与 UAT 明示。

## 9. DSH 十项对齐

出处：DSH 上游 `master`（本次调研读到 `bb6cdc3`）：`packages/workspace/workspace/README.md`、`docs/subsystems/workspace.md`、`packages/client/ui-workspace/README.md`、`packages/core/agent-default-model/README.md`、`packages/client/ui-permission-presets/README.md`；Codex `developers.openai.com/codex/config-reference` 与 `/cli/reference`；WorkBuddy `codebuddy.ai/docs/workbuddy/.../Task-Bar`；TRAE `docs.trae.cn/solo_trae-solo-quickstart`。本机无 `re/` 副本，逐句原文以这些 URL 为准。

| 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | `Workspace{id, path(realpath), title, sessionIds[]}` + 全局状态（order / archived / pinned / defaultWorkspaceId）；配置分全局（`~/.codex/config.toml`）与仓库级 | `Group{id, path(absolute), title, defaults}` + `{groups, order, defaultGroupId?}`；「默认」组是派生视图不进状态；配置分全局默认（`Settings`）与分组级（`Group.defaults`），逐键覆盖 | simplified（无 sessionIds/archived/pinned、无 `realpath`；触发条件：需要归档或 pin 时另立 change） |
| 2 机制 | 工作区由 Host 持久化，Web 只投影 + 命令 | 壳侧 localStorage，无命令面 | simplified（跨端不一致，PRD OQ20；触发条件：第二台设备日常使用） |
| 3 语义 | 未选工作区 composer 禁用；同目录重复创建复用；删除工作区只解绑；全局配置只在没有工作区时生效 | 无选中分组时顶栏「新建会话」落「默认」且不传 `workspace`（学 TRAE）；分组覆盖全局默认、缺键回落；同路径复用且按键合并；移除只解绑 | aligned |
| 4 不变量 | 工作区列表不进会话日志 | 同：分组零日志、零事件、不影响 replay（S 已写） | aligned |
| 5 面 | 模型/权限默认值只作用于未来会话 | 同（只在新建时读） | aligned |
| 6 失败与降级 | 持久化失败不阻塞 UI | 坏存储 → 空集合；写失败静默；建会话失败按错误码分类呈现 | aligned |
| 7 组合与扩展 | 工作区可注册 preset / 视图 | 无注册面 | deferred（触发条件：引入插件化 UI 时再议） |
| 8 资源与约束 | 每组首屏 5 条 + Show more；排序模式可切 | 5 条 + Show more（不持久化）；排序固定 `created_at` | simplified（触发条件：宿主在 `GET /sessions` 提供 `last_updated` 再加 Last updated / Manual） |
| 9 信任与授权 | 工作区路径是越权判定基准 | 分组 `path` 只作为请求体 `workspace`，越权仍由宿主判定；「完全访问」仍受 capabilities 双开；只接受绝对路径 | aligned（不放宽） |
| 10 回放与确定性 | 工作区顺序由 Host 持久化 | `order` 壳侧显式存储、读取时修复；`id`/`createdAt` 由 store 注入，core 无时钟随机 | aligned |
