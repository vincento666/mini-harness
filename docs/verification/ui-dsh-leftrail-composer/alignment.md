# 左栏 / composer / 顶部标签页：DSH token 逐项对照

- 基线：`integration/nightly-2026-12-18@3949d19`（本 change 分支的父提交）。
- 取值来源：
  - **M-CSS**：DSH 0.3.0-rc.2 官方包 CSS 声明（`npm pack @deepseek-ai/dsh-client-ui-*@0.3.0-rc.2`，下列路径均为包内 `src/`）。
  - **M-SHOT**：`docs/verification/dsh-ui-gap-2026-12-16/` 的 DSH 实机截图与 `measure-2026-12-16.json`（nightly 未收录，取自 `origin/trae/agent-e0b209dd282dd40b`）。
  - **M-DOC**：`docs/design/dsh-alignment-mini-signature.md`（同上分支）的 token 表。
  - **E**：只能从字体族 / 结构推断，未取得 DSH 声明值。
- 当前值来自改前 `before/computed.json`（1440×900、暗色、reduced-motion）。
- 品牌区文字与标识按任务约定保留 mini 自己的（`--brand-*` 签名层），不换成 DSH 的 deepseek 字标；其区块几何与控件仍对齐。

## 1. 左栏

| 项 | 当前值 | DSH 目标值 | 依据 |
|---|---|---|---|
| 容器内距 | `12px 14px 10px` | `6px 8px` | M-CSS `ui-sidebar/SidebarRoot.module.css` `.root` |
| 容器纵向 gap | `10px` | `0`（段间距改由 margin/段内距给） | M-CSS `.root` 无 gap；`.newSessionRow` margin-bottom 6、section padding `4px 0 6px` |
| 品牌行高 | 26px（min-h 22） | 24px | M-CSS `.brandIdentity{height:24px}` |
| 品牌行 gap | 8px | 5px | M-CSS `.brandIdentity{gap:5px}` |
| 品牌行内距 | `2px 6px 4px` | `0 6px` | E（对齐 section 行 `0 6px`；DSH `.logoRow` 的 60px 含窗口标题条，不照搬） |
| 字标排版 | 13/20、650、-0.01em | **保留**（签名层） | M-DOC §4.1「字重/字距可自定、高度 ≤24」 |
| 新会话按钮高 | 32px | 38px | M-CSS `.newSession{height:38px}`；M-SHOT 实机 38 |
| 新会话圆角 | 9px | 12px | M-CSS `.newSession{border-radius:var(--dsw-radius-md)}` |
| 新会话内距 / gap | `0 12px` / 8 | `8px 12px` / 6 | M-CSS `.newSession{padding:8px 12px}`、`.newSessionContent{gap:6px}` |
| 新会话字号/行高/字重 | 13/20 / 500 | 14/22 / 500 | M-CSS `.newSession{font-size:14px;line-height:22px;font-weight:500}` |
| 新会话填充/描边 | `label-primary/.09` + inset l2 | `button-elevated-fill` `#43454a` + `0.5px l3` | M-CSS `.newSession{background:button-elevated-fill;border:.5px solid border-l3}`；M-SHOT 实机 `rgb(67,69,74)` |
| 新会话 hover | `label-primary/.14` | `button-floating-hover` `#353638` | M-CSS `.newSession:hover{button-floating-hover}` |
| 新会话图标色 | `label-secondary` | `label-primary` | M-CSS：svg 继承按钮 `color:label-primary` |
| 区块头高/内距/gap | 28 / `2px 4px` / 8 | `min-height 24`（28px 图标撑到 28）/ `0 6px` / 6 | M-CSS `ui-session-panel/SessionPanel.module.css` `.head{min-height:24px;padding:0 6px;gap:6px}` |
| 区块标题 | 12/18、650、primary、+0.01em | 12/18、500、secondary、0 | M-CSS `.title{font:var(--dsw-font-xxs-12);font-weight:500;color:label-secondary}` |
| 区块图标按钮 | 24×24、r4 | 28×28、r8 | M-CSS `ui-sidebar/SidebarRoot.module.css` `.iconButton{28×28;border-radius:var(--dsw-radius-sm)}` |
| 图标按钮间距 | 1px | 2px | M-CSS `.actions{gap:2px}` |
| 工作区分组头高/内距/圆角 | 26 / `0 4px` / 6 | 24 / `0 6px` / 8 | M-CSS `.head{min-height:24px;padding:0 6px;border-radius:var(--dsw-radius-sm)}` |
| 分组头 gap | 2px | 6px | M-CSS `.head{gap:6px}` |
| 分组标题行 | 26 高、tertiary、600 | 24 高、secondary、500 | M-CSS `.headToggle` + `.title` |
| 分组图标/折叠箭头 | caption | tertiary | M-CSS `.headFoldIcon{color:label-tertiary}` |
| 分组计数 | 10/16、caption、无底 | 11/16、500、secondary、16 高胶囊底 `interactive-hover` | M-CSS `.badge{min-width:16px;height:16px;padding:0 5px;border-radius:999px;font-size:11px;line-height:16px}`、`.badgeTotal` |
| 会话行高 | 28 | 32 | M-CSS `ui-workspace/rows/Rows.module.css` `.sessionRow{height:32px}` |
| 会话行圆角 | 8 | 12 | 同上 `border-radius:var(--dsw-radius-md)` |
| 会话行内距 | `0 6px` | `0 8px`，起始 `9px` | 同上 `padding:0 8px;padding-inline-start:calc(12px-3px + indent)` |
| 会话行 gap / 标题右边距 | 8 / — | 0 / `0 12px 0 6px` | 同上 `.sessionRow{gap:0}`、`.sessionRow .title{margin:0 12px 0 6px}` |
| 会话标题 | 13/20、secondary | 14/20、primary | 同上 `.title{font-size:14px;line-height:20px}`、`.sessionRow{color:label-primary}` |
| 会话行 hover 底 | `interactive-hover`（`.08`） | `interactive-hover`（`.08`） | 已对齐（M-CSS） |
| 会话行选中底 | `ghost-active-fill`（`.08`） | `interactive-hover`（`.08`） | M-CSS `.sessionRow.selected{interactive-bg-hover}`；值相同，仅换语义 token |
| 时间戳 | 11/16、caption | 10/16、tertiary | M-CSS `.time{font-size:10px;line-height:16px;color:label-tertiary}` |
| 状态点 | 6px | 6px（10px 槽位内的实心核） | M-CSS `ui-primitives/StateDot.module.css` `.dot::after{inset:20%}` |
| 行菜单按钮 | 22×22、r5 | 24×24、r4 | M-CSS `.panel [data-row-part='menu'] button{24×24;border-radius:var(--dsw-radius-xs)}` |
| 底部用户行高/内距/圆角 | 40 / 6 / 8 | `min-height 32`（两行内容实高 50）/ `6px 9px` / 12 | M-SHOT 实机 footer 行 `264×32`、`padding 6px 9px`、`radius 12`；M-CSS `.panelRow` 32/r-md |
| 用户行顶部分隔线 | `0.5px l1` | 无 | M-CSS `.footArea` 无描边 |
| 用户名 | 12/18、600 | 14/20、500 | M-SHOT 行 `font-size 14 / line-height 20`；字重 E（实机未取） |
| 用户说明行 | 11/18（行内 fontSize 覆盖） | 12/18、caption | M-CSS `--dsw-font-xxs-12`；M-DOC 小字 12/18 |
| 免责声明 | 10/15 | **保留**（mini 自有，不参与对齐） | — |

## 2. Composer

| 项 | 当前值 | DSH 目标值 | 依据 |
|---|---|---|---|
| 卡内距 | `8px 8px 0` | `8px 0 0` | M-CSS `ui-conversation/skeleton/InputBar.module.css` `.card{padding-top:8px}`（左右由内部行给） |
| 卡圆角/底/阴影/gap | 28 / input-major / soft / 12 | 28 / input-major / soft / 12 | 已对齐（M-CSS `.card`） |
| 输入框 | 14/24、`4px 8px 0 14px`、min-h 36 | 同左 | 已对齐（M-CSS `.input`）；卡左右内距归零后正文左缘回到 14px |
| 占位色 | `label-caption` | `label-caption` | 已对齐（M-CSS `.placeholder`） |
| 工具行内距/gap | `4px 8px 8px` / 12 | `4px 8px 8px` / 12 | 已对齐（M-CSS `.row`）；改前 JSX `gap-2` 实际压到 8，需去掉 |
| 左侧 `+` 与 chip 间距 | 2px | 12px | M-CSS `.tools{gap:12px}` |
| 右侧 chip 与发送间距 | 4px | 12px | M-CSS `.trailing{gap:12px}` |
| `+` 按钮 | 28×28、r8、透明底、tertiary | 32×32、圆形、`selector-fill` `#353638`、primary | M-CSS `.add{32×32;border-radius:999px;background:specific-selector;color:label-primary}` |
| `+` hover | `interactive-hover` 透明叠色 | `interactive-bg-hover-solid` `#353638`（`button-floating-hover` 同值） | M-CSS `.add:hover{interactive-bg-hover-solid}` |
| chip 高/圆角/字号/字重 | 28 / 8 / 13/20 / 500 | 同左 | 已对齐（M-CSS `.select`） |
| chip 内距 | `0 6px` | `0 8px`（chevron 右 4px） | M-CSS `.select{padding:0 20px 0 8px;background-position:right 4px center}` |
| chip gap | 5px | 4px | E（`Pill` 的 4px 节奏；DSH select 的 chevron 是背景图，无 gap） |
| chip 禁用透明度 | .4 | .5 | M-CSS `.select:disabled{opacity:.5}` |
| 发送按钮 | 32 圆、`action-fill`、白、hover `action-hover`、禁用 .4 | 同左 | 已对齐（M-CSS `.primary`） |
| 统计行 | 12/20、tertiary、`4px 8px 0` | 12/20、tertiary、`1px 8px` | M-CSS `ContextMeter.module.css` `.trigger{padding:1px 8px;font-size:12px;line-height:20px;color:label-tertiary}` |

## 3. 顶部（标题条 + 标签页）

| 项 | 当前值 | DSH 目标值 | 依据 |
|---|---|---|---|
| header 内距 | `10px 24px 0` | `10px 28px 0 20px` | M-CSS `ConversationRoot.module.css` `.header{padding:10px 28px 0 20px}`；M-SHOT 实机 header 40/76 |
| header 底分界线 | `0.5px l1` | `0.5px l3` | M-CSS `.header{border-bottom:.5px solid border-l3}` |
| header 最小高 | 77（无 min） | 76 | M-CSS `.header{min-height:76px}` |
| 标题行 | 26 高、gap 12 | 30 高、gap 10 | M-CSS `.titleRow{min-height:30px}`、`.titleCluster{gap:10px}` |
| 会话标题 | 17/26、600、-0.01em | 14/20、500、0 | M-CSS `.crumb{font-size:14px;line-height:20px}`、`.crumbCurrent{font-weight:500;color:label-primary}` |
| 元信息 | 11/16、caption、gap 8 | 12/18、tertiary、gap 4 | 字号 E（取 DSH 小字 `--dsw-font-xxs-12`）；gap 取 M-CSS `.crumbs/.crumbSeg{gap:4px}` |
| 元信息等宽片段 | 10/16、tertiary | 12/18、tertiary | E（同上小字档；等宽族保留 `--font-mono`） |
| 模式徽标 | 22 高、`0 8px`、10/16、600、pill、layer 底 `.05` | 24 高、`0 8px`、12/18、500、pill、`layer-2` 底、gap 4 | M-CSS `ui-primitives/Pill.module.css` `.pill{height:24px;padding:0 8px;gap:4px;border-radius:999px;font-size:12px;line-height:18px;color:label-secondary;background:bg-layer-2}` |
| 标签页行 | 38 高、gap 18、无左内距 | 25 布局高（tab 视觉盒 35）、gap 32、左内距 8、上边距 10 | M-CSS `.tabs{margin-top:10px;padding-left:8px}`、`.viewTabs{gap:32px;min-height:25px}`、`.tab{min-height:35px;margin:-10px -10px 0;padding:10px 10px 9px}` |
| 页签字号/字重/色 | 13/20、600、secondary | 13/16、500、tertiary | M-CSS `.tab{font-size:13px;line-height:16px;font-weight:500;color:label-tertiary}` |
| 页签选中态 | 胶囊底 `.08` + 发丝 + primary | 文字 `action-fill` + 2px 下划线（`bottom:-1px`） | M-CSS `.tabActive{color:state-business-primary}`、`.tabActive::after{height:2px;background:state-business-primary}`；`state-business-primary` 与 `action-fill` 同值（M-CSS design-platform） |
| 页签 hover | `interactive-hover` 底 + primary | 无变化（保持 tertiary） | M-CSS `.tab` 无 hover 规则 |
| 右栏图标按钮 | 28×28、r8、tertiary，距右 24 | 28×28、r8、secondary，右缘再外扩 16（`margin-right:-16px`） | M-CSS `ui-sidebar/HeaderLeadingControls` `.iconButton`；`ConversationRoot` `.headerCorner{margin-right:-16px}` |

## 4. 差异清单（按改动量排序）

1. 页签从胶囊改下划线 + 蓝色选中（几何、字号、字重、颜色全变）。
2. 会话行 28→32、圆角 8→12、标题 13→14/primary、时间 11→10/tertiary。
3. 新会话按钮 32→38、r9→r12、底色/描边/hover 换 `button-*` 语义 token。
4. header 内距/分界色、标题 17→14、徽标 22→24。
5. composer 卡左右内距归零、`+` 改 32 圆实底、chip 内距 6→8、统计行内距 4→1。
6. 左栏容器内距 12/14→6/8、区块头 28→24、分组头 26→24、footer 40→32。

## 5. 本轮不改（需人裁 / 超出本次口径）

- 侧栏宽 240→280：任务列的可量项不含宽度，且会压缩中栏、牵动左右栏夹取与断点；按区域另立 change。
- DSH 侧栏的「插件 / 自动化任务 / 更多」导航项：mini 没有对应能力，新增等于造功能，不是 token 对齐。
- 会话行的 32/14 与旧 token 表「28/13」冲突：本表以官方 `ui-workspace/Rows.module.css` 为准；旧表对应的是 `ui-session-panel` 的通用 panel 行，不是左栏会话行。
- 品牌字标排版、免责声明、`::before` 木棉选中条：mini 签名层，保留。
- 720 断点抽屉、设置全页化、菜单毛玻璃：不在本次三区域口径。

## 6. 证据

- 改前：`before/00-full.png`、`before/01-left-rail.png`、`before/02-composer-card.png`、`before/03-topbar.png`、`before/computed.json`。
- 改后：`after/` 同名文件。
- DSH 实机参考：`reference-dsh-empty-1440.png`（取自 `dsh-ui-gap-2026-12-16/dsh-empty-1440x900.png`）。

## 7. computed style 实测（改前 → 改后）

暗色、1440×900；几何取 `getBoundingClientRect`，排版/颜色取 `getComputedStyle`。完整原始值见两份 `computed.json`。

### 左栏

| 项 | 改前 | 改后 |
|---|---|---|
| 容器 | `padding 12px 14px 10px`、`gap 10px` | `padding 6px 8px`、`gap 0` |
| 品牌行 | `26px` 高、`gap 8px`、`padding 2px 6px 4px` | `24px` 高、`gap 5px`、`padding 0 6px` |
| 字标（保留） | `13/20`、650 | `13/20`、650（未动） |
| 新会话 | `212×32`、`13/20`、`bg rgba(249,250,251,.09)`、`r9`、`p 0 12`、`gap 8` | `216×38`、`14/22`、`bg #43454a`、`r12`、`p 8 12`、`gap 6` |
| 区块头 | `28` 高、`p 2 4`、`gap 8` | `28` 高（min 24）、`p 0 6`、`gap 6` |
| 区块标题 | `12/18`、650、primary | `12/18`、500、secondary |
| 区块图标钮 | `24×24`、`r4`、tertiary | `28×28`、`r8`、secondary |
| 分组头 | `26` 高、`p 0 4`、`r6`、`gap 2` | `24` 高、`p 0 6`、`r8`、`gap 6` |
| 分组标题 | `26` 高、tertiary | `24` 高、secondary |
| 分组计数 | `10/16`、caption、无底 | `11/16`、500、secondary、`16px` 胶囊底 |
| 会话行 | `196×28`、`13/20`、`gap 8`、`p 0 6`、`r8` | `208×32`、`14/20`、`gap 0`、`p 0 8（起 9）`、`r12` |
| 会话时间 | `11/16`、caption | `10/16`、tertiary |
| 选中底 | `rgba(255,255,255,.08)` | `rgba(255,255,255,.08)`（换 `interactive-hover` 语义 token） |
| 用户行 | `212×49`、`r8`、`p 6`、顶部 `0.5px l1` | `224×50`、`r12`、`p 6 9`、无分隔线 |
| 用户名 / 说明 | `12/18 600` / `11/18` | `14/20 500` / `12/18` |
| 免责声明 | `10/15` | `10/15`（未动） |

### Composer

| 项 | 改前 | 改后 |
|---|---|---|
| 卡内距 | `8px 8px 0` | `8px 0 0` |
| 输入区 | `758` 宽、正文左缘 22 | `774` 宽、正文左缘 14 |
| `+` | `28×28`、`r8`、透明、tertiary | `32×32`、`r999`、`#353638`、primary |
| chip 内距 / gap | `0 6px` / 5 | `0 8px` / 4 |
| 统计行 | `24` 高、`p 4 8 0` | `22` 高、`p 1 8` |

### 顶部

| 项 | 改前 | 改后 |
|---|---|---|
| header | `77` 高、`p 10 24 0`、底 `l1` | `76` 高、`p 10 28 0 20`、底 `l3` |
| 会话标题 | `17/26 600`、`-0.01em` | `14/20 500`、0 |
| 元信息 / code | `11/16` / `10/16`、caption、gap 8 | `12/18` / `12/18`、tertiary、gap 4 |
| 模式徽标 | `47×22`、`10/16 600`、底 `rgba(255,255,255,.05)` | `49×24`、`12/18 500`、底 `#2c2c2e` |
| 标签页行 | `38` 高、`gap 18`、无左内距 | `25` 布局高、`gap 32`、左内距 8、上边距 10 |
| 页签 | `28` 高胶囊、`13/20 600`、secondary、选中 `.08` 底 | `35` 视觉盒、`13/16 500`、tertiary、选中蓝字 + 2px 下划线 |
| 悬停页签 | `.08` 底 + primary | 无底、tertiary |
| 右栏图标 | x=1388、tertiary | x=1400（距右 12）、secondary |

改前 / 改后截图见第 6 节；三区域的关键取值均已落到上表。

## 8. 提交范围

- 分支 `change/ui-dsh-leftrail-composer`，父提交 `3949d19`，提交 `7780d82`；**10 文件 / 400 改动行**（222 增 + 178 删），未开 PR、未合并、未碰 `main` 与 nightly。
- 本目录的对照表、改前/改后截图与 `computed.json` 留在工作区作为验收证据，**未进这次提交**：它们约 160 行文本 + 9 张图，会把分支顶过 400 行；按约定另开 docs-only 补丁。
- `docs/prototype` 已同步本轮 token、排版、颜色与主要几何；`row-menu`、分组列表上边距、footer 段间距、统计行内距这几处 1–6px 的低影响值仍留旧值，与本次提交的行数上限有关，原型下一次同步再收口。
- 自测：shell `tsc --noEmit`、vitest 744 条、受影响的 3 条 e2e（composer / v14 / v6，共 10 条）全绿；ruff、mypy strict 全绿；Python 全量 1817 passed / 29 skipped、覆盖率 94.56%。
- Playwright 全量两次都是 92 passed / 5 skipped / 1 failed，且两次失败的用例不同，均为 `seed` 建会话返回 **429 限流**（`sessions.spec.ts:15`），单文件复跑即过；与 CSS 改动无关，属既有全量串扰/限流问题，留给测试 Agent 分片或提高限流后复跑。
