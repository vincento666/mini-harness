# Tasks

## C1 交互聚合（纯函数）

- [x] 1.1 `shell/src/core/groups.ts`：`TurnGroupRow.stopReason` + `stopLabelOf` / `endLabelOf`（`MAX_STEPS` / `FENCE_DENIED` / `ABORTED` / `PROVIDER_ERROR` / `CONTEXT_WINDOW_EXCEEDED` 各给中文收口词），先红（词表缺失）→ 转绿
- [x] 1.2 `shell/src/core/transcript.ts`：`turn/end.stop_reason` 落进轮级父行
- [x] 1.3 `shell/src/core/interactions.ts`：`deriveInteractions`（人类消息开新交互、goal 轮并入、被抢跑标 `interrupted`、`step/start` 计步、`turn/call` 计工具、写成功去重路径、用时按首末轮 ts），先红 → 转绿
- [x] 1.4 `interactionMeta` 六项指标文案（轮 / 步 / 工具调用 / 文件 / 读写命令 / 用时），单测钉值
- [x] 1.5 `segmentInteractions`：`before` / `body` / `after` / `status`；`MODEL_COMPLETED`/缺省才有最终总结，异常收口给状态行，`error`/`context-error` 留在外面，单测先红 → 转绿
- [x] 1.6 `collapseAction` + `COLLAPSE_GRACE_MS = 500`：进行中展开、收口延后折叠、goal `complete` 立即折叠、续轮回展开，单测四态

## C2 组件与装配

- [x] 2.1 `InteractionGroup.tsx`：原生 `button`、`aria-expanded`/`aria-controls`、Enter/Space、Esc 收起回焦、六项指标行、`data-state = running | interrupted | done`；jsdom 单测（默认收起、展开顺序、键盘、回焦、指标、状态字）
- [x] 2.2 `TurnGroup.tsx`：折叠态 `turn-preview` 槽位（只放最新未完成动作行），收口状态改用 `endLabelOf`；`tests/components/TurnGroup.test.tsx` 回归
- [x] 2.3 `SessionCanvas.tsx`：`entries → segments` 两遍装配、交互展开态 `Map`、500ms grace 计时器、切会话/卸载清理、错误行与最终总结留在外面
- [x] 2.4 `shell/src/shell.css`：`.interaction*` 与 `.turn-preview`（指标一行右对齐、≤720px 换行、中断态用 warn 色）
- [x] 2.5 `TurnRoundDivider`：`[轮 n/cap]` → `[目标轮 n/cap]`，goal round 与 kernel turn 不再混用「轮」
- [x] 2.6 既有壳单测按新层级更新（`SessionCanvas` / `Settings` / `GoalSummary` / `transcript` / `groups`）

## C3 端到端

- [x] 3.1 新夹具 `shell/e2e/fixtures/v5-interaction.json`（3 step + 中间正文 + 最终总结，含 3s `sleep` 留出运行窗口）
- [x] 3.2 `shell/e2e/v5-interaction.spec.ts`：真实交互完整形态（进行中折叠 + 预览、结束自动收起、最终总结在外、六项指标、键盘展开、轮展开顺序）
- [x] 3.3 同文件 goal 续轮：一次交互 2 个 kernel turn、`[目标轮 1/1]` 分隔线、goal `user/message` 不出气泡
- [x] 3.4 `shell/e2e/reveal.ts` 加 `expandInteractions`，既有 52 条主 E2E 与 14 条启动 E2E 按新层级更新并全绿
- [x] 3.5 1440 / 720 截图四态：`docs/verification/interaction-summary-collapse/01..04-{1440,720}.png`
- [x] 4.1 ~~步骤层：`transcript` 出 `step-group` 行（编号 / 工具数 / 有正文 / 收尾），`groupCanvas` 在轮内分步~~（2026-12-18 删除，见「层级合并修订」）
- [x] 4.2 ~~`StepGroup` 组件与样式（`sgroup-*`）：步骤标题 + 元信息、默认折叠、正在执行的那一步展开、键盘可达~~（同上删除）
- [x] 4.3 单测与 E2E 按新层级更新（`620` 单测、`52` 主 E2E、`14` 启动 E2E），补 `05-step-expanded` 截图（该截图随步骤层一起作废）

## 层级合并修订（2026-12-18）

- [x] M1 删除 `InteractionGroup` 与 `StepGroup`：画布只剩「轮标题 → 过程行」两层；轮标题是唯一 disclosure
- [x] M2 统计收口到 `TurnGroupRow`（`steps` / `counts` / `files`），工具调用数按 `counts` 求和、文件数按成功 `write`/`edit` 去重路径
- [x] M3 展开体恢复 `N 步 · N 次工具调用 · N 个文件` 与回合 token/s（`metering.rateRanges` 复用会话均值同一套步口径）；「1 轮」是常量，2026-12-18 独立验收后删除；收起态仍只有图标 + 标题 + 箭头
- [x] M4 异常收口原因只在展开态补一行（`turn-stop`），正常收口不写「已完成」
- [x] M5 删除 `.interaction*` / `.sgroup*` 等无消费者样式约 300 行；`transcript.ts` 不再算 `toolCalls` / `stats`
- [x] M6 规格改为「轮标题与过程行（两层）」8 个 Scenario；proposal 与 design §11 留档说明为什么合并层级
- [x] M7 轮标题命中区收窄：行容器改 `div`（`data-testid="turn-group"` 保留），唯一可点元素改成内层 `button`（`turn-title-button` 持 `aria-expanded` / `aria-controls`），图标与箭头 `pointer-events: none`，整行无 hover 底色（`v2-groups` 用坐标点击钉住）
- [x] M8 底部统计加 TTFT：`metering.sessionTtft` 取已完成步「请求 → 首个 chunk」均值，缺端点与时钟回拨剔除；无 usage 时也独立显示 `…`（I-1）
- [x] M9 左侧交互记录时间轴：`core/timeline` 派生刻度、三档长度与过渡、只在 hover 出气泡（时间左上 + 用户摘要正常字重 + 回答摘要弱化）、键盘只给焦点环、点击定位（`v18-timeline`）
- [x] M10 出货 token 补 `--duration-fast`：此前只在 `docs/prototype/tokens.css` 里有定义，壳里 38 处过渡实测全部失效成 `all 0s`（I-4）

- [x] M11 底部 TPOT 与 TTFT 合并为一组：单一左侧秒表图标、右侧同一行 `TPOT <值> · TTFT <值>`（分隔符同其余组），去掉「会话均值」「TTFT 均值」；组间 18px、组内 6px 与其余项一致，状态栏保持单行高度

## UAT-A 框架/布局（0.1.1 UAT 反馈 A 组）

- [x] A1 整页不滚：`html`/`body`/`#root` 锁 `100dvh` + `overflow: hidden`，`.app`/`.main` 改内部滚；`e2e/v6-layout.spec.ts` 钉 1440×900 / 1024×768 / 720×900 的 `scrollHeight`、画布内滚与 composer 底边
- [x] A10 标题栏：`SessionTopBar` 移出画布滚动区（标题 + 三页签左对齐、发丝线分界、右栏开关同栏同高）；页签状态进 store（`canvasTab`）
- [x] A11 三栏拖拽：`core/layout.ts` 夹取（min/max + `MAIN_MIN`）、`split-handle` 零宽命中区、localStorage `shell:layout:1` 持久化，窗口 resize 重夹
- [x] A7 左栏：「分组视图」改菜单（按分组 / 平铺），新建分组加原生目录选择器（preload `minihnsDesktop.pickDirectory` + 主进程 `dialog:pick-directory`），浏览器保留手填
- [x] A6 会话目录改 `~/.mini-harness`：`scripts/portable/start.sh|cmd` 认 `MINIHNS_HOME` 覆盖，Electron `serviceEnv()` 传主目录；`desktop/test/runtime.test.mjs` 钉 `homeDataDir`
- [x] A0 文档自相矛盾三处：proposal 非目标、design 层级图、verification README 的「step 级标题层未做」

## UAT-B UI 细节（0.1.1 UAT 反馈 B 组）

- [x] B5 composer 上边框流光：idle 只有静态细线（`data-running` 缺省），执行中才跑 `brand-flow 4.6s`（原型 7s 的 1.5x）；减少动效下停播
- [x] B3 相位与当前执行标题流光：轮标题、正在执行的步骤标题、交互总标题都消费同一个 `--sweep-phase` 时钟，自身不声明 `animation`
- [x] B4 单回合结束自动折叠：运行中手动开合不再钉死收口折叠（只有结束后开合才算定调）；`v5-interaction` E2E 在真实宿主会话里开合后等 500ms grace 仍收起
- [x] B9 思考行：标题图标改大脑（不再用木棉），展开体 `overflow-wrap: anywhere` + 横向隐藏，长行不溢出
- [x] B12a 事件行右侧展开/折叠箭头（`event-chevron`，`aria-expanded` 同步）
- [x] B12b 交付物卡片移到总结正文末尾：`splitSegment` 先从过程里摘出 `artifact` 行、再认最终总结，卡片排在总结之后且收起态可见；卡片改独立样式（图标 + 标题 + 路径 + 查看）
- [x] B2 composer 工作区切换：chip 列出分组（含未分组与原生目录选择器）；门户里选中即新会话落点，会话内切换 = 在该工作区新开一个会话（宿主工作区在建会话时固定）；设置「默认工作目录」补原生目录选择器
- [x] B13 会话内切模型：模型菜单合并宿主侧 `providers`（设置里加过的服务）与本地档案，切换体带 `provider/model/base_url`；**跨 provider 的密钥注入需要宿主在 `/sessions/{id}/model` 接 `provider_id`（本轮不改内核，记缺口）**

## UAT-0.1.5 反馈（issue #9 + 两处对齐）

- [x] C9 执行中界面卡死（GitHub issue #9）：SSE 帧按动画帧合批落投影（`core/reduce.ts` 的 `reduceMany` + store 帧队列），画布派生全部 `useMemo`（`transcript`/交互/分组/围栏/文件/相位/目标），`MarkdownText` 变 `memo`，窗口 resize 按帧合并；`v9-responsive` E2E 钉帧间隔与长任务
- [x] C9-E2E `shell/e2e/v9-responsive.spec.ts`：10 轮历史 + 400/200 段思考 + 200 段正文的长流式，执行中每 120ms 滚动一次并点开合总标题；判据 `maxGap < 250ms`、`gapsOver200 ≤ 2`、`maxLongTask < 250ms`、无慢消费者断流
- [x] C9-证据 `docs/verification/interaction-summary-collapse/issue-9-{before,after}.json`（修复前 766.6ms/3 次超 200ms/4 条长任务 1612ms；修复后 33.3ms/0/0）
- [x] C10 交互总标题收起态对齐 dsh：整行 32px、左右内边距 8px、标题 13/20、指标 12/16 右对齐、箭头贴右端、整行 hover 升色 + 淡底（去掉标题下划线）
- [x] C11 用户气泡动作对齐 dsh：动作在气泡下方 4px、用户侧右对齐、22×22 图标按钮 hover 底色；`v10-align` E2E 用 computed style 钉几何与字阶，并出 1440/1024/720 截图
- [x] C12 按参考图 `ref-0e211ed3` 复核两处：收起态只留「已完成，用时 …」+ 朝下箭头（无图标、无指标，用时不再进指标），展开态给五项指标；用户气泡下方改为「时间 + 复制」一行、右缘对齐气泡右缘（气泡下 8px、时间与图标 12px）；`v10-align` 钉 computed style 并留 `align-before-*` 前后对照
- [x] C13 #9 第二轮：用「长 bash + 大段流式正文」复现——`e2e/v11-stream-liveness.spec.ts` + 桩的 `/paced/v1/*`（40 片思考 → `bash sleep 6` → 400 片正文，20ms/片，前置 10 轮历史）；探针量首字延迟、正文增长节奏、帧间隔与长任务，判据不只 `maxGap`（`growthSteps`、`maxStall`、`maxSharePct`）
- [x] C13-fix 根因：合批只挂 rAF，rAF 停摆（遮挡窗口 / 后台标签 / 长任务饿死）时整轮一次都不落投影，恢复或收口时整段落出来；`stores/app.ts` 再加 100ms 墙钟上界（`FLUSH_MAX_DELAY_MS`），两条调度一起取消；`src/` 零改动
- [x] C13-证据 `issue-9-longtask-metrics.json`（rAF 正常：381 次增长 / 46.8 次每秒 / 最大停滞 49.3ms / 帧间隔 33.3ms / 长任务 0）、`issue-9-raf-suspended{,-after}.json`（停摆 1.5s 内 14–15 次增长）、`issue-9-stream-{1440,720}.png`
- [x] C14 移植 `change/network-permission` @ `d492f07`（后端三提交原样 cherry-pick，不重写、不另造字段）：`network_access` 权限轴默认开、`NETWORK_DISABLED` / `NETWORK_ERROR` 停轮、`session/start` 落盘与 host 入参校验、ADR 0070；壳侧 `prefs` / `createSession` body 跟随
- [x] C14-UI 设置「审批与沙箱」里的联网权限改长条胶囊开关（`role=switch` + `aria-checked`，36×20、圆角 999px、滑块滑 16px），默认开，关闭时提示「工具将无法联网」；`v12-network-permission` 钉几何与状态并出 1440/720 截图
- [x] C15 主会话区新消息钉顶：发送后把最新用户消息（含乐观气泡）停在视口上缘，尾垫补足下方增长空间并随内容收缩；流式期间不跟随、不抢滚动；用户上翻（wheel/touch 或 `scrollTop` 偏离锚点 >8px）即停止钉住，回底或点「回到最新」恢复跟随
- [x] C15-统计 总标题收起态同一行补「N 次工具调用 · N 个文件」、本轮平均 tok/s 与最右箭头（展开态仍是五项指标）；底部统计改为整段会话的「会话均值」；C12 的「收起态无指标」按 0.1.5 UAT 追加要求改回，参考图只保留字阶 / 间距依据
- [x] C15-口径 两个速率都复用 `model/response.usage.output_tokens` 与 `assistant/chunk` 时间戳（Σ output ÷ Σ 每步生成秒数），不改内核、不改协议；`v13-viewport-and-rate` 用 10 / 1 / 3 tok/s 三个不同值钉住「本轮 / 会话均值」
- [x] C15-证据 `viewport-anchored-{1440,720}.png`、`rate-scope-{1440,720}.png`、`align-geometry.json`

## 收尾（change 末尾固定）

- [ ] 5.1 真实端点验收：本 change 只改壳，未跑真实端点会话（宿主 `src/` 零改动）；待与 UAT 一起补
- [ ] 5.2 UAT 验收：场次手册骨架已立在 `docs/verification/interaction-summary-collapse-uat.md`（6 场次待跑），独立代理未跑
- [ ] 5.3 变异测试一轮：未跑
- [ ] 5.4 Learning Gate：未跑，收件箱未更新
