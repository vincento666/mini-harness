# shell-s3-finish — 变异测试

**日期**：2026-12-10 · 逐个变异 → 跑对应判据文件 → 记录变红 → `git checkout` 还原并确认工作区干净。

| # | 变异 | 改法 | 杀死它的测试 | 结果 |
|---|---|---|---|---|
| M1 | 同一步后写替换 | `collectUsage` 只在首次写入 step（后一条不再替换） | `tests/core/metering.test.ts`「同一步后写替换前一条，不重复累加」 | KILLED |
| M2 | 窗口阈值边界 | `> 0.95 / > 0.8` 改为 `>= 0.95 / >= 0.8` | `tests/core/metering.test.ts`「恰好 80% 不转琥珀，81% 琥珀；恰好 95% 不转红，96% 红」 | KILLED |
| M3 | 记忆 removed | 忽略 `removed: true`，不移除 scope | `tests/core/memory.test.ts`「removed: true 移除该 scope」 | KILLED |
| M4 | 压缩区间条数 | 区间右端改为开区间 `seq < end` | `tests/core/compaction.test.ts`「合法闭区间」与「压缩行按 seq 插入」 | KILLED |
| M5 | 轨迹工具计数 | `tool/result` 也累加 `toolCalls` | `tests/core/trajectory.test.ts`「Turn/Step 分组与 chips」 | KILLED |
| M6 | 回放节拍 | 节拍只选 `assistant/chunk` | `tests/components/Replay.test.tsx`「按非 chunk 节拍推进」 | KILLED |
| M7 | 主题坏值回落 | `resolveTheme` 对未知偏好恒返回 `light` | `tests/core/theme.test.ts`「坏值回落 system 行为」 | KILLED |

**结论**：7 个变异全部被至少一条判据杀死；无存活变异，未发现覆盖缺口。还原后 `git status --short` 为空。

## 第二轮（R2 返工后，2026-12-11）

改的是任务级折叠、取消收尾、审批一次生效与主题变量，因此按新判据再来一轮。

| # | 变异 | 改法 | 杀死它的测试 | 结果 |
|---|---|---|---|---|
| M8 | 任务头挪到末尾 | `return [summary, ...body]` → `return [...body, summary]` | `tests/core/stream.test.ts`「任务摘要在最前…」「收起任务头只去掉过程行…」「收起时已办完的轮收起…」 | KILLED |
| M9 | 永不折叠过程行 | 折叠过滤式改为恒 `true` | `tests/components/SessionCanvas.test.tsx`「任务头在最前，收起时只留消息与回答」等三条 | KILLED |
| M10 | turn/end 不清步相位 | 删掉 `latestStep = null` | `tests/core/phases.test.ts`「取消/收尾后 turn/end 让状态行退场」 | KILLED（首轮用 `steps.clear()` 作变异点属等价改法，改判据后改用可观察的那一行；顺手删掉冗余的 `steps.clear()`） |
| M11 | 审批收起不看本地裁决 | 过滤式去掉 `!decidedApprovals.has(item.id)` | `tests/components/Composer.test.tsx`「受理成功即收起审批条」「提交遇 404 优雅退场」 | KILLED |
| M12 | 围栏按可见行判游离 | `knownCallIds` 改回按 `view.rows` 里的工具行 | `tests/components/SessionCanvas.test.tsx`「任务头在最前，收起时只留消息与回答」 | KILLED |
| M13 | 状态码块不受调试开关控制 | `showCode ?` → `true ?` | `tests/components/SessionCanvas.test.tsx`「展开任务头后过程行回来…」（默认不渲染 `fence-code`） | KILLED |

**结论**：6 个变异全部被杀死。首轮的三个存活点都补了判据：工具相位退场（M10 的真问题）、默认不渲染状态码（M13），M12 首轮的改法本身等价（它把两条判据写成同一结果），改用真实旧实现后即被杀。还原后 `git status --short` 只剩本轮文档改动。
