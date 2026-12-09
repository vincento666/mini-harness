# host-protocol-freeze — 契约与 DSH 对齐复核（第二轮）

- **复核对象**：OpenSpec change `host-protocol-freeze`（工作树未提交：`openspec/changes/host-protocol-freeze/`、`docs/adr/0060-freeze-host-protocol-v1.md`、`docs/verification/host-protocol-freeze-uat.md`），分支 `change/host-protocol-freeze`，HEAD `1b7b21c`。
- **复核日期**：2026-12-09。
- **复核角色**：与提案撰写者不共享上下文的独立子代理；apply 前第一道（`docs/process/devops-loop.md` §0.4 六项检查 + `docs/reference/dsh-alignment-checklist.md` 十项）。本轮是**第二轮**，复核对象是提案方按第一轮 GAPS 修订后的文本。
- **基线**：`openspec/specs/host-api/spec.md`、`host-protocol` delta、`session-resume`、`skills`、`assistant-tools`、`event-log`、`event-stream`、`session-stream`；实现 `src/mini_harness/cli/host.py`（aiohttp 3.14.5）；第一轮报告 `docs/verification/host-protocol-freeze-dsh-review.md`（GAPS：2 Blocker / 8 Major / 9 Minor）；PRD R1（`docs/prd-web-shell.md`）、`docs/roadmap.md:283,292`。
- **复核方式**：只读规格、ADR、contract、UAT 与实现；第一轮 §3.4 的 loopback 实测（同一实现、本 change 零运行时改动）继续作为状态码/正文形状证据。本报告是唯一写入。
- **结论**：**GAPS —— 0 Blocker / 3 Major / 10 Minor**。第一轮的 B1/B2 已闭合；M2、M3 仍为 PARTIAL（Major）；修订新引入一处规范事实错（N1）。契约与规格再修一轮即可进 apply，不需要新 ADR。

---

## 1. 第一轮问题闭合表

| 编号 | 第一轮问题 | 第二轮判定 | 理由 / 证据 |
|---|---|---|---|
| B1 | design §2.1 成功码写错（DELETE 204、commands 202），且成功码无判据 | **CLOSED** | `design.md:20` 已改 DELETE **200**（实现 `host.py:695-703`；`host-api/spec.md:204`）；`design.md:22` 已改 commands **200（普通命令）/ 202（技能展开）**（实现 `host.py:619-650`；`host-api/spec.md:536`、`skills/spec.md:74`）。成功码的回归依赖既有全量测试，见 N5。 |
| B2 | 静态关闭时 `/assets/nope.js`「空正文 404」与实测不符 | **CLOSED** | `verification-contract.md:24`、`uat.md:52-53` 改为「带 Bearer 的 404 且正文为 `text/plain`、不回退 index」；空正文 404 只在启用 `--static-dir` 且命中静态路由时判（`design.md:33`、`host-api/spec.md:323-326`；实现 `host.py:421-430,443-452` 与 `_static_response` 482-500）。 |
| M1 | 成功码表/错误码表没有行为与判据；目标句过度承诺 | **CLOSED（附 N5）** | 目标句已收窄（`verification-contract.md:7`）；帧与错误码的逐条新判据明确移出（`:57`）；成功码由既有全量测试回归（DELETE 200、commands 200/202 等均有既有断言）。残留只是 contract 行为 8 的回归文件清单不完整（N5），不影响全量门禁。 |
| M2 | 「未列路径 404 / 错方法 405」与 `OPTIONS` 通用 204 冲突 | **PARTIAL（Major）** | 404/405 已 carve out（`design.md:36`、`specs/host-protocol/spec.md:10`、`verification-contract.md:11`）。但同一条 bullet 的「鉴权 SHALL 先于路由：无 Bearer 的非 `/health`、非静态请求是 401」与「OPTIONS 对所有路径 204」直接冲突；`verification-contract.md:12`（行为 2）与 `:13`（行为 3）同样冲突。`host-api/spec.md:239` 只豁免「合法 CORS 预检（带 `Access-Control-Request-Method`）」，与实现（所有 OPTIONS → 204，`host.py:443-444`，在鉴权 447-452 之前）不符；ADR-0060 的 Known exceptions 未记这条。 |
| M3 | 坏法 7 杀不死：`/sessions/{id}/log` 只断言 404 | **PARTIAL（Major）** | 判据仍用**不存在的 32hex id**（`verification-contract.md:24`：「`GET /sessions/{32hex}/log` 带 Bearer 断言 404」），而坏法 10（`:50`）声称「用**带日志的会话**与 `text/plain` 形状杀」。新增一个对缺失文件回 404 `text/plain` 的 `/log` handler 仍可存活；UAT 场 6 也用 `000…0`（`uat.md:52`）。 |
| M4 | 判据 1 未区分路由缺失 404 与处理器 404；探针参数未定义 | **CLOSED** | `design.md:64,69` 与 `verification-contract.md:24` 要求按路由断言 JSON 信封的 `error.code`；`POST /sessions` 明确用非法 body `{"workspace":123}` 断言 400 且计数不变（`:27`），不建会话（实现 `host.py:977-993`）。 |
| M5 | 规格清单漏项方向不可杀；判据 1 可能是同义反复 | **CLOSED** | 测试清单独立硬编码（`design.md:6,62`、`spec:57`、`contract:24`）；规格漏项由 UAT 场 7 的三方对读兜底（`uat.md:55-58`；`tasks.md:11`）。 |
| M6 | 版本规则三处说法不一致 | **CLOSED** | `proposal.md:12`、`design.md:75-82`、`ADR:3`、`spec:38`、`contract:33-37` 的加法/破坏性集合与「同时命中取破坏性」已一致。仅措辞「逐字」与实际「逐句无冲突」有出入（N8）。 |
| M7 | DSH 对齐引用过期；「形状 aligned」不成立 | **CLOSED** | `proposal.md:20-25` 已改一手 `packages/sdk/protocol/README.md` @ `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`，列出 8 个 client→server 方法、2 个 server→client 请求、6 个通知，并明确形状/机制/语义均 **simplified**、版本纪律是**自定增强**。ADR 的 DSH 句仍无 URL+commit（N11，Minor）。 |
| M8 | `SESSION_BUSY` 的 409/429 双状态未表达 | **CLOSED** | `design.md:52`、`spec:12`、`ADR:9` 均已如实写「DELETE 轮进行中 409 / `/messages` 队列满 429」，并记为 Known exception（`host-api/spec.md:311` 的单值表述与之相抵）。 |
| m1 | tasks 1.3 与 1.5 重复；判据 5 无任务行；1.3 的「先红」无合法来源 | **CLOSED** | `tasks.md:7-11` 已重排为 1.3 端点/方法/404/405、1.4 鉴权/OPTIONS/HEAD/非法 POST、1.5 health 形状、1.6 到绿、1.7 三方对读；「先红」改为临时删路由/改方法取得红证（`tasks.md:7`、`design.md:73`）。 |
| m2 | design §2.1 未列两条 artifact 固定 404 路由 | **CLOSED** | `design.md:31`、`spec:9` 已列 `/sessions/{id}/artifacts` 与带尾斜杠变体，404 `ARTIFACT_NOT_FOUND`（实现 `host.py:389-390,511-512`）。 |
| m3 | HEAD 在所有 GET 路由可用，冻结表方法列不完整 | **CLOSED** | `design.md:16-32` 各 GET 行统一 `GET/HEAD`，`design.md:36`、`spec:9` 明写「所有 GET 路由同时接受 HEAD」（aiohttp `add_get` 默认 `allow_head=True`）。 |
| m4 | design §1 的引用规格缺 session-resume / assistant-tools / skills | **CLOSED** | `design.md:5` 已列 `host-api`、`host-stream-sync`、`host-event-observer`、`session-stream`、`event-stream`、`event-log`、`session-resume`、`assistant-tools`、`skills`。 |
| m5 | `sessions` 键未写进兼容开关 | **CLOSED** | `design.md:58`、`spec:13` 写明 `sessions` 保留、为整数；`host-api` delta:7 同口径。 |
| m6 | 判据 4 的「空正文」把 `/protocol`、`/log` 卷入 | **CLOSED** | `contract:24`、`uat:52-53` 已改为 route-missing `text/plain`，与「静态启用时空正文」分开；但规范里新出现一处 artifact 404 的空正文误述（N1，Major）。 |
| m7 | 判据 6 回归文件未覆盖帧词表 | **CLOSED** | `contract:31` 已含 `tests/test_event_*.py`、`tests/test_session_stream*.py`；残留是 `test_cli_commands.py` 不在清单（N5，Minor）。 |
| m8 | `stream/end` 的 `reason=error` 时 `code` 必填未写入冻结表 | **CLOSED** | `design.md:46`、`spec:11` 已写「`reason=error` 时 `code` 必填」，与 `host-api/spec.md:575` 一致；`help` 500 等已记入 ADR Known exceptions。 |
| m9 | UAT 场 1/4 继承契约缺陷 | **PARTIAL（残留并入 M3 / N4）** | UAT 已重写为所有请求带 Bearer、错方法只用 PUT/PATCH、OPTIONS/HEAD 单列（`uat.md:7,24-48`）；但场 6 的 `/log` 仍用不存在的 `000…0`（M3），且 proposal/design/UAT 头部仍写「场 5」三方对读（N4）。 |

---

## 2. 六项检查（`docs/process/devops-loop.md` §0.4）

| # | 检查项 | 结论 | 理由 |
|---|---|---|---|
| ① | 可追溯：每条目标→可观察行为→判据 | **PASS（Minor N5）** | 目标句已收窄为端点/方法 + route-missing/鉴权边界 + health/capabilities（`contract:7`），行为 1–8 各有 seam ⑥ 或回归映射（`:11-18,24-31`）。成功码与错误码不再宣称由本 change 新判据覆盖；残留是行为 8 的回归文件清单不完整（N5）。 |
| ② | 可证伪：每条判据都有能失败的方式 | **GAPS（Major M3）** | 行为 1–6 都能失败；但坏法 10（按路径读日志）在判据用不存在 id 时无法杀死（M3）。 |
| ③ | 坏法覆盖：≥3 个「做完但不对」 | **GAPS（Major M3）** | 10 条坏法中 9 条有明确射杀关系；#10 因判据用不存在会话而存活（M3）。#3 的 commands 成功码由既有全量测试（`test_cli_commands.py:62,70,78,87`）杀死，但不在 contract 行为 8 列出的回归子集（N5）。 |
| ④ | 范围：`不验什么` 明确，不混实现细节 | **PASS** | `contract:52-59` 排除 `serve --stream`、版本协商、壳 fail-loud、帧/错误码逐条新判据、认证/TLS/多用户、静态启用成功路径，与 proposal 非目标（`proposal.md:40-47`）一致。 |
| ⑤ | 可读：非实现者能读懂目标那一句 | **PASS** | 目标一句话可懂，行为编号与判据表一一对应。 |
| ⑥ | 对齐：与 DSH 同名机制指到一手赋值点 | **PASS（Minor N11）** | `proposal.md:20-25` 已用一手 README + commit，并逐项写 simplified/自定增强；ADR 的 DSH 句仍缺 URL+commit（N11）。 |

**目标句校准**：`verification-contract.md:7` 的目标句只承诺「端点/方法与兼容开关、route-missing 与鉴权边界、版本规则」；行为 1–8（`:11-18`）与之一一对应；帧词表与错误码的逐条新判据明确写在「不验什么」（`:57`），由既有 `event-*` / `host-api` 回归承担。目标句与判据匹配，第一轮「任何漂移都会被门禁看见」的过度承诺已消除。

---

## 3. 十项 DSH 对齐（checklist 十项；结论只用 aligned / simplified / deferred）

**一手基线（沿用第一轮，本轮未新增一手证据）**：`deepseek-ai/deepseek-harness` master `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`，`packages/sdk/protocol/README.md`、`packages/sdk/server/src/server.ts:629-684`、`packages/sdk/protocol/src/types.ts`。第一轮已直接读取并记录：8 个 client→server 方法、2 个 server→client 请求、6 个通知；README「Known Limitations」明写 `No protocol-version negotiation`、`serverInfo.version`（0.0.1）客户端不校验、无兼容承诺。

| # | 项 | DSH 一手（da0d984） | 本 change（修订后） | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 独立库 `@deepseek-ai/dsh-sdk-protocol`；换行分隔 JSON-RPC 2.0；typed method map；请求/响应/通知三类帧。 | HTTP + SSE；`/health.protocol=1` + `features` + `capabilities`；无 JSON-RPC、无 typed method map、无 codegen。proposal 已明确 **simplified**。 | **simplified** |
| 2 | 机制 | server 插件 `dsh-sdk-jsonrpc-server`；`initialize` 一次性设定 cwd/provider/model/能力；通知由 session 事件驱动。 | 每个会话 `POST /sessions` 建；无握手期、无 per-client 能力协商；SSE 由轮询日志驱动。 | **simplified** |
| 3 | 语义 | 未知方法 `-32601`、处理器失败 `-32603`；错误响应 reject pending；坏行忽略；**无版本协商、无兼容承诺**。 | 固定 HTTP 状态 ↔ `error.code`；`protocol != 1` 时壳 fail-loud；加法保持 `1`。proposal 已明确 mini 的版本纪律是**自定增强**，不是「对齐 DSH」。 | **simplified** |
| 4 | 不变量 | 日志 append-only；通知由 `SessionEvent` 派生；协议是纯库。 | A–F 不变；本 change 零运行时改动；「新增 durable 事件类型」显式升版，未放宽 A。 | **aligned** |
| 5 | 面 | 模型面、人机面、日志面、宿主面四者同源。 | 回合循环、壳、JSONL、SSE durable/ephemeral 同源；审批/问答在 DSH 是 server→client 请求，在 mini 是入站 HTTP（机制差，非事实差）。 | **aligned** |
| 6 | 失败与降级 | 未知方法/处理器失败有错误词；传输丢失 fail-closed；坏行忽略。 | 404/405/401/409/413/415/429/500 与 `error.code`；`stream/end` 四种 reason；未知帧忽略；非静态/非工件 405 是 `text/plain` 已记 Known exception。 | **simplified** |
| 7 | 组合与扩展 | 协议库 + server 插件 + TS/Python 两个 SDK；按 `HarnessSdk*RequestMap` 组合。 | 单个 aiohttp app，内置路由，无插件/多客户端注册面，唯一消费者是浏览器壳。 | **deferred**（触发：第二个消费者/多语言 SDK/多实例） |
| 8 | 资源与约束 | 协议本身不设预算；由上层 host 约束。 | 1 MiB、全局 8/单会话 4 条 SSE、变更类 120 次/分、鉴权失败 10 次/分、`max_sessions=4`、`queue_depth=1`、审批 300 s；本 change 只通过 `capabilities` 暴露五键，不改上限。 | **aligned** |
| 9 | 信任与授权 | `InitializeParams.approvalRequests` 显式开启 server→client 审批；`allowed-once` 才授权一次；`user-question/ask` 独立通道。 | Bearer（含轮换）+ Host/Origin/`Sec-Fetch-Site` 栅栏 + `--allow-*` 启动开关 + 远程 OS 写拒绝；审批/问答走入站 HTTP 回程。**多用户边界 deferred**（ADR-0059 已裁为不排期、非目标）。 | **simplified** |
| 10 | 回放与确定性 | `session.event` 通知来自持久日志；`session/resume` 恢复持久会话、不送新输入；历史事件留在存储日志。 | durable SSE 逐行镜像 JSONL；`history/events` 只读回放；snapshot 是消息基线；`model/delta`/`reasoning/delta` live-only、不落日志、不参与游标。 | **aligned** |

**对齐侧小结**：修订后的 proposal 已把 DSH 引用改回一手，并把形状/机制/语义统一标为 simplified，不再把二手索引当冻结依据。十项结论没有新的 deferred 项；`serve --stream`、版本协商、多用户仍是本 change 的非目标。

### 人裁项 1–10 与 design/规格/contract/UAT 的自洽性

| 人裁项 | 落点 | 判定 |
|---|---|---|
| 1 产物形态（规格 + ADR + 黑盒判据，不加运行时） | `tasks.md:5-11`、`ADR:3`、`spec:5-67`、`contract:20-31` | 自洽 |
| 2 版本规则 canonical（含「新增 durable = 破坏性」「同时命中取破坏性」） | `proposal.md:12`、`design.md:75-82`、`ADR:3`、`spec:38`、`contract:33-37` | 自洽；「同时命中取破坏性」五处一致（proposal / design / ADR / spec / contract） |
| 3 ephemeral delta 保留 | `proposal.md:13`、`design.md:45`、`spec:11`、`ADR:3` | 自洽 |
| 4 `serve --stream` 不冻结 | `proposal.md:32`、`design.md:48`、`spec:11`、`contract:54` | 自洽 |
| 5 壳 fail-loud 不写入服务端规格 | `proposal.md:33`、`spec:14`、`design.md:56`、`contract:56` | 自洽（只报告、不协商；客户端义务明确外置） |
| 6 OPTIONS/HEAD 例外 | `proposal.md:34`、`design.md:34-36`、`spec:10`、`contract:13`、`uat.md:37-38` | 主体自洽；鉴权句仍与 OPTIONS 204 冲突（M2），来源栅栏/限流边界未写（N7） |
| 7 静态关闭 404 口径 | `proposal.md:35`、`design.md:33,36`、`contract:24,59`、`uat.md:52-53` | 自洽（空正文只在静态启用时判） |
| 8 `SESSION_BUSY` 双映射 | `proposal.md:36`、`design.md:52`、`spec:12`、`ADR:9` | 自洽（如实写 409/429，不借本 change 改运行时） |
| 9 帧/错误码不新增逐条判据 | `proposal.md:37`、`contract:57`、`contract:7`（目标句） | 自洽（目标句已收窄） |
| 10 判据独立硬编码 | `proposal.md:38`、`design.md:6,62`、`spec:57`、`contract:24`、`uat.md:55-58` | 自洽；场号引用（N4）与静态对读粒度（N13）需修 |

---

## 4. 新增 / 仍开放问题清单

### Major

**N1 — 冻结规格把 artifact 404 误写成「空正文例外」。**
- 位置：`openspec/changes/host-protocol-freeze/specs/host-protocol/spec.md:10`：「静态与工件的 404/405 空正文例外按 `host-api`」。
- 事实：`host-api/spec.md:311` 的例外是「**静态资源与工件路由的 405**（正文为空）以及**静态资源的 404**（正文为空）」；工件 404 是 JSON 信封 `ARTIFACT_NOT_FOUND`（`host.py:511-512` 的 `_artifact_missing`；`_get_artifact` 缺失文件同样 `_error(404, "ARTIFACT_NOT_FOUND", ...)`）。同一份冻结规格 `:9` 也把 `/artifacts`、`/artifacts/` 写成「已注册的固定 404 `ARTIFACT_NOT_FOUND`」，与 `:10` 自相矛盾。
- 影响：壳若按「工件 404 空正文」实现，会把合法的 JSON 错误信封当空响应；冻结面在错误形状上不唯一。
- 修法：把 `:10` 改为「静态资源 404 与静态/工件 405 的空正文例外按 `host-api`」；工件 404 明确是 JSON 信封。

**M2（残留，Major）— `OPTIONS` 204 与「无 Bearer → 401」的 MUST 相互矛盾，且未记 Known exception。**
- 位置：`spec:10`；`design.md:36`；`verification-contract.md:12-13`。
- 事实：`OPTIONS /protocol` 不带 Bearer 是**非 `/health`、非静态**请求；按「鉴权 SHALL 先于路由：无 Bearer 的非 `/health`、非静态请求是 401」应为 401，但同一 bullet 与行为 3 要求 204。实现是 204（`host.py:443-444`，在鉴权 447-452 之前）。`host-api/spec.md:239` 只豁免「合法 CORS 预检（带 `Access-Control-Request-Method`）」，与实现不符；ADR-0060 的 Known exceptions（`:9`）没有记这条。
- 影响：冻结规格自带一条无法同时满足的 MUST；壳或测试作者若按鉴权条款写，会把 204 误判为缺陷。
- 修法：在 spec/design/contract 的鉴权句加「除 `OPTIONS` 外」；并把「`host-api` 的预检豁免只覆盖带 ACRM 的 OPTIONS，而实现对所有 OPTIONS 回 204」记进 ADR Known exceptions（或在本 change 一并修正 `host-api` 的鉴权句，需人裁）。`spec` 的 Scenario「鉴权先于路由」也应把「任意未列路径」限定为 GET。

**M3（残留，Major）— 坏法 10 与判据不匹配：`/log` 探针没有使用「带日志的会话」。**
- 位置：`verification-contract.md:24`（判据）与 `:50`（坏法 10）；`uat.md:52-53`（场 6）。
- 事实：判据用「32 位**不存在** id」请求 `/sessions/{32hex}/log`；坏法 10 却声称「用**带日志的会话**与 `text/plain` 形状杀」。新增一个按路径读文件、对缺失文件回 404 `text/plain` 的 `/log` handler 仍能存活；这正是不提供原始日志下载不变量（`host-api/spec.md:602-614`）要防的。
- 修法：在测试里先建一个会话并产生日志，再用该会话 id 请求 `/sessions/{id}/log`，断言 404、`text/plain`、正文不含该日志首行/`"error"`；或在判据里明确「不存在 id 只证明 route-missing，另加有日志会话的探针」。UAT 场 6 同步。

### Minor

- **N4（UAT 场号引用过期）**：`proposal.md:38`、`design.md:6`、`uat.md:5` 仍写「UAT 场 5 的三方对读」；实际三方对读是**场 7**（`uat.md:55-58`），场 5 是 health 形状（`:45-48`）。`uat.md:5` 的「除场 5 是文档/清单对读外」同样应为「场 7、8」。
- **N5（回归清单不完整）**：`verification-contract.md:31` 与 `uat.md:67` 的回归文件是 `test_cli_host*.py`、`test_event_*.py`、`test_session_stream*.py`、`test_host_*.py`，不含 `tests/test_cli_commands.py`；commands 的 200/202 恰好只在后者断言（`test_cli_commands.py:62,70,78,87`）。全量 pytest 门禁会覆盖，但契约声称的回归子集不会。建议补 `tests/test_cli_commands.py` 或直接写「跑全量 pytest」。
- **N6（「未列路径 → 404」过宽）**：`spec:10`、`design.md:36`、`contract:11` 的「未列路径带合法 Bearer 是 route-missing 404」对**非 32hex 的 session 段**不成立：`/sessions/notahex/x` 会先被 `_SESSION_PATH` + 32hex 校验判成 400 `INVALID_ARGUMENT`（`host.py:454-456`）。建议加限定「session 段为 32 位小写十六进制的路径」。
- **N7（OPTIONS 204 与鉴权 401 的边界未限定）**：`spec:10`「OPTIONS 对所有路径 204」省略了来源栅栏：坏 `Host` → 400、坏 `Origin`/`Sec-Fetch-Site: cross-site` → 403（`host.py:431-444`）；「无 Bearer → 401」在 10 次/分鉴权失败后是 429 `RATE_LIMITED`（`host.py:78,447-452`）。建议限定「来源栅栏通过后」「未超过鉴权失败限流」。
- **N8（版本规则对读的措辞与集合不一致）**：`proposal.md:12`/`design.md:75` 写「四处逐字一致」，`contract:30` 写「逐句无冲突」，ADR 用「三个开关」压缩了 `protocol/features/capabilities`；`contract:30` 又说「三处……含本 contract」（实为四处），而 `uat.md:62-63` 只对读 proposal/design/ADR，不含 spec/contract。建议统一为「四处逐句无冲突」并把 UAT 场 8 的对读集合同步到 spec + contract。
- **N9（HEAD 请求的 Bearer 未写明）**：`contract:13`「`HEAD /sessions` 是 200」与 `uat.md:37-38` 未写带 Bearer；按 UAT 通用约定（`uat.md:7`：除 `/health`、OPTIONS、静态豁免外都带 Bearer）才能成立。建议在行为 3/场 3 明写「HEAD `/sessions` 带 Bearer」。
- **N10（UAT 场 1 的冻结清单不完整）**：`uat.md:27` 的逐条清单没有 `GET …/artifacts` 与 `GET …/artifacts/` 两条固定 404 路由（`design.md:31`、`spec:9` 有）；场 7 三方对读会兜底，但场 1 自称「逐条请求冻结清单」并不字面成立。建议补两行，期望 `ARTIFACT_NOT_FOUND`。
- **N11（ADR 的 DSH 引用缺 URL+commit）**：`docs/adr/0060-freeze-host-protocol-v1.md:3` 提到「DSH 的一手协议库明确没有版本协商与兼容承诺」，但没有 URL+commit；`proposal.md:20` 有。按「引用纪律」建议在 ADR 补 `packages/sdk/protocol/README.md @ da0d984…` 或指回 proposal §DSH。
- **N12（commands 成功码的规范源仍不唯一）**：`host-api/spec.md:536` 仍无条件写 `POST /sessions/{id}/commands` 返回 **200**，`skills/spec.md:74` 写技能展开 **202**；`design.md:22` 已正确写 200/202，但本 change 没有改 `host-api` 的命令面条目，冻结规格也不冻结成功码。壳若只读 `host-api` 会把技能展开的 202 当违规。建议在 `host-api` 命令面加一句「技能展开 202」，或至少在冻结 spec 注明该差异，避免规范源二义。
- **N13（UAT 场 7 三方对读的静态口径未写）**：`uat.md:55-58` 要求「规格端点表 ↔ 测试清单 ↔ 路由注册」逐条一致，但冻结规格的静态条目是「启用 `--static-dir` 时的静态 `GET|HEAD`」这一类别（`spec:9`），`host-api/spec.md:337-340` 才是五条具体路径；测试不开静态、路由注册也不含这五条。按字面三方会因静态条目数量不同记 FAIL。建议场 7 明确「静态启用路径不在本 change 判据，对读只覆盖非静态冻结路由」，或把五条静态路径写进对读清单。

---

## 5. 最终判决

**GAPS —— 0 Blocker / 3 Major / 10 Minor。**

- **Major（3）**：M2（OPTIONS 204 与「无 Bearer → 401」的 MUST 冲突，且 `host-api` 预检豁免未记 Known exception）、M3（坏法 10 的 `/log` 探针仍用不存在 id，杀不死按路径读日志的变异）、N1（冻结规格把 artifact 404 误写成空正文例外）。
- **Minor（10）**：N4–N13。
- **已闭合**：B1、B2、M1、M4–M8、m1–m8；m9 的残留已并入 M3/N4，不另计。
- **不需要新 ADR**；修完上述三处 Major（都是文本/判据层，不动运行时）即可进 apply。若人裁认为「OPTIONS 在所有情况下 204」是既定实现、不想改 `host-api`，则把该差异写进 ADR-0060 的 Known exceptions 并同步 contract 行为 2 的措辞。

---

## 6. 结论复述（≤250 字）

第二轮复核：B1/B2 已闭合，design §2.1 成功码已与实现/既有规格一致（DELETE 200、commands 200/202、artifact 固定 404、OPTIONS 204、HEAD 全 GET、route-missing text/plain），版本规则四处一致，DSH 已改一手并统一 simplified。仍判 **GAPS（0 Blocker / 3 Major / 10 Minor）**：①OPTIONS 204 与「无 Bearer 非 health/静态即 401」的 MUST 冲突，`host-api` 预检豁免未记例外；②坏法 10 说用「带日志会话」杀 `/log`，判据却用不存在 id，变异可存活；③冻结规格误把 artifact 404 当空正文。另有 UAT 场号等 10 处 Minor。修完三处 Major 即可进 apply。
