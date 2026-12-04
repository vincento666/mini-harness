# Design: MEM3 离线巩固

## 1. 形状（数据与接口）

`memory` 工具参数扩为四个动作；前三项字段不变：

```python
class ConsolidationOperation(BaseModel):
    action: Literal["add", "replace", "remove"]
    content: str | None = None
    old_string: str | None = None
    new_string: str | None = None
    evidence: str            # >=12 字的原文摘录
    reason: str              # 非空短句

class MemoryArgs(ToolArgs):
    action: Literal["add", "replace", "remove", "consolidate"]
    scope: Literal["project", "user"]
    content: str | None = None
    old_string: str | None = None
    new_string: str | None = None
    operations: list[ConsolidationOperation] | None = None   # consolidate 必填，1..32
```

校验规则：`consolidate` 必须给 `operations`（长度 1–32），且 MUST NOT 同时给 `content` / `old_string` / `new_string`；其余三个动作 MUST NOT 给 `operations`。每个 operation 的必填字段与现有逐条动作一致（`add` 要非空 `content`；`replace` 要 `old_string` 与 `new_string`；`remove` 要非空 `old_string`），另需 `evidence`（去首尾空白后 ≥12 个 Unicode 码点）与非空 `reason`。互斥与空白检查用 `model_validator(mode="after")`，不能依赖 pydantic 默认 `extra="ignore"`。

新增结果词 `MEMORY_CONSOLIDATION_REJECTED`（`tools/registry.py` 的 `ToolOutcome`）；日志不可读复用 `TOOL_IO_FAILED`；超预算 `MEMORY_FULL`；参数问题 `TOOL_ARGS_INVALID`。`mutates()` 恒为 `True`，审批详情写 `consolidate {scope} MEMORY.md（N 项）`。

## 2. 机制（谁在何时做什么）

1. **读两侧**：读一次当前 scope 的记忆正文，再读一次当前会话日志 `env.log.path`（不是目录里的其他日志）。先判 `env.log.path.is_file()`；不存在、读不动或含坏行（`LogReadFailure`）→ `TOOL_IO_FAILED`，整批不写。日志只读一次，把可引用文本建进内存索引：`user/message.payload.content` 与 `tool/result.payload.content`。**不把 `model/response` 放进证据池**，也不读 `memory/loaded`、`session/start.prompt` 与 compaction 摘要：模型自己的回复不能自证。
2. **证据校验（先于任何写入）**：每个 operation 的 `evidence` 去掉首尾空白后，必须在上述文本里**恰好出现一次**；0 次 → 拒绝；多次 → 拒绝（要求摘录足够有辨识度）；少于 12 个 Unicode 码点 → 拒绝。不按 session id、不读其他路径，因此不存在目录逃逸面。信任边界：这证明「原文在本会话的用户消息或工具结果里出现过」，不证明语义相关性，也不对抗恶意模型用 `bash` 伪造工具输出。
3. **记忆侧语义**：`add` 的重复检查、`replace` / `remove` 的唯一子串匹配都在当前记忆正文（内存副本）上完成，规则与逐条工具完全相同。任一项失败 → 整批拒绝（`MEMORY_CONSOLIDATION_REJECTED`），详情带 1-based 操作序号与原因；不写盘、不审计。
4. **落盘**：全部成功后再比最终正文与原文。相同 → `OK`「未产生变化，未写盘」；不同 → 预算检查：`final <= limit` 或「原文已超限且 final 更短」时允许写（后者沿用逐条 `remove` 的收缩例外），否则 `MEMORY_FULL`（整批未写）。用 `store.write(..., enforce_budget=...)` 原子写。
5. **审计**：写入成功后，向 `env.contracts_home / "consolidations" / f"{env.log.session_id}.jsonl"` 追加一行 JSON（`O_APPEND` + `fsync`）。字段：
   `schema_version=1`、`ts`（UTC ISO）、`session_id`、`scope`、`before_digest`、`after_digest`（正文 UTF-8 的 sha256 hex）、`sources`（去重排序后的 evidence）、`operations`（原样记录 action / content / old_string / new_string / evidence / reason）。不设顶层 `reason`。审计目录按需创建。追加失败返回 `TOOL_IO_FAILED`，详情明确「记忆已写入，但审计写入失败」，不尝试回滚记忆。
6. **默认路径**：没有 `consolidate` 的调用不读会话日志、不碰 `consolidations/`，逐条 `add` / `replace` / `remove` 的字节与事件序列与改动前一致。

## 3. 语义（默认值、边界、错误）

- 批量是原子的：证据、操作、预算三类失败都在写盘前发生；成功后只有一个最终写入点。
- `operations` 越界（0 或 33）、动作互斥冲突或 `reason` 空白在参数校验阶段失败（`TOOL_ARGS_INVALID`），不读日志、不写盘；`evidence` 少于 12 码点属证据校验失败（`MEMORY_CONSOLIDATION_REJECTED`）。
- 证据摘录必须在日志的允许文本里**唯一**命中：同一句在用户消息与工具结果里各出现一次也会被拒，迫使模型引用有辨识度的原文。
- 不把 `model/response` 计入证据池：否则模型可先在自己的回复里复述一段记忆原文，再在下一步引用它，校验就退化为自证。
- 不读 `session/start.payload.prompt`、不读 `memory/loaded`、不读 compaction 摘要：这些不是可引用的原始流水。
- 审计文件按 session 一份，只追加；不轮转、不朗读、不参与注入或 replay。它是给人看的旁路记录，不是第二真源——ADR 0052 记录这一取舍。
- 审计是 best-effort：记忆写入成功后进程崩溃，允许出现「记忆已变、审计缺失」的窗口；不为此引入事务或两阶段提交。
- 不新增事件类型、不改 `memory/loaded` 与折叠；A（会话日志唯一真源）不被改写：审计是会话日志之外的旁路文件，明确不用于重建上下文。

## 4. 提示面

- `DESCRIPTION` 增加 `consolidate`：一次提交 1–32 项、每项必须有当前会话里的原文摘录与理由、整批原子；摘录要在会话里出现过且足够独特。
- 80% 提示与 `render_memory` 的截断 marker 从「先 remove 旧条目」改为「先 consolidate 或 remove 旧条目」。
- 不改变模型可见字段的命名；不新增只读动作。

## 5. 测试策略（seam ②）

- 切片 1（纯逻辑）：证据索引与唯一匹配、批量应用与失败原子性。用例覆盖：成功、伪造摘录、摘录过短、摘录多次命中、`model/response` 自述不可引用、重复 add、replace 0 次 / 多次、无变化、内存副本不被部分修改。
- 切片 2（工具与审计）：工具入口、参数互斥校验、`MEMORY_CONSOLIDATION_REJECTED` 映射、日志缺失 / 坏行、超预算与净变短例外、审计成功行的字段与前后 digest、审计写失败、逐条动作默认路径不变、成功巩固后会话日志事件数不变且 `replay` 上下文逐点相同。
- 切片 3（提示面与记账）：description / 80% / marker 文案；ADR 0052；`docs/roadmap.md` MEM3 段与 `docs/reference/memory.md` 的同步。
- 测试文件：`tests/test_memory_consolidation.py`、`tests/test_memory_tool.py`；只用临时目录与 fixture provider，不碰真实端点。

## 6. 风险与对策

- **假过**：只在成功路径测「审计行存在」会漏伪造引用。判据必须包含「摘录不存在 / 多次命中 / 过短 / 只在模型自述里出现都整批拒绝，文件字节不变、审计不存在」。
- **自证**：若把 `model/response` 放进证据池，模型可以先复述再引用；判据必须有一条「仅在本步模型回复里出现的摘录被拒」。
- **半写**：任一操作失败后仍写盘会导致部分整理；判据直接比较文件字节与审计文件不存在。
- **日志读放大**：不逐项 `read_events`；一次读入并建索引，32 项共用。
- **审计失败歧义**：可能出现「记忆已变、审计缺失」；结果必须说清，测试固定这一文案。
- **范围蔓延**：不做定时、自动触发、lint、影子 store、跨会话引用；出现这些需求就停。

## 7. 延后（deferred）

跨会话证据引用、MERGE / SPLIT 动作、自动剪枝、lint 报告、定时或后台巩固、跨 scope 批量、CLI 子命令、达到 80% 自动巩固、审计文件轮转、基于巩固结果的索引/topic 重建。
