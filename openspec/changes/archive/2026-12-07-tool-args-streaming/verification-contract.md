# 验证契约

**日期**：2026-12-07。这是人审的那一页；通过后进入 apply。

## 目标

在 `chat --stream` 下，读者能在工具调用结束之前看到模型正在写入的工具参数，且正文、日志与 replay 都不受影响。

## 可观察行为

1. provider 对流式 `tool_calls` 的每个 wire 条目回调一次参数增量（seam ⑤）
2. 步循环把增量绑定当前 `step_id` 转发，且不污染正文增量、首 token 指标（seam ①）
3. `chat --stream` 的 stderr 在 `tool/call` 之前显示参数片段，且不重复打印（seam ⑥）
4. `--no-stream`、`run --stream`、stdout、日志与 replay 逐点不变（seam ⑥ / ④）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | ⑤：假 SSE 两段 args → 两次回调，`(index, call_id, name, fragment)` 逐值相等；空 fragment 条目仍回调；只装正文 sink / 非流式时回调 0 次，最终 `ToolCall` 相同 |
| 1 | ⑤：只装 `on_tool_delta` 也发 `stream: true` 并收到回调；工具专用响应下 `on_reasoning` 回调 0 次 |
| 1 | ⑤：fixture `tool_deltas` 回调顺序与数组相同，`id`/`name` 缺省取最终调用；`index` 越界 → 退出码 2 + `FIXTURE_INVALID` + 无日志 |
| 2 | ①：回调收到当前 `step_id`；只流参数后**流中断** → 无 `model/response`；只流参数但**模型完整返回**、取消在写记录前 → 记录照写，`streamed=false`、`first_token_ms=null` |
| 2 | ①：带与不带 sink 的日志事件类型与载荷逐点相同；压缩摘要请求收到的三个 sink 都是 `None` |
| 3 | ⑥：片段先于 `[tool] bash ->`；`[tool] bash ` 头恰一次；完整行恰一次；参数块以换行结束、下一块以 `[tool] bash ->` 开头 |
| 3 | ⑥：同一步两个调用各自成行、无 `}{`、两行之间无空行；`name` 晚到写 `?`；第一段无 `id` 或 id 晚到时不开行、落盘完整规范行恰一次 |
| 3 | ⑥：空参数不开行且落盘行含 `{}`；首段空、次段非空照常开行；片段内换行原样保留；交错 `0,1,0` 时先收当前行再降级为完整规范行；正文已流时 `[tool]` 另起一行 |
| 3 | ⑥：思考行先收行再开工具行；工具行打开后正文到达时工具行先换行、`[answer]` 独占一行；该步没有 `tool/call` 时轮末收行 |
| 4 | ⑥：`--no-stream` 无片段且规范行各一次；`run --stream` + `tool_deltas` 的 stderr 无参数片段；**`--stream` 与 `--no-stream` 的 stdout 都没有参数 JSON**；两次运行的日志事件类型序列与键集合相同；`replay` 退出码 0、折叠相同 |

## 坏法清单（变异种子）

> 以 `design.md` 的 13 条为准；这里是同一集合。

1. 把 arguments 片段交给 `on_delta` → stdout 出现 JSON
2. 工具片段置 `streamed_any` / `first_delta_at` → 完整返回后取消丢 `model/response`，或首 token 指标被污染
3. `tool/call` 对已流式调用仍打印规范行 → 长参数出现两遍
4. 未装 sink、非流式或 `run --stream` 也回调 → 那些路径的 stderr 多出片段
5. 同一步两个调用的片段写进同一行 → `}{` 粘连
6. 片段被 strip / 排序 / 重新 `json.dumps` → 不再等于模型原文
7. 命中流式行但不收行 → 结果行粘在参数后面
8. 参数片段交给 `on_reasoning` → stderr 出现 `[thinking]` 且片段混进思考
9. `call_id` 为空或晚到也开行 → 规范行与半截行并存
10. 交界处不换行 → 思考/正文/结果行粘在参数后面
11. 交错片段写进当前行 → 参数错位或 `}{`
12. 空参数也开行 → 最终行丢了 `{}`
13. 压缩摘要请求传了 sink → 摘要变成流式

## 不验什么

- host SSE 的工具参数帧、DSH 式 chunk 折叠与历史回放部分参数
- 工具专属摘要、语法高亮、终端宽度截断与回车重写
- `run --stream` 是否新增工具事件行（本 change 明确不新增），只验它没有参数片段
- 网络与真实端点的稳定性（由收尾真实端点场次覆盖）

## 待裁决

1. 终端呈现方式：A 原始 JSON 增量（推荐）/ B 占位行 + 流末规范行 / C DSH 式摘要
2. 同一步多调用：按 index 分行（推荐）
3. `run --stream` 是否一并覆盖：否（推荐）
4. DSH 持久化差异：**deferred（壳前 P3 `durable-stream-chunks`）**；本件保持 ephemeral，不再把「replay 看不到参数流入」当作永久简化。

**本契约与 design/specs/tasks 按推荐项 A 起草；人裁若选 B/C 或要求覆盖 `run`，整份 delta 重写。**
