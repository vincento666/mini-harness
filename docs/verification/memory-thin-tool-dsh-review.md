# memory-thin-tool — 契约与对齐复核（DSH 十项）

**日期**：2026-12-01。**复核方式**：独立子代理，输入 proposal / design / spec delta / tasks 与一手资料路径，
不给实现叙事。本文件是复核产物，不是实现验收。

## 结论

**PASS**。`memory-thin-tool` 不声称对齐 DSH——DSH 没有独立 memory 子系统；它对齐的是 Hermes Agent 的
薄工具形状。放弃记忆 CAS 与索引是本 change 的核心取舍，已由 ADR-0048 记录并由人裁决；没有剩余的、
必须改契约才能 apply 的缺口。

## 六项契约检查

| 项 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | PASS | 每条 Requirement 映射到 design D1–D4 与 tasks 的 1.x–4.x；UAT 九场覆盖注入、冻结、三动作、上限、审批、文件边界 |
| ② 可证伪 | PASS | 失败条件明确：`MEMORY_DUPLICATE` / `EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS` / `MEMORY_FULL` / `DENIED_BY_FENCE` / `DENIED_BY_APPROVAL` / `DENIED_BY_PLAN` |
| ③ 坏法覆盖 | PASS | 覆盖 add 重复、replace 0/多、remove 误删、超限写、冻结失效、遮蔽后不重发、resume 重复注入、项目记忆路径跑偏 |
| ④ 范围 | PASS | non-goals 明确：向量、自动抽取、定时巩固、会话级记忆、跨项目共享、索引/lint/split 的替代物 |
| ⑤ 可读 | PASS | 目标用「一个工具、两个文件、三个动作、字符上限」表述，非实现者可读 |
| ⑥ 对齐 | PASS | 明确写「DSH 无独立 memory 子系统」，不声称 aligned；Hermes 对照逐项可核 |

## DSH 十项

1. **Shape**：simplified——单工具 `add` / `replace` / `remove`、两个固定文件、无索引/topic；DSH 无独立 memory 子系统。
2. **Mechanism**：simplified——冻结注入与唯一子串编辑是 mini 扩展；DSH 只有约定文件 + 会话日志。
3. **Semantics**：simplified——删除 `WRITE_WITHOUT_READ` / `STALE_EDIT` 的记忆路径，改为唯一子串失败码；`MEMORY_DUPLICATE` / `MEMORY_FULL` 保留。
4. **Invariants**：aligned / simplified——A–F 不变；E 的「写前必读 CAS」对 `memory` 工具不再成立，由 ADR-0048 记录、人裁接受；文件工具与 `bash` 的边界不变。
5. **Surfaces**：aligned——模型（冻结注入 / 工具）、人（直接编辑项目文件或 CLI 审批）、日志（`memory/loaded`）、宿主（投影）看到同一份事实。
6. **Failure**：aligned——目标不存在/不唯一安全失败；写盘原子；`remove` 可收缩超限文件；无多文件事务。
7. **Composition**：simplified——独立 change，经 `memory.py` / `tools/memory.py` / `turn_loop.py` / CLI 删除组合，不新增内核 seam。
8. **Bounds**：aligned——project 2200 / user 1375 字符，按 Unicode 码点；注入按字符截断；无索引/topic 预算。
9. **Trust**：aligned——三个动作都走档位/审批/计划模式；项目记忆在显式 `--workspace` 时可被文件工具改，是「普通文件」的既有边界。
10. **Replay**：aligned——`replay` 只用日志 `content`，不读当前文件；删除 `kind` / `topics` 不影响旧日志。

## GAPS 与处置

| # | GAP | 处置 |
|---|---|---|
| 1 | DSH 无独立 memory 子系统，无法宣称 aligned | proposal 的「DSH 对照」段写 simplified；Hermes 作为形状来源 |
| 2 | 删除 CAS 与不变量 E 的字面冲突 | ADR-0048 记录取舍与代价；ADR-0047 标 superseded；人裁保留 95% 地板并记覆盖率欠账 |
| 3 | 默认会话模式发现根在围栏外，「项目记忆用文件工具随便写」只在显式 `--workspace` 成立 | 写进 design D4、reference §2 与主规格场景 |
| 4 | 删除 MEM2 高覆盖代码后覆盖率 94.28% < 95%（复测） | 人裁不降地板、不补凑测试；记入 CURRENT，等真实端点/宿主场次 partial 复测 |
| 5 | 旧日志带 `kind` / `topics` / `removed` | `_adopt_memory` 容错；`fold` 只读 `content`；不迁移旧日志 |

## 未纳入本 change

- 宿主工具裁剪与 schema 延迟加载：另立 `host-tool-gating`，只落 proposal / tasks 骨架。
- 用户级记忆的定时整理 / 后台巩固：MEM3 重新提案时再议。
