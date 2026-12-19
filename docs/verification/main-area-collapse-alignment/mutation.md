# 变异记录 — 主会话区折叠行

每个变异改坏一处实现 → 跑 `e2e/collapse-rows.spec.ts`（及必要的单测）→ 还原后 `git status` 为空。
变异都改变可观察行为，不是 dud。

| # | 变异 | 改法 | 结果 |
|---|---|---|---|
| A | 展开箭头方向 | `.collapse-chev.is-open` 的 `rotate(90deg)` → `rotate(0deg)` | `collapse-rows` 1 failed（展开态期望 90°，实测 0°）→ 杀死 |
| B | 计数只在展开后出现 | `ProcessRow` 的 `meta === undefined \|\| !open` → `meta === undefined` | `collapse-rows` 2 passed（该 spec 没有带 `+N −N` 的工具行），`ProcessRow.test.tsx` 1 failed（折叠态出现 meta）→ 被单测杀死；e2e 对工具计数是覆盖缺口，已记入下方 |
| C | 长串不横向溢出 | 去掉工具结果 `<pre>` 的 `[overflow-wrap:anywhere]` | `collapse-rows` 1 failed（`overflowWrap` 期望 `anywhere`，实测 `break-word`；长 URL 下 `scrollWidth > clientWidth`）→ 杀死 |
| D | hover 文字与箭头一起变亮 | 从 `.step-surface:hover` 选择器里删掉 `.collapse-chev` | `collapse-rows` 1 failed（箭头颜色仍是 `label-tertiary`，与标题的 `label-primary` 不等）→ 杀死 |
| E | 完成态标题恢复用时 | `titleOfView` 的完成分支改回 `titleOf(view)`（聚合标题） | `collapse-rows` 2 failed（标题期望 `/^已完成，用时 /`，实测 `已读取文件`）→ 杀死 |
| F | 已停止为静态行 | `const stopped = !running && stopReason === "ABORTED"` → `const stopped = false` | `TurnGroup.test.tsx` 1 failed（「已停止」渲染出按钮/箭头）→ 杀死 |

## 覆盖缺口

- B：`collapse-rows` 只验了轮统计折叠不可见，没有造一个 `+N −N` 工具行来验「工具计数折叠不可见」；目前靠 `ProcessRow.test.tsx` 的「折叠态只留标题与箭头，计数 meta 展开后才进同一行」兜住。若后续删掉这条单测，B 会存活。
- 建议后续在 `collapse-rows` 的完成块夹具里加一个 edit 工具（带 `+1 −1`），补一条 e2e 断言。
