# shell-v4-projects：design

## 1. 边界

纯壳改动：`shell/src/{components,core,stores,runtime}`、`shell/tests/**`、`shell/e2e/**`、`scripts/shell-gates.sh`（新增一条「core 禁止 import runtime/stores/components」，不加例外）。零 `src/`（Python）、零协议、零依赖。**diff 基线 = V3 tip `70f9e71`**（V3 未归档；本 change 只允许触及下列文件，评审与归档时以「相对 `70f9e71` 的 diff」为准）。分层：纯函数在 `core/projects.ts`，持久化在 `runtime/prefs.ts`，状态与意图在 `stores/app.ts`，渲染在 `components/`。

## 2. 数据形状（`core/projects.ts`，自带类型，不 import `runtime/types`）

```ts
export type Preset = "standard" | "readonly" | "full";

export interface ProjectDefaults {
  preset: Preset;
  profile?: string;
  provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
  fixture?: string; append_system_prompt?: string;   // mock 会话与追加提示
  max_steps?: number; window?: number; reserve?: number;
}

export interface Project {
  id: string; path: string; title: string;
  defaults: ProjectDefaults;
  createdAt: string;
}

export interface ProjectState {
  version: 1;
  projects: Project[];
  order: string[];
  defaultProjectId?: string;          // 可为 "user"，表示用户级
  userLevelSessionIds: string[];      // 用户级新建出来的会话 id
}

/** preset → 双轴；capabilities 未双开时回落 standard。fallbackReason 非空即需要提示。 */
export interface SessionBodyPlan {
  body: {
    sandbox: "read-only" | "workspace-write" | "danger-full-access";
    approval: "ask" | "auto";
    provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
    fixture?: string; append_system_prompt?: string;
    max_steps?: number; window?: number; reserve?: number;
    workspace: string;
  };
  fallbackReason: string | null;
}

export function normalizePath(raw: string): string | null;   // trim + 去尾斜杠；非 `/` 开头 → null
export function upsertProject(state: ProjectState, next: Project): ProjectState;  // 同 path：保留 id/createdAt，defaults 按键合并
export function removeProject(state: ProjectState, id: string): ProjectState;
export function setDefaultProject(state: ProjectState, id: string | "user"): ProjectState;
export function projectForSession(state: ProjectState, workspace: string): Project | null;
/** 两级解析：项目 defaults → 用户级 Settings（profiles[0] + defaults）→ 宿主默认；project 为 null 即用户级。 */
export function planSessionBody(
  project: Project | null,
  settings: Settings,
  capabilities: Capabilities | null,
): SessionBodyPlan;
export function classifyCreateError(message: string): { code: string; human: string };
export function groupSessions(sessions: SessionEntry[], state: ProjectState): Array<{
  key: string; title: string; path: string | null; items: SessionEntry[]; total: number;
}>;   // 过滤 depth>0；三段：user（用户级）→ 项目（order）→ ungrouped；组内 created_at 倒序
export function sliceGroup<T>(items: T[], limit: number): T[];   // 纯切片，不是 durable 分页
```

- `defaults` 按键合并：`upsertProject` 收到的 `next.defaults` 里只覆盖**出现过的键**（建项目表单只带 `preset`/`profile`），其余保留；清空某字段用显式 `undefined` 表达不到，故表单不提供「清空」，需要时改值。
- `planSessionBody` 不产生空字符串键；`workspace` 恒等于 `project.path`。
- `groupSessions` 接收**未过滤**的会话数组，`depth > 0` 的过滤在它内部完成（唯一落点）。
- `classifyCreateError` 解析既有 `"CODE: detail"` 形态（`stores/app.ts` 的 `messageOf`），未知码归 `UNKNOWN`；store 只转发，不写业务规则。
- `id` 由 store 用 `crypto.randomUUID()` 生成、`createdAt` 用 `new Date().toISOString()`；`core` 不取时钟/随机数。

## 3. 持久化（`runtime/prefs.ts`）

- `loadProjects()` / `saveProjects(state)`，键 `shell:projects:1`；逐字段校验（`version !== 1`、`path` 非绝对路径、`preset` 越界 → 丢弃该条），整体非法 → 空集合；写失败静默。
- 读取时修复 `order`：丢弃不存在的 id、把缺失的项目追加到尾部。
- 不迁移旧键；`shell:settings:1` 只作为「无项目时面板预填」的回退来源。

## 4. 状态与意图（`stores/app.ts`）

- 新切片：`projectState: ProjectState`、`projectsLoaded: boolean`、`projectErrors: Record<string, string>`（**仅内存，不持久化**）、`focusComposerNonce: number`，以及 `createProject(input)`、`updateProject(id, patch)`（含改默认值）、`removeProject(id)`、`setDefaultProject(id | "user")`、`createSessionInProject(id): Promise<boolean>`、`createSessionUserLevel(): Promise<boolean>`。
- `createSessionInProject`：`planSessionBody(project, settings, health?.capabilities)` → **直连 `runtime` 的 `requestCreateSession`**（`createSession` 已把错误压成字符串，拿不到错误码）；成功走与 `createSession` 相同的收尾（`stopStream`、选会话、`focusComposerNonce++`）；失败用 `classifyCreateError` 得到码与人话，`INVALID_ARGUMENT` 时写 `projectErrors[id]`，不重试。
- `createSessionUserLevel`：同一路径但 `project = null`（不传 `workspace`），成功后把返回的 `session_id` 追加进 `userLevelSessionIds` 并落盘。
- 启动时 `loadProjects()` 一次；每次变更 `saveProjects`。

## 5. 渲染

- **`SessionSidebar`**：`groupSessions` 替代 `groupByWorkspace`；三段顺序 = 用户级（常驻，标题「用户级（用户目录）」）→ 项目（`order`）→ 未分组。项目组头 `title` 空则路径末段；保留 `data-workspace` 属性（项目 path / 未分组为空串）与既有 `session-group`、`session-item-*` 锚点；用户级组的 `data-workspace` 为空串且带 `data-user-level="true"`。组头右侧 hover 出「＋」（`project-new-session-<id>` / `user-level-new`）与项目菜单：改名、改默认值、设为默认项目、移除（文案「只解除归属，不删目录与会话」）。回落角标（`fallbackReason` 非空时）与不可用原因（`projectErrors`）都挂组头，`title` 给全文。「未分组」组无「＋」、无菜单。每组 `sliceGroup(items, limit)` + 「显示更多（共 N 条）」，`limit` 是组件 state（起 5，每次 +5，不持久化）；这是**列表切片**，与主规格禁止的「durable 投影分页」无关（后者是对事件流的历史截断）。
- **`NewSessionPanel`**：仍是 `new-session-open` 打开的**唯一入口**，保留既有 `data-testid`；字段默认值按「当前项目默认值 → 无项目时 `Settings`」预填；顶部显示「将使用：<项目/未分组> · <预设> · <模型或宿主默认>」，`fallbackReason` 与 `projectErrors` 在此显示。没有任何项目时内联「先建项目」区块（绝对路径 + 标题 + 预设），未填路径不能提交。
- **`NewProjectPanel`（新组件，面板内联与侧栏入口共用）**：`path`（已知工作区下拉去重 + 手输，校验绝对路径）、`title`、`preset`、可选 `profile`；重复路径提示「已存在，将复用该项目」。
- **焦点**：`createSessionInProject`/`createSession` 成功后 `focusComposerNonce++`，`Composer` 用 `useEffect` 在 nonce 变化时 `focus()`；组件不自行判断「是否刚建会话」。
- 文案全部中文；「未分组」「显示更多」「移除项目（不删目录与会话）」。

## 6. 规格 delta 摘要

- **MODIFIED**「会话列表、新建与关闭」：按项目分组 + 未分组、每组 5 条 + 显示更多、`depth>0` 过滤落点、项目组头「＋」零表单、主按钮仍开面板（面板为全字段覆盖入口，零项目时内联建项目）、回落角标、项目移除只解绑。
- **ADDED**「项目与项目默认值」：实体形状、绝对路径与规范化、按键合并、默认值只作用于未来会话、坏存储降级、零日志/零事件。
- **ADDED**「项目内新建会话」：请求体 = 项目默认值 + `workspace`、焦点落 composer、`INVALID_ARGUMENT` 的呈现与不重试。
- 其余 **38** 条 requirement 不动。

## 7. 测试策略（seam 映射）

| 层 | 文件 | 断言 |
|---|---|---|
| core（node） | `tests/core/projects.test.ts` | `normalizePath` 绝对/相对/尾斜杠/根；`upsertProject` 同路径保留 id/createdAt 且按键合并（`max_steps` 不被清空）；`removeProject` 清默认；`order` 修复；`planSessionBody`（项目 → 用户级 Settings → 宿主默认逐键取第一个有值者、用户级不出现 `workspace` 键、双轴展开、空字段不出现、`full` 未双开回落带原因）；`classifyCreateError` 解析 `INVALID_ARGUMENT: …` 与未知码；`groupSessions` 过滤 `depth>0`、用户级组按 `userLevelSessionIds` 认领、三段顺序、未分组恒最后、组内倒序、order 生效；`sliceGroup` 纯切片 |
| runtime（jsdom） | `tests/runtime/prefs.test.ts` | 坏 JSON / 错版本 / 相对路径 / 越界 preset 的丢弃；`order` 修复往返；`userLevelSessionIds` 非数组时丢弃；`setItem` 抛错不抛 |
| stores（jsdom） | `tests/stores/projects.test.ts` | `createSessionInProject` 的 `fetch` body 深等于 `planSessionBody().body`；`createSessionUserLevel` 的 body 无 `workspace` 键且 id 记入 `userLevelSessionIds`；`400 INVALID_ARGUMENT` → `projectErrors[id]` 非空且只发一次；`updateProject` 不触发 fetch；`vi.resetModules()` 后重新装载与持久化一致 |
| 组件（jsdom） | `SessionSidebar.test.tsx` | 两项目 + 未分组顺序；组头「＋」仅在项目组；显示更多 5→7→重挂载回 5；移除后会话回未分组且未调用 `deleteSession`；回落角标与 `title` |
| 组件（jsdom） | `NewSessionPanel.test.tsx`（**新增**） | 高级默认折叠、预填项目默认值（无项目时预填 settings）、提交 body 含项目字段、覆盖值不写回、零项目内联建项目区块、`unavailableReason` 时禁用提交 |
| 组件（jsdom） | `Settings.test.tsx`（迁移） | 预填断言改为「无项目时回落 settings」 |
| E2E | `e2e/v4-projects.spec.ts` | 建项目 → 组头「＋」零输入建会话（拦截 `POST /api/sessions` 断言 body）→ composer 获得焦点 → 刷新后分组/顺序/默认项目不变 → 移除项目后会话回「未分组」且网络无 `DELETE` |
| E2E（迁移） | `e2e/sessions.spec.ts`、`e2e/s3-view.spec.ts` | 主按钮仍打开面板（锚点不变）；`session-group[data-workspace]` 语义改为项目路径（未分组为空串），断言相应更新 |

## 8. 风险与取舍

- **localStorage 即真相（单浏览器）**：换设备/清缓存丢项目与默认值，会话本身不丢（回到「未分组」）。PRD OQ20 已裁；宿主侧持久化记 B 账。
- **绝对路径但非 `realpath`**：相对路径被拒绝（避免按宿主进程 cwd 解析），符号链接/大小写不同仍可能生成两个项目或落进「未分组」。缓解：已知工作区下拉优先 + 重复路径提示；不自动合并。
- **组头菜单键盘可达性**：用现有 `:focus-visible` 与 `aria-expanded`，不新造 popover；E2E 只验 hover 与 click。
- **默认值是值快照**：改 `Settings.profiles` 不回写项目；面板顶部「将使用」如实显示。
- **「一次配置、长期复用任意目录」是行为变化**：项目 path 会成为后续所有该组新建会话的 `workspace`。围栏不变（越权仍由宿主判定，远程形态宿主强制固定工作区），但需在 S（已写）与 UAT 明示。

## 9. DSH 十项对齐

出处：DSH 上游 `master`（本次调研读到 `bb6cdc3`）：`packages/workspace/workspace/README.md`、`docs/subsystems/workspace.md`、`packages/client/ui-workspace/README.md`、`packages/core/agent-default-model/README.md`、`packages/client/ui-permission-presets/README.md`；Codex `developers.openai.com/codex/config-reference` 与 `/cli/reference`；WorkBuddy `codebuddy.ai/docs/workbuddy/.../Task-Bar`；TRAE `docs.trae.cn/solo_trae-solo-quickstart`。本机无 `re/` 副本，逐句原文以这些 URL 为准。

| 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | `Workspace{id, path(realpath), title, sessionIds[]}` + 全局状态（order / archived / pinned / defaultWorkspaceId）；配置分用户级（`~/.codex/config.toml`）与项目级 | `Project{id, path(absolute), title, defaults}` + `{projects, order, defaultProjectId?, userLevelSessionIds[]}`；配置分用户级（`Settings`）与项目级（`Project.defaults`），逐键覆盖 | simplified（无 sessionIds/archived/pinned、无 `realpath`；触发条件：需要归档或 pin 时另立 change） |
| 2 机制 | 工作区由 Host 持久化，Web 只投影 + 命令 | 壳侧 localStorage，无命令面 | simplified（跨端不一致，PRD OQ20；触发条件：第二台设备日常使用） |
| 3 语义 | 未选工作区 composer 禁用；同目录重复创建复用；删除工作区只解绑；用户级配置只在没有项目时生效 | 用户级是内置分组（不传 `workspace`，宿主落到用户目录）；项目覆盖用户级、缺键回落；同路径复用且按键合并；移除只解绑 | aligned |
| 4 不变量 | 工作区列表不进会话日志 | 同：项目零日志、零事件、不影响 replay（S 已写） | aligned |
| 5 面 | 模型/权限默认值只作用于未来会话 | 同（只在新建时读） | aligned |
| 6 失败与降级 | 持久化失败不阻塞 UI | 坏存储 → 空集合；写失败静默；建会话失败按错误码分类呈现 | aligned |
| 7 组合与扩展 | 工作区可注册 preset / 视图 | 无注册面 | deferred（触发条件：引入插件化 UI 时再议） |
| 8 资源与约束 | 每组首屏 5 条 + Show more；排序模式可切 | 5 条 + Show more（不持久化）；排序固定 `created_at` | simplified（触发条件：宿主在 `GET /sessions` 提供 `last_updated` 再加 Last updated / Manual） |
| 9 信任与授权 | 工作区路径是越权判定基准 | 项目 path 只作为请求体 `workspace`，越权仍由宿主判定；「完全访问」仍受 capabilities 双开；只接受绝对路径 | aligned（不放宽） |
| 10 回放与确定性 | 工作区顺序由 Host 持久化 | `order` 壳侧显式存储、读取时修复；`id`/`createdAt` 由 store 注入，core 无时钟随机 | aligned |
