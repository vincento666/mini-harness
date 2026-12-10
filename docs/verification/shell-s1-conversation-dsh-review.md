# shell-s1-conversation — 契约与对齐复核

**日期**：2026-12-10。复核者：独立上下文子代理（只读，未参与撰写）。输入：change 的 proposal / verification-contract / design / spec / tasks、`docs/process/devops-loop.md` §0.4、`docs/reference/dsh-alignment-checklist.md`、`src/mini_harness/` 的 events / turn_loop / session stream / host / cli host、`host-protocol` 与 `host-api` 主规格、`shell/` 现有代码，以及 DSH 本机安装包 `0.1.0-rc.5` 的 README 与源码。

## 裁决

**GAPS**（0 blocker / 2 major / 3 minor）。两项 major 均为「证据锚点不足」，不改变设计结论；已按下表处置后进入人审。

## 六项检查

| # | 项 | 结论 | 发现与处置 |
|---|---|---|---|
| ① | 可追溯 | PASS | 6 类可观察行为均映射到 seam ⑥ 判据与证据等级。 |
| ② | 可证伪 | PASS | 每条判据都有可失败的断言；坏法清单 13 条可被测试/E2E 证伪。 |
| ③ | 坏法覆盖 | PASS | 覆盖流式重复、轮折叠错误、审批超时误批准、404 弹横幅、工具失败态、子代理伪造等。 |
| ④ | 范围 | PASS | 「不验什么」明确排除 F8–F16、动效、diff 预览、Schema、队列编辑、多设备待决；无实现细节混入。 |
| ⑤ | 可读 | PASS | 目标与行为用非实现者语言描述。 |
| ⑥ | 对齐 | GAP → 已修 | DSH 对齐表只写 README/源码文件名，缺行级锚点。已在 design §7 补逐项锚点（README 行号 + ReasoningRow / MessageItem 行号），并标出 TTFT 状态行与轮折叠文案「无一手赋值点」。 |

## DSH 十项

| # | 结论 | 依据 / 无对照 |
|---|---|---|
| 1 形状 | aligned | 只消费冻结 durable 帧；`assistant/chunk` 字段与 `session/stream.py::StreamChunk.payload()` 一致。 |
| 2 机制 | aligned | 思考行 `ReasoningRow.tsx:28-57`、重试 `MessageItem.tsx:97-101`、审批接管 README `:17`。 |
| 3 语义 | simplified | DSH 重试倒计时锚客户端收包且有 delay/max；mini `model/retry` 只有 `attempt`/`status`（`turn_loop.py:624`），无倒计时。 |
| 4 不变量 | aligned | 无 DSH 对照；A–F 为 mini 自身不变量，设计逐条自证。 |
| 5 面 | simplified | DSH 工具五 tab；mini 四 tab，Schema 无协议来源。 |
| 6 失败 | aligned | 一次性 allow/refuse、失败同密度、超时 `UNAVAILABLE` fail-closed（`session/host.py` 审批门）。 |
| 7 组合 | simplified | DSH 按 client-ui 包 + slot 组合；mini 不插件化。 |
| 8 资源 | deferred | 无 DSH 流式虚拟化一手赋值点；沿用 S0 轮对齐分页。 |
| 9 信任 | simplified | 桌面壳令牌不进渲染层；浏览器壳 token 仍 localStorage（OQ8）。 |
| 10 回放 | aligned | durable chunk 可回放（ADR-0058）；DSH 包无对应赋值点，按 mini 协议自证。 |

## 事实核验

| # | 断言 | 结论 | 证据 |
|---|---|---|---|
| 1 | 只消费 durable chunk 不丢文本、不与 ephemeral 重复 | 成立 | `session/stream.py::publish()` 先追加 durable 再广播 ephemeral；durable 自带 `seq`，壳按 `seq` 去重。 |
| 2 | `model/retry` 无 delay/max | 成立 | `turn_loop.py:624` payload 仅 `step_id` / `attempt` / `status`。 |
| 3 | `tool/result` 无结构化子会话 id | 成立 | `turn_loop.py:477-484` 仅 `step_id` / `tool_call_id` / `outcome` / `content` + meta；`subagent.py` 的 `_to_tool_result` 未加 id。 |
| 4 | `/sessions` 无 pendingInteraction/awaiting_input | 成立 | `session/host.py::HostSession.view()` 只返回 title/status/workspace/created_at/last_seq/turns/parent_session_id/depth；status 仅 idle/running/ended。 |
| 5 | `approval/response` 超时 `UNAVAILABLE` fail-closed | 成立 | `session/host.py` 审批门超时返回 `UNAVAILABLE`，`turn_loop.py` 写 `approval/response`；不自动批准。 |
| 6 | `POST /commands` 202/200 分支、`GET /commands` 形状 | 成立 | `cli/host.py:605-653`：`{commands:[{name,description}]}`；技能 202、宿主命令 200。 |
| 7 | `tool/call` 与 `approval/request` payload 相同；`+n −n` 可从 arguments 推导 | 成立 | `turn_loop.py:337-348` 共用 `_approval_request_payload`；`edit` args 含 `old_string`/`new_string`。 |
| 8 | S1 可零 `src/` 改动 | 基本成立 | 已读端点/事件/payload 均够用；风险是 `POST /commands` 的 200 分支无 durable 事件，需靠本地输出行收口（已在 design §2.4 写明）。 |

## GAPS 与处置

| # | Severity | 位置 | 发现 | 处置 |
|---|---|---|---|---|
| 1 | major | design §7 | DSH 对齐缺行级锚点 | 已补 README 行号与 `ReasoningRow.tsx` / `MessageItem.tsx` 行号；无源码锚点的两项标为声明级。 |
| 2 | major | design §2.7 | 子代理目录字段与标题规则未对照实现 | 已写 `HostSession.view()` 字段依据（title/status/parent_session_id/depth，status 三值），并明确无 pendingInteraction。 |
| 3 | minor | tasks 1.1 | durable/ephemeral 边界缺显式判据 | 已加「无 `id` 的 ephemeral delta 帧不移动游标、不进画布」。 |
| 4 | minor | contract 坏法 | 未显式列出「读宿主时钟而非 capabilities」 | 坏法 13 已覆盖。 |
| 5 | minor | design §2.4 | 命令 200 分支无 durable 收口 | 已写明 200 用本地输出行，202 走 durable；不新增事件。 |

## 需人裁

六项简化（durable-only 流式、重试无倒计时、四 tab、审批无 diff 预览、左栏待决仅当前会话、子代理卡无 id）已写入 proposal「待确认的简化」与契约「待裁决」，人审可推翻；推翻任一项先改契约再改规格。

## 备注

本轮后所有 known GAP 均已处置，无 blocker。按「同一契约最多复核两轮」的纪律，未再跑第二轮；人审时可要求补一轮。
