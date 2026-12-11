# shell-s3-finish：proposal

## Why

- S1/S2 已把壳做到「能对话、能看代理干活」，但还缺 PRD §9 的 S3 收尾：用户看不到**记忆注入了什么**（F11）、看不到**本会话花了多少 token / 离窗口上限还有多远**（F12），事件视图只有平铺列表、没有**轮/步结构的轨迹与回放**（F13），也没有**设置面板与主题切换**（F16）。
- 所需事实全部已在宿主协议 v1 的 durable 事件里：`memory/loaded`（含 `scope/path/content/kind/dir`）、`model/response.usage`、`session/start.window/reserve`、`compaction/summary`、`error/context`、全部轮/步/工具事件。**预期零 `src/` 改动**，只新增壳侧投影、组件与测试。
- 2026-12-10 人裁把 S3 定为 F11 记忆徽标、F12 计量、F13 轨迹导航 + 回放、F16 设置面板、R2 折叠/展开视觉 UAT、暗色模式；完成判据是壳内计量与 `minihns usage` 零误差、R2 视觉 UAT 人跑三场、全量门禁不受影响。

## What Changes

- **记忆徽标（F11）**：会话头显示「记忆」徽标，唯一来源是 durable `memory/loaded`：**每个 scope 取最新一条**（`removed: true` 表示该 scope 已移除），与内核 `MemoryState` 同口径，而不是「最近一次 `turn/start` 之后」。索引模式（`kind == "index"`）按 `content` 里 `topics/<slug>.md` 链接计数 topic 并列出；非索引模式显示 `MEMORY.md`；零记录隐藏。压缩遮蔽后内核会重发一条，徽标随最新记录更新。MUST NOT 读当前磁盘记忆文件、MUST NOT 新增端点。
- **计量与预算（F12）**：composer 右侧常驻计量条，四桶（input_uncached / cache_read / cache_write / output）与内核 `collect_usage` 同口径（按 `step_id` 后写替换、总量求和）；窗口占用条以 `session/start.window/reserve` 为分母与 reserve 线、最近一次带 usage 的 `model/response` 的输入三桶 + output 为分子，>80% 琥珀、>95% 红；无 usage 显示 `—`，不估算。`compaction/summary` 渲染为画布 checkpoint 位置的单条折叠行（`shadowed_range` 是 `{start,end}` 闭区间，显示区间内记录条数与 `tokens_before → tokens_after`，可展开摘要，且不随轮末折叠消失）；`error/context` 渲染为红色可解释横幅。流式速率按 ADR-0063 在步末用真实 usage 计算，流式中显示 `…`。
- **轨迹导航与回放（F13）**：在「对话 / 事件」之外新增「轨迹」页签：按 Turn·Step 分组的事件树 + 指标 chips（总时长 / 轮数 / 步数 / 工具调用数）；每条记录带 SYSTEM / CONTEXT / USER / ASSISTANT / TOOL 角色标签与可见区分（PRD 点名的着色流）。工具行内联 `tool/call` 参数 JSON 与 `tool/result` 摘要，点击进入右栏工具详情。「重放」按钮按 seq 前缀在画布上动画重演（1x/2x/4x），以非 chunk 记录为节拍、chunk 随前缀一起显示；纯客户端、零请求、不写日志；结束后回到实时尾部，期间的 live 帧不丢失。
- **设置面板与主题（F16）**：左栏底部「设置」打开轻量面板，含模型组合档案、新建默认值（审批预设 / `max_steps` / `window` / `reserve` / workspace）、对话显示（节点自动折叠、主题）、宿主状态（`GET /health` 的 protocol/features/capabilities）。**不出现任何密钥值输入**；档案与默认值只存客户端 localStorage（经 `runtime/prefs.ts`）；新建任务面板从此预填。主题支持跟随系统 / 浅色 / 深色，默认跟随系统；通过 CSS 变量重映射现有 neutral 调色板实现，组件不再各自硬编码双主题。
- **R2 折叠/展开视觉 UAT**：场次手册 `docs/verification/shell-s3-finish-uat.md` 在 propose 时立骨架，含人跑三场（轮/步/目标三层可读性、节点折叠、主题观感）；表未填完不得归档。
- **测试与门禁**：壳三层测试（vitest core、组件 RTL、Playwright mock E2E）覆盖 S3 判据；用真实会话 durable 帧做计量黄金值，与 `minihns usage` 对同一日志的结果逐桶相等。`scripts/shell-gates.sh` 继续作门禁。**不改 `src/`、不改宿主协议、不新增运行时依赖。**

## 明确不做

- 不做记忆管理（lint / split / 浏览 topic 全文）——无 host API，仍走 CLI（OQ7）。
- 不做按步/按轮账单导出 CSV、历史会话累计（F12 P2）、`minihns usage` 的 cost 复算（壳只做四桶 token 实时近似并标注）。
- 不做轨迹的虚拟滚动、时间瀑布 Overview、深链锚点、断点/编辑重跑（DSH 轨迹包的富能力，deferred）。
- 不做 host 级 settings API、`settings.describe`、打开配置文件（DSH 的 loopback 特权面；mini 无此协议）。
- 不做右栏拖宽、快捷键、<1000px 抽屉、木棉/扫光动效（S3 PRD 只点名暗色与 R2 视觉 UAT；其余不进本 change）。
- 不做「流式回到底部」偏好项（PRD F16 提到但无行为定义；S1 的运行时跟随保持现状，偏好项 deferred）。
- 不做通知、移动审批（OQ17）、多用户、usage API（B 账）。

## DSH 对齐（一手 npm 包文档，2026-12-10 抓取）

一手出处（仓库 `docs/dsh-reference/` 只有索引，以下按包文档直取）：

- 轨迹：`@deepseek-ai/dsh-client-ui-trajectory` 0.0.1-rc.1，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-trajectory>（README 英/中，仓库 `github.com/deepseek-ai/deepseek-harness`，路径 `packages/client/ui-trajectory/README.zh.md`）——「turn-aware event ledger」「Thick rules mark Turn boundaries, compact inline markers identify Steps」「selection opens a local inspector for token usage, duration, Input, Output, and Timing」「standalone compaction request in its own `Between turns` section」「registers one view tab into the conversation's `'conversation.view'` slot ring」。
- 主题：`@deepseek-ai/dsh-client-ui-theme` 0.0.1-rc.1，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-theme>——`light`/`dark`/`system`，`system` 经 `prefers-color-scheme` 解析，服务发布 `ThemeSnapshot`，presenter 施加 `html { color-scheme }` 与 `body[data-ds-dark-theme]`；token 表是唯一颜色权威。
- 设置：`@deepseek-ai/dsh-client-ui-settings-general` 0.0.1-rc.1，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-settings-general>——Settings 面由 feature 包各自注册行，General 只拥有无主文案；本机配置动作与特权读取只在 loopback。
- 产品页（运行可追溯）：<https://www.deepseek.com/en/harness/>——「In the Trajectory view, you can inspect these records by source. Resume, fork, search, and replay all operate on the same event stream.」

结论只用 `aligned / simplified / deferred / unverified`：

- **aligned**：轨迹是视图 tab 环的一员；Turn 粗分隔 + Step 内联标记；主题 `light/dark/system` + `prefers-color-scheme` + presenter 施加根属性。
- **simplified**：轨迹不做虚拟滚动/时间瀑布/断点/深链，只做当前已加载窗口的树与 chips；选中记录只给全局 chips + 工具详情，不做独立 inspector；`compaction/summary` 只按 seq 位置单行，不做 `Between turns` 分区；设置是单面板四组，不做 feature 行注册；设置存 localStorage 而非 host settings API（mini 无 `settings.describe`/特权面）；主题用 CSS 变量重映射现有调色板，不引入 DSH token 表；回放按 seq 固定节拍，不做可变时间轴缩放。
- **deferred**：轨迹 Overview/时间轴缩放、编辑重跑、fork 对比；历史会话用量报表；右栏完整视觉。
- **unverified**：F11 记忆徽标（DSH 无对应公开一手文本）；composer 计量条的具体位置与文案（PRD 附录 D 转述 + 第三方插件 `dsh-token-meter` 的「状态栏 token 用量」形态，非官方一手）；`error/context` 横幅视觉。实现按 PRD 与 mini 源码语义走，一手资料补齐后可升级。

## 待确认的简化（按建议执行，人审可推翻）

1. **F12 流式速率**：按 ADR-0063，不引入 tokenizer、不做 3s 指数平滑；流式中显示 `…`，每个 step 定稿后用 `model/response.usage.output ÷ (首末 chunk 时间差)` 显示该步速率。它是观测值，不参与预算判断；精确账单仍以 `minihns usage` 为准。
2. **F11 topic 计数**：payload 没有 topic 数量字段；按该 scope 最新 `memory/loaded.content` 中 `topics/<slug>.md` 链接去重计数（索引模式）。非索引模式只显示 `MEMORY.md`，不显示 topic 数。
3. **F16 主题实现**：不新增依赖，不逐组件加 `dark:` 前缀；在 `tailwind.config.js` 把 `neutral` 映射到 CSS 变量，`index.css` 提供深/浅两套值；`html[data-theme]` + `color-scheme` 由 runtime 设置。默认 `system`。
4. **设置只影响客户端**：模型档案与新建默认值不改变 host 启动 flags；新建任务面板预填后仍可逐次覆盖。设置面板只显示 `api_key_env` 变量名，永不出现密钥值。
5. **轨迹是第三个页签**：「事件」保留平铺时间线；「轨迹」只做轮/步结构与回放，不替换事件视图。
6. **回放不写任何状态**：只按 `records` 前缀重算画布；不移动连接游标、不暂停 SSE、不发请求；结束后一次性恢复完整投影。

## 人裁（2026-12-10）

- S3 = F11 / F12 / F13 轨迹导航 + 回放 / F16 设置面板 / 主题（跟随系统·浅色·深色）/ R2 视觉 UAT，全部放在一个 change。
- F12 流式速率采纳「步末精确速率」，代价与替代方案见 ADR-0063；PRD P0 的 3s 平滑明确不实现。
