# 验证契约

**日期**：2026-12-03。这是人审的那一页；通过后进入 propose。

## 目标

把「本次会话给模型哪些工具、按什么并发跑」从轮循环的过程代码变成可替换的 `ToolPolicy`，且被策略遮蔽的工具无法在派发时执行。

## 可观察行为

1. 默认会话的组件清单多一条 `tool/default`，工具面、并发与事件序列与改动前逐点一致（seam ①）
2. 替换 `ToolPolicy.specs()` 后，`session/start.tools`、`model/request.tools` 与 provider 收到的工具表都跟着变（seam ① / ②）
3. 替换 `ToolPolicy.lookup()` 遮蔽某工具后，即使 provider 仍声明该调用，结果也是 `UNKNOWN_TOOL`（seam ②）
4. 替换 `ToolPolicy.concurrency()` / `max_parallel` 后，同一批只读调用由并发变为串行；策略不能把 `write` 放宽为并行或把上限抬过 8（seam ②）
5. 同一进程两套组件互不影响；无 preset 子会话继承父策略，有 preset 子会话用 preset 表（seam ① / ⑦）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ①：`session/start.payload.components` 6 条且顺序固定；既有默认会话测试全绿 |
| 2 | seam ①：fake `specs()` 隐藏 `bash`，`session/start.payload.tools`、每次 `model/request.tools` 与 recording provider 的工具表都不含 `bash` |
| 3 | seam ②：fixture 仍发 `bash` 调用，`tool/result.outcome == "UNKNOWN_TOOL"` |
| 4 | seam ②：`timed_registry` 记录两个只读调用的执行区间；fake 策略下区间不重叠，默认策略下重叠；把 `write` 判 parallel、上限 99 的 fake 仍得到串行 write 与 ≤8 的只读并发 |
| 5 | seam ①/⑦：A 第二轮仍按 fake 工具面执行、B 按默认；无 preset 子会话 `tools` 与父一致且 fake 遮蔽仍 `UNKNOWN_TOOL`；有 preset 子会话 `tools` 等于 preset 表 |
| 6 | 未绑定默认策略调用 `specs()` 抛 `RuntimeError` |
| 7 | fake `max_parallel <= 0` 时内核夹到 1，批次不死锁且只读调用仍逐个完成 |

## 坏法清单（变异种子）

1. 只改 `SessionComponents.payload()` 加清单，轮循环仍读原始 registry
2. `specs()` 走策略但 `lookup()` 不走，被遮蔽工具仍能执行
3. `_dispatch_batch` 仍用 `definition.concurrency` / 常量 8
4. 默认 `concurrency` 推导与 `ToolDefinition.__post_init__` 不一致
5. `bind_tool` 被跳过或绑定到错误 registry（默认工具面为空 / 子会话 preset 失效）
6. `turn_loop.py` 出现 fake 名称或分支
7. 策略把 `write` 判 `parallel` 或把上限抬过 8，内核没有兜底

## 不验什么

- 六段管线、围栏/审批、CAS、工具实现、结果收尾（`finalize_content` / spill / 剪枝）
- 工具动态注册、远程组件、HMR、组件目录发现、多层 registry
- `guard` / `pre-execute` / `post-execute` 的可注册事件
- A–F 不变量与事件词表本身

## 待裁决

无。人已在 2026-12-03 选定「策略持有 registry、specs/lookup 同源」与「结果收尾保持固定」。
