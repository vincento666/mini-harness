# 启动弹窗 / 新建会话 / 设置：DSH 对齐契约（只读设计）

> 状态：**设计稿，只读**。2026-12-16 读当前 `main`（`dd45448`）的壳、host 与规格后写成；**未改代码、未 push、未创建分支**。
> 用途：作为下一个 OpenSpec change 的 proposal 输入；§12 的六个决策项需人裁或团队助理汇总后再落 proposal。

---

## 0. 结论先行

1. **需求 1 与 4 在现有实现上已基本成立，但缺「显式契约」**：壳的启动弹窗只问访问令牌（`minihns.web.token`），全仓没有任何 session id 输入框；宿主 `POST /sessions` 的白名单里也没有 `session_id`，给了就是 400。session id 由宿主 `uuid.uuid4().hex` 生成。要做的是把「不填、不接受」写成规格与判据，并改掉容易误解的文案，而不是新增输入。
2. **真正要改的是两件事**：① 启动弹窗补一段**模型服务引导**（base_url / model / 密钥环境变量名 / 预设，高级折叠，不填用默认），提交后成为默认 provider；② **新建会话收敛为唯一入口**——删掉「自定义新建会话」这个多字段面板，模型与目录改由「设置 + 工作区默认值」承担。
3. **密钥值不进壳**：启动弹窗问的是 **`api_key_env`（环境变量名）**，不是密钥值。这既守住现有「密钥只走环境变量」不变量，也与 DSH 的「凭据解析与配置分离、禁止把密钥写进配置 Entry」一致（§3）。
4. **建议的 host 契约变更只有一条否定条款**：`POST /sessions` 明确拒绝 `session_id`（400 `INVALID_ARGUMENT`），并补 seam ⑥ 判据。**「session id 可选传入」建议不做**（§7.4 给出形状与代价）。可选的加法（第二批）是让 `/health` 暴露「宿主环境里哪些 provider 密钥已配置」，避免用户提交后到首次新建才报错。
5. **冲突集中在两处**：与「当前 token 任务」共享 `stores/app.ts::bootstrap` 与 `App.tsx` 相位开关，建议 token 先合、provider 闸门后拼；与 PRD「A 账」无冲突（5 条已全部归档）。若「A 批」指新的启动/设置批，本稿即其 proposal 输入，但按团队项目注册表 **UI 闸门未通过前体验类功能不立项**——建议先冻结本契约，只把 §7.2 的宿主否定条款当底层能力单独立项。

---

## 1. 现状核对（读代码得到的事实）

| 需求点 | 现状（文件与行） | 结论 |
|---|---|---|
| 启动弹窗 | 仅 `phase === "no-token"` 时渲染 `TokenModal`，只有「访问令牌」一个输入，存 `localStorage["minihns.web.token"]`；[App.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/App.tsx#L60-L60)、[TokenModal.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/TokenModal.tsx#L1-L47)、[http.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/runtime/http.ts#L3-L3) | **没有 session id 输入**；令牌不是会话标识 |
| session id 来源 | `POST /sessions` 请求体白名单 `_SESSION_FIELDS` 不含 `session_id`，多余键 400「不认识的设置」；[cli/host.py](file:///workspace/mini-harness-zewjuv6s/src/mini_harness/cli/host.py#L220-L238)、[cli/host.py](file:///workspace/mini-harness-zewjuv6s/src/mini_harness/cli/host.py#L1047-L1063)；装配期 `session_id = request.resume or uuid.uuid4().hex`；[assembly.py](file:///workspace/mini-harness-zewjuv6s/src/mini_harness/session/assembly.py#L411-L411) | 已是「自动生成、不接受客户端传入」 |
| 会话 ID 的 UI | 只在会话头 `title` 与会话菜单「复制会话 ID」出现，均只读；[SessionSidebar.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/SessionSidebar.tsx#L461-L469)、[SessionHeader.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/SessionHeader.tsx#L59-L59) | 无需改，保留只读展示 |
| 新建会话路径 | **两条**：标题行「新建会话」零表单 `createIn`；「自定义新建会话」打开 `NewSessionPanel` 多字段面板；[SessionSidebar.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/SessionSidebar.tsx#L122-L149)、[SessionSidebar.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/SessionSidebar.tsx#L533-L541)、[NewSessionPanel.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/NewSessionPanel.tsx#L154-L279) | **与需求 2 冲突**，面板要退役 |
| 默认 provider | 无显式「默认」；`planSessionBody` 取 `settings.profiles[0]` 当兜底档案；[workspaces.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/core/workspaces.ts#L128-L131) | 需要显式 `defaultProfile` |
| 默认工作目录 | `settings.defaults.workspace` 只在自定义面板里预填；零表单路径 `planSessionBody(null, …)` **不写 `workspace` 键**；[workspaces.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/core/workspaces.ts#L155-L162)、[core/workspaces.test.ts](file:///workspace/mini-harness-zewjuv6s/shell/tests/core/workspaces.test.ts#L133-L148) | 默认目录目前是**死配置**，需求 4 要让它生效 |
| 设置字段 | `profiles[]` + `defaults{preset,max_steps,window,reserve,workspace}` + `display` + `notifications` + 只读宿主状态；[prefs.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/runtime/prefs.ts#L56-L98)、[SettingsPanel.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/SettingsPanel.tsx#L143-L334) | **已无 session 信息**；但缺「默认 provider」显式标记与引导入口 |
| 配置写域 | 浏览器偏好只在 `runtime/prefs.ts`；壳只存密钥变量名；宿主 `assemble` 只在请求时从 `environ` 取密钥值；[prefs.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/runtime/prefs.ts#L1-L1)、[assembly.py](file:///workspace/mini-harness-zewjuv6s/src/mini_harness/session/assembly.py#L197-L214) | 密钥值仍不进壳、不进日志、不进请求体 |
| 宿主 `health` | `capabilities` 恰五键（`_capabilities`）；[cli/host.py](file:///workspace/mini-harness-zewjuv6s/src/mini_harness/cli/host.py#L326-L338)、[host-protocol spec](file:///workspace/mini-harness-zewjuv6s/openspec/specs/host-protocol/spec.md#L14-L14) | 壳无法知道宿主默认 provider，也不知道密钥是否在宿主环境里 |

一句话：**用户看到的「要填 session id」在代码里没有对应物**（最接近的是自定义新建面板里那个 `workspace` 绝对路径输入）。设计上把它当作「启动/新建两处都不许出现会话标识」的硬约束来写，并通过文案与判据消除误读。

---

## 2. 需求口径与歧义裁决点

| # | 用户原话（归纳） | 本稿采用的口径 | 仍需裁决 |
|---|---|---|---|
| R1 | 每次启动的弹窗不应要求填写当前 session id | 任何启动闸门都 MUST NOT 出现 session id / 会话标题 / 日志路径输入；会话标识由宿主生成、UI 只读展示。访问令牌保留（它是鉴权凭据，不是会话标识），但文案要写明「访问令牌，不是会话 ID」 | 是否接受这一「令牌 ≠ 会话 ID」的区分 |
| R2 | 新建会话只有唯一方式：点一次「新建会话」 | 删除「自定义新建会话」按钮与 `NewSessionPanel`；新建 = 一次点击、零表单、一次 `POST /sessions`；「新建分组」（工作区）是另一个动作，不属于新建会话 | 删除后 `fixture` / `append_system_prompt` 等冷字段是否只留在设置「高级」 |
| R3 | 启动弹窗至少问 provider 的 baseurl/token/模型参数；高级折叠；提交后成为默认模型；之后可在设置里改 | 首次启动显示「模型服务」引导弹窗：预设 + `base_url` + `model` + `api_key_env` + 高级（`proxy` / `window` / `reserve` / `max_steps` / `append_system_prompt` / `fixture`）；提交写入 `settings.profiles` 并设为默认；「使用宿主默认」可跳过 | ①「token」指**变量名**还是**密钥值**（§7.5，强烈建议变量名）；②弹窗是「仅首次」还是「每次启动」（建议仅首次） |
| R4 | 设置项不应填写会话相关信息（如 session id）；应有默认值，用户需要时改（例如工作目录/项目目录） | 设置只含 provider、默认工作目录、权限/预算默认值、显示、通知、只读宿主状态；工作目录允许编辑且真的生效；session id / 标题 / 日志路径 / resume 参数一律禁止出现 | 默认工作目录生效是否接受「未分组新建也带 `workspace`」的行为变更（§6.4） |

---

## 3. DSH 对齐证据

材料：本仓库 `docs/dsh-reference/` 的审计产物（`DSH逆向分析报告.md`、`DSH复刻实现蓝图.html`）。本机没有 `@deepseek-ai/dsh-*` 的 npm 包，**UI 层行为一律标 inferred**；接口与常量标 observed（来源为静态逆向的 shipped artifact）。

| 维度 | DSH 形状 | 证据 | 本设计 | 结论 |
|---|---|---|---|---|
| 会话创建 | `ctx.sessions.create(id?, options?)`：**id 可省**，省则由实现生成；远程方法名 `create` | 蓝图「L6 追加日志」契约段；报告 :670 | `POST /sessions` 不接收 id，宿主 `uuid4` 生成 | **aligned**（形状同，客户端不传） |
| 默认模型 | `ctx.agentDefaultModel.currentSelection()` / `saveSelection(next)`：默认选择是设置层持久状态，与会话选择分开 | 蓝图「L8 一次模型调用的准备链」 | `settings.defaultProfile` + 新建时解析进请求体 | **aligned（简化：无模型发现）** |
| 密钥 | `ctx.credentials.resolve(ref)` 与会话/配置分离；审计原文「禁止把密钥写进配置 Entry」；分层 `$DSH_HOME/.credentials.yaml > $DSH_HOME/.env` | 蓝图 L8 契约段；报告 :735-737 | 壳只存 `api_key_env`，宿主从环境读值 | **aligned** |
| 模型目录 | `llm.registerModelDiscovery(settingsNs, discover)`；远程 `session.modelCatalog` | 蓝图 L8；报告 :670 | 不引入目录；用宿主已有的 4 个 provider 预设（mock/openai/deepseek/openrouter） | **simplified**（ADR-0066 已记「服务端无模型 catalog」） |
| 设置文档 | 远程命名空间 `settings` + `settingsController`，事件 `settings/document-updated` | 报告 :663-685 | 设置仍在壳 localStorage，不新增宿主设置域 | **simplified / deferred** |
| 工作区 | `workspace` 远程命名空间（`openWorkspacePath` / `createDirectory` / `workspacePathApplications`）；默认工作区落在 `<Documents>/deepseek-harness/<DEFAULT_WORKSPACE_DIRECTORY>` | 报告 :670、:729-731 | 壳侧工作区实体 + `settings.defaults.workspace`；宿主默认 `$MINIHNS_HOME/workspaces/<session_id>/` | **simplified** |
| 新建会话 UI | 无 UI 一手材料；仅知有 `create` / `initializeDefault` / `pick` / `openWorkspacePath` 等 RPC，推测为「选目录/默认目录 → 直接建」 | 报告 :670 | 一次点击、零表单、目录来自工作区或默认目录 | **inferred**（需 UAT 人判观感） |

> 引用纪律：以上只引用本仓库审计产物，未把「DSH 会这样做」写成本仓库事实；实施时若要写进规格，按 AGENTS.md「DSH 这么做 / mini 故意简化」分栏写，并在 ADR 记简化代价。

---

## 4. 目标状态机

### 4.1 应用相位（在现有 `AppPhase` 上加一个派生闸门，不改协议）

```text
checking ──无 token──────────────> no-token ──提交──> checking
checking ──/health.protocol!=1───> incompatible
checking ──/health 不可达────────> error ──重试──> checking
checking ──/health ok────────────> ready
ready ──!settings.onboarded─────> provider-setup   （模态；叠在 ready 布局上）
provider-setup ──保存───────────> ready（写入默认 provider）
provider-setup ──使用宿主默认───> ready（onboarded=true，不写 profile）
ready ──currentSessionId=null───> 空态画布 + 「新建会话」可点
ready ──点「新建会话」──────────> creating ──201──> 进入会话（snapshot → 无游标 /events）
                                     └──4xx──> ready + 顶栏错误（不建会话、不重试）
```

| 状态 | 守卫 | 用户可见 | 退出 |
|---|---|---|---|
| `no-token` | 无 `minihns.web.token` 或 401 | 访问令牌弹窗（文案注明「不是会话 ID」） | 提交成功 → `checking` |
| `ready.onboarding` | `health.protocol===1` 且 `!settings.onboarded` | 模型服务弹窗（不可点穿到新建） | 保存 / 使用宿主默认 / 关闭 |
| `ready.empty` | `currentSessionId===null` | 「选择或新建一个会话」+ 可点的「新建会话」 | 新建成功 / 选历史会话 |
| `creating` | 有在途 `POST /sessions` | 按钮禁用 + 「正在创建…」 | 201 / 4xx |

**onboarding 的判定**：`settings.onboarded === false`。`loadSettings` 迁移规则：旧存储若已有 `profiles.length > 0`，视作 `onboarded: true`（避免老用户被突袭）；显式 `false` 才弹。用户在设置里可点「重新运行模型引导」。

### 4.2 新建会话时序（唯一路径）

```text
点击 new-session-open
  → 若 creating 则忽略（单飞）
  → planSessionBody(selectedWorkspace, settings, capabilities)
  → POST /api/sessions  (无 session_id；workspace 取工作区路径或 settings.defaults.workspace)
  → 201 {session_id, cursor}
  → enterCreatedSession(session_id) → loadSessions → startStream(snapshot → /events)
  → composer 获焦
失败：
  INVALID_ARGUMENT / MODEL_UNAVAILABLE / WORKSPACE_MISSING / TOO_MANY_SESSIONS
  → 会话列表顶部横幅（人话 + 「去设置」），不弹窗、不自动重试
```

---

## 5. UI 流程

### 5.1 启动闸门 A：访问令牌（保留，仅改文案）

- 触发：无 token / 401（现状 [app.ts](file:///workspace/mini-harness-zewjuv6s/shell/src/stores/app.ts#L463-L485)）。
- 文案改为：标题「访问令牌」，说明一行「这是浏览器访问宿主的凭据，**不是会话 ID**；只保存在本浏览器」。
- 判据：该弹窗内**没有** `session` 相关输入；token 不进 URL、不进日志。

### 5.2 启动闸门 B：模型服务引导（新增，仅首次）

- 形态：居中 `Dialog`（复用 [Dialog.tsx](file:///workspace/mini-harness-zewjuv6s/shell/src/components/Dialog.tsx#L16-L79)），标题「连接模型服务」。
- 必填区（默认值来自预设，改了就覆盖）：
  | 字段 | 控件 | 默认 | 校验 |
  |---|---|---|---|
  | 服务预设 | 单选/下拉：OpenAI / DeepSeek / OpenRouter / 兼容 OpenAI / 模拟 | 无（或上次选择） | 必须是宿主 `PROVIDER_PRESETS` 的名字之一或自定义字符串 |
  | `base_url` | 文本 | 随预设（deepseek/openrouter/openai 有值） | `http://` 或 `https://` |
  | `model` | 文本 | 随预设（openai 无默认） | 非空（mock 除外） |
  | `api_key_env` | 文本，标签「密钥环境变量名」 | 随预设（`DEEPSEEK_API_KEY` 等） | 非空（mock 除外）；**说明：密钥值只在宿主环境变量里，壳不接收** |
- 高级（`<details>` 默认折叠）：`proxy`、`window`、`reserve`、`max_steps`、`append_system_prompt`、`fixture`（仅 mock 显示）。
- 动作：
  - 主按钮「保存并设为默认」→ upsert `settings.profiles`（名字缺省 `<预设中文名> · <model>`）+ `settings.defaultProfile = 名字` + `onboarded = true`；**不创建会话**；焦点回到「新建会话」。
  - 次按钮「使用宿主默认」→ `onboarded = true`，不写 profile（请求体不带 provider 键，宿主按启动 flags 走）。
  - 关闭 = 同上（等同跳过），避免把用户困在弹窗里。
- 失败：本地校验就地红字；宿主侧错误（`MODEL_UNAVAILABLE`）在首次新建时以横幅呈现，附「去设置」。

### 5.3 新建会话（唯一入口）

- 侧栏标题行只留三个按钮：**新建会话** / 新建分组 / 设置（删除「自定义新建会话」与编辑图标）。
- 顶部「新建会话」行为不变（落 `selectedWorkspaceId`，无选中则「未分组」）；**不弹任何表单**。
- 删除 `NewSessionPanel.tsx` 与 `SessionSidebar` 里 `panelOpen` 分支；`NewWorkspacePanel` 继续服务「新建分组」。
- 新建失败的人话落到侧栏顶部（沿用 `classifyCreateError`），并在 `MODEL_UNAVAILABLE` 时给「去设置」。
- 增加 `creating` 单飞保护（现状可连点发出两个 POST）。

### 5.4 设置（重排，仍四层 + 宿主状态）

1. **模型服务**：列表（每项可编辑 `provider/base_url/model/api_key_env/proxy/window/reserve`），每项有「设为默认」，默认项打「默认」徽标；提供「重新运行引导」。
2. **新建默认值**：权限预设、`max_steps`、`window`、`reserve`、**默认工作目录**（绝对路径；空 = 宿主默认）。
3. **对话显示**：主题、显示原始状态码。
4. **通知**：开关与权限状态。
5. **宿主状态**：protocol / features / 上限 / allow 开关 / 审批超时（只读）。
- **禁止出现**：session id、会话标题、会话日志路径、`resume` 参数、任何密钥值、Authorization。

---

## 6. 数据契约（纯壳）

### 6.1 `Settings` 的加法（保持 `shell:settings:1`，全部可选、旧数据可读）

```ts
interface Profile {
  name: string;        // 稳定键（沿用）
  provider: string;    // mock / openai / deepseek / openrouter / 自定义
  model: string;
  base_url: string;
  api_key_env: string; // 只是变量名
  proxy: string;
  window?: number;
  reserve?: number;
}

interface Settings {
  profiles: Profile[];
  /** 新增：显式默认档案；缺省 = profiles[0]（旧行为） */
  defaultProfile?: string;
  /** 新增：首次引导是否完成；旧存储有 profiles 时迁移为 true */
  onboarded?: boolean;
  defaults: {
    preset: Preset;
    max_steps?: number;
    window?: number;
    reserve?: number;
    /** 默认工作目录（项目目录）；空 = 宿主默认 */
    workspace?: string;
  };
  display: { theme: ThemePreference; showCodes: boolean };
  notifications: { enabled: boolean };
}
```

- 不新增 `sessionId` / `lastSessionId` 之类键；若将来做「恢复上次会话」，用独立键 `shell:lastSession:1`，**不进设置**。

### 6.2 请求体映射（`POST /sessions`，键集合不变）

```ts
// 由 planSessionBody(target, settings, capabilities) 产出；无 session_id
{
  sandbox: "workspace-write" | "read-only" | "danger-full-access",
  approval: "ask" | "auto",
  provider?, model?, base_url?, api_key_env?, proxy?,
  append_system_prompt?, fixture?,
  max_steps?, window?, reserve?,
  workspace?  // 目标工作区路径，或 settings.defaults.workspace
}
```

### 6.3 解析优先级（不变 + 一处行为变更）

- provider 四项：工作区 `defaults` → **默认档案（`defaultProfile`，缺省 `profiles[0]`）** → 宿主默认（不传键）。
- 预算：工作区 → 默认档案 → 全局 `defaults`。
- 工作目录：目标工作区路径 → **`settings.defaults.workspace`** → 不传键（宿主默认）。
- **行为变更**：`planSessionBody(null, …)` 在默认目录非空时现在会带 `workspace` 键；现有单测「目标为 null 时不出现 workspace 键」必须拆分：无默认目录时不出现、有默认目录时出现。
- **副作用（需在规格里写明）**：若只设了默认目录、没有对应的工作区实体，新建的会话在侧栏仍归「未分组」（`groupSessions` 按工作区 path 匹配，找不到就进未分组）。这是有意的简化；要让它出现在分组里，用户应建一个同路径的工作区。

### 6.4 与宿主一致的内置预设（只读镜像）

`core/providers.ts` 镜像宿主 `PROVIDER_PRESETS`：`mock`（无端点）、`openai`（`https://api.openai.com/v1`、无默认 model、`MINIHNS_API_KEY`）、`deepseek`（`https://api.deepseek.com`、`deepseek-chat`、`DEEPSEEK_API_KEY`）、`openrouter`（`https://openrouter.ai/api/v1`、`qwen/qwen4-35b-a3b`、`OPENROUTER_API_KEY`）。壳只用于预填与展示，**不代替宿主校验**。

---

## 7. host API 变更

### 7.1 保持不变

- `POST /sessions` 依旧不接收 `session_id`，由宿主 `uuid4().hex` 生成；返回 `201 {session_id, cursor}`。
- 会话内切换模型 `POST /sessions/{id}/model`、权限 `POST /sessions/{id}/permission` 不动；设置里的 provider 只管「新建默认」。

### 7.2 建议的唯一契约变更：把否定条款写死（底层能力）

- **Requirement**：`POST /sessions` 的请求体键集合 SHALL 是 `_SESSION_FIELDS`；出现 `session_id`（或任何白名单外键）SHALL 是 `400 INVALID_ARGUMENT`，`detail` 列出不认识的键，且 **MUST NOT 创建日志**。
- 现状已如此，但规格只在 `host-api` 里写了「设置非法 → 400」，没有点名 `session_id`；补一条 Scenario 与 seam ⑥ 判据即可，**`protocol` 仍为 1、零实现改动**。

### 7.3 可选加法（第二批，需人裁）：让壳事前知道「宿主有哪些 provider 可用」

- 形状（二选一，均加法）：
  - `GET /providers` → `{"providers":[{"name":"deepseek","base_url":"…","model":"…","api_key_env":"DEEPSEEK_API_KEY","api_key_present":true}]}`；或
  - `capabilities.providers` 同形数组（`host-protocol` 明写「向 capabilities 追加键」是加法，`protocol` 保持 1，但要同步改「恰五键」的判据）。
- 价值：引导弹窗可以标「宿主已配置密钥」的 provider，避免提交后到首次新建才 400 `MODEL_UNAVAILABLE`。
- 代价：`api_key_present` 是新的可观测面（只有布尔，不含值）；要改 host-api / host-protocol 两份规格与测试。**不进第一批**。

### 7.4 不建议：`session_id` 可选传入

若人裁坚持，最小形状如下（需 ADR）：

```text
请求：POST /sessions  {"session_id": "<32 位小写十六进制>"}   // 可选
语义：缺省/空 → uuid4；给了 → 必须匹配 ^[0-9a-f]{32}$
冲突：内存句柄、磁盘日志、索引任一已存在 → 409 SESSION_EXISTS
响应：不变化 201 {session_id, cursor}
不变：日志路径仍由 id 派生；MUST NOT 接受客户端给路径；--resume 仍是另一个入口
```

代价：身份从「宿主独占」变成「客户端可指定」，带来碰撞、覆盖与幂等歧义；与需求 1/4（不要 session id 输入）方向相反；当前无消费者。**建议记为 deferred，不做。**

### 7.5 明确不做：让壳提交密钥值

- 现状：`build_provider` 只从 `environ[api_key_env]` 取值；密钥不进请求体、不进日志。
- DSH 亦把 `credentials.resolve(ref)` 与配置分离，并禁止把密钥写进配置 Entry。
- 若要做「用户粘贴密钥」：必须新增宿主凭据域（写 `$MINIHNS_HOME/.credentials.yaml` 之类）或 `POST /sessions` 收密钥，涉及密钥入壳、入 localStorage、入请求体/代理日志，**必须 ADR + 人裁**；建议明确否决，启动弹窗只收变量名。

---

## 8. 文件与写域

### 8.1 纯壳（第一批）

| 文件 | 动作 | 说明 |
|---|---|---|
| `shell/src/core/providers.ts` | 新增 | provider 预设表 + `providerDefaults()` + `needsProviderSetup(settings)` 纯函数 |
| `shell/src/components/ProviderSetupDialog.tsx` | 新增 | 启动引导弹窗（复用 `Dialog`） |
| `shell/src/components/NewSessionPanel.tsx` | **删除** | 多字段表单退役 |
| `shell/src/components/SessionSidebar.tsx` | 改 | 标题行去掉「自定义新建」；移除 `panelOpen`/`NewSessionPanel` 引用 |
| `shell/src/components/SettingsPanel.tsx` | 改 | 「模型服务」重排 + 默认标记 + 「重新运行引导」；默认目录留在新建默认值 |
| `shell/src/runtime/prefs.ts` | 改 | `defaultProfile` / `onboarded` 的可选键与迁移；其余不变 |
| `shell/src/core/workspaces.ts` | 改 | `planSessionBody` 用默认目录；默认档案解析 |
| `shell/src/stores/app.ts` | 改 | `creating` 单飞；`setDefaultProfile`/`completeOnboarding` 意图；`updateSettings` 不变 |
| `shell/src/App.tsx` | 改（小） | `ready && needsProviderSetup` 时挂 `ProviderSetupDialog` |
| `shell/tests/core/workspaces.test.ts`、`shell/tests/components/{Settings,SessionSidebar,NewSessionPanel→删除}.test.tsx`、`shell/tests/stores/*` | 改 | 判据见 §10 |
| `shell/e2e/startup-settings.spec.ts` | 新增 | 启动引导 + 单入口新建 + 设置默认值 |
| `openspec/specs/web-shell/spec.md` | delta | F2 / F16 需求改写 |

### 8.2 host 契约（第二批或独立 change）

| 文件 | 动作 |
|---|---|
| `openspec/specs/host-api/spec.md` | delta：`POST /sessions` 明确拒绝 `session_id` |
| `tests/test_cli_host.py` | 新增一条 seam ⑥ 判据（400 + 不建日志） |
| `src/mini_harness/cli/host.py` | **零改动**（若走 §7.3 才改 `_capabilities` 与 health 测试） |

### 8.3 并行写域

| 写域 | 文件 | 可并行性 |
|---|---|---|
| 壳 A1（provider + 设置） | `core/providers.ts`、`prefs.ts`、`SettingsPanel.tsx`、`ProviderSetupDialog.tsx` | 与 A2 串行（共享 `prefs.ts`） |
| 壳 A2（新建单入口） | `SessionSidebar.tsx`、删除 `NewSessionPanel.tsx`、`workspaces.ts`、`stores/app.ts` | 与 A1 串行 |
| 壳 A3（启动闸门） | `App.tsx`、`stores/app.ts::bootstrap` | **必须与 token 任务串行** |
| host B | `tests/test_cli_host.py`、`openspec/specs/host-api` | 与壳并行（无共享文件） |
| 规格 C | `openspec/changes/<id>/**`、`openspec/specs/web-shell` | 单写者 |

---

## 9. 与「当前 token 任务 / A 批」的冲突与建议顺序

> 仓库内没有名为「token 任务」或「A 批」的文档/分支（`git branch -a` 只有 `main` 与本地 `trae/agent-…`）。以下按最可能的口径裁决，**若口径不符请先纠**。

### 9.1 口径假设

- **当前 token 任务** = 启动访问令牌（F1 / `TokenModal` / `runtime/http.ts` / `bootstrap`）相关的在途工作。
- **A 批** = PRD「A 账」5 条宿主协议改动（`host-static-assets` / `host-artifact-read` / `host-session-title` / `host-history-access` / `host-capabilities`）——**已全部归档**。

### 9.2 文件级重叠

| 重叠点 | token 任务 | 本设计 | 处置 |
|---|---|---|---|
| `stores/app.ts::bootstrap` | 很可能改 401/token 失效路径 | 要在 `ready` 后加 onboarding 判定 | **token 先合**；本设计只在 `bootstrap` 末尾追加一行 `onboarded` 读取，或把判定移进 `App.tsx` 的纯函数 |
| `App.tsx` 相位分支 | 很可能改 `no-token` 渲染 | 要在 `ready` 分支挂弹窗 | 同上，本设计只加一个 `if`，不改既有分支 |
| `runtime/prefs.ts` | 通常不动 | 加两个可选键 | 无冲突 |
| `SettingsPanel.tsx` / `SessionSidebar.tsx` | 通常不动 | 重排设置、删按钮 | 若 token 任务也动侧栏，需串行 |
| PRD A 账 | 已归档 | 只引用，不改 | 无冲突 |

### 9.3 建议顺序（每步都可独立验证）

| 步骤 | 内容 | 并行性 | 前置 |
|---|---|---|---|
| S0 | 冻结本契约 + 人裁 §12 | — | — |
| S1 | 纯壳 A1：`core/providers.ts` + `prefs` 加法 + 设置重排（不动 `App.tsx`/`bootstrap`） | 与 token 任务**可并行**（写域不交） | S0 |
| S2 | 纯壳 A2：删自定义新建、单入口、默认目录生效、`creating` 单飞 | 与 S1 串行 | S1 |
| S3 | 壳 A3：`ProviderSetupDialog` + `App.tsx` 挂载（拼在 token 闸门之后） | **必须等 token 任务合入** | S1、token |
| S4 | host 契约：`session_id` 否定条款（纯测试 + 规格） | 与 S1–S3 **可并行** | S0 |
| S5 | 真实端点 → UAT → 变异 → Learning Gate → 归档 | — | S1–S4 |

### 9.4 UI 闸门提醒

按团队项目注册表，mini-harness 的 **UI 闸门未通过**，规则是「只允许底层能力任务，体验类功能一律不立项」。因此：

- 本稿先作为**契约冻结**产物，不直接开 change；
- 若要立刻推进，只把 **S4（宿主否定条款 + 判据）** 当底层能力立项（零实现改动，补规格与测试）；
- S1–S3 等 UI 闸门放行后再排。

---

## 10. 可执行验收

### 10.1 门禁命令（照 AGENTS.md）

```bash
cd /workspace/mini-harness-zewjuv6s
# 内核（含 S4）
uv run ruff format --diff src tests && uv run ruff check src tests && uv run mypy --strict src
uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing
# 壳（含 S1–S3）
cd shell && npm ci && npm run typecheck && npm run test -- --reporter=basic && npm run build
cd .. && scripts/shell-gates.sh
# 规格
uv run openspec validate --all --strict
```

### 10.2 判据清单（先红后绿）

| 层 | 判据（值，不是形状） |
|---|---|
| core | ① `needsProviderSetup`：`profiles=[] && onboarded!==true` → true；`profiles` 非空但无 `onboarded`（旧存储）→ false；显式 `onboarded:false` → true。② `planSessionBody(null, {defaults:{workspace:"/w"}}, …)` 的 body **含** `workspace:"/w"`；无默认目录时 **不含** `workspace` 键。③ `defaultProfile:"b"` 时 provider/model 取 b，即使 `profiles[0]` 是 a。 |
| 组件 | ① `ProviderSetupDialog`：高级区默认收起（`details.open === false`）；不填高级也能提交；提交后 `settings.defaultProfile` 等于新档案名；点「使用宿主默认」不写 profile 且 `onboarded=true`。② `SettingsPanel`：**没有任何** `data-testid` 或 `name` 含 `session` 的输入；「设为默认」改变徽标位置。③ 侧栏标题行只剩三个按钮，`new-session-custom` 不存在。 |
| store | ① `createSessionInWorkspace` 连点两次只发一个 `POST /sessions`（`creating` 单飞）。② 新建失败 `MODEL_UNAVAILABLE` 时不改 `currentSessionId`、不弹窗，`createError` 有人话。 |
| E2E | ① 清空 localStorage → 提交 token → **出现**模型引导 → 保存 → 空画布；刷新 → **不再出现**引导。② 点一次「新建会话」→ 只发一个 `POST /api/sessions`，请求体不含 `session_id`，页面进入会话且无任何表单。③ 设置改默认 provider → 再点新建 → 请求体 `provider/model` 等于新默认。④ 设置面板内 `getByTestId(/session/)` 为空。 |
| host seam ⑥ | `POST /sessions` 带 `{"session_id":"<32hex>"}` → 400 `INVALID_ARGUMENT`，detail 含 `session_id`，且会话目录**没有**新日志；不带 → 201，`session_id` 匹配 `^[0-9a-f]{32}$`。 |
| 变异（每轮 5–8 个） | ① 把 `defaultProfile` 解析改回 `profiles[0]` → 核心判据红；② 默认目录只在面板预填、不进 body → 核心/E2E 红；③ `needsProviderSetup` 恒 false → 启动 E2E 红；④ 恢复自定义新建按钮 → 侧栏/E2E 红；⑤ 去掉 `creating` 单飞 → 连点测试红；⑥ host 白名单加 `session_id` → seam ⑥ 红。每轮记录「变异 / 改法 / 哪些测试变红」，还原前先看 `git status`。 |

### 10.3 真实端点（mock 之外的那半）

- 起 host：`DEEPSEEK_API_KEY=<真实 key> uv run minihns host --http --port 19410 --provider deepseek --model deepseek-chat`
- 壳：`npm run build && MINIHNS_WEB_TOKEN=… uv run minihns web --port 19420 --static-dir shell/dist --upstream http://127.0.0.1:19410`
- 走一遍：引导弹窗选 DeepSeek → 保存 → 新建会话（一次点击）→ 发一句需要工具的消息 → 收答。
- 断言：`session/start.payload.provider/model/base_url/api_key_env` 与弹窗提交一致；`POST /sessions` 请求体无 `session_id`；日志里无密钥值。

### 10.4 UAT 与 computer-use 截图（独立代理执行、独立判决）

前置：新浏览器 profile（或清 localStorage），host 用 `DEEPSEEK_API_KEY=dummy-for-ui`（只验形状，不发消息）以让新建成功。

| 场次 | 操作 | 期望截图（存 `docs/verification/<change>-screens/`） |
|---|---|---|
| U1 | 打开 `http://127.0.0.1:19420` | `01-token.png`：访问令牌弹窗；画面无 session id 字样 |
| U2 | 输入 token 提交 | `02-provider-setup.png`：模型引导；高级收起 |
| U3 | 展开「高级」 | `03-provider-advanced.png`：proxy/window/reserve/max_steps/append 可见 |
| U4 | 选 DeepSeek，保存 | `04-empty-ready.png`：空态画布 + 可点的「新建会话」；无会话表单 |
| U5 | 点一次「新建会话」 | `05-session-created.png`：进入新会话；`POST /sessions` 只一次 |
| U6 | 打开设置 | `06-settings.png`：模型服务（含默认徽标）/新建默认值（含默认工作目录）/显示/通知/宿主状态；**无 session 字段** |
| U7 | 刷新页面 | `07-reload.png`：不再弹引导 |
| U8 | 设置里「重新运行引导」 | `08-rerun-onboarding.png`：引导再次出现（可关闭） |

computer-use 执行方式（父任务里由执行代理照做）：`mcp_mcp_config_ext_computer-use_launch_app` 启动桌面浏览器 → `type_text` 输入地址 → `get_app_state` 取截图 → 用 `mcp_mcp_config_ext_computer-use_clipboard` 或截图文件落到上述目录。截图必须留在工作区内（交付规则）。

UAT 观察表另记：① 引导弹窗是否可 Esc/点遮罩关闭（应可）；② 保存后焦点是否落到「新建会话」；③ 窄屏（≤720px）下三个标题按钮不溢出；④ 错误态（错误变量名）是否给「去设置」。

### 10.5 完成后仍需

`openspec validate --all --strict`、真实端点记录、UAT 记录、变异记录、Learning Gate 四项（`tasks.md` 末尾固定四项），归档在 change 分支上做，再合 `main`。

---

## 11. 回滚

| 层 | 回滚方式 | 数据影响 |
|---|---|---|
| 纯壳（S1–S3） | revert change 分支的提交；`NewSessionPanel.tsx` 从 git 恢复 | `shell:settings:1` 只增可选键，旧代码忽略；无迁移、无会话日志改动 |
| 默认目录行为 | 单提交回滚即恢复「未分组不带 workspace」 | 无 |
| host 否定条款（S4） | 只回滚规格与测试；实现本来就没改 | 无 |
| 若做了 §7.3 | 回滚 health 追加键与规格判据 | 旧壳忽略新键 |
| 若做了 §7.4 | 回滚后自定义 id 的日志仍可读（id 合法），只是不再接受新输入 | 无破坏 |

不涉及：日志 schema、durable 事件词表、`protocol` 版本、密钥存储、网络暴露。

---

## 12. 决策项（交团队助理汇总 / 人裁）

| # | 决策 | 建议 | 不选建议的代价 |
|---|---|---|---|
| D1 | 启动引导是「仅首次」还是「每次启动」 | **仅首次**（`onboarded`；设置里可重跑） | 每次启动被打断；与 DSH 的持久设置相反 |
| D2 | 引导里的「token」是变量名还是密钥值 | **变量名 `api_key_env`** | 选密钥值 = 新增宿主凭据域 + ADR + 密钥入壳，触碰安全边界（L3） |
| D3 | 是否删除「自定义新建会话」 | **删除**（需求 2） | 保留 = 新建仍有两条路径，需求 2 不成立 |
| D4 | 默认工作目录是否对「未分组」新建生效 | **生效**（`planSessionBody` 带 `settings.defaults.workspace`） | 不生效 = 需求 4 的「默认值」仍是死配置 |
| D5 | `session_id` 是否允许客户端传入 | **不做**（deferred） | 做 = 身份/碰撞/覆盖风险 + ADR，且与需求 1/4 相反 |
| D6 | 是否加 `/health` provider 可用性 | **第二批**（`GET /providers` 或 `capabilities.providers`） | 不加 = 引导提交后到首次新建才 400，可用文案兜底 |
| D7 | 本设计在 UI 闸门未过时如何处理 | **先冻结契约；仅 S4 立底层能力项** | 直接做 S1–S3 = 违反团队「体验类不立项」规则 |

---

## 附录 A：与现有规格的 delta 点（实施时逐条写进 change）

- `openspec/specs/web-shell/spec.md`
  - F1：访问令牌弹窗文案「不是会话 ID」；任何启动闸门无会话标识输入。
  - F2：新建会话唯一入口、零表单、单飞；删除自定义面板；默认目录进请求体。
  - F16：模型服务（默认标记/重新引导）、默认工作目录；禁止 session 字段。
- `openspec/specs/host-api/spec.md`
  - `POST /sessions`：白名单外键（点名 `session_id`）→ 400 且不建日志。
- `openspec/specs/host-protocol/spec.md`（仅 §7.3 时）
  - `capabilities` 追加 `providers`，同步「恰五键」判据。
