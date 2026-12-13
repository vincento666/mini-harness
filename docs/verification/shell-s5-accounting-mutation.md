# shell-s5-accounting：变异测试

日期 2026-12-13。逐个应用变异 → 跑定向测试 → `git checkout` 还原；每轮还原后确认 `git status` 无源码改动，基线 51 项测试全绿。

| # | 变异 / 改法 | 目标测试 | 结果 |
|---|---|---|---|
| M1 | `latestRate` 不再取 `reasoning_tokens`（`entry.reasoning = 0`），分列失效 | `tests/core/metering.test.ts` | KILLED（「分列」断言红） |
| M2 | 按轮账单同 `step_id` 不后写替换（只在首次写入） | `tests/core/metering.test.ts` | KILLED（「同一步后写替换」红） |
| M3 | 恢复旧缺陷：压缩请求把整个 `step_id` 加入排除集，跳过该步 delta 与响应 | `tests/core/metering.test.ts` | KILLED（「压缩发生的步仍可算速率」红） |
| M4 | CSV 下载去掉 UTF-8 BOM | `tests/components/UsageBillPanel.test.tsx` | KILLED（字节前三位断言红） |
| M5 | `latestRate` 流式中把 `running` 置 false | `tests/core/metering.test.ts` | KILLED（`running=true` 断言红） |
| M6 | 删除 `step/end` 收敛分支，取消/失败后永久 `…` | `tests/core/metering.test.ts` | KILLED（「取消后收敛」红） |
| M7 | 预算分子混入常量（模拟把观测值并进预算） | `tests/components/UsageBar.test.tsx` | KILLED（80% 正常态断言红） |
| M8 | 事件日志导出漏最后一行（`slice(0,-1)`） | `tests/components/UsageBillPanel.test.tsx` | KILLED（行数/seq 断言红） |
| M9 | 日志导出失败吞掉错误（不显示重试） | `tests/components/UsageBillPanel.test.tsx` | KILLED（`usage-log-error` 断言红） |

**存活：0**。M7 是人工构造的等价「预算被污染」变异（不是速率本身接进预算——代码路径上速率与占用彼此独立），用于确认阈值判据确实钉住分子；语义等价改法（dud）未计入。
