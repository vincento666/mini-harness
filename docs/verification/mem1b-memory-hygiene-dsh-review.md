# mem1b-memory-hygiene — 对齐复核

**时点**：propose 定稿后、apply 前（2026-11-30）。
**对照基准**：DSH 无独立 memory 子系统（2026-11-29 核 `master` 文件树与文档），十项对齐不适用；本 change 的对照面改为 **Anthropic《The components of agent memory》**、**Letta（MemGPT）**、**Mem0**、**Claude Code** 与 MEM1 主规格。
**结论**：无设计级偏差；三处人裁见 §3。

## 1. 六项检查

| # | 检查 | 结果 | 依据 |
|---|---|---|---|
| 1 | 提案 Why 有事实支撑，不是叙事 | 通过 | 三个断点都能落到代码：`render_memory` 的 marker 无下一步；`_memory` 的 `append` 无查重；`DESCRIPTION` 无记录指导 |
| 2 | What 只含必要改动 | 通过 | 无新事件、无日志 schema 变化、无内核/装配改动；只动工具、渲染文本、结果词 |
| 3 | Impact 列全 | 通过 | 代码 3 文件、测试 3 文件、规格 1 能力、文档 2 处 |
| 4 | Spec delta 与主规格一致 | 通过 | `MODIFIED` 的 Requirement 头与主规格逐字一致；新增 3 条不与现有 4 条冲突；`search` 明确不满足先读后写 |
| 5 | Tasks 覆盖每条 Requirement / Scenario | 通过 | 1.1/1.2 → 按行检索 5 个 Scenario；1.3/1.4 → 去重 2 个；1.5/1.6 → 预算 2 个；1.7 → marker；1.9 → 结果词可达 |
| 6 | 验证契约可证伪 | 通过 | 5 条可观察行为、5 个变异种子；「不验什么」写清语义检索/topic/日志检索不在本轮 |

## 2. Requirement / Scenario 逐条

| Requirement | Scenario | 判据落点 | 结论 |
|---|---|---|---|
| 记忆按 scope 每轮加载并留下可重放的记录 | 首轮注入两个 scope | `tests/test_memory.py`（既有） | aligned（不改） |
| 同上 | 没变就不重发 | 同上 | aligned |
| 同上 | 外部改动下一轮可见 | 同上 | aligned |
| 同上 | 文件被删后退休 | 同上 | aligned |
| 记忆的 replay 只依赖日志 | 改文件不影响旧会话重放 | `tests/test_memory.py`（既有） | aligned（`search` 不写日志，不影响） |
| 同上 | resume 不重复注入 | 同上 | aligned |
| 记忆可按行检索（新增） | 按行定位 | 1.1 行号断言 | aligned with Claude Code「按需读」；simplified：子串替代文件工具 |
| 同上 | 大小写不敏感 | 1.1 `PNPM` 命中 | aligned |
| 同上 | 结果有上限 | 1.1 40 条 / 4096 字节 | aligned（上限是 mini 自定） |
| 同上 | search 不能替代 read | 1.1 search 后 append → `WRITE_WITHOUT_READ` | aligned（CAS 不被绕过） |
| 同上 | 空 query 被拒 | 1.1 参数校验失败 | aligned |
| 完全相同的追加被拒（新增） | 重复追加被拒 | 1.3 `MEMORY_DUPLICATE`、文件不变 | simplified vs Mem0 冲突消解：只做精确匹配 |
| 同上 | 改述不被误杀 | 1.3 改述 `OK` | aligned |
| 写入与读取暴露预算压力（新增） | 80% 提示 | 1.5 结果含百分比与提示 | aligned（mini 自定） |
| 同上 | 超预算读取提示 | 1.5 `read` 9000 字节含提示 | aligned |
| 记忆写入受档位、审批与计划模式约束（修改） | 只读档位拒绝写 | `tests/test_memory_tool.py`（既有） | aligned |
| 同上 | 只读档位允许检索 | 1.1 read-only 放行 | aligned |
| 同上 | ask 档位先问人 | 既有 | aligned |
| 同上 | 计划模式拒绝记忆写入 | 既有 | aligned |
| 同上 | 计划模式允许检索 | 1.1 plan 放行 | aligned |
| 同上 | 超预算加载带 marker | 1.7 marker 含下一步 | aligned with Claude Code「超限提示重写索引」；simplified：只提示 search/read，不强制重写 |

## 3. 与文章 / 框架的机制对照

| 机制 | 一手说法 | 本 change | 结论 | 记账 |
|---|---|---|---|---|
| L4 开局注入 | Claude Code 只加载前 200 行 / 25 KB，索引 + topic 按需 | 保持 8 KiB 全文注入，加 `search` 补按需 | **simplified** | 8 KiB 规模下全文比索引更省事；topic 与索引留给 MEM3；触发条件：`MEMORY.md` 连续多会话超 8 KiB |
| L1 原始底账 | 文章法则 1：保留原始流水 | 事件日志已满足；本 change 不动 | aligned | — |
| Dreaming 对账 | 审判模型对照流水纠错、拓扑修补、去重剪枝 | 不做 | **deferred** | MEM2；触发条件：MEM1b 落地后，先手动 `memory consolidate` |
| 只记隐性规则 | 文章 §2：易变事实 vs 隐性规则；CL-Bench 反对死板限制 | 工具描述给方向，不写死规则 | aligned | — |
| 索引/仓库两层 | 文章法则 2 | 8 KiB 内不拆层；marker 指向 `search`/`read` | **simplified** | 同上，MEM3 解决 |
| Letta sleep-time | 独立进程/更强模型在空闲期整理，不占主路径 | 不做 | **deferred** | MEM2 的定时器后置到 host；本 change 不引后台任务 |
| Mem0 ADD-only | v3 抽取只加不覆盖，避免错误覆盖 | 只做精确去重，不做抽取/更新 | **simplified** | 改述与矛盾留给 MEM2 的 `MERGE` / `UPDATE` |
| Mem0 混合检索 | 语义 + BM25 + 实体 | 只做子串 | **simplified** | 8–64 KiB 规模不需要向量；触发条件：记忆总量 > 256 KiB 或语义查询成为主要瓶颈 |
| Mem0 五维 scope | user/run/agent/app/org | project/user 两维 | **simplified** | 单用户本地 CLI；ADR 不需要，MEM1 已记账 |
| 记忆块引擎 | Letta core blocks（limit/description） | 不做 | **deferred** | MEM3 用 Markdown 分节；触发条件：需要按块限额/按块注入 |
| 多信号/图检索 | Mem0 v2 图记忆 | 不做 | **deferred** | 同上，规模不匹配 |
| 衰减/剪枝 | 文章 §5：访问频次与置信度衰减 | 不做 | **deferred** | MEM2 的剪枝策略；触发条件：巩固连续 3 次发现无来源/未被引用的条目 |

## 4. 结论与待人裁

- 六项检查全过；没有「看起来对齐但未验证」的项。
- 三处人裁：`search` 上限（40/4096）、重复判定（精确行/块）、新结果词 `MEMORY_DUPLICATE`。
- 若人裁改变其中任一项，先改 design/spec 再进 apply；不进 apply 后再回头改。
