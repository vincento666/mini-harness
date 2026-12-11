## ADDED Requirements

### Requirement: 语义 token 与字体基线

壳 SHALL 在 `src/index.css` 的两套主题（`data-theme="dark"` / `"light"`）中各定义一组语义变量：`--surface`、`--surface-raised`、`--surface-hover`、`--line`、`--line-strong`、`--fg`、`--fg-secondary`、`--fg-muted`，并由 `tailwind.config.js` 暴露为对应 utility（`bg-surface`、`bg-surface-hover`、`border-line`、`text-fg-secondary` 等）。`body` 的底色与前景 SHALL 取 `--surface` / `--fg`，MUST NOT 另取 `--n-950` / `--n-100` 以免与画布漂移。能与既有色阶同值的语义变量 SHALL 用 `var(--n-*)` 别名表达，取值只在 `--n-*` 一处维护。过程行、正文与新增控件 SHALL 只用语义名取色，MUST NOT 为「hover 底 / 引导线 / 次级文字」各自另挑 `neutral-*` 档位。`--fg-muted` 对 `--surface` 与 `--surface-hover`、`--fg-secondary` 对 `--surface` 的对比度 SHALL ≥ 4.5:1，由读取 CSS 的单测守门；既有 `--n-*` 值与 S3/S4 的对比度判据 MUST NOT 被改动。壳 SHALL 显式声明无衬线系统字体栈并开启抗锯齿；耗时、计数等数字 SHALL 使用 `tabular-nums`。

#### Scenario: 两主题语义 token 完备且不漂移

- **WHEN** 解析 `src/index.css` 的暗色块与浅色块（把 `var(--n-*)` 别名解析为具体三元组）
- **THEN** 八个语义变量在两块中各出现一次；`--surface` 解析值等于 `--n-950`、`--fg` 解析值等于 `--n-100`；`--surface-hover` 与 `--surface` 取值不同

#### Scenario: 次级与更次级文字可读

- **WHEN** 以两套主题分别计算 `--fg-muted` 对 `--surface`、`--fg-muted` 对 `--surface-hover`、`--fg-secondary` 对 `--surface` 的对比度
- **THEN** 六个值全部 ≥ 4.5

#### Scenario: 旧 token 不漂移

- **WHEN** 读取两套主题的 `--n-*`
- **THEN** 取值与 S4 归档时一致，S4 的对比度判据仍通过

#### Scenario: 字体栈与等宽数字

- **WHEN** 检查 `body` 与任务摘要行的时间/计数元素
- **THEN** `body` 使用声明的 `--font-sans` 系统栈；时间与计数元素的计算样式 `font-variant-numeric` 含 `tabular-nums`

### Requirement: 过程行统一视觉

本轮 SHALL 把画布内三处「摘要行 + 展开体」节点（思考行、工具行、任务头）迁到同一 `ProcessRow` 结构。摘要行最小高度 32px、左右内边距 8px、圆角 6px、**默认无边框、无阴影、无底色**；hover 时底色为 `--surface-hover`、摘要文字升一档；图标槽 16px 且颜色随文字（`currentColor`）；摘要 14px、元信息 12px 且为 `--fg-muted`；chevron 12px，展开时顺时针旋转 90°，`prefers-reduced-motion` 下不播放过渡。摘要行 SHALL 只暴露一个 disclosure 控件（覆盖整行的 `<button aria-expanded aria-controls>`）；不可收起的静态摘要行 MUST NOT 暴露 disclosure、chevron 或 `role="region"`。hover 作用域 SHALL 限于摘要行容器，MUST NOT 让悬停展开体也提亮摘要。展开体 SHALL 左缩进 24px、左侧 1px `--line` 引导线、上下内边距 4px，且 MUST NOT 再套卡片底色、圆角或边框。展开时按 `Esc` SHALL 收起并把焦点还给摘要行控件。三处节点既有的 `data-testid` 与 `data-*` 锚点 SHALL 保留（工具行新增 `data-expanded` 与 `aria-expanded` 同步）。每一行 SHALL 额外输出 `<testId>-surface`（行容器）与 `<testId>-summary`（摘要文字层）两个测量锚点。

#### Scenario: 静置无卡片

- **WHEN** 打开任一含工具行与思考行的会话
- **THEN** 摘要行容器 `border-width` 全为 0、`box-shadow` 为 `none`、`background-color` 透明、`border-radius` 6px；单行节点高度落在 32–36px

#### Scenario: hover 只升一档

- **WHEN** 指针悬停在摘要行上（不在展开体上）
- **THEN** `-surface` 锚点底色变为 `--surface-hover`，`-summary` 锚点文字由 `--fg-secondary` 升为 `--fg`，图标 `color` 与摘要文字相同，不出现边框

#### Scenario: 展开体用引导线而非卡片

- **WHEN** 点击摘要行展开
- **THEN** `aria-expanded` 变 `true`；展开体左外边距 24px、左边框 1px、上下内边距 4px、自身无底色无圆角；chevron 旋转 90°

#### Scenario: Esc 收起并回焦

- **WHEN** 展开态下按 `Esc`
- **THEN** 节点收起，焦点回到该行的摘要按钮

#### Scenario: 减少动效

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 摘要行与展开体的 `transition-duration` 为 `0s`，chevron 仍能到达 90° 终态

#### Scenario: 任务头的两种形态

- **WHEN** 自动折叠开启时渲染任务头，或自动折叠关闭时渲染任务头
- **THEN** 前者有唯一的 `button[aria-expanded]` 与 chevron，点击切换且 `data-expanded` 同步；后者为同几何的静态条，MUST NOT 出现 `button[aria-expanded]`、chevron 或 `role="region"`；静态条与可收起形态的 `-surface` 总高 SHALL 落在 32–72px（统计行换行允许更高，但不许塌成一行以下）

#### Scenario: 锚点不退化

- **WHEN** 迁移后渲染三处节点
- **THEN** `tool-row` 保留 `data-name` / `data-status` / `data-call-id` / `data-subagent` 并新增 `data-expanded`；`reasoning-row` 保留 `data-running` / `data-expanded` / `data-seq`；`task-summary` 保留 `data-running`，可收起时带 `data-expanded`

### Requirement: 正文与消息层级

助手正文 SHALL 直接排在画布上（无底色、无边框、无圆角）；用户消息 SHALL 使用单一 `--surface-raised` 圆角块与助手正文区分。需要打断阅读以表达「错误 / 待决 / 教学」语义的元素 SHALL 继续使用卡片：围栏教学卡、错误行、审批/问答接管条、目标横幅、工件卡。单行状态（重试、被打断尝试、命令结果）SHALL 去边框；被打断尝试 SHALL 保留琥珀色文字且 MUST NOT 加底色，重试与命令结果 SHALL 用 `--fg-muted` 静默行呈现。

#### Scenario: 助手正文不是卡片

- **WHEN** 渲染一条 `assistant` 消息
- **THEN** 计算样式 `background-color` 透明、`border-width` 0、`border-radius` 0，文字为 `--fg`

#### Scenario: 用户消息仍可辨

- **WHEN** 渲染一条 `user` 消息
- **THEN** 该块底色为 `--surface-raised`、圆角存在，与助手正文一眼可分

#### Scenario: 单行状态不套卡片

- **WHEN** 会话里出现重试行、被打断尝试行与命令结果
- **THEN** 三者均无 `border` 与底色；被打断尝试的文字仍为琥珀色

#### Scenario: 教学元素不退

- **WHEN** 出现围栏错误
- **THEN** `fence-card` 仍保留边框类（本 change 不弱化教学元素）

### Requirement: 行内动作按钮

过程行内的动作按钮（工具行「详情」「查看变更」、消息「来源」）SHALL 为 ghost 样式：静置无边框无底色，hover 才出 `--surface-hover` 与升色文字；命中区 SHALL ≥ 24px；每个按钮 SHALL 有可访问名（文本或 `aria-label`）。点击动作按钮 MUST NOT 改变所在过程行的展开态。

#### Scenario: 详情不展开

- **WHEN** 在收起态的工具行点击「详情」
- **THEN** 右栏切换到工具详情，该行 `aria-expanded` 仍为 `false`

#### Scenario: 查看变更不展开

- **WHEN** 在收起态的 write/edit 工具行点击「查看变更」
- **THEN** 右栏切换到代码变更页，该行不展开

#### Scenario: 命中区与焦点

- **WHEN** 键盘 Tab 到动作按钮或指针悬停
- **THEN** 命中区高度 ≥ 24px，按钮有可见焦点环，静置时不显示边框
