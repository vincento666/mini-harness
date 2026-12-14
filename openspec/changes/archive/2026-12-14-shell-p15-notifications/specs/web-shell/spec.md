## ADDED Requirements

### Requirement: 桌面通知（页面存活）

壳 SHALL 在当前会话出现关注事件且用户不在页面前台时发送浏览器通知。关注事件只有三类：新出现且未闭合的 `approval/request`、新出现且未闭合的 `question/asked`、新落盘的 `turn/end`。通知 SHALL 只在同时满足以下条件时发出：设置里的通知开关为开、`Notification.permission === "granted"`、页面不在最前（`document.hidden === true || document.hasFocus() === false`）、且不在回放模式。页面在前台且聚焦时 MUST NOT 发出通知。

通知 SHALL 以会话标题为标题（条目标题为空时回退 `session_id` 前 8 位），正文说明事件类型（需要审批的工具名或「计划复核」、需要回答的问题首行、本轮已完成或本轮停止原因），MUST NOT 包含工具参数、文件路径或密钥。同一事件 MUST 只通知一次（以 `approval` 的 `tool_call_id`、`question` 的 `question_id`、`turn/end` 的 `seq` 去重）；批量生成的通知 MUST 保持到达顺序（待决按 seq 升序，轮尾在末尾）。同一会话同一类事件 SHALL 共用一个通知替换键，后到者替换前一条（MUST NOT 在多轮任务里堆叠）。点击通知 SHALL 聚焦窗口并选中对应会话。

打开会话时 SHALL 建立静默基线：以 `?snapshot=1` 返回的 `last_seq` 为界，seq 不大于该值的 durable 帧 MUST NOT 触发通知；历史回放（已结束会话）MUST NOT 触发通知。快照不可得时该次连接 MUST 保持静默。刷新与首屏全量回放 MUST NOT 把历史事件重放成新通知；断线期间新落盘的关注事件在重连后 SHALL 提醒一次（视为「错过但仍在等」），MUST NOT 借此补发更早的历史。

浏览器通知权限 MUST 只在用户手势（设置面板的通知开关或「请求权限」按钮）内请求，MUST NOT 在页面加载或事件到达时自动弹出。权限被拒绝或浏览器不支持时，壳 SHALL 在设置面板显示明确状态，MUST NOT 把通知标记为已开启，MUST NOT 抛错或阻塞会话。持久化的开关为开但浏览器权限已被撤销（`denied` / `unsupported`）时，设置面板 SHALL 把开关显示为关闭，MUST NOT 改写持久值（恢复权限后仍按原开关生效）。通知设置 SHALL 持久化在壳侧偏好中，**缺省为开启**；权限未授予时 SHALL 显示「待授权」提示，且实际发送仍以浏览器权限为准。

通知 MUST NOT 新增网络请求、MUST NOT 改变事件流或日志、MUST NOT 依赖宿主协议新增字段；跨会话待决检测不在本 Requirement 内（宿主 `GET /sessions` 没有 `pendingInteraction` 时壳 MUST NOT 伪造）。

#### Scenario: 后台收到审批请求

- **WHEN** 通知已开启且已授权，页面切到其它标签页，当前会话落一条 `approval/request`
- **THEN** 壳发出一条通知，标题为会话标题，正文含「需要审批」与该工具名；同一 `tool_call_id` 不重复通知

#### Scenario: 页面在前台不提醒

- **WHEN** 页面可见且窗口聚焦，当前会话落一条 `approval/request` 或 `turn/end`
- **THEN** 壳不发出任何通知（接管条与轮尾照常渲染）

#### Scenario: 轮结束通知

- **WHEN** 页面不在最前，当前会话落一条 `turn/end`（`stop_reason` 为 `MODEL_COMPLETED`）
- **THEN** 发出「本轮已完成」通知；`stop_reason` 为失败或取消时正文给出对应停止原因

#### Scenario: 计划复核按审批通知

- **WHEN** 页面不在最前，内核为 `exit_plan_mode` 落一条 `purpose="plan-review"` 的 `approval/request`
- **THEN** 发出审批通知，正文为「需要审批：计划复核」，不新增独立事件类型

#### Scenario: 多轮任务不堆叠通知

- **WHEN** 目标自动续跑连续完成七轮，页面始终不在最前
- **THEN** 每轮各触发一次通知构造，但同一会话同一类的通知替换键相同（后到者替换前一条）

#### Scenario: 断线期间的新事件

- **WHEN** 连接中断期间落了一条新的 `approval/request`，随后续读重连
- **THEN** 该审批在重连后提醒一次；断线前已读过的历史事件不补发

#### Scenario: 点击通知回到会话

- **WHEN** 用户点击一条通知
- **THEN** 窗口被聚焦，壳选中该通知对应的会话

#### Scenario: 静默基线

- **WHEN** 打开一个日志里已有 `turn/end` 与未闭合 `approval/request` 的会话，且页面不在最前
- **THEN** 加载与首屏回放期间零通知；只有 seq 大于快照 `last_seq` 的新帧才可能触发

#### Scenario: 权限只在手势内申请

- **WHEN** 页面首次加载，或事件到达时权限仍为 `default`
- **THEN** 壳不弹权限提示；只有用户点击通知开关或「请求权限」时才请求

#### Scenario: 权限被拒

- **WHEN** 浏览器拒绝通知权限，用户再次打开设置面板
- **THEN** 面板显示「已被浏览器拒绝」，开关显示为关闭（即使持久值仍为开），会话与审批不受影响；恢复权限后重新打开面板即按原设置生效

#### Scenario: 不伪造跨会话提醒

- **WHEN** 另一个未选中的会话在等审批（它的 durable 投影未加载）
- **THEN** 壳不发出该会话的通知，也不读取它的事件

## MODIFIED Requirements

### Requirement: 响应式底线

壳 SHALL 保证对话中栏始终可用：窗口宽度 < 1000px 时右栏展开 SHALL 以覆盖式抽屉呈现（绝对定位、带遮罩、点击遮罩关闭），MUST NOT 挤压中栏；窗口宽度 < 720px 时左栏 SHALL 默认收起，并提供可键盘操作的开合入口（「会话」按钮 + 遮罩），展开时以覆盖层呈现。断点以上（≥1000px / ≥720px）SHALL 保持现有占位布局，DOM 与交互不变。审批/问答接管条在 ≤720px 视口下 SHALL 完整落在视口内（接管条自身不横向溢出），操作按钮（批准/拒绝、提交）SHALL 可达且命中区高度 ≥ 24px；问答标题与选项 SHALL 换行而不是挤出视口；左栏在 ≤720px 展开后，会话状态点 SHALL 可见且行不横向溢出；MUST NOT 通过挤压中栏或隐藏操作按钮来适配窄屏。页面级横向溢出 SHALL 不超过既有右栏图标按钮的 1px（既有缺陷，人裁不在本 change 修）。

#### Scenario: 窄屏中栏可用

- **WHEN** 视口为 375×812 并打开一个会话
- **THEN** 中栏滚动区宽度 ≥ 300px（本 change 自定阈值，非 PRD 定值），左栏不可见；点击「会话」后左栏覆盖显示，点遮罩收起

#### Scenario: 窄屏审批条可用

- **WHEN** 视口为 375×812，当前会话停在写文件审批
- **THEN** 接管条与批准/拒绝按钮都在视口内、按钮命中区高度 ≥ 24px，接管条自身不横向溢出（页面基线可能保留既有 chrome 的 1px 溢出，不计入本判据）

#### Scenario: 窄屏问答条可换行

- **WHEN** 视口为 375×812，当前会话停在一条长问题（超过一行）的问答
- **THEN** 问题标题与选项纵向换行，答案输入框与提交按钮仍在视口内且可点

#### Scenario: 窄屏左栏状态点

- **WHEN** 视口为 375×812，点击「会话」展开左栏，当前会话正在等待审批
- **THEN** 该行琥珀状态点可见，行内容不横向溢出，点遮罩后收起

#### Scenario: 中等宽度右栏抽屉

- **WHEN** 视口为 900×900，右栏从收起态展开
- **THEN** 右栏覆盖在中栏右侧，中栏宽度与收起时相同

#### Scenario: 宽屏行为不变

- **WHEN** 视口为 1440×900
- **THEN** 左栏常显、右栏展开占位，与 S3 行为一致
