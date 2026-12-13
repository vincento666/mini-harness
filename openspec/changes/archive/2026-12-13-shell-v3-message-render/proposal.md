# shell-v3-message-render：proposal

## Why

- 正文现在整段 `whitespace-pre-wrap`，`**粗体**`、列表、围栏代码块都按字面符号显示；`MessageText` 只做内链替换（[MessageText.tsx:46](shell/src/components/MessageText.tsx#L46)）。主规格「投影可追溯与安全渲染」当前写的是「payload 按纯文本渲染」，与 PRD §4.6 的 V3 口径直接冲突，必须先把规格改对再动实现。
- 过程行在 V2 已统一到 16px 图标，但按钮仍是文字：composer 的「发送 / 停止」、消息的「来源」、右栏的「收起 / 关闭」都是同权文字按钮，层级平、占宽、与图标的视觉语言不一致（PRD §4.6.2）。
- 预期零 `src/`（Python）、零协议、**零新增运行时依赖**（解析器自研，已人裁）。

## What Changes

- **正文渲染管线**：新增纯函数 `core/markdown.ts`（自研子集解析器，返回纯数据节点树，无 DOM、无依赖）与组件 `MarkdownText`（节点树 → React 节点）。作用域只有 **assistant 正文与用户消息**（含 snapshot 基线）；过程行摘要与展开体、工具参数与结果、事件视图 JSON、命令结果、错误与围栏文本仍按纯文本。
- **子集**：段落与硬换行、ATX 标题（h1–h4，视觉降为最多两级字号）、有序/无序列表（两级）、粗体/斜体/删除线、行内码、围栏代码块（含流式未闭合）、引用、水平线、表格、链接（沿用 `core/links` 的协议白名单，并补拦 `vbscript:` 与 `blob:`）。原始 HTML 一律按字面文本显示；`javascript:` / `data:` / `file:` 链接显示原文、不生成锚点。
- **流式安全**：未闭合围栏按「已开代码块」渲染，闭合前后同一个 React 实例、不跳版；每次增量整段重解析（不做 250ms 防抖，也不做 DSH 的增量块缓存）。解析抛错时整条消息回落 `pre-wrap` 原文，不吞内容。
- **代码块**：头部为语言标签（info string 首词小写，缺省 `text`）+ 复制图标按钮（复制成功回显对勾 1s）；正文 `overflow-x: auto`、等宽、无行号、显示时裁掉尾随换行；超过 **400 行**折叠为前 400 行 + 「显示全部（共 N 行）」文本按钮，展开不改滚动位置，复制始终取全文。
- **图标化**：新增 `components/icons.tsx`（16px 线性、`currentColor`）与 `IconButton`（必需 `aria-label`、原生 `title` tooltip、可见焦点环、禁用 40%）。图标化范围：composer 发送/停止、消息「复制正文」「跳到事件 seq」、代码块复制、右栏收起/展开与关闭。保留文字：`新建任务`、`查看变更`、`打开文件`、`详情`、审批与问答接管条动作、`删除/取消` 的最终确认。
- **退役**：`MessageText` 的内链渲染并入 Markdown 渲染路径（`core/links` 保留为链接分类器）；画布消息行不再给 `whitespace-pre-wrap`（改由 Markdown 块负责间距）。

## 明确不做

- 不做语法高亮（DSH 用 Shiki 逐语言懒加载；mini 无依赖 → 等宽纯文本），不做代码块 wrap/unwrap 切换与行号。
- 不做数学公式（KaTeX）、diff/patch 围栏层（diff 已由 `FenceCard` 承担）、图片与附件、脚注与引用定义、CJK 强调边界修正。
- 不做 250ms 合并重解析、增量块缓存、自定义延迟 tooltip 组件（用原生 `title`）。
- 不做消息编辑、重新生成、引用回复、附件上传。
- 不改过程行几何、扫光、木棉、轮级折叠；不改宿主协议；不改 `src/`；不新增运行时依赖；不放宽 A–F 不变量。

## DSH 对齐（一手：上游仓库 README 与源码，commit HEAD）

- **渲染器安全口径**（`packages/client/ui-primitives/README.md`）：「The renderers handle untrusted model output by dropping raw HTML, restricting links, and parsing ANSI escape sequences.」`src/client/markdown/render.tsx` 的 `case 'html'` 注释写明「No HTML parser enters the pipeline: raw HTML is literal text」，外链「reject executable and embedded-document protocols」。
- **代码块**（`ui-primitives/src/client/CodeToolbar.tsx`、`CodeCard.module.css`、`markdown/CodeBlock.tsx`）：头部 = 语言标签 + 图标动作，动作带 `aria-label` 与 `Tooltip`、命中区 24×24、复制成功后 1s 换对勾；正文 `overflow-x: auto`；语言缺省或不支持时显示本地化 `codeLabel`；显示时裁掉尾随换行，行号默认关闭且不进复制内容。
- **围栏流式**（`packages/client/ui-chat/README.md`，`renderCode` 段）：有语言与内容的围栏经槽渲染，`streaming` 传给围栏层；「A layer that cannot render incomplete content therefore renders `children` while `streaming` is true」——即流式期间允许降级为纯代码块，闭合后再增强。
- **文件链接**（同上）：消息定稿后打开右栏文件页、相对路径按会话工作区解析、行号引用跳到第一处指定行、缺失走预览错误态；mini 已在 V1 落地，本 change 只保证 Markdown 路径不重造轮子。
- 结论只用 aligned / simplified / deferred：
  - **aligned**：原始 HTML 字面化、链接协议白名单、未闭合围栏可渲染、代码块「语言 + 复制」头部、复制回显对勾、横向滚动、行号不进复制内容、图标按钮必须有可访问名、消息复制动作（DSH action row 含 copy）、文件链接行为不变。
  - **simplified**：自研子集解析器（DSH 是 mdast + GFM 扩展 + 逐语言 Shiki）；无语法高亮；无 wrap/unwrap 与行号开关；tooltip 用原生 `title` 而非延迟浮层；每次全量重解析而非增量块缓存；复制回显用 CSS 动画 + `animationend` 替代 DSH 的定时器（组件层禁 `setTimeout`，代价是动画缺失即不复位，靠 E2E 断言 `animation-name` 兜底）；无围栏 slot 注册面（将来加 diff/math 围栏要改核心组件）；降级粒度是整条消息回落纯文本，不是 DSH 的单个围栏层回退；标题只给两级字号。
  - **deferred**：KaTeX 数学、`diff`/`patch` 围栏层、图片与灯箱、脚注与引用定义、`cjkFriendlyStrong` 边界、`local-image-syntax` 恢复。
  - **无对照**：400 行折叠（DSH 无行数折叠，是 PRD §4.6.1 的要求）；消息「跳到事件」图标化（DSH 无此动作）。
- 十项（形状/机制/语义/不变量/面/失败与降级/组合与扩展/资源与约束/信任与授权/回放）逐条对照见 [design.md](openspec/changes/shell-v3-message-render/design.md) §9。
