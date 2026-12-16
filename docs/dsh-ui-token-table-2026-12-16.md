# DSH × mini-harness shell：完整视觉 token 对照表（可直接复制）

> 来源：`@deepseek-ai/dsh@0.3.0-rc.2` 官方包 CSS 声明值 + 实机 computed style；shell 取 `shell/src/index.css`、`tailwind.config.js` 与实机 computed style。
> 口径：token（角色）｜dsh 深色｜dsh 浅色｜shell 深色｜shell 浅色｜差距 / 优先级。
> 标注：未写 `inferred` 的均为 measured；DSH 会话内页面（工具卡/轨迹/设置/待决）的结构性结论为 inferred。

## 0. 关键值速查（本次点名项）

| 项 | dsh 值（深 / 浅） | shell 当前值（深 / 浅） | 备注 |
|---|---|---|---|
| 主行动蓝 `button-info-fill` | `#7aaaff` (rgb 122,170,255) / `#4176e6` (rgb 65,118,230) | 无 token；发送按钮透明底 + `text-fg`（`#f5f5f5` / `#0a0a0a`） | 深色用 deepseek-400，浅色用 deepseek-500；hover 互为对方（深 `#4176e6`，浅 `#7aaaff`）；箭头/图标恒 `#ffffff` |
| 第四档文字 `label-caption` | `#81858c` (rgb 129,133,140) / `#adb2b8` (rgb 173,178,184) | 无 token；占位符与元信息复用 `--fg-muted` `#8c8c8c` / `#666666` | 浅色 caption 实际比 tertiary 更浅一档（tertiary 浅色 = `#81858c`） |
| 圆角：输入卡/浮窗 `radius-panel` | `28px` | `8px`（`rounded-lg`） | 卡与 Dialog 同用 28 |
| 圆角：用户气泡 `radius-xl` | `20px` | `12px`（`rounded-xl`） | shell 的 `rounded-xl` = 12，与 DSH 同名不同值 |
| 圆角全阶 | `xs 4 / sm 8 / md 12 / lg 16 / xl 20 / panel 28` | `4 / 6 (md) / 8 (lg) / 12 (xl)`，无 16/20/28 | 会话行 8、chip 8、行内 code 8 在 shell 里是 0 / 4 / 4 |
| 发丝线 | `0 0 0 0.5px var(--dsw-elevation-stroke-color)`（画在 box-shadow 里，组件 `border:0`，不占布局） | 实线 `border: 1px solid var(--line)`（`#2d2d2d` / `#e2e2e2`） | 描边色四档见 §1.1；输入卡重绑 `border-l2`，菜单重绑 `border-l1` |
| 柔光 `elevation-soft` | `hairline, 0 4px 16px rgba(0,0,0,.03), 0 0 24px rgba(0,0,0,.03)` | `none` | 输入卡专用 |
| 柔光 `elevation-prominent` | `hairline, 0 3px 8px rgba(0,0,0,.04), 0 0 20px rgba(0,0,0,.05)` | Dialog 用 Tailwind `shadow-2xl` | 浮窗/菜单/明细面板 |
| 柔光 `elevation-panel` | `hairline, 0 3px 8px rgba(0,0,0,.03), 0 0 16px rgba(0,0,0,.02)` | 无 | 会话面板/侧浮层 |
| 阴影三阶 | `lv1 0 2px 4px rgba(0,0,0,.05)`；`lv2 0 4px 12px rgba(0,0,0,.02), 0 2px 8px rgba(0,0,0,.04)`；`lv3 0 0 1px rgba(0,0,0,.2), 0 0 4px rgba(0,0,0,.02), 0 12px 32px rgba(0,0,0,.08)` | 无对应 token | lv2 用于审批卡，lv3 用于 toast |

## 1. 完整 token 表

### 1.1 颜色

| token（角色） | dsh 深 | dsh 浅 | shell 深 | shell 浅 | 差距 / 优先级 |
|---|---|---|---|---|---|
| `alias-bg-base` 页面底 | `#151517` | `#ffffff` | `#0a0a0a` | `#ffffff` | 深色偏纯黑，差 11 阶 / **P0** |
| `specific-sidebar-fill` 侧栏 | `#1b1b1c` | `#f9fafb` | `#0a0a0a` | `#ffffff` | shell 侧栏与画布同色 / **P0** |
| `alias-bg-layer-1` | `#232324` | `#ffffff` | `--surface-raised #171717` | `#f5f5f5` | 少一档 / P1 |
| `alias-bg-layer-2` | `#2c2c2e` | `#ffffff` | 无 | 无 | 缺 / P1 |
| `alias-bg-layer-3` | `#353638` | `#ffffff` | 无 | 无 | 缺 / P1 |
| `specific-input-major` 输入卡底 | `#2c2c2e` | `#ffffff` | `#0a0a0a` | `#ffffff` | 深色缺"抬起" / **P0** |
| `specific-bubble` 用户气泡 | `#2c2c2e` | `#edf3fe`（deepseek-50） | `#171717` | `#f5f5f5` | 浅色应淡蓝 / P1 |
| `alias-label-primary` 主文字 | `#f9fafb` | `#0f1115` | `#f5f5f5` | `#0a0a0a` | 轻微 / P2 |
| `alias-label-secondary` 次级 | `#cfd3d6` | `#61666b` | `#a3a3a3` | `#525252` | shell 偏暗 / P1 |
| `alias-label-tertiary` 三级 | `#adb2b8` | `#81858c` | `#8c8c8c` | `#666666` | 缺蓝调、偏暗 / P1 |
| `alias-label-caption` 第四档 | `#81858c` | `#adb2b8` | 无（复用 `#8c8c8c`） | 无（复用 `#666666`） | **缺第四档** / P1 |
| `alias-border-l1` | `rgba(255,255,255,.06)` | `rgba(0,0,0,.04)` | 无 | 无 | 缺 / P1 |
| `alias-border-l2` | `rgba(255,255,255,.12)` | `rgba(0,0,0,.10)` | `--line #2d2d2d` | `#e2e2e2` | 实色 vs 半透明 / **P0** |
| `alias-border-l3` | `rgba(255,255,255,.16)` | `rgba(0,0,0,.12)` | `--line-strong #404040` | `#d4d4d4` | 实色 vs 半透明 / P1 |
| `alias-border-l4` | `rgba(255,255,255,.20)` | `rgba(0,0,0,.16)` | 无 | 无 | 缺 / P1 |
| `alias-interactive-bg-hover` | `rgba(255,255,255,.08)` | `rgba(38,49,72,.06)` | `#1f1f1f` | `#f0f0f0` | 语义近、透明度不同 / P1 |
| `alias-button-info-fill` 主行动 | `#7aaaff` | `#4176e6` | 无 | 无 | **缺** / **P0** |
| `alias-button-info-hover` | `#4176e6` | `#7aaaff` | 无 | 无 | 缺 / P1 |
| `alias-state-success-primary` | `#22c55e` | `#22c55e` | Tailwind emerald | 同 | 接近 / P2 |
| `alias-state-warn-primary` | `#f59e0b` | `#f59e0b` | 文本 `amber-300 #fcd34d`、边 `amber-900 #78350f` | 同 | 未语义化 / P1 |
| `alias-state-error-primary` | `#f25a5a`（red-400） | `#ec1313`（red-600） | 文本 `red-300 #fca5a5`、边 `red-900` | 同 | 深色偏亮 / P1 |
| `alias-state-done-primary` | `#a78bfa`（violet-400） | `#7c3aed`（violet-600） | 无 | 无 | 缺 / P2 |
| `specific-menu` 菜单面 | `rgba(48,49,54,.64)` | `rgba(252,253,254,.70)` | 实色 `#0a0a0a` | 实色 `#ffffff` | 缺半透明+模糊 / P1 |
| 菜单模糊 | `blur(40px) saturate(150%)` | 同 | 无 | 无 | 缺 / P2 |
| `alias-bg-mask-1` 遮罩 | `rgba(0,0,0,.50)` | `rgba(0,0,0,.24)` | `rgba(0,0,0,.50)` | 同 | 一致 / — |

### 1.2 字体 / 字号 / 行高

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| 正文字体栈 | `-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Helvetica Neue", Helvetica, Arial, sans-serif` | 同栈但多 `"SF Pro Text"` | mac 上字宽略窄 / P2 |
| 等宽字体栈 | `"SF Mono", "JetBrains Mono", "Fira Code", Consolas, "Liberation Mono", Menlo, Courier, "PingFang SC", "Microsoft YaHei"` | Tailwind `font-mono` 默认（无 CJK 兜底） | Windows CJK 掉宋体 / P2 |
| 正文 | `14px / 24px` | `14px / 20px` | 行高差 4 / **P0** |
| 次级 | `13px / 20px` | `13px / 19.5px` | 行高非整 / P1 |
| 小字 | `12px / 18px` | `12px / 16px` | 紧 2 / P1 |
| 浮窗标题 | `16px / 24px / 500` | `14px / 20px / 500` | 小一档 / P2 |
| Markdown H1 | `21px / 30px / 700` | `18px / 28px / 600` | 层级压缩 / P1 |
| Markdown H2 | `19px / 28px / 700` | `18px / 28px / 600` | 同上 / P1 |
| Markdown H3 | `18px / 26px / 700` | `14px / 20px / 600` | 与正文同号 / P1 |
| Markdown H4 | `14px / 24px / 600` | `14px / 20px / 600` | 行高差 4 / P2 |
| 行内 code | `0.875em`、`12/19`、`radius 8`、`0.5px` 边、`padding 0 5px` | `12px`、`16`、`radius 4`、`0.5px`、`padding 0 5px` | 圆角/行高 / P2 |
| 代码块 | `11px / 19px` | `12px / 16px` | 字号/行高 / P2 |
| 工具行标题 | `13px / 24px` | `14px / 24px` | 大 1px / P1 |
| 统计行 | `12px / 20px` | `12px / 16px` | 行高差 4 / P1 |
| 会话行 | `13px / 20px` | `13px / 19.5px` | 近似 / P2 |

### 1.3 间距

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| 输入卡上内距 / 纵向 gap | `8px` / `12px` | `8px` / `12px` | 一致 / — |
| 输入框内距 / 最小高 | `4px 8px 0 14px` / `36px` | `4px 8px 0 14px` / `36px` | 一致 / — |
| 卡内底行 | `padding 4px 8px 8px`、`gap 12px` | `padding 4px 8px 8px`、`gap 8px` | gap 差 4 / P2 |
| 卡下统计行 | `padding 1px 8px`、行高 20 | `padding 1px 8px`、行高 16 | 行高 / P1 |
| 侧栏容器 | `padding 6px 8px`（另 18px 品牌区） | 无统一内距（header `4px 8px`） | 无统一内距 / P1 |
| 会话行 | `padding 0 6px`、`gap 8px`、`min-height 28px` | `min-height 28px`、`gap 8px`、`px 6` | 一致 / — |
| 过程行 | 行高 24、图标 16、图标右距 6 | 行高 24、图标 16、gap 8 | 6 vs 8 / P2 |
| Markdown 段落 | `margin 16px 0` | `margin 16px 0` | 一致 / — |
| 列表 | `margin 16px 0`、`padding-left 18px`、`li+li 6px`、嵌套 4px | `my 8px`、`padding-left 20px` | 未对齐 / P1 |
| 引用 / 分隔线 | `border-left 2px` + `padding-left 14px`；`hr 0.5px / 32px` | `2px` + `12px`；`hr 1px / 16px` | 未对齐 / P1 |
| 浮窗头 / 卡底 | `padding 22px 24px 12px` / `0 0 24px` | `p-4`（16px 四边） | 偏紧 / P1 |

### 1.4 圆角

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| `radius-xs` | `4px` | `rounded 4px` | 一致 / — |
| `radius-sm` | `8px` | `rounded-sm 2px` / 实际常用 `rounded 4px` | 同名不同值 / P1 |
| `radius-md` | `12px` | `rounded-md 6px` | 同名不同值 / P1 |
| `radius-lg` | `16px` | `rounded-lg 8px` | 同名不同值 / P1 |
| `radius-xl` | `20px` | `rounded-xl 12px` | 同名不同值 / P1 |
| `radius-panel` | `28px` | 无（卡/浮窗用 8） | 缺 / **P0** |
| 输入卡 | `28px` | `8px` | **P0** |
| 浮窗 | `28px` | `8px` | **P0** |
| 用户气泡 | `20px` | `12px` | P1 |
| 会话行 | `8px` | `0px` | P1 |
| chip（模型/权限） | `8px` | `4px` | P1 |
| 菜单/明细面板 | `16px` | `4px` / `8px` | P1 |
| 行内 code | `8px` | `4px` | P2 |

### 1.5 阴影 / 边框

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| 发丝描边 | `0 0 0 0.5px var(--dsw-elevation-stroke-color)`（`border:0`） | `1px solid var(--line)` | 质感不同 / **P0** |
| 描边色（输入卡重绑） | `alias-border-l2` | 无重绑机制 | 缺 / P1 |
| `elevation-soft` | `hairline, 0 4px 16px rgba(0,0,0,.03), 0 0 24px rgba(0,0,0,.03)` | `none` | 缺浮起感 / **P0** |
| `elevation-prominent` | `hairline, 0 3px 8px rgba(0,0,0,.04), 0 0 20px rgba(0,0,0,.05)` | `shadow-2xl` | 强度近似、缺发丝 / P1 |
| `elevation-panel` | `hairline, 0 3px 8px rgba(0,0,0,.03), 0 0 16px rgba(0,0,0,.02)` | 无 | 缺 / P1 |
| `shadow-lv1` | `0 2px 4px rgba(0,0,0,.05)` | 无 | 缺 / P2 |
| `shadow-lv2` | `0 4px 12px rgba(0,0,0,.02), 0 2px 8px rgba(0,0,0,.04)` | 无 | 缺 / P1 |
| `shadow-lv3` | `0 0 1px rgba(0,0,0,.2), 0 0 4px rgba(0,0,0,.02), 0 12px 32px rgba(0,0,0,.08)` | 无 | 缺 / P2 |

### 1.6 动效

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| `duration-fast` | `100ms` | 无（散落 150ms） | 缺 token / P1 |
| `duration-base` | `200ms` | 无 | 缺 / P1 |
| `duration-slow` | `300ms` | 无 | 缺 / P1 |
| `ease-standard` | `cubic-bezier(0.4, 0, 0.2, 1)` | Tailwind 默认同曲线 | 一致 / — |
| 侧栏/抽屉 | `300ms` 位移 | 瞬时切换（无过渡） | 缺过渡 / P1 |
| 会话面板入场 | `160ms` 位移+淡入 | 无对应面板 | — |
| 发送中 spinner | `800ms linear`，reduce 下 `2400ms` | 无 | 缺 / P1 |
| 会话行 hover | `color 100ms` | `invisible` 瞬切 | 接近 / P2 |
| 品牌扫光 | DSH 无（用 `label-deep-diving` 色） | `1.6s linear infinite` 共享时钟 | 刻意差异，保留 / — |
| 复制回显 | — | `1s` 隐藏动画作计时器 | 保留 / — |

### 1.7 布局栅格

| token | dsh | shell | 差距 / 优先级 |
|---|---|---|---|
| 列结构 | 侧栏 280 + 中栏 + 右栏（0–640，面板 300–360） | 侧栏 240 + 主列；右栏 320 | 结构不同 / **P0** |
| 侧栏宽 | `280px` | `240px` | **P0** |
| 顶部 header | `40px`（`10px 28px 0 20px`）+ 标题行 30 + 会话头 76 | 侧栏 header 33 / 画布状态行 18 + tab 行 | 无独立会话头 / P1 |
| 中栏内容宽 | `--dsh-chat-content-width` + 侧 clearance 16 / 底 4 | `p-4`（16）通栏 | 接近 / P1 |
| composer 最大宽 | `--dsh-composer-card-max-width`（hero 实测 774） | 无（1440 下 1136） | 缺上限 / P1 |
| 断点 | 720 收侧栏（抽屉 280） | <720 才变抽屉，720 仍占 240 | 行为不同 / P1 |
| 设置形态 | 全页 settings（inferred） | 560px 浮窗、`max-h 80vh` | 形态不同 / P1 |
| 右栏 | 可 dock（≥300）/ overlay（280）挤占中栏 | 固定 320 覆盖，<1000 绝对定位 | 交互模型不同 / P2 |

## 2. 落地建议（token 名 → 值）

```css
/* 建议新增/改写的变量（深色; 浅色按 §1.1 对调） */
--bg-base: #151517;            /* 页面底 */
--sidebar-fill: #1b1b1c;       /* 侧栏 */
--layer-1: #232324;
--layer-2: #2c2c2e;            /* 也用作 input-major / bubble */
--layer-3: #353638;
--label-primary: #f9fafb;
--label-secondary: #cfd3d6;
--label-tertiary: #adb2b8;
--label-caption: #81858c;      /* 第四档 */
--border-l1: rgb(255 255 255 / .06);
--border-l2: rgb(255 255 255 / .12);
--border-l3: rgb(255 255 255 / .16);
--border-l4: rgb(255 255 255 / .20);
--action-fill: #7aaaff;        /* 主行动蓝 */
--action-hover: #4176e6;
--radius-xs: 4px;
--radius-sm: 8px;
--radius-md: 12px;
--radius-lg: 16px;
--radius-xl: 20px;
--radius-panel: 28px;
--hairline: 0 0 0 0.5px var(--elevation-stroke);
--elevation-soft: var(--hairline), 0 4px 16px rgb(0 0 0 / .03), 0 0 24px rgb(0 0 0 / .03);
--elevation-prominent: var(--hairline), 0 3px 8px rgb(0 0 0 / .04), 0 0 20px rgb(0 0 0 / .05);
--duration-fast: 100ms;
--duration-base: 200ms;
--duration-slow: 300ms;
--ease-standard: cubic-bezier(.4, 0, .2, 1);
```
