## ADDED Requirements

### Requirement: 历史会话续聊（resume）

壳 SHALL 允许用户对 `status === "ended"` 的会话发起续聊：只读回放态显示「继续此会话」，点击后 `POST /sessions/{id}/resume`（无请求体），成功时以响应中的 `SessionEntry` 替换列表条目、状态转 `idle`，并**按与打开 idle 会话完全相同的路径重开连接**（snapshot 基线 → 无游标全量 durable 回放）。壳 MUST NOT 为 resume 特化连接逻辑、MUST NOT 在 resume 成功后继续走 `/history/events`。resume 失败 SHALL 在只读条内显示明确原因且不得静默：`SESSION_BUSY` → 「会话仍在运行，无法恢复」；`SESSION_NOT_FOUND` → 「宿主里找不到这个会话」；其余 → `${code}: ${detail}`。请求进行中按钮 SHALL 禁用，MUST NOT 重复提交。切换会话 SHALL 清空上一次的恢复错误与进行中状态。只读期间壳 MUST NOT 发送 `/messages`、`/cancel`、审批或问答请求。

#### Scenario: 同进程已结束会话续聊

- **WHEN** 用户打开一个 `ended` 会话并点击「继续此会话」，宿主返回 200 `{status: "idle"}`
- **THEN** 该列表项转 `idle`，composer 恢复可输入，随后发送的消息经活流到达画布

#### Scenario: 跨重启索引会话续聊

- **WHEN** 宿主重启后打开一个尾部闭合的磁盘索引会话并点击「继续此会话」
- **THEN** 宿主重装配句柄返回 200，壳同上进入活会话；壳不区分「同进程/重装配」

#### Scenario: 续聊后不再只读回放

- **WHEN** resume 返回 200 且壳已重开连接
- **THEN** 壳不再请求 `/history/events`，后续帧来自活会话 `/events`

#### Scenario: 会话仍在运行

- **WHEN** resume 返回 `SESSION_BUSY`
- **THEN** 只读条显示「会话仍在运行，无法恢复」，按钮恢复可点，不发起连接

#### Scenario: 找不到会话

- **WHEN** resume 返回 `SESSION_NOT_FOUND`
- **THEN** 只读条显示「宿主里找不到这个会话」，不静默

#### Scenario: 其它失败码不被误读

- **WHEN** resume 返回 `WORKSPACE_MISSING`（同为 HTTP 409）或未知 code
- **THEN** 只读条显示 `${code}: ${detail}`，MUST NOT 显示「会话仍在运行，无法恢复」；壳按 `code` 而非状态码分类

#### Scenario: 恢复中不重复提交

- **WHEN** 一次 resume 尚未返回时用户再次点击「继续此会话」
- **THEN** 壳不发起第二个请求、不改变列表条目状态，按钮保持禁用

#### Scenario: 只读态不越权

- **WHEN** 会话为 `ended` 且未 resume
- **THEN** composer 不可输入、不出现发送/停止按钮，壳不发送任何变更类请求

### Requirement: 历史回放与列表呈现

选中 `ended` 会话时壳 SHALL 在会话头显示「只读回放」徽标。左栏会话项 SHALL 显示状态点、标题、相对创建时间与 `turns` 徽标；`turns === 0` 时 MUST NOT 渲染轮次徽标；标题 SHALL 带完整文本的 `title`。首次加载会话列表期间 SHALL 显示加载文案；刷新失败 SHALL 保留已渲染列表（现有行为）。状态点 SHALL 只呈现协议给出的 `running/idle/ended` 三态，MUST NOT 虚构「待决」态。

#### Scenario: 只读徽标

- **WHEN** 选中一个 `status === "ended"` 的会话
- **THEN** 会话头出现「只读回放」徽标；选中 `idle` 或 `running` 会话时不出现

#### Scenario: 轮次徽标与时间

- **WHEN** 列表项 `turns = 3`
- **THEN** 该项显示「3 轮」与相对时间；`turns = 0` 的新会话只显示时间

#### Scenario: 加载态

- **WHEN** 首次请求 `GET /sessions` 尚未返回
- **THEN** 左栏显示「正在加载会话…」，不显示「暂无会话」

### Requirement: 响应式底线

壳 SHALL 保证对话中栏始终可用：窗口宽度 < 1000px 时右栏展开 SHALL 以覆盖式抽屉呈现（绝对定位、带遮罩、点击遮罩关闭），MUST NOT 挤压中栏；窗口宽度 < 720px 时左栏 SHALL 默认收起，并提供可键盘操作的开合入口（「会话」按钮 + 遮罩），展开时以覆盖层呈现。断点以上（≥1000px / ≥720px）SHALL 保持现有占位布局，DOM 与交互不变。

#### Scenario: 窄屏中栏可用

- **WHEN** 视口为 375×812 并打开一个会话
- **THEN** 中栏滚动区宽度 ≥ 300px（本 change 自定阈值，非 PRD 定值），左栏不可见；点击「会话」后左栏覆盖显示，点遮罩收起

#### Scenario: 中等宽度右栏抽屉

- **WHEN** 视口为 900×900，右栏从收起态展开
- **THEN** 右栏覆盖在中栏右侧，中栏宽度与收起时相同

#### Scenario: 宽屏行为不变

- **WHEN** 视口为 1440×900
- **THEN** 左栏常显、右栏展开占位，与 S3 行为一致

### Requirement: 主题对比度与焦点可见

壳的两套主题 SHALL 让正文、次级与更次级文本对各自背景达到 WCAG 2.x AA 普通文本对比度（≥ 4.5:1）；该不变量 SHALL 由读取 `src/index.css` 变量并计算对比度的单测守住。所有可聚焦控件 SHALL 有可见焦点指示（2px 焦点环）；MUST NOT 出现仅 `outline-none` 而无替代的控件。调试用原始状态码 chip（`showCodes === true`）SHALL 使用中性高对比配色，两主题均 ≥ 4.5:1；`showCodes` 默认 MUST 为 `false`。

#### Scenario: 次级文本对比度

- **WHEN** 分别以 `data-theme="dark"` 与 `"light"` 计算 `--n-500`、`--n-600` 对 `--n-950` 的对比度
- **THEN** 两者均 ≥ 4.5

#### Scenario: 键盘焦点

- **WHEN** 用户按 Tab 聚焦任意按钮或输入框
- **THEN** 该元素呈现 2px 可见焦点环

#### Scenario: 调试码默认隐藏

- **WHEN** 设置中 `showCodes` 为默认值
- **THEN** 围栏卡不渲染状态码 chip
