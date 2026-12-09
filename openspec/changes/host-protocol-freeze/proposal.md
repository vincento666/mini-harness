# host-protocol-freeze：proposal

## Why

- **壳 v1 的前置里只剩协议冻结**（`docs/roadmap.md:283,292`，PRD R1）：`session-stream` ✅、`durable-stream-chunks` ✅、A④ `host-history-access` ✅、A⑤ `host-capabilities` ✅ 之后，宿主协议的形状已经定稿；再不开冻结，壳 S0 与后续内核改动会在同一时间窗里互相漂移。
- **当前只有「约定」，没有「契约」**：`/health.protocol=1`、`features=["delta","chunks"]`、端点与错误码散落在 `host-api` / `session-stream` / `event-log` 三份规格和实现里；没有任何一处说「v1 允许什么变化、什么算破坏」。PRD R1 的缓解（壳 reducer 单点 + fail-loud）只能减少损失，不能替代版本规则。
- **ADR-0058 留了一项待裁**：live-only `model/delta` / `reasoning/delta` 是否删除「留给 `host-protocol-freeze`」。冻结必须给答案，否则 v1 的 ephemeral 帧集合仍是开放问题。

## What Changes

1. **新增 `host-protocol` 规格**：冻结宿主协议 v1 的**可观察面**——端点与方法、SSE 帧类别、状态码/错误码、`protocol` / `features` / `capabilities` 语义。端点/帧/错误码的细节仍以 `host-api` / `host-stream-sync` / `host-event-observer` / `session-stream` / `event-stream` / `event-log` / `session-resume` / `assistant-tools` / `skills` 为准；本规格只做冻结与索引。
2. **写明版本策略（proposal / design / ADR / 规格 / 验证契约五处同口径；ADR 为压缩改写，语义逐条一致）**：`protocol: 1` 是 v1 的唯一标识。**加法兼容（保持 `1`）**：新增端点、新增 ephemeral 帧、向 `features` 追加字符串、向 `capabilities` 追加键、新增带通用兜底的错误码。**破坏性（`protocol` 加一并新立 ADR）**：删除或改名端点/帧/字段；改变既有状态码映射；改变 `stream/end` 的 reason 与 code 语义；改变 `protocol` / `features` / `capabilities` 的既有语义（不是追加）；新增 durable 事件类型。**一个变化同时新增端点与新 durable 事件类型时，只要含新 durable 类型就按破坏性处理。**
3. **裁决 ADR-0058 遗留**：`model/delta` / `reasoning/delta` **保留**为 v1 的 live-only ephemeral 帧（壳 reducer 依赖它们；删除是另一次破坏性变化）。
4. **新增 ADR**（`0060-freeze-host-protocol-v1`）：记录冻结决策、版本规则与代价（v1 生命周期内不能悄悄改协议）。
5. **新增 seam ⑥ 契约判据**：`tests/test_cli_host_protocol_surface.py` 用黑盒子进程、**独立硬编码**的端点清单（不从实现或规格派生）钉住：端点/方法存在性、route-missing 的 404 形状、鉴权 401、OPTIONS/HEAD 例外、`/health` 的 v1 形状与 `capabilities` 五键。SSE 帧词表与错误码映射的**逐条**判据不在本 change 新增，由既有 `event-*` / `host-api` 判据回归（见「不验什么」）。
6. **不改运行时代码**：不新增/删除端点、帧、错误码；若判据暴露实现与既有规格不一致，按既有规格修实现并记账（本 change 预期没有任何此类修正）。

## DSH 对齐（propose 阶段结论；一手已核实）

一手：`deepseek-ai/deepseek-harness` master `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`，`packages/sdk/protocol/README.md`（本轮直接读取）：

- 独立库 `@deepseek-ai/dsh-sdk-protocol`：换行分隔 JSON-RPC 2.0；**8 个 client→server 方法**（`initialize` / `session/prompt` / `session/query` / `session/resume` / `session/wait` / `session/working-directory/get` / `session/working-directory/set` / `shutdown`）、**2 个 server→client 请求**（`approval/request` / `user-question/ask`）、**6 个 server→client 通知**（`user-question.cancelled` / `session.event` / `session.status` / `session.query.completed` / `subagent.started` / `subagent.finished`）。
- 「Known Limitations」明写：**No protocol-version negotiation**；握手只带 `serverInfo.version`（`0.0.1`，客户端不校验）；预发布、**无兼容承诺**。
- 形状 **simplified**：DSH 把协议做成独立库 + typed method map + 两个 SDK；mini 是 HTTP+SSE + 手写判据，唯一消费者是浏览器壳。机制 **simplified**：没有握手期与 per-client 能力协商。语义 **simplified**：mini 的版本纪律是**自定增强**（DSH 明确没有兼容承诺），不是「对齐 DSH」。多语言 SDK / 多消费者 **deferred**（触发条件：出现第二个消费者）。
- 结论：借到的是「显式版本 + 方法/通知词表 + 错误语义」这条主干；mini 的冻结与版本纪律比 DSH 更严，代价是内核演进变慢。

## 人裁项

**裁决（2026-12-09，用户四项全按建议通过）**：1 收窄判据到端点/方法/鉴权/OPTIONS/HEAD/health；2 canonical 版本规则 + durable 升版 + 保留 delta + 同时命中取破坏性；3 按现状冻结 OPTIONS 204 / HEAD 200 / 静态不回退 / SESSION_BUSY 双映射；4 批准进入 apply。下列原条目留档。

1. **冻结的产物形态**：建议「规格 + ADR + 黑盒契约判据」，不加运行时代码、不新增 `/protocol` 端点。备选：只写文档不立判据（无法防漂移，不推荐）。
2. **破坏性变化的判定**：同意 §2 的 canonical 文本（含「新增 durable 事件类型 = 破坏性」与「同时命中时取破坏性」）。这是壳与内核的硬边界。
3. **ephemeral delta 去留**：建议保留 `model/delta` / `reasoning/delta` 为 v1 live-only 帧，删除另立破坏性 change（ADR-0058 遗留）。
4. **冻结范围是否包含 `serve --stream`**：建议**不包含**——那是 CLI 的调试面，不是宿主协议；`session-stream` 已保证帧序列等价。
5. **旧壳行为**：`protocol != 1` 时壳 fail-loud 拒绝渲染（PRD R1 既有约定）。本 change **不把客户端行为写进 `host-protocol` 规格**（无法在本仓库验证），只在规格里写明「宿主不协商、只报告 `protocol`」，fail-loud 归壳规格/PRD。
6. **`OPTIONS` 与 `HEAD` 例外**（复核 B3）：`OPTIONS` 对所有路径返回 204（CORS 预检，不进路由）；所有 GET 路由同时接受 HEAD（aiohttp `add_get` 默认）。冻结面把这两条写成显式例外，错方法探测只用 PUT/PATCH。
7. **静态关闭时的 404 口径**（复核 B2）：判据改为「带 Bearer 时是 404 且不回退 `index.html`」；「空正文 404」只在启用 `--static-dir` 且命中静态路由、文件缺失时判（既有 `host-api` 场景）。
8. **`SESSION_BUSY` 双状态**（复核 M2）：实现里 `SESSION_BUSY` 同时对应 409（DELETE 轮进行中）与 429（`/messages` 队列满），既有 `host-api` 的「固定对应」与实现相抵。建议冻结面**如实写双映射、按端点区分**，不借本 change 改运行时；既有矛盾记为 ADR-0060 的已知例外。
9. **帧与错误码是否要新增独立判据**（复核 M3）：建议本 change **不新增**逐条判据，目标句收窄为「端点/方法存在性 + route-missing 404 + health 形状 + capabilities」；帧词表与错误码映射由既有规格与既有测试回归。若人裁要求逐条判据，另立 change。
10. **判据的独立性**（复核 M5）：测试里的端点清单必须**独立硬编码**（路径/方法字面量），不从实现路由或 spec 派生；这样「实现删端点」会红，「规格漏项」由 UAT 场 5 的三方对读兜底。

## 非目标

- 不做 JSON-RPC / SDK 多语言绑定 / 协议 codegen（DSH 有，mini 不做）。
- 不做版本协商与降级（v1 只认 `1`；宿主不协商）。
- 不改任何端点、帧、状态码的实际行为。
- 不冻结 `serve --stream` 与 CLI 文本输出。
- 不冻结客户端（壳）的渲染与重连行为。
- 不做多用户、认证方式或 TLS 形态的变更（ADR-0059 已裁）。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起真实 host 判端点/方法/route-missing/401/OPTIONS/HEAD/health 形状）。
- 规格：新增 `host-protocol`；`host-api` MODIFIED（health 的 `protocol` 语义补「v1 冻结标识与版本策略」）。
- 新增 ADR `0060-freeze-host-protocol-v1`；无新增运行时依赖；不改 A–F 不变量。
- 独立复核产物：`docs/verification/host-protocol-freeze-{dsh-review,proposal-review}.md`（第一轮已出 GAPS，本稿为修正后版本）。
