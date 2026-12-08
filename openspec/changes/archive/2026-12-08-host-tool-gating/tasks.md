# Tasks

## 0. 调研与人裁（完成）

- [x] 0.1 DSH 一手资料复核：工具面由入口模板 + 预设决定；`toolUpdate` 是 prefix cache 路由，
  不是 schema 懒加载。产物：`docs/verification/host-tool-gating-dsh-review.md`。
- [x] 0.2 provider 调研：OpenAI 兼容接口全量发送工具数组，无原生 deferred tools；
  `toolUpdate` 型懒加载标 `deferred`。
- [x] 0.3 人裁五项（2026-12-08，记录在 design §4）：能力来源 = entry；缺失工具省略 +
  `UNKNOWN_TOOL`；schema 延迟加载本 change 不做；`present`/`ask_user` 仅 chat 与 host 保留；
  审批默认值不变。
- [x] 0.4 UAT 场次骨架：`docs/verification/host-tool-gating-uat.md`。

## 1. 宿主能力声明（seam ① / ⑥）

- [x] 1.1 判据：`run` / `serve` / `subagent` 的 `session/start.payload.tools` 没有
  `present` 与 `ask_user`，`payload.capabilities` 是 `[]`；`chat` / `host` 两者都有，
  `capabilities` 排序后为 `["ask_user", "present"]`；子会话不继承父的壳能力
- [x] 1.2 实现 `capabilities_for_entry`、`SessionSettings.capabilities` 与 payload 字段；
  三个 CLI 装配入口（`_run` / `_serve` / `_chat`）与 host 的 `create_session` 都显式传
  `entry`，跑绿 1.1
- [x] 1.3 坏法覆盖：`chat` 漏传 entry → 工具静默消失；`payload.capabilities` 与
  `specs()` 不同源 → 审计面与模型面不一致；`--resume` 用日志旧能力覆盖本次装配 → 错

## 2. 注册表裁剪（seam ②）

- [x] 2.1 判据：`ToolDefinition.capability` 驱动裁剪；`assistant_tool_definitions(capabilities)`
  只返回已声明能力的工具；`build_registry(..., capabilities=...)` 的最终表与
  `session/start.payload.tools` 同源；白名单写了 `present` 但入口是 `run` 时不报配置错误、
  只在最终表里被裁掉；调用被裁掉的工具得到 `UNKNOWN_TOOL`
- [x] 2.2 在 `build_registry` / `_catalog` / `_presets` 与子会话装配处实现裁剪：
  preset registry 一律空能力；**没有 preset 的子代理**走
  `parent.components.tool.filtered(frozenset())`，不能只裁主会话。跑绿 2.1
- [x] 2.3 更新按新契约变红的现有断言（`test_session_assembly` / `test_cli_run` /
  `test_cli_config` 的 run 工具面），并保留 `build_registry(None)` 不裁剪的旧口径

## 3. schema 延迟加载（deferred，本 change 不做）

- [x] 3.1 人裁不做：DSH 无一手证据；provider 无原生 deferred tools；自造目录协议另立 change。
  本 change MUST 保持全量 schema 发送。

## 4. 规格与文档

- [x] 4.1 `tool-pipeline` 与 `assistant-tools` 的 spec delta 通过 `openspec validate`
- [x] 4.2 `docs/reference/subagent-delegation.md` 的子会话工具面路径补「按空能力再裁一次」

## 5. 收尾四项

- [x] 5.1 真实端点验收（qwen/qwen4-35b-a3b）：一场 `run` 会话，工具面不含 `present` / `ask_user`，
  模型仍完成一次读文件 + 写文件任务。产物：`docs/verification/host-tool-gating-real-endpoint.md`
- [x] 5.2 UAT 验收（独立代理跑并判决，6/6 PASS；含 S6 审批默认拒绝的安全场次）。
  产物：`docs/verification/host-tool-gating-uat.md`
- [x] 5.3 变异测试一轮（8/8 被杀）。产物：`docs/verification/host-tool-gating-mutation.md`
- [x] 5.4 Learning Gate：`NO-PROMOTION`——本轮可复用判断已落成测试
  （白名单按全量目录校验、子会话不继承壳能力、审计面与模型面同源），没有需要新执行器的教训。
