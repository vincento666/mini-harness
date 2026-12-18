# session-hierarchy-dsh 验证记录

- 基线：`integration/nightly-2026-12-18` @ `24db8fe`
- 分支：`change/session-hierarchy-dsh`
- 范围（三轮，同一分支按提交分开）：
  1. 主会话区层级与图标对齐 dsh：轮标题是唯一 disclosure、正文不折叠、无「步骤 N」占位、保留 step 图标之间的竖线、事件语义图标；
  2. 收口三处并接两件新事：展开态恢复本轮统计、删掉无消费者的交互/步骤样式与第二套口径、修 `interaction-summary-collapse` 的规格漂移与 `v15-attachments` 的跨 change 触碰；新事是「启动落在门户」与「provider 图标三处投放」；
  3. 三条裁决 + 需求 A/B + 顺带两件：展开态去掉常量「1 轮」、轮标题只响应文字、自定义端点维持主机名 monogram；底部加 TTFT、左侧交互记录时间轴刻度；证据截图改显式开关、跑通 `openspec validate`。

## 门禁实测（第二轮，改动全落盘后）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `cd shell && npx tsc --noEmit` | 通过（退出码 0） |
| 构建 | `cd shell && npm run build` | 通过（退出码 0） |
| 单测 | `cd shell && UV_FROZEN=1 npx vitest run` | 85 文件 / 678 用例全过 |
| e2e | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.config.ts` | 79 passed / 5 skipped（跳过的是证据截图 spec，默认不重写 `docs/verification`） |

> `UV_FROZEN=1` 只用于绕开本机 `uv run` 在无网时重新解析 `aiohttp` 的失败；不是代码改动。

## 门禁实测（第三轮，改动全落盘后）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `cd shell && npx tsc --noEmit` | 通过（退出码 0） |
| 构建 | `cd shell && npm run build` | 通过（退出码 0） |
| 单测 | `cd shell && UV_FROZEN=1 npx vitest run` | 88 文件 / 697 用例全过 |
| e2e | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.config.ts` | 82 passed / 5 skipped；跑完 `git status` 干净，`docs/verification/` 下没有任何文件被重写 |

### `openspec validate`（本轮装上 CLI 后首次实跑）

- 安装方式：`npx --yes @fission-ai/openspec`，版本 **2.4.1**（不落盘、不进 `package.json`）。
- `npx --yes @fission-ai/openspec validate interaction-summary-collapse` → **退出码 0**，无 `ERROR`。
- `npx --yes @fission-ai/openspec validate interaction-summary-collapse --strict` → **退出码 1**，但**没有 `ERROR`**：三条失败全是 `Requirement text is very long (>500 characters)` 的既有告警（全仓 `--all --strict` 同样因这类长度告警有 31 项失败，`spec/bash-tool` 等 8 项通过）。
- 首次跑出的一条**真 ERROR** 已修：`MODIFIED "过程状态行与轮完成折叠"` 少带了原规格里的场景 `点开父行不解开子行`（上一轮重写时把它改名成「点开轮标题不解开过程行详情」，MODIFIED 整块替换时等于删场景）。已把场景标题改回原名。

## 独立验收 ISSUES 就地修复（2026-12-18，验收结论 ISSUES）

| 编号 | 问题 | 处理 | 判据（可执行） |
|---|---|---|---|
| I-1 | 无 usage 时底部只画「—」，TTFT 组整块不出现，「…」是死代码 | TTFT 组提到与 `rateSpan` 同级，无 usage 分支也渲染；`ttft === null` 时才不画（无样本） | `UsageBar.test`「没有 usage 但请求已发出时，TTFT 独立显示 …（流式态可达）」 |
| I-2 | 规格仍 SHALL 要求统计含「1 轮」、仍把 `turn-group` 写成按钮 | spec 两处 Requirement 改成「行容器 `div` + 内层 `turn-title-button`」与「去掉常量 1 轮」；tasks M3、proposal、design 同步 | `openspec validate interaction-summary-collapse` → `is valid`（无 ERROR） |
| I-3 | `TTFT` / `时间轴` / `刻度` 在 openspec 里零增量 | 新增 4 条 ADDED Requirement 共 11 个 Scenario：底部 TTFT 指标、左侧交互记录时间轴、动效时长 token、轮标题的可点区域（原「轮标题与过程行」拆成 4 条以过 500 字限制） | 同上；`grep -c TTFT` 在 spec 里非 0 |
| I-4 | `--duration-fast` 只在 `docs/prototype/tokens.css` 有定义，出货 CSS 38 处过渡实测 `all 0s` | 出货 `shell/src/index.css` 补 `--duration-fast: 100ms` | `v2-groups` 钉 `.turn-chev`、`v18-timeline` 钉 `.timeline-dash` 的 computed `transition-duration` 每段都是 `0.1s` |

- 修完 `--strict` 只剩 2 条 **MODIFIED 的既有**长度告警（`过程状态行与轮完成折叠`、`Goal 目标区与轮次`）；本 change 新增文本已无长度告警。
- 同一类根因另有三处**已在本分支补齐**（见下「token 补齐」）：`--font-mono`、`--text-l2` / `--text-l3`。
- 过渡恢复后 `v10-align` 里「展开后箭头角度 = 0」会读到中间帧（-82°），已改成 `expect.poll` 等落定。

### token 补齐（同源，2026-12-18 同分支）

- `--font-mono` 补进出货 `shell/src/index.css`，族列表照抄 `docs/prototype/tokens.css`（7 处引用：`.profile-path`、`.session-meta code`、`.msg-body code`、`.artifact-path`、`.step-code`、`.approval-desc code`、`.settings-card-desc`）。
- `--text-l2` / `--text-l3` 是自造名，原型里也没有；按 label 梯级改成 `rgb(var(--label-secondary))`（`.skill-body`）与 `rgb(var(--label-tertiary))`（`.skill-layer`）。改名而不是新造 token：label 梯级本来就是 l1/l2/l3 的语义。
- 判据：
  - 新增 `shell/tests/shell_tokens.test.ts`（**在门禁内**）：shell.css / index.css 里每个 `var(--x)` 必须有定义或兜底值（运行时注入的 `--sidebar-width` / `--tree-depth` 靠兜底值放行），且 `--font-mono` 族列表以 `monospace` 收尾。
  - `v3-render`：行内 `code` 的 computed `font-family` 含 `monospace`、不含 `-apple-system`，`font-size` 12px（修复前计算值是正文 sans）。
  - `skills-settings-audit`：`.skill-layer` = `rgb(173, 178, 184)`、`.skill-body` = `rgb(207, 211, 214)`；该 spec 被 `testIgnore` 排除在门禁外，实测时去掉排除跑过一次。
- 变异验证：删掉 `--font-mono` 定义、把两处颜色改回 `var(--text-l3)` → `shell_tokens.test.ts` 两条全红、`v3-render` 红；还原后全绿。

## 截图

- 主会话层级 1440：[hierarchy-1440.png](hierarchy-1440.png)
- 主会话层级 720：[hierarchy-720.png](hierarchy-720.png)
- 设置遮罩 1440 / 720：[settings-1440.png](settings-1440.png)、[settings-720.png](settings-720.png)
- provider 图标 · composer 模型下拉：[provider-icons-1440.png](provider-icons-1440.png)
- provider 图标 · 设置列表：[provider-icons-settings-1440.png](provider-icons-settings-1440.png)
- provider 图标 · 表单头：[provider-icons-form-1440.png](provider-icons-form-1440.png)
- provider 图标 · 首次启动预设卡：[provider-icons-start-1440.png](provider-icons-start-1440.png)
- 交互记录时间轴 · hover 气泡（1440）：[timeline-hover-1440.png](timeline-hover-1440.png)
- 交互记录时间轴 · 选中态、无气泡（720）：[timeline-selected-720.png](timeline-selected-720.png)

> 第三轮重拍了 `hierarchy-1440.png` / `hierarchy-720.png`：左侧多了交互记录时间轴，底部统计多了 `TTFT 均值`。

重新生成：`cd shell && E2E_EVIDENCE=1 UV_FROZEN=1 npx playwright test -c playwright.config.ts session-hierarchy-audit`。

## 判据对照

1. 标题行只有一个可点区域且位于左侧：`turn-group` 是行容器（`div`，持 `data-turn/data-running/data-open`），唯一的原生 `button` 是包着标题文字的 `turn-title-button`（持 `aria-expanded/aria-controls`）；图标与箭头 `pointer-events:none`，点图标 / 箭头 / 行尾空白都不开合（`v2-groups` 用坐标点击钉住），整行 hover 底色恒为 `rgba(0, 0, 0, 0)`，只有标题文字 hover 升色。
2. 正文不在折叠容器内：`message-row` 永不进入 `[role="region"]` 或 `turn-block`；轮标题收起时最终回复仍可见。
3. 无步骤占位文案：`StepGroup` 与其「步骤 N」已删除；画布不存在 `step-*` 测试节点。
4. 图标口径：主会话区只用 `data-icon` 事件语义图标；`kapok-icon` 只允许出现在 composer 左上相位与侧栏品牌。
5. 缩进：轮标题、思考行、工具行标题同一条左缘（e2e 断言 `toBeCloseTo`）；只有末端行展开体再缩进 12px。
6. 设置浮窗：遮罩 `fixed inset-0`、不透明度 1、`z-dialog` 高于侧栏/主列/画布、浮窗居中、点遮罩与 Esc 均可关。
7. 展开态统计：`turn-stats` 只在展开体里出现（收起态 `toHaveCount(0)`），文案为 `N 步 · N 次工具调用 · N 个文件`（常量「1 轮」已去掉），有定稿步时补 `回合均值 N token/s`；收起态标题恒等于标题文本、不含 `token/s`（单测与 e2e 双钉）。`e2e/v2-groups.spec.ts` 同时在展开体顺序里钉住 `["turn-stats", "reasoning-row", "tool-row"]`。
8. 单一统计口径：`TurnGroupRow` 只有 `steps` / `counts` / `files`；工具调用数 = `counts` 求和、文件数 = 成功 `write`/`edit` 去重路径（`tests/core/transcript.test.ts`）；`InteractionView` 只剩六个字段，`object keys` 单测钉住不再有 `metrics`。
9. 启动落在门户：`e2e/v17-portal-start.spec.ts` 进会话 → `page.reload()` → `canvas-empty` 可见、`session-canvas` 计数 0、侧栏会话项仍在，再点进画布仍能打开。
10. provider 图标：`ProviderIcon` 单测钉四家品牌、16px、`aria-hidden`、`Claude`/`gpt-4.1` 别名、monogram 的稳定性与换名换色、端点数不到名字时取主机名首字母；`e2e/v18-provider-icons.spec.ts` 钉三处投放（下拉每行、设置列表与表单头、自定义走 monogram），`start-onboarding` 钉首次启动预设卡用品牌 mark。
11. TTFT：`metering.sessionTtft` 取每步 `model/request` → 该步首个 `assistant/chunk` 的墙钟差，**只对已完成（已定稿）的步**求均值，缺任一端或时钟回拨的步不进样本，流式中标 `running` 且显示 `…`（**没有 usage 时也独立可见**，不是只活在 hasUsage 分支里）；单测钉 300/500ms → 400ms、未定稿步不计 0、无样本 → `null`、文案 999ms → `999 ms` / 1000ms → `1.0 s`；`s5-accounting` 用夹具两轮 1s 与 3s 钉住「TTFT 均值 2.0 s」。
12. 交互记录时间轴：`core/timeline` 一条用户消息一个刻度、回答取该段最后一条助手消息、摘要压平并按 30/50 字截断、无 `seq` 的基线行不进刻度（单测）；`v18-timeline` 钉刻度数、纵向顺序、三档长度（选中 > hover > 常态）、气泡只在 hover 出现且「时间顶部左对齐 + 用户摘要 400 字重 + 回答更小更淡」、选中态不弹气泡、Tab 聚焦只给 `outline` 不弹气泡、点击刻度把该消息滚到画布上部（`scrollTop` 变小且行顶落在 48px 内）。

## 「启动落在门户」的定位结论

壳里没有 URL 路由，也没有把 `currentSessionId` 写进 localStorage / 宿主快照再恢复的路径：`currentSessionId === null` 时画布直接渲染 `canvas-empty` 门户。因此**不需要改源码**，只需把行为钉住（`v17-portal-start`）。历史仍从侧栏进，符合要求。

## 与 dsh 的偏离

- 手头没有 dsh 会话区的可执行一手实现/截图，只能按用户给出的现状图与文字对齐；层级采用「轮标题 → 过程行」两层。
- 过程行仍保留右侧「详情 / 查看变更」动作与展开箭头；只有轮标题做到「标题 + 箭头」全左对齐。
- 纯正文轮不画折叠行；只有思考的轮用「分析」作为轮标题，dsh 对这类轮是否也保留聚合标题未核实。
- 轮标题的图标取该轮主导工具分类；同一轮混合多类工具时只显示主导类图标，dsh 的聚合图标口径未核实。
- 正文与过程行按事件流同级交错；旧实现把中间正文收进交互容器，本轮改为始终可见。
- 展开态统计只剩「N 步 · N 次工具调用 · N 个文件」与回合均值速率：层级已按轮展开，「1 轮」在这个结构里是常量，本轮按裁决删除。
- TTFT 取「已完成回合」的均值：未定稿的步只置 `running`、不把「首块还没到」算成 0；dsh 的底部统计是否有同名指标未核实，这里的口径是按用户给的定义写的。
- 交互记录时间轴是本轮新加的自有件：dsh 的对应实现未核实（手头没有一手截图/可执行入口），刻度纵向位置按消息在滚动内容里的相对高度，量不到时退回等距；气泡只在 hover 出现、键盘聚焦只给焦点环。
- 时间轴在「事件 / 轨迹」视图下不出现（那两屏没有可定位的消息行）。
- provider 品牌 SVG：OpenAI 用官网 `favicon.svg`（裁到 knot 的 viewBox），DeepSeek / Anthropic / OpenRouter 用 Simple Icons（CC0）。四家都取到了可用 mark，**没有**出现「拿不到可商用 SVG」而必须 monogram 兜底的情况；monogram 只服务自定义端点。
- 自定义端点的 monogram 名字取端点主机名（`https://lab.example.com/v1` → `L`），否则所有自定义 provider 都从 `https` 取到同一个字母、哈希配色失去区分度；认品牌时仍按整串匹配，所以 `https://api.deepseek.com` 这类自定义端点会显示鲸鱼而不是 monogram。

## 跨 change 触碰（验收时请单独看）

- `shell/e2e/v15-attachments.spec.ts` 属于 `composer-attachments` 那条 change。它原有的 mock 附件 id（`att-1`）被宿主 `POST /messages` 校验拒绝（400），基线就红；本轮改为真实 `/attachments` 上传，**断言的语义值不变**。代码里已就地写注释说明原因，本文件与 PR 描述同步标注，避免被当成层级改动引入的回归。

## 坏味道

- 证据截图目录与 spec 生命周期耦合：本轮已改成显式开关（`e2e/evidence.ts`，`E2E_EVIDENCE=1` 才写盘），默认跑全量 e2e 不再重写任何 `docs/verification/` 目录；出证据时显式打开。
- 设置浮窗依赖 `createPortal` 到 `body`；`.profile-wrap` 与 `.profile-popover` 的层级本轮才压回 token 层，历史上是硬编码 70/55。
- 证据截图里的工具行 `notes.txt` 呈警示红：fixture 让 mock 去 `read` 一个不存在的文件，宿主回 `PATH_NOT_FOUND`（会话日志 `seq 13`），`ToolRow` 对 `failed` 用 `text-red-300`——是既有失败语义，不是样式回归。为了让证据图看着「正常」去改 fixture 会掩盖真实状态，故保留并在此说明。
