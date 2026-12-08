# Tasks: E2 组件接缝 — ToolPolicy

## 1. 组合与清单（切片 1）

- [x] 1.1 `components.py`：`ToolPolicy` / `DefaultToolPolicy` / `bind_tool`；`SessionComponents.tool` 与 payload 6 条；`compose_components(settings, registry=...)`
- [x] 1.2 判据：默认会话 `session/start.payload.components` 恰为 `provider/approval/tool/context/compaction/failure` 6 条；未绑定默认策略调用 `specs` 抛 `RuntimeError`

## 2. 模型面（切片 2）

- [x] 2.1 删除 `SessionEnv.registry` 字段与 `run_session(..., registry=...)` 形参；`SessionEnv(registry=...)` 的四类构造点（`run_session` / `cli._chat_session` / `host` / `subagent`）与 `tests/tool_harness` 改走 `components`
- [x] 2.2 `Prepared.registry` 移除；`assembly` / `cli` / `host` 改读 `prepared.components` 或 `prepared.components.tool`
- [x] 2.3 `start_session` / `run_turn` / `_recover_overflowed_request` 的 `specs()` 全改 `env.components.tool`
- [x] 2.4 判据：默认工具面与改动前逐点一致；fake `specs()` 隐藏的工具不出现在 `session/start.tools`、`model/request.tools` 与 provider 收到的工具表

## 3. 派发与并发（切片 3）

- [x] 3.1 `tools/registry.py` 新增 `ToolCatalog`（只含 `lookup`）；`dispatch_tool_call` 参数收窄；`_dispatch_batch` / `_race_with_cancel` 接 `ToolPolicy`
- [x] 3.2 `exclusive` 取「定义类别 OR 策略类别」；信号量 `max(1, min(tool.max_parallel, 8))`
- [x] 3.3 判据：fake 把只读工具判 `exclusive`（或 `max_parallel=1`）时同批两个只读调用执行区间不重叠；默认策略下仍重叠
- [x] 3.4 判据：fake 把 `write` 判 `parallel`、`max_parallel=99` 时，两个 `write` 仍串行且只读并发仍 ≤ 8

## 4. 遮蔽与会话隔离（切片 4）

- [x] 4.1 fake `lookup()` 不含 `bash` 时，fixture 声明的 `bash` 调用得到 `UNKNOWN_TOOL`
- [x] 4.2 同一进程先 fake 后默认各开一次会话；A 的后续轮仍走 fake，B 走默认；两份清单不同
- [x] 4.3 子会话：无 preset 时子 `tools` 与父一致且 fake 遮蔽在子会话仍 `UNKNOWN_TOOL`；有 preset 时子 `tools` 等于 preset 表
- [x] 4.4 `bind_tool` 被跳过或绑定到错误 registry 时，默认工具面/子会话 preset 判据必须红

## 5. 收尾

- [x] 5.1 真实端点验收
- [x] 5.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/e2-tool-policy-uat.md`）
- [x] 5.3 变异测试一轮（记录 `docs/verification/e2-tool-policy-mutation.md`）
- [x] 5.4 Learning Gate
