# shell-v1-visual-language — 变异测试（一轮）

**日期**：2026-12-11。基线：`change/shell-v1-visual-language` @ `2ac6093`；每个变异单独施加、跑指定判据、`git checkout` 还原并确认 `git status` 干净。所有变异都改变可观察行为（非 dud）。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| M1 | 浅色 `--fg-muted` 对比度掉到 4.42:1 | `--fg-muted: var(--n-600)` → `120 120 120` | `tests/tokens.test.ts`「浅色次级可读」：`light --fg-muted 对 --surface 只有 4.42:1` | 杀死 |
| M2 | 减少动效失效 | `ProcessRow` chevron 去掉 `motion-reduce:transition-none` | `e2e/v1-visual.spec.ts`：`transition-property` 期望 `none`、实得 `transform` | 杀死 |
| M3 | hover 作用域挂到根节点 | `group/row` 从 `-surface` 移到 `ProcessRow` 根 div | `e2e/v1-visual.spec.ts` 反向断言：悬停展开体后摘要色期望 `rgb(82, 82, 82)`、实得 `rgb(10, 10, 10)` | 杀死 |
| M4 | Esc 收起但焦点丢失 | 删掉 `ProcessRow` Esc 后的 `buttonRef.current?.focus()` | `ProcessRow.test.tsx`「Esc 收起回焦」：`document.activeElement` 不是摘要按钮 | 杀死 |
| M5 | 重试行回到卡片 | `retry-row` 类名加回 `rounded border border-line` | `SessionCanvas.test.tsx`「正文与单行状态不再套卡片」：`retry-row` 匹配到 `border`/`rounded` | 杀死 |
| M6 | 统计行挤回第一行 | `task-stats` 去掉 `w-full` | `e2e/v1-visual.spec.ts`：统计行 top 期望 > 102、实得 85 | 杀死 |
| M7 | 摘要行塌到 28px | `-surface` 的 `min-h-8` → `min-h-7` | `e2e/v1-visual.spec.ts`：单行高度期望 ≥32、实得 28 | 杀死 |

## 存活与覆盖缺口

无存活变异。两点记录：

- M3 首次复现说明「悬停展开体不提亮摘要」这条反向判据不是装饰——正反两条都必须留。
- 统计行换行原本只钉了 `[32, 72]` 高度区间（28px 也会被 M7 抓住，但「挤回一行」不会），M6 暴露后已补「`task-stats` 顶边晚于时间行底边」的判据，再跑 M6 变红。

还原后确认：`git status --short` 为空，`shell/dist` 重新按基线构建。
