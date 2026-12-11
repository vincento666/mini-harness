# shell-v2-process-groups 变异测试

**日期**：2026-12-11。**执行者：独立子代理**（实现者之外的另一代理）。
种子取自 `openspec/changes/shell-v2-process-groups/verification-contract.md` 的「坏法清单（变异种子）」26 条。
做法：每个变异只改一处 `shell/src` 实现 → 跑 `cd shell && npx vitest run`（全量 289 用例，基线 58 文件 / 289 全绿、约 12s）→ 记录变红用例 → `git checkout -- <该文件>` 还原 → `git status --short` 回到「只剩本轮之前就存在的 `docs/verification/` 改动」。

## 变异表

| # | 坏法 | 改法（单文件单处） | 跑的命令 | 变红的测试 | 结果 |
|---|---|---|---|---|---|
| M01 | 9 | `TurnGroup.tsx`：`const title = running && phase !== null ? phase.text : titleOf(view)` → `const title = titleOf(view)` | `npx vitest run` | `SessionCanvas.test.tsx > 画布内只有父行承载相位：没有 composer-status`；`SessionCanvas.test.tsx > awaiting 超 10s 的等待提示是中性色，被打断尝试仍是琥珀`；`TurnGroup.test.tsx > 运行中标题逐字等于相位词`（正在等待模型响应 / 正在思考 / 正在运行命令 / 等待你的审批 / 正在重试（第 2 次），共 5 例）；`TurnGroup.test.tsx > 运行中标题扫光，元信息与省略号不可朗读`（共 8 红） | 被杀 |
| M02 | 6 | `groups.ts`：`withoutLeadingEnded` 改为原样返回（不省第二个「已」） | `npx vitest run` | `groups.test.ts > 两类用 A和B，第二个「已」省略`（1 红） | 被杀 |
| M03 | 7 | `groups.ts`：超过三类时拼第四类标签而不是「等」 | `npx vitest run` | `groups.test.ts > 超过三类取前三加等`；`groups.test.ts > 同数按固定类序（read → search → write → edit → commands）`（2 红） | 被杀 |
| M04 | 8 | `groups.ts`：`titleOf` 结束态返回 `${aggregate(counts)}（${toolCalls}）`（标题塞计数） | `npx vitest run` | `groups.test.ts` 结束态聚合 7 例（含 `标题不含计数`）+ `TurnGroup.test.tsx > 结束后用聚合标题，忽略相位词`；`TurnGroup.test.tsx > 空闲（无相位词）显示聚合标题`（9 红） | 被杀 |
| M05 | 10 | `ToolRow.tsx`：定稿标题去掉 ` · ${card.name}` | `npx vitest run` | `ToolRow.test.tsx > 定稿标题是结束态标签 · 工具名，参数进展开体`；`ToolRow.test.tsx > 失败仍显示已执行命令 · bash，只换失败色`；`SessionCanvas.test.tsx > 展开父行后过程行回来，工具卡自身折叠独立`（3 红） | 被杀 |
| M06 | 11 | `ToolRow.tsx`：`data.name` 改传 `phase.text` | `npx vitest run` | `ToolRow.test.tsx > 运行中标题是相位词 · 工具名 · 参数首行`；`ToolRow.test.tsx > 定稿标题是结束态标签 · 工具名，参数进展开体`（2 红，均为 `data-name` 断言） | 被杀 |
| M07 | 13 | `TurnGroup.tsx`：标题 className 恒加 `status-shimmer`（结束轮也扫光） | `npx vitest run` | `TurnGroup.test.tsx > 结束后用聚合标题，忽略相位词`（1 红） | 被杀 |
| M08 | 17 | `KapokIcon.tsx`：高亮 `<g>` 去掉 `className="kapok-sweep"` | `npx vitest run` | `KapokIcon.test.tsx > 运行中另加 85% 高亮层，挂 kapok-sweep 遮罩`（1 红） | 被杀 |
| M09 | 19 | `elapsed.ts`：`Math.ceil` → `Math.floor` | `npx vitest run` | `elapsed.test.ts > 向上取整到秒，不足 1s 也显示 1s`；`elapsed.test.ts > 无前导零`（2 红） | 被杀 |
| M10 | 19 | `usePhaseClock.ts`：去掉 `anchor.current.key !== key`（相位换词不重锚） | `npx vitest run` | `phase-clock.test.tsx > key 变即重锚：turn:1 → turn:2`；`phase-clock.test.tsx > 相位换词重锚：phase:thinking:5 → phase:tool:9`（2 红） | 被杀 |
| M11 | 22 | `clock.ts`：`tick` 去掉 `document.visibilityState === "hidden"` 守卫 | `npx vitest run` | `clock.test.ts > 隐藏标签页不 tick，可见后每秒一次，stop 后归零`（1 红） | 被杀 |
| M12 | 25 | `SettingsPanel.tsx`：加回 `display-auto-collapse` 复选框 + 「对话流节点自动折叠」文案 | `npx vitest run` | `Settings.test.tsx > 主题切换只写 localStorage，不发请求`（1 红，`queryByTestId` 与 `queryByText(/自动折叠/)` 双断言） | 被杀 |
| M13 | 3 | `groups.ts`：`groupCanvas` 子行收集条件加 `\|\| current.running`（运行轮自动收集子行） | `npx vitest run` | 289 全绿 | **dud**：子行虽被收集，但父行 `open` 仍为 `false`，`TurnGroup` 不渲染 region，DOM 无可观察差异。语义等价，改法作废，换 M13b |
| M13b | 3 | `groups.ts`：`group-footer` 的 `open` 改 `open.has(turn) \|\| current.running`（运行轮默认展开） | `npx vitest run` | `groups.test.ts > 全折叠时只留消息与轮尾父行`；`groups.test.ts > 展开一轮只多出该轮子行，消息位置不变`（2 红） | 被杀 |
| M14 | 6（扫光周期） | `index.css`：`.status-shimmer` 的 `status-sweep 1.6s linear infinite` → `2s` | `npx vitest run` | `status-shimmer.test.ts > 1.6s 线性无限循环`（1 红） | 被杀 |
| M15 | 23 | `TurnGroup.tsx`：`status-hint` 的 `text-fg-muted` → `text-amber-300` | `npx vitest run` | `TurnGroup.test.tsx > awaiting 超 10s 的等待提示用中性色`；`SessionCanvas.test.tsx > awaiting 超 10s 的等待提示是中性色，被打断尝试仍是琥珀`（2 红，后者同时守住 `attempt-row` 仍是琥珀） | 被杀 |
| M16 | 20 | `TurnGroup.tsx`：去掉 `turn-group-meta` 的 `aria-hidden="true"`（每秒时长进入可朗读区） | `npx vitest run` | `TurnGroup.test.tsx > 运行中标题扫光，元信息与省略号不可朗读`（1 红；`[aria-live]` 计数断言同时守门） | 被杀 |
| M17 | 15 | `ToolRow.tsx`：`sweepIcon={running}` → `sweepIcon={true}`（定稿图标也跟着扫） | `npx vitest run` | `ToolRow.test.tsx > 定稿标题是结束态标签 · 工具名，参数进展开体`（1 红，`icon-sweep` 断言） | 被杀 |
| M18 | 7 / 18（12px 竖轴） | `TurnGroup.tsx`：展开体 `pl-1` → `pl-3` | `npx vitest run`（289 全绿）→ `npm run build && npx playwright test e2e/v2-groups.spec.ts -g "12px"` | E2E：`v2-groups.spec.ts > 子行图标对齐 12px 竖轴，展开体有 1px 引导线` 红（子行图标 #0 偏移 9px，期望 ≤ 1） | 被杀（**仅 E2E**，RTL 捕不到纯 CSS 几何） |
| M19 | 1（并触及 11「退役彻底」） | `SessionCanvas.tsx`：画布顶部加回一条会话级任务头 `<p data-testid="task-summary">会话任务 · 已完成 3 步</p>` | `npx vitest run` | 289 全绿 | **存活 = 覆盖缺口**（见下） |

统计（第一轮）：**18 杀 / 1 存活 / 1 dud**（M13 与 M13b 算一对，M13 作废）。E2E 只跑了 1 个用例（M18）；E2E 构建前后源码均已还原，`dist` 最后用干净源码重建。

**补测后复测（同日）**：补测落地后按 M19 的同一改法重跑，`tests/components/SessionCanvas.test.tsx` 有 2 例变红（「画布内只有父行承载相位」与新增的「三轮各一个父行，不复用会话级任务头」），S1 由存活转为**被杀**；还原后全量 `290 passed (290)`。最终统计：**19 杀 / 0 存活 / 1 dud**。

## 存活清单与建议补测

**S1（M19，坏法 1「保留会话级任务头，改名也算」）→ 已补测杀死**：画布顶部多出一条 `task-summary` 节点时，第一轮 `npx vitest run` 仍 289 全绿，既有 E2E 也不红（`v2-groups.spec.ts` 的 `canvasTail` 只筛 `message-row` / `turn-block`，其余子节点被忽略）。补测在 `shell/tests/components/SessionCanvas.test.tsx`：「画布内只有父行承载相位」补 `queryByTestId("task-summary")` / `("status-row")` 为 `null`，另加「三轮各一个父行，不复用会话级任务头」（`getAllByTestId("turn-group")` 为 3 且无 `task-summary`）。按 M19 原改法复测：上述 2 例变红，还原后 290 全绿。判据 11 的「检索命中数为 0」仍未做成独立门禁，作为判断类教训进 `docs/lessons.md`（L-178）。

**dud（M13）**：改法本身语义等价（收集与渲染分离，父行 `open=false` 时不落 DOM），按纪律换成 M13b，不计入存活。

未单独跑变异的种子：2（折叠父行时连消息一起藏）、4（点开父行顺带展开子行）、5（标题写死「进行中/已完成」，与 M01 同一条判据）、12（画布里再渲染等待/重试行）、14（另渲染重复状态行，`composer-status` 已由 RTL 守）、16（木棉椭圆近似/单层）、21（重试倒计时/第二个计时节点）、24（reduced-motion 只停文字）、26（退役不彻底）。这些不在此表的结论范围内，本条只记录已实测的 20 个变异。

## 还原确认

- **还原方式**：每个变异后 `git checkout -- <单个文件>`；未用 `git stash` / `git reset --hard` / `git clean`；未动 `openspec/` 与 `docs/` 之外的测试文件；未跑 pytest。
- **最终 `git status --short`**：只剩本轮之前就存在的三行（` M docs/verification/shell-v2-process-groups-uat.md`、`?? docs/verification/shell-v2-process-groups-real-endpoint.md`、`?? docs/verification/shell-v2-process-groups-uat-evidence/`）；`git diff --stat -- shell/src` 为空，`shell/` 下无未提交改动。
- **最终 vitest**：`cd shell && npx vitest run` → `Test Files 58 passed (58)`、`Tests 289 passed (289)`，回到基线。
- **E2E 构建**：M18 期间用变异源码构建过一次 `dist`（`shell/dist` 已被 gitignore），跑完立即还原源码并重新 `npm run build`，现 `dist` 是干净源码的构建产物。

执行者：独立子代理 · 日期：2026-12-11
