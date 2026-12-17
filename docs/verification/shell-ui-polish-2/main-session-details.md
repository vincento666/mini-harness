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
