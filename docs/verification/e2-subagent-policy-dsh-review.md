# E2 SubagentPolicy DSH 对齐复核

**日期**：2026-12-04  
**复核对象**：`openspec/changes/e2-subagent-policy/` 的 `proposal.md`、`design.md`、`specs/session/spec.md`、`specs/subagent-delegation/spec.md`、`tasks.md`、`verification-contract.md`，以及 `docs/verification/e2-subagent-policy-uat.md`。  
**事实源**：`docs/reference/dsh-subagent-design.md`（§3 三层结构、§4 生命周期、§5 工具面、§6 权限、§7 额度、§8 交付）、`docs/verification/m12-subagent-delegation-dsh-review.md`（commit `fcc0ad46`）、`docs/reference/e2-component-seams.md`、`openspec/specs/subagent-delegation/spec.md`；现行代码只做形状核对，不改任何文件。  
**证据边界**：本机没有 DSH 源码检出，不能新增源码级赋值点；仓库一手引用与系统笔记之外的论点标「未核到 / 推断」。  
**总判定**：`GAPS`。B 方案是实质抽离，不是只换壳；但结果契约没有覆盖三条现有可达路径，另有若干处文档断言与实现互相矛盾，需修正后再进入 apply。

## 1. 逐项表

| 行为 | DSH（一手引用 / 系统笔记） | mini 本 change | 结论 | 记账 |
|---|---|---|---|---|
| 工具 schema 与 preset 选择 | `tool-subagent` 只有 `agentPreset` / `allowedAgentPresets`，没有任意工具名列表；模型只能选白名单内的整套 preset | `subagent` 工具保留 schema 与结果词；`agent_preset` 枚举改由 `policy.allowed_presets()` 提供 | aligned | 仅命名差异；M14 已落成 |
| spawn 生命周期所有权 | `dsh-subagent` 服务拥有 activation：容量、深度、结算、清理；工具只启动并返回名字 | `SubagentPolicy.spawn` 拥有深度/容量/preset/persona/技能层/子 `SessionEnv`/子日志/等待/取消/最终文本；工具只做参数与结果映射 | aligned（行为） | 结构上服务与后端合并，见下一行 |
| 服务与后端分层 | 服务与 `spawn-in-process` 后端分属不同包，支持外部后端与冷恢复 | 二者合成 `DefaultSubagentPolicy` 一个组件 | simplified | 代价：不能独立替换后端；触发条件：出现异步交付、外部后端或冷恢复时再拆（proposal 已写） |
| 进程内子会话与子日志 | `spawn-in-process` 创建子 Agent，不导入父方 Agent 局部工具限制 | 策略内用 `EventLog.start` 建子日志、构造子 `SessionEnv`，工具表从 preset 编译结果取 | aligned | 不变量 A 保留：子日志仍由 `EventLog` 创建 |
| 深度 | `maxDepth` 默认 1，深度 = 父 + 1；工具级可显式指定 | 默认 1；`DEPTH_EXCEEDED` 是结果词；策略持有 `max_depth` | aligned | 工具级 `maxDepth` 覆盖 deferred，但 proposal 的 deferred 清单漏列（见 G9） |
| 容量 | `maxActiveSubagents` 默认 8，按 subagent 树计，根不占名额，不排队 | 每父会话 8；耗尽 `ACTIVATION_LIMIT_REACHED`；`DelegationState.active` 仍是会话状态 | simplified | 深度 1 时「每树」与「每父」等价（M12 已记账）；策略把 `max_depth` 调到大于 1 后该等价不再成立 |
| preset 解析与工具面来源 | 模型选择 → 配置默认 → 父当前代际；preset 从工具目录组合，不导入父局部限制 | 同一顺序；装配期编译，策略持有 `registries` | aligned | 解析与编译放在装配工厂还是策略本身，spec 措辞需明确（见 G6） |
| persona | preset 可带 persona，进受保护头部 | 同左；子 `session/start.payload.preset_persona` | aligned | 无行为变化 |
| 技能层 | 仓库一手引用与系统笔记没有给出 DSH 对应赋值点 | 由父 `SkillCatalog.scoped` 按 preset `dirs` 派生 | simplified（无 DSH 对照，mini 扩展） | 不得写成 DSH 复刻；本 change 只是把派生搬进策略 |
| 父子日志 | 父只通过一对 tool 记录与子相连，子有独立日志 | 同左；父日志仍只有 `tool/call` + `tool/result` | aligned | 策略不得把子的 `model/*`、`tool/*`、delta 写回父日志 |
| 交付 | DSH 异步：工具只返回 `started subagent <name>`，结果走完成通知；`delivery: caller` 可 await | mini 同步等待，最终文本作为 `tool/result` 返回 | simplified | 信息边界相同（父只拿最终文本）；触发条件：父步需要与子并行或异步交付时 |
| 取消 | 调用方 signal 取消未发布工作；`dispose()` / `drainDescendants` 清理 | 父段取消 → 子按 `ABORTED` 收尾；取消桥在策略内 | simplified | M12 已记账；没有 dispose/drain 生命周期 API |
| 审批 | 进程内子 agent 钉 `never`；父代答已延后 | 继承 approval 模式，门固定 `UNAVAILABLE`；父拿拒绝结果词 | simplified | ADR-0036；本 change 不改 |
| 结果形状 | 最终答案 + 结构化数据 + 停止原因 + 投递失败词 | 最终文本；失败映射为现有结果词 | simplified | 本 change 必须保持结果词表不变（不变量 B） |
| 未配置 / 未知 preset | 没配置 = 继承父组合；配置错 = 装配期报错；运行期未知 = 出错结果、不启动 | 同左；未知 preset 要求 `TOOL_ARGS_INVALID` | aligned（默认）；simplified（运行期路径） | 当前实现有运行期未知 preset 分支，但 `SubagentOutcome` 表达不了 `TOOL_ARGS_INVALID`（G1） |
| 组件清单 / 部署事实 | 无直接 DSH 对照；属 E2 本地机制 | `SessionComponents` 增 `subagent`，payload 9 条；默认 `subagent/inherit`，配置 `subagent/presets`，`DEFAULT_COMPONENTS` 为 `subagent/none` | simplified（无 DSH 对照） | 这是 E2 的可归因清单，不是 DSH 模块复刻 |
| `DelegationState` | DSH 服务拥有 activation / 容量状态 | 人类裁决不抽：仍是会话状态，策略读写 `active` 与 `on_child_finished` | simplified | 深度 1 下等价；不抽是明确的非目标 |
| 延后项 | fork、外部后端、冷恢复、agent 命名、异步完成通知、工具级 `maxDepth` | 均不做 | deferred | fork/外部后端/冷恢复/命名的触发条件见 M12 review；工具级 `maxDepth` 触发条件需补（G9） |
| mini 本地错误路径：无会话运行时、参数不合法、无最终文本 | 无直接 DSH 对照；是 mini 工具结果语义 | 本 change 必须逐点保留，但结果契约没有对应字段 | simplified | 三条都是现有可达路径，见 G1–G3 |

**判据**：每个 spec/design 里出现的 DSH 对照点都有一行；`simplified` 写了代价，`deferred` 写了触发条件；指不到一手赋值点的标「无 DSH 对照」或「未核到」，没有当成已对齐。

## 2. 六项检查

### ① 可追溯

- 目标句 → 可观察行为 1–4 → 判据表的四行，映射完整；行为 1 对应 seam ①，行为 2/3 对应 seam ②/⑦，行为 4 对应 seam ①/⑦。
- 缺口：判据表没有点名 `context.session is None`、`TOOL_ARGS_INVALID`、无最终文本三条既有行为；行为 3 的「既有 subagent 用例全绿」只是间接覆盖，且如果结果契约表达不了这三条，实现者会被迫改测试而不是保行为。见 G1–G3。
- `SubagentOutcome.status` 的每个取值都应有「→ 既有结果词」的映射行；当前缺 `invalid_args`，`ok` 也缺停止原因。

### ② 可证伪

- 行为 1（9 条且顺序固定、两次 hash 相同）、行为 2（fake 哨兵/结果词/preset 快照）、行为 3（默认用例全绿）、行为 4（两份清单不同、A 后续轮仍用 fake）都存在明确失败方式，不是同义反复。
- UAT S4「白名单外的请求在 schema 层不进入执行」不是一个可直接观察的断言：mock fixture 不模拟模型 schema 选择，真正可观察的是调用参数校验结果或子日志的有无。S4 还把「白名单外请求」与「默认 preset 不存在导致退出码 2」混成一场。见 G10。

### ③ 坏法覆盖

- 现有 7 条坏法覆盖了主要虚假完成：只改 payload、限额不生效、preset/persona/技能层仍走闭包、工具自行建子会话、`info` 不稳定、误用默认实现、新增结果词。数量与方向都够。
- 建议补的种子：`subagent_tool_definitions(policy)` 的 `run` 闭包捕获策略，导致组合期 fake 不生效；`session is None` 直接 AttributeError；沙箱放宽/未知 preset 没有可映射状态；无最终文本时丢掉停止原因。它们分别对应 G7、G2、G1、G3。

### ④ 范围

- `Non-goals` 明确：不新增配置键、不改 TOML 形状/默认值、不做 fork/异步/外部后端/冷恢复/工具级深度覆盖、不抽 `DelegationState`、不改内核与结果词表。范围边界清楚。
- 越界信号：`verification-contract.md` 把「`tools/subagent.py` 不含 `MAX_DEPTH`/`MAX_ACTIVE_SUBAGENTS`」写成文件级断言，与 design 里策略字段默认引用这两个常量冲突（G4）；`specs/session` 与 `specs/subagent-delegation` 重复描述整条 spawn 生命周期，容易漂移（G9）。
- 自相矛盾：session 默认场景要求「事件序列与改动前逐点一致」，但同一场景又要求 `components` 增加第 9 项 `subagent/inherit`；payload 已经变了。见 G5。

### ⑤ 可读

- 目标句能被非实现者读懂：把 spawn 生命周期收进会话级组件，换 fake 不改 `turn_loop.py` 与 `tools/subagent.py`，默认行为与结果词不变。
- 行为 2 较长但语义完整；UAT S4 的表述最含糊（「不进入执行」），建议改成可观察的结果词、日志数量或退出码。

### ⑥ 对齐（DSH 十项）

| # | 检查项 | DSH | mini 本 change | 结论 | 记账 |
|---|---|---|---|---|---|
| 1 | 形状（Shape） | 服务有 activation 句柄、delivery 模式、结构化停止原因 | `SubagentRequest` / `SubagentOutcome` 是内部形状，没有 activation 句柄与 delivery 模式 | simplified | 无 completion notification；字段语义见 G1/G3 |
| 2 | 机制（Mechanism） | 工具面 → 服务 → 后端三层 | 工具 → `SubagentPolicy` → `run_session_env` / `EventLog`，服务与后端合并 | simplified | 合并是明确取舍；出现第二种后端再拆 |
| 3 | 语义（Semantics） | 默认 1/8；错误是结果；未知 preset 不启动 | 默认 1/8；超限/拒绝是结果词；但 `TOOL_ARGS_INVALID` 与无最终文本没有结构位置 | simplified | G1/G3；默认值本身不改 |
| 4 | 不变量（Invariants） | 日志唯一真源；父只一对 tool 记录 | `EventLog.start` 建子日志；父仍一对 tool 记录；A–F 不动 | aligned | 策略不得直接写父日志 |
| 5 | 面（Surfaces） | 模型只看工具结果/通知；日志与宿主各一份事实 | 模型看 `tool/result`；子 `session/start` 字段与父日志分开 | simplified | 信息边界相同；没有 user 角色完成通知 |
| 6 | 失败与降级（Failure） | 未配置继承；未知 preset 出错；取消；冷恢复 | 未配置继承；未知 preset 要 `TOOL_ARGS_INVALID`；段取消；冷恢复 deferred | simplified | G1–G3；冷恢复触发条件沿用 M12 |
| 7 | 组合与扩展（Composition） | preset 白名单 + 子注册作用域；不导入父局部限制 | 同左；策略持有编译后的 registries；子组件继承父 `subagent` | aligned | 装配顺序/自引用 catalog 未写清，见 G6 |
| 8 | 资源与约束（Bounds） | 每树 8、深度 1、不排队；工具级深度可覆盖 | 每父 8、深度 1、不排队；工具级覆盖 deferred | simplified | 深度 1 等价；策略把 max_depth 调到 >1 后容量语义偏离 DSH |
| 9 | 信任与授权（Trust） | 子级钉 `never`；沙箱是授权本体；工具面 ≠ 授权 | 继承 approval 模式 + `UNAVAILABLE` 门；工具是能力、授权照旧；ADR-0036 | simplified | 本 change 不改两轴语义 |
| 10 | 回放与确定性（Replay） | 子 `session/start` 带 preset/身份；日志是真源 | 子 payload 带 preset/persona/tools/skills；父清单 9 条 | aligned | `max_depth` / `max_active` 不进 `config_hash`，见文末记账 |

对齐结论中的未核到项：

- proposal 说「DSH 服务也不拥有 runtime」；仓库笔记只说明服务拥有 activation、后端创建子 Session，没有一手赋值点证明 runtime 归属。应标「推断 / 未核到」。
- design 说 DSH 把服务与后端分开「是为了支持外部后端与冷恢复」；这是合理推断，但引用的 README 摘要没有直接原句。建议改成「推断」或补一条具体包/README 锚点。
- 技能层在 DSH 一手引用里没有对应机制，不能写成 aligned；本报告按「无 DSH 对照、mini 扩展」处理。

## 3. 发现的缺口与建议修正

### G1 [blocker] `SubagentOutcome.status` 表达不了 `TOOL_ARGS_INVALID`

- 位置：`design.md:14-21`（status 只有 `ok` / `denied_by_approval` / `denied_by_fence` / `io_failed` / `depth_exceeded` / `activation_limit`）；`design.md:102-104`；`specs/subagent-delegation/spec.md:37`；现行 `src/mini_harness/tools/subagent.py:150-154`（沙箱宽于父 → `TOOL_ARGS_INVALID`）与 `:264-268`（未知 preset → `TOOL_ARGS_INVALID`）；既有测试 `tests/test_subagent.py:492-506`。
- 影响：这是两条现有可达路径。按 B 方案，工具只把 `SubagentOutcome.status` 映射成结果词；status 里没有 invalid args，工具就无法保留 `TOOL_ARGS_INVALID`。若把校验塞回工具，又违背「工具只保留 schema 与结果词映射」的目标。
- 建议：给 `SubagentOutcome` 增加 `invalid_args`（或明确允许 `failure_code == "TOOL_ARGS_INVALID"` 并写映射优先级），在 design 里补一张 status → result word 的完整表；在 tasks 2.4 与验证契约里加「沙箱放宽 / 未知 preset → `TOOL_ARGS_INVALID`、不建子日志」的判据。推荐把「只能收窄」的判定留在策略内，保持生命周期所有权完整。

### G2 [blocker] 工具丢失 `context.session is None` 的既有分支

- 位置：`design.md:79-85` 的 `run` 片段直接 `session.components.subagent`；现行 `src/mini_harness/tools/subagent.py:225-229` 先判空并返回 `TOOL_IO_FAILED`；既有测试 `tests/test_subagent.py:482-489`。
- 影响：没有会话运行时的直接派发会变成 `AttributeError`，而不是结果词；这违反不变量 B（失败也是结果），也破坏「默认路径逐点一致」。
- 建议：在工具取策略前显式判 `context.session is None`，返回 `io_failed` / `TOOL_IO_FAILED`「当前派发上下文没有会话运行时」。在 spec 的 ADDED requirement 或 session 场景补一条；tasks 2.2/2.4 与验证契约加同名判据。

### G3 [blocker] `SubagentOutcome` 缺停止原因，无最终文本的文案无法逐点保留

- 位置：`design.md:14-21`；现行 `src/mini_harness/tools/subagent.py:215-218` 返回「子会话 … 结束（`MAX_STEPS`），没有最终文本」；既有测试 `tests/test_subagent.py:459-479` 断言 `MAX_STEPS` 与「没有最终文本」；`specs/subagent-delegation/spec.md:84-88` 要求默认策略与改动前逐点一致。
- 影响：`ok` + 空 `final_text` 不足以让工具生成今天的文案；若让策略把整句塞进 `final_text`，又混淆了「子会话最终文本」与「工具说明」的语义。
- 建议：给 `SubagentOutcome` 增加 `stop_reason: str | None`（或独立的 `message` 字段），并定义 `ok` + 空文本时的映射；在验证契约和 tasks 2.4 加「无最终文本仍返回说明且含停止原因」的判据。

### G4 [major] 文件级常量断言与策略默认值冲突

- 位置：`design.md:65-66` 的 `max_depth: int = MAX_DEPTH`、`max_active: int = MAX_ACTIVE_SUBAGENTS`；`tasks.md:12`（「删除模块常量」）与 `:14`（「`tools/subagent.py` 不含 `MAX_DEPTH`/`MAX_ACTIVE_SUBAGENTS` 读取」）；`verification-contract.md:21` 同款断言。
- 影响：按 design，`DefaultSubagentPolicy` 就在 `tools/subagent.py`，字段默认值要读这两个常量；按任务/契约的文件级检查，这条实现一定失败。实现者只能二选一：违反设计或违反判据。
- 建议：把判据收窄为「工具 `run` / 闭包不读这两个常量」；或把默认值改成策略内的字面量并保留 `session/delegation.py` 的常量给测试/其他消费者。同步修改 tasks 2.2 的「删除模块常量」措辞，避免歧义。

### G5 [major] 「事件序列与改动前逐点一致」与 9 条组件清单自相矛盾

- 位置：`specs/session/spec.md:13-14`（默认场景要求 `subagent/inherit`，AND 又要求事件序列逐点一致）；`proposal.md:39`（默认路径逐点不变）；`verification-contract.md:7` 与 `:20-23`。
- 影响：`session/start.payload.components` 从 8 条变 9 条，payload 必然变化；按字面判据，默认场景无法通过。实现者可能误以为要避免改 payload，或写出自相矛盾的测试。
- 建议：把断言限定为「除 `session/start.payload.components` 新增末项 `subagent` 外，其余事件/字段逐点一致」；测试同时断言旧 8 项不变、新第 9 项正确、总数为 9。

### G6 [major] 装配顺序、`build_registry` 签名与自引用 catalog 未定义

- 位置：`design.md:91-92`（先 `build_subagent_policy(layered.subagent, skills)`，再 `build_registry(..., subagent_policy=...)`）；`tasks.md:13`；`proposal.md:31`；现行 `src/mini_harness/config/assembly.py:45-151`（`_presets` 先建空 `registries`，再用 `subagent_tool_definitions(presets)` 组 catalog 并回填）与 `:199-241`（`build_registry` 自己算 `known_tools` 并解析 `subagent`）；`src/mini_harness/session/assembly.py:323`。
- 影响：preset 的工具名校验需要「内置工具目录」；目录里又包含 `subagent` 定义，而该定义需要策略来生成 `agent_preset` 枚举。design 没说 `build_subagent_policy` 从哪里拿 `known_tools`、`build_registry` 是否还保留原始 `subagent` 参数、冻结的 `DefaultSubagentPolicy` 如何回填递归注册表。不同实现会得到两种配置解析顺序，错误码优先级可能改变。
- 建议：在 design 里写清单一路径：共享一个 `known_tools(skills)` 构造器；`build_registry` 只接受已构建的 `subagent_policy`（或明确保留 raw 参数的兼容期与弃用条件）；沿用「可变 registries 空表 + 回填」的两阶段构建，并说明 frozen dataclass 里存的是可变映射。补一个「preset 的 tools 含 `subagent`」的测试。

### G7 [major] `subagent_tool_definitions(policy)` 的闭包不得捕获策略

- 位置：`design.md:87`；现行 `src/mini_harness/tools/subagent.py:108-113` 用 `presets` 闭包；`specs/session/spec.md:86-96` 要求组合期注入 fake 策略、不改 `tools/subagent.py` 即可改变派发结果。
- 影响：如果 `run` 继续捕获传入的 policy，组合期替换 `SessionComponents.subagent` 不会生效，测试只能靠重新编译 registry 才能让 fake 起作用；同时工具定义间接持有 preset 表，违反 session 规格「工具 MUST NOT 持有 preset 表」。
- 建议：在 design 明确「`subagent_tool_definitions(policy)` 只用 policy 生成 `agent_preset` 枚举；`run` 必须从 `context.session.components.subagent` 取策略」。补一条测试：registry 用默认策略构建，组合期换 fake，仍观察到 fake 的结果。

### G8 [minor] DSH 对齐表述有未核到与过度归并

- 位置：`proposal.md:16`「DSH 服务也不拥有 runtime」；`design.md:117`「DSH 把服务与后端分开，是为了支持外部后端与冷恢复」；`proposal.md:18` 把「spawn 生命周期与部署事实」直接写 aligned。
- 影响：前两句在仓库引用里没有一手赋值点，属于推断；第三句把「行为对齐」与「服务/后端合并的结构简化」混在一句，容易被读成 DSH 复刻。
- 建议：把前两句标「推断 / 未核到」或补具体一手锚点；对齐结论改成「行为 aligned；结构 simplified（服务与后端合并，代价与触发条件见下）」。

### G9 [minor] deferred 清单漏项与 spec 重复

- 位置：`proposal.md:18` 的 deferred 列表没有「工具级 `maxDepth` 覆盖」，但 `:45` 的非目标里有；`specs/session/spec.md:7` 与 `specs/subagent-delegation/spec.md:80` 重复列出整条 spawn 生命周期。
- 影响：deferred 记账不完整；两处生命周期描述未来可能漂移，出现「改了一处漏了另一处」。
- 建议：把工具级深度覆盖补进 deferred 并写触发条件；session 规格只保留组件清单/接口/装配/payload，生命周期细节放 subagent 规格并交叉引用。

### G10 [major] UAT S3 不可执行，S4 不可直接观察

- 位置：`docs/verification/e2-subagent-policy-uat.md:14` 的 S4，以及 S3 建立在 S2 之上。
- 影响：S2 的 `reader` preset 只给 `read` / `glob`，子会话没有 `subagent` 工具；S3「在 S2 基础上让子会话再调 `subagent`」会先得到 `UNKNOWN_TOOL`，根本到不了 `DEPTH_EXCEEDED`。S4 的「白名单外的请求在 schema 层不进入执行」没有可观察的失败方式，且把白名单请求与「默认 preset 不存在导致退出码 2」混成一场。
- 建议：S3 改用包含 `subagent` 的 preset（或不用 preset 继承父工具表），再断言 `DEPTH_EXCEEDED` 与无孙日志；S4 拆成 S4a（fixture 向 `subagent` 传白名单外的 `agent_preset`，断言 `TOOL_ARGS_INVALID`、无子日志）与 S4b（默认 preset 指向不存在 id，断言装配期退出码 2、无日志）。

### G11 [minor] 测试迁移清单未点名会踩 `DEFAULT_COMPONENTS.subagent = Null` 的用例

- 位置：`tasks.md:18-20`；`tests/test_subagent.py:568-612` 的 `replace(DEFAULT_COMPONENTS, tool=...)` 与 `replace(DEFAULT_COMPONENTS, memory=...)` 仍会调用 `subagent`；`tests/test_components.py:245-272` 的 8 条 payload 断言。
- 影响：任务 3.1 只说「preset 与额度用例」显式传 `subagent=...`；上述继承类用例如果只替换 tool/memory，`DEFAULT_COMPONENTS.subagent` 是 `NullSubagentPolicy`，会得到 `TOOL_IO_FAILED` 而不是预期子会话。任务 3.2「既有 subagent 用例的注入方式」太笼统。
- 建议：在 tasks 3.1/3.2 明确列出这些用例，或让 `tool_harness` 的默认注入覆盖所有 `replace(DEFAULT_COMPONENTS, ...)` 场景（例如统一 helper 先补 `subagent=DefaultSubagentPolicy()`）；同时更新 payload 断言为 9 条。

**记账（不进本轮修改）**：`info.config_hash` 只覆盖 default/allowed/preset 工具名/persona/skill dirs，不含 `max_depth` / `max_active`。当前两者不是配置键，默认实现固定，故不影响本 change；若后续允许按部署配置限额，R3 将无法仅凭清单归因限额差异，届时再把它们纳入 hash。

## 4. 复核结论

**判定：`GAPS`，不建议在修正前进入 apply。**

**B 方案不是只换壳**：

- 工具 `run` 被压到「args → request、取 `components.subagent`、`spawn`、结果词映射」，生命周期确实离开了工具函数；
- 深度、容量、preset、persona、技能层、子 `SessionEnv` 与子日志创建、等待/取消、最终文本都由策略承载；
- `run_session_env`、`EventLog`、工具管线、结果词表与 A–F 不变量未被要求改动；
- 组合期 fake 策略能改变派发结果，符合 E2「可替换 + 可归因」的目标。

**但结果契约有三条 blocker**：`SubagentOutcome` 没有 `invalid_args`、没有停止原因，工具还丢了 `session is None` 分支；这三条都是现行可达路径，且都被「默认路径逐点一致」的判据覆盖，不修就无法同时满足 design 与既有测试。另有 G4、G5、G6、G7 四项 major 文档/机制矛盾，会让 tasks 2.2–2.4 与验证契约无法执行或自相矛盾；G10 的 UAT S3 目前不可执行，S4 不可直接观察。

**建议顺序**：先修 G1–G3 的形状与工具入口（改 design 的 `SubagentOutcome` 与 `run` 片段、spec 的 ADDED requirement），再修 G4–G7 的判据/装配说明，最后修 UAT 与测试迁移清单；修完后按 §0.4 再跑一轮对齐复核，再进入 apply。

**未核到**：DSH 服务与 runtime 的所有权边界、服务/后端分层的设计理由，本报告只能依据仓库内一手引用与系统笔记判断；没有源码检出，不臆造赋值点。

## 5. 实现者修正记录（2026-12-04，非复核者）

| 缺口 | 处理 |
|---|---|
| G1 `TOOL_ARGS_INVALID` 无结构位置 | `SubagentOutcome.status` 增加 `invalid_args`；design 补完整 status → 结果词表；spec/tasks/verification 加沙箱放宽与未知 preset 判据 |
| G2 `session is None` 分支丢失 | design 的 `run` 片段先判空返回 `TOOL_IO_FAILED`；spec 加场景；tasks 2.4 与验证契约加判据 |
| G3 无最终文本文案 | `SubagentOutcome` 增加 `stop_reason`；spec 写明「结束（{stop_reason}），没有最终文本」；验证契约加判据 |
| G4 文件级常量断言冲突 | 判据收窄为「工具的 `run` / 闭包不读常量」；常量保留在 `session/delegation.py` 供策略默认值 |
| G5 9 条清单与「逐点一致」矛盾 | 默认场景改为「除 `components` 新增末项外其余逐点一致、前 8 项不变」；proposal/verification 同步 |
| G6 装配顺序未定义 | design 写明共用 `known_tools(skills)`、两阶段空 `registries` 回填、`build_registry` 保留 raw 参数供既有调用点；tasks 3.3 加递归 preset 用例 |
| G7 工具闭包捕获策略 | design 明确 `subagent_tool_definitions(policy)` 只生成枚举，`run` 必须从会话组件取；tasks 2.4 与验证契约加判据 |
| G8 推断被写成事实 | proposal/design 把 runtime 归属与分层理由标为推断/未核到；对齐结论拆成「行为 aligned / 结构 simplified」 |
| G9 deferred 漏项与重复 | proposal 的 deferred 补工具级 `maxDepth` 及触发条件；session 规格只留接口/装配/payload，生命周期细节交叉引用 subagent-delegation |
| G10 UAT 不可执行 | S3 改为不配 preset（继承父工具表）以到深度闸门；S4 拆为 S4a 白名单外 preset（`TOOL_ARGS_INVALID`）与 S4b 默认 preset 不存在（退出码 2） |
| G11 测试迁移遗漏 | tasks 3.1 点名 `replace(DEFAULT_COMPONENTS, tool/memory=...)` 用例与统一 helper；3.2 点名 payload 断言 |

修正后 `openspec validate e2-subagent-policy --strict` 与 `openspec validate --all --strict`（32 项）均绿。
