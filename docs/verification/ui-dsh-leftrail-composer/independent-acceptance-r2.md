# 独立复验（第二轮）：I-1 / I-2 / I-4 与回归

- 被验分支：`change/ui-dsh-leftrail-composer`，head **`f82b35e`**（父 `1095b3ff`；代码/文档改动 5 文件 / +471 −4）。
- 上一轮结论（`1095b3ff`）在本目录同级 `independent-acceptance.md`（在 `review/ui-dsh-leftrail-composer@cd5ff4e`），本轮只复验其 I-1 / I-2 / I-4 与回归。
- 验收人：测试工程师（独立会话，未参与实现）；**未修改任何产品代码**，本目录只放测量脚本、原始值与截图。
- 日期：2026-12-20。环境：Linux、Chromium（Playwright `chromium_headless_shell-1255`）、1440×900 / 720×900 / 460×900、`prefers-reduced-motion: reduce`、暗色为判据主场景。
- 方法：**同一份测量脚本**分别在父提交 `1095b3ff`（git worktree，独立 `npm ci`）与 head `f82b35e` 各跑一遍，取值不引用开发方 `alignment.md`/`after/`。

## 0. 结论：**PASS**

| 判据 | 结论 | 关键实测 |
|---|---|---|
| I-1 分组头 hover 整体变亮 | **PASS** | hover 时标题 / 文件夹图标 / 折叠箭头三者 computed `color` 均为 `rgb(249, 250, 251)`；`svg` 的 `stroke` 解析同值；底色 `rgba(0, 0, 0, 0)`；hover 与点击后 `text-decoration-line: none` |
| I-2 标题与首个页签文字左缘对齐（269 / 269 ±1） | **PASS** | 改前 `261 / 269`（Δ8），改后 **`269 / 269`（Δ0）** |
| I-4 chip 文字距右 20、箭头距右 4、各窄 4px | **PASS** | 三 chip 箭头距右 `8 → 4`、文字距右 `24 → 20`、总宽各 **−4.00**（`83.81→79.81`、`180.56→176.56`、`83.06→79.06`） |
| 回归（页签 / composer / 会话行等上轮 PASS 项） | **PASS** | 全量逐字段比对：64 处差异全部可归因于上述三项及其连带位移（见 §5），无其它退化 |
| 设计文档已纳入分支、§2.4 / §2.5 与官方包一致 | **PASS** | 文档随本提交落盘；`32 / r12 / 14–20` 与 `38 / r12` 均有官方包原文佐证（见 §6） |

**I-3（浅色 label token）仍开放**，按任务约定不入本轮判据；浅色实测见 §7.1。

另记两条非阻塞观察：O-1「hover 提亮的触发范围只在 `.group-toggle`，不含组头右侧 +/菜单 区域」，O-2「设计文档 §2.4/§2.5 的『mini 现值』列已过期」，见 §7.2 / §7.3。

## 1. 门禁实测（我这边重跑）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit`（`shell/`） | 退出码 **0** |
| 单测 | `UV_FROZEN=1 npx vitest run` | **744 passed / 91 files**，退出码 0（43.9s） |
| 定向 e2e | `UV_FROZEN=1 npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts` | **10 passed**，退出码 0（34.0s，worker=1） |
| 判据有效性 | 把 head 的两份 spec 拷到父提交 worktree 上跑 `-g "标题栏|视图菜单"` | **2 failed**：v6 `Received: 8`（>1）、v14 `head.icon` `rgb(82,82,91)` ≠ `head.name` `rgb(24,24,27)` → 新判据在修复前确为红，在本 head 为绿 |

说明：vitest 用 `UV_FROZEN=1` 走 `uv.lock`（上一轮记录过 `tests/core/kernel-diff.test.ts` 在本沙箱 `uv` 重新解析时会红的环境偏差），本轮沿用同一口径。e2e 只跑任务指定的三份 spec，未跑全量。

## 2. I-1 分组头 hover：整体变亮

判据（任务）：hover 时文字、文件夹图标、折叠箭头作为整体一起变亮（目标 `rgb(249, 250, 251)`），底色透明，hover 与点击均无下划线。

实测对象：fixture 造出的命名工作区分组（`workspace-select-w-alpha`，组内有 1 条会话，`.group-chev` 计数 = 1 → 箭头真实存在于 DOM）。

| 状态 | `.group-name` | `.group-icon` | `.group-chev` | `.group-icon svg` / `.group-chev svg`（`color` 解析） | `.group-head` 底 | `.group-toggle` 底 | `text-decoration-line` |
|---|---|---|---|---|---|---|---|
| 静置（改前） | `rgb(207,211,214)` | `rgb(173,178,184)` | `rgb(173,178,184)` | 同左 | `rgba(0,0,0,0)` | `rgba(0,0,0,0)` | `none` |
| **hover（改前）** | `rgb(249,250,251)` | `rgb(173,178,184)` ✗ | `rgb(173,178,184)` ✗ | 同左 ✗ | `rgba(0,0,0,0)` | `rgba(0,0,0,0)` | `none` |
| 静置（改后） | `rgb(207,211,214)` | `rgb(173,178,184)` | `rgb(173,178,184)` | 同左 | `rgba(0,0,0,0)` | `rgba(0,0,0,0)` | `none` |
| **hover（改后）** | `rgb(249,250,251)` | **`rgb(249,250,251)`** | **`rgb(249,250,251)`** | **同左** | `rgba(0,0,0,0)` | `rgba(0,0,0,0)` | `none` |
| **点击后（改后，鼠标仍在组头）** | `rgb(249,250,251)` | `rgb(249,250,251)` | `rgb(249,250,251)` | 同左 | `rgba(0,0,0,0)` | `rgba(0,0,0,0)` | `none` |

- 三者同值即「作为整体一起变亮」成立；图标用 `stroke="currentColor"`（[icons.tsx](file:///workspace/mini-harness-mnpfgttz/shell/src/components/icons.tsx#L209-L223)），因此 span 的 `color` 就是渲染色的真值。
- 计数徽标在 hover 时保持 `rgb(207,211,214)` + `.08` 胶囊底（DSH `badge` 用 `label-secondary`），不在本条判据内。
- 代码位置：[shell.css](file:///workspace/mini-harness-mnpfgttz/shell/src/shell.css#L343-L352)（`hover` 派生规则，注释已写明与 DSH「只让箭头出现」的口径差异）；原型同步：[app.css](file:///workspace/mini-harness-mnpfgttz/docs/prototype/app.css#L73)。
- 截图：[idle](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-group-head-idle.png) / [hover](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-group-head-hover.png) / [点击后](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-group-head-clicked.png)。

## 3. I-2 标题与首个页签的文字左缘

判据（任务）：文字左缘 269 / 269，±1。文字左缘用 `Range.selectNodeContents` 量字符，不量盒子（盒子含内距，会掩盖差）。

| 项 | 改前 `1095b3ff` | 改后 `f82b35e` | 判据 |
|---|---|---|---|
| 标题文字左缘（`canvas-current`） | **261** | **269** | 269 ±1 |
| 首个页签文字左缘（`view-conversation`） | 269 | 269 | 269 ±1 |
| 两者差 | **8** | **0** | ≤1 |
| 标题内距 / 盒 | `padding 0`，盒 `x 261 / w 28 / h 20` | `padding 4px 8px`，盒 `x 261 / w 44 / h 28` | 与 DSH `.crumb{padding:4px 8px}` 同 |
| 首个页签盒 / 内距 | `x 259 / w 46 / h 35`，`padding 10 10 9` | 同左（未动） | 与 DSH `.tab{margin:-10px -10px 0;padding:10px 10px 9px}` 同 |
| 页签行 | `x 261 / padding-left 8 / margin-top 10 / h 25` | 同左（未动） | 与 DSH `.tabs{padding-left:8px}` 同 |

- 浅色主题同样为 `269 / 269`（`computed-light.json`），与主题无关。
- 代码位置：[shell.css](file:///workspace/mini-harness-mnpfgttz/shell/src/shell.css#L783-L795)；判据改成量文字：[v6-layout.spec.ts](file:///workspace/mini-harness-mnpfgttz/shell/e2e/v6-layout.spec.ts#L158-L166)。
- 截图：[标题条](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-topbar-1440-dark.png)、[标题裁图](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-title-crop.png)、[页签裁图](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-tabs-crop.png)。

## 4. I-4 composer chip 的右侧留白与宽度

判据（任务）：文字距右 20、箭头距右 4，三个 chip 各比修复前窄 4px。度量方式：`chip.right − chev.right` 与 `chip.right − .chip-label.right`。

| chip | 总宽 改前 → 改后 | 箭头距右 改前 → 改后 | 文字距右 改前 → 改后 | `padding-right` 改前 → 改后 |
|---|---|---|---|---|
| 工作区 | `83.81 → 79.81`（**−4.00**） | `8 → 4` | `24 → 20` | `8px → 4px` |
| 权限 | `180.56 → 176.56`（**−4.00**） | `8 → 4` | `24 → 20` | `8px → 4px` |
| 模型 | `83.06 → 79.06`（**−4.00**） | `8 → 4` | `24 → 20` | `8px → 4px` |

- 未受影响：`height 28`、`border-radius 8`、`13/20 500`、`color rgb(207,211,214)`、`gap 4`、左侧图标到文字 4、文字到箭头 4。与 DSH `.select{padding:0 20px 0 8px}` + chevron `right 4px`（`@deepseek-ai/dsh-client-ui-conversation@0.3.0-rc.2` 的 `skeleton/InputBar.module.css`）一致。
- 浅色同一组值（`79.81 / 176.56 / 79.06`）；460 宽下 chip 收成图标态（`44` 宽），箭头距右仍为 4。
- 代码位置：[shell.css](file:///workspace/mini-harness-mnpfgttz/shell/src/shell.css#L2075-L2085)；原型同步：[app.css](file:///workspace/mini-harness-mnpfgttz/docs/prototype/app.css#L329)。
- 截图：[composer 裁图](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-composer-chips-crop.png)、[composer 全宽](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-composer-1440-dark.png)。

## 5. 回归复核（上轮 PASS 项）

把改前 / 改后两份 `computed-dark.json` 逐字段递归比对，**64 处差异全部可归因**：I-1 的图标/箭头颜色 8 处、I-2 的标题内距与其盒/文字位移 17 处（含 1 处 `margin-left` 的 flex 自动外边距计算值）、I-4 的三 chip 26 处与所在右组 3 处、以及 3 处元信息文本里的工作区绝对路径长度差（`/tmp/mh-before/...` vs `/workspace/...`，fixture 差异，非布局）。其余键 0 变化。

| 区域 | 项 | 改后实测 | 上轮判据 | 结论 |
|---|---|---|---|---|
| 左栏 | 容器 | `padding 6 8`、`gap 0` | 同 | 未退化 |
| | 品牌行 | `224×24`、`gap 5`、`padding 0 6` | 同 | 未退化 |
| | 新会话 | `216×38`、`r12`、`8 12`、`14/22 500`、底 `rgb(67,69,74)`、`0.5px` inset；hover `rgb(53,54,56)` | 同 | 未退化 |
| | 区块头 / 标题 / 图标钮 | `224×28`（min 24）、`0 6`、`gap 6`；`12/18 500` secondary；`28×28 r8` | 同 | 未退化 |
| | 分组头 / 标题 / 计数 | `224×24`、`0 6`、`r8`、`gap 6`；`12/18 500` secondary；`16.13×16`、`r999`、`11/16 500`、`.08` 底 | 同 | 未退化 |
| | 会话行 | `208×32`、`r12`、`14/20`、`rgb(249,250,251)`、`0 8 0 9`、`gap 0`；时间 `10/16` tertiary | 同 | 未退化 |
| | 底部用户行 | `224×50`、`r12`、`6 9`；名 `14/20 500`、说明 `12/18` | 同 | 未退化 |
| Composer | 卡 | `774×123`、`r28`、`padding-top 8`、`gap 12`、`rgb(44,44,46)` | 同 | 未退化 |
| | 输入区 | `14/24`、`4 8 0 14`、min 36 | 同 | 未退化 |
| | `+` / 发送 | `32×32`、`r999`、`rgb(53,54,56)` / `32×32`、`rgb(122,170,255)`、白图标 | 同 | 未退化 |
| | 统计行 | `22` 高、`12/20` tertiary、`1 8` | 同 | 未退化 |
| 顶部 | header | `1199×76`、`10 28 0 20`、底 `rgba(255,255,255,.16)` | 同 | 未退化 |
| | 标题行 / 元信息 / 徽标 | `30` 高、`gap 10`；`12/18` tertiary、`gap 4`；`49×24`、`r999`、`12/18 500`、`rgb(44,44,46)` | 同 | 未退化 |
| | 页签行 / 页签 | `25` 高、`gap 32`、`padding-left 8`、`margin-top 10`；`46×35`、`10 10 9`、`13/16 500` tertiary | 同 | 未退化 |
| | 选中页签 | 文字 `rgb(122,170,255)`；`::after h2 / bg 同色 / r2 / left·right 10 / bottom −1` | 同 | 未退化 |
| | 右栏开关 | `28×28`、`r8`、secondary、`x 1400`（右缘距窗 12） | 同 | 未退化 |
| 交互 | 页签 hover / 点击 | hover 无底色、色不变、`::after` 透明；点击后仅选中项有蓝条；`text-decoration-line: none` | 同 | 未退化 |
| | 会话行 hover | 底 `rgba(255,255,255,.08)`、标题不变色、无下划线 | 同 | 未退化 |
| | 新会话 / chip / `+` hover | `67,69,74→53,54,56`；chip 底 `.08`、文字保持 secondary；`+` 静置与 hover 同值（DSH 暗色亦同） | 同 | 未退化 |

连带位移（属预期，不算退化）：标题盒因 `padding 4px 8px` 加宽 16px（文字左缘到位、盒左缘仍 261），元信息起点随之 `299 → 315`；三个 chip 各窄 4px 后，右组整体右移 8px、总宽 `319.63 → 311.63`。

窄断点（720 / 460）：`documentElement.scrollWidth` = 视口宽（无横向溢出），composer 卡底边 `870 ≤ 900`，发送键在卡内，460 下 chip 收成 `44` 宽图标态、箭头距右仍 4。截图：[720](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-conv-720-dark.png)、[460](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-conv-460-dark.png)。

## 6. 设计文档核对

- **已纳入本分支**：`docs/design/dsh-alignment-mini-signature.md`（425 行）随 `f82b35e` 落盘，`git show --stat` 可见；上一轮的 S-1「文档不在被验分支」已关闭。
- **§2.4 会话行**（[L219-L229](file:///workspace/mini-harness-mnpfgttz/docs/design/dsh-alignment-mini-signature.md#L219-L229)）：写 `32px、radius 12、14/20、label-primary、0 8（起始 9）`。官方包核对（`npm pack @deepseek-ai/dsh-client-ui-workspace@0.3.0-rc.2` → `src/client/rows/Rows.module.css`）：`.sessionRow{height:32px;gap:0;border-radius:var(--dsw-radius-md);padding:0 8px;padding-inline-start:calc(12px - 3px)}`、`.title{font-size:14px;line-height:20px}`；`--dsw-radius-md: 12px`（`@deepseek-ai/dsh-client-ui-theme@0.3.0-rc.2` → `src/styles/base.css`）。→ **一致**。
- **§2.5 新会话**（[L239-L245](file:///workspace/mini-harness-mnpfgttz/docs/design/dsh-alignment-mini-signature.md#L239-L245)）：写 `38px、radius 12、8 12、14/22 500、button-elevated-fill + 0.5px l3`。官方包核对（`@deepseek-ai/dsh-client-ui-sidebar@0.3.0-rc.2` → `src/client/SidebarRoot.module.css`）：`.newSession{height:38px;padding:8px 12px;border:0.5px solid var(--dsw-alias-border-l3);border-radius:var(--dsw-radius-md);background:var(--dsw-alias-button-elevated-fill);font-size:14px;font-weight:500;line-height:22px}`。→ **一致**。
- 文档 L243-L245 的区分说明（`28px / radius 8` 属 `ui-session-panel` 的通用 panel 行，不是左栏会话行）与官方包结构相符，上一轮 S-1 的第 2 条冲突已解除。

## 7. 仍开放 / 观察（不阻塞本轮）

### 7.1 I-3 浅色 label token：**仍开放**

浅色实测（`computed-light.json`，仅记录不判定）：组头标题 `rgb(63,63,70)`、组头图标/箭头 `rgb(82,82,91)`；DSH 浅色 `label-secondary #61666b`(97,102,107)、`label-tertiary #81858c`(129,133,140)。与上一轮同为 `#18181b/#3f3f46/#52525b` 一档，根因仍在 `shell/src/index.css` 的浅色 `--label-*`，本 head 未触碰。建议单独立 change 收口。

### 7.2 O-1 hover 提亮的触发范围（口径待确认）

把鼠标停在组头**右侧 +/菜单 区域**（`x≈210`）时，标题/图标/箭头保持静置色（`207,211,214` / `173,178,184`），因为派生规则挂在 `.group-toggle:hover` 上，而按钮只覆盖左半行。若「hover 分组头」的原意是**整行任意位置都提亮**，应改为 `.group-head:hover .group-toggle`；若只要求「指向文字区时整体提亮」，现实现即达标。两种读法请人裁决，本轮按后者判 PASS。

### 7.3 O-2 设计文档「mini 现值」列已过期

§2.4 的 mini 现值仍写 `28px、radius 0、13/19.5、fg-secondary`，§2.5 仍写「图标按钮 + 文字按钮」；本 head 实现已是 `32/r12/14-20` 与 `38/r12`。DSH 列与「对齐要求」列无误，仅「mini 现值」列未随实现回填，建议下次同步时一并更新（文档债，不影响本轮判据）。

### 7.4 本轮未覆盖

- 全量 Playwright（92+ 条）未跑：上一轮记录过 `sessions.spec.ts` 的 429 限流串扰，本轮按任务只跑三份定向 spec。
- 720 / 460 只复核 composer 与 chip 几何，未复量 I-2 文字左缘。
- 真实端点与 UAT 场次不在本轮范围（属 18:00 流程的另一半）。

## 8. 复现

```bash
# 依赖
cd shell && npm ci
# 门禁
npx tsc --noEmit
UV_FROZEN=1 npx vitest run
UV_FROZEN=1 npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts

# 改后测量（脚本见 measure-script.ts.txt，放回 shell/e2e/ 后跑）
UV_FROZEN=1 ACCEPT_OUT=$PWD/../docs/verification/ui-dsh-leftrail-composer/independent-r2/after \
  npx playwright test e2e/zz-independent-accept-r2.spec.ts

# 改前对照：父提交独立 worktree
git worktree add /tmp/mh-before 1095b3ff && cd /tmp/mh-before/shell && npm ci
cp <head>/shell/e2e/zz-independent-accept-r2.spec.ts e2e/
UV_FROZEN=1 ACCEPT_OUT=<repo>/docs/verification/ui-dsh-leftrail-composer/independent-r2/before \
  npx playwright test e2e/zz-independent-accept-r2.spec.ts

# 判据有效性：把 head 的 v6 / v14 spec 拷到父提交上跑
UV_FROZEN=1 npx playwright test e2e/v6-layout.spec.ts e2e/v14-shell-polish.spec.ts -g "标题栏|视图菜单"
```

## 9. 证据清单

- `before/`：父提交 `1095b3ff` 的 `computed-dark.json` / `computed-light.json` / `narrow.json` + 截图（同一脚本）。
- `after/`：head `f82b35e` 的同名文件（21 个）。
- `measure-script.ts.txt`：本轮测量脚本原文（不属产品代码，已从 `shell/e2e/` 移出）。
- `gate-after.txt`、`gate-red-on-parent.txt`：门禁与「判据在父提交上为红」的原始输出摘录。
- 关键截图：[组头 hover](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-group-head-hover.png)、[组头静置](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-group-head-idle.png)、[标题条](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-topbar-1440-dark.png)、[composer chip](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-composer-chips-crop.png)、[1440 全页](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-conv-1440-dark.png)、[左栏](computer:///workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/after/r2-sidebar-1440-dark.png)。
- 改前同位置截图在本目录 `before/`（文件名一致，可直接并排对比）。

## 10. 工作区与推送状态

- 本轮证据留在工作区，路径：`/workspace/mini-harness-mnpfgttz/docs/verification/ui-dsh-leftrail-composer/independent-r2/`（未提交、未推送）。
- 沙箱**无 GitHub 写入凭据**（`gh` 未登录、`git push --dry-run` 报 `could not read Username`），无法把结论留到 PR；请由有推送通道的会话把本目录（或整份报告）带到 `change/ui-dsh-leftrail-composer` / PR 评论。
- 仓库停在本地分支 `verify/ui-dsh-leftrail-composer-f82b35e`（= `f82b35e`），`git status` 仅本目录未跟踪；临时 worktree 已移除，未改任何产品代码。
