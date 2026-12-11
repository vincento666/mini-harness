## MODIFIED Requirements

### Requirement: 过程状态行与轮完成折叠

壳 SHALL 以**轮**为过程分组的边界：每条 `turn/start` 产生一个轮级父行（`turn-group`），该轮其后的思考行、工具行、被打断尝试行、静态「已重试」行 SHALL 作为它的子行按发生顺序渲染；用户消息与助手回答 MUST NOT 属于子行，MUST NOT 被父行折叠；父行 MUST NOT 让消息移位。等待行与重试行 MUST NOT 建成画布子行。画布 MUST NOT 再出现会话级任务头，也 MUST NOT 另起一条独立的状态行：**运行中轮的父行本身就是状态行**，标题取当前相位词，位置在该轮全部内容之后的轮尾（输入坞上方、左对齐、随内容滚动，MUST NOT 吸顶或固定）。会话统计 SHALL 迁到各轮父行的元信息。

每个轮级父行（含运行中的最新一轮）SHALL 默认折叠，并 SHALL 提供唯一 disclosure 展开/收起；展开后 SHALL 只显示子行标题（子行在父行之前按原顺序出现），MUST NOT 顺带展开任何子行。`turn/end` 到达后父行 SHALL 就地收为结束态聚合标题并保持折叠。轮展开状态只存客户端，不写日志；折叠/展开 MUST NOT 改变事件时间线或来源 `seq`；MUST NOT 提供「关闭自动折叠」的用户开关（始终按轮折叠）。

父行标题 SHALL 分两态：运行中取 `derivePhase` 的当前相位词（与「状态行」是同一个元素，MUST NOT 另渲染一条重复状态行）；结束时按该轮实际发生的工具分类聚合——零分类用「已完成分析」，一类用其结束标签，两类用 `A和B`（两个标签都以「已」开头时第二个省略「已」，如 `已执行命令和读取文件`），三类逗号并列，超过三类取前三后加「等」；计数 MUST NOT 出现在标题里。

等首 token 超过 10s SHALL 在 composer 上方状态行追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接；该提示 SHALL 使用 `--fg-muted`，MUST NOT 使用琥珀等语义色。连续 `model/retry` SHALL 在 composer 上方状态行折叠为一条「正在重试（第 n 次）」+ 已等待时长；后续尝试成功后画布 SHALL 由静态「已重试」子行替代，MUST NOT 残留多个重试行。壳 MUST NOT 显示重试倒计时、剩余秒数或 `∞`（`model/retry` 无 delay 与上限字段），MUST NOT 为它们引入第二个计时节点。

时长 SHALL 锚定对应事实在客户端首次可见的时刻（MUST NOT 用日志 `ts`），父行按 `turn`、子行与 composer 状态行按各自 `seq` 重新锚定，向上取整到秒、1s 下限、无前导零；重放或刷新后锚点从客户端首次渲染起算——这是客户端事实，不是日志事实；`document.visibilityState !== 'visible'` 时时钟 MUST NOT 触发重渲染。

#### Scenario: 一轮一个父行

- **WHEN** 同一会话跑完三轮，每轮有工具调用
- **THEN** 画布只有三个 `turn-group` 父行，各自位于本轮全部内容之后的轮尾；不存在会话级任务头，也不存在画布尾部的状态行

#### Scenario: 所有轮默认折叠

- **WHEN** 最新一轮已收到 `model/request` 与 `tool/call`，`turn/end` 未到
- **THEN** 该 `turn-group` 默认折叠（子行不在 DOM），父行仍有唯一 disclosure 可展开；标题带扫光

#### Scenario: 点开父行不解开子行

- **WHEN** 点击任一父行展开
- **THEN** 子行标题出现，但每条工具子行的 `aria-expanded` 仍为 `false` 且无 `role="region"`

#### Scenario: 结束轮折叠且不吞消息

- **WHEN** 一轮收到 `turn/end`
- **THEN** 该轮父行折叠（子行不在 DOM），而该轮的用户消息与助手回答仍在原位置可见

#### Scenario: 等待与重试只在 composer 状态行

- **WHEN** 收到 `model/request` 后尚未收到首个 chunk，或收到 `model/retry`
- **THEN** 画布内没有等待/重试子行；composer 上方状态行显示对应相位与已等待时长，首个 chunk 或成功后换词/退场

#### Scenario: 等待提示不用语义色

- **WHEN** 等首 token 超过 10s
- **THEN** composer 状态行追加的提示为 `--fg-muted` 中性色，不是琥珀

#### Scenario: 重试不编倒计时

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** composer 状态行只有一条重试相位，文案含「正在重试（第 n 次）」与已等待时长，无倒计时与 `∞`；成功后该轮出现静态「已重试」子行

#### Scenario: 轮收尾后状态退场

- **WHEN** 一轮在等首 token 时被 `POST /cancel` 打断，`turn/end` 到达
- **THEN** composer 状态行立刻消失，该轮父行折叠为结束态标题，MUST NOT 残留「正在等待模型响应」

#### Scenario: 压缩行不随折叠消失

- **WHEN** 折叠态下某轮含 `error/fence` 与 `compaction/summary`
- **THEN** 压缩 checkpoint 行仍可见（它是画布行，不属于轮的子行）；围栏卡随其工具子行折叠，展开该轮后紧跟在该工具卡之后出现，MUST NOT 飘到画布末尾

### Requirement: 过程行统一视觉

本轮 SHALL 把画布内的过程节点统一到同一摘要行结构：行最小高度 32px、左右内边距 8px、圆角 6px、默认无边框无阴影无底色；hover 时底色 `--surface-hover`、摘要文字升一档；图标槽 16px 且颜色随文字；摘要 14px、元信息 12px；chevron 12px，展开时顺时针 90°，`prefers-reduced-motion` 下不播过渡。可收起的行 SHALL 只暴露一个 disclosure 控件；不可点开的行（若存在）MUST NOT 暴露 disclosure、chevron 或 `role="region"`。hover 作用域 SHALL 限于摘要行容器。展开体 SHALL 左缩进 24px、左侧 1px `--line` 引导线、上下内边距 4px，且 MUST NOT 再套卡片底色、圆角或边框；该引导线 SHALL 同时承担子行图标之间的竖向连接。展开时按 `Esc` SHALL 收起并把焦点还给该行控件。各节点既有的 `data-testid` 与 `data-*` 锚点 SHALL 保留；每行 SHALL 输出 `<testId>-surface` 与 `<testId>-summary` 两个测量锚点。

#### Scenario: 静置无卡片

- **WHEN** 打开任一含父行、工具子行与思考子行的会话
- **THEN** 各摘要行 `border-width` 全为 0、`box-shadow` 为 `none`、静置底色透明、`border-radius` 6px；单行节点高度落在 32–36px

#### Scenario: hover 只升一档

- **WHEN** 指针悬停在摘要行上（不在展开体上）
- **THEN** `-surface` 锚点底色变为 `--surface-hover`，`-summary` 锚点文字从 `--fg-secondary` 升到 `--fg`（非活跃父行从 `--fg-muted` 升到 `--fg-secondary`），图标 `color` 与摘要文字相同，不出现边框

#### Scenario: 展开体用引导线而非卡片

- **WHEN** 点击任一可收起行展开
- **THEN** `aria-expanded` 变 `true`；展开体左外边距 24px、左边框 1px、上下内边距 4px、自身无底色无圆角；chevron 旋转 90°

#### Scenario: Esc 收起并回焦

- **WHEN** 展开态下按 `Esc`
- **THEN** 节点收起，焦点回到该行的摘要按钮

#### Scenario: 减少动效

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 摘要行与展开体的 `transition-duration` 为 `0s`，chevron 仍能到达 90° 终态

#### Scenario: 锚点不退化

- **WHEN** 折叠或展开任一过程节点
- **THEN** 该节点仍带原 `data-testid`、`data-testid="<x>-surface"` 与 `data-testid="<x>-summary"`；工具行仍带 `data-name`（值仍为工具名）、`data-status` 与 `data-seq`，思考行仍带 `data-running` 与 `data-seq`

### Requirement: 工具卡片与详情

壳 SHALL 从 `tool/call` + `tool/result` + `tool/cancelled` 投影工具卡，生命周期四态（运行中 / 成功 / 失败 / 取消）只来自这三类 durable 事件。卡片 SHALL 使用统一纯模型并归入渲染意图：`bash` → terminal、`read` → read、`write` / `edit` → diff、`memory`/`grep`/`glob` → search、未注册工具名 → generic。折叠行 SHALL 给图标、工具名与人话摘要：运行中 `bash` = 「正在运行命令 · bash · {首行}」、`read` = 「正在读取文件 · read · {路径}」；成功 `bash` = 「已执行命令 · bash」、`read` = 「已读取文件 · read」、`write`/`edit` = 「已编辑 N 个文件 · {工具名}」；失败 = 「命令执行失败 · bash」/「编辑失败 N 个文件 · {工具名}」，失败卡与成功卡同高同密度。展开 SHALL 显示工具名、参数摘要、`tool/call.arguments` 全文与 `tool/result.content` 全文；`tool/result.outcome !== "OK"` SHALL 显示失败色，`tool/cancelled` SHALL 显示取消戳。工具名 MUST NOT 从卡片中消失（折叠行保留，展开体与来源仍可指认）。

每张卡 SHALL 有一个独立的「详情」按钮，点击在右栏打开工具详情，含四个 tab：Summary（人话摘要）、Payload（`tool/call.arguments`）、Result（`tool/result.outcome` + `content` + meta）、Timing（该 `step_id` 的 `step/start.ts` → `step/end.ts` 时长；未结束显示「进行中」）。S1 MUST NOT 显示 Schema tab（无工具描述协议来源）。右栏由独立按钮打开，点击摘要/chevron 只做行内展开。

#### Scenario: 每种工具都有渲染样例

- **WHEN** 依次回放 `bash`、`read`、`write`、`edit`、`grep`、`memory`、`goal`、`todo`、`ask_user`、`subagent`、未注册工具的 `tool/call` + `tool/result`
- **THEN** 每种至少渲染一张卡，未注册工具落通用卡，均不崩溃

#### Scenario: 失败同等可见

- **WHEN** `tool/result.outcome` 为非 `OK`（如 `PATH_NOT_FOUND`）
- **THEN** 卡片显示失败文案与失败色，高度与成功卡一致，结果全文可展开

#### Scenario: 取消戳

- **WHEN** 同一 `tool_call_id` 先有 `tool/call` 后有 `tool/cancelled`
- **THEN** 卡片显示取消态，不显示为成功

#### Scenario: 详情四 tab

- **WHEN** 点击某工具卡的「详情」按钮
- **THEN** 右栏显示 Summary / Payload / Result / Timing 四个 tab，且没有可编辑控件

#### Scenario: 工具名不消失

- **WHEN** 同上任一工具在运行中与定稿后各渲染一次
- **THEN** 折叠行文本都含该工具名，且 `data-name` 恒为工具名

### Requirement: 设置面板与主题

壳 SHALL 在左栏底部提供「设置」入口，打开轻量面板，至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` 的具名组合）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（主题）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。宿主状态 SHALL 如实显示 `capabilities`；缺失字段显示 `—`，`approval_timeout_seconds == 0` 显示「无限」。「流式回到底部」偏好不在本 change（deferred）。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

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

#### Scenario: 没有自动折叠开关

- **WHEN** 打开设置面板的「对话显示」组
- **THEN** 只有主题选项，没有「对话流节点自动折叠」开关；localStorage 里不存在该偏好键

#### Scenario: 宿主状态只读

- **WHEN** 打开设置面板查看宿主状态
- **THEN** 数值来自 `GET /health`；缺失字段显示 `—`；`approval_timeout_seconds` 为 0 时显示「无限」；面板内没有修改 host 参数的控件

### Requirement: 审批与问答接管 composer

`approval/request` 到达时，壳 SHALL 用审批条原位替换 composer 输入区（不新增画布占位卡）：显示被审工具名、命令或路径参数、理由标题与一次性 [批准] / [拒绝]；画布内对应工具卡 SHALL 只盖状态戳。点批准/拒绝 SHALL 走 `POST /api/sessions/{id}/approvals/{tool_call_id}`（`decision: "approve" | "deny"`）。宿主受理（2xx）SHALL 立刻收起接管条、恢复 composer 与原草稿，并让 composer 上方状态行从「等待你的审批」落回当前相位；durable `approval/response` 到达后 SHALL 以它定稿工具卡。MUST NOT 要求人点两次才生效，也 MUST NOT 在 `approval/response` 落盘前继续显示审批条。提交返回 `404`（其它客户端已裁决）时 MUST NOT 弹错误横幅，SHALL 让接管条优雅退场并以 durable 应答为准；提交失败（非 404）SHALL 保留接管条并显示错误。审批期间 MUST NOT 允许发送普通消息。画布 MUST NOT 为此渲染状态行或子行：待决相位只出现在 composer 上方状态行与接管条里。

#### Scenario: 一次点击即受理

- **WHEN** 审批条显示时点击一次批准，宿主返回 202，此时 `approval/response` 尚未落盘
- **THEN** 审批条立即消失、composer 恢复、composer 上方状态行不再显示「等待你的审批」；再次点击无处可点，不发第二次 `POST`

#### Scenario: 失败保留接管条

- **WHEN** 批准请求因网络或 5xx 失败
- **THEN** 审批条仍在原位、显示错误文案，允许重试

#### Scenario: 画布不重复呈现待决

- **WHEN** `approval/request` 或 `question/asked` 待决
- **THEN** 画布内不出现任何状态行或子行，待决相位只在接管条与 composer 上方状态行

## ADDED Requirements

### Requirement: composer 上方状态行与轮级标题的光、图标与时长

运行中轮的父行 SHALL 同时充当状态行：内容为木棉图标 + 相位文案 + `· {n}s` + `···`，左对齐、位于该轮全部内容之后（输入坞上方），随内容滚动而移动，MUST NOT 吸顶或固定；相位文案 SHALL 取 `derivePhase` 的相位词，逐字为：「正在等待模型响应」「正在思考」「正在规划下一步」「正在生成回答」「正在读取文件」「正在搜索」「正在写入文件」「正在运行命令」「子代理执行中」「正在执行 {工具名}」「等待你的审批」「等待你的回答」「正在重试（第 n 次）」。壳 MUST NOT 另外渲染第二条状态行来重复同一相位；审批与问答待决时也只由这一条父行显示相位，MUST NOT 在画布别处再出状态节点。

该父行标题与运行中的子行标题 SHALL 扫光：低对比中性灰 `--fg-muted` ↔ `--fg-secondary`、1.6s 线性无限循环、`background-clip: text`，渐变端点 MUST 只引用中性语义变量，MUST NOT 引入色相；图标与 chevron MUST NOT 扫光。非活跃轮的父标题 SHALL 用 `--fg-muted` 且 MUST NOT 有动画。扫光 MUST 只作用于标题文字与运行中的字符图标槽，MUST NOT 作用于正文、消息、按钮。`prefers-reduced-motion: reduce` 时标题 SHALL 退回 `--fg-muted` 实色、字符图标去遮罩、木棉只渲染静态底层，`···` MUST 保留。

每条标题前 SHALL 有 16px 图标：轮级父行与思考子行用点阵木棉，工具子行用其渲染意图符号。展开后的子行图标 SHALL 对齐在同一条内缩 12px 的竖轴上（图标左缘 = 展开体左缘 + 12px）；展开体自身 1px 左边框 SHALL 与该竖轴平行，共同构成子行的竖向连接；该连接 MUST NOT 穿过消息与正文。点阵木棉 SHALL 为内联 SVG，`viewBox="0 0 106 102"`，六段轮廓路径与点阵参数 MUST 与 `docs/kapok-dot-icon.svg` 逐字一致（中央蕊、左右内瓣、左右外卷瓣、底部花托齐全），MUST NOT 用椭圆或逗号路径近似；固定 16px，静态底层不透明度 35%，运行中另有一层 85% 的高亮被移动遮罩裁切；整层 `aria-hidden`，同屏多个实例的 `pattern` / `clipPath` id MUST 互不相同。两套主题下标题文字与扫光两端对 `--surface` 的对比度 SHALL ≥ 4.5:1。

工具子行运行中标题 SHALL 为「相位词 · 工具名 · 参数摘要」，定稿后 SHALL 为「结束态标签 · 工具名」，参数摘要 MUST 移到展开体；`data-name` 恒为工具名。思考子行运行中标题 SHALL 为「正在思考 · {n}s···」（与 composer 状态行同一相位词），定稿 SHALL 为「已深度思考」；其展开体上限 141px、摘要跟随与定稿回退沿用既有行为。时长与 `···` MUST 带 `aria-hidden`，`aria-live="polite"` MUST 只挂在标题的状态词上。

#### Scenario: 轮尾标题随相位换词

- **WHEN** 一轮内相位依次为等首 token → 思考 → `bash` 运行 → 审批待决
- **THEN** 该轮父行标题依次显示对应相位词，时长按整轮累计（`turn` 锚）持续递增，换相位不清零

#### Scenario: 只有一个状态元素

- **WHEN** 任一轮正在运行
- **THEN** 画布内只有该轮 `turn-group` 标题承载相位词；`queryByTestId("composer-status")` 为 `null`，不存在第二条状态行

#### Scenario: 空闲时无状态行

- **WHEN** 会话空闲（无相位、无重试、无待决）
- **THEN** 画布内没有任何承载相位词的行；最后一轮的父行显示结束态聚合标题

#### Scenario: 随内容滚动不吸顶

- **WHEN** 运行中向上滚动会话
- **THEN** 该轮父行随内容滚出视口，MUST NOT 固定在窗口底部或输入坞上方

#### Scenario: 结束态聚合标题

- **WHEN** 一轮内先 `bash` 两次、再 `read` 一次，随后 `turn/end`
- **THEN** 父行标题为「已执行命令和读取文件」（第二个「已」省略）

#### Scenario: 超过三类取前三加等

- **WHEN** 一轮内出现 read、grep、bash、write 四类工具
- **THEN** 父行标题取计数最高三类并列后加「等」，不出现第四类

#### Scenario: 运行中取当前工具分类

- **WHEN** 该轮已有 read 三次、当前只剩一个 `bash` 在跑
- **THEN** 运行中父行标题为「正在运行命令」，而不是「已读取文件，正在思考下一步」

#### Scenario: 无工具时用分析标签

- **WHEN** 该轮只有思考与回答，没有任何工具
- **THEN** 运行中父行标题为「正在分析请求」，结束后为「已完成分析」

#### Scenario: 标题不含计数

- **WHEN** 一轮内 read 五次
- **THEN** 父行标题为「已读取文件」，不出现「5」；计数出现在元信息（编辑按路径去重、读取与命令按调用次数计）

#### Scenario: 只有活跃轮扫光

- **WHEN** 画布里有上一轮的结束父行与本轮的运行中父行
- **THEN** 本轮父/子标题有扫光动画，上一轮父/子标题无动画且为 `--fg-muted`

#### Scenario: 图标不扫光

- **WHEN** 活跃轮扫光中
- **THEN** 父行与子行图标的计算样式无遮罩、无 `background-clip: text`

#### Scenario: 运行中工具子行用相位词并保留工具名

- **WHEN** 某次 `bash` 正在运行，随后成功
- **THEN** 运行中标题为「正在运行命令 · bash · {命令首行}」，定稿为「已执行命令 · bash」，`data-name` 恒为 `bash`

#### Scenario: 点阵木棉与基准逐字一致

- **WHEN** 渲染 composer 状态行或思考子行
- **THEN** 图标内 `clipPath` 恰有六条 `path`，其 `d` 与 `docs/kapok-dot-icon.svg` 逐字相等；静态层不透明度 35%，运行中另有 85% 高亮层且该层带移动遮罩

#### Scenario: 子行图标连在同一条竖轴

- **WHEN** 展开一个含三条工具子行的轮父行
- **THEN** 三条子行图标的左缘都等于展开体左缘 + 12px（±1）；展开体左边框 1px 与之平行，竖线止于最后一条子行

#### Scenario: 减少动效下静止

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 标题与状态行 `animation-name` 为 `none` 且颜色为 `--fg-muted`，字符图标无遮罩，木棉只有静态层，`···` 仍在

#### Scenario: 时长锚客户端接收

- **WHEN** 日志 `ts` 与浏览器时钟相差 30s，某轮在客户端可见 12s
- **THEN** 父行元信息显示 `· 12s···`，不显示由 `ts` 差值算出的时长

#### Scenario: 两主题的文字对比度

- **WHEN** 以两套主题分别解析 `--fg-muted` / `--fg-secondary` 与 `--surface`
- **THEN** 两个端点对画布底的对比度均 ≥ 4.5:1
