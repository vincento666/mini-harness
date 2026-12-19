# 独立复验（第三轮）：I-3 / O-1 / O-2 与回归

- 被验分支：`change/ui-dsh-residual-alignment`，head **`2f5398d`**（父 `f82b35e`；改动 6 文件 / +91 −25）。
- 验收人：测试工程师（独立会话，未参与实现）；**未修改任何产品代码**，本目录只放测量脚本、原始值、门禁输出与截图。
- 日期：2026-12-20。环境：Linux、Chromium（Playwright `chromium_headless_shell-1255`）、1440×900（窄断点另测 720 / 600）、`prefers-reduced-motion: reduce`、暗色为主题主场景。
- 方法：**同一份测量脚本**分别在父提交 `f82b35e` 与 head `2f5398d` 的独立 git worktree 各跑一遍（各自 `npm ci`），取值不引用开发方自述；I-3 的官方取值直接从 npm 拉取 `@deepseek-ai/dsh-client-ui-theme@0.3.0-rc.2` 的 `src/styles/design-platform.css` 逐条比对，ΔE00 用 CIEDE2000 独立实现计算。

## 0. 最终判决：**PASS**（`f116fac` 文档修正后；`2f5398d` 初次复验为 ISSUES，见 §12）

| 验收项 | 结论 | 关键实测 |
|---|---|---|
| I-3 浅色 label token ΔE00 | **PASS** | 浅色 secondary / tertiary / caption / primary 在组头标题·图标·页签·时间·caption·标题条的 computed 色与官方包逐字节相同，**ΔE00 = 0.0000（16/16 个消费点）**；修复前同组为 2.30–21.77 |
| 暗色 16 项零回归 | **PASS** | 16 项 computed `color`/底色/字号逐项与父提交相同；全量 334 个节点的 `color`/`background-color`/`text-decoration-line` **扫描 0 差异** |
| O-1 组头整行 hover | **PASS** | 指针停在右侧「+」、菜单「⋯」或组头右侧空白（均不在 `.group-toggle` 上，`toggleHovered=false`）时，标题 / 文件夹图标 / 折叠箭头三者一起变为 `rgb(249,250,251)`；组头底色 `rgba(0,0,0,0)`、`text-decoration-line: none`；「+」/菜单按钮自身 hover 前后与父提交一致 |
| O-2 设计文档 §2.4/§2.5「mini 现值」 | **PASS**（`f116fac` 修正后） | `2f5398d` 时两节 14 行有 2 行不符；`f116fac` 按实测改为 `12/16` 与「720→fixed 240 无遮罩；600→夹到 200 + `rgba(0,0,0,0.4)` 遮罩」，与 §5 实测逐项一致（复核见 §12） |
| 回归（I-1 / I-2 / I-4、页签、composer、会话行） | **PASS** | 逐字段比对：I-1 三者同色、I-2 `269 / 269`、I-4 三 chip `79.81 / 176.56 / 79.06`（箭头距右 4、文字距右 20），其余差异仅 fixture 路径长度与 TTFT 抖动 |
| 门禁（tsc / vitest / 定向 e2e） | **PASS** | `tsc --noEmit` 0；vitest **746 passed / 91 files**（较父提交 +2）；`composer + v14 + v6` e2e **10 passed** |
| 判据有效性（放回 `f82b35e`） | **PASS** | 新 token 判据在父提交 **红**（`expected '24 24 27' to be '15 17 21'`）；新 v14 hover 判据在父提交 **红**（`Expected "rgb(24,24,27)" / Received "rgb(63,63,70)"`） |

> `2f5398d` 的两条 ISSUES 均为**文档文字**与实现不符，不影响运行期行为；已由 `f116fac` 按本轮实测修正并通过复核（§12）。

## 1. 门禁实测（我这边重跑，原始输出见 `gate-after.txt`）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit`（`shell/`） | 退出码 **0** |
| 单测 | `UV_FROZEN=1 npx vitest run` | **746 passed / 91 files**，退出码 0（38.5s） |
| 定向 e2e | `UV_FROZEN=1 npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts` | **10 passed**，退出码 0（31.1s，worker=1） |

说明：vitest 用 `UV_FROZEN=1` 走 `uv.lock`（沿用上一轮记录的环境口径）；e2e 只跑任务指定的三份 spec，未跑全量。

## 2. I-3 浅色四档 label：ΔE00 = 0

官方取值（自己从 npm 取证，未引用开发方注释）：`@deepseek-ai/dsh-client-ui-theme@0.3.0-rc.2` → `src/styles/design-platform.css`，浅色 `body` 块
`label-primary=bluish-1000`、`label-secondary=bluish-700`、`label-tertiary=bluish-600`、`label-caption=bluish-400`；
暗色 `body[data-ds-dark-theme]` 块为 `bluish-50/300/400/600`。

| 判据面 | 角色 | head 实测 computed | 官方包目标 | ΔE00（head） | ΔE00（父 `f82b35e`） |
|---|---|---|---|---|---|
| 组头标题 | secondary | `rgb(97,102,107)` | `(97,102,107)` | **0.0000** | 13.6580 |
| 组头文件夹图标 | tertiary | `rgb(129,133,140)` | `(129,133,140)` | **0.0000** | 19.4887 |
| 组头折叠箭头 | tertiary | `rgb(129,133,140)` | `(129,133,140)` | **0.0000** | 19.4887 |
| 页签文字（未选中） | tertiary | `rgb(129,133,140)` | `(129,133,140)` | **0.0000** | 19.4887 |
| 会话行时间 | tertiary | `rgb(129,133,140)` | `(129,133,140)` | **0.0000** | 19.4887 |
| caption（底部账户说明） | caption | `rgb(173,178,184)` | `(173,178,184)` | **0.0000** | 21.7665 |
| 标题条（`canvas-current`） | primary | `rgb(15,17,21)` | `(15,17,21)` | **0.0000** | 2.2989 |

补充：`section.iconBtn`（`.sidebar-head-btn`）实际消费的是 `label-secondary`（不是 tertiary），实测 `rgb(97,102,107)`，ΔE00 0.0000；会话行标题、品牌 wordmark、profile 名等 primary 面同样为 0。

- 浅色 token 层实测（`documentElement` computed）：`--label-primary: 15 17 21`、`--label-secondary: 97 102 107`、`--label-tertiary: 129 133 140`、`--label-caption: 173 178 184`，与官方包一字不差。
- 浅色全量扫描：347 个节点里所有配色变化都能归到上面四档的「旧值 → 新值」四组映射（外加 2 处 `0.45` 透明度派生与 3 处派生底色），**没有第五种颜色漂移**。
- 代码位置（head）：`shell/src/index.css` 浅色块 `--label-*` 四行；组件不各自打补丁。

## 3. 暗色 16 项 computed：零回归

同一脚本在 head / 父提交各采一次，16 项全部逐字段相同（下为 head 值，父提交同值）：

| # | 项 | 暗色 computed |
|---|---|---|
| 1 | 组头标题 | `rgb(207,211,214)` |
| 2 | 组头图标 | `rgb(173,178,184)` |
| 3 | 组头箭头 | `rgb(173,178,184)` |
| 4 | 组头计数徽标 | `rgb(207,211,214)` |
| 5 | 会话行标题 | `rgb(249,250,251)` |
| 6 | 会话行时间 | `rgb(173,178,184)` |
| 7 | 区块头标题 | `rgb(207,211,214)` |
| 8 | 区块头图标钮 | `rgb(207,211,214)` |
| 9 | 品牌 wordmark | `rgb(249,250,251)` |
| 10 | 底部账户名 | `rgb(249,250,251)` |
| 11 | 底部账户说明 | `rgb(129,133,140)` |
| 12 | 标题条 | `rgb(249,250,251)` |
| 13 | 会话头元信息 | `rgb(173,178,184)` |
| 14 | 会话头状态徽标 | `rgb(207,211,214)` |
| 15 | 未选中页签 | `rgb(173,178,184)` |
| 16 | 统计行 | `rgb(173,178,184)` |

- 16/16 `color`、`background-color`、字号/行高/字重全部相同；唯一矩形差异是会话头元信息宽度 `495.39 → 483.39`，因两边 fixture 工作区绝对路径长度不同（`/tmp/mh-parent/…` vs `/tmp/mh-head/…`），非布局回归。
- 暗色 token 层 7 个值（四档 label + `bg-sidebar` + `layer-2` + `surface-raised`）两边完全相同。
- 全量扫描：两边各 334 个节点，`color` / `background-color` / `text-decoration-line` **0 处差异**。

## 4. O-1 组头整行 hover

判据（任务）：鼠标停在组头右侧「+」/菜单区域时，文字、图标、折叠箭头一起变亮，底色透明、无下划线；按钮自身 hover 不变。

| 状态 | 标题 / 图标 / 箭头 | `toggle :hover` | 组头底 | 下划线 | 「+」自身底 / 色 | 菜单自身底 / 色 |
|---|---|---|---|---|---|---|
| 静置（head） | `207,211,214` / `173,178,184` / `173,178,184` | false | `rgba(0,0,0,0)` | none | `rgba(0,0,0,0)` / `173,178,184` | 同左 |
| **hover「+」区（head）** | **`249,250,251` / `249,250,251` / `249,250,251`** | **false** | `rgba(0,0,0,0)` | none | `rgb(35,35,36)` / `249,250,251` | 不变 |
| **hover 菜单「⋯」（head）** | **`249,250,251` / `249,250,251` / `249,250,251`** | **false** | `rgba(0,0,0,0)` | none | 不变 | `rgb(35,35,36)` / `249,250,251` |
| **hover 组头右侧空白（head）** | **`249,250,251` / `249,250,251` / `249,250,251`** | **false** | `rgba(0,0,0,0)` | none | 不变 | 不变 |
| hover 按钮本身（head） | `249,250,251` ×3 | true | `rgba(0,0,0,0)` | none | 不变 | 不变 |

- 父提提交对照：hover「+」区 / 菜单 / 右侧空白时三者仍是静置色（`207,211,214` / `173,178,184`），即判据在修复前为红；hover 按钮本身则已是三者提亮（上一轮 I-1 已 PASS）。
- 「按钮自身 hover 不变」成立：`+` 在 hover 时底 `rgb(35,35,36)`、色 `rgb(249,250,251)`，父提交同值；菜单按钮同理。
- 图标 `svg` 用 `stroke="currentColor"`，span 的 `color` 即渲染色真值。
- 代码位置（head）：`shell/src/shell.css` 的 `.group-head:hover .group-toggle{…}` 与 `.group-head:hover .group-toggle .group-chev/.group-icon{…}`；原型同步 `docs/prototype/app.css`。
- 截图：[静置](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-idle-dark.png) / [hover「+」](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-plus-dark.png) / [hover 菜单](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-menu-dark.png) / [hover 右侧空白](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-right-blank-dark.png) / [hover 按钮本身](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-toggle-dark.png)。
- 浅色同判据：hover「+」时三者 `rgb(15,17,21)`，`toggleHovered=false`（截图 [浅色 hover](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-plus-light.png)）。

## 5. O-2 设计文档 §2.4 / §2.5 逐条核对

文档：`docs/design/dsh-alignment-mini-signature.md` L219–L245。**本节是 `2f5398d` 的快照**；`f116fac` 已修正两条不一致，复核见 §12。

> 两条不一致的行都在 `2f5398d` 本次被改写的范围内（`git diff f82b35e 2f5398d -- docs/design/dsh-alignment-mini-signature.md` 可见），属本轮回填时写错，不是更早的历史残留。

### 5.1 §2.4 会话行

| 行 | 文档「mini 现值」 | 实测（computed） | 结论 |
|---|---|---|---|
| default | `32px`、radius 12、14/20、`label-primary`、`0 8`（起始 9）、`gap 0` | 高 32、`border-radius:12px`、14/20、`rgb(249,250,251)`、`padding:0 8px 0 9px`、`gap:0` | 一致 |
| hover | `interactive-hover` 底（radius 12），标题保持 `label-primary` | 底 `rgba(255,255,255,0.08)`、radius 12、标题 `rgb(249,250,251)` | 一致 |
| active/current | `interactive-hover` 底（同 hover）+ 左缘 2px 品牌色条 | 底同 `.08`；`::before` 宽 `2px`、`left 0`、`top/bottom 7`、radius 2、品牌渐变 | 一致 |
| focus-visible | 全局 2px ring、`outline-offset:1px` | `outline: 2px solid rgb(173,178,184)`、`outline-offset: 1px`（`:focus-visible=true`） | 一致 |
| menu | hover/focus 时间淡出、菜单淡入（100ms）；触屏未常显 | `.s-time` / `.row-actions` 均 `opacity 0.1s`；无 `@media (hover:none)` 规则 | 一致 |
| 分组标题 | 12/18 500、`label-secondary`、`0 6`（组头 24 高，含 16 高计数徽标） | 12/18 500、`rgb(207,211,214)`；组头 `224×24`、padding `0 6`；计数徽标 `16.13×16`、11/16 | 一致 |
| **空列表** | `暂无会话` / `正在加载会话…`（**12/18**、`fg-muted`） | **12/16**、`fg-muted`（`text-xs` = `0.75rem/1rem`） | **不一致** |

**ISSUE-D1（文档；已由 `f116fac` 关闭，见 §12）**：§2.4 空列表行写 `12/18`，实现是 `12/16`。
证据：组件类名 `px-3 py-2 text-xs text-fg-muted`（`SessionSidebar.tsx` / `App.tsx`），构建产物 `dist/assets/index-*.css` 里 `.text-xs{font-size:.75rem;line-height:1rem}`。
为排除「只在真实空态才不同」的可能，另起一个**空 session 目录的真实宿主 + web** 打开页面实测：

```json
{"text":"暂无会话","classes":"px-3 py-2 text-xs text-fg-muted",
 "fontSize":"12px","lineHeight":"16px","color":"rgb(173,178,184)","padding":"8px 12px 8px 12px"}
```

截图：[真实空态](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-empty-state-dark.png)；原始输出 `empty-state-real.txt`。

### 5.2 §2.5 侧栏

| 行 | 文档「mini 现值」 | 实测（computed） | 结论 |
|---|---|---|---|
| 宽 | 240（`--sidebar-width`） | 240（rect 240，默认 `LAYOUT_DEFAULT.sidebar=240`） | 一致 |
| 底/描边 | `bg-sidebar`（深 `#1b1b1c` / 浅 `#f3f3f4`）；右侧无硬线 | 深 `rgb(27,27,28)`；浅 token `243 243 244`；`border-right-width: 0px` | 一致 |
| 容器内距 | `6 8` | `padding: 6px 8px` | 一致 |
| 顶部品牌区 | 24 高（图标 20 + wordmark 13/20 650）；无折叠按钮，区块头另带 28×28 图标钮 | 品牌行 `224×24`、图标 `20×20`、wordmark 13/20 **650**、`.brand` 内 `button` 数 **0**、区块头图标钮 `28×28` | 一致 |
| 新建会话 | 38、r12、`8 12`、14/22 500、`button-elevated-fill` + 0.5px l3；hover `button-floating-hover` | 高 38、r12、`8 12`、14/22 500、底 `rgb(67,69,74)`、`inset 0 0 0 0.5px rgba(255,255,255,0.16)`；hover `rgb(53,54,56)` | 一致 |
| 底部账户/设置 | `.profile` 行（r12、`6 9`、名 14/20 500 + 说明 12/18 + 12px 箭头），设置入口在 profile 菜单内 | `.profile` r12、`padding 6 9`；名 14/20 500；说明 12/18；箭头 `12×12`；打开菜单后 `settings-open` 存在（文案「设置」） | 一致 |
| **窄屏** | **≤720 收为 fixed 覆盖层（240），无遮罩** | 720：fixed、`240×900`、`backdrop display:none`；**600：fixed、`200×900`、`backdrop display:block` `rgba(0,0,0,0.4)`** | **不一致** |

**ISSUE-D2（文档；已由 `f116fac` 关闭，见 §12）**：§2.5 窄屏行「≤720 …（240），无遮罩」不成立。
- 「无遮罩」只在恰好 720 宽成立；`sidebar-backdrop`（`fixed inset-0 z-scrim hidden bg-black/40 max-[719px]:block`）在 <720 时 `display:block`，实测 600 宽 `rgba(0,0,0,0.4)`、`z-index 20`。
- 宽度 240 只是默认值：窗口缩到 600 后 `clampLayout` 把左栏夹到 `SIDEBAR_MIN=200`，实测 `width: 200px`。
证据截图：[720](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-narrow-720-dark.png) / [600](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-narrow-600-dark.png)；原始值 `after/narrow.json`。

> 建议改法（仅建议，最终由人裁决）：空列表行改为 `12/16`；窄屏行改为「≤720 收为 fixed 覆盖层（默认 240，窗口更窄时按 `clampLayout` 夹到 200）；<720 有 `sidebar-backdrop` 遮罩（`rgba(0,0,0,0.4)`）」。

## 6. 回归复核

| 区域 | 项 | 实测（head，与父提交逐字段相同） | 结论 |
|---|---|---|---|
| I-1 | 组头按钮自身 hover | 标题 / 图标 / 箭头均 `rgb(249,250,251)`；底透明、无下划线 | 未退化 |
| I-2 | 标题 / 首个页签文字左缘 | `269 / 269`（Range 量字符，Δ0） | 未退化 |
| I-4 | 三个 composer chip | 宽 `79.81 / 176.56 / 79.06`；箭头距右 `4`；文字距右 `20`；`padding-right 4` | 未退化 |
| 页签 | hover / 点击 | 静置 tertiary、hover 无底色且色不变、`::after` 透明；点击后选中项 `rgb(122,170,255)` + `::after` 蓝条 | 未退化 |
| 会话行 | hover | 底 `rgba(255,255,255,0.08)`、标题保持 primary、无下划线；时间淡出 100ms | 未退化 |
| composer | 卡 / 发送 / `+` / 统计行 | 卡 `774×123`、r28、`rgb(44,44,46)`；发送 `32×32` `rgb(122,170,255)`；chip hover 底 `.08` | 未退化 |
| 侧栏 / 顶部 | 容器、品牌、区块头、profile、header、页签行、右栏开关 | 逐字段相同 | 未退化 |

- 暗色全量 334 节点配色扫描 **0 差异**；16 项定值 **16/16 相同**。
- 差异仅 6 处且可归因：5 处为 fixture 工作区路径长度（`/tmp/mh-parent/…` vs `/tmp/mh-head/…`）、1 处为 TTFT 文本 `8 ms → 6 ms`（运行时抖动），均非布局/配色回归。

## 7. 判据有效性：放回 `f82b35e` 为红

把 head 的两份判据文件原样拷到父提交 worktree 上跑（`gate-red-on-parent.txt`）：

| 新判据 | 父提交结果 | 失败点 |
|---|---|---|
| `tests/tokens.test.ts`「浅色四档 label 与官方包 theme token 一致」 | **1 failed / 26 passed** | `expected '24 24 27' to be '15 17 21'`（浅色 primary 仍是旧灰阶） |
| `e2e/v14-shell-polish.spec.ts`「hover 右侧 + 区三者提亮」 | **1 failed** | `Expected "rgb(24,24,27)" / Received "rgb(63,63,70)"`（右侧 + 区 hover 未触发提亮） |

对照：新增的「暗色四档 label 不回归」在父提交上为绿（它断言的是不回归，本就不该在父提交红）。

## 8. 已知未修、不纳入本轮判据

- 浅色 `.status` 胶囊底仍用 `--layer-2`（`228 228 231`），对 DSH 浅色 `bg-layer-2 = bluish-00`（白色 `255 255 255`）的 **ΔE00 = 5.79**，超出 T-Color 的 `≤2`。属浅色 layer 栈债务（`--layer-1/2/3` 仍是中性灰阶），本 head 未触碰，按任务约定不判 FAIL，仅在此注明。

## 9. 复现

```bash
# 依赖
cd shell && npm ci
# 门禁
npx tsc --noEmit
UV_FROZEN=1 npx vitest run
UV_FROZEN=1 npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts

# 测量（脚本见 measure-script.ts.txt，放回 shell/e2e/ 后跑）
UV_FROZEN=1 ACCEPT_OUT=<repo>/docs/verification/ui-dsh-residual-alignment/independent-r3/after \
  npx playwright test e2e/zz-independent-accept-r3.spec.ts

# 改前对照：父提交独立 worktree
git worktree add /tmp/mh-parent f82b35e && cd /tmp/mh-parent/shell && npm ci
cp <head>/shell/e2e/zz-independent-accept-r3.spec.ts e2e/
UV_FROZEN=1 ACCEPT_OUT=<repo>/…/independent-r3/before \
  npx playwright test e2e/zz-independent-accept-r3.spec.ts

# 真实空态：空 session 目录起独立 host + web，再用 empty-state-check.mjs 打开
```

## 10. 证据清单

- `after/`：head `2f5398d` 的 `computed-dark.json` / `computed-light.json` / `narrow.json` / `empty-state.json` + 17 张截图。
- `before/`：父提交 `f82b35e` 的同名 JSON 与截图（同一脚本）。
- `measure-script.ts.txt`：本轮测量脚本原文（非产品代码，已从 `shell/e2e/` 移出）。
- `empty-state-check.mjs`：真实空态的一次性检查脚本；`empty-state-real.txt`：其原始输出。
- `analyze-script.py.txt`：CIEDE2000 + 逐项比对的取值脚本。
- `gate-after.txt`、`gate-red-on-parent.txt`：门禁与「判据在父提交上为红」的原始输出。
- 关键截图：[组头静置](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-idle-dark.png)、[hover「+」](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-plus-dark.png)、[hover 菜单](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-menu-dark.png)、[浅色 hover](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-group-head-hover-plus-light.png)、[真实空态](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-empty-state-dark.png)、[600 窄屏](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-narrow-600-dark.png)、[1440 全页](computer:///workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/after/r3-conv-1440-dark.png)。

## 11. 工作区与推送状态

- 本轮证据与结论留在工作区，路径：`/workspace/mini-harness-pjpnh6e4/docs/verification/ui-dsh-residual-alignment/independent-r3/`（未提交、未推送）。
- 沙箱**无 GitHub 写入凭据**（`gh` 未登录、https remote 无凭据），无法把结论留到 PR；请由有推送通道的会话把本目录（或整份报告）带到 `change/ui-dsh-residual-alignment` / PR 评论。
- 产品代码零改动；两个临时 worktree（`/tmp/mh-head`、`/tmp/mh-parent`）与本轮临时 spec 已清理，仓库未被切到 detached HEAD。

## 12. 最终复核：`f116fac` 文档修正（2026-12-20 追加）

远端 `change/ui-dsh-residual-alignment` head 已推进到 **`f116fac`**（父提交正是 `2f5398d`），标题「docs(design): §2.4 空列表行高与 §2.5 窄屏按实测改写」。

### 12.1 只动文档、未动产品代码

| 检查 | 命令 | 结果 |
|---|---|---|
| 改动文件 | `git diff --name-only 2f5398d f116fac` | 仅 `docs/design/dsh-alignment-mini-signature.md` |
| 非 `docs/design` 改动 | `git diff --name-only 2f5398d f116fac -- ':!docs/design'` | **空** |
| 产品代码树 | `git diff --quiet 2f5398d f116fac -- shell src tests pyproject.toml uv.lock` | 退出码 **0**（完全未变） |
| 体量 | `git diff --stat 2f5398d f116fac` | 1 file changed，**+2 −2** |

→ 该提交**只改设计文档**，不触碰 `shell/`、`src/`、`tests/`、依赖或锁文件；本轮已验证过的 I-3 / O-1 / 回归 / 门禁结论对 `f116fac` 继续成立，无需重跑。

### 12.2 两行与实测逐项对照

| 行 | `f116fac` 新文字 | 我的实测（§5 原始值） | 结论 |
|---|---|---|---|
| §2.4 空列表 | `12/16`、`fg-muted`，暗色实测 `rgb(173,178,184)` | 真实空态：`font-size 12px`、`line-height 16px`、`color rgb(173,178,184)`、类名 `text-xs text-fg-muted` | **一致** |
| §2.5 窄屏 | 720 为 fixed 覆盖层（240）、无遮罩；600 时 `clampLayout` 把栏宽夹到 200，并出 `sidebar-backdrop`（`rgba(0,0,0,0.4)`，`fixed inset-0`，仅 <720 且抽屉展开时） | 720：`position fixed`、`240×900`、backdrop `display:none`；600：`width 200px`、backdrop `display:block` `rgba(0,0,0,0.4)`、类 `fixed inset-0 z-scrim hidden … max-[719px]:block`；backdrop 仅在 `sidebarOpen` 时渲染 | **一致** |

补充（非阻塞、不影响判决）：`clampLayout` 只在 `resize` 时执行（`App.tsx` 的 resize effect，无挂载时夹取）。因此 600 宽的**冷启动**会先沿用 `loadLayout()` 的默认 240，待窗口再变化才夹到 200。文档句子把 200 归因于 `clampLayout`，与实测的 resize 路径一致；若希望覆盖冷启动场景，可再加一句「冷启动按存储/默认宽度渲染」，但这属措辞精度，不构成实现不一致。

### 12.3 判决

**PASS**。`f116fac` 已把 `2f5398d` 的两条 ISSUES 按实测改对，且提交范围严格限定在 `docs/design`；I-3、O-1、暗色零回归、回归项与门禁结论全部维持原判。原始输出：`gate-f116fac-doc-only.txt`。
