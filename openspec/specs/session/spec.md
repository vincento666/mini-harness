# session Specification

## Purpose
TBD - created by archiving change e2-component-seams. Update Purpose after archive.
## Requirements
### Requirement: 会话级组件组合与清单

会话开始前 MUST 从一组组件（`provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` / `subagent` / `runner`）组合出 `SessionComponents`；轮循环 MUST 只经该组合装配上下文（首装配、压缩后重折、溢出重试重折三处），并只经它判定压缩、provider 失败、工具面、记忆加载与技能目录，不得在循环里写死这些策略，MUST NOT 直接持有 `MemoryStore`、技能注册表或子代理 preset 表。`ToolPolicy` MUST 同时提供模型可见工具面（`specs`）与派发解析（`lookup`），两者 MUST 同源；被策略遮蔽的工具 MUST 在派发时得到 `UNKNOWN_TOOL`。`ToolPolicy` MUST 提供每次调用的并发类别与并行上限，轮循环 MUST 按它调度同一批调用；策略 MUST 只能收窄调度（把 `parallel` 追加为 `exclusive` 或降低上限），内核仍 MUST 保证会改动的工具串行、同时运行的 `parallel` 在 `[1, 8]` 内。`MemoryStore` MUST 提供 `load` / `read` / `write` / `display` 与组件清单项；`memory` 工具与子会话 MUST 只经 `SessionComponents.memory` 读写记忆。`SkillCatalog` MUST 提供 `snapshot` / `get` / `scoped` 与组件清单项；模型目录消息、命令面、子会话以及**会话运行期**的 `skill` 工具 MUST 只经 `SessionComponents.skill` 发现技能与读取正文，MUST NOT 从 `session/start.payload.skills` 或装配期 `settings.skills` 折出模型目录。无会话上下文的直接派发（仅测试辅助，不是会话路径）MAY 回落到装配期快照。`get()` 返回 `None` 时，`skill` 工具与命令面 MUST 按未知技能失败，MUST NOT 读盘或开启轮次。子会话的 preset 技能层 MUST 由父 `SkillCatalog.scoped` 派生（近层同名胜出），父会话视图 MUST NOT 受影响；子会话的 `session/start.payload.skills` 与 `skills_incomplete` MUST 同取一次派生快照。空目录（`skill/none`）的 `scoped` 返回自身是合法空派生。`SubagentPolicy` MUST 提供 `info`、`allowed_presets()` 与 `async spawn(request, parent, *, parent_tool_call_id)`；`subagent` 工具 MUST 只经 `SessionComponents.subagent.spawn` 执行委派，MUST NOT 直接读深度/容量常量、持有 preset 表或自行创建子会话；无会话运行时的直接派发 MUST 在任何策略调用之前返回 `TOOL_IO_FAILED`。spawn 生命周期（深度、容量、preset、persona、技能层、子会话与子日志、等待与取消）的细节见 `subagent-delegation` 规格；策略 MUST 返回结构化结果，工具 MUST 把它映射为既有结果词（`OK` / `TOOL_ARGS_INVALID` / `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED` / `DENIED_BY_APPROVAL` / `DENIED_BY_FENCE` / `TOOL_IO_FAILED`），MUST NOT 新增结果词。子日志 MUST 仍经 `EventLog` 创建，父日志 MUST 仍只有一对 `tool/call` + `tool/result`。`CommandRunner` MUST 提供 `info`（`id` / `version` / `config_hash`）；会话运行期的 `bash` MUST 只经 `SessionComponents.runner` 取执行器，MUST NOT 在工具层直接调用 `default_command_runner()`；无会话上下文的直接派发（仅测试辅助）MAY 使用注入的 `runner` 或平台默认。子会话 MUST 继承父组合的 `runner`。`session/start.payload.components` MUST 记录本次会话的组件清单 `[{id, version, config_hash}]`，MUST NOT 写文件路径或密钥。组合只在会话开始时发生；运行中的会话 MUST 不受后续替换影响。

#### Scenario: 默认组合与现状一致

- **WHEN** 不指定任何覆盖、用 CLI 默认审批模式开会话
- **THEN** 组件清单按 `provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` / `subagent` / `runner` 的顺序各一条，含 `tool/default`、`memory/file`、`skill/filesystem`、`subagent/inherit` 与平台对应的 `runner/posix` 或 `runner/win32`，且 `version` 与 `config_hash` 稳定；host 与子会话的 `approval` id 分别反映 `host` 门与 `unavailable` 门
- **AND** 除 `session/start.payload.components` 新增末项 `runner` 外，同一输入的模型请求、工具面、记忆注入、技能目录消息、停止理由与其余事件序列与改动前逐点一致；清单前 9 项不变、总数为 10

#### Scenario: 配置了 preset 时清单反映 subagent/presets

- **WHEN** 配置文件带 `[subagent]` 段并用默认审批模式开会话
- **THEN** 组件清单里 `subagent` 项是 `subagent/presets`，其 `config_hash` 由 default / allowed / 各 preset 的工具名 / persona / skill dirs 派生，同一配置两次开会话稳定
- **AND** 未配置 `[subagent]` 的会话该项是 `subagent/inherit`；两种情况末项都是 `runner/<platform>`

#### Scenario: 替换 ContextPolicy 改变装配

- **WHEN** 测试注入一个在装配后追加一条哨兵 user 消息的 `ContextPolicy`
- **THEN** `context/assembled` 记录的消息里出现该哨兵，下一次 `model/request` 的上下文与该记录一致
- **AND** `turn_loop.py` 不含该 fake 的分支

#### Scenario: 替换 CompactionPolicy 改变压缩

- **WHEN** 测试注入一个 `shadowed_range` 恒为 `None` 的 `CompactionPolicy`
- **THEN** 越线时不再写 `compaction/summary`，按现有语义走向 `CONTEXT_WINDOW_EXCEEDED`

#### Scenario: 替换 FailurePolicy 改变重试

- **WHEN** 测试注入一个把 provider 上下文超限判为非超限的 `FailurePolicy`
- **THEN** 不再触发请求级压缩重试，直接按 provider 失败收尾

#### Scenario: 替换 ToolPolicy 遮蔽工具面

- **WHEN** 测试注入一个 `specs` 与 `lookup` 都不含 `bash` 的 `ToolPolicy`
- **THEN** `session/start.payload.tools`、每次 `model/request.tools` 与 provider 收到的工具表都不含 `bash`
- **AND** fixture provider 仍声明一次 `bash` 调用时，该调用的 `tool/result.outcome` 为 `UNKNOWN_TOOL`

#### Scenario: 替换 ToolPolicy 改变并发调度

- **WHEN** 测试注入一个把只读工具判为 `exclusive`（或 `max_parallel` 为 1）的 `ToolPolicy`
- **THEN** 同一批两个只读调用的执行区间不重叠
- **AND** 默认策略下同一批只读调用仍可重叠

#### Scenario: 策略不能放宽内核并发边界

- **WHEN** 测试注入一个把 `write` 判为 `parallel`、`max_parallel` 为 99 的 `ToolPolicy`
- **THEN** 两个 `write` 仍串行执行，同时运行的只读调用仍不超过 8

#### Scenario: 替换 MemoryStore 改变注入

- **WHEN** 测试在组合期注入一个返回哨兵正文的 `MemoryStore`（不修改 `turn_loop.py`）
- **THEN** `memory/loaded.content` 是 `render_memory` 对该哨兵文档的渲染结果，模型上下文包含该正文
- **AND** `session/start.payload.components` 的 `memory` 项反映该 fake 的 `info`
- **AND** 默认 `FileMemoryStore` 的注入结果与改动前逐点一致

#### Scenario: 记忆写入与子会话都走组件存储

- **WHEN** 测试注入一个把写入记在进程内字典的 `MemoryStore`，经 `memory` 工具执行 `add`
- **THEN** 写入落在该 fake store，磁盘上的默认路径不变；子会话读写同一份组件存储

#### Scenario: 替换 SkillCatalog 改变目录、正文与命令面

- **WHEN** 测试在组合期注入一个 `snapshot()` 返回哨兵技能、`get()` 返回哨兵正文的 `SkillCatalog`（不修改 `turn_loop.py`）
- **THEN** 模型目录消息含该哨兵技能，`skill` 工具返回该哨兵正文，`/skills` 与 host 命令清单列出它
- **AND** `/skill <名>` 打印该哨兵正文，`/<技能名>` 展开成含该哨兵正文的 `user/message`
- **AND** `session/start.payload.components` 的 `skill` 项反映该 fake 的 `info`
- **AND** 默认 `FilesystemSkillCatalog` 的目录消息、正文与命令清单与改动前逐点一致

#### Scenario: 目录有名字但正文取不到

- **WHEN** `SkillCatalog.snapshot()` 列出技能 `x`，但 `get("x")` 返回 `None`
- **THEN** `skill` 工具返回 `TOOL_ARGS_INVALID`，`/skill x` 返回 `ok=false`，`/<x>` 打印读不出正文且不开轮

#### Scenario: 子会话 preset 层经 scoped 派生

- **WHEN** 父会话用默认 `FilesystemSkillCatalog`，子会话按 preset 的 `dirs` 派生一层
- **THEN** 子会话的目录消息与 `skill` 工具看到 preset 层的同名覆盖与层独有技能
- **AND** 父会话的目录消息与 `skill` 工具仍只看到全局层
- **AND** 子会话 `session/start.payload.skills` 与 `skills_incomplete` 反映同一份派生后的快照

#### Scenario: 替换 SubagentPolicy 改变 spawn 行为

- **WHEN** 测试在组合期注入一个 `spawn` 直接返回哨兵 `ok` 与哨兵文本、不创建子会话的 `SubagentPolicy`（不修改 `turn_loop.py` 与 `tools/subagent.py`）
- **THEN** `subagent` 工具的 `tool/result` 是 `OK` 且正文为该哨兵文本，父日志仍只有一对 tool 记录，磁盘上没有新的子会话日志
- **AND** `session/start.payload.components` 的 `subagent` 项反映该 fake 的 `info`

#### Scenario: 替换 SubagentPolicy 改变限额与 preset

- **WHEN** 测试注入一个 `spawn` 返回 `depth_exceeded`（或 `activation_limit`）的 `SubagentPolicy`，再注入一个用哨兵 preset 创建子会话的 fake
- **THEN** 前者让 `subagent` 的 `tool/result` 是 `DEPTH_EXCEEDED`（或 `ACTIVATION_LIMIT_REACHED`）且不建子日志；后者让子 `session/start.payload` 的 `preset`、`tools`、`preset_persona` 与技能快照都来自该 fake
- **AND** 工具的 `run` 与工具定义闭包不再读取 `MAX_DEPTH` / `MAX_ACTIVE_SUBAGENTS`，也不再持有 preset 表；常量仍留在 `session/delegation.py` 供策略默认值与测试使用

#### Scenario: 替换 CommandRunner 改变 bash 执行

- **WHEN** 测试在组合期注入一个记录调用、返回哨兵退出码与输出的 `CommandRunner`（带稳定 `info`），再用默认注入参数跑一次 `bash`（不修改 `turn_loop.py` / `tools/bash_tools.py` 的分支）
- **THEN** `bash` 的 `tool/result` 内容来自该 fake，`runner` 记录的入参是 `(command, 工作区根, timeout, sandbox, os_write_deny)`；`session/start.payload.components` 的 `runner` 项反映该 fake 的 `info`
- **AND** 默认组合下同一命令仍由平台 adapter 执行，输出 / 退出码与改动前逐点一致
- **AND** 有会话上下文时，即使 `bash_tool_definitions(runner=...)` 注入另一个 runner，也不会被采用（真实会话只认组件）

#### Scenario: 同一进程两套组件互不影响

- **WHEN** 同一进程先用 fake 组合开会话 A，再用默认组合开会话 B，然后让 A 再跑一轮
- **THEN** 两份 `session/start.payload.components` 不同
- **AND** A 的后续轮仍按 fake 的工具面、调度、技能目录、子代理策略与命令执行器执行，B 的所有轮都按默认

