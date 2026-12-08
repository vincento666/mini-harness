# 契约与对齐复核：memory-write-topic-tool

复核者：独立子代理（只读，不与撰写者共享上下文）；时间 2026-12-08；输入为 proposal / design /
verification-contract / tasks / spec delta 与主规格、现行实现路径。

## 六项检查

| 检查 | 结论 | 依据 |
|---|---|---|
| ① 可追溯 | PASS | 目标 → 可观察行为（schema `required`、演练 10/10、语义零漂移、围栏三态、工具面）→ 判据/测试迁移点，均落在 tasks 与契约 |
| ② 可证伪 | PASS | 每条判据都有失败形态；坏法清单给出可复现的反例 |
| ③ 坏法覆盖 | PASS | 5 条以上：默认值导致 `required` 为空、`memory` 残留 `write_topic`、写入顺序/文案漂移、漏 `PLAN_BLOCKED_TOOLS`、绕过固定路径 |
| ④ 范围 | PASS | 只拆 topic 写入；`add` / `replace` / `remove` / `delete_topic` 与注入、预算、replay 不动 |
| ⑤ 可读 | PASS | 非实现者能从目标句与 WHEN/THEN 读懂 |
| ⑥ 对齐 | PASS | 见下十项 |

## DSH 十项

Shape / Mechanism / Composition = **deferred**：DSH（`deepseek-ai/deepseek-harness@47f9438`）没有 memory
子系统（`mem3-memory-consolidation` 已按一手仓库核对并记 `deferred`），本 change 是 mini 自有扩展，
工具名与字段形状无一手对照可抄。

Semantics / Invariants / Surfaces / Failure / Bounds / Trust / Replay = **aligned**：错误词、预算、
原子写、两笔失败文案、围栏三态、工具面与 `payload.tools`、replay 语义都与既有 memory 规格逐点一致；
不新增运行时依赖、不改 A–F。

## 内部矛盾（复核提示）

- 现行实现仍是单一 `memory` 工具、`MemoryArgs` 含 `write_topic`；这是本 change 要改的对象，不是契约矛盾。
- `PLAN_BLOCKED_TOOLS` 当前只含 `memory`；apply 时必须加新工具名。
- 主规格与 delta 在归档前会并存新旧描述；归档时 sync delta 后由 `openspec validate --all --strict` 校验。

## 反方坏法（作者可能没想到）

只注册新工具但没从 `memory` 的 action 枚举里移除 `write_topic`：模型继续走旧路径，演练读数不会改善。
apply 的判据里必须有一条「`memory` 的 schema 枚举不含 `write_topic`」，而不是只断言新工具存在。

## 结论

**PASS**。契约无需返工，进入 apply。
