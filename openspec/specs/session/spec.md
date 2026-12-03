# session Specification

## Purpose
TBD - created by archiving change e2-component-seams. Update Purpose after archive.
## Requirements
### Requirement: 会话级组件组合与清单

会话开始前 MUST 从一组组件（`provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory`）组合出 `SessionComponents`；轮循环 MUST 只经该组合装配上下文（首装配、压缩后重折、溢出重试重折三处），并只经它判定压缩、provider 失败、工具面与记忆加载，不得在循环里写死这些策略，MUST NOT 直接持有 `MemoryStore`。`ToolPolicy` MUST 同时提供模型可见工具面（`specs`）与派发解析（`lookup`），两者 MUST 同源；被策略遮蔽的工具 MUST 在派发时得到 `UNKNOWN_TOOL`。`ToolPolicy` MUST 提供每次调用的并发类别与并行上限，轮循环 MUST 按它调度同一批调用；策略 MUST 只能收窄调度（把 `parallel` 追加为 `exclusive` 或降低上限），内核仍 MUST 保证会改动的工具串行、同时运行的 `parallel` 在 `[1, 8]` 内。`MemoryStore` MUST 提供 `load` / `read` / `write` / `display` 与组件清单项；`memory` 工具与子会话 MUST 只经 `SessionComponents.memory` 读写记忆。`session/start.payload.components` MUST 记录本次会话的组件清单 `[{id, version, config_hash}]`，MUST NOT 写文件路径或密钥。组合只在会话开始时发生；运行中的会话 MUST 不受后续替换影响。

#### Scenario: 默认组合与现状一致

- **WHEN** 不指定任何覆盖、用 CLI 默认审批模式开会话
- **THEN** 组件清单按 `provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` 的顺序各一条，含 `tool/default` 与 `memory/file`，且 `version` 与 `config_hash` 稳定；host 与子会话的 `approval` id 分别反映 `host` 门与 `unavailable` 门
- **AND** 同一输入的模型请求、工具面、记忆注入、停止理由与事件序列与改动前逐点一致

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

#### Scenario: 同一进程两套组件互不影响

- **WHEN** 同一进程先用 fake 组合开会话 A，再用默认组合开会话 B，然后让 A 再跑一轮
- **THEN** 两份 `session/start.payload.components` 不同
- **AND** A 的后续轮仍按 fake 的工具面与调度执行，B 的所有轮都按默认

