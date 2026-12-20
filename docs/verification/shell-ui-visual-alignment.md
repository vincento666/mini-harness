# shell UI token 收口（`change/shell-ui-visual-alignment`）

> 基线：`origin/main@dd45448`（即 `shell-resume-on-open` 的归档提交）。
> 本文件是 follow-up 分支的验收证据。**注意**：本轮没有新建 OpenSpec change，
> 与「每个里程碑一个 change」的流程不一致——原因与待裁项见文末「流程缺口」。

## 1. 目标与非目标

**目标**：把 `shell/src` 里散落的视觉常量收敛成单一 token 层，且**视觉输出逐像素不变**。

**非目标**（本轮明确没做）：

- 不动组件逻辑、`src/core`、`src/runtime`、`src/stores`、后端 `src/mini_harness/`、协议。
- 不做视觉改版：不调任何取值，只把「同一个值的两种写法」归一。
- 不重命名 spec 已钉死的 utility（`rounded-lg`、`gap-3`、`pl-[14px]` 等原样保留）。

## 2. 收口前的盘点

盘点方式：对 `shell/src` 全树做正则枚举，逐条比对解析值。

| 家族 | 收口前状态 | 判定 |
|---|---|---|
| 颜色（色阶） | `--n/a/r-50..950` 三套色阶 + Tailwind 映射，主题切换只换值 | 已是单一真源，不动 |
| 颜色（语义） | `--surface/-raised/-hover`、`--line/-strong`、`--fg/-secondary/-muted` 八个 | 与色阶**并存两套语言**，见下 |
| 字号 | `text-xs` 103 处、`text-sm` 16、`text-lg` 2，另有 `text-[13px]`×2、`text-[12px]`×2、`text-[11px]`×3、`text-[10px]`×1 | 12px 有**两种写法**；10/11/13px **无 token** |
| 间距 | `py-1` 65、`px-2` 61、`gap-2` 45…全在 Tailwind 4px 阶梯上 | 已一致，不新增别名 |
| 圆角 | `rounded` 85、`rounded-full` 7、`rounded-lg` 5、`rounded-xl` 1、`rounded-md` 1；**无一处任意圆角值** | 阶梯本身即真源，不新增别名 |
| 阴影 | `shadow`×4、`shadow-xl`×4、`shadow-2xl`×1，无梯度命名 | **无 token 层** |
| 层级 | `z-10/20/30/40/50` 各 1–2 处，散落在 6 个组件 | **无 token 层** |
| 动效 | `duration-150`×2、`.sweep-host 1.6s`、`.copy-feedback 1s` | **无 token 层** |
| 浮窗尺寸 | `max-h-[80vh]`×2、`w-[min(560px,calc(100vw-32px))]`×1 | 同一 magic 值各写一遍 |
| 任意值合计 | 38 处 `[...]` | 其中 13 处属字号/阴影/尺寸，其余为微观几何 |

**核心不一致**：颜色有两套并行的名字——色阶直取（`text-neutral-100`、`bg-neutral-900`、`bg-neutral-950`、`border-neutral-700`，共 55 处）与语义角色（`text-fg` 等）。其中这四个在**明暗两套主题下解析值完全相等**，是同值不同名；其余如 `text-neutral-400` 在浅色下与 `--fg-secondary` 并不等值（`n-400`=64 vs `n-500`=82），属**有意分叉**，不能归一。

## 3. 收口后的 token 层

色阶与语义色仍在上游两个主题块里；新增「非颜色 token 层」于 [index.css](../../shell/src/index.css) 的独立 `:root` 块，与主题无关，由 [tailwind.config.js](../../shell/tailwind.config.js) 映射成 utility。

| token | 值 | utility | 消费点 |
|---|---|---|---|
| `--text-10` | 10px | `text-10` | 轨迹页角色徽标 |
| `--text-11` | 11px | `text-11` | 代码语言标、事件详情、权限说明 |
| `--text-13` | 13px | `text-13` | chip、侧栏会话标题（DSH 基号） |
| `--text-code` | 12px | `text-code` | 代码正文与行内 code（只给字号，不动行高） |
| `--leading-code` | 18px | `leading-code` | 代码正文行高（行内 code 不取，保持继承） |
| `--shadow-float` | 与原 `shadow` 同值 | `shadow-float` | 小浮层、提示条、pill |
| `--shadow-panel` | 与原 `shadow-xl` 同值 | `shadow-panel` | 抽屉、Popover、账单面板 |
| `--shadow-modal` | 与原 `shadow-2xl` 同值 | `shadow-modal` | Dialog |
| `--z-local` | 10 | `z-local` | 过程行内压住全行点击层 |
| `--z-popover` | 10 | `z-popover` | 会话目录浮层 |
| `--z-scrim` | 20 | `z-scrim` | 抽屉遮罩 |
| `--z-drawer` | 30 | `z-drawer` | 侧栏 / 右栏窄屏抽屉 |
| `--z-panel` | 40 | `z-panel` | 用量账单 |
| `--z-dialog` | 50 | `z-dialog` | Dialog |
| `--motion-fast` | 150ms | `duration-fast` | chevron 旋转 |
| `--motion-sweep` | 1.6s | — | `.sweep-host` 共享扫光时钟 |
| `--motion-copy` | 1s | — | `.copy-feedback` 复位计时 |
| `--width-dialog` | `min(560px, calc(100vw - 32px))` | `w-dialog` | Dialog |
| `--max-h-overlay` | 80vh | `max-h-overlay` | Dialog、账单面板 |

`--z-local` 与 `--z-popover` 同为 10 但含义不同（前者只压同一行的点击层，后者真浮在内容之上），刻意分名，避免改一个误伤另一个。

## 4. 替换数量

机械替换逐条执行，**88 处 / 24 个源文件**（23 个组件 + `App.tsx`）：

| 类别 | 处数 | 说明 |
|---|---|---|
| 颜色：同值不同名归一 | 55 | `text-neutral-100→text-fg`(20)、`border-neutral-700→border-line-strong`(15)、`bg-neutral-950→bg-surface`(10)、`bg-neutral-900→bg-surface-raised`(10) |
| 字号 | 7 | `text-[13px]`×2、`text-[11px]`×3、`text-[10px]`×1、行内 code `text-[12px]`×1 |
| 代码块成对任意值 | 1 | `text-[12px] leading-[18px]` → `text-code leading-code` |
| 阴影 | 9 | `shadow`×4→`shadow-float`、`shadow-xl`×4→`shadow-panel`、`shadow-2xl`×1→`shadow-modal` |
| 层级 | 8 | `z-50/40/30/20/10` |
| 动效 | 2 | `duration-150→duration-fast` |
| 尺寸 | 6 | `max-h-[80vh]`×2、`w-[min(...)]`×1、`max-w-[16rem]`×3→`max-w-64` |

**故意保留的任意值**（微观几何，无第二消费点，抽 token 只多一跳间接）：
`border-[0.5px]`、`h-[0.5px]`、`px-[5px]`、`pl-[14px]`（spec 已钉）、`pl-[18px]`、`py-[1px]`、`max-h-[141px]`、`max-w-[60%]`、`underline-offset-[3px]`。

## 5. 可执行门禁（防回退）

[`shell/tests/tokens.test.ts`](../../shell/tests/tokens.test.ts) 新增 4 条判据：

1. 19 个非颜色 token 各**恰有一处**声明（防止同一个值写两遍）。
2. `.sweep-host` / `.copy-feedback` 的时长必须取 token，不能写裸值。
3. `src/**/*.tsx` 不得再出现任意字号/阴影/层级/圆角/行高/时长（`text-[13px]`、`shadow-[…]`、`z-[…]` 等）；失败信息直接给替代清单。
4. 上述四个已归一的色阶直取名不得再出现在组件里。

**变异验证**：把 `UsageBar.tsx` 的 `text-xs` 改回 `text-[13px]` → 判据 3 变红（1 failed / 13 passed）；还原后 14 passed。

## 6. 视觉等价证据（逐像素）

做法：同一份 Playwright 截图脚本、同一 fixture、同一视口 1440×900、同一 `prefers-reduced-motion: reduce`，分别在**基线 worktree（`dd45448`）** 与本分支上拍 7 张定版截图，然后逐像素比对。

- 截图脚本：[`shell/e2e/visual-audit.spec.ts`](../../shell/e2e/visual-audit.spec.ts)（独立配置 [`playwright.visual.config.ts`](../../shell/playwright.visual.config.ts)，不进默认门禁）
- 截图产物：`docs/verification/shell-ui-visual-alignment-evidence/*.png`
- 基线产物：临时 worktree 内的同名目录（不提交）

| 截图 | 内容 | 全图差异像素 | 剔除会话头后 |
|---|---|---|---|
| `01-canvas-dark.png` | 正文排版、消息层级（暗） | 2041 | **0** |
| `02-sidebar-hover.png` | 侧栏会话行 hover | 2041 | **0** |
| `03-composer.png` | composer 卡 + 卡下统计（裁切） | 0 | **0** |
| `04-process-row.png` | 过程行展开 | 3327 | **0** |
| `05-usage-bill.png` | 用量账单面板 | 3269 | **0** |
| `06-settings.png` | 设置浮窗 | 3298 | **0** |
| `07-canvas-light.png` | 同一画布浅色主题 | 3350 | **0** |

差异全部落在 `y<40` 的会话头一行，该行含**每次运行随机生成的 session_id 与临时工作区路径**，属 fixture 非确定性；剔除该行后 7 张截图**全部 0 差异**。即：本轮替换对渲染输出零影响，且明暗两套主题都成立。

## 7. 与 DSH 的对照（未完成，BLOCKED）

要求的「同一视口截 dsh 与 mini-harness 逐页逐状态对照」在本环境**无法执行**，证据：

1. 本机是 Linux + XFCE，`list_apps` 枚举的 37 个应用里没有任何 DeepSeek Harness（DSH 是 macOS 桌面应用，`/Applications/DeepSeek Harness.app`）。
2. 仓库 `docs/dsh-reference/` 只有 4 份逆向分析 HTML/MD，`grep data:image` 为 0，**不含任何 DSH 截图**；全仓 PNG 均为 mini 自己的 UAT 证据。
3. `docs/dsh-reference` 索引在 AGENTS.md 里明确「只做过静态结构校验，没有视觉复核」，不能当像素基准。

因此本轮**没有**产出 dsh 侧截图，也没有据截图做取值调整。可用的 DSH 一手值仍是 `shell-v6-visual-alignment` proposal「DSH 对齐」段记录的那批（来源：DSH 0.3.0-rc.2 安装包 asar 内 `*.module.css`），逐项差异见下节。

## 8. 剩余差距（仍需 dsh 审计填的值）

以下都是 v6 已记录、但本环境无法用截图复核的偏差；**本轮一个都没改**（改了就是改视觉）：

| 项 | DSH 一手值 | mini 当前 | 状态 |
|---|---|---|---|
| composer 卡圆角 | `radius-panel` 28px | `rounded-lg` 8px | simplified，待视觉复核 |
| composer 卡描边/底色 | 无边框 + elevation hairline + `specific-input-major` | 1px `--line` + `--surface` | simplified |
| composer 底行 `gap` | 12px | `gap-2` 8px | simplified |
| 用户气泡圆角 / 行高 | `radius-xl` 20px / 22px | `rounded-xl` 12px / 20px | simplified |
| 用户气泡底色 | `--dsw-specific-bubble` | 映射 `--surface-raised` | 未增语义 token |
| 行内 code 圆角 | `radius-sm` 8px | `rounded` 4px | simplified |
| 侧栏会话行圆角 | `radius-sm` 8px | `rounded` 4px | simplified |
| 会话行 trailing | 时间与菜单**分列**（菜单常占位、`opacity:0`） | 同槽互换（hover 时时间不可见） | 已知形态差异 |
| 过程行父行底线 | 0.5px 底线 + 8px 下内距 | 无 | simplified |
| 卡片阴影 | `elevation-soft` / `elevation-prominent` 两档 | 本轮新命名的 `shadow-float/panel/modal` 三段 | 值未对齐 DSH |
| 触屏菜单可见性 | `@media (hover:hover)` 才隐形 | 统一 `visibility:hidden` + `focus-within` | 触屏需先聚焦 |

**这些值要不要动，需要人在能跑 DSH 的机器上做一轮视觉审计后裁决**，agent 不自行定案。

## 9. 门禁实测

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `npm run typecheck` | 通过（退出码 0） |
| 单测 | `UV_FROZEN=1 npm run test` | **540 passed / 76 files 全绿** |
| 构建 | `npm run build` | 通过，`dist/` 121 modules |
| 边界扫描 | `scripts/shell-gates.sh` 前 6 条 grep 规则 | 通过 |
| E2E | `npx playwright test` 三套（主 / p15 / resume） | 见下 |

**环境坑（不是本轮引入）**：`uv run` 在本机对 `python_full_version >= '3.15'` 的 marker 分裂解析失败
（`aiohttp>=3.14.5` 只剩被 yank 的 `4.0.0a0`），导致 `uv run` 起不来宿主、`kernel-diff.test.ts` 变红。
基线 `dd45448` 上同样失败；加 `UV_FROZEN=1`（用现成 `uv.lock`、跳过解析）后 540 条全绿。
根因是 `pyproject.toml` 的 `requires-python` 没有上限，属既有欠账，本轮未动（改它超出 shell 样式层）。

## 10. 流程缺口（待裁）

- 本轮是 follow-up 分支，**没有对应的 OpenSpec change**：没有 `proposal/design/tasks`，也没有 `openspec validate` 覆盖。
  AGENTS.md 要求「每个里程碑一个 change」，但新建 change 需要调研 + 对齐复核 + 人审，超出「只动 shell 样式层」的授权范围。
- 因此本分支**不具备归档条件**，只作 token 收口的待审改动。
- 与 `trial/agent-rd` 无关：本分支从 `origin/main@dd45448` 起，未触碰 `main` 与 `trial/*`。

## 11. DSH 审计轮（2026-12-16，token 层第一轮）

外部 DSH 审计给出的 P0 差距里，**只有暗色画布三档面的值可以立刻落**（其余缺一手值或要改 spec 判据，见 §12）。
本轮只改 `index.css` 的暗色块，**不动组件**——因为画布/边框早已走语义 token，改值即全树生效。

| token | 改前（纯灰） | 改后（蓝灰） | 证据 |
|---|---|---|---|
| `--surface` | `10 10 10` `#0a0a0a` | `21 21 23` `#151517` | measured（审计一手值） |
| `--surface-raised` | `23 23 23` `#171717` | `27 27 28` `#1b1b1c` | measured |
| `--line` | `45 45 45` `#2d2d2d` | `44 44 46` `#2c2c2e` | measured |
| `--surface-hover` | `31 31 31` | `35 35 38` `#232326` | inferred（raised 与 border 之间一档） |
| `--line-strong` | `var(--n-700)` = `64 64 64` | `64 64 67` `#404043` | inferred（沿用原亮度 + 同量蓝偏移） |
| 浅色主题 | 不变 | 不变 | 审计只给了暗色值 |

**判据同步**：`tests/tokens.test.ts` 原断言「`surface` 必须等于 `n-950`」，与「画布不再取纯灰色阶」直接冲突；
已改为断言 `fg` 仍等于 `n-100`（前景别名不漂移），并新增一条钉死三个蓝灰一手值的用例——
以后谁把画布改回纯灰，这条会红。

**截图**：`docs/verification/shell-ui-visual-alignment-evidence/dsh-round1/`（与收口版同名同视口）。
量化对照（改色前 → 改色后）：

| 截图 | 差异像素 | 说明 |
|---|---|---|
| 01/02/04/05/06（暗色 5 张） | ≈128.5 万 / 129.6 万 | 画布与边框整体换色，符合预期 |
| 03-composer（裁切） | 15.6 万 / 16.1 万 | 卡底与描边换色 |
| 07-canvas-light | 374 / 129.6 万（仅会话头） | **浅色主题未被影响**，证明改动只在暗色块 |

## 12. DSH 审计剩余项（缺一手值或被判据钉住，本轮未动）

| 项 | 审计结论 | 卡在哪 |
|---|---|---|
| 主行动蓝 | 「缺主行动蓝」 | **已落**（2026-12-16 拿到一手值，见 §13） |
| `label-caption` 第四档文字 | 缺一档更弱的文字色 | **已落**（同上） |
| 卡/浮窗圆角 8 → 28 | 明确 | 要改 `rounded-lg` → 新 token，**spec 第 1797 行钉死 `rounded-lg`（8px）**，且 `Composer.test` 断言该类名；属改判据，需人裁 |
| 气泡圆角 12 → 20 | 明确 | 同上，spec「正文与消息层级」钉死 `rounded-xl` 12px |
| 1px 实线 → 0.5px 发丝 + 柔光 | 明确 | 需全树 `border` → hairline 扫描 + 新增柔光阴影 token；改动面大，建议单独一轮 |
| P1 页面形态（空态 hero、设置全页、轨迹导航、720 汉堡） | 明确 | 按指示排在 token 收口之后 |
| P1 状态（行内错误、审批浮卡、加载骨架） | 明确 | 同上 |

**需要拿到审计产物**（完整 token 表与截图）才能继续；否则主行动蓝与 caption 只能猜，而猜出来的值会直接进视觉。


## 13. DSH 审计颜色 token 落地（2026-12-16，第二轮）

一手值来源：`/trae/shared/agv2_48859e9eb9148903c07fa348fec9513962cb277c/dsh-ui-gap/dsh-ui-token-table-2026-12-16.md`（只读）。
本轮**只加变量与判据，组件零接线**：主按钮仍是 `bg-fg`，没有任何一处消费新 token。

| token | 深色 | 浅色 | 说明 |
|---|---|---|---|
| `--action-fill` | `122 170 255` `#7aaaff` | `65 118 230` `#4176e6` | 主行动填充 |
| `--action-hover` | `65 118 230` `#4176e6` | `122 170 255` `#7aaaff` | 与 fill **互为反色** |
| `--fg-caption` | `129 133 140` `#81858c` | `173 178 184` `#adb2b8` | 第四档文字，比 `--fg-muted` 更弱 |

表里第三行「图标/箭头 `#ffffff`」本轮**没有落成 token**：它没有消费点，且本轮范围限定两个颜色 token；
建议做按钮那一轮一起落 `--on-action`。

### 实测对比度（本仓库算的，不是审计给的）

| 组合 | 深色 | 浅色 | WCAG AA 4.5 |
|---|---|---|---|
| `fg-caption` / `surface` | 4.92 | **2.13** | 浅色不达标 |
| `fg-muted` / `surface` | 5.42 | 5.74 | 达标 |
| 白 / `action-fill`（按钮字或图标） | **2.33** | **4.23** | 两主题都不达 4.5；深色连 3.0 都不到 |

**判据因此只钉结构关系，不设 4.5 地板**（设了就只能靠改一手值或放宽断言，两者都越权）：
三 token 两主题齐备 · fill/hover 明暗互为反色 · caption 严格弱于 `fg-muted` 且与画布底 ≥1.8 · action 与画布底不同色。
变异验证：把浅色 `--action-fill` 改成深色同值 → 「互为反色」变红；还原 → 22 passed。

**待裁**：白字/白图标压在主行动蓝上不满足 AA（深色 2.33、浅色 4.23）。照抄 DSH 还是调 `--action-fill`
的明度，需要人决定——那会同时影响 DSH 侧一致性。
