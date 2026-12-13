# shell-v4-workspaces：proposal

> 基线：`docs/prd-web-shell.md` §4.7（v0.11 立项为「项目」，v0.12 改名「分组」，**v0.13 定名「工作区」**：实体对齐 DSH 的 workspace，未归类会话归「未分组」派生组，选中态跨刷新保留，组头不可折叠）。分支从 `change/shell-v3-message-render` 的 HEAD（`70f9e71`）拉出（V3 尚未归档，PRD §4.6/§4.7 在此分支上）；**本 change 的 diff 基线是 `70f9e71`**，评审与归档只看「相对该提交的 diff」，V3 的 35 个文件不计入。V3 归档合入 `main` 后再 rebase 或一并归档。

## 术语（先消歧）

- **工作区实体**（本文简称「工作区」）：壳侧持久记录 `Workspace{id, path, title, defaults, createdAt}`，代表「一个目录 + 它自己的新建会话默认值」。不进会话日志、不产生 durable 事件。
- **会话的 `workspace` 字段**：宿主 `GET /sessions` 返回的会话字段，值是目录字符串；归属判定只做「规范化后的字符串相等」。文中一律写「会话的 `workspace` 字段」，不使用简称，避免与工作区实体混淆。

## Why

- **新建会话的字段始终摊在表单里**：`NewSessionPanel` 已从 `settings.profiles[0]` / `settings.defaults` 预填，但十来个字段仍每次可见、且预填是**全局单份**、与目录无关（[NewSessionPanel.tsx:41-56](shell/src/components/NewSessionPanel.tsx#L41-L56)）；换个目录就要重填模型与权限。主流 harness 里模型、权限、目录**都不是每次要填的东西**：DSH 把工作区当一等实体、模型与权限默认值存 profile / settings 且只作用于新会话；Codex 全在 `config.toml` + `--profile`；WorkBuddy 明说「只有描述任务必填」。这是日常使用摩擦最大的地方，且**不需要动协议**就能解决。
- 侧栏现在按会话的 `workspace` 字段字符串归组（[SessionSidebar.tsx:15](shell/src/components/SessionSidebar.tsx#L15) `groupByWorkspace`），没有工作区实体概念，无法承载「这个目录默认用什么模型/什么权限」，也无法在组上直接新建。这层实体与 DSH 同名：**工作区**。
- 规格层面：主规格「会话列表、新建与关闭」写死了「按 `workspace` 归组」与「面板把请求体字段原样暴露」，与本 change 的口径冲突，必须先改规格再动实现（流程依据：AGENTS.md「规格 ↔ 实现」两轴，判据钉值不钉形状）。

## What Changes

- **新增壳侧工作区实体**（零协议）：`Workspace{id, path, title, defaults{preset, profile?, provider?, model?, base_url?, api_key_env?, proxy?, fixture?, append_system_prompt?, max_steps?, window?, reserve?}, createdAt}` + 全局 `WorkspaceState{version: 1, workspaces[], order[], lastSelectedWorkspaceId?}`，持久化键 `shell:workspaces:1`，读写只在 `runtime/prefs.ts`（`core` 不碰 DOM、`stores` 不碰 `localStorage` 的既有边界不变）；`path` 只接受绝对路径。
- **纯函数（新增 `shell/src/core/workspaces.ts`，自带类型）**：`normalizePath`、`upsertWorkspace`（同路径复用 `id`/`createdAt`，`defaults` 按键合并）、`removeWorkspace`、`workspaceForSession`、`planSessionBody(workspace|null, settings, capabilities)`（preset → 双轴；空字段不出现；`workspace` 为 `null` 时不出现 `workspace` 键；返回 `{body, fallbackReason}`）、`classifyCreateError`、`groupSessions`（内部过滤 `depth>0`、「未分组」组恒最后、组内 `created_at` 倒序）、`sliceGroup`。函数名 `groupSessions` 保留，但它的返回值是**工作区组**列表。
- **两级配置（工作区 `defaults` → 全局默认 `Settings` → 宿主默认）**：全局默认 = 既有 `Settings`（`profiles[]` + `defaults`，`shell:settings:1`），是任何工作区没写字段的基线；工作区级 = `Workspace.defaults` 逐键覆盖。解析顺序固定「工作区 `defaults` → 全局默认 `Settings` → 宿主默认」，工作区删键回落全局默认而非清空。全局默认**只是配置层**，不占侧栏工作区位置（不存在「用户级」工作区）。
- **「未分组」组是派生视图**：会话的 `workspace` 字段不匹配任何工作区 `path`（含没有该字段的会话）即归「未分组」，标题恒为「未分组」，恒排最后，**没有任何按钮**（没有「＋」、没有「…」菜单）；点它的组头等价于「取消选中工作区」。在「未分组」里新建**不传 `workspace`**，宿主落到用户目录下的会话目录；工作区内新建传 `workspace = workspace.path`。
- **工作区组头**：文件夹图标 + 标题（为空取路径末段）；**不可折叠/展开**（没有 chevron，没有 collapse 状态）；hover 才出现「＋」（`new-session-in-<id>`）与「…」菜单（改名、改默认值、设为默认工作区、移除）；所有图标按钮走既有 `IconButton`（`label` 同时落 `aria-label` 与 `title`），不新造组件。
- **唯一显式新建入口是顶部「新会话」**（`new-session-open`）与旁边「自定义…」（`new-session-custom`）。顶部按钮零表单创建，落点是**最后一次选中的工作区**（选中态跨刷新保留：`lastSelectedWorkspaceId` 写进同一份持久化状态）；**没有任何自建工作区、或从未选中过任何工作区时落「未分组」**（请求体 MUST NOT 带 `workspace`）。工作区组头的「＋」等价于「选中该工作区 + 顶部新会话」，请求体带 `workspace = workspace.path`。
- **侧栏其余**：各工作区按 `order` → 「未分组」恒末；每组首屏 5 条 + 「显示更多（+5，不持久化）」；工作区可改名、改默认值、设为默认工作区、移除（**只解绑，不删目录、不删会话、不发 `DELETE`**）；预设回落与不可用原因挂在工作区组头。
- **已知工作区下拉**：建工作区时 `path` 可从 `GET /sessions` 里出现过的会话 `workspace` 字段去重列表中选，也可手输。
- **能力预判沿用**：「完全访问」预设仍要 `health.capabilities` 双开，未开时禁用并给原因；工作区里存了不可用预设 → 新建时该字段回落「标准」并在组头标红说明（MUST NOT 静默发出会被 400 的请求）。

## 明确不做

- 不做宿主侧 `workspace` 域（DSH 的 `workspaces` 表 + 全局顺序 / `archivedSessionIds` / `pinnedSessionIds` / `defaultWorkspaceId`）——协议加法，记 PRD OQ20 与 B 账，另立 change。
- 不做「用户级」工作区，也不做「工作区再套工作区」的多级树：工作区是一级平铺列表。
- 不做工作区组头的折叠/展开（没有 chevron、没有 collapse 状态，见「What Changes」）。
- 不做 composer 内切模型 / 切审批（§3.3 已裁：模型组合是会话级，换模型 = 开新会话）。
- 不做会话归档 / pin / 排序模式切换（OQ10；`last_updated` 排序需宿主字段，`deferred`）。
- 不做会话克隆 / fork、工作区级技能或记忆作用域、工作区路径 `realpath` 归一、跨设备同步。
- 不改 `GET /sessions` 形状、不新增路由、不新增运行时依赖、不改 `src/`（Python）、不放宽 A–F 不变量。

## DSH 对齐（一手，2026-12-13 调研；结论只用 aligned / simplified / deferred）

- **aligned**：工作区是持久实体且身份用**规范化路径**（DSH `fs.realpath` 作唯一性；mini 只做 `trim` + 去尾斜杠，`realpath` 由宿主校验）；列表 = 工作区 + 时间倒序 + 每组首屏 5 条 + Show more（`ui-workspace` README）；「未归类」会话单独成组且无新建入口（DSH Ungrouped）；模型与权限默认值**只作用于未来会话**（`agent-default-model` / `ui-permission-presets`）；未选中工作区时不把当前目录当落点（mini 以「落未分组、不传 `workspace`」表达，与 TRAE 顶栏「新建会话」一致）。
- **simplified**：持久化位置从宿主域降到 **localStorage**（DSH 是 `workspace` 域 v2 表 + 全局状态由 Host 持久化）；默认值从「profile patch + preset registry」降到**工作区级字段快照**；排序只按 `created_at`（DSH 支持 Last updated / Manual）；单级工作区而非 Workspace Tree；无 Fork（mini 无协议）。
- **deferred**：宿主侧 workspace 域与 `/workspaces` 路由；`archivedSessionIds` / `pinnedSessionIds`；`defaultWorkspaceId` 的跨设备语义；会话克隆。
- **无对照（主动加法）**：工作区级默认 `sandbox`/`approval` 与 `max_steps`/`window`/`reserve` 的持久化——TRAE / WorkBuddy 只见全局默认 + 单任务覆盖，本 change 把它下沉到工作区是 mini 自己的取舍，代价见 design §8。
