## ADDED Requirements

### Requirement: composer 附件（选择、拖拽、标签与上传）

Composer SHALL 支持通过隐藏的 `composer-file-input`（`accept` 至少含 `image/png` / `image/jpeg` / `image/gif` / `image/webp` 与 `text/*`）选择文件，也 SHALL 支持把文件拖到 `composer-card` 上松手添加；拖拽悬停时 SHALL 有可见的落区反馈。选中或拖入 SHALL 立即发起 `POST /api/sessions/{id}/attachments`（裸字节 + `X-Attachment-Name`），MUST NOT 等到发送时才上传。

附件 SHALL 以 tag 形式排在输入框**上方**（`composer-attachments`），每个 tag 显示类型图标、文件名与「类型 · 大小」（形如 `PNG · 6.2 KB`），并提供去除按钮（`aria-label` 含文件名）。上传中的 tag SHALL 与已完成可区分且不可发送；失败的 tag SHALL 显示可读原因、可单独移除，MUST NOT 阻塞其它附件或文本输入。MUST NOT 显示缩略图或图片预览。

标签状态 SHALL 按会话保留：切换会话再切回、审批/问答接管 composer 后标签仍在；`composer-more` 的「清空草稿」SHALL 同时清空标签。

发送成功后（`202`，含 `queued: true`）SHALL 清空标签；`409 SESSION_BUSY` 或其它失败 MUST NOT 清空标签。客户端 SHALL 在上传前按上限预判（单文件 20 MiB、单消息 4 个），超限 SHALL 以 tag 级错误说明，MUST NOT 发请求。

#### Scenario: 选图后标签在输入框上方

- **WHEN** 通过 `composer-file-input` 选择一个 6.2 KB 的 PNG
- **THEN** `composer-attachments` 里出现一个 tag，文本含文件名与 `PNG · 6.2 KB`；同时发出一次 `POST /api/sessions/{id}/attachments`，请求体字节与原文件相同

#### Scenario: 拖拽入卡

- **WHEN** 把一个 JPEG 文件拖到 `composer-card` 上并松手
- **THEN** 与选择文件走同一条上传路径，出现同样的 tag；拖拽悬停期间有落区反馈；页面不导航、不打开文件

#### Scenario: 上传失败可移除且不阻塞

- **WHEN** 上传返回 `415 ATTACHMENT_TYPE_UNSUPPORTED`
- **THEN** 该 tag 显示原因与去除按钮；输入框与发送按钮不受影响，移除后可以正常发送文本

#### Scenario: 上传中不能发

- **WHEN** 一个附件仍在上传中
- **THEN** 发送按钮禁用或提交被拒绝，MUST NOT 发出 `POST /messages`

## MODIFIED Requirements

### Requirement: 活会话发送与排队

Composer SHALL 在输入为空且没有成功上传的附件时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages` 或 `/commands`）。非空普通发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」并保留草稿可见性；`409 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。带附件的发送 SHALL 在请求体里带 `attachments`（已完成上传的 `id` 列表），文本可以为空；`202`（无论是否 `queued`）SHALL 清空文本与标签，失败 MUST NOT 清空。当前轮生效的 provider 未开启视觉而草稿里含图片附件时，Composer SHALL 禁用发送并在 `composer-attachment-hint` 说明原因（指向设置的「视觉」勾选），MUST NOT 发出请求。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复；用户气泡 SHALL 按 `user/message.payload.attachments` 渲染同样的附件 tag（`snapshot` 基线同样适用）。Enter SHALL 发送、Shift+Enter SHALL 换行、Cmd/Ctrl+Enter SHALL 与 Enter 等价。草稿 SHALL 按会话保留并在切换会话、审批/问答接管后恢复。会话 `ended`（自动恢复中、恢复失败）、子代理子会话（`depth > 0`，只读查看）或轨迹回放时 Composer SHALL 禁用并把原因写进 placeholder（自动恢复中「正在恢复会话…」、恢复失败「会话已结束」、子代理只读查看「子代理会话（只读查看）」、轨迹回放「回放中」）；审批/问答接管期间 SHALL 复用禁用姿态并把原因写进 placeholder，MUST NOT 用弹窗报错。已结束会话的自动恢复与错误提示见「已结束会话打开即自动恢复」。会话 `running` 时 SHALL 显示停止按钮（语义见「取消、跨会话草稿与命令面板」）。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `409 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容与已上传标签仍在 Composer 中

#### Scenario: 只有附件也能发

- **WHEN** 输入为空、有一个已完成上传的图片标签，当前模型已开启视觉
- **THEN** 允许发送，请求体 `content` 为空串且 `attachments` 含该 `id`；`202` 后标签清空，用户气泡里仍有该标签

#### Scenario: 未开视觉拦住图片

- **WHEN** 当前 provider 的 `vision` 为 `false`，草稿里有一个图片标签
- **THEN** 发送按钮禁用，`composer-attachment-hint` 说明「当前模型未开启视觉」；不发 `POST /messages`

#### Scenario: 只读与失败态占位说明禁用原因

- **WHEN** 当前会话为子代理子会话（`depth > 0`，无论 `status`），或自动恢复在途 / 恢复失败的顶层已结束会话
- **THEN** `composer-input` 禁用且 placeholder 分别为「子代理会话（只读查看）」「正在恢复会话…」「会话已结束」；不出现 `composer-ended` 只读条或 `composer-resume` 按钮；无选中会话时不渲染 Composer（空态由 `canvas-empty` 表达）

### Requirement: 设置面板与主题

壳 SHALL 在左栏标题行的「设置」图标按钮（`data-testid="settings-open"`，`gear`）提供设置入口，打开**居中浮窗**（`data-testid="settings-dialog"`：`role="dialog"` + `aria-modal="true"` + `aria-labelledby="settings-title"`）：浮窗语义（`role` / `aria-modal` / `aria-labelledby`）、覆盖整个视口且半透明黑底 + 背景模糊（computed `backdrop-filter` 不为 `none`）的遮罩、Esc、点击遮罩、右上角唯一的关闭图标按钮（`data-testid="dialog-close"`，`aria-label` 与 `title` 为「关闭」）、焦点陷阱、打开入焦与关闭回焦 SHALL 全部由统一的 `Dialog` 外壳拥有；壳内使用 `Dialog` 的浮窗（设置、启动引导、新建分组、完全访问风险确认）SHALL 共用同一套 `Dialog` 外壳与语义。内容面（含 `data-testid="settings-panel"`）MUST NOT 再挂 `role="dialog"` / `aria-modal` / `aria-labelledby`、MUST NOT 自带关闭图标按钮（表单动作按钮「取消」「确认」不算关闭控件、保留既有行为）、MUST NOT 再套第二层外框 / 底色 / 外内距（根节点四边 padding 为 0）。打开时焦点 SHALL 落在 `dialog-close`，关闭后 SHALL 还给 `settings-open`；Tab SHALL 在浮窗内首尾回绕，MUST NOT 跑出到侧栏或画布；内容超出时 SHALL 在浮窗内部滚动。打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。浮窗 SHALL 只保留**长期配置**四组：模型服务（宿主侧 provider 列表：每条显示名称、端点与模型、「已保存 token / 未保存 token」与「视觉」状态，可编辑、删除、设为默认、新增；编辑与新增复用启动引导的两模式表单；表单 SHALL 提供一个「视觉」勾选框（`provider-vision`），默认关闭，表示该记录当前模型能理解图片，随 `POST /api/providers` 保存并随 `GET /api/providers` 回显，壳 MUST NOT 从 `/models` 返回值推断该能力；token 不回显，编辑时留空即沿用宿主旧值）、新会话默认值（审批预设、workspace；workspace 留空表示宿主按会话自动生成）、对话显示（主题）、通知。设置 MUST NOT 出现某次会话的运行态信息（会话 id / 状态 / `max_sessions` / `queue_depth` / `approval_timeout_seconds` / `features` 等宿主状态），也 MUST NOT 出现环境变量名或任何以密钥值为初值的输入；`api_key_env` 只作为宿主侧兼容字段保留，MUST NOT 在启动引导与设置 UI 里暴露。默认 provider 与应用偏好 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage；provider 的端点与 token 只存宿主。旧 `settings.profiles` 档案只作为兼容输入保留（会话内模型下拉与 `api_key_env` 口径），读取时 `window` / `reserve` 坏值 SHALL 丢弃该键、保留其余字段，MUST NOT 阻塞加载。设置 MUST NOT 修改 host 启动参数；新建会话 SHALL 引用 `settings.default_provider_id`（没有时回落到旧档案），允许在工作区默认值里逐项覆盖。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 设置是居中浮窗

- **WHEN** 点击标题行的 `settings-open`
- **THEN** 出现带遮罩的 `role="dialog"` + `aria-modal="true"` 浮窗（`settings-dialog`）；`settings-panel` 位于其内且自身不带 `role` / `aria-modal`；唯一关闭图标控件是 `dialog-close`；焦点落在 `dialog-close`；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同；按 Esc 后浮窗关闭且焦点回到 `settings-open`

#### Scenario: 单层 dialog 与唯一关闭控件

- **WHEN** 分别打开设置、启动引导、新建分组与完全访问风险确认四个浮窗
- **THEN** 每个浮窗中 `role="dialog"` 节点只有一个且是 `Dialog` 卡片（`settings-dialog` / `start-dialog` / `new-workspace-dialog` / `permission-confirm`），内容面（`settings-panel` / `start-panel` / `new-workspace-panel`）MUST NOT 带 `role="dialog"` 或 `aria-modal`；关闭图标控件只有 `dialog-close` 一个，不存在 `settings-close` 文字按钮（表单动作「取消」「确认」不算关闭控件）

#### Scenario: 遮罩与关闭图标都能关且不发请求

- **WHEN** 点击遮罩，或点浮窗右上角的 `dialog-close`
- **THEN** 浮窗关闭，网络里没有 `GET /health` 之外的新请求，`localStorage` 里的偏好与关闭前相同；内容面的「取消」动作仍按其既有行为关窗（不算关闭控件）

#### Scenario: Tab 不跑出浮窗

- **WHEN** 设置浮窗打开时连续按 Tab
- **THEN** 焦点在浮窗内首尾回绕，不落到侧栏按钮或画布输入框

#### Scenario: token 不回显

- **WHEN** 打开设置面板，或点某条 provider 的「编辑」
- **THEN** 收起态没有任何密码输入；编辑态的 token 输入为空且占位文案说明「已保存密钥，留空则继续使用」；`GET /api/providers` 只回 `has_token`，localStorage 与页面正文里都没有 token 值

#### Scenario: 视觉开关随 provider 保存

- **WHEN** 在设置里编辑一条 provider，勾选 `provider-vision` 并保存
- **THEN** 请求体带 `vision: true`；保存成功后列表行显示「视觉」；重新打开编辑时该框为勾选态；`GET /api/providers` 的响应含 `vision`，且没有任何地方从 `/models` 推断能力

#### Scenario: 单入口新建请求体引用默认 provider

- **WHEN** 设置里的默认 provider 是宿主侧的一条记录，且没有选中工作区
- **THEN** 点 `new-session-open` 发出的请求体带该记录的 `provider_id`，MUST NOT 带 `provider` / `model` / `base_url` / `api_key_env` 原始字段，不弹任何表单

#### Scenario: 跟随系统

- **WHEN** 主题为 `system` 且系统配色在浅色与深色间切换
- **THEN** 根元素 `data-theme` 与 `color-scheme` 同步变化，无需刷新

#### Scenario: 主题持久化

- **WHEN** 选择「深色」后刷新页面
- **THEN** 页面仍为深色，且未发出任何与主题相关的请求

#### Scenario: 没有自动折叠开关

- **WHEN** 打开设置面板的「对话显示」组
- **THEN** 只有主题选项，没有「对话流节点自动折叠」开关；localStorage 里不存在该偏好键

#### Scenario: 设置不含会话运行态

- **WHEN** 打开设置面板并遍历内容
- **THEN** 没有会话 id / 状态、`max_sessions`、`queue_depth`、`approval_timeout_seconds`、`features` 等宿主或会话运行态信息；只有模型服务、新会话默认值、对话显示与通知四组长期配置
