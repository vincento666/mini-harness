
## ADDED Requirements

### Requirement: Todo 计划条

壳 SHALL 把 `todos` 渲染为 composer 上方的计划条。唯一数据源是 durable 事件：`todo/updated` 到达时 SHALL 用其 `items` 整表替换（不合并），`turn/start` SHALL 清空为 `[]`。壳 MUST NOT 依赖 `session/projection` 帧（无 `id`/`seq`，属 ephemeral），MUST NOT 为 Todo 另发 `GET /projections/todos` 请求；只读回放同样只靠 durable 事件重建。空表 SHALL 自动隐藏整条计划条。非空时默认折叠为标题行 + 按状态计数，格式为「{completed} 完成 · {in_progress} 进行中 · {pending} 待办」，计数为 0 的段 MUST NOT 渲染；展开后逐项显示 `id` 与 `text`。

单项状态 SHALL 只用形状与字重区分：`pending` 空心圆环；`in_progress` 旋转指示器且该项文字加一档字重；`completed` 实心勾形且文字 muted、正常字重。MUST NOT 使用绿色勾或删除线；除错误态外 MUST NOT 引入语义色。计划条 MUST NOT 占用画布滚动的 DOM 身份，也 MUST NOT 在轮结束时自动展开全文。

#### Scenario: 空表自隐藏

- **WHEN** 当前轮的 `todos` 为 `[]`
- **THEN** composer 上方不出现计划条，也不留空白占位

#### Scenario: 计数与零段省略

- **WHEN** `todos` 含 1 个 completed、2 个 in_progress、0 个 pending
- **THEN** 折叠头显示 `1 完成 · 2 进行中`，不出现「0 待办」

#### Scenario: 整表替换而非累加

- **WHEN** 先收到含 3 项的 `todo/updated`，再收到含 1 项的 `todo/updated`
- **THEN** 计划条只显示后一份的 1 项，不残留前一份的 2 项

#### Scenario: 回放零投影请求

- **WHEN** 刷新页面并按游标重放，或打开一个已结束会话
- **THEN** 计划条计数与刷新前相同，网络记录里没有 `GET /projections/todos` 请求

### Requirement: Goal 目标区与轮次

壳 SHALL 从最后一条 `goal/updated` 派生当前目标快照（缺 `goal` 键表示没有目标，`null` 表示清除）；右栏 SHALL 提供可折叠的目标摘要条，显示 `objective`、`phase`、`rounds_started/max_rounds` 进度。目标轮次 SHALL 在画布内显示 `[轮 n/cap]` 分隔线，`n` 取该轮 `user/message.source.round`（`source.kind == "goal"`），`cap` 取生成该轮时快照的 `max_rounds`（按 `source.revision` 匹配；找不到当期快照时回落最新值）。壳 MUST NOT 把 `goal/updated` 的 `revision` 当作轮次。`source.kind == "goal"` 的 `user/message` MUST NOT 渲染为用户气泡，也 MUST NOT 把 `<goal_round>…</goal_round>` 正文当普通消息显示；只显示轮次分隔线（可附 objective）。

终态 SHALL 以画布轮末横幅呈现：`phase == "paused"` 显示「目标已暂停」；`phase == "blocked"` 且 `blocked_reason.code == "round-limit"` 显示「已用尽」+ `blocked_reason.message`；`phase == "blocked"` 且 `blocked_reason.code == "model-reported"` 显示「目标已阻塞」+ `blocked_reason.message`；`phase == "complete"` 显示「目标已完成」。MUST NOT 把 `blocked` 渲染成成功，MUST NOT 为进程内 `stalled` 编造 durable 横幅。

#### Scenario: 轮分隔逐轮递增

- **WHEN** 回放一个含 7 个 goal 轮次的会话，各轮 `round` 为 1..7
- **THEN** 画布依次出现 `[轮 1/8]` … `[轮 7/8]`，不跳号、不重复

#### Scenario: 进度取快照而非事件条数

- **WHEN** 同一 `revision` 内 `rounds_started` 从 2 推进到 3
- **THEN** 目标区进度显示 `3/8`，且不因 `revision` 未变而停在 2

#### Scenario: 额度用尽横幅

- **WHEN** `goal/updated` 的 `phase` 为 `blocked` 且 `blocked_reason.code` 为 `round-limit`
- **THEN** 显示「已用尽」与 `rounds_started/max_rounds`，不显示完成态样式

#### Scenario: 清除目标

- **WHEN** 收到 `goal/updated` 且 `goal` 为 `null`
- **THEN** 目标摘要条与轮次进度消失，后续普通轮不显示 `[轮 n/cap]`

#### Scenario: goal 轮不冒充用户消息

- **WHEN** 回放一个 `user/message.source.kind == "goal"` 的目标轮次
- **THEN** 画布只出现 `[轮 n/cap]` 分隔线，不出现用户气泡，也不出现 `<goal_round>` 原文

### Requirement: 文件变更与 Diff

壳 SHALL 只把**完整读取**的成功 `read` 结果作为 before 基线：`tool/call.arguments.offset` 缺省或为 `1`，且结果不含 `(Output capped…)` 截断尾注、单行未被截断。路径键 SHALL 做词法归一（去掉开头的 `./`、折叠重复 `/`）；壳只做词法归一，不复制宿主的 realpath/casefold。只有基线存在时才计算 Diff：`write` 用 `arguments.content` 作为 after；`edit` 在 before 上按 `old_string` → `new_string` 替换，`arguments.replace_all === true` 时替换全部，否则只允许唯一匹配（多处匹配时宿主已返回 `EDIT_TARGET_AMBIGUOUS`，壳 MUST NOT 生成 diff）。工具行 SHALL 对 write/edit 显示该文件的 `+n −n` 行级统计，并展开显示摘要 Diff。

右栏「代码变更」页 SHALL 提供三层视图：本次任务/轮的全部变更文件（路径 + 单文件 `+n −n`）→ 选中文件 → 完整行级 Diff。变更集合只来自 `read` / `write` / `edit` 事件，MUST NOT 把 `bash` 的写入算进统计；页面顶部 SHALL 常驻「bash 修改不计入变更统计」。**没有完整 read 基线时 MUST NOT 伪造 before**：显示「没有读取基线，无法比较」，只看 after 的增行。单文件超过 2000 行时 SHALL 截断并提示「Diff 已截断」，MUST NOT 冻结 UI。Diff MUST NOT 渲染工作区外路径的内容：以 `session/start.workspace` 为根做前缀判定，越界只显示路径。

#### Scenario: write 基于 read 基线

- **WHEN** 先 `read` 同一路径得到 3 行，再 `write` 5 行内容，其中 2 行相同
- **THEN** 行内统计与右栏 Diff 显示相应 `+3 −1`，旧 3 行来自 read 缓存

#### Scenario: 无基线不猜旧文

- **WHEN** 未经 `read` 直接 `write` 一个新路径
- **THEN** Diff 显示「没有读取基线，无法比较」，after 全部按新增行计，不显示任何虚构的删除行

#### Scenario: edit 的 before/after

- **WHEN** 先 `read` 含 `foo` 的文本，再 `edit` 把 `foo` 替换为 `bar`
- **THEN** Diff 中该行显示 `-foo` / `+bar`，未改动行保持不变

#### Scenario: bash 盲区提示

- **WHEN** 一轮里只有 `bash` 写入而没有任何 read/write/edit
- **THEN** 代码变更页为空，但顶部仍显示「bash 修改不计入变更统计」，不显示空白错误页

### Requirement: 围栏教学卡

壳 SHALL 把两类来源渲染为画布内独立教学卡：① `error/fence` 事件（`code ∈ OUTSIDE_WORKSPACE | SANDBOX_DENIES_WRITE | SANDBOX_UNAVAILABLE | APPROVAL_DENIED | APPROVAL_UNAVAILABLE`）；② `tool/result` 的 `outcome ∈ WRITE_WITHOUT_READ | STALE_EDIT`（这两者不落 `error/fence`）。卡片显示 `code`、`path`（缺失时用 `raw_path`）、`detail`。码→文案逐条固定：`OUTSIDE_WORKSPACE`→「只能读写会话工作区内的路径」；`SANDBOX_DENIES_WRITE`→「当前只读档位不允许写」；`SANDBOX_UNAVAILABLE`→「没有可用的受限执行器」；`APPROVAL_DENIED`→「人拒绝了这次操作」；`APPROVAL_UNAVAILABLE`→「问不到人，按拒绝处理」；`WRITE_WITHOUT_READ`→「先 read 再 write/edit」；`STALE_EDIT`→「文件已变，先重新 read」。围栏卡 MUST NOT 替换或隐藏配对的工具卡；同一 `tool_call_id` 的工具卡 SHALL 显示失败态，围栏卡与工具卡可同时存在。围栏卡 MUST NOT 触发全局 `error-row` 横幅。

#### Scenario: 写前必读不落 fence

- **WHEN** `write` 返回 `WRITE_WITHOUT_READ`，日志只有配对的 `tool/result`、没有 `error/fence`
- **THEN** 工具卡失败态保留，旁边出现教学卡并显示「先 read 再 write/edit」

#### Scenario: 越界写

- **WHEN** `write` 被拒并落 `error/fence(code=OUTSIDE_WORKSPACE, raw_path="../x")`
- **THEN** 教学卡显示该路径与「只能读写会话工作区内的路径」，不渲染工作区外文件内容，`data-testid="error-row"` 数量为 0

### Requirement: 工件与文件浏览

`present/artifact` SHALL 渲染为内联工件卡，显示 `title` 与 `path`；点击 SHALL 自动展开右栏并切到「工件」页。工件内容 SHALL 经控制面 `GET /api/sessions/{id}/artifacts/{path}`（携带用户 Bearer，路径按 `/` 分段逐段 `encodeURIComponent`）读取：图片（png/jpg/jpeg/webp/gif）以 object URL 显示并适应面板宽度；Markdown、纯文本、HTML/SVG SHALL 以只读源码呈现（端点统一返回 `text/plain`）；未知扩展名 MUST NOT 渲染源码，只显示「不支持的类型，在终端打开」。MUST NOT 把 HTML/SVG 注入 `innerHTML` 或同源 iframe。已结束会话的工件同样可读（宿主从会话索引取工作区）。

`read` / `write` / `edit` / `present` 的卡片 SHALL 提供「打开文件」，在右栏「文件」页只读显示当前内容；文件页头部显示工作区相对路径，正文等宽、只读，MUST NOT 提供接受/拒绝、回滚或保存按钮。错误文案逐字固定：400→「路径越界」、403→「拒绝访问」、404→「文件不存在」、415→「不支持的类型，在终端打开」；都在右栏内显示，MUST NOT 弹全局错误。

#### Scenario: present 工件可读

- **WHEN** 会话落一条 `present/artifact(path="out/report.md", title="报告")`，该文件存在
- **THEN** 画布出现「报告」卡，点击后右栏工件页显示文件源码，路径与标题一致

#### Scenario: 未知类型降级

- **WHEN** 打开一个扩展名不受支持的工件（端点 415）
- **THEN** 右栏逐字显示「不支持的类型，在终端打开」，不渲染任何源码

#### Scenario: 图片不走 innerHTML

- **WHEN** 工件是 png
- **THEN** 通过鉴权 fetch 得到 blob 并以 object URL 渲染 `<img>`，页面不出现该图片的 data URI 注入到 HTML 元素

#### Scenario: 文件不存在

- **WHEN** 点击一个已被删除的路径
- **THEN** 右栏显示「文件不存在」与该路径，画布与其他面板不受影响

### Requirement: 正文内链

壳 SHALL 只把显式 Markdown 链接 `[text](target)` 识别为可点击链接。`target` 为工作区相对路径（可带 `#L<行号>`）时，点击 SHALL 打开右栏文件页并滚动到该行；`target` 不存在时右栏显示「文件不存在」与路径，不弹全局错误。`http(s)` 链接 SHALL 在新标签打开并带 `rel="noopener noreferrer"`；`file://`、`javascript:`、`data:` SHALL 不渲染为可点击链接。裸路径文本 MUST NOT 自动变成链接。

#### Scenario: 相对路径内链

- **WHEN** 回答包含 `[看这里](docs/a.md#L10)` 且文件存在
- **THEN** 点击后右栏文件页打开 `docs/a.md` 并定位到第 10 行

#### Scenario: 危险协议

- **WHEN** 回答包含 `[x](javascript:alert(1))`
- **THEN** 该文本不渲染为链接，点击不执行脚本

#### Scenario: 外部链接

- **WHEN** 回答包含 `[官网](https://example.com)`
- **THEN** 点击在新标签打开，`rel` 同时含 `noopener` 与 `noreferrer`

### Requirement: `@` 路径提示

composer 在光标前的 token 以 `@` 开头时 SHALL 弹出说明浮层：「输入工作区内相对路径，模型会用 read 读取」。提示 SHALL 只做说明与高亮，MUST NOT 发起文件列举请求、MUST NOT 插入补全项；继续输入或按 Escape SHALL 关闭浮层且不清空草稿。

#### Scenario: 输入 @ 只提示

- **WHEN** 用户在空 composer 输入 `@`
- **THEN** 出现说明浮层，网络面板没有新的文件列举/搜索请求

#### Scenario: Escape 关闭保留草稿

- **WHEN** 输入 `@docs/a.md` 后按 Escape
- **THEN** 浮层关闭，composer 仍保留 `@docs/a.md`

### Requirement: 右栏页签与自动展开

右栏 SHALL 默认折叠，提供「文件 / 代码变更 / 工件 / 工具详情」四个页签，目标摘要条位于页签上方并可折叠。点击「打开文件」「查看变更」「工件卡」「工具详情」SHALL 自动展开右栏并切到对应页签；展开状态与选中页按会话持久化（由 `runtime` 层写 localStorage，`stores` MUST NOT 直接访问 localStorage），切换会话 MUST NOT 强行关闭。摘要行/chevron 点击 MUST 只做行内展开，MUST NOT 打开右栏；右栏只由独立按钮或卡片动作打开。S2 MUST NOT 提供拖拽调宽、跨平台快捷键与移动抽屉（S3）。

#### Scenario: 工件卡切页签

- **WHEN** 右栏折叠且用户点击画布工件卡
- **THEN** 右栏展开并选中「工件」页，其他页签内容不被销毁

#### Scenario: 展开状态按会话保存

- **WHEN** 会话 A 展开右栏后切到会话 B，再切回 A
- **THEN** A 的右栏仍为展开，B 保持自己的状态
