# 主会话区：步骤回显、执行态与箭头

- 分支：`change/shell-ui-polish-2`（沿用）
- 范围：`shell/src/components/{TurnGroup,ToolRow,ReasoningRow,ProcessRow,SessionCanvas,icons}.tsx`、`shell/src/core/groups.ts`、`shell/src/shell.css`、`shell/tests/components/ToolRow.test.tsx`
- 不碰宿主协议、`desktop/`、设置逻辑

## 四项终版口径

1. **step 事件回显**：步骤标题 13/20、字重 400、`label-secondary`（hover 抬到 `label-primary`）；图标 16px 线性图标、24px 透明槽位（保留首行文字中心对齐）；行距实测 34px；竖线连到下一行。
2. **流光范围**：只有「最新一个仍在执行」的动作行（`step.is-live`）带流光；流光只落在相位词（`正在运行命令` / `正在思考`）上，后面的工具名与参数不跟着扫光；同一轮更早的运行行不亮。
3. **图标与配色**：系统主题图标（木棉）对应**执行相位**——运行中的轮次标题显示它，配色是主题副色（暗色主题 `rgb(200, 85, 61)` 橙黄）；文案用 mini 自己的「执行中」，不照搬 dsh。已完成的轮次标题按主导工具显示对应动作图标（终端 / 文件 / 铅笔 / 放大镜 / 齿轮），所有轮次标题都带图标，展开后不消失。任务已执行时间保留为标题旁的可见计时（`turn-elapsed`）。
4. **箭头**：运行中的轮次标题箭头与运行中步骤行的「详情 / 查看变更」箭头默认透明，hover 或键盘焦点才出现；已完成的行默认显示箭头。展开态由点击标题文字触发的既有行为不变。

## 计算值（`page.evaluate` 实测，1440×900，暗色主题）

| 项 | 值 |
|---|---|
| 轮次标题字号 / 行高 / 字重 | 13px / 20px / 500 |
| 轮次图标 | 16×16；执行相位 `rgb(200, 85, 61)`，历史轮 `rgb(207, 211, 214)` |
| 步骤标题字号 / 行高 / 字重 / 颜色 | 13px / 20px / 400 / `rgb(173, 178, 184)` |
| 步骤图标 | 24×24 槽位（透明底、无阴影），内嵌 16px svg |
| 步骤行间距 | 34px（连续 5 行的 top 差） |
| 运行中轮次 | 图标 `brain`、相位文案 `执行中`、计时 `1s`、`.turn-chev` opacity `0` |
| hover 轮次标题 | `.turn-chev` opacity `1` |
| 运行中步骤行 | `class="step is-live"`；`.status-shimmer` 文本恰为 `正在运行命令`；整行标题 `正在运行命令 · bash · sleep 20`；行内箭头 opacity `0` |

## 截图

| 文件 | 内容 |
|---|---|
| `20-steps-1440.png` / `20-steps-720.png` | 多步轮展开：图标、字号、间距、竖线、右侧箭头（1440 / 720） |
| `21-running-1440.png` | 执行中：木棉图标 + 橙黄副色 + 「执行中」+ 计时；标题箭头未 hover 时不出现 |
| `22-running-hover-1440.png` | 同一轮 hover：标题箭头出现 |
| `23-running-expanded-1440.png` / `23-running-expanded-720.png` | 展开：运行中步骤行只亮相位词，右侧箭头隐藏 |

## 门禁（实测）

```text
$ cd shell && npx tsc --noEmit            # 退出码 0
$ npx vitest run                          # 77 files / 570 tests passed
$ npx playwright test -c playwright.config.ts          # 50 passed (1.3m)
$ npx playwright test -c playwright.start.config.ts    # 14 passed (24.9s)
```

新增/更新的判据：

- `ToolRow.test.tsx`：运行中只有相位词带 `.status-shimmer`，工具名与参数不带；`live={false}` 的运行行不亮，图标也没有 `icon-sweep`。
- `v1-visual.spec.ts`（既有）：图标中心与首行文字中心对齐、图标颜色、展开体左边距仍全过（间距从 38px 收到 34px 后复测）。

## 差距与边界

1. dsh 截图是静态参考，步骤行精确行距按其视觉估到 34px；若要求逐像素，需要 dsh 的计算样式而不是截图。
2. 步骤行右侧的「详情 / 查看变更」是 mini 自己的快捷入口：运行中按第 4 条隐藏（保留布局宽度，避免跳动），不是删除。
3. 已完成轮次的图标取「主导工具分类」；同一轮混合多种工具时只显示占优的那个，不逐个并列。
4. 720 截图是在同一会话打开后改视口拍的（窄屏下侧栏收起，重新从列表进入需要额外开抽屉，不影响结论）。

## 追加：标题条、tab 与左上角产品名

### 改动

1. 去掉主会话区顶部面包屑（`mini-harness / 会话`），只留会话标题；桌面端顶栏高度归零，窄屏仍保留侧栏开关那一行。
2. 标题条按 dsh：标题 17/26、字重 600、颜色 `label-primary` 不动；工作区小字与标题同一行，底边对齐（`align-items: flex-end`），不再另起一行。窄屏（≤900）只留工作区，id / 模型 / 审批 / 沙箱让位。
3. tab 保留三个（对话 / 事件 / 轨迹）：位置、间距、字号、行高、高度按 dsh（贴在标题条下方、左对齐、gap 18、13/20、行高 38、行底部发丝线）；颜色、选中胶囊、hover 仍是 mini 原有样式（胶囊 28 高、`ghost-active-fill`、`label-primary`、hover `interactive-hover`）。
4. 左上角产品名 `mini-harness` 去掉渐变幻彩与流动动画，改为静态 `label-primary`；字重、字号不动。别处流光（执行相位、动作行、状态点）不变。

### 计算值（`getComputedStyle` 实测，1440×900，暗色主题）

| 项 | 值 |
|---|---|
| 会话标题 | 17px / 26px / 600 / `rgb(249, 250, 251)`，top 12，与内容左缘对齐 |
| 工作区小字 | 10px / 16px / 400 / `rgb(173, 178, 184)`，与标题同一行，底边对齐（文字盒 bottom 35，标题 38） |
| tab 行 | 高 38，gap 18，与标题同左缘（left 453） |
| tab 文字 | 13px / 20px / 600；未选中 `rgb(207, 211, 214)`，选中 `rgb(249, 250, 251)` |
| 选中胶囊 | 28 高，`ghost-active-fill` + `inset 0.5px --border-l2`，圆角 8 |
| 产品名 | 静态 `rgb(249, 250, 251)`，无 `background-clip: text`、无动画 |

### 截图

| 文件 | 内容 |
|---|---|
| `30-header-1440.png` / `30-header-720.png` | 标题 + 工作区小字 + 三个 tab 胶囊（1440 / 720） |
| `31-running-header-1440.png` | 同一布局下的轮次标题与动作行（本机沙箱里 `bash` 立即失败，拿不到稳定的「执行中」窗口；相位形态见 21/22/23） |

### 门禁（本轮复测）

```text
$ npm run build                      # 退出码 0
$ npx tsc --noEmit                   # 退出码 0
$ npx vitest run                     # 77 files / 571 tests passed
$ npx playwright test -c playwright.config.ts          # 50 passed
$ npx playwright test -c playwright.start.config.ts    # 14 passed
```

单测同步：`TurnGroup.test.tsx` 的运行中标题断言改为「执行中」，等待类相位写「等待你的审批 / 等待你的回答」，并断言运行中不再出现右侧重复相位；`SessionCanvas.test.tsx` 两处标题断言同步；`v2-groups.spec.ts` 改为断言相位标题静止主题副色、扫光只落在动作行。

### 差距

1. dsh 参考图里 tab 选中色是蓝色强调；mini 没有第二强调色，这里沿用主题副色/胶囊，属于「形态对齐、配色走 mini 签名」的取舍。
2. 运行中的截图窗口在当前沙箱拿不到（命令立即返回失败），31 只能展示同布局下的完成态；相位标题的实测值取自 `v2-groups` 用例的通过日志（13/20/600、`rgb(200, 85, 61)`、无 `status-shimmer`）。

