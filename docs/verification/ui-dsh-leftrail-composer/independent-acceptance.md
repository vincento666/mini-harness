# 独立验收：左栏 / composer / 顶部标签页 dsh token 对齐

- 被验分支：`change/ui-dsh-leftrail-composer`，head `1095b3ff`（代码提交 `7780d82`，其上 `1095b3f` 只新增 `docs/verification/ui-dsh-leftrail-composer/**` 证据，12 文件 / 2577 增，无代码改动——已核）。
- 基线：`3949d19`（`integration/nightly-2026-12-18`）。
- 验收人：测试工程师（独立会话，未参与实现）；**未修改任何产品代码**，本目录只放测量脚本与证据。
- 日期：2026-12-20。环境：Linux、Chromium（Playwright `chromium_headless_shell-1255`）、1440×900 / 720×900 / 460×900 / 1364×980、`prefers-reduced-motion: reduce`。

## 0. 结论：**ISSUES**

暗色主题下三区域与 DSH 一手 token **逐项相符**（几何、字号、字重、颜色、圆角、间距均有 computed 证据）；但有 3 条不达标 / 未证明项，另 1 条标准缺失需上报：

| # | 问题 | 严重度 | 是否本次引入 |
|---|---|---|---|
| I-1 | 分组头 hover 只让**文字**变色，**折叠箭头不响应**（「文字与箭头作为整体响应」未成立） | P1 | 是（本次改写 hover 规则） |
| I-2 | 标题与首个页签的**文字左缘差 8px**，DSH 为同一条竖线（mini 只对齐了盒子，没对齐文字） | P1 | 部分（改前 10px → 改后 8px，未收敛） |
| I-3 | **浅色主题**文字色 / 徽标底与 DSH 差 ΔE00 最高 21.8（暗色为 0） | P1 | 否（label token 层既有欠账，本次只改指向） |
| I-4 | composer chip 右侧留白比 DSH 多 4px（chevron 距右 8 vs 4，文字距右 24 vs 20） | P2 | 是 |
| S-1 | 任务指定的 `docs/design/dsh-alignment-mini-signature.md` **不在被验分支**（需从 `origin/trae/agent-e0b209dd282dd40b` 取）；且其 §2.4「会话行 28/r8/13-20」与本轮判据「32/r12/14-20」冲突 | 标准 | — |

放行建议：I-1 / I-2 属「一眼不同」档（T-Screen「并排不出现一眼不同」），建议修完后再合入；I-3 建议单独立 change 收口 label token 层（暗色已达标，不影响本 change 的主诉求）；I-4 可随 I-2 一并处理。

## 1. 判据来源（一手资料）

| 代号 | 来源 | 取法 |
|---|---|---|
| **DSH-CSS** | `npm pack @deepseek-ai/dsh-client-ui-sidebar / -conversation / -primitives / -session-panel / -workspace / -theme @0.3.0-rc.2` | 直接读包内 `src/**/*.module.css` 与 `theme/package/src/styles/design-platform.css`（本次已实际拉取，见 §7） |
| **DESIGN** | `docs/design/dsh-alignment-mini-signature.md`（`origin/trae/agent-e0b209dd282dd40b`） | §0.1 阈值代号（T-Geo ±1 / T-Radius ±0 / T-Color ΔE00 ≤ 2 / T-Type 字号精确、行高 ±0.5）、§5.1 十二场景、§5.2 判定 |
| **TASK** | 本次委派文字 | 会话行 32 / r12 / 14–20；composer 与页签的字号、颜色、边距；hover 只让文字与箭头整体响应、不改底色；hover 与点击都不加下划线 |
| **MEASURED** | 本目录 `computed-dark.json` / `computed-light.json` / 截图 | 我的 Playwright 采集，选择器与期望值独立写，未复用开发方脚本 |

DSH 关键一手值（原文摘录，供复核）：

```css
/* ui-sidebar/SidebarRoot.module.css */
.root { --dsh-sidebar-inline-padding: 8px; --dsh-sidebar-row-padding: 12px;
        --dsh-sidebar-label-gap: 6px; --dsh-sidebar-paint-inset: 3px; padding: 6px var(--dsh-sidebar-inline-padding); }
.newSessionRow { gap: 6px; margin: 0 calc(var(--dsh-sidebar-paint-inset) + 1px) 6px; }
.newSession { height: 38px; padding: 8px 12px; border: .5px solid var(--dsw-alias-border-l3);
              border-radius: var(--dsw-radius-md); background: var(--dsw-alias-button-elevated-fill);
              font-size: 14px; line-height: 22px; font-weight: 500; }
.newSession:hover { background: var(--dsw-alias-button-floating-hover); }

/* ui-workspace/rows/Rows.module.css —— 会话行 */
.sessionRow { height: 32px; gap: 0; padding: 0 8px;
              padding-inline-start: calc(var(--dsh-sidebar-row-padding) - var(--dsh-sidebar-paint-inset));
              border-radius: var(--dsw-radius-md); color: var(--dsw-alias-label-primary); }
.sessionRow:hover, .sessionRow.selected { background-color: var(--dsw-alias-interactive-bg-hover); }
.sessionRow .title { font-size: 14px; line-height: 20px; margin: 0 12px 0 var(--dsh-sidebar-label-gap); }
.time { font-size: 10px; line-height: 16px; color: var(--dsw-alias-label-tertiary); }

/* ui-session-panel/SessionPanel.module.css —— 分组头 */
.head { gap: 6px; min-height: 24px; padding: 0 6px; border-radius: var(--dsw-radius-sm);
        --section-fold-opacity: 0; }
.headFoldIcon { color: var(--dsw-alias-label-tertiary); opacity: var(--section-fold-opacity); }
@media (hover: hover) {
  .head:hover:not(...) { --section-fold-opacity: 1; }   /* hover 只让箭头出现，无底色、标题不变色 */
}
.title { font: var(--dsw-font-xxs-12); font-weight: 500; color: var(--dsw-alias-label-secondary); }
.badge { min-width: 16px; height: 16px; padding: 0 5px; border-radius: 999px; font-size: 11px;
         font-weight: 500; line-height: 16px; } .badgeTotal { background: var(--dsw-alias-interactive-bg-hover); color: var(--dsw-alias-label-secondary); }
.actions { gap: 2px; }

/* ui-conversation/skeleton/InputBar.module.css —— composer */
.card { gap: 12px; padding-top: 8px; border: 0; border-radius: var(--dsw-radius-panel);
        background: var(--dsw-specific-input-major); box-shadow: var(--dsw-elevation-soft); }
.input { min-height: 36px; padding: 4px 8px 0 14px; }
.row { gap: 12px; padding: 4px 8px 8px; } .tools, .modes, .trailing { gap: 12px; }
.add { width: 32px; height: 32px; border-radius: 999px; background: var(--dsw-specific-selector);
       color: var(--dsw-alias-label-primary); } .add:hover:not(:disabled) { background: var(--dsw-alias-interactive-bg-hover-solid); }
.select { height: 28px; padding: 0 20px 0 8px; border-radius: var(--dsw-radius-sm); font-size: 13px; line-height: 20px;
          background-position: right 4px center; background-size: 12px 12px; color: var(--dsw-alias-label-secondary); }
.select:disabled { opacity: .5; }

/* ui-conversation/skeleton/ContextMeter.module.css */
.trigger { padding: 1px 8px; font-size: 12px; line-height: 20px; color: var(--dsw-alias-label-tertiary); }

/* ui-conversation/skeleton/ConversationRoot.module.css —— 顶部 */
.header { min-height: 76px; padding: 10px 28px 0 20px; border-bottom: .5px solid var(--dsw-alias-border-l3); }
.titleRow { min-height: 30px; gap: 0; } .titleCluster { gap: 10px; }
.crumb { padding: 4px 8px; border-radius: var(--dsw-radius-md); font-size: 14px; line-height: 20px;
         color: var(--dsw-alias-label-tertiary); } .crumbCurrent { font-weight: 500; color: var(--dsw-alias-label-primary); }
.tabs { margin-top: 10px; padding-left: 8px; }
.viewTabs { gap: 32px; min-height: 25px; }
.tab { min-height: 35px; margin: -10px -10px 0; padding: 10px 10px 9px; font-size: 13px; line-height: 16px;
       font-weight: 500; color: var(--dsw-alias-label-tertiary); background: transparent; }   /* 无 :hover 规则 */
.tab::after { bottom: -1px; height: 2px; border-radius: 2px; background: transparent; }
.tabActive { color: var(--dsw-alias-state-business-primary); } .tabActive::after { background: var(--dsw-alias-state-business-primary); }
.headerCorner { margin-right: -16px; }

/* theme/…/design-platform.css 解析后的颜色（暗 / 浅） */
label-primary bluish-50 #f9fafb / bluish-1000 #0f1115
label-secondary bluish-300 #cfd3d6 / bluish-700 #61666b
label-tertiary bluish-400 #adb2b8 / bluish-600 #81858c
label-caption bluish-600 #81858c / bluish-400 #adb2b8
button-elevated-fill bluish-750 #43454a / bluish-00 #ffffff
button-floating-hover bluish-800 #353638 / bluish-75 #f1f3f5
specific-selector bluish-800 #353638 / bluish-60 #f5f6f7
interactive-bg-hover-solid bluish-800 #353638 / bluish-75 #f1f3f5   （暗色与 selector 同值 → 暗色「+」hover 无可见变化，属 DSH 自身行为）
state-business-primary deepseek-400 #7aaaff / deepseek-500 #4176e6
bg-layer-2 bluish-850 #2c2c2e / bluish-00 #ffffff
specific-sidebar-fill bluish-900 #1b1b1c / bluish-50 #f9fafb
```

## 2. 门禁实测（我这边重跑，非引用开发自述）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit`（`shell/`） | 退出码 0 |
| 单测 | `npx vitest run` | **744 passed / 91 files**（首次跑有 1 条 `tests/core/kernel-diff.test.ts` 红，原因见下「环境偏差」，`UV_FROZEN=1` 复跑全绿） |
| 定向 e2e | `npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts` | **10 passed**（34.5s，串行 worker=1） |
| 独立测量 | `npx playwright test e2e/zz-independent-accept.spec.ts` | 见 §3–§6（脚本已随证据留档：`independent/measure-script.ts.txt`） |

环境偏差（非本次改动引入）：本沙箱 `uv 0.12.5` 重新解析时因 `aiohttp>=3.14.5` 被 yank 而失败，`tests/core/kernel-diff.test.ts` 会红（它 `execFileSync("uv", ["run", ...])`）。加 `UV_FROZEN=1`（走 `uv.lock`）后该用例通过、e2e 的 host/web 也能起。开发方报的「744 全绿」在锁文件下成立。

## 3. 暗色 1440 逐项对照（MEASURED vs DSH-CSS/TASK）

几何取 `getBoundingClientRect`，排版/颜色取 `getComputedStyle`；原始值见 `independent/computed-dark.json`。

### 3.1 左栏

| 项 | 判据（TASK / DSH-CSS） | 实测 | 结论 |
|---|---|---|---|
| 容器 | `padding 6px 8px`、`gap 0` | `6px 8px`、`gap 0` | PASS |
| 品牌行 | 高 24、gap 5 | `224×24`、gap 5、`padding 0 6px` | PASS |
| 新会话 | 高 38、r12、`8px 12px`、14/22 500、`button-elevated-fill #43454a` + 0.5 l3 | `216×38`、r12、`8 12`、14/22 500、`rgb(67,69,74)`、`inset 0 0 0 .5px rgba(255,255,255,.16)` | PASS |
| 新会话 hover | `button-floating-hover #353638` | `rgb(53,54,56)`（静置后再读） | PASS |
| 区块头 | `min-height 24`、`0 6px`、gap 6（28 图标撑高） | `224×28`、`0 6px`、gap 6、minH 24 | PASS |
| 区块标题 | 12/18 500 secondary | 12/18 500 `rgb(207,211,214)` | PASS |
| 区块图标钮 | 28×28 r8 secondary | `28×28`、r8、secondary | PASS |
| 分组头 | `min-height 24`、`0 6px`、r8、gap 6 | `224×24`、`0 6px`、r8、gap 6、minH 24 | PASS |
| 分组标题 | 12/18 500 secondary | 12/18 500 secondary | PASS |
| 分组计数 | 16 高、r999、11/16 500 secondary、`interactive-hover` 底 | `16.13×16`、r999、11/16 500、`rgba(255,255,255,.08)` | PASS |
| **会话行** | **高 32、r12、字号 14 / 行高 20、`label-primary`、`0 8` 起 9、gap 0** | **`208×32`、r12、14/20、`rgb(249,250,251)`、`0 8 0 9`、gap 0** | **PASS** |
| 会话行 hover / selected | `interactive-bg-hover` | `rgba(255,255,255,.08)`（hover 与 selected 同值，与 DSH 一致） | PASS |
| 会话标题 / 时间 | 14/20；时间 10/16 tertiary | 14/20 `#f9fafb`；`20×16` 10/16 `rgb(173,178,184)` | PASS |
| 底部用户行 | minH 32、r12、`6 9`、无顶部分隔线 | `224×50`（两行内容）、minH 32、r12、`6 9`、无描边 | PASS |
| 用户名 / 说明 | 14/20 500；12/18 | 14/20 500；12/18 `rgb(129,133,140)` | PASS |
| 免责声明 | mini 签名层，保留 | 10/15 | PASS（按约定不动） |

### 3.2 composer

| 项 | 判据 | 实测 | 结论 |
|---|---|---|---|
| 卡 | r28、`padding-top 8`、gap 12、`input-major #2c2c2e`、soft 阴影（含 0.5 发丝） | r28、`8 0 0`、gap 12、`rgb(44,44,46)`、`0 0 0 .5px rgba(255,255,255,.12) + 2 段柔影` | PASS |
| 输入区 | 14/24、`4 8 0 14`、minH 36 | 14/24、`4 8 0 14`、minH 36 | PASS |
| 工具行 / 左组 / 右组 | `4 8 8`、gap 12 | gap 12 / 12、行内距由卡外层承担 | PASS |
| `+` | 32 圆、`selector-fill #353638`、`label-primary` | `32×32`、r999、`rgb(53,54,56)`、`rgb(249,250,251)` | PASS |
| `+` hover | `interactive-bg-hover-solid`（暗色与 selector 同值） | hover 前后同为 `rgb(53,54,56)` | PASS（与 DSH 同行为，非缺陷） |
| chip | 高 28、r8、13/20 500、`0 8`、gap 4、secondary | `135.8/180.56/83.06 × 28`、r8、13/20 500、`0 8`、gap 4 | PASS |
| chip 内距 | DSH `padding 0 20px 0 8px` + chevron `right 4px`（文字距右 20、箭头距右 4） | 文字距右 24、箭头距右 8（`padding 0 8` + gap 4 + chev 12） | **FAIL（I-4，每块约 +4px，T-Geo ±1）** |
| 发送 | 32 圆、`action-fill #7aaaff`、白图标 | `32×32`、r50%、`rgb(122,170,255)`、`rgb(255,255,255)` | PASS |
| 统计行 | 12/20 tertiary、`1px 8px` | 12/20 `rgb(173,178,184)`、`1 8` | PASS |

### 3.3 顶部（标题条 + 页签 + 徽标）

| 项 | 判据 | 实测 | 结论 |
|---|---|---|---|
| header | minH 76、`10 28 0 20`、底 `.5px l3` | `1199×76`、`10 28 0 20`、minH 76、底 `rgba(255,255,255,.16)`（Chromium 把 0.5 折成计算值 1px，DSH 同样写 `.5px`，行为一致） | PASS |
| 标题行 / 簇间距 | minH 30、gap 10 | `1127×30`、gap 10 | PASS |
| 会话标题 | 14/20 500 primary、无字距 | 14/20 500 `rgb(249,250,251)`、`letter-spacing normal` | PASS（尺寸/颜色） |
| 标题文字左缘 | DSH `.crumb{padding:4px 8px}` → 文字距列左缘 **8px** | 标题元素 `x=261`、`padding 0` → 文字距左缘 **0px** | **FAIL（I-2）** |
| 元信息 / 等宽片段 | 12/18 tertiary、gap 4 | 12/18 `rgb(173,178,184)`、gap 4；code 12/18 | PASS |
| 模式徽标 | 24 高、`0 8`、12/18 500、r999、`bg-layer-2` | `49×24`、`0 8`、12/18 500、r999、`rgb(44,44,46)` | PASS |
| 页签行 | 高 25、gap 32、`padding-left 8`、`margin-top 10` | `1127×25` @y50、gap 32、`padding-left 8`、`margin-top 10` | PASS |
| 页签盒 | minH 35、`padding 10 10 9`、`margin -10 -10 0`、r0、13/16 500 tertiary | `46×35`、同左、r0、13/16 500 `rgb(173,178,184)` | PASS |
| 页签文字左缘 | 8（`padding-left 8` − 10 + 10） | 首签文字 `x=269`（header 内容左 261 + 8） | 与标题差 8px → **I-2** |
| 选中页签 | `state-business-primary` + `::after` 2px、`bottom -1`、r2 | `rgb(122,170,255)`；`::after h2 bg rgb(122,170,255) r2 left/right 10 bottom -1` | PASS |
| 右栏开关 | 28×28 r8 secondary、右缘距窗 12（`margin-right -16`） | `28×28` @x1400（右缘 1428，距窗 12）、r8、secondary、`margin-right -16` | PASS |

## 4. hover / 点击行为（TASK 三条 + T-State）

| 断言 | 实测（暗色，静置 320ms 后读） | 结论 |
|---|---|---|
| 页签 hover 不加底色 | `background-color: rgba(0,0,0,0)`，颜色保持 tertiary `rgb(173,178,184)`，`::after` 透明 | PASS |
| 页签 hover / 点击不加下划线 | hover、点击后 `text-decoration-line: none`；点击后仅选中项 `::after` 有 2px 蓝条（DSH `.tabActive::after`） | PASS（按 DSH 口径；字面「点击也不加下划线」与选中态下划线冲突，见 S-1 附注） |
| 会话行 hover / 点击不加下划线 | 前后均 `text-decoration-line: none`；hover 底 `rgba(255,255,255,.08)` | PASS |
| 分组头 hover 不改底色 | `.group-head` hover 前后 `rgba(0,0,0,0)` | PASS |
| **分组头 hover 文字与箭头整体响应** | 文字（`.group-name`）`rgb(207,211,214)`→`rgb(249,250,251)`；文件夹图标 `rgb(173,178,184)` **不变**；折叠箭头 `opacity:0→1` 的 DSH 机制**未实现**，且本次 fixture 下只有「未分组」组头（`group-chev` 数量 0），箭头是固定 `label-tertiary`，hover 无从响应 | **FAIL（I-1）** |
| 新会话 hover | `rgb(67,69,74)`→`rgb(53,54,56)` | PASS |
| chip hover | 底 `rgba(255,255,255,.08)`、文字保持 secondary | PASS |
| `+` hover | 与静置同值（DSH 暗色亦同） | PASS |

截图：`independent/s02-sidebar-row-hover.png`、`s02-group-head-idle.png`、`s02-group-head-hover.png`、`s02-new-session-hover.png`、`s02-more-hover.png`、`s02-tab-hover.png`。

## 5. 浅色主题（同一批区域）

暗色全对；浅色在 label 层与徽标底偏离（根因在 `shell/src/index.css` 的 `--label-*` 浅色值，本次提交未改这些值，只改了三区域指向）：

| 项 | DSH 浅色 | 实测 | ΔE00 | 结论 |
|---|---|---|---|---|
| 页签文字（label-tertiary） | `rgb(129,133,140)` #81858c | `rgb(82,82,91)` | **19.49** | FAIL（I-3） |
| 元信息 / 时间（tertiary） | 同上 | `rgb(82,82,91)` | 19.49 | FAIL（I-3） |
| chip / 区块标题（secondary） | `rgb(97,102,107)` #61666b | `rgb(63,63,70)` | **13.66** | FAIL（I-3） |
| 说明小字（caption） | `rgb(173,178,184)` | `rgb(113,113,122)` | **21.77** | FAIL（I-3） |
| 标题（primary） | `rgb(15,17,21)` | `rgb(24,24,27)` | 2.30 | 边缘（超 ≤2） |
| 模式徽标底（bg-layer-2） | `#ffffff` | `rgb(228,228,231)` | **5.79** | FAIL（I-3） |
| 侧栏底（specific-sidebar-fill） | `rgb(249,250,251)` | `rgb(243,243,244)` | 1.47 | PASS |
| 选中页签 / 发送（business-primary） | `#4176e6` | `rgb(65,118,230)` | 0.00 | PASS |
| `+` 底（specific-selector） | `rgb(245,246,247)` | `rgb(249,250,251)` | 0.81 | PASS |
| 新会话底（button-elevated-fill） | `#ffffff` | `#ffffff` | 0.00 | PASS |
| composer 卡（input-major） | `#ffffff` | `#ffffff` | 0.00 | PASS |

另：浅色下 `--interactive-hover` 为 `rgba(0,0,0,.06)`、`--label-*` 走的是 `#18181b/#3f3f46/#52525b` 一档，与 DSH 的 bluish 阶不同源。截图：`s02-sidebar-light.png`、`s02-composer-light.png`、`s02-topbar-light.png`、`s02-conv-1440-light.png`。

## 6. 十二场景覆盖（DESIGN §5.1）

| # | 视口 | 场景 | 本次证据 | 结论 |
|---|---|---|---|---|
| 1 | 1440 | 空态 hero | `s01-empty-1440-dark.png`（+ 浅色，见 §5） | 已拍 |
| 2 | 1440 | 会话（工具行/统计行） | `s02-conv-1440-dark.png`、三区域裁图 | 已拍，三区域逐项见 §3 |
| 3 | 1440 | 工具卡展开 | `s03-tool-expanded-1440-dark.png` | 已拍（不在三区域判据内） |
| 4 | 1440 | 轨迹 | `s04-trajectory-1440-dark.png`、`s04-events-tab-1440-dark.png` | 已拍 |
| 5 | 1440 | 设置 | `s05-settings-1440-dark.png` | 已拍 |
| 6 | 1440 | 错误（工具级） | `s06-failure-1440-dark.png` | 已拍 |
| 7 | 1440 | 审批待决 | `s07-approval-1440-dark.png` | 已拍 |
| 8 | 1440 | 发送中 | `s08-running-1440-dark.png`、`running.json` | 已拍 |
| 9 | 720 | 会话 | `s09-conv-720-dark.png` | 已拍 |
| 10 | 720 | 设置/菜单 | **未取到**：@720 打开设置浮窗的用例两次都没落到目标会话（`session-item-*` 20s 内不可见），登记为覆盖缺口；该浮层不在本次三区域改动内 | 缺口 |
| 11 | 460 | 会话 | `s11-conv-460-dark.png`（抽屉已收、单列、无横向滚动；截图时画布仍在「正在同步…」，正文为空，仅作了布局复核） | 已拍（见下方观察） |
| 12 | 1364×980 | 会话 | `s12-conv-1364x980-dark.png` | 已拍 |

三区域判据只在 #1/#2/#9/#11/#12 上有意义；#3–#8 只作整体观感复核（并排未见「一眼不同」）。

**#11 的一条观察（未判定为回归）**：460×900 下 composer 卡贴底，卡下方统计行在视口内不可见（截图 `s11-conv-460-dark.png` 底部）。本次改动把统计行内距从 `4px 8px 0` 改成 `1px 8px`（更矮 2px），方向上不会导致裁切；未做改前对照，故只登记，建议 460 断点另设场次复核。

## 7. 问题单

### I-1（P1）分组头 hover：箭头不响应

- 现象：hover 组头，标题由 secondary 提亮到 primary，文件夹图标与折叠箭头颜色不变；DSH 的手感是「箭头随 hover 出现」（`.head:hover { --section-fold-opacity: 1 }`，箭头色固定 tertiary，标题不变色）。
- 证据：`independent/computed-dark.json` → `hover.groupIdle.*` / `hover.groupHover.*`；`s02-group-head-idle.png` vs `s02-group-head-hover.png`。
  - `groupIdle.name.color = rgb(207,211,214)` → `groupHover.name.color = rgb(249,250,251)`
  - `groupIdle.icon.color = rgb(173,178,184)` → `groupHover.icon.color = rgb(173,178,184)`（无变化）
  - `hover.groupIdle.chev = {missing:true}`、`groupChevPresence.count = 0`（当前 fixture 只有「未分组」组）
- 代码位置：[shell.css](file:///workspace/mini-harness-bst4gy4d/shell/src/shell.css) `.group-toggle:hover { color: label-primary }`、`.group-chev { color: label-tertiary }`（固定色，不在 hover 链上）。
- 判据：TASK「hover 只让文字与箭头作为整体响应」；DSH `.head:hover` 只动箭头。
- 证据强度：文字/图标/底色为 **measured**；「带 chev 的分组头」为 **measured 缺失 + CSS inferred**（沙箱 fixture 造不出命名工作区分组，`new-workspace` 面板在 e2e 环境未能建组）。
- 建议：hover 时让 `.group-chev`（以及 `.group-icon`，若按 DSH 则只动箭头）跟随 `.group-toggle` 的色；或按 DSH 改成「箭头默认隐形、hover/折叠时出现」。**两种读法请人裁决**（TASK 说「文字与箭头整体响应」，DSH 是「只箭头出现」）。

### I-2（P1）标题与页签文字左缘差 8px

- 现象：`开始`（标题）文字起于 x=261，首个页签`对话`文字起于 x=269，并排可见错位 8px；DSH 两者都在内容左缘 +8（`.crumb padding:4px 8px`；`.tabs padding-left:8px` + `.tab margin-left:-10px/padding-left:10px`）。
- 证据：`computed-dark.json` → `topbar.title.rect.x = 261`、`topbar.title.style.padding-left = 0px`、`topbar.tabs.rect.x = 261` + `tabs.style.padding-left = 8px`、`activeTab.rect.x = 259` + `tab.style.padding-left = 10px`；截图 `s02-topbar-dark.png`。
- 现有 e2e 判据只钉盒子：`v6-layout.spec.ts:160` 断言 `tabsBox.x ≈ titleBox.x - 2`，因此「同一条竖线」这句没有被钉在文字上 → 判据缺口。
- 建议：给 `.session-title` 加 `padding: 4px 8px`（对齐 `.crumb`）或把标题行左内距 +8 同时把页签行内距归零；并把 e2e 判据改成量**文字左缘**（可用 Range 取首字符 rect）。

### I-3（P1）浅色主题文字色与徽标底偏离 DSH（本次未引入）

- 数值见 §5（ΔE00 5.79–21.77，阈值 ≤2）。
- 根因：[index.css](file:///workspace/mini-harness-bst4gy4d/shell/src/index.css) 的浅色 `--label-*` / `--layer-2` 不是 DSH 的 bluish 阶；本次提交只把三区域指向语义 token，指向本身正确。
- 建议：单独立 change 收口浅色 label 层（design §1.1 已列为 P1 欠账），不要塞回本 change。

### I-4（P2）chip 右侧内距比 DSH 多 4px

- 现象：DSH `.select` 是 `padding: 0 20px 0 8px` 且 chevron 用背景图定位在 `right 4px`（文字距右 20、箭头距右 4）；mini 用行内 chevron：`padding 0 8` + `gap 4` + `chev 12` → 文字距右 24、箭头距右 8，chip 总宽比 DSH 多 4px（`workspaceChip 135.8`、`permissionChip 180.56`、`modelChip 83.06`）。
- 证据：`computed-dark.json` → `composer.*Chip.style.padding-right = 8px`、`gap=4px`、`chipChev.rect.w = 12`；DSH-CSS 原文见 §1。
- 建议：chip `padding-right` 改 4（或用 `margin-right:-4px` 抵掉 gap），使箭头距右 4、总宽与 DSH 一致。

### S-1 标准缺失 / 冲突（需上报）

1. 任务指定的 `docs/design/dsh-alignment-mini-signature.md` **不在被验分支**：`docs/design/` 下只有 `0001-harness-self-evolution-loop.md`。本报告用的是 `origin/trae/agent-e0b209dd282dd40b` 里的同名文件（与 `alignment.md` 的 M-DOC 出处一致）。建议后续把该文档随 change 一起落到分支，否则验收输入依赖一个游离分支。
2. 该文档 §2.5「新建会话实测为 28 高、radius 8」与官方包 `.newSession{height:38px;radius md}` 冲突；本次按官方包实现（38/r12），与 §2.5 描述不符——以一手 CSS 为准，登记备查。
3. TASK 的「hover 与点击都不加下划线」与 DSH `.tabActive::after`（选中页签 2px 下划线）字面冲突；本报告按「点击不产生文字下划线、选中态保留 DSH 下划线」判 PASS，请确认口径。
4. TASK「hover 只让文字与箭头作为整体响应」与 DSH（只让箭头出现、文字不变色）也不同源；I-1 的判法以 TASK 为准，两种口径请人裁决。

## 8. 复现

```bash
# 在 shell/ 下
npm ci
npx tsc --noEmit
npx vitest run                      # 本沙箱若 uv 解析红：UV_FROZEN=1 npx vitest run
UV_FROZEN=1 npx playwright test e2e/composer.spec.ts e2e/v14-shell-polish.spec.ts e2e/v6-layout.spec.ts
# 独立测量（脚本见 independent/measure-script.ts.txt，放回 shell/e2e/ 后跑）
UV_FROZEN=1 npx playwright test e2e/zz-independent-accept.spec.ts
```

## 9. 证据清单

- `independent/computed-dark.json`：暗色三区域 + hover/点击的原始 computed style 与 rect。
- `independent/computed-light.json`：浅色三区域原始值。
- `independent/running.json`：发送中（停止键）几何。
- `independent/*.png`：见 §3–§6 各表引用。
- 开发方原证据（未采信，仅对照）：同级 `before/`、`after/`、`alignment.md`。
