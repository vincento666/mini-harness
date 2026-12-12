# shell-v3-message-render：变异测试

**日期**：2026-12-12 · 基线：`change/shell-v3-message-render`（判据补提交 `test(shell-v3): 补流式不重挂载…` 之后）· 脚本：`/tmp/v3-mutate.py`（逐条改一处 → 跑定向 vitest → `git checkout -- <file>` 还原）。

| 变异 | 改法 | 哪些测试变红 | 判决 |
|---|---|---|---|
| M1 链接白名单失效 | `if (target.kind === "blocked")` → `if (false)` | `markdown.test.ts` 危险协议、`MarkdownText.test.tsx` 危险链接不成链（1 failed / 22 passed） | KILLED |
| M2 `vbscript:` 不在黑名单 | `core/links.ts` 正则去掉 `vbscript`/`blob` | `markdown.test.ts` 链接三态（1 failed / 20 passed） | KILLED |
| M3 引用只取第一行 | 引用循环第二行起 `break` | `markdown.test.ts` 引用块逐行剥前缀（1 failed / 16 passed） | KILLED |
| M4 围栏永不判定闭合 | `if (candidate.startsWith(marker))` → `if (false && …)` | `markdown.test.ts` 围栏 `closed` 与「围栏内不解析」（2 failed / 15 passed） | KILLED |
| M5 表格不要求分隔行 | 去掉 `cells.every(SEPARATOR_CELL.test)` | `markdown.test.ts` 「缺分隔行回落段落」（1 failed / 16 passed） | KILLED |
| M6 块 key 含文本长度 | 块 key 改 `kind + text.length` | `MarkdownText.test.tsx` 流式追加不重挂载（1 failed / 5 passed） | KILLED |
| M7 解析失败不回退原文 | 降级分支渲染空 div | `MarkdownTextFallback.test.tsx`（1 failed） | KILLED |
| M8 长代码块不折叠 | `folded = false` | `CodeBlock.test.tsx` 500 行折叠（1 failed / 4 passed） | KILLED |
| M9 复制带上语言标签 | `writeText(lang + "\n" + trimmed)` | `CodeBlock.test.tsx` 复制全文（1 failed / 4 passed） | KILLED |
| M10 图标按钮丢可访问名 | `aria-label={label}` → `""` | `IconButton.test.tsx` + `SessionCanvas.test.tsx`（2 failed / 12 passed） | KILLED |
| M11 复制回显标签错位 | 标签固定为「复制」 | `SessionCanvas.test.tsx` 消息复制 aria-label（1 failed / 9 passed） | KILLED |

**结论**：11 个改变可观察行为的变异全部被至少一条测试杀死，无存活变异。

**未进本轮**：`index.css` 的 `copy-feedback` 时长（`1s` → 其他）由 E2E 的计算样式断言守（`animationDuration === "1s"`），因为它要真实浏览器计算样式，定向 vitest 看不到；按同一判据应视为已覆盖，但为免把 E2E 混进本轮时长，单独记在这里。

**基线确认**：每条变异跑完立即 `git checkout -- <file>`；全部跑完后 `git status --short` 为空。
