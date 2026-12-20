# DSH 视觉对齐 + mini 签名层：设计系统 v1（2026-12-16）

> 定位：在 `docs/dsh-ui-token-table-2026-12-16.md` 与 `docs/analysis-dsh-ui-token-gap-2026-12-16.md` 之上，给出**可施工**的设计系统：token → 组件状态 → 布局迁移 → mini 签名层 → 截图验收。
> 只读文档：不含代码改动、不建分支、不覆盖已有 token 表。
> 取值：DSH 0.3.0-rc.2 官方包 CSS 声明 + 实机 computed style（measured）；DSH 会话内页面（工具卡/轨迹/设置/待决）结构结论为 inferred；mini 取 `shell/src` 现值（measured）。

## 0. 口径与代号

### 0.1 验收阈值代号（每行 token 引用代号即可）

| 代号 | 判据（可执行） |
|---|---|
| **T-Geo** | 元素包围盒：1440 下 ±1px；720/460 下 ±2px；侧栏/右栏/composer 宽度同判 |
| **T-Radius** | `border-radius` 计算值精确相等（±0），四角一致 |
| **T-Color** | 与 DSH 同角色色差 `ΔE00 ≤ 2`；文字对比度：正文 ≥4.5:1、≥18.66px 或 700 字重 ≥3:1；禁用态不参与对比判定 |
| **T-Type** | `font-size` 精确相等；`line-height` ±0.5px；字重精确 |
| **T-Shadow** | 发丝线在 100% 缩放下可见且不占布局；卡外 4px 处亮度差 ≤3/255（不产生黑晕）；开启/关闭阴影不引起重排 |
| **T-Motion** | 时长 ±50ms；`prefers-reduced-motion: reduce` 下无位移/缩放动画（仅保留瞬时状态） |
| **T-State** | 六态齐全（default/hover/active/focus/disabled/loading）且两两可区分；focus-visible 环 `2px` + `1px` offset；disabled `opacity .4` 且无 hover |
| **T-Screen** | 指定场景截图（§5）并排比对通过；无横向滚动、无文字截断、无重叠 |

### 0.2 代码落点代号

| 代号 | 文件 |
|---|---|
| **TOK** | `shell/src/index.css`（CSS 变量、focus ring、扫光） |
| **TW** | `shell/tailwind.config.js`（颜色/圆角/间距映射） |
| **BTN** | `shell/src/components/IconButton.tsx`（按钮基元，需扩展 variant） |
| **CMP** | `shell/src/components/Composer.tsx`（输入卡、chip、发送/停止、审批、错误） |
| **SB** | `shell/src/components/SessionSidebar.tsx` |
| **SH** | `shell/src/components/SessionHeader.tsx` |
| **CV** | `shell/src/components/SessionCanvas.tsx`（气泡、错误横幅、空态） |
| **TR** | `shell/src/components/ToolRow.tsx` |
| **PR** | `shell/src/components/ProcessRow.tsx` |
| **RR** | `shell/src/components/RightRail.tsx` |
| **DLG** | `shell/src/components/Dialog.tsx` |
| **POP** | `shell/src/components/Popover.tsx` |
| **SET** | `shell/src/components/SettingsPanel.tsx` |
| **APP** | `shell/src/App.tsx`（三列布局、断点、抽屉） |
| **NSP** | `shell/src/components/NewSessionPanel.tsx`（空态 hero） |
| **UBAR** | `shell/src/components/UsageBar.tsx` |
| **TV** | `shell/src/components/TrajectoryView.tsx` |

---

## 1. 完整 token 清单

### 1.1 颜色

| token | DSH（深 / 浅） | mini 现值（深 / 浅） | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| `bg-base` | `#151517` / `#ffffff` | `#0a0a0a` / `#ffffff` | 纯黑 vs 蓝灰 | P0 | TOK、TW | T-Color |
| `sidebar-fill` | `#1b1b1c` / `#f9fafb` | `#0a0a0a` / `#ffffff` | 侧栏与画布同色 | P0 | TOK、SB | T-Color + T-Geo |
| `layer-1` | `#232324` / `#ffffff` | `#171717` / `#f5f5f5` | 抬升档位不同 | P1 | TOK | T-Color |
| `layer-2` | `#2c2c2e` / `#ffffff` | 无 | 缺档 | P1 | TOK | T-Color |
| `layer-3` | `#353638` / `#ffffff` | 无 | 缺档 | P1 | TOK | T-Color |
| `input-major` | `#2c2c2e` / `#ffffff` | `#0a0a0a` / `#ffffff` | 深色缺抬起 | P0 | TOK、CMP | T-Color |
| `bubble` | `#2c2c2e` / `#edf3fe` | `#171717` / `#f5f5f5` | 浅色缺淡蓝 | P1 | TOK、CV | T-Color |
| `label-primary` | `#f9fafb` / `#0f1115` | `#f5f5f5` / `#0a0a0a` | 差 4 阶 | P2 | TOK | T-Color |
| `label-secondary` | `#cfd3d6` / `#61666b` | `#a3a3a3` / `#525252` | 深色偏暗 | P1 | TOK | T-Color（对比度同步复验） |
| `label-tertiary` | `#adb2b8` / `#81858c` | `#8c8c8c` / `#666666` | 偏暗、无蓝调 | P1 | TOK | T-Color |
| `label-caption` | `#81858c` / `#adb2b8` | 无（复用 `#8c8c8c` / `#666666`） | 缺第四档 | P1 | TOK、CMP（占位符）、UBAR | T-Color |
| `border-l1` | `rgba(255,255,255,.06)` / `rgba(0,0,0,.04)` | 无 | 缺 | P1 | TOK | T-Color |
| `border-l2` | `rgba(255,255,255,.12)` / `rgba(0,0,0,.10)` | `#2d2d2d` / `#e2e2e2` | 实色 vs 半透明 | P0 | TOK、TW | T-Color |
| `border-l3` | `rgba(255,255,255,.16)` / `rgba(0,0,0,.12)` | `#404040` / `#d4d4d4` | 实色 vs 半透明 | P1 | TOK | T-Color |
| `border-l4` | `rgba(255,255,255,.20)` / `rgba(0,0,0,.16)` | 无 | 缺 | P1 | TOK | T-Color |
| `interactive-hover` | `rgba(255,255,255,.08)` / `rgba(38,49,72,.06)` | `#1f1f1f` / `#f0f0f0` | 叠加方式不同 | P1 | TOK、BTN、SB、POP | T-Color + T-State |
| `interactive-active` | `rgba(255,255,255,.14)` / `rgba(38,49,72,.10)` | 无（用 hover 顶替） | 缺 active 档 | P1 | TOK、BTN | T-State |
| `action-fill`（info/发送） | `#7aaaff` / `#4176e6` | 无（透明底） | 缺主行动色 | P0 | TOK、CMP | T-Color + T-State |
| `action-hover` | `#4176e6` / `#7aaaff` | 无 | 缺 | P1 | TOK、CMP | T-State |
| `action-foreground` | 白 `#ffffff`（推断 on-color） | — | 缺 | P0 | TOK、CMP | T-Color（对比 ≥3:1） |
| `button-primary-fill`（中性反色） | `#f9fafb`（bluish-50）/ `#0f1115`（bluish-1000） | 无（`bg-fg`） | 语义接近但无 token | P1 | TOK、BTN | T-Color |
| `button-primary-hover` | 深 `#ebeef2`（bluish-100）/ 浅 `#43454a`（bluish-750） | `hover:opacity-90` | 用透明度顶替 | P2 | BTN | T-State |
| `success` | `#22c55e` | emerald 阶 | 近似 | P2 | TOK | T-Color |
| `warn` | `#f59e0b` | `#fcd34d`（文本）/`#78350f`（边） | 未语义化 | P1 | TOK、CMP | T-Color |
| `error` | `#f25a5a` / `#ec1313` | `#fca5a5` / `#f87171` | 深色偏亮 | P1 | TOK、CV、CMP | T-Color |
| `done` | `#a78bfa` / `#7c3aed` | 无 | 缺 | P2 | TOK | T-Color |
| `menu-fill` | `rgba(48,49,54,.64)` + `blur(40px) saturate(150%)` / `rgba(252,253,254,.70)` + 同 | 实色 `#171717`/`#fff` | 缺毛玻璃 | P1 | TOK、POP | T-Color |
| `mask` | `rgba(0,0,0,.5)` / `rgba(0,0,0,.24)` | `rgba(0,0,0,.5)` | 浅色偏重 | P2 | DLG、APP | T-Color |
| `skeleton` | `rgba(255,255,255,.08)` / `rgba(0,0,0,.04)` | 无 | 缺 | P2 | TOK | T-Color |

### 1.2 圆角

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| `radius-xs` | 4 | 4 | 一致 | — | TW | T-Radius |
| `radius-sm` | 8 | 4（`rounded`） | 同名不同值 | P1 | TW、SB、POP | T-Radius |
| `radius-md` | 12 | 6（`rounded-md`） | 同名不同值 | P1 | TW | T-Radius |
| `radius-lg` | 16 | 8（`rounded-lg`） | 同名不同值；菜单/工具卡差 8 | P1 | TW、TR、POP、POP | T-Radius |
| `radius-xl` | 20 | 12（`rounded-xl`） | 气泡差 8 | P1 | TW、CV | T-Radius |
| `radius-panel` | 28 | 无 | 缺档 | P0 | TOK、TW、CMP、DLG | T-Radius |
| 输入卡 | 28 | 8 | 差 20 | P0 | CMP | T-Radius |
| 浮窗 | 28 | 8 | 差 20 | P0 | DLG、SET | T-Radius |
| 用户气泡 | 20 | 12 | 差 8 | P1 | CV | T-Radius |
| 会话行 | 12 | 0 | 差 12 | P1 | SB | T-Radius |
| chip | 8 | 4 | 差 4 | P1 | CMP | T-Radius |
| 菜单/Popover | 16 | 8 | 差 8 | P1 | POP | T-Radius |
| 行内 code | 8 | 4 | 差 4 | P2 | MarkdownText | T-Radius |

### 1.3 间距

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| 输入卡上内距 | 8 | 8 | 一致 | — | CMP | T-Geo |
| 卡内纵向 gap | 12 | 12 | 一致 | — | CMP | T-Geo |
| 输入框内距 | `4 8 0 14` | `4 8 0 14` | 一致 | — | CMP | T-Geo |
| 输入框最小高 | 36 | 36 | 一致 | — | CMP | T-Geo |
| 卡内底行 | `4 8 8`，gap 12 | `4 8 8`，gap 8 | gap 差 4 | P2 | CMP | T-Geo |
| 卡下统计行 | `1 8`，行高 20 | `1 8`，行高 16 | 行高差 4 | P1 | UBAR | T-Type |
| 侧栏容器 | `6 8`（+ 顶部 18 品牌区） | 无统一内距 | 无容器内距 | P1 | SB | T-Geo |
| 会话行 | `0 8`（起始 9），gap 0，高 32 | min-h 28，gap 8，px 6 | 高 32、gap 0、起始 9 | P1 | SB | T-Geo |
| 过程行 | 行高 24、图标 16、右距 6 | 24、16、gap 8 | 差 2 | P2 | PR | T-Geo |
| Markdown 段落 | 16 | 16 | 一致 | — | MarkdownText | T-Geo |
| Markdown 列表 | `16 0`，`padding-left 18`，li 6，嵌套 4 | `8 0`，20 | 未对齐 | P1 | MarkdownText | T-Geo |
| 引用 / hr | 2px + 14；hr 0.5/32 | 2px + 12；hr 1/16 | 未对齐 | P1 | MarkdownText | T-Geo |
| 浮窗头/底 | `22 24 12` / `0 0 24` | `p-4` | 偏紧 | P1 | DLG | T-Geo |
| 通用间距阶 | 4/6/8/12/16/20/24/32 | 4/6/8/12/16/24 | 缺 20/32 语义 | P2 | TOK、TW | T-Geo |

### 1.4 字体 / 行高

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| 正文 | 14/24 | 14/20 | 行高差 4 | P0 | TOK、MarkdownText、CV | T-Type |
| 次级 | 13/20 | 13/19.5 | 非整行高 | P1 | TW、SB、CMP | T-Type |
| 小字 | 12/18 | 12/16 | 差 2 | P1 | UBAR、TV | T-Type |
| 浮窗标题 | 16/24/500 | 14/20/500 | 小一档 | P2 | DLG、SET | T-Type |
| Markdown H1/H2/H3/H4 | 21/30、19/28、18/26、14/24（700/700/700/600） | 18/28、18/28、14/20、14/20（600） | 标题层级压缩 | P1 | MarkdownText | T-Type |
| 行内 code | 12/19，radius 8 | 12/16，radius 4 | 行高/圆角 | P2 | MarkdownText | T-Type + T-Radius |
| 代码块 | 11/19 | 12/16 | 字号/行高 | P2 | CodeBlock | T-Type |
| 工具行标题 | 13/24 | 14/24 | 大 1 | P1 | TR、PR | T-Type |
| 统计行 | 12/20 | 12/16 | 差 4 | P1 | UBAR | T-Type |
| 会话行 | 14/20 | 13/19.5 | 字号/行高各差一档 | P2 | SB | T-Type |
| 等宽字体栈 | 含 CJK 兜底 | `font-mono` 默认 | Windows 掉宋体 | P2 | TOK、TW | T-Screen（Windows 不出现宋体） |

### 1.5 边框 / 阴影 / 发丝

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| 发丝描边 | `0 0 0 0.5px stroke`，组件 `border:0` | 1px 实线 border | 质感差异 | P0 | TOK、CMP、DLG、POP | T-Shadow |
| `elevation-soft` | `hairline, 0 4px 16px rgba(0,0,0,.03), 0 0 24px rgba(0,0,0,.03)` | none | 缺浮起 | P0 | TOK、CMP | T-Shadow |
| `elevation-prominent` | `hairline, 0 3px 8px .04, 0 0 20px .05` | `shadow-xl`/`2xl` | 缺发丝 | P1 | TOK、POP、DLG | T-Shadow |
| `elevation-panel` | `hairline, 0 3px 8px .03, 0 0 16px .02` | 无 | 缺 | P1 | TOK、RR | T-Shadow |
| `shadow-lv1` | `0 2px 4px rgba(0,0,0,.05)` | 无 | 缺 | P2 | TOK | T-Shadow |
| `shadow-lv2` | `0 4px 12px .02, 0 2px 8px .04` | 无 | 缺（审批卡需要） | P1 | TOK、CMP | T-Shadow |
| `shadow-lv3` | `0 0 1px .2, 0 0 4px .02, 0 12px 32px .08` | 无 | 缺（toast） | P2 | TOK | T-Shadow |
| 描边重绑 | 输入卡 l2 / 菜单 l1 / 浮窗 l4 | 全局两档 | 缺按表面重绑 | P1 | TOK | T-Color |

### 1.6 动效

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| `duration-fast` | 100ms | 无（150ms 散落） | 无 token | P1 | TOK、TW | T-Motion |
| `duration-base` | 200ms | 无 | 无 token | P1 | TOK | T-Motion |
| `duration-slow` | 300ms | 无 | 无 token | P1 | TOK、APP（抽屉） | T-Motion |
| `ease-standard` | `cubic-bezier(.4,0,.2,1)` | 同曲线 | 一致 | — | TOK | T-Motion |
| 侧栏/抽屉 | 300ms 位移 | 瞬时 | 缺过渡 | P1 | APP、SB | T-Motion |
| 会话面板 | 160ms 位移+淡入 | 无 | 缺 | P1 | RR | T-Motion |
| 发送中 spinner | 800ms；reduce 2400ms | 无 | 缺 | P1 | CMP | T-State + T-Motion |
| 菜单进入/退出 | opacity，enter/dismiss 变量（约 120/100ms） | 瞬切 | 缺淡入 | P2 | POP | T-Motion |
| 品牌扫光 | 无（状态用 `label-deep-diving`） | 1.6s 共享时钟 | 刻意差异 | — | TOK | 保留（签名层） |
| 复制回显 | 无 | 1s 隐藏动画 | 刻意差异 | — | MessageActions | 保留 |

### 1.7 布局栅格 / 断点

| token | DSH | mini 现值 | 差距 | 优先级 | 落点 | 验收 |
|---|---|---|---|---|---|---|
| 侧栏宽 | 280 | 240 | 差 40 | P0 | APP、SB | T-Geo |
| 列结构 | 280 + 中栏 + 右栏（0–640，面板 300–360） | 240 + 主列 + 320 | 结构不同 | P0 | APP | T-Geo |
| 顶部 header | 40（`10 28 0 20`）+ 标题 30 + 会话头 76 | 侧栏 33 / 状态行 18 + tab | 无独立会话头 | P1 | SH、SB | T-Geo |
| composer 最大宽 | `--dsh-composer-card-max-width`（hero 774） | 无（1440 下 1136） | 缺上限 | P1 | CMP | T-Geo |
| 内容侧 clearance | 16（底 4） | `p-4` | 一致 | — | CV | T-Geo |
| 右栏模式 | dock ≥300 / overlay 280 | 固定 320，<1000 绝对定位 | 语义不同 | P2 | APP、RR | T-Geo |
| 断点 | 720 收侧栏（抽屉 280） | <720 收，720 仍 240 | 行为差 | P1 | APP、SB | T-Screen（720） |
| 窄屏 460 | 单列、composer 充满、无横向滚动 | 未定义 | 缺场景 | P1 | APP、CMP | T-Screen（460） |
| 设置形态 | 全页 settings（inferred） | 560 浮窗，`max-h 80vh` | 形态不同 | P1 | SET、APP、DLG | T-Screen |

---

## 2. 组件级

### 2.1 按钮基元（BTN，扩展为 `variant + size + tone`）

| 变体 | 尺寸 | default | hover | active | focus-visible | disabled | loading |
|---|---|---|---|---|---|---|---|
| primary（中性反色） | md 36 / sm 28 | 深：底 `#f9fafb`、字 `#0f1115`；浅：底 `#0f1115`、字 `#f9fafb`；radius 12（md）/8（sm）；padding `0 14`（sm `0 10`）；14/22（sm 12/18） | 深 `#ebeef2`；浅 `#43454a` | `interactive-active` 叠加（深 `.14` 白 / 浅 `.10` 蓝灰） | `2px` ring + `1px` offset（ring 用 `label-tertiary`） | opacity .4，无 hover | 左侧 16px spinner（800ms）+ 文案不变、宽度不跳 |
| secondary / outline | md 36 / sm 28 | 透明底 + `inset 0 0 0 .5px border-l3` + `label-primary` | `interactive-hover` 底 | 同 hover + inset 边升 l4 | 同上 | opacity .4 | 同 primary |
| ghost | md 36 / sm 28 | 透明底 + `label-secondary` | `interactive-hover` 底 + `label-primary` | `interactive-active` 底 | 同上 | opacity .4 | 同 primary |
| icon（方形/圆形） | 32 / 24（dense） | 32×32；方形 radius 8（DSH 工具按钮为 radius md 12，方形图标按钮建议 8）；圆形 `9999`；图标 16；`label-tertiary` | `interactive-hover` 底 + `label-primary` | `interactive-active` + 保持高亮底 | 同上 | opacity .4，无 hover | `aria-busy` + spinner 替换图标，尺寸不变 |

对齐差异：mini 现为 `h-8 w-8 rounded`（radius 4）+ `hover:bg-surface-hover`；缺 size/variant、缺 active 档、primary 用 `opacity-90` 顶替 hover。验收：T-State + T-Geo（32/24）+ T-Radius。

### 2.2 输入卡（CMP）

| 部位 / 状态 | DSH 值 | mini 现值 | 对齐要求 |
|---|---|---|---|
| 卡 default | radius 28、底 `#2c2c2e`/`#fff`、`border:0`、`elevation-soft`、`padding-top 8`、`gap 12` | radius 8、底 `#0a0a0a`、1px 边、无阴影、`pt-2 gap-3` | 改 radius/底/发丝/soft 阴影；内距保持 |
| 卡 focus-within | 描边由 l2 → l4（发丝加亮），不加外环 | 无变化（仅输入框自身 focus） | 加 `:focus-within` 发丝升档；不得出现双环 |
| 卡 hover | 不改变卡面（仅内部按钮 hover） | 无 | 保持无 hover 变化 |
| 输入区 | 14/24、`4 8 0 14`、min-h 36、placeholder `label-caption` | 14/20、`4 8 0 14`、36、placeholder `fg-muted` | 行高/占位色对齐 |
| chip（模型/权限/模式） | h 28、13/20、radius 8、右侧 12px chevron、default `label-secondary`、hover `interactive-hover`、active 底 `ghost-active-fill` | h 28、13/19.5、radius 4、chevron 内联 12、hover `surface-hover` | radius/行高；active 档 |
| 发送/停止 | 32 圆、底色 `#7aaaff`（深）/`#4176e6`（浅）、图标白、hover 反转、disabled `.4`、loading spinner 800ms | 32 圆、透明底、`text-fg`、hover `surface-hover` | 加 `action-fill`；loading 态 |
| 底行 | `4 8 8`、gap 12 | `4 8 8`、gap 8 | gap 12 |
| 统计行 | 12/20、`label-tertiary`、`tabular-nums`、`1 8` | 12/16、`fg-muted` | 行高/色档；环状指示器 P2 另做 |
| 错误态 | 输入卡上方行内错误行（`error`，13/20），卡不移位 | 卡上方整宽红框 + 卡内 `composer-error` | 见 §2.10 |
| 审批态 | 卡上方独立 warn 卡（radius 20、lv2、warn 描边 + 色条），输入卡保持可聚焦但禁用发送 | 琥珀卡替换整个输入卡 | 见 §2.10 |

### 2.3 工具卡 / 工具行（TR、PR）

| 状态 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| 行 default | 24px、图标 16 + 右距 6、标题 13/24、`label-tertiary` | 24px、图标 16 + gap 8、14/24、`fg-secondary` | 标题 13、间距 6、色降一档 |
| 行 hover | 仅文字升 `label-secondary`，无底色 | 文字升 `fg`，无底色 | 对齐（不引入底色，避免与"可展开"暗示冲突） |
| 行 focus-visible | 2px ring + 1px offset | 全局 focus ring | 保持 |
| 行 expanded | 标题升 `label-primary`；展开体在行下，缩进 24 | 有展开体，无标题升档 | 加 expanded 标题色 |
| 展开体 | 卡：radius 16、发丝 l1、`4 0 4 4`、IN/OUT 双栏上限 150/260、代码 11/19 | 纯文本 `ml-6 py-1 pl-1`，无卡 | 包卡 + 圆角/描边；双栏作为 P1 |
| 错误 | 行保持结构，摘要红字 13/20（`error`） | 红字标题 + 整宽横幅另起 | 行内红字，见 §2.10 |
| loading | `StateDot` spinner `--dsh-state-dot-stroke`、800ms | 扫光文本 | 行内 spinner 16px + 文本保留 |

### 2.4 会话行（SB）

| 状态 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| default | 32px、radius 12、14/20、`label-primary`、`0 8`（起始 9） | `32px`、radius 12、14/20、`label-primary`、`0 8`（起始 9）、`gap 0` | —（已对齐） |
| hover | `interactive-hover` 底（radius 12），标题保持 `label-primary` | `interactive-hover` 底（radius 12），标题保持 `label-primary` | —（已对齐） |
| active/current | `interactive-bg-active` 底 + `label-primary` | `interactive-hover` 底（同 hover）+ 左缘 2px 品牌色条 | 用 active 档 |
| focus-visible | 2px ring inset（行内不溢出） | 全局 2px ring、`outline-offset:1px` | 改为 `outline-offset:-2px` |
| menu（时间↔菜单同槽） | hover/focus 时菜单替换时间，100ms；触屏常显 | hover/focus 时间淡出、菜单淡入（100ms）；触屏未常显 | 补 `@media (hover:none)` 常显 |
| 分组标题 | 13/20、`label-caption`、`6 6` | 12/18 500、`label-secondary`、`0 6`（组头 24 高，含 16 高计数徽标） | 13/20 + caption |
| 空列表 | 无（有会话历史） | `暂无会话` / `正在加载会话…`（12/16、`fg-muted`，暗色实测 `rgb(173,178,184)`） | 保持，签名层可加插画 |

### 2.5 侧栏（SB + APP）

| 项 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| 宽 | 280 | 240（`--sidebar-width`） | 280（T-Geo ±1） |
| 底/描边 | `#1b1b1c` / `#f9fafb`；右侧无硬线（靠色差） | `bg-sidebar`（深 `#1b1b1c` / 浅 `#f3f3f4`）；右侧无硬线 | 浅色底改 `#f9fafb` |
| 容器内距 | `6 8` | `6 8` | —（已对齐） |
| 顶部品牌区 | 18px + 品牌图标 + 折叠按钮 | 品牌行 24 高（图标 20 + wordmark 13/20 650）；无折叠按钮，区块头另带 28×28 图标钮 | 见 §4 wordmark |
| 新建会话 | `38px`、radius 12、`8 12`、14/22 500、`button-elevated-fill` + 0.5px l3 | `38px`、radius 12、`8 12`、14/22 500、`button-elevated-fill` + 0.5px l3；hover `button-floating-hover` | —（已对齐） |
| 底部账户/设置 | 40px 行 + 菜单 | `.profile` 行（r12、`6 9`、名 14/20 500 + 说明 12/18 + 12px 箭头），设置入口在 profile 菜单内 | 保持，hover/active 对齐 |
| 窄屏 | 720 收为抽屉（280），遮罩 `mask`，300ms | 720 为 fixed 覆盖层（240）、无遮罩；600 时 `clampLayout` 把栏宽夹到 200，并出 `sidebar-backdrop`（`rgba(0,0,0,0.4)`，`fixed inset-0`，仅 <720 且抽屉展开时） | 断点 720 + 300ms + 遮罩 |

> **行高/半径的区别**：旧文写的 `28px / radius 8` 是 `ui-session-panel` 的**通用 panel 行**（会话面板内的列表行），
> 不是左栏这两处。按官方包：左栏会话行是 `ui-workspace` 的 `.sessionRow{height:32px;border-radius:var(--dsw-radius-md)}`，
> 标题 `.title{font-size:14px;line-height:20px}`（即 32 / r12 / 14–20）；新建会话按钮是 `.newSession{height:38px;border-radius:var(--dsw-radius-md)}`（即 38 / r12）。

### 2.6 右栏（RR + APP）

| 项 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| dock 宽 | 300–360（面板宽），挤占中栏 | 固定 320 | 320 保持，宽度语义补 `dock` |
| overlay 宽 | 280，`elevation-panel` | <1000 绝对定位 320，`shadow-xl` | 280 + panel 阴影 |
| header/tab | 76px 会话头内 tab，13/20，active `label-primary` + 2px 底线 | tab 行 12px，`pb-1` 边框 | 字号 13/20；active 底线 2px |
| 进入/退出 | 160ms 位移+淡入 | 无 | 160ms |
| 空态 | 轻量说明 + 图标 | `right-rail-empty` 12px | 12/18 + caption |

### 2.7 菜单 / Popover（POP）

| 状态 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| 面板 | radius 16（compact 12）、`elevation-prominent`、`menu-fill` 半透明 + `blur(40px) saturate(150%)`、padding 4 | radius 8、`border-line`、实色 `surface-raised`、`p-1`、`shadow-xl` | radius 16 + 发丝 + 毛玻璃 |
| 行 | min-h 34、`6 8`、13/20、`label-secondary` | 行 `px-2 py-1`、12px、`fg-secondary` | 行高 34、13/20 |
| hover / active | hover `interactive-hover`；active `interactive-active`；选中 `ghost-active-fill` | hover `surface-hover` | 补 active/选中 |
| 分组与分隔 | 分隔 0.5px `border-l2` + `4 0` | 1px `border-line` | 0.5px |
| 进入/退出 | opacity 100–160ms | 瞬时 | 淡入 120ms |
| 键盘 | 上下键、Home/End、Esc、typeahead | 部分支持 | 保持并补齐 |

### 2.8 浮窗 / Dialog（DLG、SET）

| 状态 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| 面板 | 宽 380（设置类可更宽）、radius 28、`elevation-prominent`、底 `layer-1`、`border:0` | 560、radius 8、1px 边、`shadow-2xl` | radius 28 + 发丝；宽度按内容类型定 |
| header | `22 24 12`、标题 16/24/500、关闭 icon 24 | `p-4`、标题 14/20、关闭 24 | 头内距/字号 |
| body | 24 padding 底；分组间距 20 | `space-y-4`（16） | 20 |
| 遮罩 | `mask`（浅色 .24） | `black/50` | 浅色改 .24 |
| 焦点 | 初始焦点首控件、Tab 循环、Esc 关闭、关闭后归还触发器 | 已实现 | 保持；radius 改动不得破坏 ring |
| 移动端 | 全宽减 24、底部抽屉（inferred） | `calc(100vw-32px)` 居中 | 460 下改底部抽屉（P1） |

### 2.9 空态（NSP、CV）

| 项 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|
| 布局 | 垂直居中：品牌语 + 版本 chip + 工作区/模式 chips + 大卡 | 左上 14px 一句提示 + 底部卡 | hero 居中；卡上限 774 |
| 品牌语 | 24/32，`label-primary` | 无 | 见 §4（签名层可定制文案） |
| chip | h 28、13/20、radius 8、发丝 l3 + 半透明底 | 无 | 新增工作区/模式 chip |
| 引导动作 | 选工作区（必填）、选模型 | 无 | 未选工作区时卡内 primary 为"选择工作区" |
| 窄屏 | 左右 24、卡满宽 | `p-4` | 24 |

### 2.10 错误 / 审批 / 加载

| 组件 | 状态 | DSH | mini 现值 | 对齐要求 |
|---|---|---|---|---|
| 错误（工具级） | default | 行内红字摘要 13/20，行结构不变 | 整宽红框横幅 + 重试按钮 | 改为行内 `error` 摘要；重试放行尾 |
| 错误（协议级） | banner | 无对应（DSH 用 toast） | `error-row` 红框 | 保留横幅，但改 `error` 色 + 12/18 + radius 8 |
| 审批 | default | warn 卡浮在 composer 上方：radius 20、`shadow-lv2`、warn 描边 + 左侧 2px 色条、`8 / 12 16 / 12 16 0`、标题 15/24、正文 13/18 | 琥珀卡**替换**输入卡：radius 8、`p-3`、按钮行 `mt-2` | 改为浮卡；输入卡保留；按钮用 sm 尺寸（28 / 12/18 / radius 8） |
| 审批 | 倒计时 | 有（warn 文本） | `approval-timer` | 保留，色用 `warn` |
| 审批 | 危险操作 | 保留（allow/deny 双按钮，primary 中性、deny 危险色） | 允许/拒绝 | deny 用 `error` 文本 + outline，不用实心红 |
| 加载（首屏） | skeleton `rgba(...)` 行，尺寸同真实行 | 无 | 无 | 侧栏 3 行 + 画布 1 段骨架；不得改变最终布局 |
| 加载（发送中） | 状态行 shimmer + 停止按钮 | 文字 + 扫光 + 停止 | 已接近 | 保留扫光；补 spinner 800ms |
| 加载（会话切换） | 160ms 面板过渡 | 无 | 无 | 加 160ms 淡入 |

---

## 3. 布局 / 状态迁移

### 3.1 顺序、风险、落点

| 步 | 内容 | 落点 | 风险 | 缓解 | 回滚 |
|---|---|---|---|---|---|
| S0 | 建立 token 层（颜色/圆角/间距/字阶/阴影/动效变量与 Tailwind 映射），旧名保留别名 | TOK、TW | 别名冲突导致同名类语义漂移（`rounded-lg` 8→16） | 不覆盖旧类，新增 `rounded-dsh-*`/`bg-*` 语义名，逐组件替换 | 单 commit 回退 |
| S1 | 底色/文字/描边四档 + 发丝 + soft 阴影；focus ring 不变 | TOK、TW | 对比度回归（次级文字变亮/变暗） | 跑 `tests/theme-contrast.test.ts`；`ΔE00` 脚本比对 | 回退 TOK |
| S2 | 输入卡（28/底/发丝/soft）+ 发送蓝 + chip + 统计行 | CMP、UBAR | 组合高度变化导致 E2E 几何断言失败 | 先改视觉不改内距；更新几何判据 | 回退 CMP |
| S3 | 侧栏 280 + 会话行圆角/底 + 分组标题；右侧去硬线 | SB、APP | 中栏被压缩 40px，1440 下内容宽变化 | 同步调 composer 上限；跑 1440/720 截图 | 回退 SB/APP |
| S4 | 气泡 20/24、工具行 13/24/展开卡、菜单/Popover、浮窗 | CV、TR、PR、POP、DLG | 工具卡包卡后行高/滚动变化 | 展开体用 `max-height` 不改变行高 | 分文件回退 |
| S5 | 设置全页（SET + APP 路由态） | SET、APP | 焦点陷阱/返回路径/E2E 选择器大改 | 保留 Dialog 组件给确认框；设置页新容器 | 回退到浮窗 |
| S6 | 720 断点 + 460 单列 + 右栏 dock/overlay | APP、SB、RR | 抽屉遮罩与焦点、右栏挤压中栏 | 断点用 `matchMedia` 单一来源；截图 720/460 | 回退 APP |
| S7 | 空态 hero + 错误行内 + 审批浮卡 + 骨架 | NSP、CV、CMP、TR | 空态新增交互（选工作区）牵动状态机 | 先静态 hero，再接选择动作 | 分步回退 |
| S8 | 截图验收 + 对比度/几何自动化 | 脚本、docs/verification | 无 | 见 §5 | — |

**关键风险三条**

1. **同名不同值**：`rounded-lg` 在 mini 是 8、DSH 是 16。直接改 Tailwind 会静默改变所有 `rounded-lg` 组件。必须新增语义名，不做批量替换。
2. **侧栏 280 会压缩中栏**：1440 下正文宽从 1184 降到 1144；composer 必须同时加 `max-width`，否则宽屏输入卡仍过长。
3. **设置全页化是信息架构改动**：会动焦点管理、返回键、深链与 E2E 选择器，工作量大于纯视觉，建议单独 change。

### 3.2 与现有实现的关系

- 现有 `shell/src/index.css` 已有 `--n-*` 中性阶、`--amber/red`、`--sweep-phase`、focus ring、reduced-motion；本轮**只加语义层与映射**，不删旧变量。
- `shell/tailwind.config.js` 的 `surface/line/fg` 保留为别名，新增 `bg-base/sidebar/layer-*/label-*/border-l*/action-*`。
- 断点：`App.tsx` 现为 `max-[719px]` 抽屉，改为 `max-[719px]` 保持 + 720 时收侧栏需改 `SessionSidebar` 的显示条件（与 DSH 行为一致：`<720` 抽屉，`≥720` 内联？DSH 实测 720 已收，故 mini 取 `<768` 抽屉更稳，需人裁）。

---

## 4. mini 签名层

### 4.1 允许的自由空间（只走 `--brand-*`）

| 维度 | 允许 | token | 约束 |
|---|---|---|---|
| Wordmark | 侧栏顶部 "mini harness" 字标 + 木棉图标组合；字重/字距可自定 | `--brand-wordmark-color`、`--brand-wordmark-mark` | 高度 ≤24，不改变 280 侧栏布局；对比 ≥4.5:1 |
| 空态插画 | 木棉/点阵插画，居中于 hero 上方 | `--brand-illustration-*` | 不替代"选工作区/选模型"的引导动作；插画高度 ≤160 |
| 空态文案 | 品牌语（可换 DSH 的"探索未至之境"） | `--brand-tagline-*` | ≤2 行、每行 ≤18 汉字；不承诺功能 |
| 非语义品牌色 | 木棉红系仅用于 logo/插画/扫光/选中指示点 | `--brand-kapok`、`--brand-kapok-soft`、`--brand-kapok-strong` | 不得用于错误/成功/警告/主行动；文字用品牌色时对比 ≥4.5:1 |
| 动效 | 木棉点阵呼吸/漂移（空态与 logo 局部） | `--brand-motion-duration`、`--brand-motion-ease` | 2.4–4s；`reduced-motion` 下停；不承载状态语义 |
| 声音 | 发送/完成两类提示音，默认关 | `--brand-sound-*`（仅音量/开关，不放 URL） | 时长 ≤120ms、峰值 ≤-18dBFS、错误态**不响**；仅用户显式开启 |
| 触感 | 移动端发送/完成轻振动（Web Vibration API） | — | 仅 `navigator.vibrate` 可用且用户开启；错误态不振动 |
| 图标描边 | 木棉图标可自定线宽/圆角 | `--brand-icon-stroke` | 16/24 光学尺寸不变 |

### 4.2 建议初值（待品牌确认）

```css
--brand-kapok: #c8553d;        /* 木棉红，非语义 */
--brand-kapok-soft: #f3e3de;
--brand-kapok-strong: #9e3f2d;
--brand-wordmark-color: var(--label-primary);
--brand-tagline-color: var(--label-secondary);
--brand-motion-duration: 3200ms;
--brand-motion-ease: cubic-bezier(.45, 0, .25, 1);
```

### 4.3 不得改清单（硬约束）

1. **布局几何**：侧栏 280、右栏 300–360、composer 上限、行高 24/28、命中区 ≥28 —— 不得为品牌让位。
2. **对比度**：正文 ≥4.5:1、大字 ≥3:1；品牌色不得替换 `label-*` 层级；不得用品牌色做正文。
3. **语义色**：`success/warn/error/done/action` 的色相与含义不得改；品牌红不得靠近错误红（色差 ≥ΔE00 10）。
4. **交互语义**：焦点顺序、键盘操作、禁用逻辑、确认/审批的两步语义、发送/停止状态机、`aria-*` 与 role —— 不得改。
5. **DSH 对齐 token**：§1 的 P0/P1 值不得被签名层覆盖；`--brand-*` 只能用于 §4.1 列出的位置。
6. **状态可辨识**：加载/错误/待决不能仅靠品牌动效表达；声音/触感不得成为唯一反馈。
7. **系统文案**：错误原因、审批风险说明、统计口径不得改写为品牌文案。
8. **性能**：签名动效不得新增持续 rAF；空态插画 ≤40KB；声音不预加载大文件。

---

## 5. 截图验收

### 5.1 场景矩阵（每场景深/浅各一张）

| # | 视口 | 场景 | 覆盖 | 级别 |
|---|---|---|---|---|
| 1 | 1440×900 | 空态 hero | 侧栏、hero、chip、卡、边距 | P0 |
| 2 | 1440×900 | 会话（含工具行/统计行） | 气泡、工具行、卡、统计 | P0 |
| 3 | 1440×900 | 工具卡展开 | 展开体、圆角、发丝 | P1 |
| 4 | 1440×900 | 轨迹 | 行样式、指标 | P1 |
| 5 | 1440×900 | 设置 | 浮窗/全页、表单 | P1 |
| 6 | 1440×900 | 错误（工具级 + 协议级） | 行内 vs 横幅 | P0 |
| 7 | 1440×900 | 审批待决 | warn 浮卡、按钮 | P0 |
| 8 | 1440×900 | 加载（首屏骨架 + 发送中） | skeleton、spinner | P1 |
| 9 | 720×900 | 空态 + 会话 | 侧栏收起、卡宽、断点 | P0 |
| 10 | 720×900 | 设置/菜单 | 浮层不越界、抽屉 | P1 |
| 11 | 460×900 | 空态 + 会话 | 单列、无横向滚动、底部抽屉 | P1 |
| 12 | 1364×980（桌面 computer use） | 空态 | 真实桌面渲染复核 | P2 |

### 5.2 差异阈值与判定

| 维度 | 阈值 | 判定方式 |
|---|---|---|
| 几何（T-Geo） | 1440 ±1px；720/460 ±2px | computed rect 与基线 JSON 比对 |
| 颜色（T-Color） | ΔE00 ≤2；对比度达 AA | 脚本采样 + `theme-contrast` 测试 |
| 圆角（T-Radius） | 精确相等 | computed style |
| 字号/行高（T-Type） | 字号精确、行高 ±0.5 | computed style |
| 阴影（T-Shadow） | 发丝可见、无黑晕（4px 处 ≤3/255） | 像素采样 + 目检 |
| 动效（T-Motion） | 时长 ±50ms、reduce 下无位移 | 录屏/时长读取 |
| 视觉整体 | 并排不出现"一眼不同"：底色/层级/卡片质感/密度四项任一不通过即失败 | 人审 + 代理独立复核 |

### 5.3 轮次上限与停手规则

- 每个 change 最多 **3 轮**截图循环（拍 → 改 → 再拍）。
- 第 2 轮结束仍有 **P0** 差异 → 停止循环，上报差异清单与阻塞原因（不做第 3 轮盲改）。
- 第 3 轮仍有 **P1** 差异 → 记入遗留清单，允许归档但需在 PR 说明。
- **P2** 不阻塞归档，仅在里程碑收尾统一处理。
- 每轮必须保存：场景图、computed JSON、对比结论（PASS/FAIL + 差异项编号）。

### 5.4 P0 / P1 / P2 归属

- **P0（阻塞"视觉基本一致"）**：`bg-base`、`sidebar-fill`、`input-major`、`border-l2`、`action-fill`、`radius-panel`（卡/浮窗）、发丝 + `elevation-soft`、正文 14/24、侧栏 280、1440/720 两档截图、错误/审批态。
- **P1（可感知，不阻塞归档但需登记）**：`label-caption`、`layer-1/2`、气泡 20、会话行 12、chip 8、菜单毛玻璃/radius 16、工具卡展开体 16、统计行 12/20、设置形态、460 断点、骨架。
- **P2（细节）**：`radius-xs/sm/md/lg` 语义重命名、阴影 lv1/lv3、菜单淡入、等宽 CJK 兜底、行内 code 8。

---

## 6. 与既有文档的关系

- `docs/dsh-ui-token-table-2026-12-16.md`：**不改**，作为原始对照表；本文在其上加"落点 + 验收阈值 + 组件状态 + 迁移顺序"。
- `docs/analysis-dsh-ui-token-gap-2026-12-16.md`：**不改**，截图证据仍在 `docs/verification/dsh-ui-gap-2026-12-16/`。
- 本文不新增 ADR；若后续决定"设置全页化/侧栏 280"改动 E2E 判据，需按仓库规则补 ADR 并由人裁决。
