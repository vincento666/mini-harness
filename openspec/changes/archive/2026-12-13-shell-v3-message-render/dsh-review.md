# shell-v3-message-render：契约与对齐复核（独立上下文，apply 之前）

**复核者**：独立子代理，只读 proposal / design / specs / tasks / verification-contract / 主规格 / PRD §4.6 / ARCHITECTURE / shell-gates / 壳现有代码 + DSH 一手文件。
**日期**：2026-12-12。**结论**：**GAPS**（3 个 blocker）。
**一手资料**（`https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/HEAD/`，commit HEAD）：
`packages/client/ui-primitives/{README.md, src/client/CodeToolbar.tsx, src/client/CodeCard.module.css, src/client/markdown/render.tsx, src/client/markdown/CodeBlock.tsx}`、`packages/client/ui-chat/README.md`。

---

## 一、六项检查

### ① 可追溯（每条行为有判据、每条判据有行为）

| # | gap | 位置 | severity |
|---|---|---|---|
| 1.1 | 行为 8 含「图标不参与扫光」，判据（判据表第 8 行）没有任何一条断言它 | `verification-contract.md:25` vs `:40` | should-fix |
| 1.2 | 行为 9 含「`查看变更`、`打开文件`、`详情` 仍是文字」，判据表第 9 行只列了 `approval-*` / `delete-confirm-yes` / `new-session-open` | `verification-contract.md:26` vs `:41` | should-fix |
| 1.3 | 行为 9 的判据用 `delete-confirm-yes`，实际锚点是 `delete-confirm-yes-<session_id>`（`shell/src/components/SessionSidebar.tsx:154`、`shell/e2e/sessions.spec.ts:185`），按字面取不到 | `verification-contract.md:41` | should-fix |
| 1.4 | 行为 4 的「MUST NOT 改变画布 `scrollTop`」与 spec Scenario 的「已完成的段落与标题节点不被重挂载」只有 RTL `isSameNode` + E2E 兜底，判据表没写「哪些块算已完成」的取样方式（坏法 #3 因此杀不死，见 ②） | `verification-contract.md:36` | should-fix |

其余 10 条行为都有判据，且判据都指到具体测试文件/命令，反向（判据 → 行为）也基本成立，只有判据表第 8 行多出「Tab 焦点环」一条（行为 8 未含，属主规格 `:964` 的既有要求，可接受）。

### ② 可证伪（每条判据都存在能失败的方式）

| # | gap | 位置 | severity |
|---|---|---|---|
| 2.1 | **坏法 #3 是 dud mutant**：块序 key 与 offset key 在「只追加」的流式下完全等价（围栏是最后一块时 index 与 offset 同步不变），`isSameNode` 判据杀不死它。按 AGENTS「语义等价的改法是 dud mutant」，这条变异必然存活 → 变异门禁必红。应换成「key 含 `closed` 或文本长度」「未闭合时提前回落到纯文本」「围栏与段落共用 key」这类会改变实例身份的变异 | `verification-contract.md:48` | **blocker** |
| 2.2 | 坏法 #9 的理由不成立：`title` 参与可访问名计算（accname 的 title 回退），删 `aria-label` 只留 `title` 时 `getByRole("button", { name })` **仍取得到**，不会如契约所述必红；真正杀它的是判据「`aria-label === title`」，理由要改写 | `verification-contract.md:54` | should-fix |
| 2.3 | 行为 6 的判据可能同义反复：若 RTL 只是两次渲染 `MarkdownText`，两条「路径」由构造必然一致，坏法 #5（snapshot 直出 `row.text`）杀不死。判据必须写清「经 `SessionCanvas` 的 `view.source === "snapshot"` 与 durable 两个入口渲染」 | `verification-contract.md:38`；`shell/src/components/SessionCanvas.tsx:184,191` | should-fix |
| 2.4 | 行为 4 / 行为 7 的 jsdom `scrollTop` 断言：jsdom 25 会保存赋值（实测 `0 → set 120 → 读回 120`），但初始恒为 0、无布局；测试若不同时「种」一个非零 `scrollTop`，「前后相等」就是 `0 === 0`。判据未要求种值，也未要求断言「实现没有触碰 `scrollTop`」（例如 spy setter） | `verification-contract.md:36,39` | should-fix |
| 2.5 | 「复制回显保持 1s」的真实复位无判据：RTL 用 `fireEvent.animationEnd` 直接派发（不证明 CSS 动画存在），E2E 只断言「点击后出现对勾」。若 `copy-feedback` keyframes 漏写，按钮永久停在对勾，全部判据仍绿 | `verification-contract.md:39`；`tasks.md:23`；`design.md:47` | should-fix |
| 2.6 | 「行号节点计数 0」对「无行号」是同义反复（本来就没有行号实现），且断言的是元素计数而非值 | `verification-contract.md:39` | note |

### ③ 坏法覆盖（≥3 个「做完但不对」）

15 条，覆盖安全（2 条）、流式（1 条）、折叠（3 条）、可访问名（1 条）、图标化（2 条）、解析边角（4 条），数量与分布达标。但其中 #3 不可杀（2.1）、#9 理由错（2.2），实际可用的坏法是 13 条——修 2.1/2.2 后达标。

### ④ 范围（「不验什么」明确、无实现细节混入）

- 「不做（本 change 外）」一栏存在且具体（`verification-contract.md:62`），边界清楚。
- 判据层出现较多实现细节（`vi.mock` 路径、类名断言、`data-testid` 清单），与仓库既有契约写法一致（`devops-loop.md:31` 要求判据指到具体证据），不算越界；但「命中区改 16px → 类断言」把几何值钉在了 Tailwind 类名上，属形状而非值（见 ④ 建议改为一条 E2E 计算高度）。

### ⑤ 可读

目标一句话可被非实现者读懂（`verification-contract.md:7`）。十项对齐未写进本 change 任何文件（见第二节末），可读性无影响。

### ⑥ 对齐（与 DSH 同名的机制必须指到一手赋值点）

| # | proposal 的结论 | 一手核对 | 判定 |
|---|---|---|---|
| 6.1 | aligned：原始 HTML 字面化 | `markdown/render.tsx:356-358`「No HTML parser enters the pipeline: raw HTML is literal text」 | ✅ 指到 |
| 6.2 | aligned：外链协议白名单 | `render.tsx:51-68` 拦 `javascript` / `vbscript` / `data` / `blob`，不可解析目标一律 `''` | ⚠️ 部分：mini 的 `core/links.ts:13` 只拦 `file|javascript|data`，`vbscript:` / `blob:` 会落进 `file` 分支（`classifyTarget` 正则 `^([^#]+)(?:#L(\d+))?$` 全匹配）并被渲染成可点击的「打开文件」按钮。标 aligned 时应扩白名单或改标 simplified | `core/links.ts:13,22-26`；`proposal.md:33` — should-fix |
| 6.3 | aligned：未闭合围栏可渲染、闭合前后同一实例 | `markdown/CodeBlock.tsx:29-35`「caller must keep the component instance stable across growth (a stream-stable React key)」；`ui-chat/README.md:43,45` | ✅ 指到 |
| 6.4 | aligned：代码块「语言 + 复制」头部、命中区 24×24 | `CodeToolbar.tsx:38-60`；`CodeCard.module.css` `.action { width:24px; height:24px }` | ✅ 指到 |
| 6.5 | aligned：复制成功后 1s 换对勾 | `CodeBlock.tsx:228-232` `window.setTimeout(…, 1000)` | ⚠️ 时长对齐，但**机制不同**：DSH 用定时器，mini 受 `scripts/shell-gates.sh:37` 约束只能用 CSS 动画 + `animationend`。机制替换应单列 simplified 并写代价（动画缺失 = 不复位，判据覆盖不到，见 2.5） | `proposal.md:29,34` — should-fix |
| 6.6 | aligned：语言缺省或不支持时显示本地化 `codeLabel` | `CodeToolbar.tsx:40` `supportsHighlighting(lang) ? lang : labels.codeLabel` | ⚠️ mini 无 grammar 概念，「不支持」分支没有赋值点（空条款），且回退值是固定字面 `text` 而非本地化标签 | `specs/web-shell/spec.md:88` — should-fix |
| 6.7 | aligned：横向滚动、行号默认关且不进复制内容、显示时裁掉尾随换行 | `CodeCard.module.css` `.body { overflow-x:auto }`；`CodeBlock.tsx:42,126,227` | ✅ 指到 |
| 6.8 | aligned：文件链接行为不变 | `ui-chat/README.md:41`（定稿后开右栏、相对路径按会话工作区、行号跳第一处、缺失走预览错误态） | ✅ 指到；但 mini 规格的**行号值**写错，见第三节 C1 |
| 6.9 | 无对照：消息「复制」与「跳到事件」图标化 | `ui-chat/README.md:51`「…timestamps, copy controls, and other message actions」、`:53`「…in the message's action row, after copy」——DSH **有**消息复制动作 | ❌ 标注错误：「复制」不是无对照，只是图标化形式无对照。按 `devops-loop.md:44` 不许把没查的写成「无对照」 | `proposal.md:35` — should-fix |
| 6.10 | simplified：每次全量重解析 | DSH 反向：`render.tsx:2-4`「streaming can cache frozen blocks as React elements」 | ✅ 指到（代价已写于 `design.md:79`） |
| 6.11 | **缺**：组合与扩展（围栏 slot） | `ui-chat/README.md:43`：围栏按小写语言经 `conversation.chat.markdown.fence` slot 注册，可替换或装饰，`meta` 自行解析 | ❌ 未在任何文件给结论；应记 simplified + 代价（未来 diff/math 围栏必须改核心组件，不能插件式加） | `proposal.md:26-35` — should-fix |
| 6.12 | **缺**：失败与降级的对齐 | `render.tsx:45` + `ui-chat/README.md:45`：崩溃的是**单个围栏层**，其余围栏保留该层；mini 是「整条消息回落 pre-wrap」——粒度更粗 | ❌ 未标 simplified，只在 `proposal.md:13` 当实现决定写了 | should-fix |

**另**：`docs/reference/dsh-alignment-checklist.md:66` 要求 propose 时十项各写一行「DSH / mini / 建议」，本 change 的 proposal 只有 4 条机制 bullet（`proposal.md:28-31`），没有十项结论。第二节是本次复核补的对齐表；建议把结论回填 proposal 或在人审时接受「由 dsh-review 承担」。

---

## 二、十项对齐（复核者补全）

| 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | `renderBlocks(blocks: PositionedBlock[], ctx)`，mdast 节点 + 每块 `key`（`render.tsx:239-246`）；`CodeBlockProps { code, lang, streaming, lineNumbers=false, copyLabel, copiedLabel, toolbarLabels, wrap }`（`CodeBlock.tsx:16-53`） | `parseMarkdown(text): Block[]`，自有子集节点，块带 `offset` 作 key（`design.md:9-29`）；`CodeBlock { lang, text }`，无 `streaming` prop | simplified（自有节点树代替 mdast；`offset` ↔ `PositionedBlock.key` 同构；mini 的 CodeBlock 不分「流式/定稿」两态，靠 `closed` 在解析层表达）。可接受，建议在 design 写明 `closed` 不外传的理由 |
| 2 机制 | ChatView 传 `renderCode` → 按小写语言进 fence slot（`ui-chat/README.md:43`）；MarkdownText 冻结已完成块缓存（`render.tsx:2-4`）；复制复位用 `window.setTimeout`（`CodeBlock.tsx:231`） | 全量重解析 + offset key；复制复位用 CSS 动画 + `onAnimationEnd`（组件禁定时器，`shell-gates.sh:37`） | simplified ×3（无 slot、无块缓存、定时器换动画）。前两项代价已写；第三项的代价（动画缺失即不复位）没有判据，见 2.5 |
| 3 语义 | 语言标签 = `supportsHighlighting(lang) ? lang : codeLabel`；尾随换行裁掉；复制取 `pre.textContent`；`lineNumbers` 默认 false；未知 URL 一律 `''`（不可点击） | 语言 = info string 首词小写，缺省 `text`；同样裁尾随换行；复制取全文；无行号；blocked 目标显示原文 | 基本 aligned；两处偏差：①「不支持时显示 text」无赋值点（6.6）②`vbscript:`/`blob:` 未拦（6.2） |
| 4 不变量 | 渲染纯客户端，日志不受影响 | 同上：Markdown 只在 `components/MarkdownText`，不写日志、不改 reduce（`design.md:82`）；A 不变量无触碰；`dangerouslySetInnerHTML` 仍为零（`shell-gates.sh:45`） | aligned。**但**与 `shell/ARCHITECTURE.md:22` 硬规则 5「事件 payload 与错误 detail 一律按纯文本渲染」互斥，见第三节 C2 |
| 5 面 | 模型面不受渲染影响；用户面 Markdown；日志面原文（`ui-chat/README.md:41` 定稿后才开文件页） | 同 | aligned（无需新增字段） |
| 6 失败与降级 | 单个围栏层崩溃 → 只该围栏回落到 `children`，其余围栏保留层（`render.tsx:45`、`ui-chat/README.md:45`）；未知节点类型渲染为空；HTML → 字面 | 解析抛错 → 整条消息回落 `pre-wrap` 原文 | simplified（粒度粗：一条消息里一个边角语法抛错会丢掉整条的渲染）。**必须记账**，见 6.12 |
| 7 组合与扩展 | fence slot 注册，per-language 层可替换/装饰，`meta` 自行解析（`ui-chat/README.md:43`） | 内置单一 `CodeBlock`，无注册面 | simplified，且**未记账**（6.11）。代价：`diff`/`patch`/`math` 围栏将来只能改核心组件——本 change 的 deferred 列表已含它们，但没有说明「到那时要改核心」 |
| 8 资源与约束 | 无行数折叠；shiki 语法按语言懒加载；流式只重切新增文本 | 400 行折叠（PRD §4.6.1 要求，DSH 无对照）；每次整段重解析 O(n²)（`design.md:79`）；400 常量落在组件内 | 400 行 = 无对照（已声明 ✅）；重解析 = simplified + 已知风险（已写 ✅）。建议把「400」这个值落进 spec 的判据（现已写于 `specs/web-shell/spec.md:88`） |
| 9 信任与授权 | `sanitizeUrl` 白名单 + `isExplicitFilePath` + 文件链接走 owner 回调；KaTeX 无 trusted 命令（`render.tsx:51-68`） | 复用 `core/links.classifyTarget`，React 转义，门禁禁 `innerHTML` | 主体 aligned；白名单子集偏窄（6.2） |
| 10 回放与确定性 | 渲染 DOM 由 `tests/fixtures/markdown-dom` 逐字节钉住（`render.tsx:4`）；流式与定稿两趟 | 纯函数幂等 + 逐例断言，无 DOM fixture | simplified（无字节级钉住，漂移只能靠人眼/UAT）。可接受，建议 `tests/core/markdown.test.ts` 至少对一条「全语法样例」断言整棵节点树快照（值快照，非形状） |

---

## 三、与主规格 / 既有门禁文档的冲突

| # | 冲突 | 位置 | severity |
|---|---|---|---|
| C1 | 判据值错：契约写 `docs/a.md#L3` → `onOpenFile("docs/a.md", 2)`，而主规格要求「定位到第 10 行」的 1-based 语义（`#L10` → 第 10 行），现有实现与测试也是 1-based（`MessageText.test.tsx:14` 断言 `10`；`FileViewer.tsx:78` `const number = index + 1`、`:79` 用 `number === line` 判高亮）。照契约实现会把行号改成 0-based，红掉既有测试并破坏主规格 | `verification-contract.md:35` vs `openspec/specs/web-shell/spec.md:562,566` | **blocker** |
| C2 | 门禁文档与新规格互斥：`shell/ARCHITECTURE.md:22` 硬规则「安全：禁止 `dangerouslySetInnerHTML` / `innerHTML`；**事件 payload 与错误 detail 一律按纯文本渲染**」，`scripts/shell-gates.sh:44` 也写着「全树安全渲染：payload 一律纯文本」；assistant 正文本身就是 `model/response.blocks[].text` / `assistant/chunk` 的 payload，delta 让它走 Markdown。本 change 没有任何 task 去改这两处，下一个读门禁文档的人会判实现违规 | `shell/ARCHITECTURE.md:22`、`scripts/shell-gates.sh:44`、`tasks.md`（无对应项） | **blocker** |
| C3 | MODIFIED「投影可追溯与安全渲染」把「事件 payload 一律纯文本」改成枚举，枚举外的 surface 无归属：压缩摘要正文（`CompactionRow.tsx:38`）、上下文披露行/记忆徽标、工件卡正文（主规格 `:536` 要求只读源码）、`GoalBanner` detail（`:24`）、`UsageBar`、审批详情与问答选项文本。改「一律」为「列举」就等于删掉了兜底 | `specs/web-shell/spec.md`（change）`:5` | should-fix |
| C4 | 新增 MUST NOT「点击动作按钮 MUST NOT 跳转会话或滚动画布」与「来源」按钮的既有语义摩擦：`SessionCanvas.tsx:109` `jumpToEvent` 会切到事件视图并聚焦 `seq`，`e2e/session-stream.spec.ts` 也断言这个跳转。「跳转会话」若指「切会话」需明写，否则与「跳到事件 seq」读起来矛盾（AGENTS 编码行为四规 1：多读法要摆出来） | `specs/web-shell/spec.md`（change）`:29` | should-fix |
| C5 | 主规格「正文与消息层级」`:926` 枚举了允许用卡片打断阅读的元素（围栏教学卡、错误行、审批/问答接管条、目标横幅、工件卡）。若代码块带头部底色/圆角/内边距，它事实成为第 6 类卡片，delta 既未 MODIFIED 该要求也未写「代码块无底色」 | `specs/web-shell/spec.md`（change）`:86-88` vs 主规格 `:926` | should-fix |
| C6 | 双写：主规格「正文内链」`:560-562` 已完整规定 Markdown 链接白名单，ADDED 要求 `:57` 又把同一批规则抄了一遍。两份将来会漂移；应改为引用或只 MODIFIED 主规格那一节 | `specs/web-shell/spec.md`（change）`:57` | note |
| C7 | 与 PRD 的口径差未进「已裁决」表：PRD §4.6.1 要求「增量按 250ms 合并重解析」「复制回显 1.5s」、§4.6.2 要求「命中区 ≥32×32（触屏 ≥44）」「tooltip 150ms 延迟」。本 change 取 1s（对齐 DSH）、不做 250ms 合并、紧凑动作放到 24px、用原生 `title`。其中 250ms 只在 proposal「不做」里出现，1s / 24px 两处**没有任何裁决记录**。按 AGENTS「调研给出的简化只是建议，由人裁决」，这三条要进 `verification-contract.md:11` 的「已裁决」表 | `verification-contract.md:11-14`；`proposal.md:13,20,22`；PRD `docs/prd-web-shell.md:327-336` | should-fix |
| C8 | `design.md:48` 用 `--fg-tertiary`，仓库语义层只有 8 个 token（`shell/src/index.css:43-53`：surface / surface-raised / surface-hover / line / line-strong / fg / fg-secondary / fg-muted；`shell/tests/tokens.test.ts:7-16` 也是这 8 个），`tailwind.config.js:26-28` 只映射三个 fg。写 `text-fg-tertiary` 会静默生成不出类，语言标签颜色落到继承色，且没有判据能发现 | `design.md:48` | should-fix |

未发现与六条运行时不变量的冲突：A（日志真源）不受影响、B/C/D/E/F 未被触碰；安全面的收紧方向（HTML 字面化、`dangerouslySetInnerHTML` 归零）与不变量 F/E 一致。

---

## 四、可执行性

**门禁命令核对**

- `tasks.md:35` 的 `cd shell && npx vitest run && npm run typecheck` → `package.json` 有 `test`/`typecheck` ✅。
- `tasks.md:35` 的 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` ✅ 存在；`shell-gates.sh:60` 只跳过 `npm ci`，之后仍跑 typecheck → vitest → build → Playwright，语义正确。注意 `shell-gates.sh:73` 走的是 `npm run e2e`，而 `e2e` 自身含 `npm run build`（`package.json`），build 会跑两次（无害，只是慢）。
- `verification-contract.md:42` 把「44 条 E2E」写在 `shell-gates.sh` 那一格是对的（脚本含 e2e），但同句前半混了 `npx vitest run`（脚本用的是 `npm run test`）——同一格塞了三个命令，读起来像一条；建议拆行（note）。
- 既有 E2E 实际为 44 条（12 个 spec 文件 `test(` 计数 4+9+2+2+4+2+6+5+3+3+4=44）✅ 数字准确。
- `tasks.md:34` 提到的 `tokens.test.ts` / `theme-contrast.test.ts` 存在于 `shell/tests/`（非 `tests/core/`）✅ 文件在，路径未写但可找到。

**判据能否在 vitest(jsdom) / Playwright 里实现**

| 判据 | 可行性 |
|---|---|
| `isSameNode` | ✅ jsdom 25 已实现（`node_modules/jsdom/lib/jsdom/living/nodes/Node-impl.js:474`） |
| `scrollTop` | ⚠️ jsdom 保存赋值（实测 0 → 120 可读回）但无布局、初始恒 0；只有在测试先种非零值时才可证伪（2.4）。`scrollWidth` / `clientWidth` 在 jsdom 恒 0 → 「`scrollWidth > clientWidth`」只能在 Playwright 里做（契约已放 E2E ✅） |
| `animationend` | ✅ `fireEvent.animationEnd` 能触发 React `onAnimationEnd`（jsdom 不产生真实动画事件，但这正是想要的可控复位）；缺口是「CSS 动画存在」这件事没人验（2.5） |
| `navigator.clipboard.writeText` | ⚠️ jsdom 不带 `navigator.clipboard`，需 `Object.defineProperty` 打桩；仓库现无先例（`grep clipboard` 零命中），契约未指明在哪打桩（局部 or `tests/setup.ts`）。可做，建议在契约里写一句 |
| `vi.mock("../../src/core/markdown")` | ✅ 相对路径与现有测试 import 风格一致（`tests/components/*` → `../../src/`） |
| E2E「未闭合围栏闭合时 `scrollTop` 差 ≤ 1、块数不减」 | ⚠️ 可行但易 flake：fixture 支持分片（`e2e/fixtures/s1-stream.json` 的 `deltas`），但两次 delta 的间隔不可控，未必能稳定观测到「未闭合」中间态。建议 E2E 只断言「块数不减 + `scrollTop` 差 ≤1」（契约已这么写），`isSameNode` 交给 RTL——两者合起来才覆盖行为 4 |
| E2E「`prefers-reduced-motion` 下无 `transition` 位移」 | ⚠️ 措辞不可直接实现；应用 `page.emulateMedia({ reducedMotion: "reduce" })` + 断言 computed `animation-duration` / `transition-duration` 的具体值（契约行 40 需钉到值） |
| E2E「Tab 后焦点环可见」 | ✅ 走 computed `outline-style` / `outline-width`；全局 `:focus-visible` 环已存在（`shell/src/index.css:115-118`），design 的「沿用全局环」成立 |
| 「无行号」 | 同义反复（2.6） |

**切片（红 → 绿）**

- 有明确红证的：1.1、1.2、2.1、2.2、3.1、4.1、5.1、5.2、5.3 ✅。
- 只写「转绿」没有红证：1.3（幂等与原文保全——1.1/1.2 已实现解析，1.3 的测试天然绿）、3.2、4.2、4.3、6.1。其中 4.2（复制回显）要靠「4.1 明确不实现回显」才有红证，tasks 未写这层依赖。按 `devops-loop.md:64`（新增检查必须有红证）这几条要补一句「先在未实现的形态上跑红」。
- `tasks.md:44-47` 的收尾四项（真实端点 / UAT / 变异 / Learning Gate）齐全；UAT 骨架 `docs/verification/shell-v3-message-render-uat.md` 已存在 ✅。
- `tasks.md` 未包含：改 `shell/ARCHITECTURE.md:22` 与 `scripts/shell-gates.sh:44` 的措辞（C2）、修 `e2e/s1-conversation.spec.ts:198,200` 的 `toHaveText("停止")` / `toHaveText("正在取消")`（图标化后必红，但行为 10 要求「既有 44 条 E2E 全绿」，两处自相矛盾）——后者同时暴露出一个语义缺口：composer 的「正在取消」态（`Composer.tsx:410-412`）在纯图标化后失去可见文案，spec/design 都没处置（PRD §4.6.2 要求 loading = 图标静止 + `aria-busy`）。

---

## 五、结论

**GAPS** —— 以下三条必须修完再进 apply：

1. **C1** `verification-contract.md:35`：文件链接行号判据写成 0-based（`#L3` → `2`），与主规格 1-based（`#L10` → 第 10 行）及 `MessageText.test.tsx:14` / `FileViewer.tsx:78` 冲突，照做会改错共享行为。
2. **2.1** `verification-contract.md:48`：坏法 #3（key 用块序号）在追加式流式下与 offset key 语义等价，是 dud mutant，`isSameNode` 判据杀不死 → 变异轮必然出现存活变异。
3. **C2** `shell/ARCHITECTURE.md:22` + `scripts/shell-gates.sh:44`：仍写着「事件 payload 一律按纯文本渲染」，与本 delta 互斥，且 tasks 没有任何一项去改，门禁文档与新规格会长期自相矛盾。

**should-fix（14 条）**：6.2（`vbscript:`/`blob:` 白名单）、6.5（定时器→CSS 动画的机制替换未记 simplified）、6.6（「不支持的语言」空条款）、6.9（消息复制误标「无对照」，DSH `ui-chat/README.md:51,53` 有）、6.11（fence slot 组合机制缺结论）、6.12（失败降级粒度未记账）、1.1/1.2/1.3（行为 8「不扫光」与行为 9「保留文字」无判据、`delete-confirm-yes` 锚点写错）、2.2（坏法 #9 理由不成立）、2.3（行为 6 判据可能同义反复）、2.4（`scrollTop` 需先种值）、2.5（1s 复位在真实浏览器无判据）、C3（枚举替代「一律」后有无归属的 payload）、C4（MUST NOT 跳转/滚动与「来源」语义摩擦）、C5（代码块是否算卡片未对「正文与消息层级」表态）、C7（1s / 24px / 250ms 三处 PRD 偏差未进裁决表）、C8（`--fg-tertiary` 不存在）。

**note（4 条）**：2.6、C6（链接规则双写）、十项未写进 proposal、门禁命令混行。

---

## 六、作者处置（2026-12-12，修完待第二轮）

**Blocker**

| # | 处置 |
|---|---|
| C1 | `verification-contract.md` 判据 3 改为 `onOpenFile("docs/a.md", 3)`；spec「正文内链」写明「行号为 1 起算，`#L10` 即第 10 行」 |
| 2.1 | 坏法 #3 换成「块 key 用数组倒序索引」（追加时已完成块 key 平移）；并写明「块序号」是 dud mutant 不许用 |
| C2 | 已改 `shell/ARCHITECTURE.md` 硬规则 5 与 `scripts/shell-gates.sh` 第 5 条注释；`tasks.md` 6.2 承担这件事 |

**should-fix**

- 6.2 `core/links.ts` 白名单补 `vbscript:` / `blob:`：进 spec 的 MODIFIED「正文内链」、`tasks.md` 2.2、裁决表。
- 6.5 定时器→CSS 动画：proposal 的 simplified 与裁决表都记了机制替换与代价（动画缺失即不复位），判据加 E2E 断 `animationName`/1.2s 复位，坏法 #17。
- 6.6 删「不支持的语言」空条款：spec 只留「缺省或为空 → `text`」，design §9 语义行说明 mini 无 grammar 概念。
- 6.9 消息复制改标 aligned（DSH action row 含 copy），「跳到事件」保留无对照。
- 6.11 fence slot 组合机制：proposal simplified 与 design §9 第 7 行记「无注册面，将来改核心组件」。
- 6.12 降级粒度：proposal simplified 与 design §9 第 6 行记「整条消息回落，不是单围栏层」。
- 1.1 / 1.2 / 1.3：判据 8 加「`svg` 无扫光类、`backgroundClip` 不含 `text`」；判据 9 加 `view-change`/`open-file`/`tool-detail` 文字断言，`delete-confirm` 改前缀查询。
- 2.2 坏法 #9 改为「`aria-label` 与 `title` 一起删」，并写明「只删 `aria-label` 是 dud」。
- 2.3 行为 6 判据改为「经 `SessionCanvas` 的 snapshot 与 durable 两个入口」。
- 2.4 `scrollTop` 先种非零值，且 `0 === 0` 不算通过。
- 2.5 复制复位：E2E 断 `animationName === "copy-feedback"` 且 1.2s 后回到复制图标。
- C3 兜底保留：spec 写明「清单之外的任何 payload 默认按纯文本」。
- C4 「跳到事件」例外写进 MODIFIED「行内动作按钮」。
- C5 代码块 chrome：spec 写明 `--surface-raised` + 6px 圆角、无边框无阴影、不做卡片级 chrome。
- C7 PRD 偏差进裁决表（1s / 24px / 250ms / CSS 动画机制 / `vbscript`+`blob`）。
- C8 `--fg-tertiary` → `--fg-muted`。

**note**

- C6 链接规则去重：ADDED 只引用「正文内链」，细节留在 MODIFIED 的那一节。
- 十项对齐：回填 `design.md` §9，并从 proposal 指过去。
- 门禁命令拆行：`tasks.md` 6.3 与判据 10 分开写 `npm run test` / `npm run typecheck` / `shell-gates.sh`。
- 2.6 「无行号」同义反复：判据改为断「复制内容逐字等于源码」。

---

## 七、第二轮结论（2026-12-12，只核对处置，不重新全量挑错）

**结论：GAPS** —— 1 个 blocker 仍在（2.1 改写后仍杀不死），另有 2 条 should-fix 部分未闭合 + 3 条新引入的小瑕。

### Blocker（3 条）

| # | 状态 | 位置与证据 |
|---|---|---|
| C1 | **已修** | `verification-contract.md:25`（`docs/a.md#L3` → 第 3 行）、`:40`（`onOpenFile("docs/a.md", 3)`，注明「1 起算」）、`specs/web-shell/spec.md:53`（「行号为 1 起算，`#L10` 即第 10 行」）。与既有实现一致：`shell/tests/components/MessageText.test.tsx:16` 断言 `10`、`FileViewer.tsx:78` `index + 1` |
| 2.1 | **仍缺** | 坏法已换成「倒序索引」（`verification-contract.md:53`），但唯一能杀它的判据没有覆盖会触发平移的区间：判据 4（`:41`）只测「同一 `text` 从未闭合到闭合」，该区间**块数不变**，`len-1-i` 与 offset key 逐个相等 → `pre` 不重挂载，`isSameNode` 为 true，E2E 的「块数不减 + `scrollTop` 差 ≤ 1」也照样过 → 变异存活。倒序 key 只在**块数变化**（追加新块）时才平移。最小改法：判据 4 补一条「先渲染「段落 + 未闭合围栏」，再追加一个新段落，断言先前的 `pre` 与 `h2` 仍 `isSameNode`」；或把变异换成「key 含文本长度」（任何增长都换 key，判据 4 立即红） |
| C2 | **已修** | `shell/ARCHITECTURE.md:22`（「assistant 正文与用户消息按 Markdown 子集渲染成 React 节点（原始 HTML 是字面文本），其余事件 payload 与错误 detail 一律按纯文本渲染」）、`scripts/shell-gates.sh:44`（「正文走 Markdown 子集但结果必须是 React 节点；其余 payload 一律纯文本」）、`tasks.md:35`（6.2 承担）；门禁规则本体（`shell-gates.sh:45` 只扫 `dangerouslySetInnerHTML\|innerHTML`）未动，措辞与规则一致 |

### should-fix（14 条中仍成立 2 条，其余 12 条已修）

| # | 状态 | 位置 |
|---|---|---|
| 1.2 | **部分仍缺**：新加的锚点有两个不存在、一个指错元素 | `verification-contract.md:46` 的 `view-change`（实际是 `tool-view-changes`，`ToolRow.tsx:75`）、`open-file`（壳里没有名为「打开文件」的按钮，`shell/src/components/*.tsx` 里只有内链 `<a data-testid="internal-link">`，见 `MessageText.tsx`）、`tool-detail`（`tool-detail` 是右栏面板容器 `RightRail.tsx:110`，按钮是 `tool-details` `ToolRow.tsx:87`；对容器取 `textContent` 必非空，是同义反复）。另行为 9 的「问答动作」「取消确认」没进判据：`question-submit`（`Composer.tsx:302`）漏列；取消按钮无 `data-testid`（`SessionSidebar.tsx:165`），只能按 role/name 取 |
| 1.4 | **部分仍缺**：`specs/web-shell/spec.md:93` Scenario 的「已完成的段落与标题节点不被重挂载」仍无判据 | 判据 4（`verification-contract.md:41`）只取 `pre` 的 `isSameNode`，没有任何一条取样段落/标题节点；与 2.1 同源，补 2.1 的那句即可一并覆盖 |
| 2.6（note 级） | 仍成立，可接受 | 行为 7（`:29`）仍写「无行号」，判据 7（`:44`）改为「复制内容逐字等于源码」后，无行号本身不再被断言（原为同义反复，行为句未收敛） |

**已修（12 条，逐条核过处置落地）**：6.2（`verification-contract.md:19` 裁决表 + `specs/web-shell/spec.md:53,67-68` + `tasks.md:12` 2.2 + `design.md:98`）、6.5（`:16` 裁决表 + `proposal.md:34` + `design.md:91`）、6.6（`specs/web-shell/spec.md:112` 只留「缺省或为空 → `text`」+ `design.md:92` 说明无 grammar 概念）、6.9（`proposal.md:33` 消息复制进 aligned、`:36` 无对照只剩「跳到事件」）、6.11（`proposal.md:34` + `design.md:96`）、6.12（`proposal.md:34` + `design.md:95`）、1.1（判据 8 `:45` 断 `svg` 无扫光类、`backgroundClip` 不含 `text`）、1.3（判据 9 `:46` 改前缀查询 `delete-confirm-yes-*`，锚点真实）、2.2（坏法 #9 `:59` 改「`aria-label` 与 `title` 一起删」并写明只删一个是 dud）、2.3（判据 6 `:43` 改为经 `SessionCanvas` 的 snapshot / durable 两入口，`SessionCanvas.tsx:184,191` 确实是两个分支）、2.4（判据 4 `:41` 先种 `scrollTop = 120` 且「`0 === 0` 不算通过」）、2.5（判据 7 `:44` 断 `animationName === "copy-feedback"`、`animationDuration === "1s"`、1.2s 后复位 + 坏法 #17 `:67`）、C3（`specs/web-shell/spec.md:5` 补「清单之外的任何 payload SHALL 默认按纯文本渲染」）、C4（`:29` 写明「跳到事件」例外及其语义）、C5（`specs/web-shell/spec.md:112` 写明 `--surface-raised` + 6px 圆角、无边框无阴影、非卡片 chrome）、C7（`:15-19` 五处 PRD 偏差全进裁决表）、C8（`design.md:48` 已改 `--fg-muted`，全 change 无 `fg-tertiary` 残留）。

**note（4 条）均已处置**：C6 去重（`specs/web-shell/spec.md:81` 改为引用「正文内链」）、十项回填（`design.md:86-99` + `proposal.md:37` 指过去）、门禁命令拆行（`verification-contract.md:47` 三条命令「分别」退出码 0）、2.6 见上表。

### 本轮新发现（修的时候带出来的小瑕，不阻塞）

1. **PRD 同句未覆盖**：`docs/prd-web-shell.md:589` 仍写「事件 payload 一律按文本渲染」，与 C2 同一类冲突；`tasks.md:35` 的 6.2 只写「PRD §4.6 回填已裁决项」，没含 `:589`。
2. **reduced-motion 时长两处不一致**：`design.md:47` 与 `tasks.md:34` 写「压到 **1ms**」，判据 8（`verification-contract.md:45`）断 `animation-duration` 为 `0.01ms` 或 `0s` —— 按 design 实现会被判据判红（复制按钮就是 `IconButton`）。
3. **判据 7 措辞**：「悬停 1.2s 后回到复制图标」（`:44`）应读作「等待 1.2s 后」，按字面写成 hover 等待会与动画时序无关。

### 判决

**GAPS**：仅 blocker **2.1** 仍在（倒序 key 在判据 4 的取样区间内与 offset key 等价 → 变异存活）。按 `devops-loop.md:45` 的两轮上限，这一条属「上轮 blocker 的同型复发」，只需在判据 4 补一句追加新块的 `isSameNode` 断言（并顺带覆盖 1.4 / spec Scenario :93），不必再开第三轮全量复核。


---

## 八、作者对第二轮结论的回应（2026-12-12）

- **blocker 2.1**：坏法 #3 已改为「块 key 含当前块文本长度（或内容哈希）」——未闭合围栏每来一个 chunk 就换 key、整块重挂载，`isSameNode` 必红；判据 4 增加「追加新段落块后，先前 `pre` 与 `h2` 仍 `isSameNode`」，同时覆盖 1.4 与 spec Scenario 的「段落/标题不被重挂载」。
- **1.2**：判据 9 改用真实锚点 `tool-view-changes` / `tool-details`，`删除确认` 用前缀 `delete-confirm-yes-*`，补 `question-submit`；`打开文件` 当前无实现，只作规则保留、不进判据。取消按钮无 `data-testid`，判据按 `role=button` + 名称取。
- **2.6**：行为 7 去掉「无行号」的独立断言表述，只保留「复制内容逐字等于源码」，避免同义反复。
- **新发现 1（PRD `:589`）**：`tasks.md` 6.2 已加上「改 §7 安全行的『事件 payload 一律按文本渲染』」。
- **新发现 2（reduced-motion）**：`design.md` 与 `tasks.md` 统一为 `0.01ms`，与判据 8 一致。
- **新发现 3（措辞）**：判据 7 的「悬停 1.2s」已改为「等待 1.2s」。

两轮复核用尽，余下无 blocker；转人审。
