# shell-v4-groups：proposal

> 基线：`docs/prd-web-shell.md` §4.7（v0.11 立项，v0.12 口径变更：实体改名为「分组」、删「用户级」分组、未归类会话归「默认」、顶栏「新建会话」在未选中分组时落「默认」）。分支从 `change/shell-v3-message-render` 的 HEAD（`70f9e71`）拉出（V3 尚未归档，PRD §4.6/§4.7 在此分支上）；**本 change 的 diff 基线是 `70f9e71`**，评审与归档只看「相对该提交的 diff」，V3 的 35 个文件不计入。V3 归档合入 `main` 后再 rebase 或一并归档。

## Why

- **新建会话的字段始终摊在表单里**：`NewSessionPanel` 已从 `settings.profiles[0]` / `settings.defaults` 预填，但十来个字段仍每次可见、且预填是**全局单份**、与目录无关（[NewSessionPanel.tsx:41-56](shell/src/components/NewSessionPanel.tsx#L41-L56)）；换个目录就要重填模型与权限。主流 harness 里模型、权限、目录**都不是每次要填的东西**：DSH 把工作区当一等实体、模型与权限默认值存 profile / settings 且只作用于新会话；Codex 全在 `config.toml` + `--profile`；WorkBuddy 明说「只有描述任务必填」。这是日常使用摩擦最大的地方，且**不需要动协议**就能解决。
- 侧栏现在按 `workspace` 字符串分组（[SessionSidebar.tsx:15](shell/src/components/SessionSidebar.tsx#L15) `groupByWorkspace`），没有「分组」概念，无法承载「这个目录默认用什么模型/什么权限」，也无法在组上直接新建。mini 不是编码助手，所以这层实体叫**分组**（= 一个工作区目录 + 它自己的默认值）。
- 规格层面：主规格「会话列表、新建与关闭」写死了「按 `workspace` 分组」与「面板把请求体字段原样暴露」，与本 change 的口径冲突，必须先改规格再动实现（流程依据：AGENTS.md「规格 ↔ 实现」两轴，判据钉值不钉形状）。

## What Changes

- **新增壳侧分组实体**（零协议）：`Group{id, path, title, defaults{preset, profile?, provider?, model?, base_url?, api_key_env?, proxy?, fixture?, append_system_prompt?, max_steps?, window?, reserve?}, createdAt}` + 全局 `GroupState{version, groups[], order[], defaultGroupId?}`，持久化键 `shell:groups:1`，读写只在 `runtime/prefs.ts`（`core` 不碰 DOM、`stores` 不碰 `localStorage` 的既有边界不变）；`path` 只接受绝对路径。
- **纯函数（新增 `shell/src/core/groups.ts`，自带类型）**：`normalizePath`、`upsertGroup`（同路径复用 `id`/`createdAt`，`defaults` 按键合并）、`removeGroup`、`setDefaultGroup`、`groupForSession`、`planSessionBody(group|null, settings, capabilities)`（preset → 双轴；空字段不出现；`group` 为 `null` 时不出现 `workspace` 键；返回 `{body, fallbackReason}`）、`classifyCreateError`、`groupSessions`（内部过滤 `depth>0`、默认组恒最后、组内 `created_at` 倒序）、`sliceGroup`。
- **两级配置（全局默认 → 分组覆盖）**：全局默认 = 既有 `Settings`（`profiles[]` + `defaults`，`shell:settings:1`），是任何分组没写字段的基线；分组级 = `Group.defaults` 逐键覆盖。解析顺序固定「分组 `defaults` → 全局默认 `Settings` → 宿主默认」，分组删键回落全局默认而非清空。全局默认**只是配置层**，不占侧栏分组位置（没有「用户级」分组）。
- **「默认」分组是派生视图**：`workspace` 不匹配任何分组 `path` 的会话归「默认」，标题恒为「默认」，恒排最后，**没有自己的「＋」与菜单**。在「默认」里新建（顶栏按钮在未选中分组时的落点）**不传 `workspace`**，宿主落到用户目录下的会话目录；分组内新建传 `workspace = group.path`。
- **侧栏结构（学 TRAE）**：最上方「新建会话」按钮（`new-session-open`）= 零表单新建到「当前选中分组；未选中则「默认」」；旁边「自定义…」（`new-session-custom`）打开既有面板（唯一能覆盖全部请求体字段的入口）。分组组头点击即选中，组头 hover 出「＋」（`group-new-session-<id>`）在该分组零表单新建。
- **侧栏其余**：各分组按 `order` → 「默认」组恒末；每组首屏 5 条 + 「显示更多（+5，不持久化）」；分组可改名、改默认值、设默认、移除（**只解绑，不删目录、不删会话、不发 `DELETE`**）；预设回落与不可用原因挂在分组组头。
- **已知工作区下拉**：建分组时 `path` 可从 `GET /sessions` 里出现过的 `workspace` 去重列表中选，也可手输。
- **能力预判沿用**：「完全访问」预设仍要 `health.capabilities` 双开，未开时禁用并给原因；分组里存了不可用预设 → 新建时该字段回落「标准」并在面板标红说明（MUST NOT 静默发出会被 400 的请求）。

## 明确不做

- 不做宿主侧 `workspace` 域（DSH 的 `workspaces` 表 + 全局顺序 / `archivedSessionIds` / `pinnedSessionIds` / `defaultWorkspaceId`）——协议加法，记 PRD OQ20 与 B 账，另立 change。
- 不做「用户级」分组，也不做「分组再套分组」的多级树：分组是一级平铺列表。
- 不做 composer 内切模型 / 切审批（§3.3 已裁：模型组合是会话级，换模型 = 开新会话）。
- 不做会话归档 / pin / 排序模式切换（OQ10；`last_updated` 排序需宿主字段，`deferred`）。
- 不做会话克隆 / fork、分组级技能或记忆作用域、分组路径 `realpath` 归一、跨设备同步。
- 不改 `GET /sessions` 形状、不新增路由、不新增运行时依赖、不改 `src/`（Python）、不放宽 A–F 不变量。

## DSH 对齐（一手，2026-12-13 调研；结论只用 aligned / simplified / deferred）

- **aligned**：分组/工作区是持久实体且身份用**规范化路径**（DSH `fs.realpath` 作唯一性；mini 只做 `trim` + 去尾斜杠，`realpath` 由宿主校验）；列表 = 分组 + 时间倒序 + 每组首屏 5 条 + Show more（`ui-workspace` README）；「未归类」会话单独成组且无新建入口；模型与权限默认值**只作用于未来会话**（`agent-default-model` / `ui-permission-presets`）；未选中工作区时不把当前目录当落点（mini 以「落默认组、不传 `workspace`」表达，与 TRAE 顶栏「新建会话」一致）。
- **simplified**：持久化位置从宿主域降到 **localStorage**（DSH 是 `workspace` 域 v2 表 + 全局状态由 Host 持久化）；默认值从「profile patch + preset registry」降到**分组级字段快照**；排序只按 `created_at`（DSH 支持 Last updated / Manual）；单级分组而非 Workspace Tree；无 Fork（mini 无协议）。
- **deferred**：宿主侧 workspace 域与 `/workspaces` 路由；`archivedSessionIds` / `pinnedSessionIds`；`defaultWorkspaceId` 的跨设备语义；会话克隆。
- **无对照（主动加法）**：分组级默认 `sandbox`/`approval` 与 `max_steps`/`window`/`reserve` 的持久化——TRAE / WorkBuddy 只见全局默认 + 单任务覆盖，本 change 把它下沉到分组是 mini 自己的取舍，代价见 design §8。
