# e2-skill-catalog — 契约与对齐复核（第二轮）

**日期**：2026-12-04。复核者：独立子代理（只读；与 change 撰写者不共享上下文；输入为 change 文件路径与现有实现，不含实现叙事）。

VERDICT: GAPS

**路径简写**：`proposal.md` / `design.md` / `tasks.md` / `verification-contract.md` / `spec.md` 分别指 `openspec/changes/e2-skill-catalog/` 下的对应文件（`spec.md` 即 `specs/session/spec.md`）；`src/` 与 `tests/` 为仓库根相对路径。

## 契约六项检查

- ① 可追溯 — **PASS**。目标（`verification-contract.md:7`）的 4 条可观察行为（`:11-14`）逐条落到判据表（`:20-23`）和 spec 场景（`spec.md:9-78`）；行为 2 已补 `/skill` / `/<技能名>` 正文，判据表也有对应值。
- ② 可证伪 — **PASS**。判据钉的是可失败的值：8 条清单且末项 `skill/filesystem`、同一装配两次 `config_hash` 相同、fake 哨兵名进入目录/`skill`/`/skills`/host 清单/`/skill`/`/<技能名>`、父快照不含 preset 覆盖、A 后续轮仍走 fake；`turn_loop.py` diff 不含 fake 名是 E2 的硬要求，不是同义反复。
- ③ 坏法覆盖 — **PASS**。6 个坏法都是真失效模式；#2 已补「`/skill` 与 `/<技能名>` 正文仍走 `read_skill_body(skill)` 而不是 `catalog.get()`」（`verification-contract.md:28`），#6 已由判据表 `:20` 的 `config_hash` 稳定断言接住。host `POST /commands` 与 `get()` 返回 `None` 的边界仍未进坏法/判据，见 GAPS 3/5。
- ④ 范围 — **PASS**。`不验什么`（`verification-contract.md:36-40`）明确把命令语义、事件两件套与 `/<技能名>` 开轮时序排除，同时写明「技能正文经组件读取本身在验证范围内」；没有混入实现细节。注意 proposal 的非目标仍与这条范围冲突，见 GAPS 1。
- ⑤ 可读 — **PASS**。目标句（`verification-contract.md:7`）用「换一个 fake 技能目录不改 `turn_loop.py`」表述，非实现者能读懂；行为与判据按 seam 和可观察值组织。
- ⑥ 对齐 — **PASS**。proposal 的 DSH 行只引官方 `skills.md` / `commands.md`（`proposal.md:11-12`）；`sessionSkillCatalog` 明确标为二手汇编且「无法进一步核到赋值点」（`:13`）；`SkillCatalog` 明确写成 mini 的 E2 抽象、DSH 无同名实现（`:16`、`design.md:77`）；proposal 已补 `:18-29` 的十项结论表。一致性补充：payload 8 条顺序在 `proposal.md:36`、`design.md:23,29`、`spec.md:7,12`、`tasks.md:5` 一致，`skill` 追加在 `memory` 之后；子会话 `payload.skills` 的设计（`design.md:63-64`）与 spec（`spec.md:73`）一致；`NullSkillCatalog.scoped` 例外已写入 `spec.md:7`。

**重点核对（第二轮）**

- **命令面正文**：`verification-contract.md:12,21,28`、`spec.md:7,63-64`、`design.md:62`、`tasks.md:19` 都已写 `/skill` 与 `/<技能名>` 正文走 `catalog.get()`；但 `design.md:62` / `tasks.md:19` 的函数清单只点名 `execute_command` 与 host `expand_skill_command`，CLI 的 `/<技能名>` 实际在 `cli/main.py:776-787` 的 `_run_chat_command` 里仍调用 `skill_content(skill, instruction)`。见 GAPS 2。
- **无会话回落**：`spec.md:7` 已写「无会话上下文的直接派发（仅测试辅助，不是会话路径）MAY 回落到装配期快照」；`design.md:61` 同步说明，`tasks.md:14` 保留该回落。第一轮 GAP 2 已解决。
- **`skills_complete`**：`proposal.md:44`、`design.md:63`、`tasks.md:20` 都已写子会话 `skills` 与 `skills_complete` 同取一次快照；但 `verification-contract.md:22` 与 `spec.md:73` 只断言 `payload.skills`，没有断言 `skills_incomplete`。见 GAPS 4。
- **payload 8 条顺序**：`proposal.md:36`、`design.md:23,29`、`spec.md:7,12`、`tasks.md:5` 一致，`provider / approval / tool / context / compaction / failure / memory / skill`，末项 `skill`；`design.md:64` 的 `skill/none`（`DEFAULT_COMPONENTS`）与 `skill/filesystem`（默认装配）也一致。
- **Null scoped 例外**：`spec.md:7` 已写「空目录（`skill/none`）的 `scoped` 返回自身是合法空派生」；`design.md:70` 一致。第一轮 GAP 6 已解决。

## DSH 十项

DSH 行只引 proposal 给出的官方文档：`https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/skills.md`（下称 `skills.md`）与 `.../commands.md`；proposal 未给的 DSH 事实写「无对照」，不补源码路径。proposal `:18-29` 已有十行结论表；本表补 DSH / mini 证据。

| 项 | DSH | mini | 结论 | 触发条件 |
|---|---|---|---|---|
| 形状 | `skills.md`：六级优先根、`<name>/SKILL.md` 或扁平 `<name>.md`、清单注入 + 正文按需、`<skill_content>` / `<skill_resources>` / `<skill_instructions>` 三段；`commands.md`：命令注册表按 agent 作用域，handler 直接执行、不建模型消息 | `SkillCatalog` 的 `snapshot/get/scoped` 包装现有 `SkillRegistry`；四级根、两种文件形状、同一 XML 三段；`commands.py` 仍是纯函数 | aligned | 根数/发现广度的 simplified 已在 M14 ADR-0038 记账，本 change 不改；无新增触发。 |
| 机制 | `skills.md`：清单在 agent 前步/会话启动注入，正文调用时读；`commands.md`：命令 handler 直接执行 | `_maybe_emit_catalog` 在轮首经 `env.components.skill.snapshot()` 观察；命令面正文经 `get()`；命令 handler 直接执行 | simplified | 代价：没有 DSH 的每步/文件 watcher，会话中途增删技能最迟下一轮或下一会话可见；触发：需要即时热更新时（ADR-0038）。 |
| 语义 | `skills.md`：kebab-case、模型/用户可调策略位、未知技能是工具错误（M14 记录） | 同组策略位；未知 `TOOL_ARGS_INVALID`；`NullSkillCatalog` 空快照且 `complete=True` | aligned | 无；组件默认空目录是 mini 组合默认值，不是 DSH 语义。 |
| 不变量 | `skills.md`：正文经 `skill` 工具结果进入模型上下文与日志（M14 记录）；DSH 无「会话级组件替换」的同名不变量（无对照） | 正文仍落 `tool/result`、目录仍落 `user/message`；`SessionComponents` 会话开始冻结；无会话直接派发 MAY 回落装配快照（测试例外） | aligned | 无；若要把 DSH 的 session/scope 生命周期纳入对照，再复核组件替换面。 |
| 面 | `skills.md` 的模型目录/工具面；`commands.md` 的人机命令面；`sessionSkillCatalog` 服务键仅见二手汇编，proposal 明示未核到赋值点（无对照） | 模型目录消息、`skill` 工具、`/skills`/host 命令、`session/start.payload.skills` 与日志；无远程前端 | deferred | 代价：不复刻 `sessionSkillCatalog` 的「只返回元数据、不加载正文」远程面；触发：接入远程/宿主前端需要该服务键时。 |
| 失败与降级 | `skills.md`：不完整发现保留上一版、坏文件跳过（M14 记录） | 根扫不动记 `complete=false`、坏文件跳过、下次装配重试；`NullSkillCatalog` 空目录 | simplified | 代价：没有 DSH 的「保留上一版」逐会话策略；触发：需要严格对齐 DSH 的 incomplete 语义时（ADR-0038）。 |
| 组合与扩展 | `skills.md`：分层注册表（host + 每 scope 一层，近层同名胜出）；`commands.md`：命令按 agent 作用域；组件目录/overrides 是 E2 规划面 | `SkillRegistry.scoped` 派生 preset 层；`SkillCatalog` 进 `SessionComponents`；`CommandRegistry`、组件目录、CLI overrides 不做 | deferred | 代价：命令面仍是纯函数，组件不能从目录发现/覆盖；触发：R2/R3 需要换命令处理器或外部组件目录时（E2 规划 deferred）。 |
| 资源与约束 | `skills.md` 给出清单描述上限；DSH 正文上限 proposal 未记录对照 | `DESCRIPTION_MAX=500`、`CATALOG_BUDGET=2000`、`BODY_LIMIT=32 KiB`；`info` 哈希这三个常量 | simplified | 代价：32 KiB 正文上限是 mini 取舍，未逐点对 DSH；触发：需要与 DSH 的正文预算逐点对齐时。 |
| 信任与授权 | `skills.md`：kebab-case/模型可调校验；技能是本地可信文件；无审批参与 | 同一组策略位；技能仍是本地可信；不新增审批/沙箱边界 | aligned | 无；远程/不可信技能留给 G/R4。 |
| 回放与确定性 | `skills.md`/`commands.md`：技能正文与命令结果作为日志事实；DSH 组件版本/跨版本 replay 无同名对照 | 目录与正文仍进日志；`session/start.payload.components` 多一条 `skill` 的 `{id,version,config_hash}`；跨版本 replay 不在本 change | aligned | 无；跨版本组件 replay 的兼容策略按 E2 规划 deferred，不在本 change。 |

## GAPS

### 第一轮 GAPS 处置

1. **命令面正文绕过 `SkillCatalog.get()` — 已解决（文档层）。** `verification-contract.md:12,21,28`、`spec.md:7,63-64`、`design.md:62`、`tasks.md:19` 都已写 `/skill` 与 `/<技能名>` 正文走 `catalog.get()`。剩余的函数清单遗漏见第二轮 GAP 2。
2. **`skill` 工具无会话回落 — 已解决。** `spec.md:7` 写成 MAY 的测试例外，`design.md:61` 说明理由，`tasks.md:14` 保留该回落。
3. **坏法 #6 无判据 — 已解决。** `verification-contract.md:20` 与 `tasks.md:8` 增加「同一装配两次读取的 `config_hash` 相同」。
4. **host 命令面未进判据 — 已解决（清单面）。** `verification-contract.md:21` 与 `tasks.md:21` 已补 host `GET /commands`；host `POST /commands` 正文仍未显式进判据，见第二轮 GAP 3。
5. **子会话 `skills_complete` 未交代 — 已解决（设计层）。** `proposal.md:44`、`design.md:63`、`tasks.md:20` 已写 `skills` 与 `skills_complete` 同取一次快照；契约/规格未断言，见第二轮 GAP 4。
6. **`NullSkillCatalog.scoped` 例外 — 已解决。** `spec.md:7` 已写空目录返回自身是合法空派生，`design.md:70` 一致。
7. **proposal DSH 调研不是十项 — 已解决。** `proposal.md:18-29` 已补十行结论表；每行的 DSH / mini 证据由本复核表补足。

### 第二轮新增

1. **major — proposal 的非目标/人裁决仍说命令面与 `/<技能名>` 展开不动、只读快照，与契约/设计/任务要求的 `catalog.get()` 冲突。** `proposal.md:56` 写「命令面仍是纯函数，只读组件快照」、`:59` 写「不改 `/<技能名>` 展开与开轮」、`:64` 写「命令面…都不动」；而 `verification-contract.md:12,21,28`、`spec.md:7`、`design.md:62`、`tasks.md:19` 已要求 `/skill` 与 `/<技能名>` 正文走 `get()`。这会让人审/实现误以为命令面不能动。修法二选一：把 proposal 的非目标/人裁决改为「命令语义、事件两件套、开轮时序不变；命令面正文改经组件 `get()`」，或若人裁确实不允许改命令面正文，则收窄 spec/contract 到只看清单。
2. **major — design/tasks 的函数清单漏了 CLI `/<技能名>` 的正文路径。** `design.md:62` 只点名 `execute_command` 与 host `expand_skill_command`；`tasks.md:19` 同样只点名这两个。实际 CLI `/<技能名>` 在 `src/mini_harness/cli/main.py:776-787` 的 `_run_chat_command` 里调用 `skill_content(skill, instruction)`，不是这两个函数。按现 design/tasks 实现，CLI 的 `/<技能名>` 可能仍读盘，而契约 `verification-contract.md:21` 要求它用 fake 正文。修法：在 design/tasks 明确 `cli/main.py::_run_chat_command` 改用 `prepared.components.skill.get()` + `skill_content_body`，并纳入 3.1 / 3.3 判据。
3. **minor — host `POST /commands` 的正文路径未进契约判据。** `verification-contract.md:21` 只写 host `GET /commands` 列出；`tasks.md:21` 只写「host 清单」；`spec.md:64` 的 `/skill` / `/<技能名>` 没区分 CLI 与 host。`design.md:62` 说 host `expand_skill_command` 走 `get()`，但判据没有 host `POST /commands`（`skill` 与 `/<名>`）的 fake 正文断言。修法：把 host `POST /commands` 写进判据，或明确本轮只验 CLI 正文。
4. **minor — 子会话 `skills_complete` 同源未进契约/规格判据。** `proposal.md:44`、`design.md:63`、`tasks.md:20` 已写同一次快照；但 `verification-contract.md:22` 只写「子 `session/start.payload.skills` 反映子快照」，`spec.md:73` 也只有 `payload.skills`，没有 `skills_incomplete`。若实现漏掉 `skills_complete`，现有判据可能不红。修法：行为 3 加一条「子 `skills_incomplete` 与子快照 `complete` 一致」（用 fake scoped `complete=False`）。
5. **minor — 命令面 `get()` 返回 `None` 的结果未定义。** `SkillCatalog.get` 是 `str | None`（`design.md:11`）；`design.md:62` 只说「正文走 `get()`」，没有说 `None` 时 `/skill` 与 `/<技能名>` 输出什么；现有 `read_skill_body` 从不返回 `None`（`src/mini_harness/skills.py:296-304`），改成 `get()` 后这是新的边界。修法：在 design/spec 定义 `None` 的映射（例如命令失败文本或 `TOOL_ARGS_INVALID`），并加判据。

## 结论

第一轮 7 条 GAPS 已全部在文档层解决：命令面正文、无会话回落、hash 判据、host 清单、子会话 `skills_complete` 同源、`NullSkillCatalog.scoped` 例外与 DSH 十项表都补齐了；payload 8 条顺序也一致。第二轮仍有两处 major：proposal 的非目标/人裁决仍禁止命令面正文改动，且 design/tasks 没点名 CLI `_run_chat_command` 的 `/<技能名>` 路径；其余为 host `POST /commands`、子会话 `skills_incomplete` 与 `get()` 返回 `None` 的判据/语义边界。建议先改这五处再 apply。
