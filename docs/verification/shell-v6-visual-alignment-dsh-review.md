# shell-v6-visual-alignment：契约与对齐复核（apply 之前）

- **复核者**：独立子代理（不参与实现，只读 + 写本文件）
- **输入（实际读到的路径）**：
  - `openspec/changes/shell-v6-visual-alignment/proposal.md`
  - `openspec/changes/shell-v6-visual-alignment/design.md`
  - `openspec/changes/shell-v6-visual-alignment/tasks.md`
  - `openspec/changes/shell-v6-visual-alignment/verification-contract.md`
  - `openspec/changes/shell-v6-visual-alignment/specs/web-shell/spec.md`
  - `openspec/specs/web-shell/spec.md`
  - `docs/process/devops-loop.md`（§0.4）
  - `docs/reference/dsh-alignment-checklist.md`
  - `docs/prd-web-shell.md`（§4.2 / §4.3 / §4.5.1 / §4.6 / §5 F5 / F12 / F16）
  - `docs/verification/shell-v6-visual-alignment-uat.md`
  - 壳现状：`shell/src/components/{Dialog,SettingsPanel,NewSessionPanel,NewWorkspacePanel,IconButton,Composer,UsageBar,UsageBillPanel,ProcessRow,TurnGroup,SessionCanvas,SessionSidebar,MarkdownText,KapokIcon,ToolRow,ReasoningRow,icons}.tsx`、`shell/src/index.css`、`shell/src/core/metering.ts`、`shell/tailwind.config.js`
  - 测试与 E2E：`shell/tests/components/{UsageBar,UsageBillPanel,Replay,SessionSidebar,SidebarLayout,Settings,ComposerPermission,MarkdownText,SessionCanvas,ProcessRow,TurnGroup}.test.tsx`、`shell/tests/status-shimmer.test.ts`、`shell/e2e/{v1-visual,v3-render,composer,permission-switch,s3-view,s5-accounting,s6-session}.spec.ts`
  - 宿主事实：`src/mini_harness/loop/turn_loop.py`、`src/mini_harness/session/host.py`、`shell/tests/fixtures/{mock-turn,usage-real}.jsonl`
  - DSH 一手：`/tmp/dsh-v6-css/{InputBar,ContextMeter,SessionPanel,MarkdownText,UserMessageBubble,TurnProcessNodeView,ReasoningRow,TurnUsagePanel}.module.css`；另从 `/Applications/DeepSeek Harness.app/Contents/Resources/app.asar` 只读取出 `DisclosureRow.module.css`、`ToolRow.module.css`、`base.css`（DSH 版本由 `Info.plist` 读取：`CFBundleShortVersionString = 0.3.0-rc.2`，`CFBundleVersion = 0.3.0-rc.2`）
- **结构校验**：
  - `openspec validate shell-v6-visual-alignment --strict` → `Change 'shell-v6-visual-alignment' is valid`（退出码 0）
  - 附：`openspec validate --all --strict` → `Totals: 35 passed, 0 failed (35 items)`（仅验形状，不能发现跨 Requirement 语义冲突）

## 结论

**BLOCK**：delta 自身的语法有效，但存在 3 个 blocker（轮计数字段名与宿主事实不符、主规格两处未同步的绝对句会与 delta 形成互相矛盾的 MUST）与 9 个 major（DSH 几何像素值/圆角 token 被误当成同值、契约缺 DSH 一手赋值点与两条弱判据、任务漏掉必需测试迁移与 PRD 同步、Markdown 嵌套列表值漏实现）。**blocker 3 条、major 9 条、minor 9 条。**

## 一、六项检查

### 1.1 可观察行为 → 判据 → 坏法 → 断言值

| 可观察行为（verification-contract §0） | 对应判据（§判据表） | 坏法清单 | 断言值 | 结论 |
|---|---|---|---|---|
| 1 设置浮窗单层（含四个 `Dialog`、内容面、焦点/Tab/Esc/遮罩/不撑开侧栏） | 「设置单层」「设置内容面去第二层」「gear 图标」 | 只删 role 留 `ownDialogRole`；内容面仍带 p-1/border/bg；两个关闭按钮；焦点落首个输入 | `getAllByRole("dialog")` 长度 1 且 testid 为 `settings-dialog`；`settings-panel` 无 role/aria-modal；`settings-close` 数量 0、`dialog-close` 数量 1；activeElement 为 `dialog-close`；Esc 回焦 `settings-open`；其余三浮窗 testid 对应 | 判据有缺口（见 M3、M9、m1） |
| 2 composer 卡与卡下统计行 | 「composer 卡几何」「卡内上下与卡下统计」「底行顺序与圆按钮」「统计行文本」「占用条迁移到账单」 | 三段堆叠/输入带描边/`overflow-hidden` 裁浮层；统计仍在输入上方；接管时仍渲卡；chip 顺序反；方角 28px；统计行仍渲占用条/四桶；轮步算错；命中率格式错；无 usage 仍渲 toggle | 卡 `border-radius: 8px`、`border-top-width: 1px`、`background == --surface`、`padding-top: 8px`、`gap: 12px`、`overflow != hidden`；输入四边 border 0 / min-height 36 / 14px / 24px / padding 4 8 0 14；`input.bottom <= tools.top`，`usage-bar.top >= card.bottom`；接管时 `composer-card` 0、`approval-bar` 有、`usage-bar` 在接管条下；`permission.x < model.x < send.x`；32×32、9999px；460/461 `.chip-label` 显隐；统计文本正则与各锚点值；统计行内四桶/occupancy 数量 0，打开账单后出现且等值；81/96 阈值与 title 三值 | 判据有缺口（见 M4、m2、m8） |
| 3 过程行与共享扫光 | 「过程行几何」「共享扫光时钟」「扫光源码约束」 | 行高 32px；hover 出整块底色；展开体仍有 border-l；子行间距/内距错；四处各自挂 animation；相位漂移；子行挂载晚从 0 起；reduced-motion 仍动；端点引入色相/hex | 摘要行 24±1px、左右 padding 8px、hover 前后 surface 透明；hover summary/图标升档；展开体 margin-left 24 / border-left 0 / padding 4 0 4 4 / 透明；相邻子行 top 差 = 行高 + 2px；chevron 90°；活跃 `turn-block` animation-name/duration/linear/infinite；四处 `--sweep-phase` 同刻相等、自身 animation none；非活跃无动画；reduced-motion 全静止；CSS 静态约束 | 基本可证伪；补 `border-radius:0`（m7） |
| 4 Markdown 节奏与用户消息 | 「Markdown 节奏」「用户消息与助手正文」 | 类名换了值没生效；链接仍默认下划线；hr 仍 1px；inline code 无边框；标题三级字号；用户消息仍 6px/无底色；助手被误加底色/边框 | E2E：p margin 16 0；h2/h3 32 0 16；h4 16 0；ul/ol margin 16 0、padding-left 18、相邻 li margin-top 6；blockquote border-left 2、padding-left 14、margin-top 16；hr height 0.5、margin 32 0、border 0；inline code border 0.5、padding 0 5、radius 4；链接默认 none、hover/focus underline+dotted+offset 3px；两组字号不同；用户气泡 bg `--surface-raised`、radius 12px、padding 10 16、border 0；助手透明/无边框/无圆角 | 值可证伪；缺嵌套列表 4px（M8）；缺气泡 line-height 22（M1） |
| 5 侧栏会话行 | 「侧栏会话行」 | 两行/卡片底；hover 时间仍在又多按钮；按钮静置可见；turns 徽标仍在；focus 不出按钮；菜单打开后时间又出现 | 行高 28±1px；静置行背景透明、`session-time-*` visible、`session-menu-*` hidden；hover 后行底 `--surface-hover`、时间 hidden、按钮 visible 且 24×24；移开恢复；Tab 聚焦行内控件同样置换；菜单打开移开指针按钮仍显示且行保持底色；`session-turns-*` 0；菜单项/aria-expanded 不变 | 判据可证伪；缺行圆角值断言（M1） |
| 6 范围（零协议） | 「范围（零协议）」 | 顺手改 `src/` 或日志字段；新增 durable 事件 | `git diff --name-only main...HEAD -- src/` 为空；真实 host `/api/health` `protocol == 1`；事件类型无新增；`openspec validate --all --strict` 34 项全绿（收尾归档后） | 命令可证伪；两处 diff 写法不一致（m3） |

### 1.2 六项检查逐项表

| 检查项 | 结论 | 说明 / 依据 |
|---|---|---|
| ① 可追溯 | **有 GAP（minor）** | 目标句与可观察行为列表漏了「设置入口齿轮图标」（只在判据表有行，行为 1–6 未列）；行为 1 列出的 Tab 陷阱 / 遮罩关闭 / 侧栏 `scrollHeight` 不变在判据表中没有对应断言或既有测试引用（`permission-switch.spec.ts` 仅覆盖 `scrollHeight` 与居中，无 Tab 陷阱）；其余 5 条行为→判据→断言均可对上（M9、m1）。 |
| ② 可证伪 | **有 GAP（major）** | 大多数断言钉计算样式/坐标/文本值，可失败；但「设置内容面去第二层」的断言只查 `border-width: 0px` 与 `background-color` 透明或等于 Dialog，`SettingsPanel` 现为 `bg-surface`（与 Dialog 相同）+ `p-1`，即使保留第二层内距也会通过（M3）；统计行文本正则 `/^\d+ 轮 \d+ 步 · .* \d+ tok · ...$/` 在合法“无速率段”场景下必失败，与括号「速率段按实际存在」矛盾（M4）；「无 window/usage 时账单内也没有占用条」在无 usage 时没有 `usage-toggle` 无法打开面板，不可观察（m2）。 |
| ③ 坏法覆盖 | **通过（有 minor 补强）** | 契约有 8 条变异种子 + 每条判据的坏法清单，覆盖设置假单层、统计行开门条件、占用条迁移半拉子、假同步、hover 置换漂移、Markdown 只看类名、过程行 hover 残留、约束型变异；建议补 `usage-folded` 无 usage 残留与过程行 `rounded-md` 残留两个断言（m7、m8）。 |
| ④ 范围 | **通过（有 1 处措辞不实）** | 「不验什么」覆盖了不改协议/账单行为/DSH deferred/像素复刻/表格等，未见实现步骤混入；但「安全所依赖的事实」写「本 change 不触碰围栏 / 审批 / 日志 / 网络」——本 change 实际改动风险确认 `Dialog` 外壳与权限 chip 位置（语义不变），建议改为「不改审批/权限语义与协议、不写日志」。 |
| ⑤ 可读 | **通过** | 目标句能被非实现者读懂（壳、composer、过程行、Markdown 正文、设置浮窗、侧栏会话行、不改协议/日志/内核）；仅「DSH 一手实现」缺少一句指向 proposal 的来源索引，属可读性轻微。 |
| ⑥ 对齐 | **有 GAP（major）** | `verification-contract.md` 全文没有给出任何 DSH 一手文件名/赋值规则（只在目标句与「Markdown 与 DSH 一致」提 DSH），违反 `docs/process/devops-loop.md:44`「同名机制要指到一手实现的赋值点，指不到写无对照」；且经一手核对，DSH 圆角 token 的实际像素值与 Tailwind 类不同名值（M1），提案把不一致项归入 `aligned`。 |

### 1.3 GAPS 列表

| ID | severity | 位置 | 缺口 | 处置建议 |
|---|---|---|---|---|
| B1 | **blocker** | `openspec/changes/shell-v6-visual-alignment/design.md:47`、`specs/web-shell/spec.md:182`、`tasks.md:20`、`proposal.md:49` | 轮计数写成「去重 `turn/start.payload.turn`」，但宿主 `turn/start` 的 payload 字段实际是 `turn_id`（`src/mini_harness/loop/turn_loop.py:1237-1240`；`shell/tests/fixtures/mock-turn.jsonl:2` 为 `{"turn_id":"s1"}`；现有 `shell/src/core/metering.ts:347-349` 用的也是 `payload.turn_id`）。照此实现 `payload.turn` 全为 `undefined`，去重后恒为 1 轮 | 四份文档统一改为「轮 = 已加载记录里 `turn/start` 条数；若去重则按 `payload.turn_id`（缺失时按出现顺序编号），与 `turnUsage` 的兜底一致」；单测加「2 条不同 `turn_id`」与「缺 `turn_id`」两例 |
| B2 | **blocker** | `openspec/specs/web-shell/spec.md:1158`、`:1165-1168` | 主规格「历史回放与列表呈现」仍要求「左栏会话项 SHALL 显示…`turns` 徽标」「turns=3 显示『3 轮』」，且不在本 change 的 MODIFIED 列表里；归档后与「会话列表、新建与关闭」的「MUST NOT 渲染 turns 徽标（`session-turns-*` 移除）」直接互斥 | 在 delta 增加对「历史回放与列表呈现」的 MODIFIED（删除 turns 徽标条款与「轮次徽标与时间」场景改为相对时间场景），或把该条款并入「会话列表、新建与关闭」后在主规格删除 |
| B3 | **blocker** | `openspec/specs/web-shell/spec.md:237`（「会话头」Requirement 末尾残留场景「设置浮窗不撑开侧栏」） | 该场景仍要求「出现 `role="dialog"`、`aria-modal="true"` 的 `settings-panel`」，与 delta「`settings-panel` MUST NOT 带 `role="dialog"`，role 只在 `settings-dialog`」互斥；delta 只 MODIFIED「设置面板与主题」，未覆盖挂在「会话头」下的这组残留场景 | 把 `openspec/specs/web-shell/spec.md:219-272` 的残留设置/主题场景归并到「设置面板与主题」（或加 MODIFIED「会话头」删除它们），并把第 237 行改成 `settings-dialog` |
| M1 | **major** | `proposal.md:79-84`、`design.md:36-38,98-103,110,122`、`specs/web-shell/spec.md:5,46,484` | DSH 一手 `base.css`：`--dsw-radius-panel:28px`、`--dsw-radius-xl:20px`、`--dsw-radius-lg:16px`、`--dsw-radius-sm:8px`（`dsh-client-ui-theme/src/styles/base.css`），与 Tailwind 默认 `rounded-lg=8px`、`rounded-xl=12px`、`rounded=4px` 不同值。提案把 composer 卡（DSH `radius-panel` 28px vs mini 8px）、用户气泡（DSH `radius-xl` 20px vs mini 12px）、inline code（DSH `radius-sm` 8px vs mini 4px）、会话行（DSH `radius-sm` 8px vs design `rounded` 4px）列为 `aligned`，实际像素不一致且未记 `simplified`；会话行 delta 规格 `圆角 radius-sm` 与 mini 类名也歧义（`rounded-sm` 会变 2px）。另外 DSH `InputBar.card` 是 `border:0` + elevation hairline + `box-shadow: elevation-soft` + `background: specific-input-major`，mini 用 1px 投影边框 + `--surface`；DSH `.row` gap 12px vs mini 8px；DSH 气泡引述的 `line-height:22px` 在 design/spec 未落（继承 `text-sm` 为 20px） | 二选一并统一：① 按 DSH 实际值改（如气泡 `rounded-[20px] leading-[22px]`、卡按 28px 需人裁），或 ② 在 proposal「simplified」与 design 明确列出每个 token 的 DSH 值 / mini 值及理由；规格写成明确 px，不用 `radius-sm` 歧义词；补 `border` / `gap` / `line-height` 的取舍记录 |
| M2 | **major** | `verification-contract.md:5,12,32-48` | 契约每个 DSH 同名机制未指到一手赋值点（无文件名、无规则名）；只能靠 proposal 的 DSH 段间接追溯 | 在契约加「对齐」一小节或脚注，逐机制列 `InputBar.module.css .card/.input/.row/.primary/.select`、`UserMessageBubble.module.css .bubble`、`DisclosureRow.module.css .row`、`ToolRow.module.css .title/.summary`、`SessionPanel.module.css [data-session-panel-row]`、`MarkdownText.module.css`、`ContextMeter.module.css .trigger`，无对照项明写「无对照」 |
| M3 | **major** | `verification-contract.md:35` | 「设置内容面去第二层」断言只查 border 与背景色（透明或等于 Dialog）；`SettingsPanel` 的 `bg-surface` 与 Dialog 相同且自带 `p-1`，按现断言坏法「保留 p-1」可通过 | 增加内容面根节点计算样式 `padding-top/right/bottom/left == 0px`（四个面），并在坏法里加「保留 p-1/p-2 内距」；SessionSidebar 的 `SettingsPanel` 也可测与 Dialog 内边缘距离 16px 而非 20px |
| M4 | **major** | `verification-contract.md:40` | 统计行文本正则强制存在速率段（`· .* \d+ tok` 需要速率段的 `.* ` 与分隔符），但规格/设计允许速率缺失时连分隔符省略（`specs/web-shell/spec.md:182`），合法无速率输出会红；且「（速率段按实际存在）」与正则自相矛盾 | 拆成逐段断言，或把正则改为可选速率段（如 `/^\d+ 轮 \d+ 步(?: · (?!\d+ tok).+?)? · \d+ tok · 缓存 \d+\.\d% · ◷\d+%$/` 并用固定夹具验证有/无速率各一例） |
| M5 | **major** | `proposal.md:41-42,55`、`specs/web-shell/spec.md:265,281`、`tasks.md:11`、`verification-contract.md:34` | 「唯一关闭控件 / 关闭控件只有 dialog-close 一个 / 内容面 MUST NOT 自带关闭按钮」与必须保留的「取消」按钮冲突：`NewSessionPanel.tsx:275-276` 的「取消」调用 `onClose`；风险确认 `Composer.tsx:607-612` 的「取消」关闭浮窗，且权限规格明确要求取消可关。验收测试若按字面 assert「无第二关闭控件」会与必需功能冲突 | 统一措辞为「唯一的关闭图标控件 `dialog-close`；表单动作『取消』/『确认』不算关闭控件」，例外明确写入设置、新建会话、风险确认三处；任务 1.3/契约断言改为检查 `dialog-close` 唯一 + `settings-close` 0，而非泛称第二关闭控件 |
| M6 | **major** | `tasks.md:21-22`（2.6）、`shell/tests/components/Replay.test.tsx:140-141` | `Replay.test.tsx` 在渲染 `<Composer />` 后直接断言 `usage-input` / `usage-output` 存在；按规格二者迁移到 `UsageBillPanel` 后必挂，但任务 2.6 只列了 `UsageBar.test.tsx` 与 `Composer*.test.tsx`，未列 `Replay.test.tsx` | 在任务 2.6 增加 `Replay.test.tsx` 迁移（改点开 `usage-toggle` 后断言四桶/占用，保留游标前缀断言）；同时在 2.4 明确补 `UsageBillPanel.test.tsx` 对新锚点/占用条/title 的断言 |
| M7 | **major** | `tasks.md:48`（6.1）、`docs/prd-web-shell.md:207,555,624` | PRD 同步范围只列 §4.2/§4.3/§4.5.1/§4.6，但 PRD 还有与新布局互斥的绝对句：§4.2 第 207 行「底部：当前会话 token 计量条（F12）」；§5 F5 第 555 行「底行：模型 chip + 权限模式 chip…+ token 计量」；§5 F12 第 624 行「composer 右侧常驻计量…+ 窗口占用率小条」及占用条口径（未说移入账单） | 任务 6.1 与 proposal #8 的 PRD 列表补 §4.2 底部条、§5 F5、§5 F12；把底行顺序、统计行位置、占用条/四桶进入账单、turns 移出左栏同步改口 |
| M8 | **major** | `proposal.md:54`、`design.md:98-99`、`specs/web-shell/spec.md:484` | 提案承诺「嵌套列表上间距 4px」（DSH `MarkdownText.module.css` `.markdown li > :where(ul, ol) { margin-top: 4px }`），但 design 的列表类 `my-4 … [&>li+li]:mt-1.5` 没有嵌套列表规则，delta 规格也漏写；解析器支持两级嵌套时第二层会是 `margin-top: 16px` | 在 design 列表类补嵌套规则（如 `[&_li>ul]:mt-1`，或统一 `ul ul { margin-top: 4px }`），delta 规格补「嵌套列表上间距 4px」，契约「Markdown 节奏」加断言（嵌套 `ul` margin-top 4px） |
| M9 | **major** | `verification-contract.md:9,34` | 行为 1 明确列出「Tab 陷阱、遮罩关闭、不撑开侧栏不变」，但判据表对应行只断言 role/关闭按钮/初始焦点/Esc；现有测试中设置浮窗没有 Tab 陷阱用例（`SidebarLayout.test.tsx:74-83` 仅 Esc；`permission-switch.spec.ts:143-147` 仅 scrollHeight），行为无判据 | 在契约行补：Tab 首尾回绕断言（或引用/新增测试名）、点击遮罩关闭且无新请求、打开/关闭前后侧栏 `scrollHeight`/`scrollTop` 相等 |
| m1 | minor | `verification-contract.md:5,9-14,36` | 目标句与 6 条可观察行为均未提「设置入口齿轮图标」（`gear` 重画），只有判据表有行，可追溯性不完整 | 在行为 1 或行为列表加一条「设置入口 `gear` 为真齿轮」，或把目标句扩为「含设置入口图标」 |
| m2 | minor | `verification-contract.md:41` | 「无 window/usage 时账单内也没有占用条」在无 usage 时不可观察（无 `usage-toggle` 无法开面板） | 改为「有 usage 但无 `window` 时打开账单，面板内无 `usage-occupancy`/`reserve-line`」 |
| m3 | minor | `verification-contract.md:14,48`、`tasks.md:57` | 范围命令混用 `git diff main -- src/`、`git diff --name-only main...HEAD -- src/`、`git diff --name-only main -- src/`（两点/三点） | 统一成一条命令并在契约/任务引用同一写法 |
| m4 | minor | `specs/web-shell/spec.md:480` | MODIFIED「正文 Markdown 子集与流式渲染」保留了上一 change 的句子「本 change 只把该白名单补上 `vbscript:` 与 `blob:`」，对本次不实（本次不改白名单） | 删除「本 change 只把…」括注，改为「沿用既有白名单（含 `vbscript:` / `blob:`）」 |
| m5 | minor | `proposal.md:49`、`design.md:47`、`specs/web-shell/spec.md:182` | 步计数口径提案写「带 `step_id` 的 `model/request` / `model/response` 去重数」，design/spec/契约写 `collectUsage(records).steps.length`（只计带 usage 的响应）；进行中的 request-only 步是否计数不一致 | 统一采用一个口径（建议按 design/契约的 `collectUsage` 口径，并补一行说明「流式中尚未响应不计步」或反之） |
| m6 | minor | `proposal.md:9,76`、`design.md:1` 引用的 DSH 来源 | 版本写成 `0.3.0-rc.1`，本机 `Info.plist` 实际 `CFBundleShortVersionString` / `CFBundleVersion` 均为 `0.3.0-rc.2` | 统一改为 `0.3.0-rc.2`（或在证据处注明 asar 所属版本） |
| m7 | minor | `specs/web-shell/spec.md:325`、`verification-contract.md:42` | 过程行摘要去掉 `rounded-md`（design:72 / tasks:31）但 delta 规格只列「无边框无阴影无底色」未明说摘要无圆角，契约断言也不查 `border-radius: 0`，残留 `rounded-md` 的坏法可活 | 在 delta 过程行规格加「摘要行无圆角」，契约「过程行几何」加 `border-radius: 0px` 断言 |
| m8 | minor | `design.md:53`、`tasks.md:18-22`、`verification-contract.md:40` | delta 规格 `specs/web-shell/spec.md:182` 要求无 usage 时「MUST NOT 渲染…与分页注记」，但 design 3.2 与任务 2.3/2.6 未写 `usage-folded` 在无 usage 时的省略，契约空态断言也未查 | design 3.2 无 usage 分支补「不渲染 `usage-folded`」，契约空态断言加 `queryByTestId("usage-folded") == null`，任务 2.6 加入该断言 |
| m9 | minor | `tasks.md:31`（3.6）、`shell/e2e/v1-visual.spec.ts:102-176` | 任务 3.6 写「`v1-visual.spec.ts` 扩量」，但既有过程行测试仍断言 32–36px、圆角 6px、`border-left-width: 1px`、hover 后 `--surface-hover`；若只「扩量」不改写旧断言，旧测试必红（虽门禁会暴露，但任务表述不准确） | 3.6 明写「改写既有过程行断言（32–36→24±1、圆角 6→0、border-left 1→0、hover 底色 surface-hover→透明）并扩量」 |

## 二、DSH 十项

> 一手来源：`/tmp/dsh-v6-css/` 下各 CSS 模块 + 从本机 app.asar 取出的 `dsh-client-ui-primitives/.../DisclosureRow.module.css`、`dsh-client-ui-tool/.../ToolRow.module.css`、`dsh-client-ui-theme/.../base.css`；DSH 安装版本 `0.3.0-rc.2`（`Info.plist`）。

| 项 | DSH 一手事实（文件 / 规则） | mini 本 change | 结论 |
|---|---|---|---|
| 1 形状 Shape | `InputBar.module.css .card`：`gap:12px; padding-top:8px; border:0; --dsw-elevation-stroke-color: border-l2; box-shadow: elevation-soft; border-radius: var(--dsw-radius-panel)=28px; background: specific-input-major`；`.input`：`min-height:36px; padding:4px 8px 0 14px; font-size:14px; line-height:24px`；`.row`：`padding:4px 8px 8px; gap:12px; container-type:inline-size`；`.select`：`height:28px; padding:0 20px 0 8px; font-size:13px; line-height:20px; font-weight:500`；`.primary/.add`：32×32/`999px`；`UserMessageBubble.module.css .bubble`：`border-radius: var(--dsw-radius-xl)=20px; padding:10px 16px; line-height:22px`；`DisclosureRow.module.css .row`：`height:24px; color: label-tertiary`；`ToolRow.module.css .title/.summary`：13px/24px；`SessionPanel.module.css [data-session-panel-row]`：`min-height:28px; padding:0 6px; border-radius: radius-sm=8px; font: xs-13`；`ContextMeter.module.css .trigger`：`padding:1px 8px; font-size: calc(13px - 1px)=12px; tabular-nums`；`MarkdownText.module.css`：p/h1-h3/h4/ul/li/blockquote/hr/`code` 各规则；`base.css` 圆角 token 28/20/16/8/4 | 几何数值大体照搬（卡 8px 非 28px、气泡 12px 非 20px、行内 code 4px 非 8px、会话行 4px 非 8px）；卡用 1px 布局边框 + `--surface`，非 hairline + soft shadow + `specific-input-major`；底行 gap 8px 非 12px；气泡未设 22px 行高；过程行摘要 14px/元信息 12px（DSH 13px/24px） | `simplified`（逐项差异须在 proposal「simplified」补记并人裁；不能算全 `aligned`） |
| 2 机制 Mechanism | `SessionPanel.module.css`：`@media (hover:hover) [data-session-panel-row] > [data-row-part='menu'] { opacity:0 }`，`row:hover > menu, row:focus-within > menu { opacity:1 }`，`:has(> menu [aria-expanded='true']) { background: interactive-bg-hover }` 且 menu `opacity:1`；`InputBar.module.css .row { container-type:inline-size }` 与 `@container (max-width:560px)`；DSH 扫光在自身样式（`.summary[data-streaming]` 等）独立实现 | `TurnGroup` 活跃 `turn-block` 挂唯一 `.sweep-host`，CSS `@property --sweep-phase` 继承给标题/图标/木棉四处只消费变量；会话行 `group-hover` / `focus-within` / `data-menu-open` 同槽时间↔菜单互换；`.composer-tools` 保留 `container-type:inline-size` + `@container (max-width:460px)` 隐藏 `.chip-label`；hover/focus/menu 打开规则与 DSH 语义同构，但扫光时钟与同槽互换是 mini 自定机制 | `simplified`（机制差异均为已记录取舍，但需在 design/tasks 明确保持 DSH 的 `@media (hover:hover)` 行为或说明触屏差异） |
| 3 语义 Semantics | `ContextMeter.module.css .trigger` 的百分比/`tabular-nums`；`DisclosureRow.module.css .row` 静置 `label-tertiary`、hover `label-secondary`、无背景；`SessionPanel.module.css` 打开菜单保持行底与触发器可见；`MarkdownText.module.css a`：默认 `text-decoration:none`，`:hover`/`:focus` `underline dotted` + `text-underline-offset:3px`；`hr`、`blockquote`、`ul/li` 边距语义 | 约定语义相同：统计行 12px/`--fg-muted`/`tabular-nums`；>80% 琥珀、>95% 红 + `occupancy-risk`；过程行 hover 透明底 + 文字升一档；会话行静置时间可见、hover/focus/menu 打开换按钮且菜单打开保持底色；Markdown 链接静置无下划线、hover/focus-visible 点线 offset 3px；占用率 `window <= 0`/无 usage 不渲染 | `aligned`（数值语义与状态切换语义对齐；链接 DSH 为 `:focus`、mini 为 `:focus-visible`，差异轻微） |
| 4 不变量 Invariants | `DisclosureRow.module.css .row { color: label-tertiary; transition: color 100ms }` 无 background；`SessionPanel.module.css` 行 `min-height:28px`；`UserMessageBubble.module.css .bubble` 无 border、`radius-xl`/padding；`TurnProcessNodeView.module.css .root`：`height:33px; padding-bottom:8px; border-bottom:0.5px solid border-l2` | 不变量由 `ProcessRow.tsx` / `TurnGroup.tsx` / `SessionSidebar.tsx` / `SessionCanvas.tsx` 与 index.css 执行：过程摘要行 24px、hover 透明底、展开体无引导线；会话行 28px；气泡带底色/圆角/无描边；设置单 dialog；零协议（不改 `src/`、不新增事件）。但不引入 DSH `TurnProcessNodeView` 的 8px 下内距 + 0.5px 底线，过程行摘要字号/圆角也与 DSH 不同 | `simplified`（A–F 与协议不变量零触碰；过程行父行的 DSH 33px/底线被明确简化，需保留 design 的取舍说明） |
| 5 面 Surfaces | DSH 侧为纯 UI `*.module.css` 呈现，不触模型/日志/宿主面；`InputBar`/`SessionPanel`/`MarkdownText` 只读既有数据 | 仅改人机 UI 面（人看到的壳）；模型面、日志面、宿主面零改动（`git diff -- src/` 空、`protocol:1`）；会话列表、计量、设置仍只读既有 durable 投影/health/HTML 事实，未新增接口 | `aligned`（事实投影同源；本 change 无模型/日志/宿主面变化） |
| 6 失败与降级 Failure | `ContextMeter.module.css` 缺数据靠壳层不渲染；`MarkdownText.module.css` 纯 CSS；`DisclosureRow/ToolRow` `@media (prefers-reduced-motion: reduce)` 关过渡；`SessionPanel` 在 `@media (hover:hover)` 下才把 menu 置 `opacity:0`（触屏/无 hover 常显） | 无 usage → `—` 且不渲染 toggle/轮步/占用段，流式 `…` 仍显示；无 window/usage → 不渲染占用百分比/占用条；reduced-motion 停时钟、标题实色、图标去遮罩、木棉隐藏高亮层、`···` 保留；但 mini 在所有输入形态下都用 `visibility:hidden` 藏菜单，仅靠 `focus-within` 露出，触屏无 hover 时用户必须先用焦点触发行才看得到按钮（且点击会话行会关闭窄屏侧栏） | `simplified`（缺失数据降级与 reduce-motion 齐全；触屏/无 hover 下菜单可见性弱于 DSH 的 `@media (hover:hover)` 常显策略，需在 design 说明或加 coarse pointer 例外） |
| 7 组合与扩展 Composition | `InputBar.module.css .card`/`.scroll`/`.input` 消费 `--dsh-content-font-size`、`--dsh-content-font-delta`、`--dsh-composer-*`；`DisclosureRow.module.css`/`ToolRow.module.css`/`ReasoningRow.module.css` 消费 `--dsh-content-font-size-secondary`/`--dsh-content-font-delta` 字号轴；DSH 有 hero/docked 两态；主题 token 走 CSS 变量 | mini 固定尺寸，不接字体大小偏好轴；仍是 `textarea` + docked 单态；语义 token 仍只用既有 `--surface/-raised/-hover`、`--line`、`--fg*` 与既有 amber/red/emerald，不增删主题 token | `deferred`（触发条件：若后续引入字号/密度偏好、主题扩展或 hero/docked 形态，需把 DSH 字号轴与容器查询一起对照；当前按 proposal「明确不做」保留固定尺寸） |
| 8 资源与约束 Bounds | `InputBar.module.css .scroll { max-height: var(--dsh-composer-text-max-height); overflow-y:auto }`（14 行上限）；`.card { max-width: var(--dsh-composer-card-max-width) }`；`.select { max-width:220px }`；会话面板可 dock 最小 300px；`TurnProcess` 展开体高度上限 | mini 输入仍是 `textarea rows=3` + 外部画布滚动，不引入 14 行上限；侧栏固定 240px；气泡/卡片无显式 max-width；过程展开体上限沿用既有 141px；`.composer-tools` 460px 断点沿用 | `simplified`（上限差异已列 deferred/simplified：无 14 行上限、无 hero/docked、无 composer max-width；代价是长草稿由内部滚动/rows 决定，需在 design §8 与 proposal DSH 项写清触发条件） |
| 9 信任与授权 Trust | 本 change 一手 CSS 没有审批/权限授权规则可对照（DSH 权限/审批不在 `/tmp/dsh-v6-css/` 范围）；DSH `InputBar` 只管发送/选择 UI，不定义授权语义 | mini 权限模式 chip 从「模型右侧」移到「底行左侧」，风险确认浮窗仍要求勾选 + 确认，宿主能力开关、审批语义、请求体语义均不变（`permission-select` 仍由 durable 投影驱动）；未新增授权/放宽 | `deferred`（无一手对照；触发条件：后续 change 触碰审批/权限语义或 DSH 权限 UI 需先补一手来源；本 change 仅布局移动，不变更信任边界） |
| 10 回放与确定性 Replay | 本 change 无 DSH 日志/回放一手来源（DSH 侧只取 UI CSS）；DSH 的 `data-*` 渲染不落日志 | 本 change 不改日志、不改游标、不写 durable 事件；仅把 `UsageBar` 的展示数据从 `projection.records` 继续派生（回放时仍按 `seq <= cursor` 过滤，`Replay.test.tsx` 需按 M6 迁移），turns/steps 计数也只用已加载记录；客户端 UI 状态（打开账单、菜单、折叠）不持久化写入日志 | `deferred`（无一手 DSH 对照；触发条件：后续若改回放口径/日志 schema，再按 DSH + 宿主日志一侧复核；本 change 保持既有回放语义） |

## 三、规格一致性与覆盖缺口

1. **主规格残留的互斥绝对句（blocker）**
   - `openspec/specs/web-shell/spec.md:1158`：「左栏会话项 SHALL 显示状态点、标题、相对创建时间与 `turns` 徽标」及 `:1165-1168` 场景「turns=3 显示 3 轮」——与新规格 `MUST NOT 渲染 turns 徽标` 互斥；delta 未 MODIFIED「历史回放与列表呈现」（B2）。
   - `openspec/specs/web-shell/spec.md:237`（「会话头」Requirement 的残留场景「设置浮窗不撑开侧栏」）：要求 `settings-panel` 带 `role="dialog"`/`aria-modal`——与 delta「`settings-panel` MUST NOT 带 role」互斥；delta 未覆盖该残留场景（B3）。
   - 说明：主规格中 `过程行统一视觉`（`:1321,1326,1336`）、`composer 上方状态行…`（`:1407,1479`）、`设置面板与主题`（`:1059`）的旧绝对句位于本 change 已 MODIFIED 的 Requirement 内，会被 delta 替换；但上述两条位于未 MODIFIED 的 Requirement 内（或「会话头」残留块），不会被覆盖。
   - 附带既有不一致（非本 change 引入，不阻塞但归档时宜清）：`openspec/specs/web-shell/spec.md:1158` 的「状态点只呈现 running/idle/ended 三态，MUST NOT 虚构待决态」与现行为「当前会话可判待决」矛盾（已有 change 记录，但主规格仍并存）。

2. **旧锚点 / 旧判据检索结果**
   - `settings-close`：仅 `shell/src/components/SettingsPanel.tsx:158` 源码；测试未直接断言该 testid；任务 1.3 已覆盖删除。`settings-panel` 作 dialog 的测试断言在 `shell/tests/components/SidebarLayout.test.tsx:79-80`，任务 1.4 已列迁移。
   - `session-turns-*`：仅 `shell/src/components/SessionSidebar.tsx:410` 与 `shell/tests/components/SessionSidebar.test.tsx:243-244`；E2E 无引用；任务 5.3 已列迁移。
   - `usage-occupancy` / 四桶 `usage-input` 等：`shell/tests/components/UsageBar.test.tsx:31,41-45,57-73`（任务 2.6 覆盖）；`shell/tests/components/Replay.test.tsx:140-141` **未覆盖**（M6）；`shell/e2e/s3-view.spec.ts:51-56`、`s5-accounting.spec.ts:32-35`（任务 2.7 覆盖）；`UsageBillPanel.test.tsx` 未列新增断言（M6）。
   - `composer-tools` 位置：现无测试断言其几何/子控件顺序（`ComposerPermission.test.tsx:263-264` 只取 model/permission 做形态断言）；任务 2.2/2.6/2.7 覆盖新顺序与 E2E。旧 `Composer.tsx:425` 的 `.composer-tools` 位于输入区上方、`gap-1 pb-2`，任务 2.1 已覆盖。
   - 32–36px / 32px 过程行：`shell/e2e/v1-visual.spec.ts:102-176` 仍断言 32–36px、圆角 6px、border-left 1px、hover `--surface-hover`；任务 3.6 写「扩量」但未明说改写旧断言（m9）。`ProcessRow.tsx:19` 注释、「32px」文案也需同步。
   - `SettingsPanel` 旧 `onClose` prop：`shell/tests/components/Settings.test.tsx:58,72,87,103,124,135,148,159,170` 均传 `onClose`；任务 1.4 覆盖迁移。`NewSessionPanel.tsx:275` 的「取消」是第二关闭路径，见 M5。
   - `usage-folded` 无 usage 隐藏：主规格/旧 `UsageBar.tsx:76-78` 当前无 usage 也会渲染 `usage-folded`；delta 规格 `:182` 要求无 usage「不渲染分页注记」，但 design/tasks/契约未落（m8）。

3. **任务覆盖缺口**
   - 任务 2.6 漏 `Replay.test.tsx:140-141`（M6）；任务 2.4/2.6 未点名 `UsageBillPanel.test.tsx` 新断言（M6）。
   - 任务 3.6 未明确改写 `v1-visual.spec.ts` 既有旧值断言（m9）。
   - 任务 6.1 漏 PRD §4.2 底部计量条、§5 F5、§5 F12 的旧表述（M7）。
   - 任务 2.5 轮计数的 `payload.turn` 字段错误（B1）；任务 2.5 未定义流式中 request-only 步是否计步，与 proposal/design 口径不一（m5）。
   - `tasks.md:48` 6.1 要求「先检查与主规格无矛盾 → 改」，但主规格两处矛盾（B2/B3）不在任何任务或 delta 修改范围内，仅改 PRD 无法消除。

4. **UAT 骨架**
   - `docs/verification/shell-v6-visual-alignment-uat.md` 含 U1–U9，覆盖齿轮/单层设置、composer 分层、460 窄容器、账单四桶/占用条、过程行 24px 与无引导线、共享扫光、Markdown 节奏、用户气泡、侧栏行时间/菜单互换，均为可观察项；可补充 U1「打开瞬间焦点落 `dialog-close`」与 U4「账单内占用条 `data-level`/title 三值」的逐项观察点（验证契约已有对应 E2E，属补强）。

## 四、必须修改项（apply 前）

1. **blocker** `design.md:47` / `specs/web-shell/spec.md:182` / `tasks.md:20` / `proposal.md:49`：把 `turn/start.payload.turn` 全量改为真实字段 `turn_id`（或直接定义「轮 = `turn/start` 条数，去重键为 `payload.turn_id`，缺失时按出现顺序编号」），并在 `core/metering.ts` 单测用例中加多轮不同 `turn_id` 与缺字段两例；同时统一 proposal 的步计数口径为 `collectUsage().steps.length`（m5）。
2. **blocker** `openspec/specs/web-shell/spec.md:1158,1165-1168`：在 delta 增加「历史回放与列表呈现」MODIFIED，删除 `turns` 徽标条款与「轮次徽标与时间」场景（改为相对时间/菜单触发场景），消除归档后的互相矛盾 MUST。
3. **blocker** `openspec/specs/web-shell/spec.md:237`：处理「会话头」末尾残留设置场景（把 `:219-272` 残留场景归并/移到「设置面板与主题」，并把 `settings-panel` 改为 `settings-dialog`/内容面无 role），消除与 delta 设置单层规格的矛盾。
4. **major** `proposal.md:79-84` / `design.md:36-38,98-103,110,122` / `specs/web-shell/spec.md:5,46,484`：按 DSH `base.css` 实际值校正或降级圆角声明——DSH `--dsw-radius-panel=28px`、`--dsw-radius-xl=20px`、`--dsw-radius-sm=8px`、`--dsw-radius-lg=16px`，与 Tailwind `rounded-lg=8px`、`rounded-xl=12px`、`rounded=4px` 不同；逐项写明 mini 值（明确 px，不用 `radius-sm` 歧义写法），把 Card hairline/soft-shadow/bg、底行 gap 12→8、气泡 line-height 22px 的取舍补进 `simplified`（或按一手值改）。
5. **major** `verification-contract.md:5,12,32-48`：补齐 DSH 一手赋值点（每个同名机制列 CSS 文件 + 规则名；无对照项写「无对照」），并修正统计行正则支持速率缺失、内容面断言增加 `padding == 0px`、行为 1 的 Tab/遮罩/scrollHeight 判据（M2/M3/M4/M9）。
6. **major** `specs/web-shell/spec.md:265,281` / `tasks.md:11` / `verification-contract.md:34` / `design.md:18`：把「唯一关闭控件」改为「唯一关闭图标控件 `dialog-close`；表单动作『取消/确认』不算关闭控件」，与 `NewSessionPanel.tsx:275`、`Composer.tsx:607` 的取消动作兼容（M5）。
7. **major** `tasks.md:21-22`：任务 2.6 增加 `Replay.test.tsx:140-141` 迁移（改为点开 `usage-toggle` 后断言四桶/占用），任务 2.4/2.6 增补 `UsageBillPanel.test.tsx` 对新增四桶锚点/占用条/title 的断言（M6）；任务 3.6 明写改写 `v1-visual.spec.ts:102-176` 既有旧值断言（m9）。
8. **major** `tasks.md:48`（6.1）/ `docs/prd-web-shell.md:207,555,624`：把 PRD §4.2 底部计量条、§5 F5 底行、§5 F12 计量位置/占用条口径加入同步范围，并在改口时写明底行左权限右模型+发送、统计行在卡下、占用条/四桶进账单（M7）。
9. **major** `design.md:98-99` / `specs/web-shell/spec.md:484` / `verification-contract.md:45`：补嵌套列表 `margin-top: 4px` 的类/规格/断言（M8）。
10. **minor** 逐条处理 m1–m8：补齿轮图标到可观察行为、改「无 window/usage 账单内无占用条」表述、统一 `git diff` 写法、删除 delta 中过时的「本 change 只补 vbscript/blob」、修正 DSH 版本 `0.3.0-rc.2`、补过程行 `border-radius:0` 断言、补无 usage 不渲染 `usage-folded`、补 UAT 焦点/占用条观察点（可选）。

## 五、复判（修订后）

- **复判者**：独立子代理（不参与实现，只读 + 追加本节）
- **结构校验**：
  - `openspec validate shell-v6-visual-alignment --strict` → `Change 'shell-v6-visual-alignment' is valid`（退出码 0）
  - `openspec validate --all --strict` → `Totals: 35 passed, 0 failed (35 items)`（退出码 0）
- **复核输入**：`openspec/changes/shell-v6-visual-alignment/{proposal,design,tasks,verification-contract}.md`、`specs/web-shell/spec.md`、`openspec/specs/web-shell/spec.md`、`docs/verification/shell-v6-visual-alignment-uat.md`、`src/mini_harness/loop/turn_loop.py:1237-1240`（`turn/start` payload 为 `turn_id`）、`shell/src/core/markdown.ts:17,149-176`（列表 `items: Inline[][]` 扁平）、`/tmp/dsh-v6-css/*.module.css`（`InputBar`/`ContextMeter`/`UserMessageBubble`/`SessionPanel`/`MarkdownText`/`TurnProcessNodeView` 等与上轮一致）。

### 结论

**PASS WITH FINDINGS**：上一轮 B1–B3、M1–M9、m1–m9 共 21 项已全部真实落地（0 未解除 blocker / 0 未解除 major / 0 未解除 minor）；无新引入 blocker 或 major，仅 6 条 minor 级残留/措辞不一致（均不影响进入 apply，建议在实现或归档前顺手清理）。

### 逐项判定

| ID | 判定（已解除/部分解除/未解除） | 证据（文件:行） |
|---|---|---|
| B1 | 已解除 | 四份文档统一为 `payload.turn_id` 与 `collectUsage(records).steps.length` 步口径：`proposal.md:49`、`design.md:47`、`specs/web-shell/spec.md:182`、`tasks.md:20`（2.5 单测含「两个不同 `turn_id`」「缺 `turn_id`」各一例）、`verification-contract.md:56`（「多轮不同 `turn_id` 与缺 `turn_id` 各一例」）；宿主事实 `src/mini_harness/loop/turn_loop.py:1237-1240` 与 `shell/src/core/metering.ts:348-349` 一致 |
| B2 | 已解除 | delta 新增 MODIFIED「历史回放与列表呈现」`specs/web-shell/spec.md:668-685`，删除 turns 徽标绝对句并改为「MUST NOT 渲染 turns 徽标」`:670`，场景「轮次徽标与时间」改为「左栏会话项只显示相对时间」`:677-680`；与主规格 `openspec/specs/web-shell/spec.md:1156-1173` 逐行 diff 确认互斥条款已消除 |
| B3 | 已解除 | delta 新增 MODIFIED「会话头」`specs/web-shell/spec.md:617-666`，与主规格 `openspec/specs/web-shell/spec.md:164-213` 逐行 diff 为零（原文/9 个场景完整无删漏）；主规格会话头末尾残留块 `:215-272` 的 11 个设置/主题场景全部在 delta「设置面板与主题」`:263-326` 落地（其中「设置浮窗不撑开侧栏」「焦点进入与归还」并入 `:273-276`，其余逐条保留），`settings-panel` 为 dialog 的残留句随 MODIFIED 被替换 |
| M1 | 已解除 | 圆角逐项写 px 且自洽：`proposal.md:9,76`（DSH token 4/8/12/16/20/28 与 Tailwind 4/6/8/12 对照）、`:86`（卡 28→8、气泡 20→12、line-height 22→20、code 4px vs 8px、会话行 4px vs 8px、底行 gap 12→8、卡边框/底色取舍）；`design.md:36,102,110,122,128`；`verification-contract.md:36-42`（含 `base.css` 圆角 token 行）；delta 规格 `specs/web-shell/spec.md:5,46,364,489` 全部显式 px；全仓检索 `radius-sm` 仅剩 DSH 一手 token 描述且均标注 8px / mini 4px，无歧义取值 |
| M2 | 已解除 | 契约新增「DSH 一手对照点（0.3.0-rc.2）」`verification-contract.md:30-43`：输入卡/统计/气泡/过程行/侧栏行/正文排版/圆角 token 均指到文件名+规则名，协议/日志/审批权限写「无对照」，四桶/占用条进账单标「无对照」 |
| M3 | 已解除 | `verification-contract.md:51` 断言四个内容面根节点 `padding-top/right/bottom/left` 全为 `0px`、`border-width: 0px`、`background-color` 透明或等于 Dialog，并断言 Dialog 卡片 `padding: 16px` / `bg-surface`；坏法列「保留 p-1/p-2/border/bg」`:51`，变异种子 9 `:76` 覆盖「内容面内距残留」 |
| M4 | 已解除 | `verification-contract.md:56` 改为分段断言：有速率夹具逐锚点校验、无速率夹具（仅 `…` 或已结算无速率）不含「tok/s」且不出现 ` ·  · `，不再用强制速率段正则；坏法列补「无速率时正则失配」`:56`；与无 usage 不渲染 `usage-folded`（`:56`、`:68`）一致 |
| M5 | 已解除 | 统一为「唯一关闭图标控件 `dialog-close`，表单动作『取消/确认』不算关闭控件」：`proposal.md:16,41`、`design.md:14,18`、delta 规格 `specs/web-shell/spec.md:265,281,286`、`verification-contract.md:9,49`、`tasks.md:11`，并明确取消仍按既有行为关窗 |
| M6 | 已解除 | `tasks.md:19`（2.4 点名 `UsageBillPanel.test.tsx` 断言四桶值/占用 `data-level`/`data-ratio`/`title`/`reserve-line` 及有 usage 无 window 不渲染）；`tasks.md:21`（2.6 点名 `Replay.test.tsx` 改为点开 `usage-toggle` 后断言四桶/占用并保留游标前缀） |
| M7 | 已解除 | `tasks.md:48`（6.1 含 §4.2 底部「token 计量条」句、§5 F5 底行顺序、§5 F12 计量位置与占用条/四桶进账单）；`proposal.md:60` PRD 列表同步补齐 §4.2/§5 F5/§5 F12（对应 `docs/prd-web-shell.md:207,555,624`） |
| M8 | 已解除 | 三份文档自洽声明不适用且不再承诺实现：`proposal.md:54,84,93`、`design.md:98,129`、`verification-contract.md:24,41`、`tasks.md:35`；事实核对 `shell/src/core/markdown.ts:17`（`items: Inline[][]`）与 `:149-176`（嵌套缩进行并入同层 item）确无嵌套 `ul` DOM |
| M9 | 已解除 | 契约新增行为 1 的 Tab/遮罩/scrollHeight 判据与「设置浮窗交互不回归」行：`verification-contract.md:9,50`（Tab 首尾回绕仍在本浮窗、点击遮罩关闭且除 `GET /health` 外无新请求、打开前后左栏 `scrollHeight`/`scrollTop` 相等）；`design.md:22` 验收与 `tasks.md:10,11` 同步补用例 |
| m1 | 已解除 | `verification-contract.md:5,9` 可观察行为 1 已含「齿轮入口 / `gear` 为真齿轮」，`:52` 保留 gear 判据行 |
| m2 | 已解除 | `verification-contract.md:57` 改为「有 usage 但无 `window` 时打开账单，`usage-occupancy` 与 `reserve-line` 均不渲染」 |
| m3 | 已解除 | diff 命令统一为 `git diff --name-only main...HEAD -- src/`：`verification-contract.md:14,16,64`、`tasks.md:57`（另有 `/health` 与 `/api/health` 写法小差见下） |
| m4 | 已解除 | delta 规格 `specs/web-shell/spec.md:485` 改为「既有白名单已含 `vbscript:` 与 `blob:`」，已删「本 change 只把…补上」过时句 |
| m5 | 已解除 | 步计数统一 `collectUsage(records).steps.length`（只计带 usage 的响应、流式中未响应不计）：`proposal.md:49`、`design.md:47`、`specs/web-shell/spec.md:182`、`verification-contract.md:56`、`tasks.md:20` |
| m6 | 已解除 | DSH 版本统一 `0.3.0-rc.2`：`proposal.md:9,76`、`verification-contract.md:30`；全目录检索无 `rc.1` |
| m7 | 已解除 | delta 过程行规格 `specs/web-shell/spec.md:330` 明写无圆角（`border-radius: 0`）；`verification-contract.md:58` 断言 `border-radius: 0px`、`:74` 坏法含残留 `rounded-md`；`tasks.md:26` 同步 |
| m8 | 已解除 | `design.md:53` 无 usage 分支明写不渲染 `usage-folded`；`verification-contract.md:56` 空态断言 `usage-folded` 不存在、`:68` 变异种子含「无 usage 仍渲染 `usage-folded`」；`tasks.md:21` 2.6 含「空态含无 `usage-folded`」 |
| m9 | 已解除 | `tasks.md:31`（3.6）明写改写 `v1-visual.spec.ts` 既有旧断言：32–36px→24±1、圆角 6→0、`border-left-width` 1→0、hover 底色 `--surface-hover`→透明，再扩量 |
| UAT 补强 | 已解除 | `docs/verification/shell-v6-visual-alignment-uat.md:12` U1 补「焦点落在关闭图标、Tab 首尾回绕、侧栏高度/滚动不变」；`:15` U4 补「占用条 `data-level`/title 三值、无 usage 仅 `—` 无分页注记」；与契约判据无冲突 |

### 新引入或残留问题（按 severity）

- **minor（残留、既有，非本 change 引入）**：delta 的「历史回放与列表呈现」`specs/web-shell/spec.md:670` 原样保留「状态点 SHALL 只呈现协议给出的 `running/idle/ended` 三态，MUST NOT 虚构『待决』态」，与同一 delta「会话列表、新建与关闭」`:36` 的当前会话待决分类（「等待审批」/「等待回答」琥珀）仍互相冲突（主规格 `openspec/specs/web-shell/spec.md:27,670` 已并存）。建议归档时一并改口为「非当前会话只呈现 running/idle/ended；当前会话按会话列表口径可判待决」。
- **minor（残留，修订未覆盖）**：`proposal.md:47` 写「无 usage 时整行只剩 `—`」，与 delta 规格 `specs/web-shell/spec.md:182`、`design.md:53` 及 `verification-contract.md:56,68`（无 usage 时流式 `…` 速率仍渲染，把 `usage-empty` 与 `…` 一起藏掉是坏法）不一致。建议把该括注改为「计量数值位显示 `—`，无 usage 不渲染 `usage-toggle`/`usage-folded`，流式速率 `…` 仍可显示」。
- **minor（新措辞歧义）**：delta「历史回放与列表呈现」场景标题与正文「左栏会话项只显示相对时间 / 两项都只显示相对时间」（`specs/web-shell/spec.md:677-680`）与同 Requirement 正文 `:670` 及「会话列表、新建与关闭」`:46` 要求的「状态点 + 标题 + 相对时间」字面冲突。建议场景改为「左栏会话项不显示轮次徽标 / 只保留相对时间（无『3 轮』）」以避免误读为不显示标题与状态点。
- **minor（残留矛盾）**：`proposal.md:70`「既有 `data-testid` 不改名、不删除（例外：`session-turns-*`）」的例外清单遗漏 `settings-close`，而 `proposal.md:42`、delta 规格 `specs/web-shell/spec.md:281`、`verification-contract.md:28` 均明确要求删除 `settings-close`。建议在 `proposal.md:70` 例外中补上 `settings-close`。
- **minor（残留措辞张力）**：delta「正文 Markdown 子集与流式渲染」`specs/web-shell/spec.md:483` 仍写「有序与无序列表（最多两级嵌套）」，与本 change M8 的处置前提「解析器输出扁平列表、不产生嵌套 `ul`/DOM」（`proposal.md:54,84`、`design.md:98`、`verification-contract.md:41`）存在读者层面的张力（主规格原文即如此，非新引入）。建议在规格里注明嵌套缩进行并入同级项文本、不生成嵌套 DOM，或保持现状但统一术语。
- **minor（证据写法不一致）**：`verification-contract.md:14,16,50` 用 `GET /health` / `/health`，而 `:64` 与 `tasks.md:57` 用 `GET /api/health`（壳规格 `openspec/specs/web-shell/spec.md:8` 的壳入口是 `/api/health`）。建议统一为 `/api/health` 或注明 `/health` 为宿主直连口径。
