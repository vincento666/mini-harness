# interaction-summary-collapse 证据

基线 `integration/nightly-2026-12-17` @ `25a5470`；分支 `change/interaction-summary-collapse`。`src/` 零改动，不动 0.1.1 发布线。

## 门禁实测

| 门禁 | 命令 | 结果 |
|---|---|---|
| 壳类型 | `cd shell && npx tsc --noEmit` | 0 |
| 壳单测 | `cd shell && UV_FROZEN=1 npx vitest run` | **83 文件 / 665 passed** |
| 壳构建 | `cd shell && UV_FROZEN=1 npm run build` | 通过（`dist/` 372.95 kB js / 73.27 kB css） |
| 主 E2E | `cd shell && UV_FROZEN=1 npx playwright test` | **65 条：65 passed**（含本轮 `v13-viewport-and-rate` 2 条） |
| 启动 E2E | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.start.config.ts` | **14 passed** |
| 桌面壳单测 | `cd desktop && npm test` | **48 passed / 1 skipped** |
| Python 格式 / 风格 / 类型 | `UV_FROZEN=1 uv run ruff format --diff src tests` / `ruff check src tests` / `mypy --strict src` | `165 files already formatted` / `All checks passed!` / `Success: no issues found in 61 source files` |
| Python 测试 / 覆盖率 | `coverage erase && coverage run -m pytest -q && coverage combine && coverage report --fail-under=94` | **1540 passed / 29 skipped，TOTAL 94.10%**；满载下 `test_user_token_cannot_open_data_plane` teardown 被 SIGTERM（单跑 1 passed，已知 flake） |

> `UV_FROZEN=1` 是本机必需：不带它时 `uv` 会重新解析依赖，`aiohttp>=3.14.5` 在解析器眼里已被 yank，`tests/core/kernel-diff.test.ts` 会因拉起的子进程失败而红（与本次改动无关）。

## 截图（1440 / 720）

| 文件 | 状态 |
|---|---|
| `01-running-1440.png` / `01-running-720.png` | 进行中：总标题「交互进行中」+ 指标，轮标题「执行中」，step 折叠只留一行「正在运行命令 · bash · sleep 3」 |
| `02-done-collapsed-1440.png` / `02-done-collapsed-720.png` | 结束后总标题收起：一行「已完成，用时 …」+ 朝下箭头，无图标、无指标；用户气泡下方「时间 + 复制」一行，右缘与气泡对齐 |
| `03-header-expanded-1440.png` / `03-header-expanded-720.png` | 总标题展开：轮标题 + 中间过程正文「先看一下现有笔记。」，最终总结仍在外面 |
| `04-turn-expanded-1440.png` / `04-turn-expanded-720.png` | 轮标题展开：4 个步骤标题（步骤 1–3 带「1 个工具」，步骤 4「有正文」），动作行仍折叠 |
| `05-step-expanded-1440.png` / `05-step-expanded-720.png` | 步骤展开：read / bash / write 三条动作行分别落在步骤 1–3 的步骤体里 |
| `06-layout-1440.png` / `06-layout-1024.png` / `06-layout-720.png` | UAT-A1：整页不滚；标题栏在画布外；720 下左栏收起、composer 常驻 |

## UAT-A 框架/布局（A 组）

`e2e/v6-layout.spec.ts`（3 条）与 `e2e/v7-sidebar.spec.ts`（1 条），全部按值断言：

| 判据 | 实测 |
|---|---|
| 1440×900 / 1024×768 / 720×900 三档 | `documentElement.scrollHeight`、`body.scrollHeight` 均 ≤ 视口高；`docWidth` ≤ 视口宽；画布 `scrollHeight > clientHeight`；composer 底边 ≤ 视口高 |
| 720 自适应 | 左栏 `display: none`、顶栏 `sidebar-toggle` 可见、右栏开关仍在标题栏、composer 可见 |
| 标题栏 | 标题与「对话」页签左缘差 ≤1px，页签在标题下一行；右栏开关与标题同高，开合前后纵坐标差 ≤1px；标题栏 `border-bottom` 宽度 > 0 |
| 三栏拖拽 | 左栏 +80px 生效且 `shell:layout:1` 的 `sidebar` 与实测一致，刷新后保持；右栏 -70px 生效；越界拖到 560px 上限；拖完仍无整页滚动 |
| 视图菜单 | `group-view-toggle` 打开 `view-menu`，选「平铺」后 `.session-groups` 带 `is-flat`；选回「按分组」恢复 |
| 原生目录选择器 | 注入 `window.minihnsDesktop.pickDirectory` 后点「选择目录…」回填 `/tmp/picked-ws`；浏览器无桥时不渲染该按钮（`NewWorkspacePanel` 单测） |

- **A6 会话目录**：`scripts/portable/start.sh|cmd` 认调用方传入的 `MINIHNS_HOME`（未给时仍落包内 `data/`），Electron 主进程 `serviceEnv()` 传 `~/.mini-harness`。组件单测钉 `homeDataDir('/home/u') === '/home/u/.mini-harness'`；**未跑真实便携包 smoke**（本机无打包产物），留给 prerelease 冒烟。
- **已知缺口**：老安装的 `runtime/<version>/data/sessions` 不自动迁移到 `~/.mini-harness`（升级后旧会话列表为空，日志仍在旧目录）。
- **证据分级**：滚动/尺寸/持久化判据是 measured（E2E 实测）；栏宽 min/max（左 200–360、右 260–560、主区 ≥420）是 inferred——DSH 没有可直接引用的一手数值，按现有 240/320 默认与最小可用主区反推。

## UAT-B UI 细节（B 组）

| 项 | 判据（按值） | 用例 |
|---|---|---|
| B5 上边框流光 | idle 的 `.composer-card::before` 无 `animation`、底色 `var(--border-l2)`；`[data-running="true"]` 才有 `brand-flow 4.6s`（原型 7s 的 1.5x） | `status-shimmer.test.ts` 规则体断言；`Composer.test.tsx` 钉 `data-running` 有/无 |
| B3 相位/动作标题流光 | 轮标题、正在执行的步骤标题、交互总标题都含 `var(--sweep-phase)` 与 `background-clip: text`，自身 `animation-name: none` | `status-shimmer.test.ts`、`InteractionGroup.test.tsx`（`sweep-host` 只在 running）、`v2-groups` 实测：标题 `background-clip: text`、`color: rgba(0,0,0,0)`，减少动效后 `background-image: none` 且 `color` = `--fg-secondary` |
| B4 单回合结束自动折叠 | 运行中开合总标题后，`turn/end` 落地仍延后 500ms 收起；结束后开合才保持 | `SessionCanvas.test.tsx`（运行中两次开合 → 收口 500ms 后 `aria-expanded=false`）、`v5-interaction` E2E 在真实 mock 宿主会话里同样断言 |
| B9 思考行 | 图标槽里没有 `kapok-icon`（改大脑 SVG）；展开体 `overflow-x-hidden` + `[overflow-wrap:anywhere]` | `ReasoningRow.test.tsx` 两条 |
| B12a 事件箭头 | 每条 `event-row` 都有 `event-chevron`，展开后 class 带 `rotate-90`，`aria-expanded` 同步 | `EventTimeline.test.tsx` |
| B12b 交付物位置 | `artifact` 行不在 `segment.body`，`after` 顺序为 `["message", "artifact"]`；「先正文后卡片」也能认出总结 | `interactions.test.ts` 两条；`s2-workbench` E2E 在交互收起态直接看到 `artifact-card` |
| B2 composer 工作区 | 门户选分组 → 新会话请求体 `workspace` = 该分组；会话内切到「未分组」→ 新会话请求体不带 `workspace`；设置「默认工作目录」的原生选择器回填 | `v4-workspaces.spec.ts` 新增 1 条；`Composer.test.tsx` 钉门户选择落进 `lastSelectedWorkspaceId`；`Settings.test.tsx` 钉选择器回填/浏览器无按钮 |
| B13 会话内切模型 | 设置里加过的宿主 provider 出现在 `model-option`（`data-key=provider:<id>`），切换体 `{provider, model, base_url}` | `Composer.test.tsx` |

- **B2 语义读法**：宿主在 `POST /sessions` 时把工作区固定住，`/model`、`/permission` 之外没有改工作区的端点。因此 composer 的工作区切换按「决定下一段会话落在哪」实现：门户里选中即落点；会话内切到别的分组会在该分组开一个新会话（`切换会新开会话` 写在菜单头），当前会话保留在左栏。
- **B13 已知缺口（要改内核）**：`/sessions/{id}/model` 只认 `provider/model/base_url/api_key_env/window/reserve/fixture`（`MODEL_SELECTION_KEYS`），不接 `provider_id`；宿主侧 provider 的 token 只在 `providers.json` 与建会话时的进程内 env 里，壳侧拿不到环境变量名。所以**同 provider 家族内换模型可用，跨 provider 切换会在宿主侧报 `MODEL_UNAVAILABLE`（环境变量未设置）**。补齐需要宿主在 `/model` 上做 `_bind_provider`（把 `provider_id` 换成端点四项 + `TOKEN_ENV_NAME`），本轮按「不改内核」留给后续 change。
- **证据分级**：以上均为 measured（单测 + E2E 实测）；B2 的「会话内切换 = 新开会话」是对 dsh 行为的 inferred 读法，DSH 没有可直接引用的一手实现可对照。

## 一次交互的完整形态（E2E 实测值）

夹具 `shell/e2e/fixtures/v5-interaction.json`：3 个 step 带工具 + 1 个收尾 step，中间正文「先看一下现有笔记。」，最终正文「读完了，也写好了摘要。」。

- 进行中：`interaction-group[data-state=running]`、`turn-group[data-open=false]`、`turn-preview` 只有一个 `tool-row`。
- 结束：500ms 后 `aria-expanded=false`、`turn-group` 不在 DOM；最终总结是容器外的 `message-row[data-role=assistant]`；中间正文不露出。
- 指标实测：`1 轮`、`4 步`、`3 次工具调用`、`1 个文件`、`读 1 · 写 1 · 命令 1`、`/^\d+s$/`。
- 键盘：标题按钮聚焦后 Enter 展开，展开体顺序实测 `["turn-block", "message-row"]`。
- goal 续轮（`s2-goal.json`）：`2 轮`、`[目标轮 1/1]`、goal `user/message` 不出用户气泡、最终总结「目标轮一完成。」在外。

## 单测覆盖（要求里的五条）

| 判据 | 用例 |
|---|---|
| 进行中默认折叠 | `deriveInteractions 指标 / 未收尾的最后一轮让交互保持运行`、`InteractionGroup 折叠与可达性 / 默认收起`、E2E `01-running` |
| 结束后自动收起 | `collapseAction 自动折叠时机`（defer / collapse / open / none 四态）、`SessionCanvas 交互收口后等 grace 再自动收起`（假定时器：`turn/end` 后仍展开，500ms 后收起）、E2E `02-done-collapsed` |
| 总标题指标计算 | `deriveInteractions 指标`、`interactionMeta` 五项钉值 + `interactionDurationMs`、`InteractionGroup 指标与状态` |
| 展开/收起顺序 | `segmentInteractions 排序与归属`、E2E 展开体顺序断言、`InteractionGroup 点开后在标题行之后出现过程区` |
| 最终总结不折叠 | `正常收口才有最终总结`、`最终总结正文留在外面`、E2E 摘要可见断言 |
| 步骤分层与默认折叠 | `groupCanvas 步骤标题排在它那一步的动作行之前`、`展开步骤只多出该步动作行`、`transcript step/start 投影成步骤行`、`StepGroup 折叠与标题`、`SessionCanvas 正在执行的那一步展开`、E2E `04/05` |
| 异常收口不造总结 | `异常收口不硬造总结：末段正文留在过程里，总结位置给状态行`、`endLabelOf 收口状态` |

## 步骤层（本轮补）

- 层级：交互 → 轮 → 步骤 → 动作行，三层折叠键分别是交互 `index`、轮号、`turn:step`。
- 步骤标题「步骤 n」+ 元信息「n 个工具 · 有正文」，两项都为零写「无输出」；正在执行的那一步默认展开。
- 动作行按 `tool/call.step_id` 归步；消息/工件/围栏不归步骤，排在轮体里（时间顺序）。
- 已知取舍：中间正文仍在轮体（轮标题之后），不进步骤体；末段总结正文作为最终总结提到交互外，因此末步标题的「有正文」指该步产出过正文，正文本身在总结位置。

## 两轴自查（实现侧，非独立复核）

- **规格 ↔ 实现**：`specs/web-shell/spec.md` 的「交互容器与总标题」逐条落在 `core/interactions.ts`（切分/指标/分段/折叠决策）+ `InteractionGroup.tsx`（标题与可达性）+ `SessionCanvas.tsx`（装配与 grace）；「轮收口状态与目标轮标记」落在 `groups.stopLabelOf` 与 `TurnRoundDivider`；派生需求「过程状态行与轮完成折叠」的改动点（折叠态预览、收口词、轮默认折叠）都在既有 `TurnGroup` 上，没有另起一层。
- **实现缺陷自查**：交互展开态以 `index` 为键、换会话重置（`lastSessionId` 守卫避免首帧把 `wasRunning` 抹掉）；计时器在切会话与卸载时清理；条目归属按 `seq` 区间而非下标，分页与 replay 时同一套逻辑；`snapshot` 基线不产交互（`interactions = []` 时整段平铺，与改动前一致）。
- **独立两轴复核**：未跑（子代理未产出可判结论），归档前补。

## 参考图复核（`ref-0e211ed3.png`，dsh 截图）

只按图动两处：交互总标题的收起态、用户气泡下方的动作行。

| 位置 | 改前 | 改后（按图） | 实测判据（`v10-align`） |
|---|---|---|---|
| 交互总标题收起态 | 大脑图标 +「本次交互」+ 六项指标 + 飘到行右端的箭头 | 一行内联「已完成，用时 …」+ 紧跟的朝下箭头；无图标、无指标；标题次级灰 500 字重（C15 按 0.1.5 UAT 补回工具/文件统计与本轮速率，见文末） | `titleText=/^已完成，用时/`、`markDisplay=none`、`metricsDisplay=flex`、`height=32`、`padding=8/8`、hover `rgba(35,35,36,.55)`、箭头距行右端 ≤16 |
| 用户气泡下方动作 | 只有两个图标，气泡下 4px | 时间在前（`M 月 D 日 HH:MM`，12px `label-tertiary`），复制/跳到事件在后；右缘与气泡右缘对齐；气泡下 8px、时间与图标间 12px | `actionsTop-bubbleBottom=8`、`actionsRight=bubbleRight=1228`、`copyLeft-timeRight=12`、`actionsChildren=[message-time,message-copy,message-source]` |

- 指标没删，只是从收起态移到展开态：参考图的收起态里没有轮/步/工具/文件那排。用时进了标题文案（`formatDuration` → `5 分 17 秒`），指标里去掉重复的 elapsed 项。
- 参考图只画了复制一个图标；「跳到事件」是壳里既有动作（`session-stream` 有用例从用户行跳事件），保留在复制之后，未按图删除。
- 截图与几何：`align-before-{1440,1024,720}.png` + `align-geometry-before.json`（改前）／`align-{1440,1024,720}.png` + `align-geometry.json`（改后，1440/720 为需求要的两档）。
- 读法说明：参考图只给了收起态；展开态保持原有层级（图标 + 标题 + 指标 + 朝上箭头），未按图外推。

## issue #9 第二轮：长任务 + 长流式正文，rAF 停摆时攒到结束才落

第一轮的 766ms→33ms 只在「rAF 正常回调」时成立。用户实测长任务仍会卡住、然后整段吐出。
`e2e/v11-stream-liveness.spec.ts` 用按节奏流式的本地桩（40 片思考 → `bash sleep 6` → 400 片正文，
20ms/片）+ 10 轮历史复现，探针量首字延迟、正文增长节奏、帧间隔与长任务：

| 场景 | 首字（思考） | 正文首字 | 增长次数 | 每秒增长 | 最大停滞 | 单次最大增量占比 | 最大帧间隔 | 长任务 |
|---|---|---|---|---|---|---|---|---|
| rAF 正常，1440×900（`issue-9-longtask-metrics.json`） | 144.7ms | 7086.5ms（含 `sleep 6`） | 381 | 46.8 | 49.3ms | 0.5% | 33.3ms | 0 |
| rAF 不回调（模拟窗口被遮挡 / 标签页在后台） | 修复前：整轮 0 次落投影；修复后：1.5s 内 14–15 次（`issue-9-raf-suspended*.json`） | — | — | — | — | — | — | — |

- 结论：rAF 正常时合批没有攒到结束；**rAF 不回调时合批只有 rAF 一条路**，整轮一次都不落
  ——修复前那一版用例连交互总标题的 `data-state="running"` 都等不到，rAF 恢复（或轮结束）
  才一次性整段输出，正是用户看到的「卡死然后突然整段输出」。
- 改法（`shell/src/stores/app.ts`）：合批除 rAF 外再挂 100ms 墙钟上界（`FLUSH_MAX_DELAY_MS`），
  谁先到谁落；换会话/断流时两条调度一起取消。`src/` 零改动。
- 回归判据不看 `maxGap`：正文增长次数、增长窗口内的最大停滞、单次最大增量占比，
  外加「rAF 停摆期间仍按 ≤100ms 节奏增长」。`maxGap` 只用来兜主线程不被单次长任务冻住。
- 证据：`issue-9-longtask-metrics.json`、`issue-9-raf-suspended.json`、
  `issue-9-raf-suspended-after.json`、`issue-9-stream-1440.png` / `issue-9-stream-720.png`。

## 联网权限（移植自 `change/network-permission` @ `d492f07`）

后端三个提交原样 cherry-pick——`d94f1a65`（权限轴 + 停轮）、`502a2130`（壳侧设置与建会话入参）、`d492f07e`（词表计数）——不重写、不另造字段：`network_access` 缺键即开，关闭时只有声明 `requires_network` 的工具在派发前被拒（`NETWORK_DISABLED`），本轮以 `stop_reason=NETWORK_ERROR` 收口；`bash` 不做 OS 级断网（ADR 0070 已写明这条代价）。

壳侧只动 `SettingsPanel`：原分支的 checkbox 换成胶囊开关，默认开，关闭时提示「工具将无法联网」：

| 判据 | 实测（`v12-network-permission`） |
|---|---|
| 元素形状 | `button[role=switch]`、36×20、`border-radius: 999px`、`settings-network` 区块里 checkbox 数 **0** |
| 状态与滑块 | 开：`aria-checked=true` + 滑块右移 16px + 提示「工具可访问网络」；关：`aria-checked=false` + 滑块 0 + 提示「工具将无法联网」 |
| 持久化 | 关闭后 `shell:settings:1` 出现 `"network_access":false` |

截图：`network-permission-on-1440.png` / `network-permission-off-1440.png` / `network-permission-on-720.png` / `network-permission-off-720.png`。720 下设置浮窗挂在左栏子树里，先用顶栏 `sidebar-toggle` 把左栏叫回来再截图。

## 三处壳行为复核与修正（C15）

分支 `change/turn-viewport-and-rate`（从 `change/uat-fixes-0.1.5` @ `48c02ee7` 长出，不合 main）。逐项核实结论：

| # | 项 | 核实（`48c02ee7`） | 修正 |
|---|---|---|---|
| 1 | 新消息停在视口顶部、内容向下生长、流式不抢滚动 | **缺**：`following` 恒为 true，`lastSeq` 每帧把 `scrollTop = scrollHeight`，新消息被推到顶部之外，流式一直贴底 | `App.tsx` 发送后把最新用户消息钉到视口上缘，并用尾垫撑出下方空间；`stores/app.ts` 加 `anchorRequest`。流式期间不再跟随；用户上翻（wheel/touch 或偏离锚点 >8px）即停钉 |
| 2 | 总结折叠标题同一行的统计 / 箭头 / 最右本轮 tok/s | **部分**：箭头在；用时在标题文案里；统计只在展开态；**没有本轮速率** | 收起态补 `N 次工具调用`、`N 个文件`、`本轮 N tok/s`（箭头仍最右）；展开态保留五项指标 + 速率 |
| 3 | 底部是整段会话总平均 tok/s | **缺**：`latestRate` 取最近一个定稿步，不是会话总平均 | `metering.sessionRate` 按全部定稿步聚合，底部显示 `会话均值 N tok/s`，与标题行「本轮」分开 |

速率数据全部来自现有内核事件：`model/response.usage.output_tokens`（步的 token 数）与 `assistant/chunk` 的首末时间戳（步的生成秒数）；Σ output ÷ Σ 秒。**未改内核、未改协议、未造字段。**

判据（`e2e/v13-viewport-and-rate.spec.ts`，2 条）：

| 判据 | 实测 |
|---|---|
| 新消息锚点 | 新气泡顶部距画布顶部 0–16px，尾垫 >40px |
| 流式不跟随 | 20 次 × 250ms 采样，`scrollTop` 极差 ≤12px（跨思考 + `bash sleep 6` + 正文开头） |
| 上翻不被抢 | 手动上翻 200px 后 1.5s，`scrollTop` 偏差 ≤4px，出现「↓ 回到最新」 |
| 标题行一行 | 行高 32；速率在指标右、箭头在速率右且距行右端 ≤16px（1440 / 720 都成立） |
| 两个口径 | 夹具两轮 20 tok/2s 与 10 tok/10s → `本轮 10 tok/s`、`本轮 1 tok/s`、底部 `会话均值 3 tok/s` |

单测：`sessionRate` / `rateRanges`（含 running 与区间分桶）、`interactionSummaryMeta`（收起只留工具/文件）、`InteractionGroup`（收起态两指标 + 速率 + 箭头顺序、`…` 与缺省）、`UsageBar`（会话均值、两步聚合不是最近一步）、store（发送自增锚点请求）。

截图：`viewport-anchored-{1440,720}.png`（钉顶 + 长任务流式）、`rate-scope-{1440,720}.png`（总标题行三个值 + 底部会话均值）。

- **取舍**：C12 按参考图把收起态做成「只有用时 + 箭头」；本轮按 0.1.5 UAT 要求补回统计与速率，参考图只保留字阶/间距依据。`v10-align` 的 `metricsDisplay` 断言随之改为 `flex`，并钉指标文案。
- **已知缺口**：尾垫在短回合结束后会留一段空白，直到用户回底或再发消息；没有在 `turn/end` 时移除（移除会让短会话在收口瞬间跳到底）。
- **时序 flake（非本轮回归）**：全量首跑 `v6-layout` 的「整页不滚」在某一档量到 `canvasScrollHeight == canvasClientHeight`；单跑与随后全量复跑均通过，判为回放尚未落定时的取样时序问题，未改该用例。

## 未完成 / 待补

- **真实端点**：本 change 只改壳，未跑真实模型会话（宿主零改动）。
- **UAT**：场次手册骨架已立在 `docs/verification/interaction-summary-collapse-uat.md`（6 个场次，全部「待跑」），未由独立代理跑。
- **变异测试**：未跑。
- **Learning Gate**：未跑。
- **openspec validate**：本机未安装 `openspec` CLI，未跑 `openspec validate --all --strict`。
