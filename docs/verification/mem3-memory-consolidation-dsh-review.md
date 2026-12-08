# mem3-memory-consolidation 契约与对齐复核（第二轮）

**复核对象**：`openspec/changes/mem3-memory-consolidation/{proposal,design,tasks,specs/memory/spec,verification-contract}.md`、`docs/verification/mem3-memory-consolidation-uat.md`，对照主规格 `openspec/specs/memory/spec.md`，以及 `src/mini_harness/{tools/memory,memory,events/reader,events/writer,tools/subagent,tools/registry,events/fold,loop/turn_loop}.py` 与既有测试 fixture。

**复核方式**：独立只读子代理，只读文件与只读命令；未改实现、未跑门禁。本机无 DSH 检出，DSH 依据采用仓库已归档一手记录（proposal 引 `deepseek-ai/deepseek-harness@47f9438`），不虚构上游路径与行号。

**第二轮结论**：**GAPS**（blocker 1 / gap 3）。上一轮 3 个 blocker 与 8 个 gap 均已按人裁处置；本轮新增 1 个与证据池组成有关的 blocker——证据池包含 `model/response`，模型可先自述再引用，架空“引用不被核实”；另有 3 个可一句话修正的 gap。

**一句话结论**：形状与原子性已基本自洽，“坐标不可见”“路径逃逸”“缺验证契约”三件事已解决；但“原文摘录”把模型自己的回复也算作证据，校验退化为自证，且 `<12` 码点的结果词在 design 与 spec 之间仍不一致。

## 一、六项检查

| # | 项 | 结论 | 证据位置 | severity |
|---|---|---|---|---|
| ① | 可追溯 | 有缺口：`evidence` 少于 12 码点的结果词在 design（`TOOL_ARGS_INVALID`）与 spec / 契约（`MEMORY_CONSOLIDATION_REJECTED`）之间冲突；UAT 第 1 场的预置笔记来自 `memory/loaded`，按设计不可直接作证据 | `design.md:42`；`spec.md:150-158`；`verification-contract.md:20`；`uat.md:9` | gap |
| ② | 可证伪 | 每条判据都有能失败的对立面：0 次 / 多次 / 过短 / compaction / 坏行 / 超预算 / 审计不可写 / 三态围栏；默认路径的“不读日志”可用“日志不可读仍成功”反证 | `verification-contract.md:17-23`；`tasks.md:5-16` | nit |
| ③ | 坏法覆盖 | 缺最关键的坏法：模型先在自己的 `model/response` 里复述一段摘录，再在下一步引用它；证据池包含 `model/response`，校验会被自证通过 | `design.md:31-32`；`spec.md:124-126`；`loop/turn_loop.py:1561-1568,1581-1590` | blocker |
| ④ | 范围 | `不验什么` 已明确，但没写“证据只证明文本在会话里出现，不证明来源、也不防模型自造”，与 B4 直接相关 | `verification-contract.md:34-40` | gap |
| ⑤ | 可读 | 目标一句可被非实现者读懂 | `verification-contract.md:5` | nit |
| ⑥ | 对齐 | DSH 无 memory 子系统，proposal 明写 `deferred` / 无对照，未冒充一手 | `proposal.md:11-16`；`docs/reference/memory.md:79` | nit |

## 二、DSH 十项对齐

| # | 项 | 结论 | 一手依据或「无对照」 |
|---|---|---|---|
| 1 | 形状（Shape） | deferred | 无对照。本机无 DSH 检出；`proposal.md:11` 依 `deepseek-ai/deepseek-harness@47f9438` 记「仓库树没有 memory 子系统」。mini 形状由 `design.md:7-23` 自定（四动作 + `operations` + 原文摘录）。 |
| 2 | 机制（Mechanism） | deferred | 无对照。DSH 无「谁在何时触发巩固」的组件；mini 由 `memory` 工具在会话内同步执行（`design.md:29-37`）。 |
| 3 | 语义（Semantics） | deferred | 无对照。DSH 无对应默认值与错误词；mini 复用 `MEMORY_FULL` / `TOOL_IO_FAILED` / `TOOL_ARGS_INVALID` 并新增 `MEMORY_CONSOLIDATION_REJECTED`（`design.md:27`；`registry.py:33-66`）。 |
| 4 | 不变量（Invariants） | aligned | A：审计是会话日志之外的旁路文件，不参与注入与 replay，ADR 0052 在 `tasks.md:22` 落地；E：`consolidate` 仍是 `mutates()=True`，围栏三态已进 delta（`spec.md:83-114`）。未改写 A–F。 |
| 5 | 面（Surfaces） | deferred | 无对照。DSH 无此面；mini 新增模型结果词 + 人读审计行，模型面在 `spec.md:118-142`，日志面不变。 |
| 6 | 失败与降级（Failure） | deferred | 无对照。mini 已定义整批拒绝、无变化、超预算、日志坏行、审计失败、崩溃窗口 best-effort（`design.md:41-46`；`spec.md:131-188`）；“日志缺失”的结果词与 reader 实际返回形状仍不一致（见 G10）。 |
| 7 | 组合与扩展（Composition） | deferred | 无对照。mini 是内置 `action` 分支，不做配置/注册/多实例（`design.md:5-23`）。 |
| 8 | 资源与约束（Bounds） | deferred | 无对照。mini 自定 `operations` 1–32、scope 2200/1375 字符；日志只读一次并建索引（`design.md:31,66`），已回应上一轮读放大。 |
| 9 | 信任与授权（Trust） | deferred | 无对照。mini 复用 `read-only` / `ask` / 计划模式；delta 已补 `consolidate` 的只读与 ask Scenario（`spec.md:106-114`），计划模式仅由契约与 tasks 覆盖（见 N2）。 |
| 10 | 回放与确定性（Replay） | deferred | 无对照。审计不进日志、不参与 replay（`spec.md:142`）；`replay` 语义不变，契约与 tasks 2.1 已有逐点判据。 |

## 三、上一轮问题处置

| 编号 | 上一轮问题 | 本轮判定 | 证据 |
|---|---|---|---|
| B1 | 模型拿不到 `<session_id>#<seq>` | **已解决** | 证据改为可见原文摘录（`proposal.md:51`；`design.md:31-32`；`spec.md:122-129`）；模型可从上下文引用 user / model / tool 文本。 |
| B2 | 同目录兄弟会话 / 符号链接逃逸 | **已解决** | 只读 `env.log.path`，不接受 session id 或路径（`design.md:31-32`；`spec.md:126-128`），不存在由输入拼路径的面。 |
| B3 | 缺 §0.3 验证契约页 | **已解决** | 新增 `verification-contract.md`，含目标、5 条可观察行为、判据表、坏法清单、`不验什么`。 |
| G1 | 审计顶层 `reason` / `reasons` 不一致 | **已解决** | `design.md:36` 明写“不设顶层 `reason`”；`spec.md:138-141` 只要求 `operations` 内含逐项 reason；`uat.md:13` 同步。 |
| G2 | 围栏 Requirement 仍写“三个动作” | **已解决** | delta 新增 MODIFIED 块，改为四个动作并补 `consolidate` 的只读 / ask Scenario（`spec.md:83-114`）。 |
| G3 | 超限原文只减不写的 consolidate 被 `MEMORY_FULL` | **已解决** | `design.md:34` 与 delta `spec.md:58-61,78-81,135-136` 均加入“原文已超限且最终更短”的收缩例外。 |
| G4 | 参数互斥 / `reason` 空白无判据 | **已解决** | `design.md:25` 明写 `model_validator`；`spec.md:190-193` 与 `tasks.md:14` 覆盖互斥、0/33、`reason` 空白。 |
| G5 | 新结果词无工具层红测试 | **已解决** | `tasks.md:14`（2.2）明确“`MEMORY_CONSOLIDATION_REJECTED` 的工具层映射”。 |
| G6 | 日志读失败结果词未定义 | **部分解决** | 坏行 / schema 不支持已定为 `TOOL_IO_FAILED`（`design.md:31`；`spec.md:170-173`）；但“日志缺失”与 `read_events` 的实际返回仍不一致（见 G10）。 |
| G7 | roadmap / reference 文档未同步 | **已解决** | `tasks.md:23`（3.4）加入 roadmap MEM3 出口判据与 `docs/reference/memory.md` 工具表；`design.md:59` 纳入切片 3。 |
| G8 | 遗留分支 `change/mem3-thin-consolidation` 未处置 | **已解决** | `proposal.md:53`（人裁决第 10 条）声明取代关系，并约定 `branch-inventory.sh` 盘点后交人处置。 |
| N1 | 逐项重复读整份日志 | **已解决** | `design.md:31,66` 改为一次读入并建索引。 |
| N2 | compaction 摘要可被引用 | **已解决** | `design.md:31,44`、`spec.md:125,160-163` 明确排除 `purpose == "compaction"`。 |
| N3 | 红绿切片不单一切片 | **部分解决** | 切片 1 已改为 1.1 红 → 1.2 绿 → 1.3 红 → 1.4 绿；切片 2 仍是 2.1 / 2.2 两条红测试后一次 2.3 绿（见 N3）。 |
| N4 | `approval_detail` 未落任务 | **已解决** | `tasks.md:15`（2.3）包含 `approval_detail`。 |
| N5 | 审计“不进日志 / 注入 / replay”无判据 | **已解决** | `verification-contract.md:19` 与 `tasks.md:13`（2.1）要求日志事件数不变、`replay` 上下文逐点相同；`spec.md:142` 有 MUST。 |
| N6 | 记忆已写、审计未写的崩溃窗口未定义 | **已解决** | `design.md:46` 明写审计 best-effort 与允许窗口。 |

**新增项**：B4（证据池自证）、G9（`<12` 码点结果词冲突）、G10（缺失日志的实际形状）、G11（审计 home 的测试隔离）。
**仍然存在**：G6 的“日志缺失”残余，已并入 G10 单列；其余上一轮问题均已关闭。

## 第二轮后的撰写者处置（非复核者判决；交人审）

- **B4 已收口**：证据池改为只收 `user/message` 与 `tool/result` 的 `content`；`model/response` 明写为不可引用（`design.md:31,44`；`spec.md:124-131`；新增 Scenario「模型自述不可引用」）。信任边界写进 `verification-contract.md` 的「不验什么」。
- **G9 已收口**：`evidence` 少于 12 码点统一为 `MEMORY_CONSOLIDATION_REJECTED`；`TOOL_ARGS_INVALID` 只留给操作数越界、动作互斥与空 `reason`（`design.md:42`；`spec.md:150-158,190-193`）。
- **G10 已收口**：先判 `env.log.path.is_file()`，缺失 / 坏行 / schema 不支持统一 `TOOL_IO_FAILED`（`design.md:31`；`spec.md:132-133`）。
- **G11 已收口**：切片 2.1 明写测试把 `contracts_home` 指到 `tmp_path`（`tasks.md:13`）。
- **N2 已补**：新增计划模式 Scenario（`spec.md:116-119`）。
- **N3 已拆**：切片 2 改为 2.1 红 → 2.2 绿 → 2.3 红 → 2.4 绿（`tasks.md:13-16`）。
- **N4 / N6 已同步**：proposal 的 Why 与 UAT 第 1 场改为用户消息 / 工具结果原文。


## 四、GAPS 清单

### Blocker

**B4. 证据池包含 `model/response`，模型可先自述再引用，校验退化为自证。**
位置：`design.md:31-32`（可引用文本含 `model/response.payload.content`）、`spec.md:124-126`、`verification-contract.md:17-20`。
依据：当前步的 `model/response` 在工具派发之前落盘（`loop/turn_loop.py:1561-1568` 写入，`:1581-1590` 才派发），且 `content` 进入证据池。模型只要在自己的回复正文里复述一段记忆原文（例如它从 `memory/loaded` 注入里看到的句子），再在 `consolidate` 的 `evidence` 里引用同一段，摘录就会在日志里“恰好出现一次”并通过校验；`memory/loaded` 本身虽被排除，复述它的 `model/response` 反而合格。于是校验证明的是“模型说过这句话”，不是“用户或工具给出过这句话”，`proposal.md:7` 所称“不是另一条无依据的写入路径”在这个路径上不成立。
建议：证据池至少排除 `model/response`，只收 `user/message` 与不由模型直接写出的 `tool/result`；若人裁接受“模型自述也算证据”，则在 `verification-contract.md` 的 `不验什么` 与 spec 里明写这一限制，并补一条坏法“先自述再引用”。（`tool/result` 仍可被 `bash` 等工具造出，若威胁模型含对抗性模型，任何文本型校验都不足以证明来源，需在契约里讲清信任边界。）

### Gap

**G9. `evidence` 少于 12 码点的结果词，design 与 spec / 契约冲突。**
位置：`design.md:42` 写“`evidence` 过短……`TOOL_ARGS_INVALID`”；`spec.md:150-158` 与 `verification-contract.md:20` 写 `MEMORY_CONSOLIDATION_REJECTED`；`tasks.md:5` 未定结果词。
建议：以 spec / 契约为准，把 `design.md:42` 的“`evidence` 过短”移到语义校验（`MEMORY_CONSOLIDATION_REJECTED`），并让 `tasks.md:5` 写明结果词。

**G10. “当前会话日志缺失”在 spec 中映射 `TOOL_IO_FAILED`，但 `read_events` 对不存在文件返回空列表。**
位置：`spec.md:170-173`（缺失 / 坏行 / schema 不支持都 `TOOL_IO_FAILED`）；`design.md:31` 只提 `LogReadFailure`；`events/reader.py:51-59` 在 `not path.is_file()` 时返回 `[]`。
依据：按 design 直接用 `read_events` 实现，缺失日志会走到“摘录 0 次”分支，返回 `MEMORY_CONSOLIDATION_REJECTED`，与 spec 场景冲突。
建议：在 `design.md:31` 或 `tasks.md:6` 明写先判 `env.log.path.is_file()`（或把 `[]` 且文件不存在归为 `TOOL_IO_FAILED`），或改 spec 接受 `MEMORY_CONSOLIDATION_REJECTED`。

**G11. 审计路径挂在 `env.contracts_home`，现有单测 fixture 不覆盖该字段，容易写进真实 `~/.mini-harness`。**
位置：`design.md:35`；`loop/turn_loop.py:176`（默认 `contract_home(os.environ)`）；`tests/test_memory_tool.py:47-68` 的 `_env` 未传 `contracts_home`；仓库约定见 `tests/test_default_workspace.py:4`（黑盒一律把 `MINIHNS_HOME` 指到临时目录）。
建议：在 `tasks.md:13`（2.1）明写构造 `SessionEnv(..., contracts_home=tmp_path/"home")`（或 monkeypatch `MINIHNS_HOME`），并把“审计目录在 tmp 下”作为该用例的前置断言。

### Nit

**N1. “恰好一次”把本轮 `model/response` 正文也计入；模型在调用前复述摘录会被误拒。**
位置：`design.md:31-32,43`；`loop/turn_loop.py:1561-1568`。建议在 `design.md:43` 说明“同一步的模型正文也算一次”，或在工具描述里提醒模型不要在调用前复述。

**N2. `consolidate` 的计划模式只有契约 / tasks 判据，没有 spec Scenario。**
位置：`spec.md:101-104`（只覆盖 `remove`）；`verification-contract.md:13`；`tasks.md:14`。建议补一条计划模式 Scenario，与只读 / ask 对称。

**N3. 切片 2 仍是 2.1、2.2 两条红测试后一次 2.3 绿。**
位置：`tasks.md:13-15`。建议拆成 2a（成功 + 审计）/ 2b（拒绝 + 预算 + 围栏）各自 red → green，或写明打包理由。

**N4. proposal 的 Why 仍用旧 `seq` / “别的 session”措辞，与第二轮证据形状不一致。**
位置：`proposal.md:7`。建议改为“摘录不存在、多次命中、过短或只出现在 compaction 摘要”，与 `spec.md:150-163` 对齐。

**N5. 契约的 5 条可观察行为没有列出参数校验、无变化、审计写失败三个子行为。**
位置：`verification-contract.md:9-13`；它们在 `spec.md:180-193` 与 `tasks.md:14` 有判据。建议在行为 3 下补一句“含参数互斥、无变化、审计失败”，避免审契约的人以为漏了。

**N6. UAT 第 1 场预置的矛盾笔记来自 `MEMORY.md`（`memory/loaded`），按设计不可作为证据。**
位置：`uat.md:9`；`design.md:44`（不读 `memory/loaded`）。建议在跑法里写明“把两条矛盾原文也放进开场 user prompt”，或明确允许模型引用用户指令作为证据，避免把“工具拒绝”误判成模型能力问题。
