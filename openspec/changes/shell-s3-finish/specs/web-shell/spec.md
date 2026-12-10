## ADDED Requirements

### Requirement: 记忆注入徽标

壳 SHALL 在会话头显示「记忆」徽标，唯一数据源是当前轮（最近一次 `turn/start` 之后，缺失时取全部）的 durable `memory/loaded` 记录。索引模式（`payload.kind == "index"`）SHALL 从 `payload.content` 中的 `topics/<slug>.md` 链接去重计数 topic 并列出；非索引模式 SHALL 只显示记忆文件名，不显示 topic 数。零条 `memory/loaded` 时徽标 MUST NOT 占 DOM；`payload.truncated == true` 时 SHALL 标注「已截断」。壳 MUST NOT 读取当前磁盘记忆文件、MUST NOT 为徽标发起任何新增网络请求（含 `/artifacts` 与 `/projections`）。畸形 payload SHALL 降级为只显示 `scope`，MUST NOT 使画布崩溃。只读回放的徽标结果 SHALL 与直播一致。

#### Scenario: 零注入隐藏

- **WHEN** 当前会话没有任何 `memory/loaded`
- **THEN** 会话头不出现记忆徽标

#### Scenario: 按当前轮计数

- **WHEN** 上一轮注入 2 个 topic、当前轮 `turn/start` 后注入 1 个 topic
- **THEN** 徽标显示当前轮的 1 个 topic，不累计上一轮

#### Scenario: 多 scope

- **WHEN** 同一轮同时有 `scope="project"` 与 `scope="user"` 的 `memory/loaded`
- **THEN** 徽标同时列出两个 scope，topic 按各自 `content` 计数

#### Scenario: 非索引模式

- **WHEN** `memory/loaded` 没有 `kind="index"`
- **THEN** 徽标显示记忆文件名，不显示 topic 计数

#### Scenario: 坏 payload 不崩溃

- **WHEN** `content` 不是字符串或 `scope` 缺失
- **THEN** 徽标降级显示可用的 scope 或隐藏，画布其余部分正常渲染

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量，按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条 SHA**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；`input_tokens` 缺省时按 `prompt_tokens - cache_read` 计算，`output_tokens` 缺省时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0）。无任何 usage 时计量 SHALL 显示 `—`，MUST NOT 估算。

窗口占用 SHALL 以 `session/start.payload.window` 为分母、`reserve` 为保留线，以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子；占用率 `>80%` SHALL 转琥珀、`>95%` SHALL 转红并附超窗风险提示。缺 `window` 或无 usage 时 MUST NOT 渲染占用条。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行，头行显示被压缩条目数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；MUST NOT 替换其上方的 transcript。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。流式速率 MAY 只在步定稿后显示，MUST NOT 参与预算判断。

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

- **WHEN** 收到 `compaction/summary {shadowed_range, tokens_before, tokens_after, summary}`
- **THEN** 画布在该 seq 位置出现一条可展开的折叠行，其上方的消息与工具行仍全部可见

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

### Requirement: 轨迹导航与回放

壳 SHALL 在会话体提供「轨迹」视图页签（保留既有「对话 / 事件」）。轨迹 SHALL 按 durable 事件把记录分为 Turn 与 Step 两层：`turn/start` 开新 Turn，`turn/end` 收口；非 compaction 的 `model/request` 开新 Step；该步的 `model/response`、`tool/call`、`tool/result` 归入对应 Step。事务性 `model/request(purpose="compaction")` SHALL 不新增 Step。轨迹 SHALL 显示指标 chips：总时长（首末 durable `ts` 差）、轮数、步数、工具调用数，计数 SHALL 与回放口径一致。工具行 SHALL 内联 `tool/call` 参数 JSON 与 `tool/result` 摘要，点击 SHALL 打开右栏工具详情。未知或畸形 payload MUST NOT 使轨迹崩溃。

轨迹 SHALL 提供「重放」：按 `seq` 前缀在画布上动画重演已加载的 durable 记录，速度可选 1x / 2x / 4x；回放 MUST 只做客户端重投影，MUST NOT 发请求、MUST NOT 移动连接游标、MUST NOT 写日志。回放期间 composer SHALL 禁用并说明原因；停止或结束后 SHALL 立即恢复完整投影与实时尾部，期间到达的 live 帧 MUST NOT 丢失。

#### Scenario: 轮与步分组

- **WHEN** 回放一个含 2 轮、每轮 2 个模型步与 3 次工具调用的会话
- **THEN** 轨迹显示 2 个 Turn、4 个 Step、工具调用 chip 为 3，总时长等于首末记录时间差

#### Scenario: 工具参数到结果

- **WHEN** 点击轨迹中一次 `tool/call(bash)` 行
- **THEN** 右栏打开该 `tool_call_id` 的工具详情，轨迹内联显示参数 JSON 与结果摘要

#### Scenario: 回放前缀推进

- **WHEN** 点击「重放」并选择 2x
- **THEN** 画布按 seq 逐段增加已显示记录，不一次性跳到末尾，且期间零新增网络请求

#### Scenario: 回放恢复不丢 live

- **WHEN** 回放进行中到达新的 durable 帧，随后停止回放
- **THEN** 画布恢复到包含该新帧的最新尾部，记录无丢失、无重复

#### Scenario: 只读会话可回放

- **WHEN** 打开一个已结束会话并进入轨迹页
- **THEN** 轨迹与重放可用，且全程无写请求

### Requirement: 设置面板与主题

壳 SHALL 在左栏底部提供「设置」入口，打开轻量面板，至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` 的具名组合）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（节点自动折叠、主题、跟随底部）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

「对话流节点自动折叠」默认开启；关闭时轮结束后 SHALL 保留过程行（思考/工具/重试等）为可见，开启时保持既有轮末折叠行为。该开关只影响本地视图。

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
- **THEN** 数值来自 `GET /health`；缺失字段显示 `—`；面板内没有修改 host 参数的控件
