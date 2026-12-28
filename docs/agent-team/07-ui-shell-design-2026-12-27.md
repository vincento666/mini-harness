# 07 · 当前 UI 壳设计（与 exp `defec11b` 对齐的定稿）

**日期**：2026-12-27 · **基线**：`origin/exp/agent-team-0.1.5` @ `defec11b`（Python 与壳代码行号均在此提交实测）
**定位**：回答「05 / 06 定了内核与 Step 3 路线之后，当前的 UI 壳长什么样、数据从哪来、分几波做」。本文是**设计定稿**，本轮不写 `shell/src` 壳代码。
**与「UI 挂起」裁决的关系（P-1 已拍板）**：12-21 决策（exp 只做底层支撑能力、UI 挂起且不阻塞 exp）**仍然有效**；Step 4 壳主体（W5）继续挂起。**用户已于 2026-12-27 裁决豁免 W0+W1，但明确「目前只设计 UI 原型」**——即本轮交付物为单文件自包含 HTML 原型 v10.2，不直接改 `shell/src` 工程代码。裁决汇总见 §8。

**证据标注**：`measured` = 本次在 `defec11b` 文件上实测；`inferred` = 由实测推断；`guess` = 行数估计；`待核` = 尚未核实。
**与原型 v10.2 的关系**：视觉与交互骨架沿用 v10.1，并叠加 2026-12-27 四项裁决与 #219 两个现实的修正，已落成 **v10.2 原型**（源文件仍为 `docs/prototype-agent-team-schedule-2026-12-24.html`，单文件自包含；已本地 Playwright 断言与截图复核通过，并覆盖发布至既有固定应用 `app_17mme3agdne`，release `7723861781404060876` status=finished，`measured`）。原型里模型热切与成员排队按本文 §3.3/§4.4 的真实后端语义演示，其中**成员热切后端接口本身尚未在 exp 实现**（§3.3 第 3 条给出最小内核增量方案，标 `guess` / 待立项）。

---

## 1. 一句话设计结论

**一套壳、一个数据真相源（宿主日志 + `/sessions` + 现有端点），Lead 主区只讲「人话与结果」，`source.kind="agent"` 不当人话且**不显式渲染回执条**（成员任务 live 胶囊 + Lead 普通消息气泡）；成员不进左树、点成员主区切到成员会话（可看直播、可发轮边界消息），右栏固定「团队」首 tab 只放三块（可折叠团队信息、单行「模型+强度」条、任务/成员状态），Lead 与成员的模型都支持下一轮热切（成员热切需补一个小内核增量，见 §3.3 第 3 条）；审批默认 auto 少弹卡，S3-A 落地后用一张聚合只读视图统一承接成员审批。**

```text
┌──────────────────────┬─────────────────────────────────────┬────────────────────────────┐
│ 左栏                  │ 主区（currentSessionId）              │ 右栏 RightRail              │
│ ├ 工作区/项目分组       │ Lead 会话（Team 开启）:               │ [团队*固定] [文件][变更][工件][工具]│
│ │   点击项目标题       │  · 用户气泡 + Lead 回复               │ 团队 tab 内三块：             │
│ │   → 默认团队助理Lead  │  · 成员任务 live 胶囊（点开任务会话）   │ 1. 团队信息（折叠/auto双轴）    │
│ ├ 普通会话行（Team开关） │  · Lead 总结 = 普通消息气泡             │ 2. 单行「模型+强度」（跟对象热切）│
│ │                     │  · 引用条/引用块（S3-D 后）            │ 3. 任务与成员状态（本队/本项目） │
│ └ 成员不出现在此树      │  · ←返回 Lead · 状态 · preset          │   · Lead：模型可切(next_turn)  │
│                      │  · durable 直播轨迹                    │   · 成员：模型热切(next_turn)  │
│                      │  · composer（运行/idle可发，ended看W2）│                            │
└──────────────────────┴─────────────────────────────────────┴────────────────────────────┘
```

---

## 2. 六条设计原则（壳实现时不得违反）

1. **Team 开关关闭时零变化**：普通根会话的 `RightRail` 页签、会话树、`SubagentDirectory`、composer 行为逐点不变（判据钉「关闭 Team 后 DOM/请求与 main 一致」）。
2. **壳不另立真相源**：所有面板数据从 `state.sessions`、`projection.records`（durable 记录）和宿主只读接口派生；不引入浏览器侧持久任务状态当真源（仅允许存 UI 偏好与「项目默认助理指针」壳侧过渡缓存，见 §4.1）。
3. **回执不是人话**：`user/message` 且 `payload.source.kind === "agent"` 是机器通知（终态回执、每轮短回执、队友消息），**不得**渲染成用户气泡、**不得**开新的「人类交互」。
4. **SSE 连接配额纪律**：`MAX_STREAMS = 8`（`cli/host.py:97`），超限 429 `TOO_MANY_STREAMS`。壳**只给当前打开的会话**维持 SSE；**禁止**为右栏列表给 8 个成员常驻开 SSE。成员直播没有逐字流式：`_child_events` 只发 durable 记录、不发 `model/delta`/`assistant/chunk`（`cli/host.py:1234-1237` docstring 明写，measured），壳按段落出现即可。
5. **不做后端做不到的假交互**：根会话专属端点不对成员调用（`_post_model` 与 `_post_permission` 都只查 `state.sessions`，对成员返回 404 `SESSION_NOT_FOUND`，`cli/host.py:880-884 / 909-913`，measured）；派生静态绑定不伪装成运行时热改。
6. **成员与普通子代理严格分开**：只有 `team_spawn` 派生的成员有收件箱对话能力；普通 `subagent`（`name=None`）后端对 `/messages` 返回 404（`cli/host.py:817-819`），壳同样不给发送入口。

---

## 3. 数据映射：壳今天能拿到什么、怎么拿

### 3.1 团队成员与花名册：不用加后端字段，用 `parent_tool_call_id` 精确关联（measured）

后端 `ChildEntry.view()` 与 `HostSession.view()` 同形，返回的是 **`_session_entry` 的十键**（含 `parent_tool_call_id`，`session/host.py:205-234`，docstring 明写「`parent_tool_call_id` 是父会话里那条 `tool/call` 的 id」，且启动扫描建索引也用同一函数，**重启后仍在**）。但成员身份 `name` / `preset` 只存在进程内 `ChildEntry.name`（`session/host.py:295-298` 注释：「只在进程内，不进 `view()`、不落盘」），壳的 `SessionEntry` TS 类型（`shell/src/runtime/types.ts:24-34`）目前也没声明 `parent_tool_call_id`，且现有 `SubagentDirectory.tsx` 只按 `parent_session_id` 过滤，会把普通子代理和团队成员混在一起。

**纯壳精确推导公式（推荐，零内核改动）**：

```ts
// 1) 壳 SessionEntry 类型补上后端本来就返回的字段：
//    parent_tool_call_id: string | null   （runtime/types.ts:24-34）
// 2) 从当前 Lead 的完整日志（打开会话时拉一次 history/events 建索引 + 增量维护，
//    不要只用分页折叠后的 projection.records，避免早期 team_spawn 被 pageRecords 折掉）
//    建映射 Map<callId, { name, preset, task }>：
//    tool/call 且 payload.name === "team_spawn" → key = payload.tool_call_id，
//    value = { name: args.name, preset: args.preset ?? null, task: args.task }
//    （tool/call 键名 tool_call_id / name / arguments 见 shell/src/core/tools.ts:112-117；
//      TeamSpawnArgs 三字段 name / task / preset，extra="forbid"，tools/team_messaging.py:186-196）
// 3) 子会话 c 是团队成员  ⇔  c.parent_tool_call_id !== null 且在上述 Map 中。
//    对应 c 的成员名 = map[c.parent_tool_call_id].name，preset 同理；
//    普通子代理的 parent_tool_call_id 对应的是 name === "subagent" 的 tool/call，天然被排除。
```

- 状态列直接用 `GET /sessions` 返回的 `status`：活成员取 `derive_member_status`（末条 `turn/end` → `idle`，其余 `running`），已收尾条目已被摘除、由索引给 `ended`（`session/host.py:328-352`、`cli/host.py:605-615` 三源合并），measured。
- 分页注意：映射 Map 建在 `app.ts` 按 Lead 会话缓存（`Map<leadSessionId, Map<callId, MemberMeta>>`），Lead 打开时从 `history/events` 补建一次，后续随 `enqueueFrame` 增量追加；换 Lead 不串台。

### 3.2 壳能力 → 后端接口对照表

| 壳能力 | 数据源 / 端点 | 后端现状（`defec11b`） | 壳现状与缺口（measured） |
| --- | --- | --- | --- |
| 成员列表与状态 | `GET /sessions`（`watchSessionPolling` 轮询 `loadSessions`，`app.ts:604/624`） | 合并 index + 根 sessions + children，含运行中与已收尾 | 已有轮询；缺 `parent_tool_call_id` 类型与团队/普通子代理分流（§3.1 补齐） |
| 打开成员看直播 | `GET /sessions/{id}/events`（活子会话转 `_child_events`） | 可用；只发 durable；成员摘除时发 `stream/end{reason:"session_ended"}` 后关闭，之后 `/events` 回落 404 | `app.ts:346-358` 已实现「`depth>0` 非 running 走 `replayHistory`，running 走 `startStream`」；**缺口**：活流转直播结束（`stream/end`）后，壳需用 `GET /history/events?from=<projection.lastSeq>` 增量补尾一次（`reduce` 按 seq 去重不会重复追加），并刷新 `loadSessions` |
| 看已结束成员历史 | `GET /sessions/{id}/history/events` | 可用，只读回放，不自动 resume | 已可用（`app.ts:351` `replayHistory`），保留不动 |
| 运行中 / 轮边界 idle 成员发消息 | `POST /sessions/{成员id}/messages` | **已交付（#219/#221）**：202 `{turn_id: null, cursor, queued}`；忙 `queued=true`，满 64 回 429 `SESSION_BUSY`，坏 body 400 `INVALID_ARGUMENT` | `app.ts:927 sendMessage` **本身不拦 depth>0**，直接调 `requestSendMessage(sessionId, trimmed)`；**真正卡住的是 `Composer.tsx:141`** `const childReadOnly = (sessionEntry?.depth ?? 0) > 0` |
| 已结束成员发消息（续聊） | 成员 resume + 成员 `/messages` | 未做（卡 4 / S3-C1 PR2） | 未做；`resumeSession` 在 `app.ts:1143-1145` 拦 `depth>0` 返回 `"no-session"`（卡 4 已解冻改这一处） |
| Lead 模型展示与切换 | `currentSelection(records)` + `POST /sessions/{id}/model` | 仅根会话可用；返回 `applies: "next_turn"`（下一轮生效） | `session-view.ts:67` 的 `currentSelection` 与 store `switchModel`（`app.ts:294`）已具备，直接同源复用 |
| Lead 权限双轴切换 | `POST /sessions/{id}/permission` | 仅根会话可用；`next_turn` 生效 | store `switchPermission` 已具备；右栏直接调同一个 action |
| Lead 问题上人（S3-B） | 根会话 `ask_user` → `requestAnswer` | 既有根会话问题端点，`resolve_question` 维持只认根会话 | **壳零改动**（`pendingInteractions` + `requestAnswer` 已接根会话） |
| 成员审批（S3-A） | `POST /sessions/{成员id}/approvals/{toolCallId}` | 卡 1 未做；卡 1 只做后端，壳的 `requestApproval(sessionId, toolCallId, decision)`（`controller.ts:201-214`）本就支持传成员 id | 应答函数现成；**缺「在 Lead 页看到成员未决审批」的来源**（`pendingInteractions` 只读当前打开的 `projection.records`），解法见 §4.5 |

### 3.3 对原型 v10.1 的 4 处硬纠偏（重要，决定面板不造假）

1. **「团队预算条」不能画成共享池进度条**：exp 预算是**会话级熔断**（`TEAM_BUDGET_EXCEEDED`），05 §1 明写「预算不是团队共享池」。团队信息块只放 Lead 会话用量（复用现有 `UsageBar` / token 统计）与「成员额度 N/8」，删掉团队共享预算池进度条。
2. **「权限预设 standard = auto」不成立**：壳 `core/workspaces.ts:11-15` 的 `PRESET_AXES` 里 `standard` 实际是 `{sandbox: "workspace-write", approval: "ask"}`，`full` 才是 `approval: "auto"`（但配 `danger-full-access`）。要实现用户确认的「少审批 + 沙箱写」，正确档位是 **`sandbox: "workspace-write"` + `approval: "auto"`**。右栏与 composer 权限选择器应直接呈现双轴当前值（或加一个 `workspace-write + auto` 的明确选项，label 写「工作区可写 · 自动批准」），不再用 `standard` 冒充 auto。切换只针对 Lead 根会话（成员权限由其派生 fence 决定，成员面板上权限只读）。
3. **成员模型支持热切（用户 P-3 拍板，推翻原推荐「只读」）**：用户明确要求成员模型「要实现热切」，与 Lead 保持**同一个面板心智**——右栏对象配置面板与成员会话 composer 的 Provider / 模型档 / 思考强度均可改且双向同步。现状（`measured`）：`POST /model`（`cli/host.py:880` `_post_model`）只查 `state.sessions`，对成员返回 404；但 `MODEL_SELECTION_KEYS` 已含 `reasoning_effort`（`session/host.py:1861`），且 `_run_steps` 在每轮入口捕获局部变量 `provider = env.provider` / `settings = env.settings`（`loop/turn_loop.py:1540-1552`）。据此把热切定义为 **`next_turn` 轮边界热切**，最小内核增量与交互规则如下：
   - **生效语义**：在跑的那一整轮（含轮内所有模型步与工具调用）继续使用旧模型、**不打断在跑模型流与工具**；下一轮 `run_turn` 开始前一次性换上新 `provider` / `model` / `reasoning_effort`。这不是「下一批任务重派新成员才换」（旧 v10.1 文案里的 `nextModel` 是这种静态延迟），而是**同一个存活成员实例的下一轮请求即热切**。
   - **内核最小改动方案**（新 change 候选 `member-model-hot-swap`，本轮不实施；propose 前须按仓库纪律调研 DSH 一手模型切换并立 ADR）：
     1. `select_model`（`session/host.py:884`）把「解析/校验选择键 + 构建 `Provider`」抽成以 `env.settings` 为入参的纯解析函数（现在只借 `handle.settings` 读当前值），供根会话与成员共用；
     2. `_post_model`（`cli/host.py:880`）在 `state.sessions` 未命中时改查 `state.children`：普通 `subagent`（`child.name is None`）仍 404；团队成员校验通过后把结果写入 `child.pending_model`（新增进程内字段），返回与根一致的 `200` + `{"applies": "next_turn"}`，并带上解析后的模型名；失败沿用 `MODEL_UNAVAILABLE` / `INVALID_ARGUMENT` 不落 pending；
     3. `run_session_env`（`loop/turn_loop.py:2069` 起）在循环内每次 `run_turn`（`:2121`）之前检查并消费该成员 `pending_model`：用 `dataclasses.replace(env, provider=sel.provider, settings=replace(env.settings, provider_name=..., model=..., reasoning_effort=..., window=..., reserve=...))` 生成新 `env` 赋给循环局部变量再传给 `run_turn`。因为 `_run_steps` 只在自己的函数栈里持有旧 `env` 引用，替换局部 `env` **完全无并发竞态**。
     - 估计量（`guess`）：源码 60–100 行（含 `SessionEnv`/窗口适配核对），单元与契约测试 120–180 行，单支 PR ≤400 行可容；壳侧只在 W5 团队面板接 `POST /model`（或 W1 后单独一支小壳 PR，约 25–45 行）。
   - **代价与边界（必须写进 ADR）**：
     - 生效粒度是**轮（turn）不是步（step）**：想立刻换掉当前正在卡死的轮次，仍须先取消该轮（`cancel`），热切本身不抢占。
     - 与 tiering 静态绑档的关系：`exp-model-tiering` 的「preset 静态快照」只保留在**派生默认值**层；热切是**实例级运行覆盖**（不改 `[team.presets.*].model` 模板、不影响后续新派生的同角色实例，也不允许模型自己通过工具参数传 `model`——`TeamSpawnArgs` 与工具 schema 都不加 `model`）。这是给 tiering 开的唯一人工覆盖口子，须新 ADR 显式登记并写明代价。
     - 上下文窗口与预算：换模型若伴随 `window`/`reserve` 变化，随 `pending_model` 一并替换并在下一轮装配前走既有窗口预算检查（`CONTEXT_WINDOW_EXCEEDED` 逻辑不变）；下一轮 `model/request` 事件会落真实模型，因此壳端 `currentSelection(records)`、composer 与右栏标签自动一致，不引入第二份持久真相。token 计费按新模型实际请求记。
     - 跨重启：成员实例与 `pending_model` 一样**不跨重启**（与 D-5/D-8「roster 进程内」一致）。若卡 4 之后支持跨进程/结束后从成员日志恢复续聊，恢复时的初始模型优先级写死为：**成员日志最后一条 `model/request` 的实际模型 > preset 当前默认档**。
   - **壳交互（原型 v10.2 已按此演示）**：右栏对象面板改 Provider / 模型档 / 思考强度时——成员未在跑轮次则立即写入实例目标模型并同步成员会话 composer；成员运行中则选择器与 composer 立即回显目标值并打「热切·下轮」标签、同时在脚注标明「当前轮仍用旧模型 X」，下一轮请求开始后角标消除、实际生效。切回 Lead 会话时 composer 自动回到 Lead 自己的模型（`currentSelection`），不会把成员热切误写到 Lead 头上。
4. **成员会话不进左树、但右栏保留原有文件/变更等页签**：右栏 tabs 改为 `[团队（固定首 tab，不可关）] + 原 [文件][代码变更][工件][工具详情]`，而不是删掉原有 4 个页签——用户点开成员看了代码改动，仍要在右栏看文件和 diff。「瘦身为 3 块」指**团队 tab 内部**只有三块。`RightRailTab` 在 `runtime/prefs.ts` 加 `"team"`（仅 Team 会话可选/默认）。

---

## 4. 各区域交互契约

### 4.1 双入口与左栏（D-3 壳层部分；主体归 W5 挂起）

- **DSH 入口**：普通会话行开启 Team 开关（宿主会话的 Team 开关语义沿用内核，壳只发既有配置/请求）。开启后该会话即 Lead，拥有独立 roster / Inbox / 本队视图。
- **TRAE 入口**：左栏点**项目（工作区）标题** → 打开该项目「默认团队助理」根会话。过渡与终态：
  - 终态（W5 内核 `team-default-lead-pointer` 合入后）：读宿主项目/工作区元数据指针，指针失效按 05 D-3 回退（项目内 team-enabled 最近根会话，否则新建命名「团队助理」）。
  - 过渡期（壳先行时，仅可选）：指针存壳 `runtime/prefs.ts` 的 `Record<workspacePath, sessionId>`，打开前校验 `sessionId` 仍在 `GET /sessions` 且 `status !== "ended"`，否则按同一回退规则新建；后端指针上线后此缓存只作本地记忆不持久当真源（避免双写冲突，建议 W5 直接等内核指针）。
- 右键或会话菜单提供「设为项目团队助理」（改同一指针），避免点标题多出一个会话却不可控。

### 4.2 右上列表图标与简略浮层（W5 主体；W0 仅做回执纠偏）

- 用图标按钮（`list` 图标，`data-testid="session-brief-toggle"`）替换 `SessionHeader` 里 `SubagentDirectory` 的文字胶囊「子代理（N）」；右栏 panel 开关图标保留原样。
- 点开浮层（DSH 风 `#briefPop`）：① 环境行（工作区目录 / sandbox + approval 双轴）；② 团队成员区（按 `status` 排序 running > idle > ended，每行：状态点 + 成员名 `name` + preset + 状态文案；普通子代理不混入，若当前会话有普通子代理，折叠到底部一行「普通子代理 M 个」折叠入口）；③ 底部按钮「展开右侧面板」→ `openRightRail`（扩到 `"team"` 页签）并收起浮层。
- 点成员行：`selectSession(member.session_id)` 切主区到成员会话（不进左树），收起浮层；右栏保持当前 Lead 的团队视图（切主区到成员时右栏团队 tab 可以仍显示其所属 Lead 的团队信息——规则：**右栏团队 tab 绑定「最近一个非成员 Lead 会话」或当前会话所属根 Lead**，成员视图下右栏不消失，方便对照）。

### 4.3 右栏团队 tab 三块（W5 主体；数据分协议 2 前后两态）

1. **可折叠团队信息**：折叠状态按会话存 prefs。展开含：Team 开关态、Lead 的 `sandbox` / `approval` 双轴切换（走 `switchPermission`，`next_turn`）、成员数 `N/8`、Lead 会话用量条（非共享预算池）、S3-B 后的 Lead 分流三档显示（运行时改档需配置端点；无端点前只读展示）。
2. **单行「模型 + 强度」紧凑条**（2026-12-27 批注修订：由底部大面板改为上移到团队信息下方、任务列表上方的一整行，只保留模型下拉与低/中/高强度下拉菜单）：目标**跟随当前主会话对象**——在 Lead 会话改 Lead（`next_turn`），切进成员会话自动显示并可热切该成员模型与强度（`member-model-hot-swap`），与成员会话 composer 同步；**不放常驻「切换对象」下拉行，不单独占 Provider 行，底部不再保留大「Lead 配置」块**。
3. **任务列表与对应执行状态**（顶部 segmented：`本队` / `本项目`）：
   - **协议 2（`task/changed`）未落地前**：列表就是「本队成员与执行卡」——由 §3.1 推导出的成员列表渲染：成员名、preset、`status`（running / idle / ended 三态点 + 文案）、`turns`（`/sessions` 已返回）与首轮任务摘要（`team_spawn.args.task` 截断 80 字，点击展开）。`本项目` 页签此时只读聚合**同工作区内已知根会话派生的成员卡**并标 `按会话派生`，不做假 DAG、不画 `dependsOn`。
   - **协议 2 落地后**：本队 = `task/changed` fold 出的账本任务卡（`status` 七态、`dependsOn`、`assignee`、attempt 失败原因），成员卡降为任务卡展开的执行实例；`本项目` 用内核 Step 4 的项目级只读聚合投影（带 `originSessionId` 归属标签）。跨日志扫描在宿主侧做，壳一次只读查询拿聚合结果，不在浏览器里逐份扫几十份根日志。
（原底部第 3 块「对象配置面板」已按批注撤除并折叠为上述第 2 块单行条。）

### 4.4 成员会话主区视图与 composer 状态机

主区切到成员会话时，顶部提供「← 返回 Lead」（`parent_session_id` 直接 `selectSession`），显示成员名/preset/状态胶囊。

composer 三态（成员身份按 §3.1 判定）：

| 成员情形 | composer 态 | 动作与提示 |
| --- | --- | --- |
| 运行中成员（`running`）或轮边界空闲成员（`idle`，仍在 `children`） | **可用**（W0+W1 豁免或 W5 后） | 调现有 `sendMessage`（内部 `requestSendMessage` 已传当前 `sessionId`）。`queued=true` → 乐观气泡带 `queued` 标记（现有 `pending` 机制已支持），文案「已排队，本轮收尾后注入」；`queued=false` → 乐观气泡在轮边界注入的 `user/message` 到达时由 `reconcilePending` 收口。429 `SESSION_BUSY` → `composerError` 显示「成员收件箱已满（64 条），请稍后再发」（替换现在写死的「上一条还在跑」，`app.ts:972-974`），保留草稿不清空。400 → 提示 `INVALID_ARGUMENT` 原文。placeholder 写明「在轮边界注入，不打断当前工具」 |
| 已结束成员（`ended`），卡 4 未合入 | **禁用** | 提示「成员已结束；续聊能力随 S3-C1（卡 4）开放」。历史照常完整回放 |
| 已结束成员，卡 4 合入后 | **可用（走成员 resume）** | 按 06 卡 4 P11：发消息发成员 resume / 成员消息请求（非根 resume），`app.ts:1143-1145` 放开 depth>0 拦截仅限团队归属成员；若收到 `409 SESSION_READ_ONLY`（`reason: "lead_unavailable"`）→ 转只读态并显示「Lead 已不在运行，成员会话仅可查看」，不再发第二次请求（卡 4 P12） |
| 普通子代理（非 `team_spawn` 派生，任意状态） | **恒只读** | 保持 `childReadOnly` 现状 |

另外两处既有行为必须保留不动：① 成员发消息不触发 `generateSessionTitle`（`app.ts:962` 已只对 `shellCreatedSessions` 触发）；② 已结束成员自动只读回放分支（`app.ts:346-358`）不删，卡 4 改的是用户**主动发消息续聊**，不是打开页面就自动 resume（避免无意义模型调用）。

### 4.5 审批与问题卡：auto 少弹卡 + S3-A 后的成员审批投影

- **常态（auto）**：`approval="auto"` + `sandbox="workspace-write"` 下，沙箱内写直接放行、越界写 `DENIED_BY_FENCE` 直接回模型改道不弹卡；Lead 的 `exit_plan_mode` 等仍走根会话现有审批/交互组（不改）。
- **S3-B 问题上人**：Lead 用自己的 `ask_user` 上人，问题事件在根日志 → 现有问题卡与 `requestAnswer` **零改动**承接。
- **S3-A 成员审批卡（需拍板 P-2）**：`requestApproval` 已能传成员 `session_id`，问题只在「人在 Lead 页看不到成员日志里的 `approval/request`」。两案：
  - **A 案（纯壳，零内核改动）**：Lead 页打开且 Team 开启时，对 `status === "running"` 的本队成员做 HTTP 轮询 `GET /sessions/{member}/history/events?from=<lastSeq>`（不占用 SSE `MAX_STREAMS`），用 `pendingInteractions(memberRecords)` 抽出未决审批，再按成员结束/超时过滤。缺点：8 个成员各要维护增量游标和请求（最坏 8 路并发轮询），且已结束/超时审批的清理由壳推断。
  - **B 案（推荐，小内核只读端点 + 壳纯投影）**：随 S3-A（或紧跟一支小 PR）增加只读 `GET /sessions/{root}/pending-interactions`，从宿主内存态直接汇总「Lead 自身未决 + 该根会话名下运行中成员未决 approvals」，每项带 `{session_id, tool_call_id, name, arguments}`；**不写日志、不新增 durable 事件、不改词表和协议版本、不占 SSE 名额**。壳把请求挂在现有 `loadSessions` 轮询里（一次 HTTP 拿全），卡片用紧凑单行 `.appr-mini`：`<成员名> · <工具名> · <摘要参数> [批准] [拒绝]`，点击才展开参数；同屏只展开队首一张，其余折叠计数。用户裁决后调 `requestApproval(item.session_id, item.tool_call_id, decision)` 并把该项本地收成一条灰字单行（`已批准 builder 的 write`），下一轮服务端未决列表已无该项则清掉。Lead 永不代批。
  - 预估：B 案内核约 20–35 行源码 `guess`（不改事件），壳约 90–150 行 `guess`（含 CSS 与 store）。

### 4.6 S3-D 引用回复与追问定位（严格对齐 06 卡 5，壳支 Q-2）

- 显隐条件：`/health.features` 含 `"quote"`（不看 `protocol` bump，因 S3-D 保持 `protocol: 1`）且当前会话是根会话（`depth === 0`）。
- 引用入口：只在**已定稿、非摘要的 `model/response` 行**显示引用按钮；流式行、快照基线行、摘要行、只读子会话行一律不给（卡 5 原口径）。
- 交互：点击 → composer 顶部出现引用条（可删）；发送 body 只传 `quote_seq`（不传客户端拼的 text/digest），服务端回 400 `QUOTE_TARGET_NOT_FOUND` / `QUOTE_TARGET_NOT_QUOTABLE` 时在 composer 上方提示并允许取消引用重发；气泡内引用块点击滚动定位到同会话 `seq` 行并高亮。
- 追问定位：无引用时不自动猜别的会话——只在当前会话续聊；若 UI 提供弱候选（标题/最近活跃），多条候选必弹选择条让人选（对应 05 §3.7「歧义必问」）。

### 4.7 协议 2 与未知 durable 事件兼容（落实 05 §3.1 裁决 2）

- 已实测安全面：`reduce.ts:14-26` 收所有 durable 类型进 `records` 并按 seq 去重；`transcript.ts:469-477` 的 `default` 分支只把 `error/` 前缀画成错误行，**`task/changed` 会被静默忽略、不会画成垃圾气泡**（measured）。
- 计数日志落点（05 §3.1 裁决 2 交由 design 定）：定在**壳侧纯函数模块**——在 `core/transcript.ts` 的 `default` 分支（或独立 `core/known-events.ts` 白名单集合）对词表外类型聚合计数 `console.warn("[minihns-shell] unknown durable events", { type, count })`（同 type 只打首次 + 计数变化节流，不刷屏、不抛错、不影响 `lastSeq` 游标推进）。配一条 vitest：喂 `task/changed` 记录，断言 `reduce` 游标推进、`transcript` 不产异常行、`console.warn` 被调用 1 次。

---

## 5. 卡 3 已合入后正在发生的壳污染（支撑 §8 P-1 的事实）

#219 合入后，成员每轮收尾都会往 Lead 的 Inbox 投一条短回执，Lead 被唤醒开新轮时在 **Lead 自己的日志**落一条 `user/message`（`source.kind="agent"`，`turn_loop.py:2121-2128` 写 `message_source`）。而当前壳：

1. `shell/src/core/transcript.ts:237-252` 对 `user/message` 只排除字符串 `INJECTED_SOURCES` 和 `typed.kind === "goal"`，`kind === "agent"` 直接落到 `kind: "message"`（用户气泡，measured）；
2. `shell/src/core/interactions.ts:36-44` 的 `isHumanInput` 只排除 `kind === "goal"`，`kind === "agent"` 返回 `true`，被当成「新的人类输入开新交互」（measured）。

**后果（`inferred`，由上述两行代码直接推出）**：只要 #219 一跑，Lead 对话页就会不断弹出「用户发言气泡」（内容其实是 `成员 builder 第 N 轮收尾…`）并把交互统计拆成一段段假的人类交互。同理，`transcript.ts` 修掉后 `interactions.ts` 也必须同步改，否则容器边界仍错。这是建议立即豁免 W0 的直接理由。

---

## 6. 分波次落地计划（W0+W1 已豁免但本轮仅做原型；W2/W3 已规划解冻；W4 待 P-2；W5 严格挂起；热切内核另立 change）

| 波次 | 内容与目标 | 内核依赖 | UI 闸门状态 | 改动白名单 | 行数估计（`guess`） |
| --- | --- | --- | --- | --- | --- |
| **W0 回执与身份纠偏** | ①`source.kind="agent"` 不当人话（`isHumanInput` false），且**不单独显式渲染回执条/回执折叠组**——转译为成员任务 live 胶囊（实时状态点、点开右栏对应任务子会话 chat tab），Lead 汇总仅以普通 `assistant` 消息气泡呈现；②`SessionEntry` 补 `parent_tool_call_id` + `team_spawn` 映射缓存（区分成员/普通子代理）；③子会话 `/events` 收到 `stream/end` 后按 `lastSeq` 增量补 `/history/events` 尾并刷新 `loadSessions`；④未知 durable 事件计数日志（§4.7） | 无（纯壳） | **P-1 已豁免**（本轮只出原型，暂不改壳代码） | `shell/src/core/interactions.ts`、`transcript.ts`、`runtime/types.ts`、`stores/app.ts`、`core/pending.ts`（若回执组复用行类型）、新增 `core/team-members.ts` + 对应 `shell/tests/` | 源码 80–130、测试 100–150 |
| **W1 运行中成员对话打通** | `Composer` 的 `childReadOnly` 改为「`depth>0` 且非团队成员、或已结束成员」才恒只读；运行/idle 团队成员 composer 可用；429 文案区分「收件箱满」；成员消息不生成标题（已具备） | #219 已合入 | **P-1 已豁免**（本轮只出原型，暂不改壳代码） | `shell/src/components/Composer.tsx`、`stores/app.ts`、`shell/tests/stores/`（发消息与 429）与组件测试 | 源码 25–50、测试 60–100 |
| **W2 已结束成员续聊（卡 4）** | `app.ts:1143-1145` 放开团队成员 `resumeSession` 走成员语义；W1 composer 状态表第 3 行接入（P11/P12）；不动打开时自动只读回放 | 卡 4 PR2 | **已解冻**（06 卡 4 明写，可独立小 PR） | 06 卡 4 白名单：`stores/app.ts`、`shell/tests/stores/resume.test.ts`（design 时核 `Composer.tsx` 是否需补白名单一行） | 源码 15–35、测试 50–90（已含于卡 4 或独立计） |
| **W3 引用回复壳支（卡 5 Q-2）** | composer 引用条、气泡引用块与 `seq` 跳转、`features` 含 `"quote"` 且 `depth===0` 的入口显隐、Q8–Q9 | 卡 5 Q-1（`change/lead-quote-reply`） | 卡 5 规划内壳支（随 Q-1 后排期） | `change/lead-quote-reply-shell`：Composer、气泡/MessageActions、`controller.ts` 类型、测试 | 源码 60–100、测试 60–100（06 卡 5 原值） |
| **W4 成员审批可见（S3-A 后）** | 若 P-2 选 B：只读聚合端点消费 + `.appr-mini` 紧凑审批卡 + 裁决后本地收单行；若选 A：成员 `history` 增量轮询 | 卡 1 S3-A | **需拍板是否单独豁免**，否则并入 W5 | 壳：`controller.ts`、`core/pending.ts`、审批卡组、`stores/app.ts`；B 案内核：`cli/host.py` + `session/host.py` 只读汇总 | 壳 90–150 / B 案内核 20–35 |
| **W5 Step 4 壳主体** | 右上 DSH 列表图标 + 简略浮层替换文字胶囊；右栏固定「团队」首 tab 三块（§3.3 修正版，含成员热切入口与右栏/对象面板同步）；双入口与项目默认助理指针接线；`task/changed` 任务 DAG 与本队/本项目看板（接内核聚合投影） | 协议 2 账本 + `team-default-lead-pointer`（内核） | **严格挂起**（12-21 裁决，不作 Step 1–3 阻塞条件） | `RightRail.tsx`、`SubagentDirectory.tsx`（或替换组件）、`SessionHeader`/`SessionSidebar`、`runtime/prefs.ts`、`core/reduce.ts`/`core/ledger.ts` 新投影、测试 | 拆 3 支小 PR（浮层+入口 / 右栏三块 / 账本看板），各 ≤400 行 |

**W0–W4 验收判据（钉值，propose/开工时进各自 tasks）**：

- **W0**：喂含 3 条 `source.kind="agent"` `user/message` 与 1 条真人 `user/message` 的序列，`deriveInteractions`（`interactions.ts:82`）只产出 **1 个人类交互起点**（另 3 条不计新交互）；`transcript` 行里真人消息仍为 `kind: "message"` 恰好 1 条，agent 消息不产 `kind: "message"`。普通子代理（其 `parent_tool_call_id` 对应 `name==="subagent"` 的 `tool/call`）在 `team-members` 映射结果里为 `false`，`team_spawn` 派生的为 `true` 且 `name/preset` 与 args 逐字相等。`task/changed` 注入后 `lastSeq` 前进且无 error 行、`console.warn` 计数调用恰好 1 次。子会话 `stream/end` 后调用一次 `from=lastSeq` 的 `/history/events`，`projection.records` 无重复 `seq`。
- **W1**：`status==="running"` 或 `"idle"` 的团队成员会话里 `composerEnabled === true`；mock `POST /messages` 回 202 `queued=true` 时返回 `"queued"` 且乐观项带 `queued`；回 429 `SESSION_BUSY` 时 `composerError` 含「收件箱已满」且 draft 不变；`status==="ended"` 成员（W2 前）与普通子代理 `composerEnabled === false`；全程对成员 POST `/messages` 的请求 URL 含成员 `session_id` 且不含 `/resume`。
- **W2**：直接按 06 卡 4 P11 / P12 / P13（vitest + `tsc --noEmit` 退出码 0）。

---

## 7. 与 Step 0–4 排期的衔接（一句话版）

- **当前阶段交付物（用户 P-1 限定）**：W0+W1 虽已获豁免，但**本轮只落 UI 原型 v10.3**（已覆盖发布到固定应用 `app_17mme3agdne`），不写 `shell/src` 代码、不阻塞 Step 0 / Step 1 内核排期；若后续用户决定把 W0+W1 落成工程代码，则是 ≤2 支纯壳小 PR，白名单与判据已备（§6 表、§6 判据）。
- **成员热切内核依赖**：`member-model-hot-swap` 是独立小内核 change（§3.3 第 3 条），需单独立项（走 ADR 收窄 tiering 静态绑档 + DSH 一手调研），排在 Step 1/2 之外或与卡 4 同批由人排期；它的壳面板消费归 W5（或届时单独豁免小 PR）。
- **Step 1/2（账本 + 调度器）期间**：壳侧不做任务 DAG 看板，最多在 W5 前保持 W0/W1 的小壳可用，避免给 Step 1 加 UI 阻塞项。
- **UI 闸门何时解**：按 05 D-3 / §3.2 已裁决口径——壳不稳只阻塞 exp→`main`，不阻塞 exp 内部；W5 的具体开工日由用户在 Step 1–2 落地后再放行。

---

## 8. 拍板记录（2026-12-27 用户裁决，已定）

| # | 议题 | 用户裁决 | 落地去向 |
| --- | --- | --- | --- |
| 附 | 「#219 合入后壳有两个现实」（回执被当用户气泡 / 成员能发消息但语义易误导） | **不当人话不变**（`source.kind="agent"` `isHumanInput` false、不开人类交互）；前端呈现按 12-27 批注改为**不显式显示回执条**，学 TRAE 做成成员任务 live 胶囊 + Lead 普通消息气泡；运行/idle 成员 composer 可发，忙时轮末注入不打断、429 提示收件箱满 | 原型 v10.3 已实现并通过本地断言；壳工程对应 W0 / W1（已豁免但暂缓写码） |
| **P-1** | 是否豁免 W0+W1 两个纯壳小 PR | **豁免，但目前只设计 UI 原型**：不写 `shell/src` 代码，本轮交付原型 | 原型 v10.2 已交付；W0/W1 工程 PR 待用户后续发话再开工 |
| **P-2** | S3-A 后成员审批跨会话数据源（A 壳轮询成员历史 vs B 只读聚合端点） | 本轮未单独点名。原型只画统一的 `.appr-mini` 紧凑审批投影与首屏 0 种子卡，**不把数据源选择画进 UI**；内核/壳实施前再定（07 仍建议 B：只占一次内存汇总查询、不占 SSE 流名额、不在壳里维护 8 份游标） | W4（未排期） |
| **P-3** | 右栏成员模型口径 | **推翻「只读」推荐，要求实现热切**（Provider / 模型档 / 思考强度在右栏与成员会话 composer 双向同步，下一轮轮边界生效、不打断当前轮） | 原型 v10.2 已实现热切交互与轮末应用演示；内核增量 `member-model-hot-swap` 与 ADR 待立项（§3.3 第 3 条），壳正式面板归 W5 |
| **P-4** | 右栏页签、权限双轴与预算条口径 | **确认先这样做**：右栏保留「团队」固定首 tab + 原文件/代码变更/工件/工具页签；权限按双轴显示 `workspace-write + auto`（不拿 `standard` 冒充 auto）；预算只画 Lead 用量（无团队共享池进度条） | 原型 v10.2 已落实；壳工程归 W5（权限双轴表达也适用于 W0 composer 标签后续顺手对齐，但本轮不改壳代码） |
| **批注 R-UI（2026-12-27 截图批注 5 处 + 2 确认）** | ①左上 logo 换回圆盘形红色点阵圆标（5×5 点阵按圆裁切、点色 `#c87762`，与用户给定原图一致）；②日程卡扁平化压缩为单行（保留改期/去日程/撤销）；③去显式回执条 → TRAE 式成员任务 live 胶囊 + Lead 普通气泡；④去掉 Lead 与成员两侧「试试对…」快捷胶囊；⑤底部 Lead 配置撤除，上移为「团队信息 → 单行模型+强度 → 任务列表」 | 两条连带确认均为「是的」：成员侧快捷胶囊一并去掉；右栏单行模型+强度自动跟随当前会话对象（Lead/成员），无常驻切换对象与独立 Provider 行 | 原型 v10.3 已落实、全流程断言通过并覆盖发布到固定应用；仍只改原型、未写 `shell/src` |
| **批注 R-UI-2（2026-12-27 圈注取消 4 处）** | ①右栏任务会话 tab 头部去掉模型标签（只留成员名 · 角色 + 状态）；②成员任务 live 胶囊去掉模型名（只留成员名 + 状态）；③提问卡去掉顶部「团队助理 · 请你拍板 / ask_user · 挂起等你回复」头部栏（直接从问题标题开始） | 仅删展示元信息，提问、选项、回答唤醒与模型热切功能均保留 | 原型 v10.3 已落实并覆盖发布到固定应用 |
| **批注 R-UI-3（2026-12-27 确认 2 处）** | ①顶栏会话标题旁的工作区名称标签（`统一工作台 MVP` `.vh-sub`）取消（左栏工作区分组保留）；②右栏单行条中的强度「低/中/高」分段按钮改为紧凑下拉菜单（`低`/`中`/`高`），与模型下拉同一行，成员 `next_turn` 热切行为不变 | 用户先确认对齐再改，两条均按复述原样落地 | 原型 v10.3 已落实并覆盖发布到固定应用 |
| **批注 R-UI-4（2026-12-27 日程助手批注 + 全局对话无头像）** | ①**所有类型对话**的 agent 消息气泡上方一律不放头像与名称行（只凭会话标题识别对话对象；覆盖 Lead/成员会话、任务子会话 tab、日程助手、独立页 mini 助手 AI 侧栏；各面板自身标题栏保留）；②日程助手顶栏只留「日程助手」标题与右栏开关图标，去副标题与「日程窗口已打开」状态字，开场白精简为「告诉我安排就行，改完右侧日程窗口同步更新。」（3 个建议胶囊保留），同步成功提示精简为「✓ 已同步日程」；③修复日程视图点击主区/右栏面板开关或关闭按钮后 `handleV10Click` 走 `renderMainKeepPos → renderSessionMain` 把 `#main` 重画成 Lead 会话的 bug（`state.view` 仍为 `schedule`，`renderMainKeepPos` 无条件刷会话视图） | 用户明确强调「其他类型的对话也不需要气泡上方的头像跟名字，用户心智只需要会话标题就知道在跟谁对话」并确认开工 | 原型已落实（`toggle-rail`/`close-rail` 在 `view==='schedule'` 分支内改调 `renderScheduleMain + renderRail` 并 `return true`），全量断言与连续开合回归通过并覆盖发布到固定应用 |
| **批注 R-UI-5（2026-12-27 边距/图标对齐 DSH + 三栏拖拽调宽）** | ①中栏顶栏左侧内边距对齐 DSH `ConversationRoot .header` 的 **20px**（此前无 padding 导致标题贴分界线）；图标席位统一 **28×28px、图标 15×15px、间距 8px、透明底**，激活态用浅底（`rgba(255,255,255,.07)`）而非深灰块；右上列表图标改为清晰的 bullet-list 线性图标；按 DSH `ExpandButton` 语义，右栏开着时主区右上角不再重复放 `[▥]`（由右栏顶条右端自己的收起按钮承担，右栏收起后主区才出现展开按钮）。②composer 模型下拉去掉前置 `✦`（sparkle）图标，对齐 DSH `ModelSelect .trigger`（28px 高、padding `0 6px 0 8px`、gap 4px、字重 400 的纯文字+chevron 触发器）。③左中右三栏支持鼠标拖动调宽：左右分界线各有一条 **8px 宽透明命中带**（`col-resize`，平时隐形、悬停/拖动显示浅蓝细线），Pointer Capture + rAF 节流实时写 CSS 变量（拖动中关闭列宽过渡）；双击把手恢复默认 | 用户授权「具体最窄最宽你参照着来设计」，参数取自本机官方安装包 `/Applications/DeepSeek Harness.app`（0.3.0-rc.5）`ui-layout/columns.ts` 与 `AppFrame.module.css` 源码并做原型适配 | 左栏默认 **264px**、拖拽范围 **224–380px**（DSH 原值 min 264 / max 420 / default 280）；右栏最小 **360px**、最大 **min(760px, 视口宽 − 左栏宽 − 中栏保底 480px)**（DSH 原值 `RIGHTBAR_MIN=300`、`CENTER_MIN=400`、`RIGHTBAR_MAX_RATIO=0.7`），未拖时沿用各页签默认（424 / 560 / 620），拖过后跨页签保持自定义宽；中栏保底 **480px**，侧栏收起或右栏全屏铺满时自动隐藏对应拖拽手柄；已用真实鼠标拖拽断言验证并覆盖发布 |
| **批注 R-UI-6（2026-12-27 两张图 3 处 + 滚动条）** | ①trace 折叠行的步数与耗时元信息（`.d-meta`，如 `7 步 · 12.6s` / `4 步 · 3.8s`）**一律点开才展示**，收起时只显示箭头 + 摘要标题。②底部 `.usage-bar` **只保留统计数据**（轮数、步数、tok/s、token 量、缓存命中率、上下文占用百分比），去掉右侧 `Lead 会话 · 成员进展实时同步到任务胶囊`、工作区名、成员排队说明等非统计文字。③修复点击侧栏收起按钮后「连主会话都没了」：根因是 `.app.side-collapsed` 下 `.sidebar` 被 `display:none` 移出网格，而三栏未显式声明 `grid-column`，`#main` 经 auto-placement 落进 `0px` 宽的第 1 条轨道；现对齐 DSH 给 `#sidebar/#main/#rail` 显式绑定 `grid-column: 1/2/3`，收起后只隐藏左栏，主会话铺满剩余宽度，左上角保留 28×28 的展开按钮可点击恢复。④主会话滚动容器 `.conv-scroll` 滚动条宽度设为 **4px**（减半），轨道常态与 `:hover` 均透明无背景，滑块 hover 不改变背景色 | 用户明确要求且已指出收起 bug 现象 | 原型已落实；Playwright 真实点击验证左栏收起/重开（右栏开与关两种状态）、trace 收起↔展开、三类会话底部统计纯净度、滚动条伪类与滚轮滚动，三套回归全绿并覆盖发布 |
| **批注 R-UI-7（2026-12-27 右上 ≡ 面板遮挡主会话）** | 点右上 `≡` 弹出的会话概览面板（`#briefPop`）原先以 `position:fixed` 直接浮在正文上方，实测在 1440 窗口下横向盖住 `.conv-inner` 178–326px。对照 DSH 一手源码（`ui-session-panel/SessionPanel.module.css`、`visibility.ts` 与 `ui-conversation/ConversationRoot.module.css` 的 `--dsh-chat-end-reserve`）改为 **docked 停靠留白**：①面板锚定主区右上（右缘距 `#main` 右缘 8px、顶边在会话标题栏下 12px），宽度 320px（中栏 <980px 时 280px），最大高度止于 `.composer-wrap` 上方 16px，超出在面板内部滚动；②按 DSH end-reserve 公式计算右端内边距（`R = 面板宽 + 8 + 40`），给 `.conv-scroll` 与 `.composer-wrap` 同步设置 `padding-right`（挂在 `#main.brief-docked` 的 `--brief-pr` 变量上，主会话局部重绘不丢状态），正文列与输入框/统计条**整体左移让出右侧沟槽**，正文右缘与面板左缘恒保持 ≥40px 净距，与面板重叠面积恒为 0；中栏足够宽（如右栏关闭、正文 760px 可完整保留）时不压缩正文宽度只左移；③交互对齐 DSH docked：面板开着时可正常点击/复制正文（点正文外部不误关面板），再点 `≡` 或按 Esc 关闭并立即恢复正文居中，点面板内成员/任务/展开右侧面板条目后关闭并执行原跳转；窗口缩放、三栏拖拽、右栏开关、左栏收起均有 ResizeObserver 自动同步避让 | 用户要求「要跟 dsh 一样，点这里不遮挡主会话区内容」 | 原型已落实；Playwright 在 1440/1728/1200 三档分辨率（右栏开/关、左栏收起、普通会话）验证重叠面积全为 0、净距 40px、正文点击不拦截、关闭复位准确，连同既有四套回归全绿后覆盖发布 |
| **批注 R-UI-8（2026-12-27 概览面板与右栏互斥三态，取代 R-UI-7 的 end-reserve 算法）** | 用户拍板 `≡` 会话概览面板的本质逻辑是「右栏不在时占据右栏，展开右栏则被顶掉，右栏已在时可遮挡主会话」，撤掉 R-UI-7 的右 padding 平移方案，改为三态：①**右栏未开时点 `≡`**（`rightOpen=false, briefPopOpen=true`）：概览直接渲染进右栏容器 `#rail`（`data-brief-rail="1"`，占满右栏网格轨道，默认宽 424px、自定义宽度与右侧拖拽把手照常可用），顶栏显示「会话概览」+ 右侧 `≡`（收起）/`▯`（展开右栏）图标，正文区正常变窄居中，**不被遮挡**；②**展开右栏时**：无论是点主区或面板顶部的 `▯` 还是面板底部「展开右侧面板」，只要 `rightOpen` 变为 `true` 且 `#rail` 处于 `briefRail` 态，`renderRail` 自动把 `briefPopOpen` 置 `false` 顶掉概览，恢复正常右栏（团队等页签）；③**右栏开着时再点 `≡`**：`#briefPop` 以 **overlay 浮层**（宽 330px、贴主区右上 `right` 对齐主区右缘内缩 8px、标题栏下 8px）直接**盖在主会话上方**（不改变主区宽度、不影响正常右栏），点面板外部、`Esc`、再点 `≡` 或点面板内条目后关闭。三态互斥切换由 `renderRail()` 与 `syncBriefPop()` 统一收敛 | 用户明确给出互斥三态规则并附 DSH 右列参考图 | 原型已落实；Playwright 连续链路断言「关右栏 → 点 ≡ 顶右栏（424px，正文 0 遮挡）→ 展开右栏顶掉（含底部按钮与主区 ▯ 两条路径）→ 再点 ≡ 浮层遮挡主区（横向重叠 314px、主宽不变）」，外加外部点击/Esc/成员跳转用例，连同五套回归全绿后覆盖发布 |
| **批注 R-UI-9（2026-12-27 概览面板与右栏彻底解耦，修正 R-UI-8 混入 `#rail` 的做法）** | 用户纠正 R-UI-8「点 `≡` 打开了右侧栏 / 跟右栏混在一起」不对，要求面板与右栏容器完全分离，仅按右栏开关状态决定三种表现：①面板**始终是独立的 `#briefPop`**，不再渲染进 `#rail`，也不改 `state.rightOpen`；②**右栏未开时点 `≡`**：右栏保持关闭（`#rail` 仍 `hidden`、`rightOpen` 仍为 `false`、无 `rail-open` 类），由 `.app.brief-slot` 单独让出第 3 网格轨（宽 424px），`#briefPop` 作为 fixed 全高右列面板（`data-bp-mode="slot"`，自带「会话概览」标题栏与右侧 `≡`/`▯` 按钮）贴在右端，主会话收窄不被遮挡；③**打开原有右栏自动收回面板**：`renderRail` 检测到 `rightOpen` 由 `false → true`（`rail.dataset.wasOpen` 判断）自动置 `briefPopOpen=false` 并隐藏 `#briefPop`（覆盖点 `▯`、面板底部「展开右侧面板」、任务胶囊开右栏 tab 等一切开右栏路径）；④**右栏开着时点 `≡`**：`#briefPop` 以 `330px` overlay（`data-bp-mode="overlay"`）直接盖在主会话上方，不动主区宽度和右栏，点外部/`Esc`/再点 `≡` 关闭 | 用户明确澄清「打开原有的右边栏会自动收回该面板…而不是跟右侧栏混在一起」 | 原型已回退干净基线后重做解耦实现；Playwright 断言点 `≡` 后 `rightOpen===false`、`#rail.hidden===true`、`rail.innerHTML===""`、面板不在 `#rail` 内；三条开右栏路径均自动收回；overlay 盖主会话且外部点击/Esc 可关；连同五套回归全绿后覆盖发布 |
| **批注 R-UI-10（2026-12-27 还原 `≡` 单按钮开关职责与 DSH 圆角卡形态，修正 R-UI-9 的双顶栏/侧栏化外观）** | 用户圈主区顶栏 `≡` 指出「把按钮功能还原回来」。对照 DSH `SessionPanelToggle.tsx` / `SessionPanel.module.css`（`.panel` 为 `border-radius:lg` 的圆角悬浮卡、无自带标题栏，`≡ ··· ▯` 属于会话顶栏最右端同一行），修正 R-UI-9 在右端另造「会话概览」标题栏（重复 `≡`/`▯`）、`border-left` 竖线和 100vh 通高列、把主区 `≡` 挤离窗口右缘的问题：①**页面上始终只有主区顶栏那一枚 `≡`** 作为开关（`#briefPop` 内不放 `≡` 或标题栏），再次点击 `≡` 即关闭；②面板始终是 **320/330px 圆角悬浮卡**（`briefPopHtml()` 原内容），不再有侧栏竖线与整列背景；③**右栏未开（`rightOpen=false`）**：`#main` 保持通栏（右缘贴窗口右，无 `rail-open`/`brief-slot`），`≡` 位于窗口右上角卡片正上方，卡片以 `top=顶栏底+12`、`right` 距窗口右 8px 停靠右槽，正文列 `.conv-scroll` 与 `.composer-wrap` 按 DSH end-reserve 公式设 `--brief-pr`（1440 下 344px，正文右缘 1072 < 卡左 1112，留 40px 净距）左移让位不遮挡；④**打开原有右栏（`rightOpen` false→true）**自动收回卡片（沿用 `renderRail` 的 `wasOpen` 守卫）；⑤**右栏已开时点 `≡`** 出 330px overlay 圆角卡直接盖在主会话上方，再点 `≡`/点外部/`Esc` 关闭 | 用户圈选主区 `≡` 要求还原按钮功能；DSH 一手源码与参考图 `6be1da2b`/`38c46719` | Playwright 断言可见 `≡` 恒为 1 枚且位于主区顶栏右上（right≥1360）、卡片圆角 12px 且在按钮下方、正文与 composer 均与卡片零重叠、再点 `≡` 即关、开右栏自动收回、overlay 遮挡与开关正常；连同五套回归全绿后覆盖发布 |
| **批注 R-UI-11（2026-12-27 logo 缩 25%、「成员」改「子智能体」、去卡片底部展开右栏钮、普通会话概览不借团队数据）** | 用户对两张批注图确认「第四选 A」，一次落实四项：①**logo 缩小 25%**：左上 `.brand-dot-disc` 及内部 svg 由 22×22px 缩至 **16.5×16.5px**，「mini-harness」文字与圆盘点阵结构不变；②**「成员」统一改「子智能体」**：团队/成员会话概览卡的分区标题「成员 N」改为「子智能体 N」，行内点击切 `ms-<mid>` 行为不变；③**去掉底部「展开右侧面板」按钮**：`briefPopHtml` 删除 `.bp-foot`/`data-bp-expand`（团队/普通、slot/overlay 全去掉），同步清理孤儿 `expandRightTeamPanel` 函数、`[data-bp-expand]` 分支和 `.bp-foot/.bp-expand-btn` CSS；展开右栏只走顶栏 `▯`；④**普通会话方案 A**：`briefPopHtml` 团队分支条件由借来的 `lead.team` 改为 `lead && lead.team && (s.team || s.memberOf)`，非团队普通会话（如 `s3`「梳理子进程日志命名」`team:false`）不再借同项目团队 Lead 的「团队任务」与角色成员，只显示「环境 + 子智能体（取自身 `s.subagents`）」，空时显示简洁空态「暂无子智能体」 | 两张批注图 + 用户对第 4 项选 A | Playwright 断言 logo/svg 计算宽高均 `16.5px`、团队概览标题为「子智能体 3」且无「成员」标题、两种会话与两种卡片模式下均无「展开右侧面板」，点击左栏真实普通会话 `s3` 后概览只含环境与「子智能体 0 / 暂无子智能体」、不含借来的任务与小枫/小宁；连同其余五套回归全绿后覆盖发布 |
| R-UI-12 | 2026-12-27 | **日程助手右侧日程窗口精简与范围开关改名（仅日程右窗 `rk === 'sched'` 限定，普通会话右栏不动）**：①右窗标签栏只保留固定的「日程」单标签（`railTabsFor('sched')` 强制返回 `['schedule']` 并同步 `activeRailTab`，不带 `×`），去掉「文件」等额外页签；`rk === 'sched'` 时不渲染标签栏 `+`（`rail-add-tab`），但保留标签栏右侧 `.rail-actions` 的 `↗` 铺满开关（`rail-toggle-expand`）与 `▯` 收起按钮。②**铺满入口去重只留上面那个**：删掉日程工具栏 `sw-tools` 末尾的 `⛶`（`sw-fs-open`）按钮及其动作分支，进出铺满统一用标签栏右上 `↗`/`↙`（铺满仍保留标签栏）。③原「我的 / 全部」不能表达用户心智（原 `mine` 过滤 `personal + review + waiting`，把进行中团队任务全藏掉导致矩阵空行），按批注改为明确的 **「个人 / Agent Team」** 范围切换：内部键仍用 `mine`/`all` 兼容状态引用，`mine`（标签「个人」）= `t.projectId === 'personal'`（个人时间块、个人事务与验收时间块），`all`（标签「Agent Team」）= `t.projectId !== 'personal'`（各项目与团队任务、里程碑等），同步更新日程助手回复里引用旧「全部」标签的提示文案 | 两张日程批注图 + 用户「还有这个一起改了」 | Playwright 专项断言预置 `files` tab 后仍只渲染 1 个「日程」tab、无关闭 `×`、无 `+`、`rail-toggle-expand` 与 `close-rail` 均在、无 `sw-fs-open`、范围按钮文本为 `['个人','Agent Team']`；两种范围切换后 `inSchedScope` 与矩阵 DOM 分别只含 personal / 非 personal 项；顶部 `↗` 铺满/缩回正常且铺满态同样无 `+`；普通会话右栏仍有团队 tab 与 `+`；连同 6 套既有回归全绿后覆盖发布 |
| R-UI-13 | 2026-12-27 | **右栏全屏改为 Trae 式两档横向展开 + 日程右窗布局统一（取代原 `rail-expanded` 强制隐藏左栏）**：①**两档由左栏显隐状态唯一决定**，右栏展开 `railExpanded` 只负责让右栏横向铺满主会话区（隐藏 `#main`、保留标签栏），**绝不擅自改动 `state.sidebarCollapsed` / `side-collapsed`**——左栏没按隐藏按钮就一直在。档 1（`railExpanded && !sidebarCollapsed`）：左栏按原宽保留在左，`#rail` 占第 2 轨从 `sbW` 平行铺满到窗口右端（1440 视口下 `x=264, w=1176`）；档 2（`railExpanded && sidebarCollapsed`）：仅当用户按了左栏隐藏按钮（左栏顶部原钮或展开态标签栏左端新增的 `▯` `toggle-side`）时，右栏才铺满整个窗口（`x=0, w=1440`）；第 2 档再点标签栏左端 `▯` 或点「↙」退出展开均可还原，左栏隐藏状态不被擅自重置。标签栏左端的 `▯` 只在 `railExpanded` 时出现（对齐 Trae 参考图左上角的侧栏开关），右上仍为 `↗/↙`（`rail-toggle-expand`）+ `▯` 收起右栏。②**日程右窗不再走 `railExpanded` 特殊分支**：删掉 `renderSchedulePane()` 中 `if (state.railExpanded)` 返回 `.sw-wrap`（带 `padding:10px 12px`、不同 `.sw-topbar` 与内嵌收件箱/检查器三栏）的整段模板，普通态与两档展开态共用同一紧凑 DOM 与样式；实测「日程」标签栏底边到「矩阵/日历…」工具栏顶边的间距在三态均为 `0px`、标签栏高均 `40px`，消除原全屏前后下边距跳变与「多出一条黑缝」，实现真正的平行横向展开。③顺带修复 `toggle-side` 原硬编码调用 `renderSessionMain()` 在日程视图下会误把主区换成会话的 bug：改为按 `state.view` 分发重绘（`railExpanded` 时只刷侧栏/右栏/把手），并在日程主区仅在 `sidebarCollapsed` 为真时条件性显示一枚左栏重开钮（左栏展开时日程助手顶栏仍只有「日程助手 + 开关」） | 5 张截图（Trae 左栏保留横向展开档 / 左栏隐藏全屏档 + 本原型两态与日程标签下边距跳变）+ 用户文字「右栏全屏分两档，左栏没按隐藏按钮隐藏就一直在，日程也当做右侧栏布局逻辑」 | Playwright 专项覆盖日程与团队右栏：普通态 / 档 1 / 档 2 下 `sbW`/`railL`/`railW` 几何断言（264/1176/1440）、标签栏到工具栏间距恒为 0px、标签栏高恒为 40px、无 `.sw-wrap` 分支残留、标签栏左端 `▯` 双向切档、左栏自身隐藏钮切档、左栏隐藏下退出展开后重开左栏仍停留日程助手；连同 v114、v113、v105、v107、v108、v106、v112 共 8 套测试全绿后覆盖发布 |
| R-UI-14 | 2026-12-27 | **展开/收起按钮去重，按「最左管左栏、最右管右栏」收敛**：R-UI-13 在右栏展开态标签栏左端无条件放了一枚 `toggle-side`，导致左栏可见时顶部出现 3 个 `▯`（左栏内收起钮 / 标签栏左端钮 / 最右右栏收回钮）重复。现改为 `state.railExpanded && state.sidebarCollapsed` 时才在标签栏左端渲染这枚左栏钮——即：**左栏可见时**（普通三栏与第 1 档横向展开）只保留最左左栏内的 `toggle-side`（管左栏收回）与最右右栏的 `close-rail`（管右栏收回）两枚 `▯`（另有右上 `↗/↙` 管横向铺满，不属重复）；**左栏被隐藏后**（第 2 档全屏或普通收起态），窗口最左端出现唯一的左栏展开钮，随时可展开左栏且全页同时可见的左栏开关恒为 1 个 | 批注图（三个 `▯` 红框「三个是否重复？」）+ 用户「只保留最左最右的两个吧，按照常规逻辑永远是展开/收回 左栏/右栏」 | Playwright 断言普通态、第 1 档（左栏可见）、第 2 档（左栏隐藏）及日程/团队右栏下 `visibleSideToggles` 均 === 1，第 1 档 `#rail` 内无 `toggle-side`、第 2 档 `#rail` 左端有唯一重开钮且点回第 1 档自动消失；8 套测试全绿后覆盖发布 |
| R-UI-15 | 2026-12-27 | **左栏顶行/品牌行/新会话对齐 DSH（对齐官方 `SidebarRoot` 一手源码）**：①左栏新增第一排顶行 `.side-topbar`（高 `52px`，`margin:-10px -10px 0;padding:0 12px` 抵消侧栏 10px 内边距贴齐窗口顶，`flex-end`），`▯` 收起侧栏按钮（`toggle-side`）从品牌行上移到这一排左栏右端（距左栏右边 13px，28×28 图标钮、图标 15px，中心 y=26px）——与 DSH `.topStrip`（高 52px、28px 开关居中于顶部）一致。②**品牌标题移到下一排**：`mini-harness` 圆点标（`#c87762` 16.5px 不变）+ 文字的品牌按钮 `.brand-btn` 移到 `.side-brand` 第二排左对齐（`.side-topbar` 下方，实测品牌顶 y=60 > 开关底 y=39），不再与 `▯` 挤在同一排。③三栏顶行水平对齐：右栏 `.rail-tabs` 高度 `40px→52px`、主区会话顶栏 `.vh` 高度 `46px→52px`（日程 `.view-head` 本为 52px），实测左栏开关、主区标题文字与图标钮、右栏标签文字与右侧按钮的垂直中心全部落在 `y=25.5–26px`（同一条水平线，跨列形成 DSH 式连续顶行）。④**「新会话」按 DSH `.newSession` 样式并居中**：去掉内联 `justify-content:flex-start;padding:0 11px;gap:8px;height:34px` 覆盖，恢复 38px 高、`10px` 圆角、`#242428` 抬升底、`0.5px` 边框的按钮形态，图标 + `新会话`（14px/500/行高22）包在 `gap:6px` 的内联弹性容器中整体水平垂直居中（实测水平/垂直中心偏移均 0px） | 两张 DSH 对照批注图（品牌标题在下一排、左侧栏折叠按钮往上一点、标题栏文字和按钮水平对齐、新会话样式与图标文字居中、品牌位置对齐dsh） | Playwright 专项断言三栏顶行高均 52px、各处文字/按钮中心 y 均在 25.5±1.2px、品牌在开关下一排、新会话 38px 居中偏移 0、logo 仍 16.5px；连同 v115/v114/v113/v105/v107/v108/v106/v112 共 9 套测试全绿后覆盖发布 |
| R-UI-16 | 2026-12-27 | **品牌行收紧上移、对齐主内容区上界**：品牌行 `.side-brand` 内边距由 `8px 4px 10px` 收紧为 `0 4px 8px`（去掉上内边距，保留 8px 下间距给下方「新会话」），使品牌行紧贴 52px 顶栏底部：品牌行顶 y=52px、品牌按钮占 y=52–76px（底边 76px 恰好对齐主会话 `.conv-scroll` 内容区上界 `52+24=76px`），logo/品牌文字中心 y=64px（logo 顶 55.75px，圆点标仍为 16.5px `#c87762`）；下方「新会话」按钮随之上移，三栏 52px 顶行对齐与按钮居中规则不变 | 批注图（红箭头把品牌往上指向紧贴标题栏下方的红线，文字「品牌标题也不需要调整这么下…置顶于标题栏高度之下不超过标题栏底部即可，对齐主会话区显示内容的上界即可」） | Playwright 断言 `.side-brand` 顶=52px、品牌按钮底=76px=主内容区上界、logo 中心=64px、新会话居中与三栏顶行 52px 不变，9 套回归全绿后覆盖发布 |
| R-UI-17 | 2026-12-27 | **Composer 模型选择右对齐 + 底部统计行居中**：①主会话 `composerHtml` 中模型与强度选择按钮 `[data-action="model-menu"]` 从权限按钮右侧移到右侧按钮组首位（`模型选择 → ctx-ring 上下文圆环 → send 发送钮`），模型钮加 `margin-left:auto` 推到右侧，左侧只留 `+` 与 `workspace-write + auto` 权限钮；新增 CSS `.model-chip + .ctx-ring-btn{margin-left:0}`（优先级高于 `.ctx-ring-btn` 原 `margin-left:auto`，消除双 auto 平分间距的缝隙，同时不改动任务 tab/日程助手等其他 composer 的右对齐），模型下拉菜单仍在视口内正常向上弹出；模型钮仍无 ✦。②`.usage-bar` 加 `justify-content:center`，底部 `N 轮 · N 步 · tok/s · tok · 缓存命中 · ◷ctx%` 纯统计行相对 `.composer` 水平居中（中心偏移实测 0px），仍只含统计无多余按钮 | Composer 批注图（红框圈模型选择器写「模型选择右对齐」、红框圈底部 `1 轮 · 16 步…` 统计行写「居中」） | Playwright 对团队 Lead、普通会话、成员会话三类断言模型钮在权限钮右侧 >80px 且紧邻 ctx-ring 与发送钮、`.usage-bar` justify-content=center 且中心偏移 <1.5px、模型菜单弹出在视口内，连同 v116–v112 共 10 套测试全绿后覆盖发布 |
| R-UI-18 | 2026-12-27 | 左下角恢复原版本地环境菜单（去掉外置独立齿轮，`M` 头像「本地环境 / 仅在此设备运行」整卡为唯一按钮）；点击在按钮上方弹出圆角菜单（顶部 `本地环境` + 工作区路径 + `mini-harness · 工作区可写`，分隔线下依次为 `设置`、`意见反馈`（打开原版 GitHub Issues 链接）、`关于 mini-harness`），外点与 Esc 关闭；设置改回原版桌面端四页签竖排左导弹窗（宽 `min(900px, 100vw-32px)`、高 `min(680px, 100vh-48px)`、左导 216px、右上 `×` 无底部保存栏）：`模型服务`（DeepSeek / OpenRouter / 自定义端点三卡默认预设，`默认`/`设为默认`/`编辑`/`删除` 与 `+ 添加模型服务` 原型内可交互）、`默认工作目录`（通用设置：目录输入与选择、原始状态码勾选、主题下拉）、`审批与沙箱`（Agent 预设 `标准/只读/完全访问` 分段、提示框、联网橙色胶囊开关、桌面通知勾选与权限已允许；独立 state，不改会话 `workspace-write + auto`）、`技能`（数量与重新扫描、`安装到` 用户级/项目级与 `选择技能包` 模拟导入、`skill-creator` 内置卡与详情展开）。线上 release `7724012336619244764`。 |
| R-UI-19 | 2026-12-27 | 日程右窗范围切换由「个人 / Agent Team」两档改为 **「个人 / 团队 / 全部」三档**：内部键 `mine` = `projectId === 'personal'`（标签「个人」）、新增 `team` = `projectId !== 'personal'`（标签「团队」）、`all` = 全部 `true`（标签「全部」，个人与团队同屏展示）；同步更新日程助手新建任务的范围提示文案。仅本地导出 HTML（release 仍沿用线上 `7724012336619244764`）。 |
| R-UI-20 | 2026-12-28 | **补回主会话区所有消息气泡下方的操作按钮（对齐原版 `docs/prototype/scenes/07-chat-message-flow.html` 的 `.msg-actions`）**：用户气泡下方为 `复制`（title 复制 / aria-label 复制正文，写入剪贴板并提示「已复制这条消息」）+ `重新发送`（调统一 `runSessionChat` 重发原文，保留 FIFO/审批逻辑）；AI 正文气泡下方为 `复制` + `重试`（取该条上方最近一条用户指令，复用 `handleLeadIntent`/`handleOrdinaryChat`/`handleMemberChat` 分支重新生成回复且不重复追加用户气泡，toast「已重试本轮回复」）。样式：24×24 圆角小图标钮、图标 13px、`#i-retry` 用原版 path，常显于气泡下方（用户右对齐、AI `margin-left:auto` 右对齐），位于 `.msg-body` 内不新增头像或 `.msg-head`。普通会话、Lead 会话、成员 `ms-<mid>` 主视图共用生效。本次覆盖发布同时把 R-UI-19「个人/团队/全部」三档范围一起带上线上，release `7724017215511890876`。 |
| R-UI-21 | 2026-12-28 | **设置「模型服务」补齐自定义模型配置子页（对照原版桌面端截图）**：`自定义端点` 卡片「编辑」与 `+ 添加模型服务` 打开全宽「自定义模型」子页（隐藏左导，顶部 `‹ 自定义模型` 返回 + 右上 `×`，返回时保存并回列表）：保留服务地址/API 密钥，新增模型 ID 下拉（`DeepSeek-V4.1-Flash-1214` 默认）、模型展示名称输入（`maxlength=64` + 实时 `n/64` 计数，未填默认显示 Model ID）、`高级配置` 可折叠（默认展开）：模型系列下拉（默认预选 `Deepseek-4系列`）、上下文窗口（Token）输入/输出行 + 快捷值 `128k/256k/512k/1M` 与 `4k/16k/32k/128k`（填入数值）、支持图片输入 `支持/不支持` 单选（默认支持 ⓘ）、思考模式参数名（默认 `reasoning_effort` ⓘ）+ 可选值胶囊（`默认` `关闭` 常驻，回车添加 `low/high` 等自定义值可点击移除）、采样参数 Temperature(0~2)/Top P(0~1)/Top K(1~100 整数) 留空用最佳配置 ⓘ；底部栏左侧 ⓘ「连通性测试会发起一次真实请求，会消耗少量模型 Token」，右侧 `重置` 与 `连通性测试`（校验参数 → 禁用转圈「连通性测试中」→ 完成显示 `✓ 连通性正常` 与 toast）。内置 DeepSeek/OpenRouter 的「编辑」仍保留原内联密钥表单；独立状态不改会话权限（`workspace-write + auto`）。线上 release `7724212862143024427`。 | 原版桌面端「自定义模型」设置页截图（模型 ID、模型展示名称 35/64、高级配置各节、底部重置与连通性测试中） | Playwright 新增 v123 专项断言自定义卡片展示名称、编辑子页字段/计数/折叠/快捷值/单选/思考模式回车加标签与移除/采样校验/连通性加载到完成/重置/返回保存/新增/内置内联保留，连同 v120 等 13 套回归全绿后覆盖发布 |
| R-UI-22 | 2026-12-28 | **step 事件回显改为 Trae 式时间线 + 每轮标题带单位计数 + 成员消息气泡独立配色**：①每轮标题由 `traceSummaryText(tr)` 在原 `tr.title` 后追加按类计数（`已访问网页 N 个，已搜索网页 N 个，已执行命令 N 条，已派发协作 N 次，已发送消息 N 条，已编辑文件 N 个，已读取文件 N 个，已思考 N 次，上下文注入 N 次`），种子 trace 与 `DEFAULT_STD_TRACE` 补充 search/web 两类事件；②展开后的 step 事件改为 Trae 风格时间线（`.tr-item` 20px 图标列 + `.tr-rail::before` 1px 竖线按项串联，图标为 20×20 圆角 6px 方块内 12px SVG：cmd=term / think=brain / ctx=spark / coord=branch / search=search / web=globe / read=file / edit=edit / msg=msg；错误项红边红图标，保留 `.proc-err` 与 `.exit-pill`），去掉 `.disc-body` 旧左边框，行距 28px（比旧 ~25px 略增，远小于 Trae 宽距）；③新增 `.user-bubble.peer` 蓝色调配色（`rgba(124,154,232,.18)` + 淡蓝内描边）区分 Agent Team 成员间消息气泡（`【Lead 派单】`、任务会话默认派单/验收打回/Lead 转达私下留言），用户本人消息保持原气泡色。普通/Lead/成员会话主会话区共用。线上 release `7724294791007866122`。 | 两张 Trae 截图（step 汇总带计数 + 图标竖线时间线）及文字要求 | Playwright 新增 v124 专项断言三类会话标题计数、`.tr-item`/`.tr-rail` 竖线与 20×20 图标、行距 28px、旧边框移除、错误项样式、成员/任务气泡 `.peer` 配色且与用户气泡不同，连同 v123 等 14 套回归全绿后覆盖发布 |
| R-UI-23 | 2026-12-28 | **回合折叠改回 DSH 结构：整回合默认收起为「已完成，用时 X」，展开后按轮次分组 + 每个 step 项可点开详情 + 无底图标**：①回合头 `traceTurnTitle(tr)`：`running → 执行中…`、`elapsed → 已完成，用时 X`（`fmtDurationCn`：<60s 显示「12.6 秒」，≥60s 显示「M 分 S 秒」），`d-meta` 仅在展开时显示（如 `7 步`）；②展开后按 `tr.rounds` 的 `{count:n}` 切片输出 `.tr-round`，轮标题 `traceRoundSummary(rd)` 在 DSH 式摘要上带单位计数（`已访问网页 N 个 / 已搜索网页 N 个 / 已执行命令 N 条 / 已派发协作 N 次 / 已发送消息 N 条 / 已编辑文件 N 个 / 已读取文件 N 个 / 已思考 N 次 / 上下文注入 N 次`），轮标题可单独折叠（`.closed`）；③轮内 step 保留 Trae 式图标 + 1px 竖线串联（单轮内行距 29px、每轮末项不画尾线），图标去除边框/底色/圆角/阴影，改为 18×18 盒内 15px SVG（stroke 1.55），颜色 `label-tertiary`、错误项 `#f07878`；④每个 step 项都是 `button.proc-line` 可点开 `.proc-detail` 卡片：网页项 `.is-web` 蓝色 URL（`--info`）+ `HTTP 200 · …`，命令项 `.is-code` 退出码，其余项 prose 说明；⑤**完成即锁定**：回合完成后默认收起，`foldDoneTurns(s)` 在 `addLeadMsg` 与 `runSessionChat` 开始时把上一回合已展开的 `_trOpen` 自动折回；展开/轮折叠/步详情状态存消息对象 `_trOpen`/`_trRoundClosed`/`_trItemOpen`，避免共享 state 泄漏 | 两张 DSH 参考截图（「已完成，用时 1 分 29 秒」整回合折叠与每条网页获取展开卡片）+ 用户纠偏说明（回合级折叠 ≠ 轮次级，step 项要点开，图标无框无底，完成要锁起来） | Playwright 新增 v125 专项：Lead/普通/成员会话回合头文案、轮摘要计数、3 轮 7 项图标顺序、无框无底 15px 图标与 stroke、单轮行距、轮末无尾线、step/轮次点击开合、网页蓝链卡 + HTTP 200、新回合折回旧回合；线上 release `7724304456342818057`（因 Mac 本机离线，先在云主机对线上同版源打补丁发布，Mac 恢复后已把线上源同步回正式源） |
| R-UI-24 | 2026-12-28 | **trace 对齐 / 字号对齐 DSH + composer 细节修整**：①图标列与轮标题左对齐：`.disc-body` 左内边距 3px，轮标题 `.r-chev` 改为与 `.tr-rail` 同宽的 18×18 居中盒（内边距 3px），使轮标题 chevron 左缘、图标盒左缘、rail 左缘落在同一条竖线上（同轴居中），轮标题文字（icon 盒 + 4px）比 step 文本（icon 盒 + 8px）略靠左，贴近 DSH 缩进层级；②图标→右侧文字间距 `.tr-item` column-gap 8px、行距 30px（`padding-bottom:10px`）；③相对字号：回合头与轮标题 `13.5px`（= 正文级），step key/value `12.5px`（mono `12px`），`d-meta` `11.5px`，详情卡 `12px/18px`（URL `12.5px`），形成 DSH 式「回合头/轮标题 > step 文本 > meta」层级；④composer「+」更多按钮去掉圆形边框与背景（`border:0;background:none;border-radius:8px`，仅 `:hover` 出底色 `var(--hover)`）；⑤composer 聚焦选中态加边框轻微高亮：`:focus-within` 边框 `rgba(145,167,242,.55)`、底色 `#1f2027`、外发光 `0 0 0 3px rgba(145,167,242,.08)`，带过渡；同时把 R-UI-23 的正式源改动落回 `docs/prototype-agent-team-schedule-2026-12-24.html` | 两张 DSH 对齐参考图 + composer 批注（「没有边框和背景色，只有 hover 背景色」「composer 选中要有边框轻微高亮的效果」）+ 用户文字（图标跟标题左对齐、图标与右侧文字间距、相对字体大小） | Playwright 新增 v126 专项断言轮标题/图标/rail 左缘与中心对齐、轮标题文字相对 step 文本缩进、字号层级 13.5/13.5/12.5/11.5、行距 30、step/轮折叠/详情/成员 peer 气泡/新回合折回、+ 按钮 `0px none` 透明底且有 hover 规则、composer 聚焦边框/底色/阴影与失焦差异；连同保留的 13 套回归全绿后覆盖发布，线上 release `7724321617412689117` |
| R-UI-25 | 2026-12-28 | **发送键改圆角方形 + 团队信息精简 + 用户消息重发改编辑（参考豆包）**：①所有 composer 的 `.send-btn` 由 `border-radius:50%` 圆形改为 `9px` 圆角正方形（28×28 不变，含主会话 / 成员任务 / 日程助手 / ST panel）；②右栏「团队」tab 团队信息头去掉会话副标题 `ts-team-subname`（不再显示「核心链路联调与…」），正文去掉 `ts-note` 说明话术（「sandbox=workspace-write 内写直接放行…」）与 `ts-budget-row`「Lead 用量」进度条行，并删除对应 CSS 与 `budgetPct`；保留模型 tiering / 权限双轴 / approval 轴切换 / 模型+强度条；③主会话用户气泡下方动作从「复制 + 重新发送」改为「复制 + 编辑」（`data-action="msg-edit"`，铅笔图标 `#i-edit`，aria/title「编辑」）；点击后用户气泡原位切换为编辑态：预填原文的 `.user-edit-ta`（自动聚焦、光标置尾、输入同步 `_editDraft`）+ 右对齐「取消」「发送」两钮（`.ue-btn` / `.ue-btn.primary` 蓝色主钮）；「取消」恢复原气泡不改消息；「发送」校验非空（空内容 toast 并停留编辑态）→ 原位更新该条用户消息文案、截断其后消息并从该条重新生成回复（复用 member / 命令 / Lead / 普通会话分支，成员会话仍走 FIFO 收件箱轮末消费），toast「已更新这条消息并重新生成回复」；AI 气泡的「复制 + 重试」保持不变 | 两张团队信息批注图（「Lead 用量」红框、`核心链路联调与…` 副标题与 sandbox 话术红框标「去掉」）+ 文字要求（发送键圆角正方形、用户消息重发改编辑参考豆包） | Playwright 新增 v127 专项断言 `.send-btn` 9px 圆角 28×28、团队信息无 subname/note/budget 且保留核心字段、用户动作 copy+edit 且 AI 仍 copy+retry、编辑打开预填与聚焦、取消恢复、修改发送后原位更新且截断重生成（Lead/普通/成员会话）、空内容拦截、成员收件箱轮边界消费；更新 v105/v122 旧断言后连同 v126 等 15 套回归全绿，线上 release `7724338315537714121` |
| R-UI-26 | 2026-12-28 | **自定义模型编辑子页补齐配置信息（对照豆包「自定义模型」截图）**：①新增必填 `* API 格式` 下拉（`OpenAI Chat Completions 格式` 默认 / `OpenAI Responses 格式` / `Anthropic Messages 格式`）；②原「服务地址」改为必填 `* 自定义请求地址`：右侧 `完整 URL` 开关（`stg-toggle-fullurl`，关闭时提示「请填写兼容 OpenAI API 的服务端点地址，不要以斜杠结尾。`/chat/completions` 将会被补充到你填写的地址末尾。」，开启时改为「请填写完整的请求地址…不会再自动补充路径」），输入框 placeholder `例如 https://api.openai.com/v1`，地址非空时下方实时预览 `实际请求地址：<补全后的完整 URL>`（随地址输入与 API 格式切换实时更新，按格式补 `/chat/completions` `/responses` `/messages`）；③`* API 密钥` 加必填星号，输入框内嵌眼睛按钮（`#i-eye`/`#i-eye-off`，`stg-toggle-key`）切换明文/密文并保留草稿值；④`* 模型 ID` 加必填星号并补 `happywan-prime1` 选项（新增空表单显示占位「输入模型 ID」）；模型展示名称 placeholder 改「请输入模型展示名称」（`0/64` 计数不变）；⑤底部按钮改为 `重置` / `直接保存`（校验后保存并回列表）/ `测试并添加|测试并保存`（主按钮：校验 → 禁用转圈「连通性测试中」→ 成功即保存回列表；演示失败规则：模型 ID 为 `happywan-prime1` 时返回原始错误 `Model not allowed (Model Provider Error Code: model_not_allowed)`）；⑥失败时在页脚上方固定显示蓝底告警横幅（`⚠ 请求模型供应商失败，请根据返回的原始错误信息排查问题。表单内容已暂存` + 等宽原始错误文本），表单草稿保留在编辑态；`高级配置`（模型系列/上下文窗口/图片输入/思考模式/采样参数）保持不变；新增空表单字段留空只显 placeholder | 两张豆包「自定义模型」截图（空表单与填好后测试失败态）+ 文字要求（模型配置补充一下信息） | Playwright 扩展 v123 专项断言 API 格式下拉、请求地址说明/完整 URL 开关/实际请求地址实时预览、密钥必填与显隐切换、模型与展示名称必填/占位、重置/直接保存/测试并添加（保存）按钮、失败告警横幅与草稿保留、成功测试后保存回列表；15 套回归全绿，线上 release `7724347491177467150` |
| R-UI-27 | 2026-12-28 | **展开的回合按 DSH 样式「轮次步骤折叠标题 ↔ 该轮总结回答」交替呈现**：①trace 的 `rounds` 支持可选 `text`（该轮中途的总结/分析回答），`traceRoundsOf` 保留 `text`，`traceHtml` 在该轮 `.tr-round-body`（步骤列表）之后渲染 `<div class="md tr-round-text">`（`mdRender` 支持段落/列表/代码；13.5px 正文色、左缘对齐最终回复正文，`margin-left:-3px` 抵消 `.disc-body` 左内边距）；②顺序为 轮次折叠标题（带单位计数）→ 该轮步骤（可折叠）→ 该轮总结回答 → 下一轮折叠标题…→ 最终回复 `m.text`；③轮次折叠只收起步骤列表、保留该轮总结回答；整回合折叠「已完成，用时 X」时轮次文字一并隐藏；新回合自动折回旧回合同样隐藏；④Lead 会话 trace（3 轮）前两轮补总结回答、末轮直接接最终回复；普通/默认 trace（2 轮）补两段总结回答（与「明天上午验收排进日程」回复一致） | 两张 DSH 参考截图（回合内「已完成分析 → 文本 → 执行了命令… → 文本」交替）+ 用户文字（轮次执行和总结回答交替呈现） | Playwright 新增 v128 专项断言 Lead 三轮子节点顺序（head/body/text，末轮无 text）、轮文本内容与 13.5px 字号、左缘与最终回复对齐、轮 1 文本位于轮 2 标题之前、折叠轮次保留总结回答且隐藏步骤、整回合折叠与新回合折回隐藏轮文本、普通会话默认 trace 两段总结；连同其余 15 套回归全绿，线上 release `7724355773241380128` |
| R-UI-28 | 2026-12-28 | **折叠箭头移到标题右侧 + 轮次文字/箭头与标题严格左对齐**：①回合头 `.disc-head` 子节点顺序由 `chev → sum → meta` 改为 `sum → chev → meta`（`d-sum` 文案后紧跟 `d-chev`，`d-meta` 仍 `margin-left:auto` 靠右，整行仍可点折叠）；②轮次头 `.tr-round-head` 子节点顺序由 `chev → sum` 改为 `sum → chev`（chevron 紧随轮标题，gap 6px，闭合/展开旋转逻辑不变）；③`.disc-body` 去掉 `padding-left:3px`、`.tr-round-text` 去掉 `-3px` 负边距，使「回合标题（已完成，用时 X）」「轮次标题（已思考 N 次…）」「该轮总结回答文字」「最终回复正文」左缘严格落在同一竖线上（步骤图标列与 rail 仍与轮次标题同左缘同轴）；④轮次折叠只隐步骤列表、保留总结回答；整回合折叠/新回合折回逻辑不变 | 一张原型截图批注（红框圈回合头 chevron 标「箭头移动到右侧」；红框圈轮次 chevron 列与总结文字标「文字箭头跟标题严格左对齐」） | Playwright 更新 v126/v128 断言：回合/轮次 chevron 位于各自标题右侧、回合标题与轮标题与总结文字与最终正文左缘相等、步骤图标列与 rail 同轴、条目文本距图标 ≥8px；16 套回归全绿，线上 release `7724357935938571207` |
| R-UI-29 | 2026-12-28 | **加大轮次标题与步骤列表之间的间距**：`.tr-round-head` 内边距由 `2px 0 4px 0` 改为 `4px 0 10px 0`（轮标题与下方 step 列表间距 4px→10px，与前一段总结回答的间隔更均衡），其余轮次折叠/左对齐/图标竖线结构不变 | 一张原型截图批注（红框标在「已思考 1 次，上下文注入 1 次」与下方步骤之间，写「边距大一些」） | v128 增加 `paddingBottom === 10px` 断言；16 套回归全绿，线上 release `7724363758827703515` |
| R-UI-30 | 2026-12-28 | **步骤列表与轮次总结文字间距对齐 + 长步骤底部渐隐**：①`.tr-round-text` 上边距 `3px→10px`（最后一条 step 到该轮总结回答文字间距 3px→10px，与轮标题下 10px 一致）；②`.tr-round-body.is-long`（该轮步骤 ≥11 条时启用）限高 `315px`（≈10.5 行、行距 30px）并叠加 `mask-image: linear-gradient(to bottom, #000 calc(100% - 52px), transparent 100%)` 底部渐隐（约 10–11 行处淡出，对齐 DSH 13–14 行的裁剪观感）；③渐隐处步骤容器可点，或点下方 `展开全部 N 步` 切换 `is-expanded`（去掉限高/遮罩，文案变 `收起步骤`），状态存 `m._trLongOpen[ri]`；④Lead 会话 trace 第二轮扩充为 12 步（总 15 步，meta `15 步 · 12.6s`）用于演示渐隐与展开 | 两张截图：DSH 轮次步骤超长底部渐隐参考 + 原型批注（红框标最后一条 step 与总结文字之间，写「这里边距也稍微大点对齐上方刚才改的那里」；文字要求「学习如图dsh最新的渐隐效果，dsh大约13-14行，我们大约10-11行」） | v128 增加间距 10px / 仅 12 步轮次 `is-long` / `max-height:315px` / `linear-gradient` 遮罩 / 展开后高度与 `scrollHeight` 相等且文案切换断言，v126/v128 同步扩充步数与图标断言；16 套回归全绿，线上 release `7724366617114954728` |
| R-UI-31 | 2026-12-28 | **长步骤渐隐样例扩充到 20 步轮次并加长渐隐区**：①Lead 会话 trace 第二轮 12→20 步（总 23 步，meta `23 步 · 12.6s`，补 review 回写映射、围栏回归、全量回归等步骤）；②普通会话 `DEFAULT_STD_TRACE` 第二轮 3→20 步（总 22 步，meta `22 步 · 3.8s`，补读 CURRENT/lessons、预算用例、ruff/mypy/coverage 等步骤），两处均直接呈现底部渐隐 + 「展开全部 20 步」；③`.tr-round-body.is-long` 渐变遮罩由 52px 加长到 64px（`linear-gradient(to bottom, #000 calc(100% - 64px), transparent 100%)`），渐隐更接近 DSH 观感；阈值仍为 ≥11 步、限高 315px | 用户反馈「没体现渐隐效果，样例的step步骤请做一两个二十个步骤的，然后导出最新原型」 | v126/v128 同步 20 步样例断言（rsum 计数、图标序列、竖线、折叠后 21 项、`展开全部 20 步`）；16 套回归全绿，线上 release `7724368335861877950` |
| R-UI-32 | 2026-12-28 | **Composer 上沿引用条 + 附件上沿 + 排队 Steer 细栏**：①主会话 composer 顶部新增引用条 `.composer-quote`（× 在左、单行省略，文案「回复 团队助理：…」/「回复 你：…」，内联 **粗体**/`代码`，`×` 取消）；Agent Team 会话（Lead + 成员会话）的 agent / 用户气泡动作行增加「引用」按钮（`msg-quote`，团队会话为 复制+引用+编辑/重试 3 键，普通会话仍 2 键），点击后把原文摘录放入引用条并保留输入草稿；②`+` 菜单新增「上传文件 / 附件…」（真实 `input[type=file]` 多选，`#composerFileInput`）、「添加示例附件（2 个）」，附件以 `.attach-chip`（文件图标 + 名称 + 大小 + ×）展示在 composer 上沿，发送后清空引用与附件；③新增排队 Steer 栏 `.composer-steer`（宽 740 对齐 composer、高 28px、位于 composer 正上方）：`Steer | 排队 N 条 · 下轮自动发送 | 队首消息 | 转向 | ×`，点击「转向」立即把队首消息作为用户消息发出并清空该条；Lead 会话预置 1 条排队消息演示，输入按会话存 `s._draft` 不因重渲染丢失 | 用户要求：「导出原型前将旧版的文件/附件上传后呈现在composer上沿的效果加进去，以及agent team会话点击agent/用户消息气泡下的引用按钮后也要呈现composer上沿的引用效果如图所示，以及消息排队的composer上方一排细的steer栏」+ 引用条参考截图 | 新增 v129（steer 栏位置/高度/转向、示例+真实文件上传、附件上沿与移除、引用按钮与引用条、草稿保留、发送清空）；v122/v127 同步团队会话 3 键断言；17 套回归全绿，线上 release `7724370145153469427` |
| R-UI-33 | 2026-12-28 | **长步骤改窗口内滚动（对齐最新 DSH）**：去掉 `.tr-long-toggle`「展开全部 20 步 / 收起步骤」按钮与 `_trLongOpen` 状态；轮次步骤 ≥11 步时 `.tr-round-body.is-long` 限高 315px，内层 `.tr-scroll-inner` 纵向滚动 + 上下双渐隐 mask（顶部 28px、底部 60px），右侧常显自定义 `.tr-scroll-thumb`（5px 宽、宽度按可视/总高比例、位置随 scrollTop 同步，hover 提亮）；`title="滚动查看全部 N 步"`，scroll 位置记 `m._trScroll[ri]` 并在重渲染/展开 step 详情后恢复 | 批注：「展开全部 20 步」按钮「去掉，对齐最新dsh的UI/UX效果实现数量超限时在窗口内上下滚动查看」；参考图标注「上方渐隐」「下方渐隐」「滚动条」 | v128 改为窗内滚动断言（无 toggle、innerH=315、scrollH>innerH、上下 mask、thumb 可见且随滚动下移、展开详情后 scrollTop 保留）；17 套回归全绿，线上 release `7724375518187080969` |
| R-UI-34 | 2026-12-28 | **Steer 栏改图标三键**：去掉左侧 `↑ Steer` 徽标与分隔线，栏内只留「排队 N 条 · 下轮自动发送 + 队首消息」；右侧「转向」文字按钮改为 3 个 20px 图标按钮（`.steer-ib`）：发送箭头 `steer-send`（蓝色 `--info`，原转向行为）、编辑 `steer-edit`（把队首消息拿回 composer 输入框并聚焦、写 `s._draft`、从队列移除）、移除 `steer-remove`（×）；hover 圆角浅底提亮 | 批注：红框圈 `↑ Steer`「去掉」、红框圈「转向」「使用图标箭头按钮 再加入一个编辑按钮，配合删除总共三个按钮」 | v129 同步断言：无 Steer 文案、三键 `['steer-send','steer-edit','steer-remove']`、纯图标 `#i-arrow/#i-edit/#i-x`、编辑回填输入框并清队、发送箭头发出消息；17 套回归全绿，线上 release `7724375883892526036` |
| R-UI-35 | 2026-12-28 | **Composer `+` 菜单对齐 DSH**：浮层改为 342px 宽 DSH 风菜单（`.float-menu.fm-dsh`），分「添加」「指令」两组共 9 行（保留示例附件演示行）：图标 + 中文名 + 英文小名（file/goal/plan/feedback/compact/permission/model/export）+ 右侧灰字说明；「添加」= 文件（文件选择器）、示例附件、目标（弹窗设长期目标→composer 上沿出 28px 目标条，可点开编辑/×清除）、计划（开关计划模式→上沿出「计划模式 · 只读规划，实施前需你批准」条，菜单行显示已开启，×退出）、反馈（会话反馈弹窗提交记入 `s._feedback`）；「指令」= 压缩（`s.ctxPct` 降至约 1/3 并 toast 前后对比）、权限（直接打开权限菜单）、模型（直接打开模型菜单）、下载日志（实际触发下载 `会话名-会话日志.json` 日志包） | 批注：DSH `+` 菜单截图（添加：文件/目标/计划/反馈；指令：压缩/权限/模型/下载日志）红字「学习dsh的这些更多菜单里的选项」 | 新增 v130（两组标题与 9 行顺序/图标/英文名/右侧说明、目标条与清除、计划模式开/关/菜单已开启态、反馈提交、压缩降 ctx、权限菜单、模型菜单、导出下载 JSON 校验）；18 套回归全绿，线上 release `7724377707076783399` |
| R-UI-36 | 2026-12-28 | **权限菜单去标题、中文说人话**：去掉 `权限双轴（sandbox + approval，影响当前会话）` 标题行；三个选项改中文主标题 + 10px 弱化术语小字 + 纯中文解释：只读模式（read-only + ask，「只能看不能改：写文件、跑命令都会被直接拦下，不会动你的文件。」）/ 工作区可写 · 自动放行（workspace-write + auto，「在当前工作区里改代码、跑测试会自动放行，不会一直弹窗打扰你。」）/ 工作区可写 · 逐次确认（workspace-write + ask，「可以改当前工作区，但每次写文件或跑命令前都会先弹窗问你。」）；底部演示命令与源码事实注记保留 | 批注：红框圈权限菜单标题「去掉」；红框圈三个选项「用中文说明，其他术语转弱化小字（术语如read-only+ask）加上纯中文说人话解释」 | v130 权限断言更新为无 `.fm-title`、中文标题数组、术语 `<=10.5px`、解释纯中文无 DENIED；18 套回归全绿，线上 release `7724377707076783399` |
| R-UI-37 | 2026-12-28 | **主会话内容区缩窄、composer 略宽，回到底部按钮归位**：`.conv-inner` 由 760px 缩到 660px（居中），composer 及其附件/引用/目标/计划/Steer 条与 usage-bar 维持 740px 上限，形成「composer 比正文略宽 80px」的层级；`.jump-bottom` 定位由贴主栏右缘 `right:24px` 改为 `right:max(24px,calc(50% - 370px))`，右沿与 composer 右沿对齐（落在正文右侧留白内，不再跑偏到主栏最右），brief 预留侧 `calc(brief-pr + max(16px,(100% - brief-pr - 740px)/2))` 同样对齐 | 批注：红框圈回到底部 ↓ 按钮「按钮跑偏了」；红字「composer应该略比主会话区内容宽度宽一些，缩小主会话内容区宽度试试」 | 新增 v131（1440/1720 两档：conv=660、composer>conv+20 且宽屏=740、居中、jump-bottom 右沿=composer 右沿、开右栏后仍对齐）；20 套回归全绿（旧 v124 为历史失效脚本），线上 release `7724378608034450361` |
