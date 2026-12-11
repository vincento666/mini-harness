## MODIFIED Requirements

### Requirement: 过程状态行与轮完成折叠

壳 SHALL 在「已见 `model/request` 且该步尚无任何 `assistant/chunk` / `tool/call`」时渲染一行等首 token 状态行；首个 chunk 或 `tool/call` 到达后 SHALL 立即移除，MUST NOT 与思考行/正文并存。状态行 MUST 只在 `awaiting`（等首 token）与 `retry` 两个相位渲染：审批与问答由 composer 接管条承载，思考、规划、生成与工具由思考行、工具行与正文承载，这些相位 MUST NOT 另起状态行；同屏 MUST NOT 出现第二条状态行。等首 token 超过 10s SHALL 追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接；该提示 SHALL 使用 `--fg-muted`，MUST NOT 使用琥珀等语义色。连续 `model/retry` SHALL 折叠为同一行状态行，显示「正在重试（第 n 次）」与已等待时长；后续尝试成功后 SHALL 保留静态「已重试」，MUST NOT 残留多个重试行。壳 MUST NOT 显示重试倒计时、剩余秒数或 `∞`（`model/retry` 无 delay 与上限字段），也 MUST NOT 为它们引入第二个计时节点。

状态行 SHALL 是静默行：无边框、无圆角、无底色、无阴影，最小高度 32px、左右内边距 8px，容器文字色为 `--fg-muted`。行内 SHALL 依次为：16px 点阵木棉图标、相位文案、`· {n}s`、`···`、可选次行 `detail`（一行截断）与等待提示；图标 SHALL 继承容器色。相位文案 SHALL 走低对比中性灰扫光（`--fg-muted` ↔ `--fg-secondary`，周期 1.6s 线性无限循环，`background-clip: text`），渐变端点 MUST 只引用中性语义变量，MUST NOT 引入任何色相；扫光 MUST 只作用于状态行相位文案与过程行图标槽，MUST NOT 作用于正文、按钮与标题。`prefers-reduced-motion: reduce` 时文案 SHALL 退回 `--fg-muted` 实色、字符图标 SHALL 去掉遮罩、木棉 SHALL 只渲染静态底层，`···` MUST 保留。时长与 `···` MUST 带 `aria-hidden`，`aria-live="polite"` MUST 只挂在相位文案上。时长 SHALL 锚定该相位记录在客户端首次可见的时刻（MUST NOT 用日志 `ts`），按 `(phase, seq)` 变化重新锚定，向上取整到秒、1s 下限、无前导零；重放或刷新后锚点从客户端首次渲染起算——这是客户端事实，不是日志事实；`document.visibilityState !== 'visible'` 时时钟 MUST NOT 触发重渲染。点阵木棉 SHALL 为内联 SVG，`viewBox="0 0 106 102"`，六段轮廓路径与点阵参数 MUST 与 `docs/kapok-dot-icon.svg` 逐字一致（中央蕊、左右内瓣、左右外卷瓣、底部花托齐全），MUST NOT 用椭圆或逗号路径近似；固定 16px，静态底层不透明度 35%，运行中另有一层 85% 的高亮被移动遮罩裁切；整层 `aria-hidden`，同屏多个实例的 `pattern` / `clipPath` id MUST 互不相同。两套主题下容器文字色与扫光两端对 `--surface` 的对比度 SHALL ≥ 4.5:1。

「任务」SHALL 以**整个会话**为边界：所有轮共用一个任务头，MUST NOT 每轮各出一个摘要。任务头 SHALL 永远排在对画布最前（在第一条消息之前），不得排在轮末。`turn/end` 之前任务头 SHALL 显示 `进行中 · {s}s…`，此后显示 `已完成 · 用时 {s}s`，两者都带 `{steps} 步 · {tool_calls} 次工具调用`；`s` 取首轮起点到最后一个 `turn/end` 的时长。任务头 SHALL 按整段会话的 `tool/call` 聚合人话统计（已编辑 N 个文件 / 已读取 N 个文件 / 已执行 N 条命令，零项省略；编辑按路径去重）。

当「对话流节点自动折叠」开启（默认）时，任务头 SHALL 收起**已办完的轮**的过程行（轮分隔、思考行、工具卡、重试行、被打断尝试行）；用户消息与助手回答 MUST NOT 折叠，`compaction/summary` 的 checkpoint 行、目标轮分隔线与错误横幅 MUST NOT 随任务头消失。当前进行中的那一轮 SHALL 保留其过程行可见，直到该轮 `turn/end`。该开关关闭时任务头 SHALL 只作统计条，过程行始终可见。点击任务头 SHALL 一次性展开或收起整段会话的过程行，MUST NOT 只作用于某一轮；工具卡自身的展开状态是组件本地状态，MUST NOT 随任务头联动。展开状态只存客户端，不写日志；折叠/展开 MUST NOT 改变事件时间线或来源 `seq`。任务头始终在最前，展开时不得让其上方的既有内容移位。

#### Scenario: 首 chunk 退场

- **WHEN** 收到 `model/request` 后 5 秒内收到第一条 `reasoning-delta`
- **THEN** 等首 token 状态行出现后由思考行接管并消失，两者不同时显示

#### Scenario: 重试折叠为一行

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** 画布只有一行重试状态，成功后变为静态「已重试」

#### Scenario: 审批相位不另起状态行

- **WHEN** 会话出现待决 `approval/request` 或 `question/asked`
- **THEN** 画布不出现状态行（相位由 composer 接管条承载），同屏状态行计数为 0

#### Scenario: 工具相位不另起状态行

- **WHEN** 某步 `tool/call` 已到、工具仍在运行
- **THEN** 只有工具行自身显示运行态，画布不额外渲染状态行

#### Scenario: 状态行不是卡片

- **WHEN** 会话进入等首 token 相位
- **THEN** 状态行四边 `border-width` 为 `0px`、`box-shadow` 为 `none`、底色透明、无圆角，高度落在 32–72px，图标 16×16

#### Scenario: 点阵木棉与基准逐字一致

- **WHEN** 渲染运行中的状态行
- **THEN** 图标内 `clipPath` 恰有六条 `path`，其 `d` 与 `docs/kapok-dot-icon.svg` 逐字相等；静态层不透明度 35%，另有 85% 高亮层且该层带移动遮罩

#### Scenario: 定稿后停扫

- **WHEN** 状态行因相位推进或轮结束而退场
- **THEN** 画布上不再有扫光元素；成功重试留下的静态「已重试」行无动画

#### Scenario: 时长锚客户端接收而非日志时间

- **WHEN** 日志记录 `ts` 与浏览器时钟相差 30s，相位记录在客户端可见 12s
- **THEN** 状态行显示 `· 12s`，不显示由 `ts` 差值算出的时长

#### Scenario: 同一 step 换相位重锚

- **WHEN** 同一 `model/request` 的 `seq` 下先等首 token、随后因 `model/retry` 进入重试相位
- **THEN** 时长从重试相位被客户端看到的时刻重新起算，不沿用等首 token 的秒数

#### Scenario: 时长不触发放播报

- **WHEN** 状态行持续 5 秒、时长由 `4s` 变为 `5s`
- **THEN** `aria-live` 容器内的相位文案文本未变，时长与 `···` 均为 `aria-hidden`

#### Scenario: 减少动效下静止

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 相位文案 `animation-name` 为 `none` 且颜色为 `--fg-muted`，字符图标无遮罩，木棉只有静态层，`···` 仍在

#### Scenario: 重试不编倒计时

- **WHEN** 同一会话连续收到两条 `model/retry`，间距 3s
- **THEN** 画布只有一条状态行，文案为「正在重试（第 n 次）」+ 已等待时长，不含倒计时、剩余秒数或 `∞`，且行内没有第二个计时节点

#### Scenario: 隐藏标签页不空转

- **WHEN** `document.visibilityState === "hidden"` 持续 3 秒
- **THEN** 时钟不触发重渲染；恢复可见后时长继续按墙钟推进

#### Scenario: 等待提示不用语义色

- **WHEN** 等首 token 超过 10s
- **THEN** 附加提示为 `--fg-muted` 中性色，不是琥珀

#### Scenario: 扫光不出过程区

- **WHEN** 会话里同时有助手正文、行内动作按钮与状态行
- **THEN** 正文与按钮的计算样式无遮罩、无 `background-clip: text`、无扫光动画，只有状态行相位文案与过程行图标槽带扫光

#### Scenario: 两主题的文字对比度

- **WHEN** 以两套主题分别解析 `--fg-muted` / `--fg-secondary` 与 `--surface`
- **THEN** 两个端点对画布底的对比度均 ≥ 4.5:1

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

- **WHEN** 一轮在等首 token 时被 `POST /cancel` 打断，`turn/end` 到达
- **THEN** 画布状态行立刻消失（`derivePhase` 返回 null），MUST NOT 残留「正在等待模型响应」；下一次 `model/request` 才重新出现状态行（待决审批由 composer 接管条承载，本就不渲染状态行）

## ADDED Requirements

### Requirement: 过程行图标三态与思考行运行文案

过程行的图标槽 SHALL 为 16px 且颜色随行文字（`currentColor`）。字符类图标（工具行的意图符号）SHALL 由调用方通过 `sweepIcon` 显式开启扫光：运行中带移动遮罩，定稿后无遮罩；点阵木棉自带两层扫光，调用它的行 MUST NOT 再为图标槽开启 `sweepIcon`（MUST NOT 叠两道遮罩）。图标状态 SHALL 只有三态：运行中扫光；定稿 + 展开为静态；定稿 + 折叠为同一静态。展开与收起 MUST NOT 改变图标状态。

思考行 SHALL 在图标槽渲染点阵木棉（运行中 `running=true`，定稿 `running=false`）。运行中摘要 SHALL 为 `正在思考 · {n}s···`（时长口径与状态行一致：客户端首见锚点、向上取整到秒、无前导零、`aria-hidden`），定稿 SHALL 为「已深度思考」。摘要跟随、展开后停止跟随、141px 展开体上限与 `aria-live` 口径 MUST 保持既有行为。思考行完成态是否附「（用时 n 秒）」不在本规格。

#### Scenario: 字符图标运行中扫光

- **WHEN** 工具行 `status` 为 `running`
- **THEN** 图标槽带移动遮罩与 1.6s 线性动画；`ok` / `failed` / `cancelled` 时无遮罩

#### Scenario: 木棉不叠双遮罩

- **WHEN** 运行中的思考行
- **THEN** 图标槽自身不含 `icon-sweep`，扫光只来自木棉的高亮层

#### Scenario: 展开与折叠不改图标

- **WHEN** 运行中先展开再收起该过程行
- **THEN** 图标在两态下都保持扫光；定稿后展开或收起都保持静态

#### Scenario: 思考行运行文案

- **WHEN** 思考行在流式中已可见 12 秒
- **THEN** 摘要为 `正在思考 · 12s···`，时长随秒推进但不触发放播报

#### Scenario: 思考行定稿文案

- **WHEN** 该步 `model/response` 到达
- **THEN** 摘要变为「已深度思考」，图标只剩 35% 静态层
