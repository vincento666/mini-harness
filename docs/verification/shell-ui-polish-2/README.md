# shell-ui-polish-2 · 第二批视觉修正对比说明

- 分支：`change/shell-ui-polish-2`，从 `origin/integration/nightly-2026-12-17`（`649dd2e9`）切出
- 代码 head：`fbddd59`
- 只改 `shell/src` 的视觉层（样式、结构与动画）；`desktop/`、自动更新、设置数据流未动
- 视口：1440×900 / 720×900，系统 Chrome，真实 host（mock fixture）+ `minihns web --static-dir dist`

## 四条改动与实测值

### 1. 主会话区标题（dsh：置顶左上、小字）

| 项 | 改动前 | 改动后（computed） |
|---|---|---|
| 标题位置 | 随消息一起滚出视口 | `position: sticky; top: 0; z-index: 5`，滚动时留在画布顶部 |
| 标题字号 | 17px / 26px，600 | **16px / 23px，600**，`#f9fafb` |
| 副信息行 | 12px / 18px，`margin-top: 3px`，gap 4/10 | **11px / 16px**，`margin-top: 2px`，gap 3/8，`#81858c` |
| 标题条内边距 | `12px 0 14px` + `margin-bottom: 22px` | **`10px 0 8px`，无下外边距** |
| 状态胶囊 | 24px 高 / 11px | 22px 高 / 10px（仅会话头内） |
| 标签行间距 | 徽标行 `pb-2` + `mb-3`（约 20px 空档） | **`margin: 6px 0 10px`**，徽标行改为 `padding-top: 4px` |

标签仍是胶囊式（参考图 1 的形态）；参考图 2 是下划线式，两图不一致，本轮只按第 1 条要求收边距，未换标签形态（见「差距」）。

### 2. 设置浮窗（dsh 形状）

| 项 | 改动前 | 改动后（1440 实测） |
|---|---|---|
| 面板宽高 | 560 自适应高 | **900 × 680**（720 档 688 × 680） |
| 面板圆角 | `rounded-lg` = 8px | **28px**（`--radius-panel`），整卡无第二层描边 |
| 内边距 | 卡片 `p-4` + 头部/标签/内容三段 | 卡片 0，左导航 216 宽 `#1b1b1c` + 右内容 `28px 32px 32px` |
| 分区切换 | 顶部横排下划线 tab | **左侧竖排导航**（图标 + 文案，选中填充 `rgba(255,255,255,.08)`，圆角 10，行高 36） |
| 内容标题 / 说明 | 13px / 12px | 15px/22 + 12px/19 |
| 行卡片 | `rounded-xl` 12px、`bg-surface` | **圆角 16、`#232324`、内边距 12/16** |
| 添加按钮 | 实心次级按钮 | **408 × 46 虚线按钮**（圆角 16，`+ 添加模型服务`） |
| 关闭按钮 | 卡片右上角、占一行 | 绝对定位右上角 12px，浮在内容区上 |

页签逻辑、字段、testid、`updateSettings` 数据流原样保留；只换结构与 class。

### 3. 门户 composer → 底部 dock 过渡

- 做法：门户与 dock 两处 composer 都挂 ref；门户每次渲染记录 `getBoundingClientRect().top`，
  `currentSessionId` 由 `null` 变有值时，在 `useLayoutEffect` 里对 dock 做一次 FLIP：
  先 `translateY(delta)` 且关掉 transition，强制 reflow 后下一帧过渡到 0。
- 缓动/时长：**300ms `cubic-bezier(0.4, 0, 0.2, 1)`**；`prefers-reduced-motion: reduce` 时直接落位。
- 实测（1440）：composer 顶边 `400.5 → 560.4（90ms）→ 743`，位移 342.5px，横向 x=453、宽 774 全程不变。
- 实测（720）：`400.5 → 705.96（150ms）→ 745`，x=12、宽 696 全程不变。
  （720 档原先门户 16/688、dock 12/696，差 4px 会横跳；已把 `.portal-canvas` 的横向留白改成与 dock 一致的 12px。）
- 为了让「回车发送」真的能触发这条路径：门户里 `submit()` 原先在 `currentSessionId === null` 时直接 return（回车空转）。
  本轮补了最小接线：先走 `createSessionInWorkspace(null)`（与「新建会话」同一条链路），成功后把这条消息发出去。
  **这是行为改动，超出纯视觉**，见「差距」第 1 条。

### 4. 发送按钮箭头

- 新增 `arrow-up` 图标（`M8 12.5v-9M4.5 7 8 3.5 11.5 7`），composer 发送键改用它；`aria-label` 仍是「发送」。
- 原 `send`（向右）图标保留给命令菜单的「插入命令（/）」。

## 截图

| 场景 | 1440×900 | 720×900 |
|---|---|---|
| 05 门户（发送键箭头） | `05-portal-1440.png`、`05-composer-arrow-1440.png` | `05-portal-720.png` |
| 07 会话头 + 标签行 | `07-session-1440.png` | `07-session-720.png` |
| 07 门户 → dock 过渡中 | `07-transition-1440.png`（90ms） | `07-transition-720.png`（150ms） |
| 12 设置浮窗（模型） | `12-settings-1440.png` | `12-settings-720.png` |
| 12 设置浮窗（通用设置） | `12-settings-defaults-1440.png` | — |
| 改动前对照 | `before-07-session-1440.png`、`before-12-settings-1440.png` | — |

## 门禁实测（原文）

```text
$ npx tsc --noEmit
TSC_EXIT=0

$ UV_FROZEN=1 npx vitest run
Test Files  77 passed (77)
     Tests  566 passed (566)

$ UV_FROZEN=1 npx playwright test -c .tmp-playwright.start.config.ts
14 passed (25.2s)

$ UV_FROZEN=1 npx playwright test -c .tmp-playwright.config.ts
47 passed (1.3m)
```

两个 `.tmp-playwright*.config.ts` 只因沙箱没有自带 chromium，把 `launchOptions.executablePath` 指向系统 Chrome；
跑完已删除，未入库。

## 差距与未完成

1. **门户发送从空转变为真发送**：原实现回车在无会话时直接 return；不补这条，第 3 条的动画就没有触发路径。
   改动只有「建会话 → 发这条消息」，但确实是数据流改动，需人确认是否接受。
2. **标题条不是整幅主区全宽**：现在是 `sticky` 在 774px 内容列内、左上对齐；参考图 2 的标题更靠主区左缘。
   要完全贴左上需把 `SessionHeader` 移出滚动容器，会牵动会话头的单元测试（`SessionCanvas` 直接渲染它），本轮没做。
3. **标签形态**：仍是胶囊式（参考图 1）；参考图 2 是文字 + 蓝色下划线。两张参考图互相矛盾，本轮只按要求收边距。
4. **设置左导航只有现有三页签**（模型服务 / 默认工作目录 / 审批与沙箱）；dsh 的「账号与余额」「Agenter o」没有对应数据，未造。
5. **过渡只做纵向位移**：问候语、提示行、状态胶囊是瞬时切换，没有交叉淡出；若要整页一起过渡需再叠一层淡入淡出。
6. **顶栏面包屑仍在**：会话标题在顶栏和标题条各出现一次；删面包屑属于信息架构改动，未动。
7. **provider 行未截到有数据的形态**：本轮 host 没配 provider，设置里只截到虚线「添加模型服务」；
   有 provider 时走同一套 `.settings-card` 样式（默认/编辑/删除三个按钮 + 密钥状态）。
