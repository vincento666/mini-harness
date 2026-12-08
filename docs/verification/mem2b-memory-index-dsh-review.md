# MEM2b 记忆索引 — 契约与对齐复核

**复核对象**：`openspec/changes/mem2b-memory-index/` 的 proposal / design / spec delta / tasks / verification-contract，以及 `docs/verification/mem2b-memory-index-uat.md`。
**对照材料**：`openspec/specs/memory/spec.md`、`docs/roadmap.md` 的 MEM 段、`docs/reference/memory.md`、`docs/reference/dsh-alignment-checklist.md`、`docs/process/devops-loop.md` §0.3–§0.4，以及当前只读实现。
**复核方式**：独立子代理只读审查；不与 proposal 撰写者共享上下文。
**复核轮次**：第 2 轮（同一契约最多两轮；第 1 轮记录保留在第五节）。
**结论**：**第 2 轮 PASS**。第 1 轮的 2 个 blocker、5 个 major、9 个 minor 均已在 6319833 中收口或有明确落点；第 2 轮无新增 blocker / major / minor。

---

## 一、六项检查

| # | 检查项 | 判定 | 说明 |
|---|---|---|---|
| ① | 可追溯（每条目标有可观察行为与判据） | 不通过 | 主干目标都有判据；但三条明确写进 spec 的 MUST 没有进入验证契约或 tasks：索引预算“含 marker”、同 slug 多行合并、topic 文件已缺失时的删除。新动作“不要求先读、无 digest CAS”也没有判据。见 G-05。 |
| ② | 可证伪（判据能失败，不同义反复） | 通过 | flat 零回归、注入不含 topic 正文、`kind` / `dir` 存在、超限不写半份、半写文案、模式互斥、`replay` 逐点相等，都有可失败形态。建议 flat 零回归使用改动前的 golden，而不是改动后自采基线。 |
| ③ | 坏法覆盖（至少 3 个“做完但不对”） | 通过 | `design.md:125-132` 列了五个：只测索引行不测正文泄漏、半写、复杂度回涨、MEM3 回归、路径暴露。数量够，但验证契约本身没有独立“坏法清单”，只靠 design 兜底。见 G-08。 |
| ④ | 范围（不验什么明确，未混入实现细节） | 通过 | `verification-contract.md:20-25` 与 UAT 的“范围外”都明确排除了索引质量、lint / split / CAS、向量与相关性。契约主体是行为，不是实现步骤。 |
| ⑤ | 可读（非实现者能读懂目标那一句） | 部分通过 | proposal 的“Why”可读；但验证契约没有 §0.3 要求的一句话“目标”，直接进入“必须验证”。见 G-08。 |
| ⑥ | 对齐（同名机制指到一手赋值点；指不到写“无对照”） | 通过 | proposal 明确写“DSH 没有独立 memory 子系统”“不声称 aligned”，只把 Claude Code 当形状参照；没有把 DSH 没有的机制说成已对齐。十项结论见第二节。 |

---

## 二、DSH 十项对齐

**总说明**：`docs/reference/dsh-core-components.md:22` 把“基础记忆”标为**缺**，`docs/reference/memory.md:84` 也写“DSH 没有独立 memory 子系统”。因此十项中与 memory 直接相关的对照均为**无对照**；这不构成 `aligned` 声明。mini 侧只说明本 change 做了什么，不替 DSH 编造实现。

| # | 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 无独立 memory 子系统，无同名类型、字段或文件格式 | `MEMORY.md` 首行 marker；索引行；topic 文件；`MemoryDocument.indexed`；`memory/loaded` 增 `kind` / `dir` | 无对照 |
| 2 | 机制 | 无 memory 注入钩子可对照 | `_maybe_emit_memory` 在每轮装配前读文件、写 `memory/loaded`；冻结注入，压缩遮蔽后重读重发 | 无对照 |
| 3 | 语义 | 无 memory 默认值或结果词可对照 | 无 marker 即 flat（默认）；marker 首行即 index；模式互斥返回 `MEMORY_INDEX_MODE`；新动作不要求先读、无 CAS | 无对照 |
| 4 | 不变量 | 无 memory 专属不变量 | 骑在 mini 自身 A–F 上：A 日志只追加（`memory/loaded` 是唯一注入事实）、B 失败也是结果、E 写围栏、F 可观测；A–F 未放宽 | 无对照（A–F 是 mini 自身约束，不是 DSH memory 对照） |
| 5 | 面 | 无 memory 面可对照 | 模型见索引正文与 `Memory dir:`；日志记 `kind` / `dir`；宿主与 `replay` 只读 `content`；人见工具结果。绝对路径进入模型面与日志面 | 无对照 |
| 6 | 失败与降级 | 无 memory 失败语义可对照 | topic 写成功但索引失败、索引成功但文件删除失败均返回 `TOOL_IO_FAILED` 并说明哪一侧完成；不回滚；文件已缺失视为成功；超限不写半份 | 无对照 |
| 7 | 组合与扩展 | 无 memory 注册 / 分层机制可对照 | 仍是单个 `FileMemoryStore`、两个固定 scope、按文件 marker 切模式；不加插件或新组件 | 无对照 |
| 8 | 资源与约束 | 无 memory 预算可对照 | 索引沿用 2200 / 1375 字符（含 marker）；单 topic 16 KiB；超限拒绝；加载超限截断并置 `truncated` | 无对照 |
| 9 | 信任与授权 | 无 memory 审批 / 围栏可对照 | 六个动作都按写处理：只读档位拒绝、`ask` 先问人、计划模式拒绝；读 topic 走标准文件工具，不加只读动作 | 无对照 |
| 10 | 回放与确定性 | 无 memory 专属回放语义可对照；通用日志回放机制不是本 change 的 DSH 对齐点 | `replay` 只读 `memory/loaded.content`，`fold` 忽略 `kind` / `dir`；改删文件不影响旧会话重放 | 无对照（沿用 mini 已有的“日志唯一真源”机制，不声称 DSH 对齐） |

**建议记账口径**：MEM2b 标为 mini 的自有扩展（与 MEM2 / MEM2t 的结论一致），不要写“对齐 DSH”。

---

## 三、与当前实现的冲突核对

| # | 核对问题 | 结论 | 依据与缺口 |
|---|---|---|---|
| 1 | 主规格 Purpose 仍写“先读后写、digest CAS、8 KiB”，delta 没改 | **构成不可接受的规范漂移** | `openspec/specs/memory/spec.md:4` 仍写 CAS / 8 KiB；而 Requirements 已是 2200 / 1375 且无 CAS，本次 delta 又加 16 KiB topic。delta 只改 3 条 Requirement，没有改 Purpose。见 G-03。 |
| 2 | 注入要求原先“MUST NOT 注入绝对路径”，delta 改为索引模式注入 `Memory dir` | **句内自洽，但边界未写全** | `specs/memory/spec.md:13-14` 已把“不注入绝对路径”限定到 flat，索引模式改为允许 `Memory dir`，没有自相矛盾。但 `Memory dir` 的转义、日志可见性、跨机器 resume 的可读性未在规格里说清。见 G-12、G-15。 |
| 3 | `memory/loaded` 现有 payload 与 `_adopt_memory` 是否兼容新增 `kind` / `dir` | **兼容** | `turn_loop.py:1299-1313` 的 `_adopt_memory` 只读 `scope` 与 `removed`；`fold.py:191-193` 只读 `content`；多出的 `kind` / `dir` 不影响回填与重放。缺口在生产侧：`MemoryDocument` 只加 `indexed`，没有 `dir`；`MemoryStore` 也没有取 topic 目录的接口，见 G-02。 |
| 4 | MEM3 的 `consolidate` 在索引模式被拒，是否与 MEM3 规格 / 实现冲突 | **冲突** | 主规格 `openspec/specs/memory/spec.md:190-214` 的 MEM3 Requirement 仍无条件写“系统 SHALL 允许 `memory(action="consolidate")`”；delta 只在工具 Requirement 里写索引模式返回 `MEMORY_INDEX_MODE`，没有修改 MEM3 Requirement。`design.md:90` 只说详情“说明当前模式与应使用的动作”，没有固定文案。见 G-04。 |
| 5 | 两次原子写（topic → 索引、索引 → 文件删除）的半写窗口是否如实描述 | **基本如实，但有一处措辞可读成原子** | `design.md:73-82` 明确写“先原子写 topic，再原子写索引”“先删索引行并原子写回，再删 topic 文件”，并说明失败后不回滚；`specs/memory/spec.md:180-181` 也要求说明哪一侧完成。问题在 `verification-contract.md:10-11` 的“delete_topic 同时删索引行与文件”可读成一次原子操作，且 `specs/memory/spec.md:180` 对删除场景仍写“两次写入”。见 G-09。 |
| 6 | 索引预算“含 marker”、同 slug 多行合并、topic 文件已缺失时的删除语义，是否在 spec / design / tests 三处一致 | **不一致** | 三者都只在 spec / design 里写了，验证契约与 tasks 没接住：①“含 marker”见 `specs/memory/spec.md:179`、`design.md:72`，契约 `:17` 只写“索引按 scope 字符上限”；②多行合并见 `specs/memory/spec.md:176`、`design.md:71`，契约 `:10` 只写“索引恰一行”，tasks `:14` 只写“同 slug 覆盖”；③文件已缺失时删除见 `specs/memory/spec.md:178`、`design.md:81`，契约与 tasks 都没有。见 G-05。 |

---

## 四、Gap 清单

### Blocker

**G-01 [blocker] 索引模式下的预算 / 截断提示仍指向 flat 专属动作，delta 与主规格互相矛盾**

- 位置：`openspec/changes/mem2b-memory-index/specs/memory/spec.md:46-49`、`:118-120`；`openspec/specs/memory/spec.md:163-168`；`src/mini_harness/memory.py:144-150`；`design.md:75-76`、`:111`。
- 事实：delta 写索引模式下 `add` / `replace` / `remove` / `consolidate` 一律返回 `MEMORY_INDEX_MODE`（`specs/memory/spec.md:61-62`），但同一个 delta 的“超预算加载带 marker” Scenario 仍要求提示“用 consolidate 或 remove 删旧条目”，fencing Requirement 也仍要求 marker MUST 指向 `consolidate` 或 `remove`（`:118-120`）。主规格的“写入与读取暴露预算压力”同样只给 `consolidate` / `remove` 的 80% 提示（`openspec/specs/memory/spec.md:163-168`）。design 只改了索引模式写成功时的 80% 提示，没有改加载截断的 marker。
- 后果：索引被外部写超限后，注入会把模型引向必然返回 `MEMORY_INDEX_MODE` 的动作，模型无法按提示收缩。这是可观察的错误行为，不是措辞问题。
- 需要补的契约：把加载截断提示与 80% 提示按模式分别写死；索引模式指向 `delete_topic` 或“收缩索引”，flat 模式才指向 `consolidate` / `remove`；并同步修改主规格的预算 Requirement 与 fencing Requirement。

**G-02 [blocker] 设计没有定义 topic 目录与 `dir` 从哪个接口取得，`MemoryStore` 协议未扩展**

- 位置：`design.md:13-16`、`:56`、`:59-61`、`:66-82`；`proposal.md:41-43`；`src/mini_harness/components.py:122-138`；`src/mini_harness/memory.py:36-46`、`:83-96`；`src/mini_harness/loop/turn_loop.py:1337-1345`。
- 事实：设计说 `MemoryDocument` “只增一个内部字段 `indexed`”，但 `memory/loaded` 要写 `dir: <绝对路径>`，`render_memory` 也要拼 `Memory dir`；`MemoryDocument` 没有 `dir` 或 topic 目录字段。`MemoryStore` 协议只有 `load` / `read` / `write` / `display` / `info`，没有取 topic 目录或 topic 文件的接口；`FileMemoryStore` 的 `_paths` 是私有的。`write_topic` / `delete_topic` 同样需要 topic 路径，设计只说“topic 路径在 `memory.py`”，没有说工具经哪个接口拿到它。proposal 的 Impact 文件清单也漏了 `components.py`（`MemoryStore` 与 `NullMemoryStore`）。
- 后果：按这份设计实现时，`_maybe_emit_memory` 无法从现有 `MemoryDocument` 产生 `dir`，`tools/memory.py` 也无法在不碰私有属性或新增未约定接口的情况下写 topic。形状（数据与接口）没有写全，apply 会被迫做设计外的接口决定。
- 需要补的契约：在 design 的形状节明确新增哪个接口承载 topic 目录 / topic 文件路径 / `dir`（例如 `MemoryStore` 的新方法或 `MemoryDocument` 的新字段），并列出 `components.py`、`NullMemoryStore`、测试 fake store 的同步影响。

### Major

**G-03 [major] 主规格 Purpose 仍写“先读后写、digest CAS、8 KiB”，本次 delta 未更新**

- 位置：`openspec/specs/memory/spec.md:4`；delta `openspec/changes/mem2b-memory-index/specs/memory/spec.md` 全文；`proposal.md:43`。
- 事实：主规格 Purpose 仍是 MEM2 之前的描述，与自己的 Requirements（无 CAS、2200 / 1375 字符）都不一致；本次 delta 又新增 16 KiB topic 与 index 模式，Purpose 仍说 8 KiB。
- 判断：这是**不可接受的规范漂移**。它不是本 change 引入的，但本 change 正在改同一能力的语义，继续保留会让读者先读到错误的总纲。应在本 delta 重写 Purpose，或明确写“Purpose 由另一 change 负责并给出链接”，不能静默留下。

**G-04 [major] MEM3 的 consolidate Requirement 没有随索引模式限制修改；`MEMORY_INDEX_MODE` 文案未固定**

- 位置：`openspec/specs/memory/spec.md:190-214`；delta `specs/memory/spec.md:61-62`、`:71-72`；`design.md:90`、`:95-96`。
- 事实：MEM3 Requirement 无条件说系统 SHALL 允许 `consolidate`；delta 只在工具 Requirement 里加“索引模式返回 `MEMORY_INDEX_MODE`”。设计只说详情“说明当前模式与应使用的动作”，没有给可断言的文案。
- 后果：只读 MEM3 Requirement 的实现者会做出与 delta 相反的行为；测试也无法钉住两种相反误用（flat 下 `write_topic` 与 index 下 `consolidate`）的详情差异。
- 需要补的契约：修改 MEM3 Requirement 为“flat 模式下”或加同义限定；在 spec 里分别写死两个方向的 `MEMORY_INDEX_MODE` 详情要点（当前模式、应改用哪个动作），作为可证伪判据。

**G-05 [major] 验证契约与 tasks 没有接住三条显式 MUST，另有一条新语义无判据**

- 位置：`verification-contract.md:10-18`；`tasks.md:14-16`；`design.md:71-72`、`:81`；`specs/memory/spec.md:175-181`。
- 缺项：
  1. **索引预算“含 marker”**：spec 与 design 都写了“完整索引文件（含 marker 行）”，契约 `:17` 只写“索引按 scope 字符上限”，tasks `:14` 只写“索引超限”。一个把 marker 排除在预算外、因而允许超限写入的实现可以通过现有契约。
  2. **同 slug 多行合并**：spec 与 design 要求合并为一行、保留首个位置；契约 `:10` 只说“索引恰一行”，没有要求测试准备多行同 slug；tasks `:14` 只说“同 slug 覆盖”；design 的用例清单 `:122-123` 也没有“多行合并”这一项。spec 本身只写“合并为一行”，没有写保留哪个位置，位置判据只存在于 design `:71`，三处也不齐。
  3. **topic 文件已缺失时的删除**：spec 与 design 要求仍删索引行并返回 `OK`；契约 `:10-11` 与 tasks `:14` 都只写“删索引行再删文件”，没有缺失分支；一个返回 `EDIT_TARGET_NOT_FOUND` 的实现可以通过现有契约。
  4. **新动作不要求先读、无 digest CAS**：proposal `:26` 明确“沿用薄工具语义”，但契约与 tasks 没有为 `write_topic` / `delete_topic` 写判据；flat 零回归只覆盖旧四动作。
- 后果：spec 的 MUST 与验收判据脱节，违反六项检查①。
- 需要补的契约：把上述四条写进“必须验证”与 tasks 2.1；预算项明确“marker 行计入”；删除项明确“索引行存在、topic 文件缺失仍成功”；合并项明确“预置两行同 slug，写后恰一行且保留首个位置”。

**G-06 [major] 新增 `MEMORY_INDEX_MODE` 会打破两个既有门禁测试，proposal / tasks 未列更新**

- 位置：`tests/test_tool_registry.py:115-118`；`tests/test_vocabulary_reachability.py:388-389`；`proposal.md:45-46`；`tasks.md:15-16`；`proposal.md:42`。
- 事实：`test_the_outcome_vocabulary_has_thirty_three_values` 断言 `ToolOutcome` 恰好 33 个值；`test_vocabulary_reachability` 断言每个结果词都有可达路径。新增 `MEMORY_INDEX_MODE` 后，这两处都必须改；但 proposal 的测试清单只列了 `test_memory_index.py`、`test_memory_tool.py`、`test_memory_consolidation.py`，tasks 也没写更新词表测试。
- 后果：按当前 tasks 做完，四道门禁里的测试会因词表数量与可达性失败；这不是“补测试”的自然延伸，而是计划漏项。
- 需要补的契约：在 Impact / tasks 里显式列出 `test_tool_registry.py` 与 `test_vocabulary_reachability.py` 的更新，并说明 `MEMORY_INDEX_MODE` 的可达路径由哪个模式互斥用例覆盖。

**G-07 [major] UAT 涉及删除文件与绝对路径暴露，未按流程先问人**

- 位置：`docs/verification/mem2b-memory-index-uat.md:4`、`:12-14`；`docs/process/devops-loop.md:55`。
- 事实：流程要求涉及数据丢失 / 不可逆、权限与安全面的关键 UAT，必须先问人“继续代跑还是人来跑”，人未确认不得记为通过。本 change 的 UAT 场次 3 直接 `delete_topic` 删除 topic 文件，场次 2 / 3 把 `Memory dir` 绝对路径暴露给模型与日志；UAT 文档却只写“执行与判决都由独立代理完成”，没有记录这次人裁。
- 后果：即使五场都跑绿，按 ADR-0025 / §0.4 也不能算关键场次已验收。
- 需要补的契约：在 UAT 文档增加“关键场次归属”一行，明确删除与路径暴露场次是继续代跑还是人来跑，并记录人的决定；未确认前不得把这些场次记为通过。

### Minor

**G-08 [minor] 验证契约缺“一句话目标”与显式坏法清单**

- 位置：`verification-contract.md:1-18`；`docs/process/devops-loop.md:29-33`。
- 事实：§0.3 要求契约先有一句话目标，再有 3–5 条可观察行为、判据、坏法清单、不验什么。当前契约直接从“必须验证”开始；坏法清单在 `design.md:125-132`，不在契约里。
- 后果：非实现者只读契约时，看不到目标与坏法种子；不影响行为正确性，但违反契约结构。补一句目标与四条坏法即可。

**G-09 [minor] “同时删索引行与文件”与“两次写入”措辞可读成一次原子操作**

- 位置：`verification-contract.md:10-11`；`specs/memory/spec.md:180-181`；`design.md:81-82`。
- 事实：design 明确是两步、各自原子、失败不回滚；契约的“同时”与 spec 对删除场景的“两次写入”没有区分“两次文件操作”与“一次原子事务”。虽然契约第 5 条 `:12-13` 覆盖了两侧半写，但第 4 条的措辞仍可能被测试作者理解成一次成功 / 失败判定；此外“write_topic 的第一笔 topic 写本身就失败”这一分支也没有在任何判据里出现。
- 需要补的契约：把“同时”改为“先后”；把“两次写入之间”改为“两步之间”，并明确 write_topic（第一笔失败 / 第二笔失败）与 delete_topic（第一笔失败 / 第二笔失败）的四个分支文案。

**G-10 [minor] marker 首行识别没有定义 CRLF / BOM 处理**

- 位置：`design.md:8`；`specs/memory/spec.md:166`；`src/mini_harness/memory.py:98-108`。
- 事实：规格只说“首行恰为 `<!-- mini-memory-index v1 -->`”。若文件由 Windows 编辑器保存为 CRLF，或带 BOM，按原始文本判断首行会带上 `\r` / BOM，从而静默回落 flat。项目跨 Windows / macOS，这不是不可能场景。
- 需要补的契约：明确“首行”是否允许一个行尾 `\r` 与可选 BOM，并加一条对应边界测试；否则“opt-in 失败但不报错”会被当成 flat 正常行为。

**G-11 [minor] 索引行识别用子串，宽于规格的整行格式**

- 位置：`design.md:70-71`；`specs/memory/spec.md:166-169`。
- 事实：design 说“识别以 `](topics/<slug>.md)` 子串为准”。规格要求索引行是固定格式；子串匹配会把代码块、散文或非索引行里的同样片段当成索引行并原位替换 / 合并。
- 需要补的契约：把识别规则收紧为“整行匹配索引行格式”，或明确子串匹配只用于已确认是索引行的行；并加一条“散文里出现同样链接不被改写”的判据。

**G-12 [minor] `Memory dir` 绝对路径未说明与正文同样转义**

- 位置：`design.md:57`；`specs/memory/spec.md:13-14`；`src/mini_harness/memory.py:78-80`、`:133-152`。
- 事实：现有渲染对正文做 `</system-reminder>` 转义；索引模式新增的 `Memory dir: <绝对路径>` 由环境变量拼出，规格 / design 没有说它也走同一转义。路径通常不可控，但这是注入面，属安全边界。
- 需要补的契约：写明所有进入 `memory/loaded.content` 的文本（含 `Memory dir` 行）都经过同一转义；并在 UAT 观察点里保留路径暴露一项。

**G-13 [minor] ADR 0053 “取代 0048”没有区分保留 no-CAS**

- 位置：`proposal.md:44`；`tasks.md:22`；`docs/adr/0048-memory-thin-tool-no-cas.md:5-11`。
- 事实：ADR-0048 的标题是“放弃 CAS 与索引”。MEM2b 只恢复索引 / topic，仍保留 no-CAS、无先读。若 ADR 0053 直接“取代 0048”，未来读者会以为 CAS 也恢复了；若不取代，又无法解释索引回来了。
- 需要补的契约：在 ADR 0053 里写“部分取代：恢复索引 / topic；保留 ADR-0048 的 no-CAS 与无先读结论”，并在 0048 的 `Status` 里标明被哪一部分取代。

**G-14 [minor] roadmap 的一句话与 MEM4 前提没有随 MEM2b 更新**

- 位置：`docs/roadmap.md:170`、`:176`、`:179`；`tasks.md:21`。
- 事实：roadmap 仍写“MEM4 的前提（索引）仍不存在，需重新评估”；MEM2 行也仍写“由 `memory-thin-tool` 薄化”。tasks 只写“更新 MEM2b 行”，没有要求改这两处。
- 后果：归档后 roadmap 会同时存在“索引不存在”和“MEM2b 已恢复索引”两种说法。补一行任务，明确同步 MEM2 / MEM4 / 一句话即可。

**G-15 [minor] “索引模式注入 MUST 只含索引正文与 Memory dir”与现有渲染包装存在读法冲突**

- 位置：`specs/memory/spec.md:172-173`；`src/mini_harness/memory.py:133-152`；`design.md:57-58`。
- 事实：现有 `render_memory` 还会加 `<system-reminder>` 包装、引导语与 `Memory from:` 行；新增 Requirement 写“注入 MUST 只含索引正文与 `Memory dir`”。如果按字面理解成整条 `content` 只允许这两样，就会与“flat 渲染逐字节不变、index 只加 dir”的实现路径冲突；如果理解成“记忆正文”则没问题。契约没有点明。
- 需要补的契约：把“只含”限定为“记忆正文只含索引正文与一行 `Memory dir`；包装头沿用现有渲染”，并让判据只断言“不含 topic 正文”，不断言整条 content 等于两段拼接。

**G-16 [minor] 参数互斥只在 design，spec 没有写“其余动作 MUST NOT 给 topic / title / summary”**

- 位置：`design.md:41-47`；`specs/memory/spec.md:56-72`。
- 事实：design 明确 write_topic 必填四字段、其余动作 MUST NOT 给 topic / title / summary；spec 的 Tool Requirement 只写 `topic` 必须是 slug，没有写这组互斥。结果 spec 层允许的调用比 design 宽，测试无法从 spec 推出应拒绝。
- 需要补的契约：在 spec 的工具 Requirement 里补一句“其余四个动作 MUST NOT 携带 `topic` / `title` / `summary`；`write_topic` / `delete_topic` MUST NOT 携带 `operations`”，与 design 对齐。

---

## 五、第 1 轮结论（历史，保留；第 2 轮见第六节）

- **verdict：GAPS**。
- blocker：2 条（G-01 索引模式预算 / 截断提示矛盾；G-02 topic 目录与 `dir` 接口未定义）。
- major：5 条（G-03 Purpose 漂移；G-04 MEM3 未修改；G-05 契约未接住显式 MUST；G-06 词表测试漏项；G-07 UAT 未先问人）。
- minor：9 条（G-08 至 G-16）。
- 六项检查：②③④⑥ 通过，①⑤ 不通过 / 部分通过；十项 DSH 对齐全部为**无对照**，不声称 aligned。
- 处理建议：先修 G-01、G-02，再修 G-03 至 G-07；minor 可在同一轮补齐。修完后做第 2 轮复核；同一契约最多两轮，仍不过则升级人裁。

---

## 六、第 2 轮复核记录（6319833）

**复核方式**：重新读取同一组文件；逐条对照第 1 轮 G-01 至 G-16。撰写者已按第 1 轮意见修改契约。ADR 0053 的本体按任务要求留到 apply 阶段，本轮只核对 proposal / tasks 的措辞。

| Gap | 第 2 轮状态 | 收口证据 |
|---|---|---|
| G-01 | 已收口 | `specs/memory/spec.md:50`、`:122-124`、`:166-199` 已按 flat / index 分叉截断 marker 与 80% 提示；同时修改了“写入与读取暴露预算压力”与 fencing Requirement；`design.md:129-130` 同步。 |
| G-02 | 已收口 | `design.md:53-64` 明确 `MemoryDocument.indexed`、`MemoryStore.topic_dir` / `topic_path`、`render_memory(document, *, topic_dir=...)`、`_escape` 与调用方；`proposal.md:41-43` 列了 `components.py` 与 `NullMemoryStore`，`design.md:62-64` 列了 fake store 与 `_maybe_emit_memory`。 |
| G-03 | 已收口 | `design.md:155-165` 给出 Purpose 修订正文；`tasks.md:23` 的 3.4 指定归档 sync 时改写；`proposal.md:44-45` 记录落点。 |
| G-04 | 已收口 | `specs/memory/spec.md:203-204` 把 MEM3 改成 flat-only，`:234-237` 增加索引模式拒绝 Scenario；`design.md:106-108` 固定两个方向的 `MEMORY_INDEX_MODE` 详情；`verification-contract.md:21-22` 要求两个方向各一条。 |
| G-05 | 已收口 | `verification-contract.md:15-17`、`:24-25` 覆盖含 marker 预算、同 slug 多行合并保留首个位置、topic 缺失仍删除、新动作无先读无 CAS；`tasks.md:14` 与 `design.md:141-144` 同步。 |
| G-06 | 已收口 | `proposal.md:48-50` 列入 `test_tool_registry.py` 与 `test_vocabulary_reachability.py`；`tasks.md:14` 明确同步两个词表测试。 |
| G-07 | 已收口 | `docs/verification/mem2b-memory-index-uat.md:6-8` 记录关键场次待人工裁决；`verification-contract.md:50-51` 明确未确认不得记为通过。 |
| G-08 | 已收口 | `verification-contract.md:3` 增一句话目标，`:28-35` 增六条坏法清单。 |
| G-09 | 已收口 | `verification-contract.md:16-20` 明确先后两步、四个失败分支、不得写成一次原子事务；`specs/memory/spec.md:309-317` 与 `design.md:84-98` 已写清两侧。 |
| G-10 | 已收口 | `design.md:8-9`、`specs/memory/spec.md:15`、`:298-299`、`:329-332` 写明可选 BOM 与行尾 `\r`；`tasks.md:9`、`verification-contract.md:12` 有判据。 |
| G-11 | 已收口 | `design.md:10-11` 改为整行正则、禁用裸子串；`specs/memory/spec.md:299-300`、`:334-337` 与 `tasks.md:9`、`verification-contract.md:13` 有判据。 |
| G-12 | 已收口 | `design.md:61`、`:72-74` 与 `specs/memory/spec.md:14` 要求 `Memory dir` 与正文同一 `_escape`；`verification-contract.md:9` 写“转义后的 `Memory dir`”。 |
| G-13 | 已收口（按本轮口径） | `proposal.md:47` 与 `tasks.md:22` 均写“部分取代 0048（恢复索引 / topic，保留 no-CAS 与无先读）”，并要求在 0048 的 `Status` 标明；ADR 本体 apply 阶段落盘，符合要求。 |
| G-14 | 已收口（按本轮口径） | `proposal.md:46-47` 与 `tasks.md:21` 明确同步 MEM2 行与 MEM4 的“前提（索引）仍不存在”；roadmap 本体 apply 阶段改。 |
| G-15 | 已收口 | `specs/memory/spec.md:305-307` 把“只含”限定为“记忆正文”，并明确 `<system-reminder>` 包装、引导语与 `Memory from:` 沿用；`design.md:72-74` 与 `verification-contract.md:9-11` 同步。 |
| G-16 | 已收口 | `specs/memory/spec.md:64-67` 补了 `write_topic` / `delete_topic` 必填与互斥，以及其余四个动作 MUST NOT 携带 `topic` / `title` / `summary`。 |

**六项检查重判**：① 通过（G-05 已进契约与 tasks）；②③④⑥ 通过；⑤ 通过（一句话目标与坏法清单已补）；⑥ 通过（仍明确 DSH 无对照，不声称 aligned）。十项 DSH 对齐结论不变：全部**无对照**。

**第 2 轮结论：PASS。仍存在 gap：无。**
