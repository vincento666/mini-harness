# shell-v3-message-render：design

## 1. 边界

纯壳改动：`shell/src/{components,core}`、`shell/src/index.css`、`shell/tests/**`、`shell/e2e/**`。零 `src/`（Python）、零协议、零依赖（`shell/package.json` 不动）。新增 `core/markdown.ts`（纯解析）与 `components/{MarkdownText,CodeBlock,icons,IconButton}.tsx`；改 `SessionCanvas`（消息行走 Markdown）、`Composer`（发送/停止图标）、`RightRail`（收起/关闭图标）。**解析在 core、渲染在 components**：`core` 不许碰 DOM，组件不许自己写解析。

## 2. 数据形状（`core/markdown.ts`）

```ts
type Inline =
  | { kind: "text"; text: string }
  | { kind: "strong"; children: Inline[] }
  | { kind: "em"; children: Inline[] }
  | { kind: "del"; children: Inline[] }
  | { kind: "code"; text: string }
  | { kind: "link"; label: string; target: LinkTarget; raw: string }    // LinkTarget 复用 core/links
  | { kind: "br" };                                                     // 硬换行

type Block =
  | { kind: "paragraph"; offset: number; inlines: Inline[] }
  | { kind: "heading"; offset: number; level: 1 | 2 | 3 | 4; inlines: Inline[] }
  | { kind: "code"; offset: number; lang: string | null; text: string; closed: boolean }
  | { kind: "list"; offset: number; ordered: boolean; items: Inline[][] }  // 两级：第二级内联进同一项
  | { kind: "quote"; offset: number; blocks: Block[] }
  | { kind: "table"; offset: number; head: Inline[][]; rows: Inline[][][] }
  | { kind: "hr"; offset: number };

export function parseMarkdown(text: string): Block[];
```

- **块级**按行扫描：空行分块；`#{1,6} ` 标题；``` 围栏（到文末未闭合则 `closed: false`）；`> ` 引用（逐行剥前缀后递归一次）；`- ` / `* ` / `+ ` / `1. ` 列表（缩进 ≥2 视为第二级，合并进同项的行内序列）；`---`/`***` 水平线；表格要求第二行是 `|---|` 分隔行。其余连续行合成段落，行尾两个空格或 `\` 产生 `{ kind: "br" }`（渲染为 `<br />`）。
- **行内**按优先级扫描：反引号（未闭合则字面）→ `**`/`__` → `*`/`_` → `~~`（单 `~` 字面）→ 链接（复用 `core/links.classifyTarget`，`blocked` 目标回退为原文）。
- 原始 HTML 不解析：`<...>` 段落里就是文本，交给 React 转义。
- 纯函数、无时间/无随机：同一输入恒等输出，`tests/core/markdown.test.ts` 在 `environment: node` 下跑。

## 3. 渲染（`components/MarkdownText.tsx`）

- `useMemo(() => parseMarkdown(text), [text])`；块级 `map` 出元素，块 key = 块内起始偏移（解析器带 `offset`），保证流式追加时**已完成的块 key 不变**，React 复用 DOM（未闭合围栏因此不会重挂）。
- `try/catch` 包住解析：抛错时渲染 `<div className="whitespace-pre-wrap">{text}</div>`。
- 链接：外链 `target="_blank" rel="noopener noreferrer"`；工作区路径走 `onOpenFile`（沿用 `SessionCanvas` 现有回调）；`blocked` 目标渲染 `raw` 文本。
- 标题视觉降级：`h1`/`h2` 用 18px/16px，`h3`/`h4` 用 14px 加粗（语义标签仍保留 `h1–h4`，便于读屏与测试）。
- 代码块交给 `CodeBlock`；引用与列表只用语义标签 + token 边距，不加卡片。
- **snapshot 基线也走同一渲染器**：`view.source === "snapshot"` 时不再直出 `row.text`，改用 `MarkdownText`，保证三条路径一致。

## 4. 代码块（`components/CodeBlock.tsx`）

- props：`{ lang, text }`；内部状态只有 `copied`。**组件不得用 `setTimeout`**（`scripts/shell-gates.sh` 的组件边界规则），所以回显用 CSS 动画 + `onAnimationEnd` 复位：对勾挂 `copy-feedback` 动画（1s），动画结束时 `setCopied(false)`；`prefers-reduced-motion` 下把该动画压到 0.01ms（仍有 `animationend`，无可见动效）。
- 头部 26px 高：左侧语言标签（`text-[11px]`、`--fg-muted`、等宽），右侧 `IconButton`（复制/对勾，24px 命中区）。正文 `<pre className="overflow-x-auto">`，`text-[12px] leading-[18px]`。
- 行数 > 400：只渲染前 400 行，底部一个 ghost 文本按钮「显示全部（共 N 行）」；展开只换 `limit`，`pre` 的 `scrollTop` 不变（判据量 `scrollTop` 前后相等）。
- 复制内容：完整 `text`（去尾随换行），不含语言标签、不含折叠省略。
- 样式：块用 `--surface-raised` 底色与 6px 圆角、无边框无阴影；头部只用文字与图标，不另加 chrome。
- `closed` 只在解析层用：`CodeBlock` 不需要「流式/定稿」双态，因为未闭合围栏的文本本身就是当前全文，头部与复制对它同样成立；这是与 DSH `streaming` prop 的差异（见 §9 机制）。

## 5. 图标（`components/icons.tsx` + `IconButton.tsx`）

- 图标 = 内联 `<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">`，`stroke="currentColor"`、`stroke-width="1.5"`、`fill="none"`、`16px`；集合：`send`、`stop`、`copy`、`check`、`source`（跳到事件）、`chevron`、`panel-right`、`close`。
- `IconButton` props：`{ label, icon, onClick, disabled?, pressed?, dense? }`；输出 `<button type="button" aria-label={label} title={label} data-testid=...>`；`dense` 24px 命中区，否则 32px；`disabled` → `opacity-40` 且无 hover 类；焦点样式沿用全局 `:focus-visible` 环（`tokens.test.ts` 已有约束）。
- 图标不参与扫光：不加 `background-clip: text`、不加 `status-sweep` 类。

## 6. 范围与不改项

- 图标化只碰：`Composer` 的 `composer-send` / `composer-stop`；`SessionCanvas` 的 `message-source` 与新增 `message-copy`；`CodeBlock` 的复制；`RightRail` 的 `right-rail-toggle` 与 `tool-detail-close`。
- 保留文字：`new-session-open`、`查看变更`、`打开文件`、`详情`、`approval-approve/deny`、`question-submit`、`delete-confirm-*`、`composer-resume`。
- 既有 `data-testid` 全部保留（E2E 与 UAT 依赖），只改内容与类名。

## 7. 测试策略

| 层 | 文件 | 断言 |
|---|---|---|
| core（node） | `tests/core/markdown.test.ts` | 块/行内子集逐例、未闭合围栏 `closed=false`、危险链接回退原文、原始 HTML 字面、表格与列表边界、幂等（同输入两次相等） |
| core（node） | `tests/core/links.test.ts` | 保持绿（分类器不改） |
| 组件（jsdom） | `tests/components/MarkdownText.test.tsx` | 粗体/列表/代码块 DOM、无 `img` 注入、blocked 链接无 `a`、解析抛错回落 `pre-wrap`、snapshot 与消息行同构 |
| 组件（jsdom） | `tests/components/CodeBlock.test.tsx` | 语言标签缺省 `text`、复制全文与 1s 回显、>400 行折叠与展开、`overflow-x`、无行号 |
| 组件（jsdom） | `tests/components/IconButton.test.tsx` | `aria-label === title`、`svg[aria-hidden]`、禁用不触发、`dense` 命中区尺寸类 |
| 组件（jsdom） | `SessionCanvas.test.tsx` / `Composer.test.tsx` / `RightRail.test.tsx` | 消息走 Markdown（`<strong>`/`pre`）、发送/停止/来源/复制/右栏按钮的可访问名与图标、无重复的可见文字按钮 |
| E2E | `e2e/v3-render.spec.ts` | 真实渲染里标题/列表/代码块可见；原始 HTML 成文本；代码块横向滚动 `scrollWidth > clientWidth`；未闭合围栏闭合时 `scrollTop` 与已渲染块数量稳定；复制按钮回显对勾；图标按钮有 `aria-label` 且无文字节点 |
| 门禁 | `scripts/shell-gates.sh` | 现有边界规则不加例外；`dangerouslySetInnerHTML` 仍为零命中 |

## 8. 风险与取舍

- **每次全量重解析**：消息级文本通常 < 20KB，chunk 级重解析是 O(n²) 于消息长度，但 n 小；流式长回答（>50KB）可能掉帧。取舍是零增量状态机；若 UAT 观察到卡顿，另立 change 做块缓存。
- **自研解析器边角**：嵌套引用、紧凑列表、链接内嵌括号、表格内行内码都有实现成本；本 change 以「坏法清单 + 逐例测试」钉住，未覆盖的语法按字面文本显示（不吞内容），不追求 CommonMark 全等。
- **快照也用 Markdown**：snapshot 的 `messages[].text` 与 durable 消息同源，渲染器一致；若宿主未来在 snapshot 里放非 Markdown 字段，需在那里显式标记（不在本 change）。
- **2000 条业务事件分页**不受影响：Markdown 在渲染层，折叠按轮在投影层。

## 9. DSH 十项对齐（一手：上游 README 与源码，commit HEAD）

| 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | `mdast` 节点 + 每块 `RenderKey`；`CodeBlockProps { code, lang, streaming, lineNumbers=false, wrap, … }` | 自有 `Block`/`Inline` 节点，块带 `offset` 作 key；`CodeBlock { lang, text }` | simplified（自有节点；`offset` ↔ 块 key 同构；`closed` 留在解析层，不外传） |
| 2 机制 | Chat `renderCode` → 按小写语言进 fence slot；已完成块冻结缓存；复制复位用 `setTimeout(1000)` | 内置 `CodeBlock`；每次全量重解析；复制复位用 CSS 动画 + `onAnimationEnd`（组件禁定时器） | simplified ×3，代价：无插件式围栏、长消息重解析 O(n²)、动画缺失即不复位（E2E 断 `animation-name`） |
| 3 语义 | 语言标签 = `supportsHighlighting(lang) ? lang : codeLabel`；裁尾随换行；复制取正文；行号默认关；未知 URL 一律不可点 | 语言 = info string 首词小写，空则 `text`；同样裁换行、复制全文、无行号；`http(s)` 外链、相对路径内链、其余协议原文 | aligned（无 grammar 概念，故无「不支持」分支，只保留缺省 `text`） |
| 4 不变量 | 渲染纯客户端，日志不受影响 | 同；`dangerouslySetInnerHTML` 仍零命中，`core` 不碰 DOM | aligned |
| 5 面 | 模型面不受影响；用户面 Markdown；日志面原文 | 同（不新增事件字段） | aligned |
| 6 失败与降级 | 单个围栏层崩溃只该围栏回退，其余保留；未知节点渲染为空；HTML 字面 | 解析抛错 → 整条消息回落 `pre-wrap` 原文；未知语法按字面文本 | simplified（粒度粗：一处边角语法出错会丢整条渲染），代价已记入 §8 |
| 7 组合与扩展 | fence slot 可注册/替换/装饰，`meta` 自行解析 | 无注册面，`deferred` 的 diff/math 围栏将来只能改核心组件 | simplified，代价：扩展点消失 |
| 8 资源与约束 | 无行数折叠；Shiki 按需载语法；流式只重切新增文本 | 400 行折叠（无对照，PRD 要求）；整段重解析；400 与 24px/32px 是组件常量 | 400 行 = 无对照；重解析 = simplified（风险见 §8） |
| 9 信任与授权 | `sanitizeUrl` 白名单 + 显式文件路径判定 + owner 回调；KaTeX 无 trusted 命令 | `core/links.classifyTarget` + React 转义 + 门禁禁 `innerHTML`；白名单补 `vbscript:`/`blob:` | aligned（收紧方向） |
| 10 回放与确定性 | 渲染 DOM 由 fixture 逐字节钉住；流式/定稿两趟语法 | 纯函数幂等 + 逐例断言 + 一条「全语法样例」的节点树快照（值快照） | simplified（无 DOM 字节级 fixture，漂移靠 RTL 快照与 UAT） |
