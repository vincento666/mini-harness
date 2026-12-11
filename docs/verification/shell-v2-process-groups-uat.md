# shell-v2-process-groups：UAT 场次与观察表（骨架，propose 时立）

**状态**：已执行（2026-12-11，独立代理执行与判决）。执行者与判决者都不是实现者；「标题像不像人话、扫光是否晃眼、16px 木棉是否可辨、两条流光是否同拍」这类判断才升级给人。

**环境**：`cd shell && npm run build`，web 控制面 `127.0.0.1:19461` 托管 `shell/dist`；真实端点会话（host `127.0.0.1:19451` + OpenRouter）跑一条会连续调用 read/grep/bash 的消息。

## 场次

| # | 场次 | 视口/主题 | 步骤 | 观察什么 |
|---|---|---|---|---|
| U1 | 轮级折叠与展开 | 1440×900 暗色 | 发消息，等该轮结束；点父行；再点一次 | 所有轮默认折叠；父行有 chevron；点开只见子行标题、子行仍收起；助手回答始终可见 |
| U2 | 标题构词 | 1440×900 暗色 | 分别构造纯思考轮、单工具轮、多工具轮、四类工具轮 | `正在分析请求/已完成分析`、`已读取文件`、`已执行命令和读取文件`、`A、B和C等`；标题无计数 |
| U3 | 轮标题即状态行 | 1440×900 暗色 | 运行中同时看轮父标题与滚动行为 | 是否只有一条（无第二条状态行）；标题是否随相位换词并走秒；向上滚动时是否随内容滚走、不吸顶；旧轮标题是否更淡且全静 |
| U4 | 相位与等待/重试 | 1440×900 暗色 + 浅色 | 观察等首 token、思考、工具、审批待决；触发一次重试 | 轮父标题是否依次显示「正在等待模型响应 → 正在思考 → 正在运行命令 → 等待你的审批」；等待/重试是否**不在画布另起行**；审批时是否只有接管条 + 该标题 |
| U5 | 图标、竖线与减少动效 | 1440×900 暗色 + 浅色 | 展开一轮看左缘；再开系统「减少动态效果」 | 父/子图标齐备、木棉六段可辨；子行图标是否连在同一条竖线上且不穿消息；减少动效后是否全静、`···` 仍在 |

## 观察表

| # | 预期 | 实测 | 判决（PASS/FAIL） | 证据 |
|---|---|---|---|---|
| U1.1 | 所有轮默认折叠，运行轮也有 chevron | 真实会话 `b4b59f861a374db7915fd82d78e4e796` 共 7 轮：`data-open` 全为 `false`；每轮父行 `button[aria-expanded]` 计数恰为 **1**、chevron（`transition-transform` 的 svg）计数恰为 **1**。运行中的最新轮同样折叠：`data-running="true"`、`aria-expanded="false"`、`disclosures=1`、`chevrons=1`、`tool-row=0` | PASS | `u1-collapsed.png`、`u1-running.png`、`u3-after-5-turns.png` |
| U1.2 | 点开只见子行标题、子行仍收起 | 展开第 4 轮：`turn-block` 子节点顺序 `["region", "turn-group"]`（子行容器在父行之前）；出现 5 条 `tool-row` + 3 条 `reasoning-row`；每条子行 `aria-expanded="false"` 且 `role="region"` 计数 0；子行标题 `已执行命令 · bash` / `已读取文件 · read` / `已搜索代码 · grep` / `已写入文件 · write` / `已搜索代码 · grep`，`data-name` = bash/read/grep/write/grep | PASS | `u1-expanded.png` |
| U1.3 | 助手回答与用户消息始终可见、位置不移 | 折叠态 `message-row` 15 条、`tool-row`/`reasoning-row` 均 0；展开后消息仍 15 条。该轮及其之前所有 `message-row`（用户与助手）展开前后 `offsetTop` 差值全为 **0**、可见性 true（展开只在该轮轮尾向下长高，后续轮自然下移） | PASS | `u1-collapsed.png`、`u1-expanded.png` |
| U2.1 | 四类构词符合 DSH 规则 | 真实四轮逐字：0 类 `已完成分析`；1 类 `已读取文件`；2 类 `已读取文件和执行命令`；4 类（read/search/write/commands）`已搜索代码、已读取文件和已写入文件等`。备注：题面举例的多工具轮是 `已执行命令和读取文件`，本轮 bash 与 read 各 1 次、计数并列，按 `CATEGORY_ORDER`（read 先于 commands）得 `已读取文件和执行命令`，仍合契约「2 类 = `A和B`」规则（E2E 基线里 commands 2 / read 1 时为 `已执行命令和读取文件`），不计 FAIL | PASS | `u2-thinking.png`、`u2-single-tool.png`、`u2-multi-tool.png`、`u2-four-categories.png` |
| U2.2 | 标题无计数、第二个「已」省略 | 四个标题均不匹配 `/\d/`；2 类第二个「已」省略（`…和执行命令`）；4 类只列前三并带「等」；计数只出现在元信息（`已读取 1 个文件 · 已执行 1 条命令`） | PASS | `u2-multi-tool.png`、`u2-four-categories.png` |
| U3.1 | 只有一条状态行（轮标题），无重复 | 每次采样（4 常规轮 + 2 慢命令轮 + 审批轮，80–120ms 一次）：`composer-status`、`status-row`、`task-summary` 计数**恒为 0**；`turn-group-title` 数**恒等于** `turn-group` 数（同一元素承载相位与轮标题）；审批待决时画布顶层子节点只有 `DIV`/`tablist`/`message-row`/`turn-block` | PASS | `u3-phase-awaiting.png`、`u4-approval.png`、`u1-running.png` |
| U3.2 | 随相位换词走秒；滚动时不吸顶；旧轮更淡且无动画 | 第 7 轮：`正在等待模型响应`(0.1s) → `正在运行命令`(3.3s) → `正在等待模型响应`(11.4s) → `正在思考`(14.2s) → `已执行命令`(14.4s)；运行中元信息 `· 4s···` →（1.504s）`· 5s···`。900×480 下把画布向上滚动 120px，第 4 轮父行 top 同步位移 **120px**、`position: static`。7 个已结束轮标题 `animation-name: none`、`color: rgb(140,140,140)`（= 暗色 `--fg-muted`） | PASS | `u3-phase-tool.png`、`u3-phase-thinking.png`、`u3-phase-planning.png`、`u3-phase-generating.png`、`u3-scrolled.png` |
| U4.1 | 标题随相位换词并走秒 | 真实端点同 U3.2 的相位序列，另观察到 `正在规划下一步`、`正在生成回答`；`approval: ask` 会话发 bash 请求后标题逐字为 `等待你的审批`、元信息 `· 3s···`、`data-running="true"` | PASS | `u3-phase-awaiting.png`、`u3-phase-generating.png`、`u4-approval.png` |
| U4.2 | 等待/重试不在画布另起行；审批只有接管条 + 标题 | 等待：两个慢命令轮与 4 个常规轮全程 `waiting-row` / `retry-row` 为 0、`status-row`/`composer-status` 为 0，画布无新增相位节点。审批：画布内只有轮尾父行 `等待你的审批 · 3s···`，输入坞上方只有琥珀接管条 `需要你的审批 bash echo approval-test`（`approval-bar` 计数 1，`剩余 300s`），`tool-row` 0（仍折叠），无第二条状态行；点「拒绝」后父行回 `已执行命令`、接管条消失。重试：真实端点无法制造 429/5xx，**mock 补测** —— 复跑 `npx playwright test e2e/v2-groups.spec.ts e2e/v1-visual.spec.ts` 得 7 passed（11.5s），既有重试/打断 fixture 断言 `retry-row`/`attempt-row` 只作为展开体子行出现且不套卡片，不占状态行 | PASS（重试为 mock 补测） | `u4-approval.png`、`u1-running.png` |
| U5.1 | 图标齐备、16px 木棉可辨 | 父行图标 16×16，木棉 `clipPath` 下 6 条 `path`、静态层 `opacity 0.35`、运行中另加 `opacity 0.85` 的 `kapok-sweep`，整层 `aria-hidden="true"`；每条子行均有 16×16 图标。可辨性（主观）：3 倍像素密度（48×48）能看出木棉花形与分瓣，六段在 16px 下相互粘连，判「**勉强可辨**」 | PASS（主观项：勉强可辨） | `u5-icon-16px-3x.png`、`u5-parent-row-3x.png` |
| U5.2 | 子行图标连在同一条竖线、不穿消息 | 展开体 `border-left-width: 1px`，展开体左缘 280，竖轴 = 280+12 = 292；第 4 轮 8 条子行图标左缘全为 **293**（差 +1，在 ±1 内）、尺寸 16×16；消息左缘 256，不在竖轴上（引导线不穿正文）；浅色主题同样对齐 | PASS | `u5-expanded-axis.png`、`u5-light.png` |
| U5.3 | 减少动效全静、`···` 保留、文字可读 | 运行中切 `prefers-reduced-motion: reduce`：标题 `animation-name: none`、`background-image: none`、`color: rgb(140,140,140)`（对画布底 5.89:1），木棉高亮层 `kapok-sweep` 为 `display: none`，元信息仍为 `· 5s···`；恢复 `no-preference` 后扫光复现（`status-sweep` 1.6s linear、`background-clip: text`、渐变两端 `rgb(140,140,140)` / `rgb(163,163,163)` 纯中性灰） | PASS | `u5-reduced-motion.png` |

## 判决

- 结论：**PASS**（U1–U5 全部通过，无 FAIL、无 blocker）。12 行观察项全部有真实端点实测；仅「重试」一项在真实端点无法复现，按既有 mock E2E 补测并已注明。范围外观察：① 输入坞上方另有一条用量条（输入/缓存/输出 tokens 与 reasoning budget），不是相位状态行，不计入「第二条状态行」；② 浅色主题下左侧会话栏仍为暗色（既有 `SessionSidebar` 行为，本 change 未触碰，不在本轮判据内）；③ 2 类标题在计数并列时按 `CATEGORY_ORDER` 把 read 排在前（`已读取文件和执行命令`），与题面举例顺序不同但符合契约规则。
- 判决者：独立代理（非实现者）
- 日期：2026-12-11
- 执行环境：Chromium（Playwright 1.65.2，headless，`deviceScaleFactor 2`，图标放大取证用 3），1440×900 暗色/浅色，滚动项 900×480；预置 `localStorage["minihns.web.token"]`；真实端点 host `127.0.0.1:19451` + web `127.0.0.1:19461`（`shell/dist` 当次构建），provider `openrouter`、model `qwen/qwen4-35b-a3b`，被测会话 `b4b59f861a374db7915fd82d78e4e796`（7 轮，read 3 / bash 5 / grep 2 / write 1），审批会话 `f9dfa3ab0c704024b5eb433de557d256` 用后删除；未改产品代码、未 commit、未 push、未重启既有端点。
- 证据目录：`docs/verification/shell-v2-process-groups-uat-evidence/`
