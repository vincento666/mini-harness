## ADDED Requirements

### Requirement: 主会话区折叠行统一呈现

主会话区内所有过程 disclosure（轮标题、思考行、工具行、事件回显、压缩行，以及消息内工具结果的展开体）SHALL 遵守同一套折叠口径。折叠态 SHALL 只渲染标题行（轮标题为标题 + 箭头，过程行为图标 + 标题 + 箭头），MUST NOT 渲染正文、payload、计数、计时或摘要预览；这些内容 MUST NOT 进入 DOM。展开后 SHALL 才渲染正文与计数：轮统计（`N 步 · N 次工具调用 · N 个文件`）与工具行的 `+N −N` SHALL 出现在同一行，MUST NOT 分行堆叠。展开体 SHALL 对长串、URL、无空格长词使用 `overflow-wrap: anywhere`，MUST NOT 横向溢出。箭头 SHALL 紧跟标题、间距固定，MUST NOT 随内容长度漂到行尾；尺寸 12px、描边 1.7、颜色 `label-tertiary`，与「已深度思考」右侧箭头一致；方向 SHALL 为折叠指右（`›`）、展开指下（`⌄`），MUST NOT 出现左向或向上箭头。hover 与键盘焦点 SHALL 只让标题文字与箭头一起升到 `label-primary`，MUST NOT 改变行底色、MUST NOT 加下划线；点击同样 MUST NOT 加下划线。焦点环 SHALL 为 2px 实线、1px offset。

轮标题 SHALL 在正常收口时显示 `已完成，用时 {时长}`，时长取该轮 `turn/start` 到 `turn/end` 的日志时间，用 `formatDuration` 口径（秒 / 分秒 / 时分，零位不进文案）；MUST NOT 再显示 `已读取文件` 这类工具聚合标题。`stop_reason == ABORTED` 时 SHALL 显示静态「已停止」行：与「已完成」同构的标题行与底部发丝分割线，MUST NOT 渲染按钮、箭头、hover 反馈或展开体。轮标题与助手消息头 MUST NOT 渲染标题前系统图标或头像；助手消息头 SHALL 为纯文本、无框无底色；轮标题、助手消息头与展开统计 SHALL 从画布左缘自然起排，MUST NOT 留图标缩进。本 requirement 与「过程状态行与轮完成折叠」「事件时间线最小版」「计量、窗口预算与压缩呈现」中关于折叠态预览、折叠态计数、payload 摘要、完成态聚合标题、轮标题图标的旧表述冲突时，以本 requirement 为准。

#### Scenario: 折叠只有标题行

- **WHEN** 任一含正文、计时、计数或 payload 的 disclosure 处于折叠态
- **THEN** 该块只渲染标题行；正文、计时、计数、payload 均不在 DOM 中，轮统计与过程行计数在页面上不可见

#### Scenario: 展开后计数单行

- **WHEN** 展开一个带统计的轮标题，或展开一个带 `+N −N` 的工具行
- **THEN** 统计与计数出现在展开后的同一行（`flex-wrap: nowrap`、`white-space: nowrap`），所有子项基线一致，不出现第二行计数

#### Scenario: 长串不横向溢出

- **WHEN** 展开体含长 URL 或无空格长词
- **THEN** 展开体 `scrollWidth <= clientWidth`，文字按 `overflow-wrap: anywhere` 换行，画布不出现横向滚动

#### Scenario: 箭头尺寸、方向与位置

- **WHEN** 测量任一折叠 arrow 与折叠后的展开 arrow
- **THEN** 两者均为 12×12、`stroke-width` 1.7、颜色 `label-tertiary`；折叠态旋转 0°（指右），展开态旋转 90°（指下）；箭头左缘与标题右缘间距固定，且箭头不贴行尾

#### Scenario: hover 只升文字与箭头

- **WHEN** 指针悬停或键盘聚焦到任一 disclosure 的标题
- **THEN** 标题文字与箭头同时变为 `label-primary`；行底色保持透明，`text-decoration-line` 为 `none`

#### Scenario: 完成态标题恢复用时

- **WHEN** 一轮以 `MODEL_COMPLETED` / `TOOL_CALLS` 正常收口
- **THEN** 轮标题为 `已完成，用时 {秒/分秒/时分}`，不再出现 `已读取文件` 这类聚合标题；步数、工具调用、文件数与 token/s 仍只在展开后出现

#### Scenario: 已停止是静态行

- **WHEN** 一轮以 `ABORTED` 收口
- **THEN** 轮标题为「已停止」，与「已完成」共用同一标题行样式与底部发丝线；该行没有按钮、箭头、hover 反馈和展开体

#### Scenario: 标题前无系统图标

- **WHEN** 渲染轮标题或助手消息头
- **THEN** 标题前没有系统图标/头像，助手消息头为纯文本无框；标题、消息头与展开统计的左缘都对齐画布左缘，没有图标缩进
