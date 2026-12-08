# Tasks: 工具调用参数增量的终端可见性

> 进入 apply 前需人审 proposal 的「待裁决」四项；当前 delta 按推荐 A 起草，人裁选 B/C 或要求覆盖 `run` 时整份重写。

## 1. provider 契约与两个实现（切片 1，seam ⑤）

- [x] 1.1 红：`generate` 签名含 `on_tool_delta`；假 SSE 对 index 0 发两段 args，断言两次回调的 `(index, call_id, name, fragment)` 逐值相等；空 `arguments` 条目仍回调一次；只装正文 sink 或走非流式时回调次数为 0，`AssistantTurn.tool_calls` 与非流式相同；只装 `on_tool_delta` 时仍发流式请求并收到回调；工具专用响应下 `on_reasoning` 回调 0 次；片段用非排序键、冒号前后带空格、边界带空白，断言回调值逐字符等于原文
- [x] 1.2 红：mock fixture 的 `tool_deltas` 按数组顺序回调，`id` / `name` 缺省取最终调用值、显式 `""` 保留；`index` 越界、缺 `arguments`、类型不对在会话开始前以 `FIXTURE_INVALID` 退出（退出码 2、不建日志）
- [x] 1.3 绿：`ToolDeltaSink` 进 `provider/contract.py`；`openai_compat` 流式路径每个 wire 条目回调一次且不碰正文/思考 sink；`mock.py` 解析与发送 `tool_deltas`；**所有假 provider**（`test_components.py` 4、`test_turn_loop.py` 7、`test_goal_rounds.py` 4、`test_turn_compaction.py` 4，`test_goal_replay.py` / `test_vocabulary_reachability.py` / `test_cli_run.py` / `test_subagent.py` 各 1；其中 `test_turn_loop.py:533` 是 `*args`）补默认参数

## 2. 步循环透传（切片 2，seam ①）

- [x] 2.1 红：`SessionEnv.on_tool_delta` 被调用时收到当前 `step_id`（如 `t1`），provider 传的空 step 被覆盖；只流参数后**流中断**（`PROVIDER_ABORTED`）→ 无 interrupted message、无 `model/response`；只流参数但**模型完整返回**、取消在写记录前 → 写完整 `model/response`，`streamed=false`、`first_token_ms=null`；带与不带该 sink 的日志事件与载荷逐点相同；压缩摘要请求收到的三个 sink 都是 `None`
- [x] 2.2 绿：`_capture_sinks` 增加第三个包装（不写 `_StepCapture`、不置 `streamed_any`、不写 `first_delta_at`）；`SessionEnv` 加字段；`_run_steps` 的 sink 构造条件与 `PROVIDER_ABORTED` 分支条件都纳入 `on_tool_delta`；正常一步与超限重试两处 `generate` 传参，**压缩摘要调用（`turn_loop.py:1012`）不传**；测试 helper `tool_harness.build_session_env` / `run_session_fixture` 增加 `on_tool_delta` 透传参数，`run_session` / `run_session_env` 不加（`run` 不装工具 sink）

## 3. chat 终端渲染与 observer（切片 3，seam ⑥）

- [x] 3.1 红：`chat --stream` 下 `tool_deltas` 片段在 `[tool] bash ->` 结果行之前出现；`[tool] bash ` 头恰一次，完整行只出现一次；参数块以换行结束、下一块以 `[tool] bash ->` 开头；同一步两个调用各自成行、无 `}{`、两行之间无空行；`name` 晚到时空头写 `?` 且不回头改名；第一段无 id 或 id 晚到都不开行、落盘完整规范行恰一次；空参数不开行且落盘行含 `{}`；首段空、次段非空时照常开行；片段内换行原样保留；`0,1,0` 交错时先收当前行再降级为完整规范行；正文已流时 `[tool]` 另起一行；思考先收行、工具行后正文到达时先换行；该步没有 `tool/call` 时轮末收行；用非规范形态片段断言 stderr 逐字符原文（strip / 排序 / 重序列化会红）
- [x] 3.2 红：`--no-stream` 无片段且规范行各一次，stderr/stdout 与加本能力前逐点相同；`run --stream` + `tool_deltas` 的 stderr 无参数片段；`--stream` 与 `--no-stream` 的 stdout 都没有参数 JSON
- [x] 3.3 绿：`_ChatStreamRenderer.tool_delta`（按 `tool_call_id` 开行/收行/多 index/交错降级/三向交界/轮末清理）；`_tool_observer(renderer)` 按 id 认领、确保收行不重打；`--no-stream` 与 `run` 不装 sink

## 4. 文档与账

- [x] 4.1 归档时从 `docs/CURRENT.md` 的开放缺口移除本条，并在归档记录写明落点（`openspec/changes/archive/2026-12-07-tool-args-streaming/`）
- [x] 4.2 确认没有新增运行时依赖、没有新增事件类型或 payload 字段、没有改 A–F 不变量
- [x] 4.3 补 `docs/adr/0055-*.md`：只记本件的过渡取舍（终端原始片段、只给 chat、本件 ephemeral）；chunk 信封与持久化在 P2/P3 另立 ADR，P3 复审/取代 ADR-0032
- [x] 4.4 壳侧：PRD F4/F6/附录 A 已补统一 chunk（P2 ephemeral / P3 durable）与 provisional 卡；壳前欠债按 `docs/roadmap.md`「壳前流式与远程欠债」推进（P1 单用户远程 → P2 `session-stream`（chat/run/serve/host 同流）→ P3 durable chunks → 协议冻结；多用户无限期后置、不排期），**不在本 change 实现**

## 5. 收尾

- [x] 5.1 真实端点验收：用一个让模型把长命令放进 `bash.arguments` 的提示词，记录 `tool/call` 之前 stderr 已出现参数片段、日志无片段、`replay` 不变；`docs/verification/tool-args-streaming-real-endpoint.md`
- [x] 5.2 UAT 验收（场次手册骨架已在 propose 时建立：`docs/verification/tool-args-streaming-uat.md`；独立代理跑与判决，Ctrl-C 与 tty 观感场次开跑前先问人「继续代跑还是人来跑」）
- [x] 5.3 变异测试一轮：以 `design.md` 的 13 条坏法为准（至少含正文/思考 sink 误用、`streamed_any`/`first_delta_at`、`tool/call` 重打、多调用同行、strip/重序列化、不收行、id 空/晚到开行、交界不换行、交错同行、空参数开行、压缩摘要带 sink）；记录 `docs/verification/tool-args-streaming-mutation.md`；首轮 7/9 存活，补判据后复跑均 KILLED
- [x] 5.4 Learning Gate：把本轮可复用教训写进 `docs/lessons.md`；两条信号并入既有条目 L-074（判据只钉顺序/计数，不钉边界）与 L-117（UAT 场次先核对 fixture 发射顺序能力），不新增收件箱条目（收件箱已超 15 条）
