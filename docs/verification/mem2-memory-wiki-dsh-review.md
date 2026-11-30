# mem2-memory-wiki — 契约与对齐复核（DSH 十项）

**日期**：2026-11-30。**复核方式**：独立子代理，输入目标、契约、主规格与一手文件路径，不给实现叙事；
两轮（首轮 GAPS → 修订 → 次轮 PASS）。本文件是复核产物，不是实现验收。

## 结论

**PASS（第二轮）**。首轮 GAPS 全部处置：四条是「DSH 无独立 memory 子系统、无同名机制可对齐」，
已写进 [proposal.md](../openspec/changes/mem2-memory-wiki/proposal.md) 的 What Changes 开头；
一条是 `bash` 绕过 memory CAS 的既有边界，记在 [ADR-0047](../adr/0047-memory-writes-via-bash-bypass-cas.md)。
没有剩余的、必须改契约才能 apply 的缺口。

## 六项契约检查

| 项 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | PASS | verification-contract 的 7 条可观察行为都映射到 tasks 的 2A/2B/2C 与测试 seam；spec 的 Requirement/Scenario 可追踪 |
| ② 可证伪 | PASS | 有明确失败条件：`WRITE_WITHOUT_READ` / `STALE_EDIT` / `MEMORY_FULL` / `MEMORY_NOT_INDEXED` / split 拼接不一致 |
| ③ 坏法覆盖 | PASS | 坏法清单 10 条，覆盖删除顺序、索引预算、`Memory dir`、文件工具读是否满足先读等 |
| ④ 范围 | PASS | non-goals 明确：向量/图、自动抽取、语义去重、git 初始化、跨用户/组织 scope、模型判断式蒸馏、`lint --fix` |
| ⑤ 可读 | PASS | 目标用「装不下 / 按索引读 / 无损拆分」表述，非实现者可读懂 |
| ⑥ 对齐 | PASS（修后） | 已声明 DSH 无独立 memory 子系统、无同名机制；不声称 aligned |

## DSH 十项

1. **Shape**：simplified——新增 `memory/loaded.kind/topics`、`IndexDocument`、topic 目录与 slug；DSH 无独立 memory 子系统。
2. **Mechanism**：simplified——索引注入、topic 按需读、`memory` CRUD 是 mini 扩展；DSH 只有约定文件 + 会话日志。
3. **Semantics**：aligned / simplified——保留 `MEMORY_FULL` / `WRITE_WITHOUT_READ` 等结果词，新增 topic/index 语义。
4. **Invariants**：aligned——A–F 不变；写前 CAS 只覆盖 `memory` 工具路径，`bash` 的残余绕过由 ADR-0008 + ADR-0047 明确。
5. **Surfaces**：aligned——模型（注入/工具）、人（CLI）、日志（`memory/loaded`）、宿主（投影）看到同一份事实。
6. **Failure**：aligned / simplified——孤儿可重试、死链不可重试；多文件写无事务，失败由 lint 兜底。
7. **Composition**：simplified——独立 change，经 `memory.py` / `tools/memory.py` / `turn_loop.py` / CLI 组合，不新增内核 seam。
8. **Bounds**：aligned——索引 4096 B / 32 条、单 topic 16384 B、read 64 KiB、注入正文 8192 B；超限拒绝或截断。
9. **Trust**：aligned / simplified——写走 `memory` 的档位/审批/计划模式；`bash` 越过边界轴是已记录风险，不声称强制。
10. **Replay**：aligned——`replay` 只用 `memory/loaded.content`，不读当前文件；新字段不改变该语义。

## 首轮 GAPS 与处置

| # | 首轮 GAP | 处置 |
|---|---|---|
| 1 | DSH 无独立 memory 子系统，与「对齐 DSH」有本质差异 | 已写入 proposal 的「DSH 对照」段，结论标 simplified/deferred |
| 2 | 读不触发围栏、写只走 memory 是约定而非围栏强制 | 已改写 proposal/design/reference，并链 ADR-0047 |
| 3 | `bash` 可绕过 memory CAS | 新增 ADR-0047，并写入 CURRENT 的开放缺口与触发条件 |
| 4 | 索引/topic 预算与 DSH 单文件 8 KiB 不同 | 标为 mini 扩展的 simplified，不声称对齐 |
| 5 | 坏法清单已覆盖 delete 顺序等 | 无动作（首轮已覆盖） |

## 未纳入本 change

- `session/start.project_root`：改由 MEM4 自己的提案补，roadmap/reference 已同步。
- `bash` 路径解析或 M15b 文件写拒绝：触发条件见 ADR-0047，不在 MEM2 扩围。
