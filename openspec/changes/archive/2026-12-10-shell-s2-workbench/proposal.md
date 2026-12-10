# shell-s2-workbench：proposal

## Why

- S1 已让「对话过程」可见可操作（流式、工具卡、审批/问答接管、轮折叠），但壳仍只是聊天窗：用户看不到 agent 的**计划（Todo）**与**跨轮目标（Goal）**，看不到**文件改了什么（Diff）**，也打不开 agent 交付的**工件（present）**。S2 把壳从「对话」推进到「代理工作台」。
- 所需事实都已在宿主协议 v1 里：`todo/updated`、`goal/updated`（含 `id/revision/objective/phase/max_rounds/rounds_started/blocked_reason`）、`present/artifact`（`path`/`title`）、`GET|HEAD /sessions/{id}/artifacts/{path}`（OQ4 已落地）、`error/fence`（`code`/`path`/`raw_path`/`detail`）。**本 change 预期零 `src/` 改动**，只新增壳侧投影、组件与测试。
- 2026-12-10 人裁把 S2 定为 F8 目标/Todo、F9 Diff/围栏卡、F10 工件面板与 `@` 路径提示；完成判据是真实端点多轮目标自动续跑可视化、present 工件壳内可读、围栏错误卡。

## What Changes

- **Todo 计划条（F8）**：只消费 durable `todo/updated`（整表替换）与 `turn/start`（清空），不依赖 ephemeral `session/projection`、不请求 `GET /projections/todos`；常驻 composer 上方，空表自隐藏；折叠头按状态计数（`1 完成 · 2 进行中 · 1 待办`，零段省略）；单项状态用中性灰图标（空心环 / 旋转 / 实心勾 + muted），只用形状与字重，不上语义色。
- **Goal 目标区（F8）**：右栏页签上方可折叠目标摘要条，显示目标正文、`phase`（active/paused/blocked/complete）、`rounds_started/max_rounds` 进度；画布内 goal 轮次显示 `[轮 n/cap]` 分隔线（来源 `user/message.source.round` 与同 `revision` 的 `max_rounds`），goal 轮正文不冒充用户气泡；终态横幅按 durable 相位映射「目标已暂停」「已用尽」「目标已阻塞」「目标已完成」，不为进程内 `stalled` 编造横幅。
- **Diff 与代码变更页（F9）**：壳在客户端缓存同一路径最近的 `read` 结果（OQ6 ①）；`write` 用 `arguments.content` 作为 after，`edit` 用 `old_string`→`new_string` 在缓存 before 上模拟 after；工具行内联 `+n −n` 摘要，右栏「代码变更」页按「总览 → 文件 → 行级 Diff」三层展示。**无 read 基线时明确显示「没有读取基线，无法比较」**，不伪造 diff；顶部常驻「bash 修改不计入变更统计」。
- **围栏教学卡（F9）**：教学卡来源 = `error/fence`（五个真实码）∪ `tool/result.outcome` 的 `WRITE_WITHOUT_READ`/`STALE_EDIT`；展示码、`path`/`raw_path`、`detail` 与逐字规矩；工具卡保留，二者不互相吞掉，也不弹全局横幅。
- **工件与文件浏览（F10）**：`present/artifact` 渲染内联工件卡（标题 + 路径），点击右栏「工件」页，经控制面 `/api/sessions/{id}/artifacts/{path}` 读取并鉴权；图片用 `fetch` → object URL 显示，文本/Markdown/HTML/SVG 按 `text/plain` 源码显示，未知扩展名只显示 415 与「终端打开」；`read`/`write`/`edit`/`present` 的卡片都提供「打开文件」，右栏「文件」页只读展示当前内容。
- **正文内链（F10）**：只识别显式 Markdown 链接 `[text](relative/path#L10)`；工作区相对路径点击打开右栏文件页并滚动到行；目标不存在时右栏显示「文件不存在」与路径，不弹全局错误；外部 `http(s)` 新标签 `noopener noreferrer`；`file://`、`javascript:` 不渲染为链接；裸路径不变链接。
- **`@` 路径提示（P1）**：composer 输入 `@` 弹出说明「输入工作区内相对路径，模型会用 read 读取」，纯提示 + 高亮，不做文件浏览/补全（OQ5 不做）。
- **测试与门禁**：壳三层测试扩到 S2 判据（core 投影、组件 RTL、Playwright mock E2E），并补一份由真实会话捕获的 goal 多轮 fixture；`scripts/shell-gates.sh` 继续作门禁。**不改 `src/`、不改宿主协议、不新增 Python 缝**。

## 明确不做

- 不做 F11 记忆面板、F12 计量汇总、F13 轨迹、F14–F16 设置与 S3 视觉（木棉/扫光/暗色/动效）。
- 不做 `@` 文件浏览/补全（OQ5）、工作区文件树、内容搜索；不做 bash 写入 diff、git status 全量真相（B 账）。
- 不做 HTML/SVG 交互预览（须独立 origin sandboxed iframe + CSP，P2）；v1 按源码 `text/plain` 降级。
- 不做右栏拖宽、快捷键与 <1000px 抽屉的完整视觉（S3），S2 只做页签切换与自动展开。
- 不做审批条内的 diff 预览升级（S1 已定不做）；不改围栏双轴、不新增工件写端点。
- 不做多用户、通知与移动审批（P1.5）。

## DSH 对齐（一手：PRD 附录 D 的 ui-conversation / ui-tool / ui-workspace README 摘要）

独立复核已完成，产物 `docs/verification/shell-s2-workbench-dsh-review.md`。仓库内没有 `ui-conversation` / `ui-tool` / `ui-workspace` 一手文本，UI 项不能写 `aligned`：

- **unverified**：TodoDock 位置/计数、diff 三层、围栏教学卡、工件 Preview、右栏页签——仅 PRD 附录 D 转述，无一手可核；行为按 PRD 与 mini 源码实现。
- **simplified**：Goal 的 `armed` / `stalled` 是进程内状态、不落日志，壳只显示 durable `phase` 与 `blocked_reason`；diff 只用客户端完整 read 基线（OQ6 ①），无回执差量；Markdown/HTML/SVG 不做富渲染；右栏拖宽与快捷键后置。
- **deferred**：HTML/SVG sandboxed 预览、工作区级变更真相、`@` 补全、右栏文件树、记忆面板。
- DSH 一手资料接入后可把 `unverified` 逐条升级。

## 人裁（2026-12-10）

- S2 = F8 / F9 / F10 / `@` 路径提示，一个 change；视觉动效与右栏完整交互留 S3。

## 待确认的简化（按建议执行，人审可推翻）

1. **Markdown 预览是否新增前端依赖**。PRD F10 要求 Markdown「预览/源码」；当前 `shell/` 无 Markdown 渲染器。建议：**S2 不新增运行时依赖**，Markdown 先按源码显示，预览留 S3；若坚持预览，需批准新增 `react-markdown`（或 `marked` + 净化）这一运行时依赖。
2. Goal 只显示 durable 相位；`armed` / `stalled` 不显示，`blocked` 分 `round-limit` 与 `model-reported` 两类横幅。
3. `[轮 n/cap]` 取自 `user/message.source.round` 与同 `revision` 的 `max_rounds`；`turn/start` 本身不带轮次字段（PRD 表述在此处按实际协议修正）。
4. Diff 只覆盖 read/write/edit；只有完整 read（offset=1、无截断）才作基线，否则显示缺口；bash 变更页顶部常驻盲区提示。
5. 右栏宽度、拖拽、快捷键与移动抽屉后置到 S3；S2 只做页签、自动展开与默认折叠。
6. `@` 只弹说明，不做补全；也不发任何新请求。
7. 右栏展开态与选中页由 `runtime/prefs.ts` 持久化，`stores` 不碰 `localStorage`（壳门禁）。
