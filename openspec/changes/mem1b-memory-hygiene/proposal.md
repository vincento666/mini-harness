# mem1b：记忆卫生加固（检索 / 去重 / 预算反馈）

## Why

MEM1 已归档（2026-11-29），注入、CAS、审批与 replay 都成立；但记忆一旦长过 8 KiB 就出现三个断点：

1. **截断是死路**。注入在 8192 字节处截断，marker 只说「截断了」，模型不知道还能 `read` 全文或按行定位，于是继续盲写。
2. **`append` 会堆积**。没有重复检测，同一事实重试两次就占两份预算；写到 80% 也没有压力提示，直到 `MEMORY_FULL` 才被迫清理。
3. **工具描述不教「记什么」**。当前描述只讲参数与错误码。Anthropic《The components of agent memory》把「只记隐性规则、不记易变事实」列为输入端第一道防线；CL-Bench 同时警告，别用死板规则限制强模型（Opus 5 在严苛限制下奖励 0.828 → 0.594），给方向即可。

这三条都不动内核、不改注入语义，属于「让现有 8 KiB 用得干净」的加固；topic 文件、离线巩固、向量检索留给 MEM2/MEM3。

## What Changes

- **`memory` 增加 `search`**：大小写不敏感的子串匹配，逐行返回行号；上限 4096 字节；空 query 在参数校验阶段拒绝；只读，不替代 `read`（不更新 `last_read`，不能绕过先读后写）。
- **完全相同的 `append` 被拒**：命中已有完整行/块返回 `MEMORY_DUPLICATE`，不写盘、不改状态；只做精确匹配，不做语义相似。
- **预算压力可见**：写入结果给 `N/8192 字节（P%）`，`P ≥ 80` 追加合并/删除提示；`read` 的正文超过 8192 字节时，末尾提示注入只含前 8192 字节、可用 `search` 定位。
- **截断 marker 可执行**：`truncated … to 8192 bytes.` 后补「用 `search` 定位或 `read` 取全文」。
- **工具描述给方向**：只记跨会话仍有用的隐性规则、决策与坑；一行一条；不记临时状态、可推导事实、密钥；更新旧事实用 `replace`。

## Impact

- 代码：`tools/memory.py`（action、校验、结果）、`memory.py`（截断 marker）、`registry.py`（结果词）、`tests/test_memory.py` / `tests/test_memory_tool.py` / `tests/test_vocabulary_reachability.py`。
- 规格：`memory` 能力新增 3 条 Requirement、修改 1 条；无新事件、无日志格式变化，`replay` 不受影响。
- 文档：`docs/reference/memory.md` 增补；分析见 `docs/analysis-memory-architecture-2026-11-30.md`。

## Non-goals

分节模板、topic 文件、离线巩固（MEM2）、向量/图检索、自动抽取、衰减、跨用户/组织 scope、`search` 的语义相似。

## 人裁（三处）

1. `search` 上限取 **4096 字节**（已人裁）——单条字节上限，不单列条数；够定位，不会把上下文塞满。
2. 重复判定只做「完整行/完整块精确匹配」（推荐）——不误杀改述；语义去重留给 MEM2 的 MERGE。
3. 新增结果词 `MEMORY_DUPLICATE`（推荐）——比静默 OK 更可诊断；代价是词表与可达性判据各加一条。
