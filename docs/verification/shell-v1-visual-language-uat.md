# shell-v1-visual-language：UAT 场次与观察表（骨架，propose 时立）

**状态**：已执行（2026-12-11，独立代理执行与判决）。执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的判断才升级（见 AGENTS.md「完成判据」）。

**环境**：`cd shell && npm run build`，web 控制面 `127.0.0.1:19461` 托管 `shell/dist`；建议另起真实端点会话（host `127.0.0.1:19451` + OpenRouter）看流式中的过程行。

## 场次

| # | 场次 | 视口/主题 | 步骤 | 观察什么 |
|---|---|---|---|---|
| U1 | 静置与 hover | 1440×900 暗色 | 打开一个含思考行、工具行、任务头的会话；逐个悬停摘要行 | 行高是否约 32px；静置是否无边框无底；hover 是否只出中性底并把文字提亮；图标与文字是否同色 |
| U2 | 展开与收起 | 1440×900 暗色 | 依次展开/收起三处；展开态按 Esc | 展开体是否只有左侧 1px 引导线与 24px 缩进、不再套卡片；chevron 是否转 90°；Esc 后焦点是否回到行 |
| U3 | 浅色主题 | 1440×900 浅色 | 重复 U1/U2；看助手正文与用户消息 | 次级文字是否读得清；助手正文是否不再像卡片；用户消息是否仍可辨 |
| U4 | 流式中的过程行 | 1440×900 暗色，真实端点 | 发一条会产生工具调用的消息，观察流式 | 行出现/替换时是否跳动或闪边框；任务头统计是否正确换行不撑破 |
| U5 | 窄屏回归 | 900×900 与 375×812 | 打开同一会话，展开右栏/左栏 | 中栏过程行是否被裁；行内动作按钮是否仍可点 |

## 观察表

| # | 预期 | 实测 | 判决（PASS/FAIL） | 证据 |
|---|---|---|---|---|
| U1.1 | 单行摘要高 32–36px、无边框、静置透明 | 1440×900 暗色、`body` 底 `rgb(10,10,10)`：`reasoning-row-surface` 与 `tool-row-surface` 高均 **32px**，`task-summary-surface` 高 **48px**（统计行 `flex-wrap` 第二行，落在规格允许的 32–72px）。三处四边 `border-width` 全 `0px`、`box-shadow: none`、`background-color: rgba(0, 0, 0, 0)`、`border-radius: 6px` | PASS | `shell-v1-visual-language-uat-evidence/u1-dark-1440x900.png` |
| U1.2 | hover 只出现 `--surface-hover` 底，文字提亮一档 | 逐行悬停三处：底色 → `rgb(31,31,31)`（= 暗色 `--surface-hover`），摘要文字 `rgb(163,163,163)`（`--fg-secondary`）→ `rgb(245,245,245)`（`--fg`）；hover 期间四边仍 `0px`、无阴影；移开指针后回落到透明与 `--fg-secondary` | PASS | `shell-v1-visual-language-uat-evidence/u1-dark-hover-toolrow.png` |
| U1.3 | 图标与摘要文字同色 | 工具行图标（`$`）计算色静置 `rgb(163,163,163)`、hover `rgb(245,245,245)`，与 `tool-row-summary` 的 `color` **逐字节相等**；思考行与任务头本轮未传 `icon`，无图标槽可比（结构上图标槽用 `currentColor`，无可观察冲突） | PASS | `shell-v1-visual-language-uat-evidence/u1-dark-1440x900.png`、`u1-dark-hover-toolrow.png` |
| U2.1 | 展开体 24px 缩进 + 左侧 1px 引导线，无卡片底 | 思考行与工具行展开体：`margin-left: 24px`、`border-left-width: 1px`、`padding: 4px 0 4px 12px`、`background-color` 透明、`border-radius: 0px`、`box-shadow: none`（实测左边界 280px vs 行容器 256px，差值 +24px）。任务头**无自身展开体**：统计行按设计留在摘要行内，点击只展开其下方过程行，故该条的几何对任务头不适用（非缺陷） | PASS | `shell-v1-visual-language-uat-evidence/u2-dark-expanded-tool-row.png`、`u2-dark-expanded-reasoning-row.png`、`u2-dark-expanded-task-summary.png` |
| U2.2 | chevron 展开转 90°，收起复位 | 三处展开后 chevron 变换矩阵按 `atan2(b,a)` 解出 **90.0°**，收起后 **0.0°**；`prefers-reduced-motion: reduce` 下 `transition-duration: 0s` 且仍到 90° 终态 | PASS | `shell-v1-visual-language-uat-evidence/u2-dark-expanded-*.png` |
| U2.3 | Esc 收起且焦点回行 | 三处分别在展开态按 `Esc`：`aria-expanded` 均变 `false`，`document.activeElement` 均是该行 `button[aria-expanded]`（`tag=BUTTON`，非 `body`）；截图中可见键盘焦点环 | PASS | `shell-v1-visual-language-uat-evidence/u2-dark-expanded-*.png` |
| U3.1 | 浅色次级文字可读（不糊成一团灰） | `data-theme=light`、`body` 底 `rgb(255,255,255)`：摘要色 `rgb(82,82,82)`，对白底 **7.81:1**；统计行 `--fg-muted` `rgb(102,102,102)`，**5.74:1**；hover 底色 `rgb(240,240,240)`、摘要升为 `rgb(10,10,10)`。过程行静置仍透明 | PASS | `shell-v1-visual-language-uat-evidence/u3-light-1440x900.png`、`u3-light-hover-toolrow.png` |
| U3.2 | 助手正文无卡片感；用户消息仍有单一底色 | 助手消息：底色透明、四边 `0px`、`border-radius: 0px`、文字 `rgb(10,10,10)`；用户消息：单一块 `rgb(245,245,245)`（= `--surface-raised`）、圆角 6px、文字 `rgb(10,10,10)`。两者一眼可分；用户块与白底仅差 10 级灰（1.13:1），靠圆角与内边距辨识，属可接受但偏淡 | PASS | `shell-v1-visual-language-uat-evidence/u3-light-1440x900.png`、`u3-light-expanded-toolrow.png` |
| U4.1 | 流式中行不跳、不闪边框 | 真实端点（OpenRouter）真发一条「用一句话说明你看到了什么」，`composer-stop` 可见期间以 `requestAnimationFrame` 采样 **325 帧**：三处 `-surface` 四边始终 `0px`、`box-shadow` 始终 `none`、无底色闪现（闪边框计数 **0**）；已存在行以「视口 top + canvas.scrollTop」归一后逐帧位移与高度变化均 **0px**（阈值 1.5px，跳动计数 **0**）。观察（非本轮判据）：等待模型时的 `status-row`（「正在等待模型响应」，带 1px 边框）会出现并在思考行到达后被替换，属 V2 相位行，不在本轮三处过程行内 | PASS | `shell-v1-visual-language-uat-evidence/u4-stream-mid.png`、`u4-stream-mid2.png`、`u4-stream-done.png` |
| U4.2 | 任务头统计换行正确、不撑破行 | 流式后 `task-summary-summary` 的 `scrollWidth = clientWidth = 1100`（无横向溢出）；`task-stats` 矩形 `right 1364 < surface right 1384`，`surface` 高 48px，统计作为第二行正常换行，未撑破内容宽度 | PASS | `shell-v1-visual-language-uat-evidence/u4-stream-done.png` |
| U5.1 | 900/375 下过程行不被裁、动作按钮可点 | 900×900：行左/右 256/844（视口 900），宽 588，`scrollWidth = clientWidth`；文档 `scrollWidth == clientWidth`（无横向溢出）；「详情」按钮 40×24、在视口内，`elementFromPoint` 命中该按钮，点击打开右栏后关闭仍可点。375×812：行 16/319（视口 375），宽 303，无溢出；「详情」40×24、命中为按钮本身。观察（既有响应式行为，本轮未改 `RightRail`/`App`）：<999px 时右栏为 320px 覆盖式抽屉 + 遮罩，会盖住中栏右侧，可用顶部「收起」关闭 | PASS | `shell-v1-visual-language-uat-evidence/u5-900x900.png`、`u5-900x900-rail.png`、`u5-375x812.png`、`u5-375x812-rail.png`、`u5-375x812-sidebar.png` |

## 判决

- 结论：**PASS**（U1–U5 全部通过，无 FAIL 项；U4/U5 各有一条范围外观察，见下表注）
- 判决者：独立代理（既非实现者；Playwright 直连 `127.0.0.1:19461` web 控制面，真实会话 `5a40fdb21e1d4574ac9f3f2a9f874d6a`，未改产品代码）
- 日期：2026-12-11
- 执行环境：Chromium（Playwright 1.65.2，headless，`deviceScaleFactor: 2`）；暗色/浅色 1440×900、900×900、375×812；预置 `minihns.web.token` 与 `shell:settings:1`（`autoCollapse: true`、`showCodes: false`）；进入会话后点任务头展开过程行。U4 用真实端点真发消息（会话因此多出第 2、3 轮，均由本轮 UAT 造成）。
- 范围外观察（不计入判决，供后续里程碑）：① 等待模型时的 `status-row` 带 1px 边框，出现后又被思考行替换，属 V2 相位行，不在本轮三处过程行内；② <999px 时右栏是 320px 覆盖式抽屉 + 遮罩（`RightRail`/`App` 本轮未改，为既有响应式行为），可「收起」，但会盖住中栏右侧；③ 窄屏思考行摘要用 `overflow-hidden` 截断、无省略号（工具行有 `truncate`），不影响本场判据。
- 证据目录：`docs/verification/shell-v1-visual-language-uat-evidence/`（`u1-*.png`、`u2-*.png`、`u3-*.png`、`u4-*.png`、`u5-*.png`，共 16 张）。
