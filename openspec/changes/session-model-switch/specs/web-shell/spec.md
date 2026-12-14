## ADDED Requirements

### Requirement: composer 模型选择与会话内切换

composer SHALL 显示当前会话的模型选择，并提供切换入口。显示与切换的唯一事实源是 durable 投影：**最后一条带 `provider` 的 `model/request`** 的选择字段；没有这样的记录时回落 `session/start.payload` 的 `provider` / `model`；两者都没有时显示 `—`。显示规则与会话头相同：`model` 非空显示 `provider/model`，为空时只显示 `provider`（mock 显示 `mock`）。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。

切换入口 SHALL 是 composer 工具行里的模型控件（`data-testid="model-select"`），下拉项来自 `Settings.profiles`；当前选择命中某条档案（`provider` 与 `model` 相等）时该项高亮。没有任何档案时，下拉 SHALL 只显示当前模型并给出「到设置里添加模型配置」的提示，MUST NOT 伪造候选或回落到宿主默认。选中档案后壳 SHALL 发 `POST /api/sessions/{id}/model`，请求体带该档案的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`，空值 MUST NOT 出现，`proxy` MUST NOT 出现（出口是宿主启动期事实）。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区默认值。

请求成功（2xx）后，控件 SHALL 显示「<新模型> · 待生效」（`data-testid="model-pending"`），直到该会话出现一条带新 `provider` 与 `model` 的 `model/request` 才去掉；MUST NOT 在请求返回时把新模型当作已生效。请求失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）SHALL 显示人话错误、保留原选择，MUST NOT 回落、MUST NOT 自动重试、MUST NOT 修改本地档案。`status === "ended"` 的会话（只读回放）SHALL 禁用该控件并给出 `title` 原因。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

#### Scenario: 切换后下一轮生效

- **WHEN** 会话当前为档案 A，用户在下拉里选档案 B，随后发送一条消息
- **THEN** 壳发出一次 `POST /api/sessions/{id}/model`（请求体含 B 的 provider/model/base_url/api_key_env/window，不含 proxy 与空值）；控件先显示「待生效」，B 的 `model/request` 到达后显示 B；该消息的回答来自 B

#### Scenario: 运行中可切换

- **WHEN** 会话 `status=running` 时用户选择另一条档案
- **THEN** 控件可用且发出一次 `POST .../model`；当前轮不停、画布不重置；下一轮生效

#### Scenario: 已结束会话禁用

- **WHEN** 当前会话 `status=ended`（只读回放）
- **THEN** 模型控件禁用，`title` 说明原因；点击不发出任何请求

#### Scenario: 刷新后从日志重建

- **WHEN** 会话切换到 B 并跑完一轮后刷新页面
- **THEN** 控件显示 B（来自日志里的 `model/request`），不依赖本地偏好或内存状态

#### Scenario: 失败不回落

- **WHEN** 选中一条缺密钥的档案，宿主返回 400 `MODEL_UNAVAILABLE`
- **THEN** 壳显示人话错误，控件仍是切换前的模型，网络里只有一次 `POST .../model`，没有第二次请求，也没有 `POST /api/sessions`

#### Scenario: 没有档案时只显示当前模型

- **WHEN** `Settings.profiles` 为空
- **THEN** 下拉只有当前模型与「到设置里添加模型配置」的提示，不显示伪造候选，也不自动发请求

## MODIFIED Requirements

### Requirement: 会话头

中栏画布顶部、视图 tab 之上 SHALL 常驻当前会话的会话头，取代既有「会话 <title>」那一行；标题元素 SHALL 继续带 `data-testid="canvas-current"`，`status === "ended"` 时 SHALL 继续渲染 `readonly-badge`「只读回放」。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只由 `canvas-empty` 表达）。会话头数据只来自 `projection.records`（MUST NOT 用按回放游标裁剪的记录）与 `GET /api/sessions` 条目，MUST NOT 因渲染会话头发起任何网络请求。

会话头 SHALL 显示：标题（会话条目 `title` → `session_id` 前 8 位 → 「会话」）、`session_id` 短形（前 8 位，等宽，`title` 给完整 id）、工作区（`session/start.payload.workspace` → 会话条目 `workspace` → 「宿主默认目录」）、模型组合（最后一条带 `provider` 的 `model/request` 的 `provider` / `model` → `session/start.payload` 的 `provider` / `model`；`model` 非空显示 `provider/model`，为空时只显示 `provider`）、权限（审批 `ask`/`auto` 与沙箱三值）、状态徽标（与左栏同一 `SessionBadge` 分类，传同一 `decidedApprovals` 乐观集合）。字段缺失 SHALL 渲染 `—`（工作区缺失渲染「宿主默认目录」），MUST NOT 用默认值、当前设置或其它会话的值补齐。`sandbox === "danger-full-access"` 时 SHALL 另渲染常驻红色「完全访问」徽标（与状态徽标分离，`data-testid="session-header-danger"`）。每个字段的 `title` SHALL 给出原始值或全文（标题、路径、`approval=` / `sandbox=` 原文），保证界面可追溯到日志。只读与已结束会话 SHALL 同样按历史投影里最后一条带选择的 `model/request` → `session/start` 渲染；这些记录不在已加载窗口内时按缺失处理。切换会话时头部 SHALL 随会话重算，MUST NOT 重建画布与 composer 的 DOM 身份。

#### Scenario: 会话头显示会话事实

- **WHEN** 打开一个 `session/start.payload` 含 `provider:"mock"`、`model:"mock"`、`sandbox:"workspace-write"`、`approval:"ask"`、`workspace:"/tmp/ws"` 的会话
- **THEN** 头部依次显示标题、`id` 前 8 位、`/tmp/ws`、`mock/mock`、审批「询问」、沙箱「工作区可写」与状态徽标；`title` 分别含完整 id、完整路径与 `approval=ask` / `sandbox=workspace-write`

#### Scenario: 切换后会话头与 composer 一致

- **WHEN** 会话从模型 A 切到 B 并跑完一轮
- **THEN** 头部的模型组合显示 B，与 composer 的模型控件相同；MUST NOT 仍显示 `session/start` 的 A

#### Scenario: 缺字段不猜

- **WHEN** 会话日志的已加载窗口里没有 `session/start`，只有消息与工具事件
- **THEN** 头部仍显示会话条目里的标题与状态，工作区按条目 `workspace` 或「宿主默认目录」，模型/审批/沙箱显示 `—`，不发起补拉请求

#### Scenario: 状态徽标与侧栏同源

- **WHEN** 当前会话存在未闭合的 `approval/request`
- **THEN** 头部徽标为琥珀「等待审批」，与左栏该行状态文案一致；收到 `approval/response` 后转为「运行中」或「空闲」

#### Scenario: 回放不影响会话头

- **WHEN** 在轨迹页回放历史事件
- **THEN** 会话头仍显示当前会话的事实与 live 状态，不随回放游标改变

#### Scenario: 危险档位常驻红徽标

- **WHEN** 打开一个 `session/start.payload.sandbox` 为 `danger-full-access` 的会话
- **THEN** 头部出现红色「完全访问」徽标（`session-header-danger`），状态徽标仍按 `pending/running/idle/ended` 独立着色

#### Scenario: 空态不渲染会话头

- **WHEN** 删除当前会话或未选中任何会话
- **THEN** 页面只显示 `canvas-empty`，不渲染 `session-header`，也不出现只有 `—` 的空头部

### Requirement: 设置面板与主题

壳 SHALL 在左栏底部提供「设置」入口，打开轻量面板，至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `window` / `reserve` 的具名组合，其中 `window` 是该模型的最大上下文、`reserve` 是保留预算）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（主题）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。档案里的 `window` / `reserve` 坏值（非正整数、`window <= reserve`）SHALL 在读取时丢弃该键、保留档案其余字段，MUST NOT 阻塞加载。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。宿主状态 SHALL 如实显示 `capabilities`；缺失字段显示 `—`，`approval_timeout_seconds == 0` 显示「无限」。「流式回到底部」偏好不在本 change（deferred）。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 无密钥值控件

- **WHEN** 打开设置面板并遍历所有输入控件
- **THEN** 不存在任何以密钥值为初值或提交目标的输入；`api_key_env` 只接收变量名

#### Scenario: 档案带最大上下文

- **WHEN** 在设置里保存一条档案，`window` 填 `128000`、`reserve` 填 `4096`，随后新建或切换会话
- **THEN** 新建请求体与 `POST .../model` 请求体都带这两个值；刷新后档案仍保留它们

#### Scenario: 档案预填新建面板

- **WHEN** 在设置中保存档案「验证端点 qwen」并新建任务
- **THEN** 新建面板的 provider/model/base_url/api_key_env/proxy 预填该档案值

#### Scenario: 跟随系统

- **WHEN** 主题为 `system` 且系统配色在浅色与深色间切换
- **THEN** 根元素 `data-theme` 与 `color-scheme` 同步变化，无需刷新

#### Scenario: 主题持久化

- **WHEN** 选择「深色」后刷新页面
- **THEN** 页面仍为深色，且未发出任何与主题相关的请求

#### Scenario: 没有自动折叠开关

- **WHEN** 打开设置面板的「对话显示」组
- **THEN** 只有主题选项，没有「对话流节点自动折叠」开关；localStorage 里不存在该偏好键

#### Scenario: 宿主状态只读

- **WHEN** 打开设置面板查看宿主状态
- **THEN** 数值来自 `GET /health`；缺失字段显示 `—`；`approval_timeout_seconds` 为 0 时显示「无限」；面板内没有修改 host 参数的控件

### Requirement: 工作区与工作区默认值

壳 SHALL 维护工作区实体：`Workspace{ id, path, title, defaults, createdAt }`，`defaults` 可含 `preset`（必填，缺省 `standard`）、`profile`、`provider`、`model`、`base_url`、`api_key_env`、`proxy`、`fixture`、`append_system_prompt`、`max_steps`、`window`、`reserve`；全局状态为 `WorkspaceState{ version: 1, workspaces[], order[], lastSelectedWorkspaceId? }`。本文的「工作区」SHALL 指壳侧实体；「工作区」MUST NOT 与会话的 `workspace` 字段混用——后者是宿主返回的目录字符串，归属判定 SHALL 是「规范化后的字符串相等」。工作区 MUST NOT 有「用户级」形态或 `userLevelSessionIds` 之类的会话认领集合——会话的 `workspace` 字段不匹配任何工作区 `path` 的会话一律归派生的「未分组」组。`path` SHALL 是**绝对路径**（以 `/` 开头），并规范化（去首尾空白、去尾斜杠）；非绝对路径 SHALL 被拒绝并在面板上提示；MUST NOT 在前端做 `realpath` 归一。工作区 SHALL 持久化在 `shell:workspaces:1`，读写只出现在 `runtime/prefs.ts`；`core` MUST NOT 触碰 DOM 或 `localStorage`，`stores` MUST NOT 直接读写 `localStorage`。工作区状态 MUST NOT 进入会话日志、MUST NOT 产生任何 durable 事件（不变量 A 不受影响）。

新建会话的字段解析 SHALL 是两级 + 宿主兜底：**工作区 `defaults` → 全局默认 `Settings`（`profiles[]` 与 `defaults`，持久化键 `shell:settings:1`）→ 宿主默认**，逐键取第一个有值者；`window` / `reserve` 在全局默认之前插入**选中 profile 的同名字段**（工作区 `defaults` → 选中 profile → `settings.defaults` → 宿主默认）。MUST NOT 把「工作区里没写」当作「清空」，工作区删键 SHALL 回落到全局默认。全局默认 SHALL 只是配置层，MUST NOT 在侧栏占工作区位置、MUST NOT 被当作可选中工作区或拥有「＋」。

选中态 SHALL 持久化：`lastSelectedWorkspaceId` 与工作区清单存在同一份 `WorkspaceState` 里，任一时刻的选中变化（点选组头、点工作区组头「＋」、菜单「设为默认工作区」）SHALL 写回该字段；取消选中（点「未分组」组头）SHALL 删除该键。刷新后 SHALL 回到 `lastSelectedWorkspaceId`；没有该键、或它指向已不存在的工作区时，刷新后 SHALL 是没有选中工作区（顶部「新会话」落「未分组」）。

`id` 由 `stores` 生成（`crypto.randomUUID()`）并在调用 `core` 时作为入参注入（`core` 不取时钟、不取随机数）。`upsertWorkspace` 的合并语义 SHALL 是**按键合并**：入参中出现的键覆盖，未出现的键保留原值（建工作区表单只带 `path/title/preset/profile`，MUST NOT 清空已有的 `max_steps` 等字段）。

工作区默认值 SHALL 只在**新建会话**时读取，MUST NOT 影响已存在或运行中的会话；已存在会话的模型 SHALL 只经 composer 的模型选择切换（见「composer 模型选择与会话内切换」），MUST NOT 因工作区默认值变化而改变。`order` 的损坏项 SHALL 在读取时修复（丢弃不存在的 id、把缺失的工作区追加到尾部）；`lastSelectedWorkspaceId` 指向不存在的工作区时 SHALL 丢弃该键。持久化内容非法（坏 JSON、错版本、越界预设、缺字段）时，壳 SHALL 回落为空工作区集合并照常启动，MUST NOT 抛错或阻塞渲染；写入失败 MUST NOT 影响交互。

#### Scenario: 同路径复用且不清空未出现的键

- **WHEN** 已存在路径 `/w/a` 的工作区（`max_steps=8`），用户再次以路径 `/w/a/` 新建工作区并只填标题
- **THEN** 不新增第二条记录，`id`、`createdAt` 与 `max_steps=8` 全部保留，标题被更新

#### Scenario: 相对路径被拒绝

- **WHEN** 在新建工作区面板里填 `./work`
- **THEN** 提交被拒绝并提示「必须是绝对路径」，不发出任何创建请求

#### Scenario: 刷新后工作区与选中态一致

- **WHEN** 建好两个工作区，点选 B 的组头（或对 B 选「设为默认工作区」）后刷新页面
- **THEN** 工作区、组顺序、`lastSelectedWorkspaceId` 与刷新前一致，且顶部「新会话」落到 B

#### Scenario: 坏存储不阻塞启动

- **WHEN** `localStorage["shell:workspaces:1"]` 是非法 JSON、`version` 不为 1、或某工作区 `preset` 越界
- **THEN** 页面正常渲染出会话列表，非法条目被丢弃（整体非法则为空工作区集合），没有未捕获异常

#### Scenario: 全局默认不占工作区位

- **WHEN** `WorkspaceState` 为空但 `Settings` 里有 `profiles` 与 `defaults`
- **THEN** 左栏只有「未分组」组，没有「用户级」组或任何以 `Settings` 命名的工作区

#### Scenario: 默认值不回溯

- **WHEN** 把一个工作区的默认模型从 M1 改成 M2，然后打开该工作区下一个已存在的会话
- **THEN** 不发出任何创建请求，该会话的模型组合不变，只有之后新建的会话使用 M2

#### Scenario: 会话内切换只经显式操作

- **WHEN** 用户在一个已存在会话里没有点模型控件，而工作区默认模型被改成 M2
- **THEN** 该会话的 `model/request` 仍使用原模型；只有点选控件才发出 `POST .../model`

#### Scenario: 工作区覆盖全局默认、缺键回落全局默认

- **WHEN** 全局默认 `Settings` 里 provider=mock、max_steps=8，工作区只写了 preset=只读
- **THEN** 该工作区新建会话的请求体是 `read-only`/`ask` + `provider:"mock"` + `max_steps:8`；把工作区里的 preset 删掉后又回到全局默认的预设

#### Scenario: 窗口取选中档案

- **WHEN** 选中档案 `window=32000`，工作区 `defaults` 没写 `window`，全局默认写 `window=128000`
- **THEN** 新建请求体的 `window` 是 32000（工作区 → 档案 → 全局默认）；工作区显式写 `window=8000` 时以 8000 为准

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量，按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；字段只接受正整数，`input_tokens` 为整数时直接作未缓存输入，否则按 `max(prompt_tokens - cache_read, 0)` 计算；`output_tokens` 缺省或为 0 时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径：它与所在步共用 `step_id`，按同键后写替换，通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0），**该判据以未触发分页（`projection.foldedTurns == 0`）为前提**；`foldedTurns > 0` 时壳 SHALL 在计量条与账单同时标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话，其合计只承诺等于同一已加载前缀按同一规则聚合的结果。无任何 usage 时计量 SHALL 显示 `—`，MUST NOT 估算。

窗口占用 SHALL 以**最后一条带 `window` 的 `model/request`** 的 `window` 为分母、以同一记录的 `reserve` 为保留线（没有这样的记录时回落 `session/start.payload.window` 与 `reserve`），以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子（cache 桶属于输入）；占用率 `>80%` SHALL 转琥珀、`>95%` SHALL 转红并附超窗风险提示。缺 `window` 或无 usage 时 MUST NOT 渲染占用条；`window <= 0` 时 MUST NOT 渲染占用条。占用条的 `title` SHALL 同时给出 `已用 / window / reserve` 三个精确值，MUST NOT 只给前两项。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行：`shadowed_range` 是 `{start, end}` 的 seq 闭区间，头行显示区间内 durable 记录条数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；`start`/`end` 非整数或 `start > end` 时 SHALL 显示「已压缩」并禁止展开。该行 MUST NOT 替换其上方的 transcript，也 MUST NOT 随 `turn/end` 的过程区折叠而消失。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。流式速率 SHALL 按 ADR-0063 只在步定稿后用真实 usage 与实测时间差显示；「定稿」指该步已出现任意 `model/response`（无论有无 usage）或 `step/end`，「流式中」指两者都未出现，流式中显示 `…`；composer 常驻区 SHALL 显示**最近一个定稿步**的速率，MUST NOT 显示 `0` 或从字符数估算的值。定稿但无 usage 的步（取消、provider 失败、上下文溢出）SHALL 视为无速率，MUST NOT 让 `…` 残留。当该步 `usage.reasoning_tokens > 0` 且同时存在非空 `reasoning-delta` 与 `text-delta` 的首末时间边界时，SHALL 分列「思考 R tok/s · 正文 T tok/s」：`R = reasoning_tokens ÷ 思考 delta 首末秒差`，`T = max(output - reasoning_tokens, 0) ÷ 正文 delta 首末秒差`；任一条件不满足时 SHALL 只显示单一输出速率 `output ÷ 首末 chunk 秒差`，没有 chunk 时用 `model/request` → `model/response` 的 ts 差（与轨迹页同分母），MUST NOT 用比例拆分伪造正文/思考 token 数。压缩记录 MUST NOT 使整个 `step_id` 被排除在速率之外（内核里压缩与正式响应共用 `step_id`）：只跳过 `purpose == "compaction"` 的记录本身；仅当该 `step_id` 的全部记录都是压缩时才不产出速率。速率是观测值，MUST NOT 参与预算判断。

#### Scenario: 同一步后写替换

- **WHEN** 同一 `step_id` 先后有 usage `output=10` 与 `output=12` 的两条 `model/response`
- **THEN** 该步只计 12，总量不重复累加 10

#### Scenario: 与 CLI 零误差

- **WHEN** 会话未触发分页（`foldedTurns == 0`），对同一份真实日志分别运行 `minihns usage` 与壳内计量
- **THEN** 四桶总量逐项相等，steps 的 `step_id` 集合相同

#### Scenario: 分页后的窗口合计

- **WHEN** 业务事件超过分页阈值、`foldedTurns > 0`
- **THEN** 计量条与账单一同标注「窗口合计 / 已折叠 N 轮」，不出现「本会话全量」措辞；合计等于当前已加载记录的聚合

#### Scenario: 缺 usage 不猜

- **WHEN** 会话尚无带 usage 的 `model/response`
- **THEN** 计量显示 `—`，窗口占用条不渲染

#### Scenario: 窗口阈值

- **WHEN** 最近一次 usage 的分子占 `window` 的 81% 与 96%
- **THEN** 前者显示琥珀态，后者显示红色态与超窗风险提示；reserve 线位置为 `reserve/window`；占用条 `title` 含 `已用 / window / reserve` 三个值

#### Scenario: 速率分列

- **WHEN** 某定稿步 `usage.output=10`、`reasoning_tokens=4`，思考 delta 跨 1s、正文 delta 跨 2s
- **THEN** composer 显示「思考 4 tok/s · 正文 3 tok/s」；总量仍只按 `output=10` 计一次

#### Scenario: 速率缺边界不分列

- **WHEN** 该步没有 `reasoning_tokens`，或只有正文 delta 没有思考 delta
- **THEN** composer 只显示一个输出速率，不出现「思考」字样

#### Scenario: 流式中显示省略号

- **WHEN** 新一步已见 `model/request` 或 delta，但既无 `model/response` 也无 `step/end`
- **THEN** 速率位显示 `…`，不沿用上一步的数字，也不显示 `0 tok/s`

#### Scenario: 取消后省略号收敛

- **WHEN** 一步在流式中被取消，收尾写出无 usage 的 `model/response`，或 provider 失败只写 `step/end`
- **THEN** 速率位不再显示 `…`，也不显示 `0 tok/s`，而是无速率（不渲染）

#### Scenario: 压缩发生的步仍可算速率

- **WHEN** 某步装配时先发生压缩（同 `step_id` 的 `purpose=compaction` 请求/响应），随后该步正常流式并定稿 `output=20`
- **THEN** 该步速率按 `output=20` 正常显示；压缩记录不使整个 `step_id` 被排除

#### Scenario: 压缩行不替换 transcript

- **WHEN** 收到 `compaction/summary {shadowed_range: {start: 10, end: 19}, tokens_before: 1000, tokens_after: 220, summary: "…"}`
- **THEN** 画布在该 seq 位置出现一条折叠行，头行显示区间内 10 条 durable 记录与 `1000 → 220 token`；展开显示摘要；`seq < 10` 的消息仍全部可见，轮末折叠后该行仍在

#### Scenario: 压缩区间非法

- **WHEN** `shadowed_range` 不是 `{start:int,end:int}` 或 `start > end`
- **THEN** 显示「已压缩」且禁止展开，画布不崩溃

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

#### Scenario: 切换模型后占用条换分母

- **WHEN** 会话从 `window=128000` 的模型切到 `window=32000` 的模型并跑完一轮
- **THEN** 占用条的分母是 32000、保留线取新 `reserve`；`title` 的「已用 / window / reserve」三项都按新窗口，不出现旧窗口的占用率
