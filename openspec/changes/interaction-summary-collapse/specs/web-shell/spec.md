## ADDED Requirements

### Requirement: 底部 TTFT 指标

底部统计 SHALL 显示会话级 TTFT 均值，定义为本会话**已完成**回合「`model/request` 发出 → 该步首个 `assistant/chunk` 到达」的墙钟差的算术平均，四舍五入到毫秒。MUST NOT 把未定稿的步计入样本；缺 `model/request` 时刻、缺首个 chunk、或首个 chunk 早于请求（时钟回拨）的步 SHALL 从样本中剔除。文案 SHALL 为千位内 `N ms`、过千 `N.N s`。TTFT SHALL 与会话平均输出速率合成一组：组内只有一个左侧图标，右侧同一行依次为 `TPOT <值>`、`·`、`TTFT <值>`；分隔符 SHALL 与状态栏其余组同款（`.sep` 的 `·`），组间距 18px、图标与文字间距 6px SHALL 与其余组一致，状态栏 SHALL 保持单行高度。MUST NOT 出现中文标签或「均值」字样。MUST NOT 用日志 `ts` 以外的时刻或客户端锚点重算。

#### Scenario: 已完成回合的均值

- **WHEN** 会话内两个已完成回合的 TTFT 分别是 300ms 与 500ms
- **THEN** 底部组合内同一行显示 `TPOT <值> · TTFT 400 ms`，TPOT 在左、TTFT 在右

#### Scenario: 流式中独立给占位

- **WHEN** 已发出 `model/request`、首个 `assistant/chunk` 未到，且还没有任何 usage
- **THEN** 底部组合仍出现，同一行的 TPOT 与 TTFT 各为 `TPOT …` / `TTFT …`（`data-state="running"`），其余统计照旧显示「—」或已有数字

#### Scenario: 未定稿与坏样本剔除

- **WHEN** 某**已定稿**步缺首个 `assistant/chunk`，或首个 chunk 早于 `model/request`（时钟回拨）
- **THEN** 该步不进样本；若全部已完成步都不可用且没有在跑的请求，组合内 TTFT 项不出现（TPOT 项按自身口径照常，此时也没有分隔符）；有在跑请求时按上一条显示 `…`——两种情况都 MUST NOT 把不可用的步算成 0

### Requirement: 左侧交互记录时间轴

主会话区左缘 SHALL 提供交互记录时间轴：一条用户消息一个刻度，纵向位置按该段用户消息在滚动内容里的相对高度，量不到时退回等距；刻度 MUST NOT 压住消息文本，MUST NOT 出现在「事件 / 轨迹」两屏。刻度 SHALL 有常态 / hover / 选中三档长度，长度关系 MUST 是 选中 > hover > 常态，切换 SHALL 有过渡。气泡 SHALL 只在 hover 时出现：顶部左对齐显示该刻度的本地时间，其下为该段用户消息摘要（正常字重）与 agent 最终回答摘要（更小、更淡）；选中态本身 MUST NOT 弹气泡。键盘聚焦 SHALL 只显示焦点环、MUST NOT 弹气泡。点击刻度 SHALL 把对应用户消息滚到画布上部并记为选中；换会话 SHALL 清掉选中态。

#### Scenario: 一条交互一个刻度

- **WHEN** 会话有两条用户消息，各自带最终回答
- **THEN** 时间轴上有两个刻度，按消息顺序自上而下排列；没有消息时不画轨道

#### Scenario: 三档长度与过渡

- **WHEN** 依次让刻度处于常态、hover、选中
- **THEN** 刻度长度严格递增（选中 > hover > 常态），且 `transition-duration` 不为 `0s`

#### Scenario: 气泡只在 hover 出现

- **WHEN** hover 第一个刻度，随后把鼠标移开并点击该刻度
- **THEN** hover 时气泡出现且含时间、用户摘要、回答摘要；移开后气泡消失；点击后刻度为选中态但气泡不因选中而出现

#### Scenario: 键盘聚焦只给焦点环

- **WHEN** 用 Tab 把焦点移到某个刻度
- **THEN** 刻度有可见焦点环，且不出现气泡

#### Scenario: 点击刻度定位

- **WHEN** 画布已滚到底部，点击第一个刻度
- **THEN** 第一条用户消息回到画布上部（与滚动区上缘相差 < 48px），`scrollTop` 变小

### Requirement: 动效时长 token

过渡时长 SHALL 由出货 CSS 里的 token 提供（`--duration-fast` 等），MUST NOT 依赖只在原型里存在的定义；缺定义时整条 `transition` 会按计算值失效成 `all 0s`，壳里所有过渡都会静默消失。

#### Scenario: 过渡真的会动

- **WHEN** 读取 `.timeline-dash` 与 `.turn-chev` 的 `getComputedStyle().transitionDuration`
- **THEN** 两者都不是 `0s`

### Requirement: 整页不滚与三栏几何

`html` / `body` / `#root` SHALL 锁死视口高度（`100dvh`）且 `overflow: hidden`，MUST NOT 让整页出现滚动条；滚动只发生在主会话区、会话列表与右栏内容内部。主会话区标题栏 SHALL 在画布滚动区之外：会话标题与「对话 / 事件 / 轨迹」三页签左对齐置顶，标题栏底边给一条发丝线与正文分界；右栏开关 SHALL 位于标题栏最右、与标题同一竖直高度（开/合位置不变），MUST NOT 随正文滚走。窗口变窄时：`≤999px` 右栏改为覆盖层，`≤720px` 左栏收起为覆盖层并保留顶栏开关；composer MUST 常驻视口内。

左栏与右栏 SHALL 可拖拽调宽，宽度夹取在 `core/layout` 的 min/max 内并同时给主会话区留 `MAIN_MIN`；拖完后 SHALL 持久化，刷新后保持。拖拽把手 MUST NOT 占布局宽度、MUST NOT 改变任何事件或日志。

#### Scenario: 三档窗口都不整页滚

- **WHEN** 在 1440×900 / 1024×768 / 720×900 打开一个有长内容的会话
- **THEN** `documentElement.scrollHeight`、`body.scrollHeight` 都不超过视口高，画布内部 `scrollHeight > clientHeight`，composer 底边不出视口

#### Scenario: 小窗口自适应

- **WHEN** 视口宽 720
- **THEN** 左栏不可见但顶栏有侧栏开关，右栏开关仍在标题栏，composer 仍在视口内

#### Scenario: 标题栏与右栏开关

- **WHEN** 打开任意会话
- **THEN** 标题与「对话」页签左缘对齐（误差 ≤1px），标题在上一行、页签在下一行；右栏开关与标题同一竖直高度，开合右栏后纵坐标不变

#### Scenario: 拖拽调宽并持久化

- **WHEN** 把左栏把手向右拖 80px 后刷新页面
- **THEN** 左栏变宽且刷新后仍是新宽度；右栏同理；拖到越界时停在 min/max（右栏 ≤560px）

### Requirement: 左栏视图菜单与原生目录选择器

左栏「分组视图」按钮 SHALL 打开菜单（`role="menu"`、`aria-haspopup`、`aria-expanded`），提供「按分组排列」与「平铺（不分组）」两项，选中项以 `aria-checked` 标记；选择后 SHALL 立即改变会话排列，MUST NOT 只切换按钮外观。桌面壳里「新建分组」面板 SHALL 提供「选择目录…」按钮，走 Electron `dialog.showOpenDialog` 的原生目录选择器并回填路径；浏览器（无桥）SHALL 继续允许手填，MUST NOT 渲染不可用的选择按钮。

#### Scenario: 切换视图菜单生效

- **WHEN** 点开「分组视图」并选「平铺（不分组）」
- **THEN** 菜单关闭，`session-groups` 带 `is-flat`、分组头收起；再选「按分组排列」恢复

#### Scenario: 原生目录选择器

- **WHEN** 桌面壳里点「选择目录…」并在原生对话框里选中一个目录
- **THEN** 面板路径输入框回填该绝对路径；浏览器打开时没有该按钮，仍可手填

### Requirement: 轮标题与过程行（两层）

壳 SHALL 以轮（kernel `turn/start` → `turn/end`）为主会话区唯一的折叠层级：每条 `turn/start` 产生一个轮标题行（行容器 `turn-group`，持 `data-turn` / `data-running` / `data-open`），该轮其后的思考行、工具行、被打断尝试行、静态「已重试」行 SHALL 作为过程行按发生顺序直接渲染在轮标题的展开体里；MUST NOT 再出现交互级总标题，MUST NOT 再出现步骤级标题（「步骤 N」）。用户消息与助手回答 MUST NOT 属于展开体、MUST NOT 被折叠，所有 `message-row` SHALL 与轮标题同级可见。只有思考、没有工具的轮 SHALL 保留轮标题，标题写「分析」；既无工具也无过程的纯正文轮 MUST NOT 画折叠行。新用户消息到达时若上一个交互仍在运行，壳 SHALL 先收口上一段并标「交互已中断」，MUST NOT 把两个交互的 turn 混进同一段。

#### Scenario: 收起态只有标题与箭头

- **WHEN** 一轮已收口
- **THEN** 轮标题行只有事件语义图标、标题文字与箭头，整体左对齐；文本里没有用时、token/s、轮/步/次数或「已完成」

#### Scenario: 没有步骤层

- **WHEN** 一轮含 4 个 `step/start` 与若干 `tool/call`
- **THEN** 展开体里直接是过程行，不出现「步骤 1 / 2 / 3 / 4」或任何步骤级 disclosure

#### Scenario: 正文不折叠

- **WHEN** 一轮含中间正文与最终总结
- **THEN** 两条 `message-row` 都在展开体外同级可见；轮标题收起或展开都不改变它们的可见性

#### Scenario: 进行中只留一行动作

- **WHEN** 最新一轮已收到 `tool/call`、`turn/end` 未到且轮标题收起
- **THEN** 只出现一行最新动作（`turn-preview`），只有该行带扫光；其余过程行不在 DOM

#### Scenario: 新一轮打断上一段

- **WHEN** 上一交互的 `turn/end` 尚未落到，用户又发一条消息
- **THEN** 上一段状态变「交互已中断」并收起，新消息开新段；两批 turn 不同段

### Requirement: 轮标题的可点区域

轮标题行 SHALL 只有一个可点区域——包着标题文字的内层 `button`（`turn-title-button`，持 `aria-expanded` / `aria-controls`，Enter/Space 开合、Esc 收起并回焦）；行容器本身 MUST NOT 可点，图标与箭头 MUST NOT 参与命中（`pointer-events: none`）。收起态 SHALL 只有「事件语义图标 + 标题 + 箭头」，整体左对齐；MUST NOT 出现用时、token/s、轮/步/次数、状态词或右侧对齐布局。悬停只 SHALL 作用于标题文字（文字升色），整行 MUST NOT 出现 hover 底色。

#### Scenario: 只有标题文字响应悬停与点击

- **WHEN** 在轮标题行上分别点图标、点箭头、点行尾空白、悬停整行
- **THEN** 前三次都不开合、`aria-expanded` 不变；整行底色保持透明，只有悬停标题文字时文字升色，点标题文字才开合

#### Scenario: 键盘可达

- **WHEN** 焦点在轮标题文字按钮上按 Enter 或 Space
- **THEN** 展开体开合并同步 `aria-expanded`；按 Esc 收起并把焦点还给标题按钮

### Requirement: 轮标题的展开统计

展开态 SHALL 在过程行之前给出一条本轮统计：`N 步`、`N 次工具调用`、`N 个文件`（「1 轮」是常量，MUST NOT 出现）；有可算的定稿步时再给 `回合均值 N token/s`。统计按 kernel 事件算：步数取 `step/start`（缺失时按 `model/request` 兜底），工具调用数取 `tool/call`，文件数取成功的 `write`/`edit` 去重路径；速率按该轮 `seq` 区间内 Σ`model/response.usage.output_tokens` ÷ Σ 每步生成秒数。MUST NOT 在收起态出现统计，MUST NOT 维护交互级第二套指标。

#### Scenario: 展开后才露统计与过程行

- **WHEN** 一轮已收口且点开轮标题文字
- **THEN** 展开体先出现 `N 步 · N 次工具调用 · N 个文件`（不含常量「1 轮」）；有定稿步时再出现 `回合均值 N token/s`；随后是思考/工具等过程行

#### Scenario: 异常收口在展开态说明原因

- **WHEN** 某轮 `turn/end.stop_reason == "MAX_STEPS"`
- **THEN** 轮标题收起态不出现「已完成」；展开后统计下方出现「已达步数上限」

### Requirement: 轮标题语义与终段正文

轮标题 SHALL 按事件语义聚合：运行中取在跑工具分类（无分类时「正在分析请求」），等待审批/回答写「等待你的审批」/「等待你的回答」；结束态一类取结束标签，两类用 `A和B`（第二个「已」省略），三类并列，超过三类取前三后加「等」；零工具但只有思考写「分析」。图标 SHALL 取主导工具分类的事件语义图标，没有语义时 MUST NOT 画；MUST NOT 用系统主题图标（composer 左上相位除外）。最终总结正文 SHALL 与轮标题同级、留在展开体外，并且只在末轮 `stop_reason` 为 `MODEL_COMPLETED`（或缺失）时切出；其它收口原因 MUST NOT 硬造总结。`error/*` 与 `CONTEXT_WINDOW_EXCEEDED` 横幅 SHALL 留在展开体外，不随过程收起。

#### Scenario: 标题按事件语义聚合

- **WHEN** 一轮成功读了文件又搜了内容、且没有运行中动作
- **THEN** 轮标题为「已读取文件并搜索文件」，图标取主导分类；纯正文轮不画折叠行

#### Scenario: 最终总结与轮标题同级

- **WHEN** 末轮 `stop_reason == "MODEL_COMPLETED"`，最后一段正文为「读完了，也写好了摘要。」
- **THEN** 该正文作为普通助手消息留在展开体外显示；轮标题收起时它仍可见，展开时也不重复出现

### Requirement: 轮收口状态与目标轮标记

轮标题的异常收口 SHALL 在展开体里按末条 `turn/end.stop_reason` 补一行：`MAX_STEPS` 为「已达步数上限」，`FENCE_DENIED` 为「被围栏拒绝」，`ABORTED` 为「已中止」，`PROVIDER_ERROR` 为「模型出错」，`CONTEXT_WINDOW_EXCEEDED` 为「上下文超限」。沙箱/工作区边界拦截（既有 `blocked`）优先显示「被沙箱拦截」。正常收口（`MODEL_COMPLETED` / `TOOL_CALLS` / 缺失）MUST NOT 写「已完成」。

goal 续轮注入的 `user/message`（`source.kind == "goal"`）MUST NOT 渲染为用户消息；它 SHALL 用目标轮分隔线标记，文案为 `[目标轮 n/cap]`，与 kernel turn 的「轮」区分。MUST NOT 使用旧的 `[轮 n/cap]` 写法。

#### Scenario: 步数上限不写完成

- **WHEN** 某轮 `turn/end.stop_reason == "MAX_STEPS"`
- **THEN** 轮标题展开体显示「已达步数上限」，收起态不显示「已完成」

#### Scenario: 目标轮分隔线

- **WHEN** 回放一个 `source.kind == "goal"`、`round == 1`、`max_rounds == 1` 的轮次
- **THEN** 画布出现 `[目标轮 1/1]` 分隔线，不出现用户气泡，也不出现 `[轮 1/1]`

### Requirement: 联网权限以胶囊开关暴露

设置「审批与沙箱」页签 SHALL 提供联网权限开关，形态是胶囊开关（`button[role=switch]` + `aria-checked`），MUST NOT 用 checkbox；默认开启（缺键即开），关闭时 SHALL 显示「工具将无法联网」。该值 SHALL 存进 `shell:settings:1` 的 `defaults.network_access`，并随建会话请求的 `network_access` 传给宿主；工作区默认值可覆盖它。宿主侧语义（工具级拒绝、`NETWORK_DISABLED` / `NETWORK_ERROR`）见 ADR 0070，壳 MUST NOT 自行定义第二套字段。

#### Scenario: 默认开启，关闭时提示无法联网

- **WHEN** 打开设置→审批与沙箱
- **THEN** 开关是 `role="switch"` 且 `aria-checked="true"`、提示「工具可访问网络」；点一下变 `aria-checked="false"`、提示「工具将无法联网」、滑块归位，`shell:settings:1` 出现 `"network_access":false`

#### Scenario: 关闭后新会话带上 network_access

- **WHEN** `defaults.network_access` 为 `false` 且目标工作区没有覆盖
- **THEN** `planSessionBody` 的请求体带 `network_access: false`；两边都没给时不出现该键（宿主按开启处理）

### Requirement: 流式正文按帧合批且不依赖 rAF 回调

壳 SHALL 把 SSE durable 帧先入队、合批落投影，且合批 MUST 有一条墙钟上界（≤100ms），MUST NOT 只依赖 `requestAnimationFrame`。rAF 不回调（窗口被遮挡、标签页在后台、被长任务饿死）时，画布上的流式正文 SHALL 仍按该上界持续增长，MUST NOT 攒到 rAF 恢复或整轮结束才一次性落出来。

#### Scenario: rAF 不回调时正文仍增量出现

- **WHEN** `requestAnimationFrame` 被暂停而 SSE 仍在追加 `assistant/chunk`
- **THEN** 画布正文在 1.5s 内至少增长 5 次；恢复后单次最大增量不超过正文总字符的 60%

### Requirement: 新消息钉顶与流式不抢滚动

发出新用户消息后，主会话区 SHALL 把这条新消息（含乐观气泡）停在视口上缘，并在其下方撑出一段尾垫，让流式内容从它下面向下生长；尾垫 SHALL 随正文增长收缩，内容够高后归零。流式期间壳 MUST NOT 把视口强行拉到底，MUST NOT 用新增帧改变 `scrollTop`。用户上翻（滚轮、触摸、或 `scrollTop` 偏离锚点超过 8px）后 SHALL 立即停止钉住，后续新增内容 MUST NOT 抢滚动；回到最底或点「↓ 回到最新」后恢复跟随。布局补偿（尾垫收缩、乐观气泡换成 durable 消息）带来的小位移 MUST NOT 被当成用户上翻。

#### Scenario: 新消息停在视口上缘

- **WHEN** 历史内容高于视口，用户发出新消息
- **THEN** 新气泡顶部与画布顶部的距离 ≤16px，下方尾垫高度 >40px；视口不再贴住内容底边

#### Scenario: 流式期间视口不动

- **WHEN** 新消息已钉顶，模型仍在流式输出（思考、长任务、正文）
- **THEN** 连续 5s 采样内 `scrollTop` 极差 ≤12px；用户消息仍在视口上缘

#### Scenario: 用户上翻不被抢

- **WHEN** 流式期间用户把画布上翻 200px
- **THEN** 1.5s 后 `scrollTop` 与用户落点相差 ≤4px，出现「↓ 回到最新」

## MODIFIED Requirements
### Requirement: 过程状态行与轮完成折叠

壳 SHALL 以**轮**（kernel `turn/start` → `turn/end`）为过程分组的边界：每条 `turn/start` 产生一个轮标题行（`turn-group`），其中唯一可点的 disclosure 是包着标题文字的内层按钮（`turn-title-button`），该轮其后的思考行、工具行、被打断尝试行、静态「已重试」行 SHALL 作为过程行按发生顺序渲染；用户消息与助手回答 MUST NOT 属于过程行，MUST NOT 被轮标题折叠；轮标题 MUST NOT 让消息移位。等待行与重试行 MUST NOT 建成画布过程行。画布 MUST NOT 出现会话级任务头，也 MUST NOT 另起一条独立的状态行：**运行中轮的标题本身就是状态行**，标题取当前事件语义，位置在该轮过程之前、左对齐、随内容滚动，MUST NOT 吸顶或固定。本轮统计 SHALL 放在轮标题的展开体里；MUST NOT 再维护交互级总标题或跨轮统计。

每个轮级标题（含运行中的最新一轮）SHALL 默认折叠，并 SHALL 提供唯一 disclosure 展开/收起（只响应标题文字：图标、箭头与行尾空白 MUST NOT 响应悬停与点击）；展开后 SHALL 先显示本轮统计，再按原顺序显示过程行，MUST NOT 顺带展开任何过程行的详情。运行中的轮折叠时 SHALL 额外保留最新一条未完成动作行（`turn-preview`），只有该行扫光；`turn/end` 到达后轮标题 SHALL 就地收为结束态聚合标题并保持折叠，该预览行 SHALL 消失。轮展开状态只存客户端，不写日志；折叠/展开 MUST NOT 改变事件时间线或来源 `seq`；MUST NOT 提供「关闭自动折叠」的用户开关（始终按轮折叠）。

标题 SHALL 分两态：运行中取在跑工具的事件语义（与「状态行」是同一个元素，MUST NOT 另渲染一条重复状态行）；结束时按该轮实际发生的工具分类聚合——零工具但只有思考用「分析」，一类用其结束标签，两类用 `A和B`（两个标签都以「已」开头时第二个省略「已」，如 `已执行命令和读取文件`），三类逗号并列，超过三类取前三后加「等」；计数与用时 MUST NOT 出现在收起态标题里。异常收口 SHALL 在展开体补一行原因（见「轮收口状态与目标轮标记」），正常收口 MUST NOT 写「已完成」。

等首 token 超过 10s SHALL 在 composer 上方状态行追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接；该提示 SHALL 使用 `--fg-muted`，MUST NOT 使用琥珀等语义色。连续 `model/retry` SHALL 在 composer 上方状态行折叠为一条「正在重试（第 n 次）」+ 已等待时长；后续尝试成功后画布 SHALL 由静态「已重试」子行替代，MUST NOT 残留多个重试行。壳 MUST NOT 显示重试倒计时、剩余秒数或 `∞`（`model/retry` 无 delay 与上限字段），MUST NOT 为它们引入第二个计时节点。

时长 SHALL 锚定对应事实在客户端首次可见的时刻（MUST NOT 用日志 `ts`），父行按 `turn`、子行与 composer 状态行按各自 `seq` 重新锚定，向上取整到秒、1s 下限、无前导零；重放或刷新后锚点从客户端首次渲染起算——这是客户端事实，不是日志事实；`document.visibilityState !== 'visible'` 时时钟 MUST NOT 触发重渲染。

#### Scenario: 一轮一个父行

- **WHEN** 同一会话跑完三轮，每轮有工具调用
- **THEN** 画布只有三个 `turn-group` 轮标题，各自位于本轮过程之前；不存在会话级任务头，也不存在画布尾部的状态行

#### Scenario: 所有轮默认折叠

- **WHEN** 最新一轮已收到 `model/request` 与 `tool/call`，`turn/end` 未到
- **THEN** 该 `turn-group` 默认折叠（过程行不在 DOM），仍有唯一 disclosure 可展开；折叠态只多一行最新动作；标题带扫光

#### Scenario: 点开父行不解开子行

- **WHEN** 点击任一轮标题展开
- **THEN** 统计与过程行出现，但每条工具过程行的 `aria-expanded` 仍为 `false` 且无 `role="region"`

#### Scenario: 结束轮折叠且不吞消息

- **WHEN** 一轮收到 `turn/end`
- **THEN** 该轮标题折叠（过程行与预览动作行不在 DOM），而该轮的用户消息与助手回答仍在原位置可见

#### Scenario: 等待与重试只在 composer 状态行

- **WHEN** 收到 `model/request` 后尚未收到首个 chunk，或收到 `model/retry`
- **THEN** 画布内没有等待/重试过程行；composer 上方状态行显示对应相位与已等待时长，首个 chunk 或成功后换词/退场

#### Scenario: 等待提示不用语义色

- **WHEN** 等首 token 超过 10s
- **THEN** composer 状态行追加的提示为 `--fg-muted` 中性色，不是琥珀

#### Scenario: 重试不编倒计时

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** composer 状态行只有一条重试相位，文案含「正在重试（第 n 次）」与已等待时长，无倒计时与 `∞`；成功后该轮出现静态「已重试」过程行

#### Scenario: 轮收尾后状态退场

- **WHEN** 一轮在等首 token 时被 `POST /cancel` 打断，`turn/end` 到达
- **THEN** composer 状态行立刻消失，该轮标题保持折叠且收起态不出现「已完成」，展开后显示「已中止」；MUST NOT 残留「正在等待模型响应」

#### Scenario: 压缩行不随折叠消失

- **WHEN** 折叠态下某轮含 `error/fence` 与 `compaction/summary`
- **THEN** 压缩 checkpoint 行仍可见（它是画布行，不属于轮的过程行）；围栏卡随其工具过程行折叠，展开该轮后紧跟在该工具卡之后出现，MUST NOT 飘到画布末尾

### Requirement: Goal 目标区与轮次

壳 SHALL 从最后一条 `goal/updated` 派生当前目标快照（缺 `goal` 键表示没有目标，`null` 表示清除）；右栏 SHALL 提供可折叠的目标摘要条，显示 `objective`、`phase`、`rounds_started/max_rounds` 进度。目标轮次 SHALL 在画布内显示 `[目标轮 n/cap]` 分隔线，`n` 取该轮 `user/message.source.round`（`source.kind == "goal"`），`cap` 取生成该轮时快照的 `max_rounds`（按 `source.revision` 匹配；找不到当期快照时回落最新值）。壳 MUST NOT 把 `goal/updated` 的 `revision` 当作轮次。`source.kind == "goal"` 的 `user/message` MUST NOT 渲染为用户气泡，也 MUST NOT 把 `<goal_round>…</goal_round>` 正文当普通消息显示；只显示轮次分隔线（可附 objective）。分隔线文案 MUST NOT 使用 `[轮 n/cap]`：它与 kernel turn 的「轮」是两个层次。

终态 SHALL 以画布轮末横幅呈现：`phase == "paused"` 显示「目标已暂停」；`phase == "blocked"` 且 `blocked_reason.code == "round-limit"` 显示「已用尽」+ `blocked_reason.message`；`phase == "blocked"` 且 `blocked_reason.code == "model-reported"` 显示「目标已阻塞」+ `blocked_reason.message`；`phase == "complete"` 显示「目标已完成」。MUST NOT 把 `blocked` 渲染成成功，MUST NOT 为进程内 `stalled` 编造 durable 横幅。

#### Scenario: 轮分隔逐轮递增

- **WHEN** 回放一个含 7 个 goal 轮次的会话，各轮 `round` 为 1..7
- **THEN** 画布依次出现 `[目标轮 1/8]` … `[目标轮 7/8]`，不跳号、不重复

#### Scenario: 进度取快照而非事件条数

- **WHEN** 同一 `revision` 内 `rounds_started` 从 2 推进到 3
- **THEN** 目标区进度显示 `3/8`，且不因 `revision` 未变而停在 2

#### Scenario: 额度用尽横幅

- **WHEN** `goal/updated` 的 `phase` 为 `blocked` 且 `blocked_reason.code` 为 `round-limit`
- **THEN** 显示「已用尽」与 `rounds_started/max_rounds`，不显示完成态样式

#### Scenario: 清除目标

- **WHEN** 收到 `goal/updated` 且 `goal` 为 `null`
- **THEN** 目标摘要条与轮次进度消失，后续普通轮不显示 `[目标轮 n/cap]`

#### Scenario: goal 轮不冒充用户消息

- **WHEN** 回放一个 `user/message.source.kind == "goal"` 的目标轮次
- **THEN** 画布只出现 `[目标轮 n/cap]` 分隔线，不出现用户气泡，也不出现 `<goal_round>` 原文
