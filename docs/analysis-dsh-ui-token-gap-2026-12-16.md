# DSH 页面 UI/UX × mini-harness shell：视觉 token 与差距审计（2026-12-16）

> 只读审计：未改任何代码、未 push、未创建 PR。所有数值要么来自**本机运行的 DSH 0.3.0-rc.2**（官方 npm 包 + 实际渲染），要么来自本仓库 `shell/` 源码/构建产物；逐条标注 **measured（实测）** 与 **inferred（推断）**。
>
> 结论先行：
> 1. **布局骨架（列结构、卡内分层、过程行 24px、会话行 28px、输入 14/24）已基本同构**；但形与色仍是两套语言：composer 卡与浮窗的 28px 圆角（shell 8px）、发丝描边+柔光（shell 1px 实线）、蓝灰中性色（shell 纯灰）、侧栏 280（shell 240）、空态/设置/轨迹/窄屏四处页面形态。
> 2. **颜色层差异最大且最"一眼"**：DSH 深色底是蓝灰 `#151517/#1b1b1c/#2c2c2e`，shell 是纯灰 `#0a0a0a/#171717/#1f1f1f`；两套主题都缺 DSH 的 `label-primary/secondary/tertiary/caption` 四档对比与 `border-l1..l4` 半透明描边。
> 3. **组件层**：用户气泡圆角 12 vs 20、行高 20 vs 22；会话行圆角 0 vs 8；chip 圆角 4 vs 8；统计行有/无环状指示器；工具行标题 14 vs 13px（行高同为 24）；差异都不大但同屏叠加后"密度感"不同。
> 4. **页面层**：空态（左上角一行文字 vs 居中 hero）、设置（560px 浮窗 vs DSH 全页 settings 体系）、轨迹（彩色边框行 vs Turn/Step 导航+指标 chips）、窄屏（720 仍保留 240 侧栏 vs DSH 直接收成汉堡抽屉）是四处结构性 UX 差距。
> 5. **状态层**：错误在 shell 是整宽红色横幅、DSH 是行内红字摘要；待决/审批在 shell 是琥珀色替换输入卡、DSH 是独立 warn 卡片浮在 composer 上方。加载态两侧都偏弱，DSH 有 skeleton token，shell 只有 `…`。
> 6. **建议收口顺序**：token 层（颜色→圆角/阴影→字阶）→ 组件层（composer→侧栏行→气泡→工具行/统计）→ 页面层（空态→设置→轨迹→窄屏）→ 状态层（加载/错误/待决）。见 §6。

---

## 0. 取证方式与边界（先看这一节）

### 0.1 仓库内是否找到 DSH 源码/页面

| 期望路径 | 结果 |
|---|---|
| `dsh/`、`deepseek-harness/`、`docs/dsh/` 源码树 | **不存在** |
| `docs/dsh-reference/`（索引与逆向分析） | 存在，但只覆盖运行时/包结构，**不覆盖视觉 token**（`DSH逆向分析报告.md` 无颜色/字号/间距条目） |
| `docs/dsh-alignment.md`、`docs/prd-web-shell.md` §4 | 存在，含「⟪DSH⟫」吸收条目与部分一手值（二手转述） |
| 上一 change 取证路径 `/tmp/dsh-v6-css/*.module.css`、macOS `DeepSeek Harness.app/.../app.asar` | **本沙箱不存在**（属上一会话/上一台机器），不可复用 |

**替代一手来源（本次实际使用）**：npm 官方包 `@deepseek-ai/dsh@0.3.0-rc.2` 与其 UI 包（`dsh-client-ui-{theme,conversation,primitives,session-panel,tool,layout,sidebar,approval,action-cards,model-selection}` 均为 `0.3.0-rc.2`，与上一 change 记录的本机安装版本同号），并**实际启动** `dsh web`（127.0.0.1:3099）渲染取图。CSS 数值按包内源码行读取（measured）；**未取得 DSH 会话内实机页面**（未登录、未选工作区，见 0.2）。

### 0.2 截图与「computer use 截图循环」

| 项 | 状态 |
|---|---|
| 桌面 computer use（X11 `:99`，Chrome） | **可用**；已在桌面浏览器分别打开 DSH 与 shell：DSH 直接带 token 打开（`desktop-dsh-1364x980-light.png`），shell 用 `type_text` 完成令牌登录（`computer-use-shell-1364x980-light.png`），截图用 `scrot` 落盘 |
| 桌面可视视口 | **1364×1024**，无法达到 1440 宽（物理屏限制） |
| 1440×900 与 720×900 精确视口 | 用同机 Chrome 内核（`/opt/google/chrome/chrome`）headless 截图，落盘全部基线图（下表） |
| DSH 空态（1440/720、深/浅） | **取得**，真实页面 |
| DSH 会话内：工具卡、轨迹、设置、待决 | **未取得**——`dsh web` 要求先登录 DeepSeek 账号或添加 API Key，且需先选工作区；未登录状态无法发消息，也就没有工具卡/轨迹。此四类仅按 DSH 组件 CSS（measured）+ 结构推断（inferred）对照，**不编造截图** |
| shell 空态/会话/工具行/轨迹/设置/窄屏 | **取得**（fixture 驱动 host，3 个历史会话 + 一次工具回合） |

基线图（均在本目录）：

| 文件 | 内容 | 来源 |
|---|---|---|
| `dsh-empty-1440x900.png` | DSH 空态（hero、侧栏、输入坞），深色 | 实机 |
| `dsh-empty-1440x900-light.png` | 同上，浅色 | 实机 |
| `dsh-empty-720x900-dark.png` | DSH 720 窄屏（侧栏收成汉堡，hero 居中） | 实机 |
| `shell-empty-1440x900-dark.png` | shell 新建会话空态（空白画布 + 底部署名 composer） | 实机 |
| `shell-conversation-1440x900-dark.png` | shell 会话页（气泡、工具行、压缩行、错误横幅、composer + 统计行） | 实机 |
| `shell-conversation-1440x900-light.png` | 同上，浅色 | 实机 |
| `shell-conversation-720x900-dark.png` | shell 720 窄屏（240 侧栏 + 480 主列） | 实机 |
| `shell-settings-1440x900-dark.png` | shell 设置浮窗 | 实机 |
| `shell-trajectory-1440x900-dark.png` | shell 轨迹视图 | 实机 |
| `computer-use-shell-1364x980-light.png` | computer use 桌面截图（shell 浅色、1364 宽） | 实机桌面 |
| `desktop-dsh-1364x980-light.png` | computer use 桌面截图（DSH 浅色、1364 宽，空态 hero） | 实机桌面 |
| `measure-2026-12-16.json` | 两侧计算样式/包围盒原始测量 | 实测 |

### 0.3 两个已知取证噪声（不要当成产品差异）

- shell fixture 的 `workspace` 指向 `/tmp/s3-view` 等目录，未创建时会显示 `WORKSPACE_MISSING` 红条；基线图 `shell-conversation-*` 的会话页仍带该条（截图时目录未就绪），比较时应忽略。
- DSH 首访有「预览版说明」「开始使用」两个弹层，基线图已关闭；`dsh-empty-720` 顶部保留一条「无法创建默认工作区」toast，属未登录环境噪声。

---

## 1. Token 表

> 取值口径：`dsh` 列 = npm 0.3.0-rc.2 包内 CSS 声明值 + 实机 computed style；`shell` 列 = `shell/src/index.css`、`tailwind.config.js`、组件类名 + 实机 computed style。**均为 measured**，仅个别标注 inferred。
> 优先级：**P0** 影响整体色调/层级/一眼观感；**P1** 同屏可感知的组件差异；**P2** 细节。

### 1.1 颜色

| 名称（角色） | dsh 值（深 / 浅） | 当前 shell 值（深 / 浅） | 差距 | 优先级 |
|---|---|---|---|---|
| 页面底色 `bg-base` | `#151517` / `#ffffff` | `#0a0a0a` / `#ffffff` | 深色 dsh 偏蓝灰且更亮（+11/每通道），shell 近纯黑 | **P0** |
| 侧栏底色 `specific-sidebar-fill` | `#1b1b1c` / `#f9fafb` | `#0a0a0a` / `#ffffff` | shell 侧栏与画布同色，DSH 侧栏比画布亮一档；浅色 DSH 侧栏是灰白 | **P0** |
| 抬升面 `bg-layer-1/2` | `#232324` / `#2c2c2e`（layer2）/ 浅色均 `#fff` | `--surface-raised #171717`、`--surface-hover #1f1f1f` | shell 只有两档且偏黑；DSH 三档 | P1 |
| 输入卡底色 `specific-input-major` | `#2c2c2e` / `#ffffff` | `#0a0a0a` / `#ffffff` | 深色下 DSH 输入卡是"抬起"的，shell 与画布同色 | **P0** |
| 用户气泡 `specific-bubble` | `#2c2c2e` / `#edf3fe`（deepseek-50） | `#171717` / `#f5f5f5` | 深色 dsh 更亮；浅色 dsh 是淡蓝，shell 是中性灰 | P1 |
| 主文字 `label-primary` | `#f9fafb` / `#0f1115` | `#f5f5f5` / `#0a0a0a` | 差 4 个灰阶，几乎不可见 | P2 |
| 次级文字 `label-secondary` | `#cfd3d6` / `#61666b` | `#a3a3a3` / `#525252` | shell 深色次级明显更暗（对比更低） | P1 |
| 三级文字 `label-tertiary` | `#adb2b8` / `#81858c` | `#8c8c8c` / `#666666` | 同上，且 DSH tertiary 带蓝调 | P1 |
| 说明文字 `label-caption` | `#81858c` / `#adb2b8` | 无对应 token（复用 fg-muted #8c8c8c） | shell 缺第 4 档；占位符与元信息共用一个灰 | P1 |
| 分割线/描边 `border-l1..l4` | 深 `rgba(255,255,255,.06/.12/.16/.20)`；浅 `rgba(0,0,0,.04/.10/.12/.16)` | `--line #2d2d2d`、`--line-strong #404040`（浅 `#e2e2e2` / `#d4d4d4`） | DSH 是**半透明**四档、随表面自动协调；shell 两档实色，深色下线条偏硬 | **P0** |
| hover 面 `interactive-bg-hover` | 深 `rgba(255,255,255,.08)`；浅 `rgba(38,49,72,.06)` | `--surface-hover #1f1f1f` / `#f0f0f0` | 语义接近；DSH 半透明叠加更柔 | P1 |
| 主行动色 `button-info-fill` | 深 `#7aaaff`（deepseek-400），浅 `#4176e6`（deepseek-500） | 无品牌蓝；发送按钮透明底 + `text-fg` | **shell 缺主行动色**，发送按钮无蓝色实心（截图可见仅右箭头） | **P0** |
| 成功/警告/错误 | `#22c55e` / `#f59e0b` / `#f25a5a`（深）；浅色同族 | amber/red 用 Tailwind 全阶；成功用 emerald | 色相接近；shell 警告用 `amber-300/900` 手挑阶，未沉淀语义 token | P1 |
| 遮罩 `bg-mask-1` | 深 `rgba(0,0,0,.5)`；浅 `rgba(0,0,0,.24)` | `bg-black/50`（Dialog） | 基本一致 | P2 |
| 菜单面 `specific-menu` | 深 `rgba(48,49,54,.64)` + `backdrop-filter: blur(40px) saturate(150%)` | `bg-surface` 实色，无毛玻璃 | shell 弹层无模糊质感 | P1 |

### 1.2 字体 / 字号 / 行高

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 正文字体栈 | `-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Hiragino Sans GB, Microsoft YaHei, Helvetica Neue, Helvetica, Arial, sans-serif` | `-apple-system, BlinkMacSystemFont, "SF Pro Text", Segoe UI, PingFang SC, …` | shell 多 `SF Pro Text`；非 mac 上无影响，mac 上字宽会略窄 | P2 |
| 等宽字体栈 | `SF Mono, JetBrains Mono, Fira Code, Consolas, Liberation Mono, Menlo, Courier, PingFang SC, Microsoft YaHei`（刻意不带裸 `monospace`） | Tailwind `font-mono` 默认（ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, …） | shell 缺 CJK 兜底，Windows CJK 会掉到宋体 | P1 |
| 基础字号 | **14px / 24px**（`--dsh-content-font-size` 默认 14，用户可 10–22 调） | 14px / 20px（`text-sm`）；body 16/24 | shell 正文行高 20（DSH 24），Markdown 段落因此更紧 | **P0** |
| 次级字号 | 13px / 20px（`--dsh-content-font-size-secondary`） | 13px / 19.5px（`text-[13px]` 行高继承 normal） | 行高非整数、与 DSH 的 20px 不稳 | P1 |
| 小字 | 12px / 18px（`xxs-12`） | 12px / 16px（`text-xs`） | shell 小字行高偏紧（统计行/元信息） | P1 |
| 标题/浮窗标题 | 16px / 24px / 500（Modal `.title`） | 14px / 20px / 500（`text-sm font-medium`） | shell 设置标题小一档 | P2 |
| Markdown H1 | 21px / 30px / 700 | 18px / 28px / 600（`text-lg`） | shell 标题层级被压缩两级（h1/h2 同 `text-lg`） | P1 |
| Markdown H2 | 19px / 28px / 700 | 18px / 28px / 600 | 同上 | P1 |
| Markdown H3 | 18px / 26px / 700 | 14px / 20px / 600（`text-sm`） | shell h3 与正文同字号，只剩字重 | P1 |
| Markdown H4 | 14px / 24px / 600 | 14px / 20px / 600 | 行高差 4px | P2 |
| 行内 code | 0.875em、`radius-sm 8px`、`0.5px` 边框、`padding 0 5px` | 12px、4px 圆角、0.5px 边框、`px-[5px]` | 圆角 4 vs 8（上一 change 已记录 simplified） | P2 |
| 代码块 | 11px / 19px（`--dsh-code-font-size`） | `font-mono text-xs`（12/16） | 字号大 1px、行高紧 3px | P2 |
| 工具行标题 | 13px / 24px，静置 tertiary | 14px / 24px，`text-fg-secondary` | 字号大 1px；行高已对齐 | P1 |
| 统计行 | 12px / 20px，tertiary，`tabular-nums` | 12px / 16px，fg-muted，`tabular-nums` | 行高差 4px，颜色低一档 | P1 |
| 会话行 | 13px / 20px | 13px / 19.5px | 行高近似；字号一致 | P2 |

### 1.3 间距

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 间距基准 | 4px 网格（4/6/8/10/12/16/20/24/32） | Tailwind 4px 网格（但常用 `gap-1/2/3`） | 基准同；具体值见下 | — |
| 输入卡 | `padding-top 8px`、`gap 12px` | `pt-2`（8px）、`gap-3`（12px） | **已对齐** | — |
| 输入框内距 | `4px 8px 0 14px`、`min-height 36px` | `pt-1 pr-2 pl-[14px]`、`min-h-9` | **已对齐**（computed 一致） | — |
| 卡内底行 | `padding 4px 8px 8px`、`gap 12px` | `px-2 pb-2 pt-1`、`gap-2`（8px） | gap 少 4px（上一 change 记 simplified） | P2 |
| 卡下统计行 | `padding 1px 8px`、行高 20 | `px-2 py-[1px]`、行高 16 | 内距一致、行高差 4px | P1 |
| 侧栏容器 | `padding 6px 8px`（另 18px 顶部品牌区） | 侧栏 0 内距，header `4px 8px` | shell 无统一容器内距，分组标题/行各自加 | P1 |
| 会话行 | `padding 0 6px`、`gap 8px`、`min-height 28px` | `min-h-7`、`gap-2`、外层 `px-1.5` | 值基本一致；shell 行宽 169（缩进 14） | P2 |
| 过程行 | 行高 24、图标 16 + `margin-right 6px`、展开体或折行 `2px` | `min-h-6 px-2`、图标 `size-4` + `gap-x-2`、子行 `space-y-0.5` | 图标间距 8 vs 6；行高/缩进 24 已对齐 | P2 |
| Markdown 段落 | `margin 16px 0` | `my-4`（16px） | **已对齐** | — |
| 列表 | `margin 16px 0`、`padding-left 18px`、`li+li margin-top 6px`、嵌套 4px | 列表 `my-2 pl-5`（8px / 20px）、项距更小 | 段落已对齐但列表仍是旧值（`my-2` / `pl-5`） | P1 |
| 引用/分隔线 | 引用 `2px` 边 + `14px` 内距；`hr 0.5px / 32px` | `border-l-2 pl-3`（12px）；`hr` 1px/16px | 值未对齐 | P1 |
| 浮窗内距 | `Modal` 头 `22px 24px 12px`、卡片 `padding 0 0 24px` | `p-4`（16px） | shell 浮窗整体偏紧 | P1 |

### 1.4 圆角

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 圆角阶 | `xs 4 / sm 8 / md 12 / lg 16 / xl 20 / panel 28` | Tailwind `rounded 4 / md 6 / lg 8 / xl 12`，无 16/20/28 | **缺三档**；同名类含义不同（`rounded-lg` 8 vs DSH lg 16） | **P0** |
| 输入卡 | `28px` | `8px` | 差 20px，肉眼即可辨（截图最显眼的一处） | **P0** |
| 用户气泡 | `20px` | `12px` | 差 8px | P1 |
| 侧栏会话行 | `8px` | `0px` | shell 方角、无 hover 圆角块 | P1 |
| chip（模型/权限） | `8px` | `4px` | 差 4px | P1 |
| 浮窗 | `28px` | `8px` | 差 20px；DSH 浮窗是大圆角胶囊感 | **P0** |
| 行内 code | `8px` | `4px` | 差 4px（已记录 simplified） | P2 |
| 菜单/明细面板 | `16px`（lg） | `rounded` 4px / `rounded-lg` 8px | 差 8–12px | P1 |

### 1.5 阴影 / 边框

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 描边三件套 | `0 0 0 0.5px var(--elevation-stroke-color)`（画在 shadow 里，`border:0`，不占布局） | 实线 `border`（1px `--line`） | DSH 是"发丝描边+柔光"，shell 是"硬边框"；直接决定卡的质感 | **P0** |
| 输入卡投影 `elevation-soft` | `hairline + 0 4px 16px rgba(0,0,0,.03) + 0 0 24px rgba(0,0,0,.03)` | `none` | shell 无浮起感 | **P0** |
| 浮层 `elevation-prominent` | `hairline + 0 3px 8px .04 + 0 0 20px .05` | `shadow` / `shadow-2xl`（Tailwind 默认） | 强度/层次接近，但缺发丝描边 | P1 |
| Toast `shadow-lv3` | `0 0 1px .2 + 0 0 4px .02 + 0 12px 32px .08` | 无 toast 组件 | shell 无 toast | P1 |
| 深色描边色 | 表面各自重绑 l1–l4（菜单最浅、输入卡 l2） | 全局两档实色 | 缺"按表面调描边"的机制 | P1 |

### 1.6 动效

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 时长阶 | `fast 100ms / base 200ms / slow 300ms` | `duration-150`（150ms）散落各处 | 无 token；hover 略慢 | P1 |
| 缓动 | `cubic-bezier(0.4, 0, 0.2, 1)` | Tailwind 默认 `cubic-bezier(.4,0,.2,1)`（`transition` 不显式写时用 ease） | 基本一致 | P2 |
| 侧栏/面板入场 | 侧栏 `300ms`；SessionPanel `160ms` 位移+淡入 | 侧栏无动画（抽屉瞬时） | shell 窄屏抽屉无过渡 | P1 |
| 会话行 hover | 颜色过渡 `100ms`；菜单 `opacity` 100ms | 菜单 `invisible` 瞬时切换 | 量级接近；shell 无淡入 | P2 |
| 发送中 | `800ms` 线性旋转；`reduced-motion` 降到 `2400ms` | 停止态无 spinner | shell 缺"发送中"过渡态 | P1 |
| 品牌扫光 | DSH 无此机制（状态用 `label-deep-diving` 色） | `1.6s linear infinite` 共享时钟（`--sweep-phase`） | shell 自定机制，属**刻意差异**，建议保留 | — |
| 复制回显 | — | `1s linear` 隐藏动画作计时器 | 自定机制，保留 | — |

### 1.7 布局栅格

| 名称 | dsh 值 | 当前 shell 值 | 差距 | 优先级 |
|---|---|---|---|---|
| 列结构 | 3 列：侧栏 280 + 中栏 + 右栏（0–640，面板 300–360） | 2 列：侧栏 240 + 主列；右栏 `w-80`（320）抽屉 | 侧栏窄 40px；右栏命名/宽度不同 | **P0** |
| 侧栏宽 | **280px**（`nav` 264 + 8×2 内距） | **240px** | 差 40px，标题与行的可用宽度不同 | **P0** |
| 顶部 header | 40px（`10px 28px 0 20px`）+ 标题行 30px + 76px 会话头（含 tab 条） | 侧栏 header 33px；画布顶部状态行 18px + tab 行 | 结构与高度都不同：shell 无独立会话头 | P1 |
| 中栏内容宽 | `--dsh-chat-content-width` + 两侧 clearance（composer 侧 16px，底 4px） | `p-4`（16px）通栏 | 内容区留白接近；但 shell 卡片/正文都通栏到 1136 | P1 |
| composer 最大宽 | `max-width: --dsh-composer-card-max-width`（实测 hero 774px） | 无 max-width（1440 下 1136） | 宽屏 shell 输入卡过长，阅读与操作距离拉大 | P1 |
| 断点 | 实测 720 时侧栏整体收起、左上汉堡，hero 居中 | `<720px` 才变抽屉（719），720 仍占 240 | 断点差 1px 且 720 场景体验差别大 | P1 |
| 设置形态 | 全页 settings（`ui-settings-*` 系列，Dialog/Modal 仅用于确认） | 560px 浮窗、`max-h 80vh`、内部滚动 | 信息架构不同（页面 vs 弹窗） | P1 |
| 右栏 | 会话面板可 dock（≥300px）/overlay（280px），需要时挤占中栏 | 固定 320px 覆盖，<1000px 变绝对定位抽屉 | 交互模型不同 | P2 |

---

## 2. 逐页 / 逐状态视觉差异矩阵

> 标记：**[M]** measured（实机或源码声明值），**[I]** inferred（按 CSS/结构推断，未取得 DSH 实机页面）。每格只写"差异结论"，数值见 §1。

| 页面/状态 | 布局 | 间距 | 字号/行高 | 颜色 | 圆角/阴影 | 组件状态 |
|---|---|---|---|---|---|---|
| **侧栏（会话列表）** | DSH 280px、独立填充色、顶部品牌+新会话按钮+导航；shell 240px、与画布同底色、header 只有图标 [M] | DSH 容器 `6px 8px`、行 `0 6px`；shell 行缩进 14、容器无统一内距 [M] | 行 13/20 vs 13/19.5；DSH 分组标题 13/20 [M] | DSH `#1b1b1c` vs shell `#0a0a0a`；DSH 有四级文字 [M] | 行 8px vs 0px；DSH 无边框、shell 有 `border-line` 分隔 [M] | 两者都是 hover/焦点/菜单同槽换按钮；DSH 触屏常显、shell 统一隐藏 [M]（DSH 规则见 `SessionPanel.module.css`） |
| **输入坞（空态）** | DSH 居中 hero：品牌语+两个 chip+大卡；shell 左侧一行"选择或新建一个会话"，卡贴底 [M] | DSH hero 上下大留白、卡 max 774；shell 卡通栏 1136、仅底部 16px [M] | 占位 14/24 一致；DSH chip 13/20 [M] | DSH 卡 `#2c2c2e` + 柔光；shell 卡 `#0a0a0a` + 1px 边 [M] | 28 vs 8；soft shadow vs none [M] | DSH 卡在未选工作区时是 dashed outline trigger；shell 无此态 [M/I] |
| **输入坞（会话中）** | 结构已同构：卡内输入在上、底行工具在下、卡下统计 [M] | `pt 8 / gap 12 / 底行 4 8 8` 对齐；底行 gap 12 vs 8 [M] | 输入 14/24 完全一致；chip 13/20 vs 13/19.5 [M] | chip 文字 DSH secondary、shell fg-secondary 近似；发送按钮 DSH 蓝实心、shell 透明 [M] | chip 8 vs 4；卡同上 [M] | DSH 发送中 spinner 800ms + 禁用 0.4；shell 仅停止/发送两态 [M/I] |
| **输入坞（待决/审批）** | DSH：warn 卡片浮在 composer 上方（`ApprovalPanel`，宽=内容宽）；shell：琥珀卡片**替换**输入卡 [I/M] | DSH 卡 `padding 8 / 12 16 / 12 16 0`；shell `p-3`（12px）+ `mt-2` 按钮行 [I/M] | DSH 标题 15/24、正文 13/18；shell 14/20 [I/M] | DSH `warn-secondary` 1px 边 + `warn-tertiary` 条；shell `amber-900` 边 + `amber-950/20` 底 [M] | DSH `radius-xl 20` + `shadow-lv2`；shell 8px + 无阴影 [M] | DSH 有倒计时/警告弹层；shell 有 `approval-timer` 与允许/拒绝，形态不同 [M] |
| **工具卡 / 工具行** | DSH 24px 单行 + 展开体卡片（IN/OUT 双栏、上限 150/260px）；shell 24px 单行 + 展开体纯文本三块 [M/I] | 行高 24 一致；图标间距 6 vs 8；展开体 `4px 0 4px 4px` vs `ml-6 py-1 pl-1` [M] | 标题 13/24 vs 14/24；展开体 11/19 vs 12/16 [M] | DSH 静置 tertiary→hover secondary；shell fg-secondary→fg；失败 DSH 红字摘要、shell 红字标题 + 整行不换色 [M] | DSH 展开卡 `radius-lg 16` + 0.5px l1；shell 无卡、无边框 [M] | DSH 错误行保结构；shell 错误另起横幅 [M] |
| **轨迹（Trajectory）** | DSH：Turn/Step 导航 + 指标 chips + Summary/Payload/Result/Schema/Timing 分页；shell：单一列表，按轮分组 + 每条带边框 [I/M] | DSH 行间 2px、段间 16；shell `space-y-1`（4px）、轮间 `border-t pt-2` [I/M] | DSH 行 13/20、指标 12；shell `text-xs`（12/16）[I/M] | DSH `trajectory-accent` 蓝 `#3b82f6` 作强调；shell 按角色上色（蓝/琥珀/灰）[M] | DSH 行无边框、选中态浅底；shell `rounded border px-2 py-1` 四色边框 [M] | DSH 有 schema/timing 锚点；shell 无 [I] |
| **设置** | DSH 全页（分组侧导航 + 内容列）；shell 560px 居中浮窗 [I/M] | DSH 头 `22 24 12`、卡片 24；shell `p-4`、`space-y-4` [I/M] | DSH 标题 16/24、正文 14/22、说明 12/18；shell 标题 14/20、正文 14/20、说明 12/16 [M] | DSH 用 `settings-card-fill/stroke`（layer2/l4）；shell `bg-surface` + `border-line` [M] | DSH 浮窗 28px + prominent；shell 8px + `shadow-2xl` [M] | DSH 分组可折叠/搜索；shell 长表单单列滚动 [I] |
| **空态** | DSH hero 居中（品牌鲸鱼 + 版本 chip + 工作区/模式 chips + 卡）[M]；shell 仅左上 14px 一句提示 [M] | DSH 垂直居中、左右 24；shell 顶部对齐、`p-4` [M] | DSH 品牌语 24/32；shell 提示 14/20 [M] | DSH 有品牌蓝/木棉图标；shell 纯文字 [M] | DSH 卡 28px；shell 无卡 | shell 空态无引导动作（选工作区/选模型）[M] |
| **加载态** | DSH 有 `bg-skeleton` token 与骨架组件；shell 会话列表 `sessions-loading` 占位、画布无骨架 [I/M] | DSH 骨架行高同真实行；shell 无 [I] | — | DSH skeleton `rgba(255,255,255,.08)`；shell 无 [M] | — | shell 的"等待模型"是 `正在等待模型响应 1s` + 扫光，DSH 是状态行 + shimmer 文本 [M/I] |
| **错误态** | DSH 工具失败在行内红字摘要，不打断布局；shell 整宽红框横幅（`error-row`）+ 顶部 `composer-error` [M]/[I] | DSH 行保持 24px；shell 横幅 `p-2` + 边框 [M] | DSH 13/20；shell 12/16 [M] | DSH `state-error-primary`；shell `red-300/400` + `red-900` 边 [M] | DSH 无卡；shell 4–8px 圆角 + 边框 [M] | DSH 可重试按钮在行内；shell 独立"重试"按钮 [M] |
| **窄屏 720** | DSH 侧栏整体收起为汉堡抽屉，hero 居中；shell 仍占 240 侧栏、主列仅 480 [M] | DSH 卡左右 24；shell `p-4` [M] | 一致 | 一致 | 一致 | shell 720 无 `sidebar-toggle`（该按钮仅 `<720` 出现），但侧栏不收起，行为不一致 [M] |

---

## 3. UX 差距清单（页面/组件 → dsh 做法 → 当前做法 → 建议）

| # | 页面/组件 | dsh 做法 | 当前做法 | 建议 | 优先级 |
|---|---|---|---|---|---|
| U1 | 全局配色 | 蓝灰中性色（`#151517/#1b1b1c/#2c2c2e`），四档文字、四档半透明描边，表面按层级重绑描边色 | 纯灰三档（`#0a0a0a/#171717/#1f1f1f`），三档文字、两档实色描边 | 引入 `bg-base / layer-1..3 / border-l1..l4 / label-*` 语义层，先在 `index.css` 映射 Tailwind 变量，不改组件类名 | **P0** |
| U2 | 圆角体系 | 4/8/12/16/20/28 六档 | 4/6/8/12 四档，且同名不同义 | 增加 `radius-xs/sm/md/lg/xl/panel` 变量；本轮先落 `panel=28`、`xl=20`、`sm=8` 三处 | **P0** |
| U3 | 输入卡质感 | `border:0` + 0.5px 发丝描边（画在 shadow）+ `elevation-soft` + 抬起底色 | 1px 实线 `border-line` + 无阴影 + 与画布同底色 | 改为 shadow 发丝描边 + soft 阴影 + `surface-raised` 底；用 `box-shadow` 不占布局 | **P0** |
| U4 | 主行动色 | 发送按钮深色主题蓝 `#7aaaff`、浅色 `#4196e6`，白色箭头 | 透明底 + 前景色箭头 | 引入 `button-info-fill/hover`，发送按钮实心圆 | **P0** |
| U5 | 侧栏宽度与底色 | 280px、独立填充、顶部品牌+新会话、分组内距统一 | 240px、与画布同色、header 仅图标 | 侧栏加宽至 280、底色/描边按 DSH；若担心侵占画布，可先改底色再改宽 | **P0** |
| U6 | 空态 | 居中 hero：品牌语 + 版本 chip + 工作区/模型 chip + 大输入卡 | 左上角一行灰字，输入卡贴底 | 新建会话时渲染 hero（品牌语、工作区选择、模型/权限 chip），保留 composer 在卡内 | P1 |
| U7 | 会话行 | 28px、8px 圆角、hover 淡底、时间↔菜单同槽、触屏常显菜单 | 28px、直角、无 hover 底色（仅文字变色）、统一隐藏菜单 | 加圆角与 hover 底色；窄屏用 `@media (hover:none)` 常显菜单 | P1 |
| U8 | 用户气泡 | 20px 圆角、10×16 内距、22px 行高 | 12px、10×16、20px 行高 | 圆角/行高按 DSH；底色是否用淡蓝 token 需人裁 | P1 |
| U9 | chip（模型/权限/模式） | 28px 高、13/20、8px 圆角、右侧 12px chevron、hover 半透明底 | 28px、13/19.5、4px、内联 chevron | 半径改 8、行高显式 20，chevron 固定 12 | P1 |
| U10 | 统计行 | 环状占用指示器 + 百分比 + 明细面板；12/20 | 一行文字（轮/步/速率/四桶/缓存/占用%），12/16 | 先对齐 12/20 与 tertiary 色；环状图形作为后续增强（P2） | P1 |
| U11 | 设置 | 全页 settings（分组导航 + 内容列，`ui-settings-*` 十余个分片包；实机未取到，[I]），标题 16/24 | 560px 浮窗，`max-h 80vh`，标题 14/20 | 中期改为全页/大面板；短期至少把标题/行距/分组间距对齐 DSH | P1 |
| U12 | 轨迹 | Turn/Step 导航 + 指标 chips + Summary/Payload/Result/Schema/Timing 分页 | 单列表 + 彩色边框行 + 按轮分组 | 去掉四色边框，改中性行 + 蓝色 accent；补 Turn/Step 导航 | P1 |
| U13 | 窄屏 | 720 收起侧栏为抽屉、汉堡入口 | 720 仍占 240；`sidebar-toggle` 到 <720 才出现 | 断点提到 720（或 768），侧栏默认收起、加遮罩与过渡 | P1 |
| U14 | 错误态 | 行内错误摘要（红字），不打断流；可重试在行内 | 整宽红框横幅 + 独立重试按钮 | 工具失败回到工具行内红字；仅协议级错误用横幅 | P1 |
| U15 | 待决/审批 | warn 卡片浮在 composer 上方（20px 圆角、warn 描边 + 色条） | 琥珀卡片替换 composer（8px 圆角） | 改为 composer 上方独立卡片；保留倒计时与两按钮 | P1 |
| U16 | 加载态 | skeleton token + 骨架行，尺寸与真实行一致 | 会话列表占位、画布无骨架；等待态靠文字+扫光 | 加 `bg-skeleton` 与 2–3 处骨架（侧栏、画布首屏） | P2 |
| U17 | 弹层材质 | 菜单半透明 + `blur(40px) saturate(150%)` | 实色面板 | 弹层加 backdrop-blur 与半透明底 | P2 |
| U18 | 动效 token | 100/200/300ms + 统一缓动；面板 160ms | 150ms 散落；抽屉无动画 | 增加 `duration-fast/base/slow` 与 `ease-standard`；抽屉加 300ms 过渡 | P2 |
| U19 | 字体栈 | 代码字体带 CJK 兜底（避免 Windows 宋体） | `font-mono` 默认无 CJK | 等宽栈补 `PingFang SC/Microsoft YaHei` | P2 |
| U20 | 表格/列表排版 | 表格 13/22、表头 500、单元格 `10 16`；列表 `16/18/6` | 表格 `my-3 text-sm`；列表 `my-2 pl-5` | 按 DSH 节奏改（与上一 change 的 Markdown 节奏收口合并） | P1 |

---

## 4. 证据引用（逐条 measured / inferred）

### 4.1 DSH 一手（npm 0.3.0-rc.2，包内路径）

| 结论 | 证据 | 标注 |
|---|---|---|
| 圆角 token 4/8/12/16/20/28、字体栈、动效 100/200/300ms | `@deepseek-ai/dsh-client-ui-theme/src/styles/base.css:7-24` | measured |
| 亮/暗两套颜色（`#151517`、`#1b1b1c`、`#2c2c2e`、label-*、border-*、bubble、input-major、menu 模糊） | 同上包 `src/styles/design-platform.css:176-329`（亮）、`:331-481`（暗）、`:497-517`（darwin 侧栏） | measured |
| 字阶（11/14–24/32）、markdown 阶梯（21/30、19/28、18/26、14/24、12/19、13/22）、阴影 lv1–lv3 与 elevation 三件套 | 同上包 `src/styles/gradient-shadow-text.css:5-39,56-275` | measured |
| 输入卡 `radius-panel 28`、`gap 12`、`padding-top 8`、`border:0`+soft 阴影、输入 `36px/4 8 0 14/14/24`、底行 `4 8 8`、chip `28/13/20/500`、发送 32 圆形实心蓝 | `dsh-client-ui-conversation/src/client/skeleton/InputBar.module.css:54-86,186-202,273-286,360-408` | measured |
| 卡下统计 `padding 1 8`、`font-size 12`、tertiary、tabular-nums；明细面板 264px / 16px 圆角 | `.../ContextMeter.module.css:9-26,53-88` | measured |
| 过程行 24px、hover 仅升色、无底色；展开体缩进 24 | `dsh-client-ui-primitives/src/client/DisclosureRow.module.css:30-50,103-108` | measured |
| 用户气泡 `20px / 10 16 / 22px` | `.../UserMessageBubble.module.css:1-11` | measured |
| Markdown 节奏（p 16、h1–h3 32/16、列表 16/18/6、嵌套 4、引用 2/14、hr 0.5/32、行内 code 8px/0.5px） | `.../markdown/MarkdownText.module.css:20-33,49-57,116-188` | measured |
| 工具行标题 13/24、展开卡 16px 圆角、IN/OUT 上限 150/260px、错误红字摘要 | `dsh-client-ui-tool/src/client/tool/components/ToolRow.module.css:22-43,165-199,201-260` | measured |
| 会话行 `min-height 28 / padding 0 6 / radius 8 / 13px`；hover/focus/menu 同槽；触屏 `@media (hover:hover)` 才隐藏菜单 | `dsh-client-ui-session-panel/src/client/SessionPanel.module.css:452-556,580-660` | measured |
| 侧栏 280（`padding 6px 8px`）、header 40/76px、抽屉 300ms | `dsh-client-ui-sidebar/src/client/SidebarRoot.module.css:10-41`；`dsh-client-ui-layout/src/client/AppFrame.module.css:59-75,300-342`；`dsh-client-ui-conversation/.../ConversationRoot.module.css:17-36` | measured |
| 浮窗 380px / 28px 圆角 / prominent 阴影 / 头 `22 24 12` / 标题 16/24 | `dsh-client-ui-primitives/src/client/Modal.module.css:6-48,70-115` | measured |
| 审批卡（warn 描边 + warn 色条 + `radius-xl` + `shadow-lv2`） | `dsh-client-ui-approval/src/client/ApprovalPanel.module.css:1-39` | measured |
| 动作卡（16px 圆角、正文 13/1.7、状态 12） | `dsh-client-ui-action-cards/src/client/Card.module.css:1-7` | measured |
| 实机几何：侧栏 280、header 40、hero 卡 774×116 / 28px / `#2c2c2e` / soft 阴影；720 侧栏移出 272px | 本目录 `measure-2026-12-16.json`、`dsh-empty-*.png` | measured |
| 轨迹、设置页、待决态的具体 DOM/排版 | 未取得 DSH 实机页面（需登录+工作区），按包内 CSS 与组件结构推断 | **inferred** |

### 4.2 当前 shell（仓库内，可点开）

| 结论 | 证据 | 标注 |
|---|---|---|
| 中性/琥珀/红两套色值与语义 token、字体栈、focus ring、扫光与 reduced-motion | [index.css](file:///workspace/mini-harness-8k1chrmw/shell/src/index.css#L7-L112) | measured |
| Tailwind 颜色映射（neutral/amber/red + surface/line/fg） | [tailwind.config.js](file:///workspace/mini-harness-8k1chrmw/shell/tailwind.config.js#L8-L32) | measured |
| 输入卡 `rounded-lg border border-line bg-surface pt-2`（8px / 1px / 同底色） | [Composer.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/Composer.tsx#L427-L429) | measured |
| 输入框 `min-h-9 / text-sm leading-6 / pl-[14px] pr-2 pt-1` | [Composer.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/Composer.tsx#L512-L512) | measured |
| 底行 `gap-2 px-2 pb-2 pt-1`（gap 8 非 12） | [Composer.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/Composer.tsx#L526-L526) | measured |
| 统计行 `px-2 py-[1px] text-xs`（12/16） | [UsageBar.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/UsageBar.tsx#L57-L60) | measured |
| 会话行 `min-h-7 text-[13px]`、无圆角/底色 | [SessionSidebar.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/SessionSidebar.tsx#L386-L396) | measured |
| 用户气泡 `rounded-xl bg-surface-raised px-4 py-2.5`（12px / 10×16） | [SessionCanvas.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/SessionCanvas.tsx#L182-L190) | measured |
| 过程行 `min-h-6 px-2`、展开体 `ml-6 space-y-0.5 py-1 pl-1` | [ProcessRow.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/ProcessRow.tsx#L76-L128) | measured |
| 浮窗 `max-h-[80vh] w-[min(560px,…)] rounded-lg border shadow-2xl p-4` | [Dialog.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/Dialog.tsx#L50-L50) | measured |
| 设置标题 `text-sm font-medium`、分组 `space-y-4` | [SettingsPanel.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/SettingsPanel.tsx#L144-L146) | measured |
| 空态一行文字、720 断点、侧栏 240 | [App.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/App.tsx#L106-L148) | measured |
| 轨迹彩色边框行、chips 12px | [TrajectoryView.tsx](file:///workspace/mini-harness-8k1chrmw/shell/src/components/TrajectoryView.tsx#L51-L86) | measured |
| 实机几何（240 侧栏、1136×142 卡、8px 圆角、气泡 12/20、统计 12/16、720 不收起） | 本目录 `measure-2026-12-16.json`、`shell-*.png` | measured |

### 4.3 截图

见 §0.2 表格；全部落在 `docs/verification/dsh-ui-gap-2026-12-16/`。computer use 的桌面核验图是 `computer-use-shell-1364x980-light.png`（1364×980，浅色，登录后空态；含 Chrome"保存密码"气泡，属环境噪声）。

---

## 5. 对"视觉上基本一致"的判定

按"布局 / 层级 / token 值不能有明显差异"的口径逐项判定：

| 维度 | 判定 | 依据 |
|---|---|---|
| 布局（列结构、卡内分层、过程行、行高） | **基本一致** | 侧栏+主列、卡内输入/底行、卡下统计、24px 过程行、28px 会话行均已同构 |
| 层级（主/次/三级文字、抬升面） | **不一致** | shell 只有三档文字、两档表面；DSH 四档文字、三档表面 + 四档描边 |
| 颜色 | **不一致** | 纯灰 vs 蓝灰；缺主行动蓝；浅色气泡灰 vs 淡蓝 |
| 圆角/阴影 | **不一致** | 卡 8 vs 28、浮窗 8 vs 28、气泡 12 vs 20、行 0 vs 8；卡无阴影 vs soft elevation |
| 字号/行高 | **部分一致** | 输入/过程行/会话行/统计字号一致；正文行高 20 vs 24、标题阶梯、工具行 14 vs 13 不一致 |
| 页面形态（空态/设置/轨迹/窄屏） | **不一致** | 四处结构性差异（U6/U11/U12/U13） |
| 状态（错误/待决/加载） | **不一致** | 错误横幅 vs 行内摘要；审批替换 vs 浮卡；无骨架 |

**结论：当前不满足"视觉上基本一致"**。差距集中在 token 层（颜色/圆角/阴影/行高）与四处页面形态；布局骨架已达标。按用户要求本应进入"截图—修正—再截图"循环，但本次任务约束为**只读、不改代码**，故循环只用于取证与判定，修正项列为后续实现任务（§6）。

---

## 6. 建议收口顺序

**第一步：token 层（一次性、影响面最大）**
1. 颜色：加 `bg-base / layer-1..3 / sidebar-fill / input-major / bubble / label-primary|secondary|tertiary|caption / border-l1..l4 / interactive-hover / button-info-*`，映射到现有 Tailwind 名（`surface`、`line`、`fg*` 保持别名），先在深色对齐，浅色同步。
2. 圆角：加 `radius-xs/sm/md/lg/xl/panel`；先改三处高可见：输入卡 28、浮窗 28、气泡 20；会话行 8、chip 8。
3. 阴影/边框：把卡从 `border` 改 `box-shadow: 0 0 0 .5px …` + `elevation-soft`；浮层补发丝描边。
4. 字阶：正文行高 20→24（仅 Markdown/正文容器，不动控件）；补 13/20、12/18、16/24；等宽栈补 CJK。
5. 动效：加 `duration-fast/base/slow` 与 `ease-standard`；抽屉 300ms。

**第二步：组件层（按"s同一屏相邻"顺序）**
6. composer：卡质感（U3）→ 发送按钮实心蓝（U4）→ 底行 gap 12 / chip 半径 8（U9）→ 统计行 12/20 + tertiary（U10）。
7. 侧栏：容器内距 + 会话行圆角/hover 底 + 触屏菜单常显（U5/U7）。
8. 气泡：圆角/行高（U8）。
9. 工具行/过程行：标题 13、图标间距 6、展开卡 16px + 0.5px 描边（U14 的容器部分）。

**第三步：页面层**
10. 空态 hero（U6）。
11. 设置（U11，先对齐字号/间距，再评估全页化）。
12. 轨迹（U12）。
13. 窄屏断点与抽屉（U13）。
14. 菜单毛玻璃（U17）。

**第四步：状态层**
15. 错误行内化（U14）。
16. 审批浮卡化（U15）。
17. 骨架加载（U16）。

**验收方式（下一轮）**：每完成一步，用本次同一套脚本在同一视口（1440×900、720×900，深/浅）重拍基线图，与本目录 PNG 叠图/并排比对；判据为"布局、层级、token 值无明显差异"，允许字体渲染与 1px 级误差。DSH 会话内页面（工具卡/轨迹/设置/待决）如需实机对照，需在下一轮提供 DSH 登录态或 API Key + 工作区，否则只能按 CSS 值验收。

---

## 附：本次未覆盖 / 需人裁

- **DSH 会话内实机图缺失**：工具卡、轨迹、设置、待决四类没有 DSH 实机截图；若要求"截图到截图"的逐像素比对，需要 DSH 可用账号或 provider 配置。
- **用户气泡底色**：DSH 浅色是淡蓝 `#edf3fe`，shell 目前映射到中性 `--surface-raised`；是否引入品牌淡蓝 token 需人裁（会新增语义色）。
- **侧栏 280 + 窄屏收起**：会改变现有 240 布局与 E2E 几何判据，属于规格级改动，需在 change 里改判据。
- **设置全页化**：信息架构改动，工作量大于视觉对齐，建议单独立项。

---

## 基线图（实现任务对照用）

DSH 空态（1440×900，深色）：
![DSH 空态](verification/dsh-ui-gap-2026-12-16/dsh-empty-1440x900.png)

DSH 空态（1440×900，浅色）：
![DSH 空态浅色](verification/dsh-ui-gap-2026-12-16/dsh-empty-1440x900-light.png)

DSH 空态（720×900，深色，侧栏收起）：
![DSH 720](verification/dsh-ui-gap-2026-12-16/dsh-empty-720x900-dark.png)

shell 空态（1440×900，深色）：
![shell 空态](verification/dsh-ui-gap-2026-12-16/shell-empty-1440x900-dark.png)

shell 会话页（1440×900，深色）：
![shell 会话](verification/dsh-ui-gap-2026-12-16/shell-conversation-1440x900-dark.png)

shell 会话页（1440×900，浅色）：
![shell 会话浅色](verification/dsh-ui-gap-2026-12-16/shell-conversation-1440x900-light.png)

shell 会话页（720×900，深色）：
![shell 720](verification/dsh-ui-gap-2026-12-16/shell-conversation-720x900-dark.png)

shell 设置浮窗：
![shell 设置](verification/dsh-ui-gap-2026-12-16/shell-settings-1440x900-dark.png)

shell 轨迹视图：
![shell 轨迹](verification/dsh-ui-gap-2026-12-16/shell-trajectory-1440x900-dark.png)

computer use 桌面核验（1364×980，浅色）：
![computer use](verification/dsh-ui-gap-2026-12-16/computer-use-shell-1364x980-light.png)

computer use 桌面核验 · DSH（1364×980，浅色）：
![computer use DSH](verification/dsh-ui-gap-2026-12-16/desktop-dsh-1364x980-light.png)

