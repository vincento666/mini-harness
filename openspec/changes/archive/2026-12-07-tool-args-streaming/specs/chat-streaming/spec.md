# Spec Delta: chat-streaming

## MODIFIED Requirements

### Requirement: 流式取消按「该步回复是否已落盘」分叉

`--stream` 下轮进行中收到取消信号时，系统 SHALL 按**该步的完整回复是否已经落盘**分叉。实现上的判断点在「写 `model/response` 之前」：那里若本步流过非空正文增量（正文或思考），说明模型还没返回完，按未落盘处理；没流过则模型已完整返回（只是没流式），按已落盘处理。**工具参数增量 MUST NOT 被当作正文或思考增量**：它 MUST NOT 置 `streamed_any`，也 MUST NOT 写 `first_delta_at`（首 token 指标只看正文/思考）。工具派发期间置位的取消走收尾分支，那条路径上回复已经落盘，因此保留完整记录、不补第二段正文。

- 未落盘（流式读取中途被中断）：按既有轮级取消收尾，已经写出的 stdout 片段 MUST NOT 被撤回，MUST NOT 写该步的 `model/response`；日志写 `error/abort` 与 `step/end`（`stop_reason` 为 `ABORTED`）。
- 已落盘（模型已完整返回，取消落在工具派发或轮内其他窗口）：MUST 保留这条完整记录；MUST NOT 再补第二段正文（屏幕上已显示的增量就是这条记录的前缀）。

无论哪条路，`model/response` 要么不存在、要么是完整记录，MUST NOT 出现半条。进程 SHALL 回到提示符。

#### Scenario: 流式中途取消保留半句

- **WHEN** `--stream` 已显示正文 `半` 后收到 SIGINT，该步的 `model/response` 尚未落盘
- **THEN** stdout 只保留 `半`（加收尾换行），不再出现该步的最终 `content`；日志里该步是 `error/abort` + `step/end ABORTED`，没有 `model/response`

#### Scenario: 工具窗口取消保留完整记录

- **WHEN** 某步流过 delta 且 `model/response` 已落盘，取消发生在随后的工具派发中
- **THEN** 日志保留该条完整 `model/response`；stdout 不出现第二条正文；没有半条记录

#### Scenario: 没有增量时不吞整段

- **WHEN** `--stream` 下 provider 不发正文 delta，模型已完整返回并落盘，此时收到 SIGINT
- **THEN** 该步的完整 `content` 仍被写出（步末回退），日志里是完整 `model/response`

#### Scenario: 关闭流式时形状不变

- **WHEN** `--no-stream` 下轮进行中收到取消信号
- **THEN** 日志形状与加这个能力之前相同（生成已完成则仍写完整 `model/response`）

#### Scenario: 只流过工具参数后流被中断

- **WHEN** 某步只收到工具参数增量、没有正文或思考增量，随后 provider 以 `PROVIDER_ABORTED` 返回（流在 `[DONE]` 前中断）
- **THEN** 该步没有 `model/response`，没有为参数片段补的 interrupted message；stderr 已显示的参数片段不撤回

#### Scenario: 只流过工具参数但模型完整返回后取消

- **WHEN** provider 返回完整 `AssistantTurn`，本步只有工具参数增量；取消信号在写 `model/response` 之前置位
- **THEN** 该步仍写完整 `model/response`（`streamed` 为 `false`、`first_token_ms` 为 `null`），不写 interrupted message；把工具片段当作正文增量会让这条记录消失，判据变红

### Requirement: 流式不改变日志与 provider 契约

`--stream` MUST NOT 把 `model/delta`、`reasoning/delta` 或工具参数增量写进日志，MUST NOT 新增事件类型，MUST NOT 改变 `model/response` 的载荷形状。Provider 仍只经 `generate(messages, tools, signal, on_delta=..., on_reasoning=..., on_tool_delta=...)` 调用；`on_tool_delta` 是可选的，只在 `chat --stream` 的终端渲染路径安装。工具参数增量 MUST NOT 写 stdout。

#### Scenario: 成功一轮的事件类型集合相同

- **WHEN** 同一份 fixture 分别用 `--stream` 与 `--no-stream` 跑完一轮成功回复
- **THEN** 两份日志的事件类型序列相同，`model/response` 的键集合相同，且都不含 `model/delta`

#### Scenario: replay 不受影响

- **WHEN** 对一份 `--stream` 跑出的日志执行 `minihns replay`
- **THEN** 退出码为 0，折叠结果与 `--no-stream` 的同内容日志一致

#### Scenario: 工具参数增量不进日志与 stdout

- **WHEN** `--stream` 下 fixture 声明 `tool_deltas` 并跑完一步
- **THEN** 日志里没有这些片段，stdout 里也没有；`tool/call` 的 `arguments` 仍是完整对象
