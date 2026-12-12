# 验证契约

**日期**：2026-12-12。这是人审的那一页；通过后进入 apply。

## 目标

画布正文从「整段纯文本」改成 **Markdown 子集**渲染（含代码块与流式未闭合围栏），把高频按钮**图标化**到统一 16px 图标集；安全底线不放宽——原始 HTML 仍是字面文本、解析结果仍是 React 节点、`dangerouslySetInnerHTML` 仍为零。

## 已裁决

| 分叉 | 结论 | 代价 |
|---|---|---|
| Markdown 解析器来源 | **core 自研子集解析器**（`core/markdown.ts`，零依赖） | 边角语法（嵌套引用、紧凑列表、定义引用）按子集裁剪或按字面文本保留；维护成本在 `tests/core/markdown.test.ts` |
| 长代码块 | **按 PRD 400 行折叠** + 「显示全部（共 N 行）」 | 多一个组件状态与一条判据；DSH 一手没有行数折叠，属无对照项 |
| 复制回显时长 | **1s**（对齐 DSH `CodeBlock.tsx` 的 1000ms），取代 PRD 草案的 1.5s | 与 PRD §4.6.1 的 1.5s 不一致，PRD 需在实现后回填 |
| 复制回显机制 | DSH 用 `setTimeout`；mini **用 CSS 动画 + `onAnimationEnd`**（`shell-gates.sh` 禁组件定时器） | 动画缺失即不复位；判据用 E2E 断 `animationName === "copy-feedback"` 且 1.2s 后回到复制图标兜底 |
| 图标命中区 | 紧凑动作 **24px**（DSH CodeToolbar 的 24×24、主规格「行内动作按钮」的 ≥24），composer/右栏 **32px**；PRD 草案的「一律 ≥32（触屏 44）」不收 | 低于 PRD 草案的 32px 目标；24px 满足 WCAG 2.5.8 AA，触屏 44 不做 |
| 流式重解析 | **不做 250ms 合并**，每帧整段重解析 | 长回答（>50KB）在 chunk 频率高时可能掉帧；PRD 的 250ms 合并不实现，另案再议 |
| 链接白名单 | 在 `javascript:`/`data:`/`file:` 基础上**补拦 `vbscript:` 与 `blob:`** | `core/links.ts` 与主规格「正文内链」一并收紧，属安全性增强而非新能力 |

## 可观察行为

1. assistant 正文与用户消息渲染 Markdown 子集：段落/硬换行、`#`–`####` 标题（视觉最多两级字号）、有序与无序列表（两级）、粗/斜/删除线、行内码、围栏代码块、引用、水平线、表格、链接；过程行、工具参数、事件 JSON、命令结果仍是纯文本。
2. 原始 HTML 一律字面文本：`<img src=x onerror=...>` 与 `<script>` 在消息里显示为字符，DOM 中无新增 `img`/`script`。
3. 链接白名单：`http(s)` 外链新窗 + `noopener noreferrer`；`docs/a.md#L3` 打开右栏并定位到第 3 行；`javascript:`/`data:`/`file:`/`vbscript:`/`blob:` 与裸路径不生成锚点、按原文显示。
4. 流式：未闭合围栏按已开代码块渲染（有头部与复制），闭合前后同一实例、`scrollTop` 不变；增量整段重解析，无客户端定时合并。
5. 解析抛错：整条消息回落保留原文的纯文本，不吞内容、不影响后续消息。
6. 三条路径同构：snapshot 基线、durable 回放、刷新后的块数与标签序列一致。
7. 代码块：头部语言标签（缺省 `text`）+ 复制图标；等宽、`overflow-x: auto`、无行号、尾随换行裁掉；复制取全文并回显对勾 1s；>400 行折叠并可展开，展开不改 `scrollTop`。
8. 图标按钮：16px 内联 SVG、`aria-hidden`、纯图标必有 `aria-label` + `title`；紧凑动作命中区 ≥24px、composer/右栏 ≥32px；禁用 40% 且无 hover；图标不参与扫光；减少动效下无位移动画。
9. 图标化范围：composer 发送/停止、消息复制/跳到事件、代码块复制、右栏收起/展开/关闭；`新建任务`、`查看变更`、`打开文件`、`详情`、审批与问答动作、删除与取消确认**仍是文字**。
10. 既有锚点不丢：`data-testid`（`message-row`、`composer-send`、`composer-stop`、`message-source`、`right-rail-toggle`、`tool-detail-close`）全部保留，既有 44 条 E2E 与全部 vitest 仍绿。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/core/markdown.test.ts`：块/行内逐例（含 `##`、`-`、`**`、`~~`、行内码、围栏 `lang`/`closed`、表格分隔行、引用、水平线）；RTL：`MarkdownText` 输出 `h2/ul/li/strong/em/del/code/pre/blockquote/table/hr`，且文本里不残留 `##`、`**`、`` ` ``；`tool-row` 摘要仍含字面 `**` |
| 2 | RTL：`container.querySelector("img") === null`、`querySelector("script") === null`，消息文本包含 `<img` 原文；`scripts/shell-gates.sh` 的 `dangerouslySetInnerHTML\|innerHTML` 规则零命中 |
| 3 | `tests/core/markdown.test.ts` 三态（含 `vbscript:`/`blob:` 回退原文）；RTL：外链 `target="_blank"` 且 `rel` 含 `noopener`，`javascript:` 链接无 `a`，文件链接点击触发 `onOpenFile("docs/a.md", 3)`（1 起算） |
| 4 | RTL：同一 `text` 从未闭合到闭合，`pre` 节点引用相同（`isSameNode`）；再追加一个新段落块，先前 `pre` 与 `h2` 仍 `isSameNode`；先给外层滚动容器种 `scrollTop = 120`，闭合后仍为 `120`（`0 === 0` 不算通过）；E2E：真实流式围栏闭合前后已渲染块数不减、`scrollTop` 差 ≤ 1 |
| 5 | RTL：`vi.mock("../../src/core/markdown")` 抛错 → 输出 `whitespace-pre-wrap` 容器且文本逐字等于原文 |
| 6 | RTL：**经 `SessionCanvas` 的两个入口**渲染同一段文本——`view.source === "snapshot"`（预置 baseline）与 durable 回放（`records` 里同文本的 `model/response`），断言两棵子树标签序列深相等；刷新路径由既有「刷新幂等」E2E 兜底 |
| 7 | `CodeBlock.test.tsx`：`text` 缺省标签、`pre` 的 `overflow-x`、复制内容全文（逐字等于源码，不含语言标签与省略号）、`animationEnd` 回显复位、500 行折叠与展开后 `scrollTop` 不变（先种非零值）；E2E：`scrollWidth > clientWidth`，点击复制后按钮 `animationName` 为 `copy-feedback`、`animationDuration` 为 `1s`，等待 1.2s 后回到复制图标（证明复位链路存在，而不只是「显示了对勾」） |
| 8 | `IconButton.test.tsx`：`aria-label === title`、`svg[aria-hidden="true"]`、`focusable="false"`、dense 命中区类、`disabled` 不触发 onClick、无文字子节点；`svg` 的 `className` 不含扫光类、`backgroundClip` 不含 `text`；E2E：Tab 后 `outline-style !== "none"`；`prefers-reduced-motion: reduce` 下 `animation-duration`/`transition-duration` 为 `0.01ms` 或 `0s`，`getBoundingClientRect()` 高度：紧凑动作 ≥ 24、composer/右栏 ≥ 32 |
| 9 | RTL：`composer-send`/`composer-stop`/`message-copy`/`message-source`/`right-rail-toggle`/`tool-detail-close` 内 `textContent` 为空且 `aria-label` 非空；`approval-approve`/`approval-deny`/`delete-confirm-yes-*`/`new-session-open`/`tool-view-changes`/`tool-details` 的 `textContent` 非空（`delete-confirm` 用前缀查询，锚点带会话 id；`打开文件` 目前无实现，只作为规则保留，不进判据） |
| 10 | `cd shell && npm run test`（全量，含既有组件/core 测试逐条改断言后）、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`（内含 44 条 E2E）三条命令分别退出码 0 |

## 坏法清单（变异种子）

1. 原始 HTML 走 `dangerouslySetInnerHTML` —— 行为 2 必红（`img` 计数 > 0）。
2. 保留 `javascript:` 锚点 —— 行为 3 必红（出现 `a[href^="javascript"]`）。
3. 块 key 含「当前块文本长度」（或内容哈希）—— 未闭合围栏每来一个 chunk 就换 key、整块重挂载；行为 4 必红（同一 `pre` 的 `isSameNode` 为 false）。**不能用「块序号」或「倒序索引」**：在只追加的流式下与 offset key 语义等价，是 dud mutant。
4. 解析异常静默吞掉整条消息 —— 行为 5 必红（文本为空）。
5. snapshot 直出 `row.text` —— 行为 6 必红（snapshot 子树的标签序列 `["div"]` ≠ durable 子树的 `["h2","ul"]`）。
6. 代码块复制带语言标签或折叠省略 —— 行为 7 必红（剪贴板内容不等全文）。
7. >400 行不折叠 —— 行为 7 必红（初始渲染行数 500）。
8. 展开后重设 `scrollTop` —— 行为 7 必红（前后不等）。
9. 图标按钮把 `aria-label` 与 `title` 一起删掉（只留 `svg`）—— 行为 8 必红：`getByRole("button", { name: "发送" })` 取不到。**不能只删 `aria-label` 留 `title`**：`title` 参与可访问名计算，那样仍能取到，属 dud mutant。
10. 发送按钮保留可见文字 —— 行为 9 必红（`textContent` 非空）。
11. 图标按钮命中区改 16px —— 行为 8 必红（E2E 量 `getBoundingClientRect().height < 24`）。
12. 表格缺分隔行仍按表格渲染 —— 行为 1 必红（`table` 计数 1 ≠ 0）。
13. 引用块第一行后不剥前缀 —— 行为 1 必红（文本残留 `> `）。
14. 硬换行丢失 —— 行为 1 必红（`br` 计数 0）。
15. 链接目标 `#L` 行号丢失 —— 行为 3 必红（`onOpenFile` 第二参为 `null`）。
16. `vbscript:` 落进相对路径分支 —— 行为 3 必红（出现可点的文件链接按钮）。
17. 复制回显永不复位（删 `onAnimationEnd` 或漏 `copy-feedback` keyframes）—— 行为 7 的 E2E 必红（1.2s 后仍是对勾 / `animationName` 为 `none`）。

## 不做（本 change 外）

语法高亮、wrap/unwrap、行号、数学公式、diff/patch 围栏层、图片与灯箱、脚注、消息编辑/重新生成、250ms 合并重解析、增量块缓存、自定义延迟 tooltip。
