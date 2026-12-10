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
