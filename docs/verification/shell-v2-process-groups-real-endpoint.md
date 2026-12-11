# shell-v2-process-groups — 真实端点验收

- **日期**：2026-12-11
- **环境**：沿用既有端点，未重启、未改端口。host `minihns host --http --port 19451 --allow-auto-approval --workspace /tmp/v1-real/ws --session-dir /tmp/v1-real/sessions`；web `minihns web --port 19461 --upstream http://127.0.0.1:19451 --static-dir shell/dist`（`shell/dist` 为 change 分支当次构建产物）。令牌：web `real-web-token-…`、host `real-host-token-…`。
- **真实模型**：provider `openrouter`，base `https://openrouter.ai/api/v1`，model `qwen/qwen4-35b-a3b`（均取自会话日志 `session/start` 与配置记录）。
- **被测会话**：`b4b59f861a374db7915fd82d78e4e796`（7 轮，`last_seq 1301`，`idle`，workspace `/private/tmp/uat-v2-real/ws`）。工具调用按日志统计：`read` 3 / `bash` 5 / `grep` 2 / `write` 1。
- **审批会话**：`f9dfa3ab0c704024b5eb433de557d256`（`approval: ask`，workspace `/tmp/uat-v2-approval/ws`），取证后 `DELETE` 返回 200，未留活会话。
- **驱动**：Playwright 1.65.2，headless Chromium，1440×900、`deviceScaleFactor 2`（图标放大取证用 3），`reducedMotion: no-preference`；预置 `localStorage["minihns.web.token"]`。真实数据、真实模型，不用 mock fixture（重试一项另见文末「mock 补测」）。
- **证据**：`docs/verification/shell-v2-process-groups-uat-evidence/`（21 张 PNG）。

## 1. 跑过的消息与响应要点

| 轮 | 提示（节选） | 工具调用 | 结束标题 | 元信息 |
|---|---|---|---|---|
| 1 | 只回答 2 加 2 等于几，不要调用任何工具 | 无 | `已完成分析` | 用时 6s · 1 步 · 0 次工具调用 |
| 2 | 用 `read` 读取 notes.txt 的第一行，只调用一次 | read×1 | `已读取文件` | 用时 7s · 2 步 · 1 次工具调用 · 已读取 1 个文件 |
| 3 | 先用 `bash` 运行 `echo hi`，再用 `read` 读 notes.txt | bash×1、read×1 | `已读取文件和执行命令` | 用时 7s · 2 步 · 2 次工具调用 · 已读取 1 个文件 · 已执行 1 条命令 |
| 4 | 四件事各用一个工具：bash / read / grep / write | bash、read、grep×2、write（共 5 次） | `已搜索代码、已读取文件和已写入文件等` | 用时 11s · 3 步 · 5 次工具调用 · 已编辑 1 个文件 · 已读取 1 个文件 · 已执行 1 条命令 |
| 5 | 用 `bash` 运行 `sleep 8; echo done` | bash×1 | `已执行命令` | 用时 15s · 2 步 · 1 次工具调用 · 已执行 1 条命令 |
| 6 | 用 `bash` 运行 `sleep 10; echo done` | bash×1 | `已执行命令` | 用时 26s · 2 步 · 1 次工具调用 · 已执行 1 条命令 |
| 7 | 用 `bash` 运行 `sleep 8; echo done` | bash×1 | `已执行命令` | 用时 15s · 2 步 · 1 次工具调用 · 已执行 1 条命令 |

第 4 轮的工具调用是真实模型自行完成的（grep 第一次把文件当目录失败，模型自己改正后重试成功），不是脚本编排。

## 2. 相位与「唯一状态行」

真实流式下采样的相位序列（标题逐字 = `derivePhase` 相位词）：

- 第 1 轮：`正在等待模型响应`（0.1s）→ `正在思考`（2.4s）→ `正在生成回答`（3.0s）→ `已完成分析`（5.2s）
- 第 2 轮：`正在等待模型响应` → `正在思考` → `正在规划下一步` → `正在等待模型响应` → `正在生成回答` → `已读取文件`
- 第 6 轮：`正在等待模型响应`（0.1s）→ `正在规划下一步`（2.9s）→ `正在运行命令`（11.7s）→ `正在等待模型响应`（21.8s）→ `正在生成回答`（25.1s）→ `已执行命令`（25.3s）
- 第 7 轮：`正在等待模型响应`（0.1s）→ `正在运行命令`（3.3s）→ `正在等待模型响应`（11.4s）→ `正在思考`（14.2s）→ `已执行命令`（14.4s）

每一次采样（4 个常规轮 + 2 个慢命令轮 + 审批轮，每 80–120ms 一次）里：`composer-status`、`status-row`、`task-summary` 三个 testid 的计数**恒为 0**；`turn-group-title` 数量**恒等于** `turn-group` 数量（同一元素承载相位与轮标题）。审批待决时画布的顶层子节点只有 `DIV`（画布头）、`tablist`、`message-row`、`turn-block`。

运行中父行会走秒：`· 4s···` →（1.504s 后）`· 5s···`。结束态元信息为 `用时 Ns · N 步 · N 次工具调用[ · 该轮统计]`，零项省略（第 1 轮没有文件/命令统计）。

## 3. 折叠与展开（真实数据）

- 7 轮全部 `data-open="false"`，每轮父行恰有 1 个 `button[aria-expanded]` 与 1 个 chevron（`transition-transform` 的 svg）。运行中的最新轮同样折叠：`data-running="true"`、`aria-expanded="false"`、子行 `tool-row` 计数 0。
- 展开第 4 轮：`turn-block` 子节点顺序变为 `["region", "turn-group"]`（子行容器在父行之前）；出现 5 条 `tool-row` + 3 条 `reasoning-row`；每条子行自身 `aria-expanded="false"` 且无 `role="region"`；子行标题为 `已执行命令 · bash` / `已读取文件 · read` / `已搜索代码 · grep` / `已写入文件 · write` / `已搜索代码 · grep`，`data-name` 依次 bash/read/grep/write/grep。
- 展开前后，该轮及其之前的所有 `message-row`（含用户与助手）`offsetTop` 差值均为 **0**、始终可见；`message-row` 总数维持 15。Esc 收起后父行回 `false`，`document.activeElement` 是该 disclosure 按钮。

## 4. 扫光与静态

运行中（真实工具执行期）父标题：`animation-name: status-sweep`、`animation-duration: 1.6s`、`animation-timing-function: linear`、`background-clip: text`、背景渐变 `rgb(140,140,140) → rgb(163,163,163) 50% → rgb(140,140,140)`（纯中性灰，无色相）。图标节点（`turn-group-icon`）`animation-name: none`、`background-clip: border-box`；木棉自带的高亮层 `kapok-sweep` 单独走 `icon-sweep` 遮罩（契约第 8 条）。

已结束的 7 轮标题：`animation-name: none`、`color: rgb(140,140,140)`（= `--fg-muted`）、`background-clip: border-box`；`position: static`。对比度（暗色 `--surface` = 10）：`--fg-muted` 5.89:1、`--fg-secondary` 7.85:1；浅色（surface 255）：`--fg-muted` 5.74:1、`--fg-secondary` 7.82:1，两套主题两端均 ≥ 4.5。

## 5. 图标与竖轴

- 父行图标 16×16；木棉 `clipPath` 下 6 条 `path`，静态层 `opacity 0.35`，运行中另加 `opacity 0.85` 的 `kapok-sweep`；整层 `aria-hidden="true"`。
- 展开体 `border-left-width: 1px`，展开体左缘 280，竖轴 = 292；第 4 轮 8 条子行图标左缘全为 293（与竖轴差 **+1**，在 ±1 内），尺寸均 16×16；消息左缘 256，不在竖轴上（引导线不穿消息）。
- 16px 可辨性（主观项）：3 倍像素密度截图（48×48）能看出木棉花形与分瓣轮廓，但六段在 16px 下相互粘连，判「**勉强可辨**」。

## 6. 减少动态效果与设置

运行中切到 `reducedMotion: reduce`：标题 `animation-name: none`、`background-image: none`、`color: rgb(140,140,140)`（可读，5.89:1）、`kapok-sweep` 为 `display: none`；元信息仍为 `· 5s···`。恢复 `no-preference` 后扫光重新出现。

设置面板无「自动折叠」开关（面板文本实测无该词），`localStorage` 只有 `minihns.web.token`，没有偏好键。

## 7. 判据结论

| 契约可观察行为 | 实测 | 判定 |
|---|---|---|
| 1 每轮一个轮尾父行、无会话级任务头、消息永不折叠 | 7 个 `turn-group`；`task-summary` 0；折叠/展开消息计数与位置不变 | PASS |
| 2 所有轮默认折叠、唯一 disclosure、子行容器在父行之前且子行仍收起 | 见 §3 | PASS |
| 3 结束态聚合标题、2 类省第二个「已」、>3 类带「等」、无计数 | 4 种构词实测逐字符合；任一标题不匹配 `\d` | PASS |
| 4 子行 `data-name` 为工具名、定稿 `结束态 · 工具名` | 5 条子行实测 | PASS |
| 5 无 `composer-status`/`status-row`、父行随内容滚动不吸顶 | 采样计数恒 0；滚动 120px 父行位移 120px、`position: static` | PASS |
| 6 活跃轮扫光 1.6s linear、clipped text、中性色；旧轮 `--fg-muted` 全静；图标不跟扫 | 见 §4 | PASS |
| 7 16px 图标、子行图标对齐 12px 内缩轴、竖线不穿消息 | 见 §5 | PASS |
| 8 木棉六段与两层不透明度 | 6 条 path、0.35 / 0.85、`aria-hidden` | PASS |
| 9 时长锚客户端首见并走秒 | `· 4s···` → `· 5s···`（1.5s） | PASS |
| 10 父行元信息格式、零项省略、等宽数字 | 见 §1 表 | PASS |
| 11 设置无自动折叠、localStorage 无该键、两主题对比度 ≥4.5 | 见 §4、§6 | PASS |

## 8. mock 补测与未能复现的项

- **重试相位/重试行**：真实端点需要 429 或 5xx 才能产生 `model/retry`，本轮无法制造；既有 mock E2E 用重试/打断 fixture 断言「重试与被打断尝试」只作为展开体子行出现（不套卡片、不占状态行）。本轮复跑 `cd shell && npx playwright test e2e/v2-groups.spec.ts e2e/v1-visual.spec.ts` → **7 passed (11.5s)**（独立端口 19411/19421，未触碰 19451/19461）。因此「重试不在画布另起状态行」按 mock 补测记 PASS，「等待相位不另起行」按真实端点记 PASS。
- **未复现**：`document.hidden` 停表（契约第 9 条后半）需切后台标签，headless 下不做；不在 UAT 观察表内。

## 9. 结论

真实端点（OpenRouter `qwen/qwen4-35b-a3b`）下，轮级分组、轮尾父行即状态行、相位换词与走秒、四种结束态构词、单一状态元素、扫光与减少动效、16px 木棉与 12px 竖轴均与 `verification-contract.md` 的可观察行为 1–11 一致，**真实端点验收 PASS**，无 blocker。唯一偏差是题面举例的「多工具轮 `已执行命令和读取文件`」：本轮 bash 与 read 各 1 次时计数并列，按 `CATEGORY_ORDER`（read 先于 commands）得到 `已读取文件和执行命令`，仍符合契约「2 类 = `A和B`、第二个「已」省略」的规则，不计 FAIL（见 UAT 记录 U2.1 备注）。
