## ADDED Requirements

### Requirement: 记忆注入徽标

壳 SHALL 在会话头显示「记忆」徽标，唯一数据源是 durable `memory/loaded`：**每个 scope 取最新一条**（`removed: true` 表示该 scope 已移除），与内核 `MemoryState` 的可见口径一致，MUST NOT 以「最近一次 `turn/start` 之后」过滤。索引模式（`payload.kind == "index"`）SHALL 从 `payload.content` 中的 `topics/<slug>.md` 链接去重计数 topic 并列出；非索引模式 SHALL 只显示记忆文件名，不显示 topic 数。无可见记录时徽标 MUST NOT 占 DOM；`payload.truncated == true` 时 SHALL 标注「已截断」。同一 scope 被压缩遮蔽后重发的新记录 SHALL 替换旧记录，不累加。壳 MUST NOT 读取当前磁盘记忆文件、MUST NOT 为徽标发起任何新增网络请求（含 `/artifacts` 与 `/projections`）。畸形 payload SHALL 降级为只显示 `scope`，MUST NOT 使画布崩溃。只读回放的徽标结果 SHALL 与直播一致。

#### Scenario: 零注入隐藏

- **WHEN** 会话没有任何 `memory/loaded`
- **THEN** 会话头不出现记忆徽标

#### Scenario: 每 scope 取最新

- **WHEN** 同一 `scope="project"` 先后有两条 `memory/loaded`（第二条是压缩后重发）
- **THEN** 徽标只按第二条计数，不把两条的 topic 相加

#### Scenario: 移除 scope

- **WHEN** 最新 `memory/loaded` 对该 `scope` 带 `removed: true`
- **THEN** 徽标不再列出该 scope

#### Scenario: 多 scope

- **WHEN** 同一会话有 `scope="project"` 与 `scope="user"` 的 `memory/loaded`
- **THEN** 徽标同时列出两个 scope，topic 按各自最新 `content` 计数

#### Scenario: 非索引模式

- **WHEN** `memory/loaded` 没有 `kind="index"`
- **THEN** 徽标显示记忆文件名，不显示 topic 计数

#### Scenario: 坏 payload 不崩溃

- **WHEN** `content` 不是字符串或 `scope` 缺失
- **THEN** 徽标降级显示可用的 scope 或隐藏，画布其余部分正常渲染

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量，按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；字段只接受正整数，`input_tokens` 为整数时直接作未缓存输入，否则按 `max(prompt_tokens - cache_read, 0)` 计算；`output_tokens` 缺省或为 0 时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0）。无任何 usage 时计量 SHALL 显示 `—`，MUST NOT 估算。

窗口占用 SHALL 以 `session/start.payload.window` 为分母、`reserve` 为保留线，以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子（cache 桶属于输入）；占用率 `>80%` SHALL 转琥珀、`>95%` SHALL 转红并附超窗风险提示。缺 `window` 或无 usage 时 MUST NOT 渲染占用条；`window <= 0` 时 MUST NOT 渲染占用条。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行：`shadowed_range` 是 `{start, end}` 的 seq 闭区间，头行显示区间内 durable 记录条数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；`start`/`end` 非整数或 `start > end` 时 SHALL 显示「已压缩」并禁止展开。该行 MUST NOT 替换其上方的 transcript，也 MUST NOT 随 `turn/end` 的过程区折叠而消失。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。流式速率 SHALL 按 ADR-0063 只在步定稿后用 `usage.output ÷ (首末 chunk 时间差)` 显示，流式中显示 `…`；它是观测值，MUST NOT 参与预算判断。

#### Scenario: 同一步后写替换

- **WHEN** 同一 `step_id` 先后有 usage `output=10` 与 `output=12` 的两条 `model/response`
- **THEN** 该步只计 12，总量不重复累加 10

#### Scenario: 与 CLI 零误差

- **WHEN** 对同一份真实会话日志分别运行 `minihns usage` 与壳内计量
- **THEN** 四桶总量逐项相等，steps 的 `step_id` 集合相同

#### Scenario: 缺 usage 不猜

- **WHEN** 会话尚无带 usage 的 `model/response`
- **THEN** 计量显示 `—`，窗口占用条不渲染

#### Scenario: 窗口阈值

- **WHEN** 最近一次 usage 的分子占 `window` 的 81% 与 96%
- **THEN** 前者显示琥珀态，后者显示红色态与超窗风险提示；reserve 线位置为 `reserve/window`

#### Scenario: 压缩行不替换 transcript

- **WHEN** 收到 `compaction/summary {shadowed_range: {start: 10, end: 19}, tokens_before: 1000, tokens_after: 220, summary: "…"}`
- **THEN** 画布在该 seq 位置出现一条折叠行，头行显示区间内 10 条 durable 记录与 `1000 → 220 token`；展开显示摘要；`seq < 10` 的消息仍全部可见，轮末折叠后该行仍在

#### Scenario: 压缩区间非法

- **WHEN** `shadowed_range` 不是 `{start:int,end:int}` 或 `start > end`
- **THEN** 显示「已压缩」且禁止展开，画布不崩溃

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

### Requirement: 轨迹导航与回放

壳 SHALL 在会话体提供「轨迹」视图页签（保留既有「对话 / 事件」）。轨迹 SHALL 按 durable 事件把记录分为 Turn 与 Step 两层：`turn/start` 开新 Turn，`turn/end` 收口；非 compaction 的 `model/request` 开新 Step；该步的 `model/response`、`tool/call`、`tool/result` 归入对应 Step。事务性 `model/request(purpose="compaction")` SHALL 不新增 Step。轨迹 SHALL 显示指标 chips：总时长（首末 durable `ts` 差）、轮数、步数、工具调用数，计数 SHALL 与回放口径一致。每条记录 SHALL 带可见角色标签：`session/start` 为 SYSTEM，注入类用户消息（`memory/loaded`、`workspace-instructions`、`skill-catalog`）为 CONTEXT，普通用户消息为 USER，`model/response` 为 ASSISTANT，工具事件为 TOOL；不同角色 SHALL 有可见的颜色或底纹区分（PRD 点名的 SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 着色流）。工具行 SHALL 内联 `tool/call` 参数 JSON 与 `tool/result` 摘要，点击 SHALL 打开右栏工具详情。未知或畸形 payload MUST NOT 使轨迹崩溃。

轨迹 SHALL 提供「重放」：按 `seq` 前缀在画布上动画重演已加载的 durable 记录，速度可选 1x / 2x / 4x；节拍 SHALL 落在非 chunk 记录上，`assistant/chunk` 随所在前缀一起显示。回放 MUST 只做客户端重投影，MUST NOT 发请求、MUST NOT 移动连接游标、MUST NOT 写日志。回放期间 composer SHALL 禁用并说明原因；切换会话或离开视图 SHALL 先停止回放并清除定时器。停止或结束后 SHALL 立即恢复完整投影与实时尾部，期间到达的 live 帧 MUST NOT 丢失。

#### Scenario: 轮与步分组

- **WHEN** 回放一个含 2 轮、每轮 2 个模型步与 3 次工具调用的会话
- **THEN** 轨迹显示 2 个 Turn、4 个 Step、工具调用 chip 为 3，总时长等于首末记录时间差

#### Scenario: 角色着色

- **WHEN** 轨迹同时含 `session/start`、`memory/loaded`、普通 `user/message`、`model/response` 与 `tool/call`
- **THEN** 五行分别显示 SYSTEM / CONTEXT / USER / ASSISTANT / TOOL 标签，且标签样式互不相同

#### Scenario: 工具参数到结果

- **WHEN** 点击轨迹中一次 `tool/call(bash)` 行
- **THEN** 右栏打开该 `tool_call_id` 的工具详情，轨迹内联显示参数 JSON 与结果摘要

#### Scenario: 回放前缀推进

- **WHEN** 点击「重放」并选择 2x
- **THEN** 画布按 seq 逐段增加已显示记录，不一次性跳到末尾，且期间零新增网络请求

#### Scenario: 回放恢复不丢 live

- **WHEN** 回放进行中到达新的 durable 帧，随后停止回放
- **THEN** 画布恢复到包含该新帧的最新尾部，记录无丢失、无重复

#### Scenario: 切换会话停回放

- **WHEN** 回放进行中切换会话或离开轨迹视图
- **THEN** 回放停止，之后不再有待触发的回放 tick，也不影响新会话

#### Scenario: 只读会话可回放

- **WHEN** 打开一个已结束会话并进入轨迹页
- **THEN** 轨迹与重放可用，且全程无写请求

### Requirement: 设置面板与主题

壳 SHALL 在左栏底部提供「设置」入口，打开轻量面板，至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` 的具名组合）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（节点自动折叠、主题）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。宿主状态 SHALL 如实显示 `capabilities`；缺失字段显示 `—`，`approval_timeout_seconds == 0` 显示「无限」。「流式回到底部」偏好不在本 change（deferred）。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

「对话流节点自动折叠」默认开启；关闭时任务头退化为只读统计条、过程行始终可见，开启时按「过程状态行与任务完成折叠」收起已办完的轮。该开关只影响本地视图。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 无密钥值控件

- **WHEN** 打开设置面板并遍历所有输入控件
- **THEN** 不存在任何以密钥值为初值或提交目标的输入；`api_key_env` 只接收变量名

#### Scenario: 档案预填新建面板

- **WHEN** 在设置中保存档案「验证端点 qwen」并新建任务
- **THEN** 新建面板的 provider/model/base_url/api_key_env/proxy 预填该档案值

#### Scenario: 跟随系统

- **WHEN** 主题为 `system` 且系统配色在浅色与深色间切换
- **THEN** 根元素 `data-theme` 与 `color-scheme` 同步变化，无需刷新

#### Scenario: 主题持久化

- **WHEN** 选择「深色」后刷新页面
- **THEN** 页面仍为深色，且未发出任何与主题相关的请求

#### Scenario: 自动折叠开关

- **WHEN** 关闭「对话流节点自动折叠」并回放一个已结束轮
- **THEN** 该轮的思考/工具过程行在轮末仍可见；重新开启后恢复折叠

#### Scenario: 宿主状态只读

- **WHEN** 打开设置面板查看宿主状态
- **THEN** 数值来自 `GET /health`；缺失字段显示 `—`；`approval_timeout_seconds` 为 0 时显示「无限」；面板内没有修改 host 参数的控件

## MODIFIED Requirements

### Requirement: 事件时间线最小版

会话体 SHALL 至少提供「对话 / 事件」两个视图 tab，并 SHALL 另有「轨迹」页签（见「轨迹导航与回放」）。事件视图 SHALL 按 `seq` 一行显示 `seq`、事件类型与摘要，点击一行 SHALL 展开该帧 JSON；SHALL 提供按事件类型筛选。未知的 durable 类型 SHALL 照样显示（不丢弃、不使视图崩溃）；无 `id` 的 ephemeral 帧 MUST NOT 进入事件时间线，`stream/end` 只作为连接状态呈现。画布中的每条消息 SHALL 可跳到事件视图中对应的 `seq` 行。

#### Scenario: 按 seq 展示全部 durable 类型

- **WHEN** 会话含 `session/start`、`user/message`、`turn/start`、`tool/call`、`tool/result`、`approval/request`、`error/*` 与一个未注册类型
- **THEN** 事件视图按 seq 逐行列出全部 durable 类型，未注册类型也可展开 JSON

#### Scenario: 来源可追溯

- **WHEN** 点击画布中某条用户消息的来源动作
- **THEN** 事件视图切换到该消息对应的 `seq` 行并展开

#### Scenario: 直播追加

- **WHEN** 事件视图打开时新的 durable 帧到达
- **THEN** 新行按 seq 追加在末尾，已有行的展开状态不被重置

### Requirement: 过程状态行与任务完成折叠

壳 SHALL 在「已见 `model/request` 且该步尚无任何 `assistant/chunk` / `tool/call`」时显示一行等首 token 状态行；首个 chunk 或 `tool/call` 到达后 SHALL 立即移除，MUST NOT 与思考行/正文并存。等首 token 超过 10s SHALL 追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接。连续 `model/retry` SHALL 折叠为一行状态行，显示「正在重试（第 n 次）」与已等待时长；后续尝试成功后 SHALL 保留静态「已重试」，MUST NOT 残留多个重试行。S1 MUST NOT 显示重试倒计时（`model/retry` 无 delay 字段）。

「任务」SHALL 以**整个会话**为边界：所有轮共用一个任务头，MUST NOT 每轮各出一个摘要。任务头 SHALL 永远排在对画布最前（在第一条消息之前），不得排在轮末。`turn/end` 之前任务头 SHALL 显示 `进行中 · {s}s…`，此后显示 `已完成 · 用时 {s}s`，两者都带 `{steps} 步 · {tool_calls} 次工具调用`；`s` 取首轮起点到最后一个 `turn/end` 的时长。任务头 SHALL 按整段会话的 `tool/call` 聚合人话统计（已编辑 N 个文件 / 已读取 N 个文件 / 已执行 N 条命令，零项省略；编辑按路径去重）。

当「对话流节点自动折叠」开启（默认）时，任务头 SHALL 收起**已办完的轮**的过程行（轮分隔、思考行、工具卡、重试行、被打断尝试行）；用户消息与助手回答 MUST NOT 折叠，`compaction/summary` 的 checkpoint 行、目标轮分隔线与错误横幅 MUST NOT 随任务头消失。当前进行中的那一轮 SHALL 保留其过程行可见，直到该轮 `turn/end`。该开关关闭时任务头 SHALL 只作统计条，过程行始终可见。点击任务头 SHALL 一次性展开或收起整段会话的过程行，MUST NOT 只作用于某一轮；工具卡自身的展开状态是组件本地状态，MUST NOT 随任务头联动。展开状态只存客户端，不写日志；折叠/展开 MUST NOT 改变事件时间线或来源 `seq`。任务头始终在最前，展开时不得让其上方的既有内容移位。

#### Scenario: 首 chunk 退场

- **WHEN** 收到 `model/request` 后 5 秒内收到第一条 `reasoning-delta`
- **THEN** 等首 token 状态行出现后由思考行接管并消失，两者不同时显示

#### Scenario: 重试折叠为一行

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** 画布只有一行重试状态，成功后变为静态「已重试」

#### Scenario: 一个会话只有一个任务头

- **WHEN** 同一会话跑完三轮，每轮 3 步、5 次工具调用，自动折叠开启
- **THEN** 画布只有**一个** `已完成` 任务头且位于最前，`steps` / `tool_calls` 是三段的和；本轮次的分隔与思考行、工具卡一并收起，回答正文仍完整可见

#### Scenario: 进行中的轮保留过程行

- **WHEN** 第二轮正在跑（已收到 `model/request` 与 `tool/call`），第一轮已 `turn/end`
- **THEN** 任务头显示 `进行中 · {s}s…`；第一轮过程行收起，第二轮的过程行可见

#### Scenario: 展开粒度是整个任务

- **WHEN** 点击 `已完成` 任务头
- **THEN** 整段会话所有轮的过程行一次展开/收起，而不是只展开某一轮；工具卡自身的展开状态不随之改变

#### Scenario: 关闭自动折叠

- **WHEN** 关闭「对话流节点自动折叠」后一轮收到 `turn/end`
- **THEN** 过程行始终可见，任务头退化为只读统计条（不是按钮），统计仍显示

#### Scenario: 收起过程不带走围栏与压缩行

- **WHEN** 折叠态下某轮含 `error/fence` 与 `compaction/summary`
- **THEN** 围栏卡不以其工具卡被收起为由重复出现在画布末尾；压缩 checkpoint 行仍可见

#### Scenario: 过程统计去重

- **WHEN** 同一轮对同一路径调用两次 `write`
- **THEN** 任务头显示「已编辑 1 个文件」，读取与命令按调用次数计

#### Scenario: 轮收尾后状态行退场

- **WHEN** 一轮在等首 token 或等审批时被 `POST /cancel` 打断，`turn/end` 到达
- **THEN** 画布状态行立刻消失（`derivePhase` 返回 null），MUST NOT 残留「正在等待模型响应」或「等待你的审批」；下一次 `model/request` 才重新出现状态行

### Requirement: 审批与问答接管 composer

`approval/request` 到达时，壳 SHALL 用审批条原位替换 composer 输入区（不新增画布占位卡）：显示被审工具名、命令或路径参数、理由标题与一次性 [批准] / [拒绝]；画布内对应工具卡 SHALL 只盖状态戳。点批准/拒绝 SHALL 走 `POST /api/sessions/{id}/approvals/{tool_call_id}`（`decision: "approve" | "deny"`）。宿主受理（2xx）SHALL 立刻收起接管条、恢复 composer 与原草稿，并把画布状态行从「等待你的审批」落回工具相位；durable `approval/response` 到达后 SHALL 以它定稿工具卡。MUST NOT 要求人点两次才生效，也 MUST NOT 在 `approval/response` 落盘前继续显示审批条。提交返回 `404`（其它客户端已裁决）时 MUST NOT 弹错误横幅，SHALL 让接管条优雅退场并以 durable 应答为准；提交失败（非 404）SHALL 保留接管条并显示错误。审批期间 MUST NOT 允许发送普通消息。

#### Scenario: 一次点击即受理

- **WHEN** 审批条显示时点击一次批准，宿主返回 202，此时 `approval/response` 尚未落盘
- **THEN** 审批条立即消失、composer 恢复、状态行不再显示「等待你的审批」；再次点击无处可点，不发第二次 `POST`

#### Scenario: 失败保留接管条

- **WHEN** 批准请求因网络或 5xx 失败
- **THEN** 审批条仍在原位、显示错误文案，允许重试
