## MODIFIED Requirements

### Requirement: 投影可追溯与安全渲染

壳的所有可见对话内容 SHALL 只由 durable 事件经纯函数 reducer 派生；MUST NOT 由组件私下 fetch 补状态或维护第二真源。assistant 正文与用户消息 SHALL 按「正文 Markdown 子集与流式渲染」渲染；其余事件 payload——过程行摘要与展开体、工具参数与结果、事件视图 JSON、命令结果、错误行与围栏文本、attempt 文本——SHALL 按纯文本渲染。**上述清单之外的任何 payload SHALL 默认按纯文本渲染**（白名单之外没有 Markdown）。任何路径 MUST NOT 使用 `dangerouslySetInnerHTML` / `innerHTML`：Markdown 解析结果 SHALL 是纯数据节点树，由组件映射为 React 节点。Markdown 源里的原始 HTML MUST 作为字面文本显示，MUST NOT 进入 DOM 解析、MUST NOT 成为可执行内容。令牌 MUST NOT 出现在任何渲染文本、错误正文或控制台输出里。

#### Scenario: 无第二真源

- **WHEN** 在会话打开、刷新与重连三种路径下观察同一段日志
- **THEN** 三种路径得到的消息与轮分隔完全一致

#### Scenario: payload 不注入 HTML

- **WHEN** 某条事件 payload 的 `detail` 含 `<img src=x onerror=...>`
- **THEN** 它作为纯文本显示，DOM 中没有新增 `img` 元素

#### Scenario: 正文里的 HTML 也是字面文本

- **WHEN** 一条 assistant 消息正文含 `<img src=x onerror=alert(1)>` 与 `<script>alert(1)</script>`
- **THEN** 两段都按字面文本显示在消息里，DOM 中没有新增 `img` 或 `script` 元素

#### Scenario: 过程文本仍是纯文本

- **WHEN** 某条 `tool/call` 的参数值含 `**粗体**` 与围栏反引号
- **THEN** 工具行摘录与展开体原样显示这些字符，不渲染成粗体或代码块

### Requirement: 行内动作按钮

过程行与消息行内的动作按钮（工具行「详情」「查看变更」、消息「复制」「来源」）SHALL 为 ghost 样式：静置无边框无底色，hover 才出 `--surface-hover` 与升色文字；命中区 SHALL ≥ 24px；每个按钮 SHALL 有可访问名（可见文本或 `aria-label`），纯图标按钮 SHALL 另有 `title` 提示。点击动作按钮 MUST NOT 改变所在过程行的展开态、MUST NOT 触发取数或滚动画布；例外是「跳到事件」：它 SHALL 按其既有语义切到事件视图并聚焦对应 `seq` 行（不改变任何行的展开态，也不滚动画布）。

#### Scenario: 详情不展开

- **WHEN** 在收起态的工具行点击「详情」
- **THEN** 右栏切换到工具详情，该行 `aria-expanded` 仍为 `false`

#### Scenario: 查看变更不展开

- **WHEN** 在收起态的 write/edit 工具行点击「查看变更」
- **THEN** 右栏切换到代码变更页，该行不展开

#### Scenario: 复制不展开也不滚动

- **WHEN** 在已收起的轮里点击某条消息的复制按钮
- **THEN** 剪贴板得到该消息正文原文，消息与轮父行的展开态、`scrollTop` 都不变

#### Scenario: 命中区与焦点

- **WHEN** 键盘 Tab 到动作按钮或指针悬停
- **THEN** 命中区高度 ≥ 24px，按钮有可见焦点环，静置时不显示边框

### Requirement: 正文内链

壳 SHALL 只把显式 Markdown 链接 `[text](target)` 识别为可点击链接。`target` 为工作区相对路径（可带 `#L<行号>`）时，点击 SHALL 打开右栏文件页并滚动到该行（行号为 1 起算，`#L10` 即第 10 行）；`target` 不存在时右栏显示「文件不存在」与路径，不弹全局错误。`http(s)` 链接 SHALL 在新标签打开并带 `rel="noopener noreferrer"`；`file://`、`javascript:`、`data:`、`vbscript:`、`blob:` SHALL 不渲染为可点击链接，SHALL 按原文显示。裸路径文本 MUST NOT 自动变成链接。

#### Scenario: 相对路径内链

- **WHEN** 回答包含 `[看这里](docs/a.md#L10)` 且文件存在
- **THEN** 点击后右栏文件页打开 `docs/a.md` 并定位到第 10 行

#### Scenario: 危险协议

- **WHEN** 回答包含 `[x](javascript:alert(1))`
- **THEN** 该文本不渲染为链接，点击不执行脚本

#### Scenario: 脚本与对象 URL 也不成链

- **WHEN** 回答包含 `[v](vbscript:msgbox(1))` 与 `[b](blob:https://x/1)`
- **THEN** 两处都按原文显示，画布内没有对应 `a` 元素

#### Scenario: 外部链接

- **WHEN** 回答包含 `[官网](https://example.com)`
- **THEN** 点击在新标签打开，`rel` 同时含 `noopener` 与 `noreferrer`

## ADDED Requirements

### Requirement: 正文 Markdown 子集与流式渲染

壳 SHALL 只对 assistant 正文与用户消息启用 Markdown，且 SHALL 支持以下子集：段落与硬换行、ATX 标题（`#` 到 `####`，视觉最多两级字号）、有序与无序列表（最多两级嵌套）、粗体/斜体/删除线、行内代码、围栏代码块、引用块、水平线、表格、链接。壳 MUST NOT 支持原始 HTML、数学公式、脚注与任务列表勾选交互。标题 MUST 保留语义层级（`h1`–`h4`），字号 SHALL 降级为最多两级。

链接 SHALL 沿用「正文内链」Requirement 的识别与打开语义（本 change 只把该白名单补上 `vbscript:` 与 `blob:`）；裸路径 MUST NOT 自动变成链接。

流式到达的正文 SHALL 可渲染未闭合围栏：未闭合时 SHALL 按已开代码块显示（含头部），其后收到闭合围栏时 MUST 复用同一代码块实例，MUST NOT 重挂载、MUST NOT 改变画布 `scrollTop`。增量到达 SHALL 重新解析整段文本，MUST NOT 引入客户端定时合并。解析抛错时整条消息 SHALL 回落为保留原文的纯文本显示，MUST NOT 吞内容或显示半截。

#### Scenario: 子集渲染

- **WHEN** 一条 assistant 消息含 `## 标题`、`- 项目`、`**粗体**`、`` `inline` `` 与一个 ```ts 围栏
- **THEN** 画布出现 `h2`、`li`、`strong`、`code`（行内）与一个带 `ts` 语言标签的代码块，且不出现字面的 `##`、`**` 或反引号

#### Scenario: 未闭合围栏稳定

- **WHEN** 流式中先收到一个未闭合的 ``` 围栏，随后同一 `step_id` 的 chunk 把它闭合
- **THEN** 两态下都是代码块；闭合前后画布 `scrollTop` 不变，已完成的段落与标题节点不被重挂载

#### Scenario: 危险链接不建锚点

- **WHEN** 正文含 `[x](javascript:alert(1))` 与 `[y](data:text/html,hi)`
- **THEN** 两处都按原文显示，画布内没有对应 `a` 元素

#### Scenario: 解析失败回落原文

- **WHEN** 解析器对某条消息抛错
- **THEN** 该消息以保留原文的纯文本形式显示，后续消息不受影响

#### Scenario: 三条路径同构

- **WHEN** 同一段含列表与代码块的文本分别经 snapshot 基线、durable 回放、刷新后呈现
- **THEN** 三种路径的 DOM 结构（块数与标签序列）一致

### Requirement: 代码块呈现

代码块 SHALL 由头部与正文组成：头部 SHALL 显示语言标签与一个复制图标按钮；语言取自围栏 info string 的首个词并转小写，缺省或为空时 SHALL 显示 `text`。正文 SHALL 使用等宽字体、`overflow-x: auto` 横向滚动、MUST NOT 显示行号；显示时 SHALL 裁掉尾部多余换行。代码块 SHALL 用 `--surface-raised` 底色与 6px 圆角承载，MUST NOT 加边框或阴影，MUST NOT 被当作打断阅读的卡片（不加卡片级 chrome，头部只有文字与图标）。复制按钮 SHALL 复制代码全文（不含语言标签、不含折叠省略），成功后 SHALL 换成对勾图标并保持 1s；按钮 SHALL 有可访问名与 `title`。代码块超过 400 行时 SHALL 只渲染前 400 行，并在底部提供「显示全部（共 N 行）」文本按钮；展开 SHALL 显示全部内容且 MUST NOT 改变所在滚动容器的 `scrollTop`。未闭合围栏同样 SHALL 显示头部与复制按钮，复制内容为当前已收到的代码。

#### Scenario: 语言标签与缺省

- **WHEN** 渲染 ```ts 与 ``` 两种围栏
- **THEN** 前者头部显示 `ts`，后者显示 `text`

#### Scenario: 复制回显

- **WHEN** 点击代码块复制按钮
- **THEN** 剪贴板得到完整代码；按钮 `aria-label` 变为「已复制」，图标换成对勾，1s 后恢复「复制代码」

#### Scenario: 长代码块折叠

- **WHEN** 渲染 500 行代码块
- **THEN** 初始只渲染 400 行并显示「显示全部（共 500 行）」；点击后 500 行全部渲染，`scrollTop` 与点击前相同

#### Scenario: 横向滚动不换行

- **WHEN** 一行代码宽度超过画布
- **THEN** 代码块 `scrollWidth > clientWidth`，`white-space` 为 `pre`，画布本身不出现横向滚动条

### Requirement: 图标按钮与可访问名

壳 SHALL 提供统一图标集：16px 内联 SVG、`stroke="currentColor"`、`fill="none"`、`aria-hidden="true"`，视觉随文字颜色。纯图标按钮 SHALL 必有 `aria-label` 与 `title`，MUST NOT 只有图标而无名字。命中区 SHALL 分级：行内/块内紧凑动作（消息动作、代码块头部）≥ 24px；独立工具区（composer、右栏）≥ 32px。禁用态 SHALL 用 40% 不透明度且 MUST NOT 有 hover 反馈；`prefers-reduced-motion: reduce` 下图标按钮 MUST NOT 引入新的位移或缩放动效。图标 MUST NOT 参与标题扫光（MUST NOT 挂 `background-clip: text` 或扫光类）。

图标化范围 SHALL 是：composer 的发送与停止、消息的复制与跳到事件、代码块的复制、右栏的收起/展开与关闭。以下动作 MUST 保留可见文字：`新建任务`、`查看变更`、`打开文件`、`详情`、审批与问答接管条的动作、会话删除与取消的最终确认。同一动作在画布、右栏与 composer 中 SHALL 使用同一图标；图标与文字并存时图标在左、间距 6px。

#### Scenario: 发送按钮只有图标但有名字

- **WHEN** composer 处于可发送状态
- **THEN** 发送按钮内没有可见文字节点，`aria-label` 与 `title` 都为「发送」，`svg` 的 `aria-hidden` 为 `true`

#### Scenario: 停止按钮可辨识

- **WHEN** 一轮正在运行
- **THEN** composer 显示停止图标按钮，`aria-label` 为「停止」，与发送按钮互斥出现

#### Scenario: 危险动作仍是文字

- **WHEN** 打开会话关闭确认或审批接管条
- **THEN** 这些动作仍是带可见文字的按钮，不是纯图标

#### Scenario: 键盘可见焦点

- **WHEN** 用 Tab 聚焦任一图标按钮
- **THEN** 该按钮出现可见焦点环（与既有 `:focus-visible` 规则一致），且不出现布局位移

#### Scenario: 减少动效不反弹

- **WHEN** 系统开启「减少动态效果」后操作图标按钮
- **THEN** 按钮无位移动画，复制回显仍在对勾与复制之间切换
