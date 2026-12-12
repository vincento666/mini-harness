# Tasks

## 1. 块级解析（core，node 环境）

- [ ] 1.1 写 `tests/core/markdown.test.ts` 块级部分：空行分块、段落合并、硬换行（两个空格与 `\`）、ATX `#`–`####`、`---` 水平线、引用逐行剥前缀、围栏 ` ```ts ` 的 `lang` 与 `closed: true`、文末未闭合围栏 `closed: false`；先红 → 实现 `parseMarkdown` 块级扫描转绿
- [ ] 1.2 同文件补列表与表格：`-`/`*`/`+`/`1.` 有序无序、缩进两级合并进同项、表格要求 `|---|` 分隔行、缺分隔行的 `|` 行回落段落；先红 → 转绿
- [ ] 1.3 同文件补幂等与原文保全：同一输入两次深相等、未知语法（`[[x]]`、单 `~`）按文本保留、正文 HTML 标签留在 text 节点里；先在未实现的解析器上跑红（空 blocks → 断言失败），再转绿

## 2. 行内解析

- [ ] 2.1 写行内部分：`**`/`__` 粗体、`*`/`_` 斜体、`~~` 删除线、行内码（未闭合反引号字面）、嵌套（粗体内斜体、链接内粗体）；先红 → 实现行内扫描转绿
- [ ] 2.2 链接三态：`https://` → `external`、`docs/a.md#L3` → `file`（1 起算）、`javascript:`/`data:`/`file:`/`vbscript:`/`blob:` 与裸路径保留原文；先在现有 `classifyTarget` 上跑红（`vbscript:`/`blob:` 现在会被当相对路径）→ 扩 `core/links.ts` 的 `BLOCKED_PROTOCOL` 转绿；同步主规格「正文内链」的 MODIFIED delta

## 3. Markdown 渲染组件

- [ ] 3.1 写 `tests/components/MarkdownText.test.tsx`：`h1`–`h4` 语义标签与两级字号、`ul/ol/li`、`strong/em/del`、`blockquote`、`table`、链接（外链 `target`/`rel`、文件链接回调）、`<img src=x onerror=...>` 只成文本且 `container.querySelector("img") === null`；先红 → 实现 `MarkdownText` 转绿
- [ ] 3.2 同文件补降级：`vi.mock` 让 `parseMarkdown` 抛错 → 整条消息回落 `whitespace-pre-wrap` 原文且文本逐字保留；先删掉 try/catch 跑红，再加回转绿
- [ ] 3.3 `SessionCanvas` 接入：assistant 与 user 行走 `MarkdownText`（snapshot 基线也走），删 `whitespace-pre-wrap`、`MessageText` 内链渲染并入渲染器；同步改 `SessionCanvas.test.tsx` 既有断言（`<strong>`/`<pre>`），`MessageText.test.tsx` 改指向新渲染路径；转绿

## 4. 代码块

- [ ] 4.1 写 `tests/components/CodeBlock.test.tsx`：`ts` 与缺省 `text` 标签、`pre` 的 `overflow-x`、无行号、尾随换行裁掉、复制内容全文；先红（组件尚不存在）→ 实现 `CodeBlock` 头部与正文转绿
- [ ] 4.2 同文件补复制回显：`navigator.clipboard.writeText` 在测试里用 `Object.defineProperty` 打桩、收到全文、`aria-label` 变「已复制」并换对勾、`animationend` 后复位（`fireEvent.animationEnd`，不依赖真实定时器）；先删掉 `onAnimationEnd` 与对勾分支跑红，再补回转绿
- [ ] 4.3 同文件补长代码块：500 行只渲染 400 行 + 「显示全部（共 500 行）」、点击后 500 行、`pre.scrollTop` 前后相等（先种非零值）；先红（不折叠即渲染 500 行）→ 加折叠转绿

## 5. 图标与图标按钮

- [ ] 5.1 写 `tests/components/IconButton.test.tsx`：`aria-label === title`、`svg[aria-hidden]`/`focusable="false"`、`dense` 与非 dense 的命中区类、`disabled` 不触发 `onClick` 且含 `opacity-40`、按钮内无文字节点；先红 → 实现 `icons.tsx` 与 `IconButton` 转绿
- [ ] 5.2 接入 composer：`composer-send` / `composer-stop` 改图标按钮（`aria-label`「发送」/「停止」），保留 `data-testid`、禁用条件与现有快捷键；**取消中**态改为图标静止 + `aria-busy="true"` + `aria-label`「正在取消」（PRD §4.6.2 要求 loading = 图标静止 + `aria-busy`，且图标化后没有可见文案）；同步改 `Composer.test.tsx` 与 `e2e/s1-conversation.spec.ts` 里对「停止」「正在取消」文字的断言；转绿
- [ ] 5.3 接入消息动作与右栏：消息新增 `message-copy`（复制正文）并把 `message-source` 改图标（`aria-label`「跳到事件」，语义仍是切到事件视图并聚焦 `seq`）；`right-rail-toggle` 与 `tool-detail-close` 改图标（「收起右栏」/「展开右栏」/「关闭面板」）；同步改 `SessionCanvas.test.tsx`、`RightRail.test.tsx`、`App.test.tsx`；转绿

## 6. 样式与门禁

- [ ] 6.1 `index.css` 补 Markdown 块间距（标题/列表/引用/表格/代码块）与 `copy-feedback` 动画（1s；`prefers-reduced-motion` 压到 0.01ms 且仍发 `animationend`）；`tokens.test.ts` / `theme-contrast.test.ts` 保持绿
- [ ] 6.2 文档与门禁措辞对齐：`shell/ARCHITECTURE.md` 硬规则 5 与 `scripts/shell-gates.sh` 第 5 条注释从「payload 一律纯文本」改成「正文按 Markdown 子集渲染成 React 节点，其余 payload 纯文本，禁 `innerHTML`」；PRD §4.6 回填已裁决项（1s 回显、紧凑命中区 24px、不做 250ms 合并），并改 §7 安全行的「事件 payload 一律按文本渲染」为「除正文 Markdown 子集外一律按文本渲染，Markdown 禁原始 HTML」
- [ ] 6.3 `cd shell && npm run test && npm run typecheck` 全绿；`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 边界扫描零命中（尤其 `dangerouslySetInnerHTML`、components 的 `setTimeout`）

## 7. 浏览器判据

- [ ] 7.1 写 `e2e/v3-render.spec.ts`：真实会话里标题/列表/表格/代码块可见；正文 HTML 成文本且 `img` 计数 0；代码块 `scrollWidth > clientWidth`；复制按钮点击后 `animationName === "copy-feedback"`、1.2s 后回到复制图标；图标按钮有 `aria-label`、无文字节点、`getBoundingClientRect()` 高度达 24/32；未闭合围栏闭合时 `scrollTop` 与块数稳定
- [ ] 7.2 `npm run build && npx playwright test`（含既有 44 条 E2E）全绿

## 8. 收尾

- [ ] 8.1 真实端点验收（host + web，真实会话里让模型输出 Markdown 表格/代码块/长代码；记录 `docs/verification/shell-v3-message-render-real-endpoint.md`）
- [ ] 8.2 UAT 验收（独立代理跑与独立判决；场次手册 `docs/verification/shell-v3-message-render-uat.md`，骨架已在 propose 时立；涉及观感的场次先问人由谁跑）
- [ ] 8.3 变异测试一轮（记录 `docs/verification/shell-v3-message-render-mutation.md`；每个变异必须改变可观察行为）
- [ ] 8.4 Learning Gate（`docs/lessons.md`：可执行必须带 Executor，判断类写 `Why not executable`，条目带 LastSeen/Reconfirmed；没有可复用项就写 `NO-PROMOTION`）
