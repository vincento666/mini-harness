# interaction-summary-collapse 证据

基线 `integration/nightly-2026-12-17` @ `25a5470`；分支 `change/interaction-summary-collapse`。`src/` 零改动，不动 0.1.1 发布线。

## 门禁实测

| 门禁 | 命令 | 结果 |
|---|---|---|
| 壳类型 | `cd shell && npx tsc --noEmit` | 0 |
| 壳单测 | `cd shell && UV_FROZEN=1 npx vitest run` | **82 文件 / 629 passed** |
| 壳构建 | `cd shell && UV_FROZEN=1 npm run build` | 通过（`dist/` 363.87 kB js） |
| 主 E2E | `cd shell && UV_FROZEN=1 npx playwright test` | **56 passed**（`v5-interaction` 2 条 + `v6-layout` 3 条 + `v7-sidebar` 1 条） |
| 启动 E2E | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.start.config.ts` | **14 passed** |
| 桌面壳单测 | `cd desktop && npm test` | **48 passed / 1 skipped**（新增 `homeDataDir` 一条） |
| Python 格式 / 风格 / 类型 | `UV_FROZEN=1 uv run ruff format --diff src tests` / `ruff check src tests` / `mypy --strict src` | `165 files already formatted` / `All checks passed!` / `Success: no issues found in 61 source files` |

> `UV_FROZEN=1` 是本机必需：不带它时 `uv` 会重新解析依赖，`aiohttp>=3.14.5` 在解析器眼里已被 yank，`tests/core/kernel-diff.test.ts` 会因拉起的子进程失败而红（与本次改动无关）。

## 截图（1440 / 720）

| 文件 | 状态 |
|---|---|
| `01-running-1440.png` / `01-running-720.png` | 进行中：总标题「交互进行中」+ 指标，轮标题「执行中」，step 折叠只留一行「正在运行命令 · bash · sleep 3」 |
| `02-done-collapsed-1440.png` / `02-done-collapsed-720.png` | 结束后总标题收起：只有「本次交互」+ 六项指标，最终总结正文在外 |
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
| 总标题指标计算 | `deriveInteractions 指标`、`interactionMeta` 六项钉值、`InteractionGroup 指标与状态` |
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

## 未完成 / 待补

- **真实端点**：本 change 只改壳，未跑真实模型会话（宿主零改动）。
- **UAT**：场次手册骨架已立在 `docs/verification/interaction-summary-collapse-uat.md`（6 个场次，全部「待跑」），未由独立代理跑。
- **变异测试**：未跑。
- **Learning Gate**：未跑。
- **openspec validate**：本机未安装 `openspec` CLI，未跑 `openspec validate --all --strict`。
