# host-protocol-freeze — 第一道：契约与对齐复核（第一轮）

- **复核对象**：OpenSpec change `host-protocol-freeze`，分支 `change/host-protocol-freeze`，HEAD `1b7b21c`。change 目录、ADR 与 UAT 骨架**尚未提交**（`git status` 显示 `?? openspec/changes/host-protocol-freeze/`、`?? docs/adr/0060-freeze-host-protocol-v1.md`、`?? docs/verification/host-protocol-freeze-uat.md`），本报告的行号按复核时工作树原文记录，提交后可能漂移。
- **复核日期**：2026-12-09。
- **复核角色**：与提案撰写者不共享上下文的独立子代理；apply 前第一道（`docs/process/devops-loop.md` §0.4 六项检查 + `docs/reference/dsh-alignment-checklist.md` 十项）。
- **基线**：`openspec/specs/host-api/spec.md`、`session-resume`、`skills`、`assistant-tools`、`event-log`、`event-stream`、`session-stream`；实现 `src/mini_harness/cli/host.py`、`src/mini_harness/session/host.py`；`docs/roadmap.md:283,292`；PRD R1（`docs/prd-web-shell.md:40,616,622`）。DSH 对齐按上游一手仓库复核（见 §2 与 §8）。
- **复核方式**：只读代码与规格；另在 loopback 起临时 host（临时目录、已清理）做只读探针，核实状态码/正文形状；未改动仓库任何文件。本报告是唯一写入。
- **结论**：**GAPS —— 2 Blocker / 8 Major / 9 Minor**。契约与冻结表有事实性错误，apply 前必须先改契约与 design，不进 apply。

---

## 1. 六项检查（devops-loop §0.4）

| # | 检查项 | 结论 | Gap 位置 | Severity |
|---|---|---|---|---|
| ① | 可追溯：每条目标→可观察行为→判据 | **GAPS**。目标 `verification-contract.md:7` 的「规格与实现的任何漂移都会被门禁看见」超出判据能覆盖的范围：design §2.1 的**成功码列**、§2.3 的**错误码表**没有任何行为/判据钉住（判据 1 只判存在性与方法，判据 2/3 只判 health）；判据 5（文档对读）没有对应的 `tasks.md` 任务行。 | `verification-contract.md:7,11-14,20-25`；`design.md:14-32,50`；`tasks.md:7-10` | Major（M1） |
| ② | 可证伪：每条判据都存在能失败的方式 | **GAPS**。坏法 7 与坏法 1/8 的一部分**杀不死**（§4 逐条表）：`/sessions/{id}/log` 只断言 404，无法区分「路由不存在」与「新入口读不到文件也回 404」；判据 1 未定义如何区分「路由缺失 404」与「处理器 404」，反向删除端点在只断状态码时不会红；判据 4 的「空正文」在静态关闭时本身不可达（B2）。 | `verification-contract.md:14,25,31-38`；`design.md:62-66` | Major（M3/M4/B2） |
| ③ | 坏法覆盖：≥3 个「做完但不对」 | **GAPS**。数量 8 ≥ 3，但至少 3 条与判据的射杀关系不成立（§4）；且缺两类自然坏法：**成功码被改**（200→204/202）与 **OPTIONS 通用 204**——这两类恰好是本轮实际发现的错误所在。 | `verification-contract.md:31-38`；`design.md:20,22`；实现 `src/mini_harness/cli/host.py:443-444` | Major（M1/M2/M3/M5） |
| ④ | 范围：`不验什么` 明确，不混实现细节 | **PASS**。`verification-contract.md:42-45` 明确排除 `serve --stream`、版本协商/降级、壳 fail-loud、认证/TLS/多用户；与 proposal 非目标（`proposal.md:36-42`）一致。契约页保留了测试实现细节（subprocess/断言形状），但 §0.3 允许「判据 + 证据等级」，不算越界。 | — | — |
| ⑤ | 可读：非实现者能读懂目标那一句 | **PASS**。`verification-contract.md:7` 一句话可懂；「可观察面」略有术语感，但不妨碍理解。 | — | — |
| ⑥ | 对齐：与 DSH 同名机制指到一手赋值点 | **GAPS**。proposal 以「GitHub 一手不可达」为由只引二手索引 `docs/dsh-reference/DSH逆向分析报告.md:691`，但复核时 GitHub **可达**，且该二手索引（基于 DSH 0.2.0-rc.2）已落后于 master：一手 README 的方法/通知清单与 proposal 写的不一致（§2）。「形状 aligned」的结论没有一手支撑。 | `proposal.md:20`；`design.md` 无 DSH 锚点 | Major（M7） |

---

## 2. 十项 DSH 对齐（checklist 十项；结论只用 aligned / simplified / deferred）

**一手基线**：`deepseek-ai/deepseek-harness` master **`da0d9842537f4ce472691d53ad9467eaa5a0b0a8`**（复核时仓库 `pushed_at` 2026-12-05）。复核时 GitHub API 返回 200，已直接读取：
`packages/sdk/protocol/README.md`（方法/通知表、Known Limitations）、`packages/sdk/server/src/server.ts:629-684`（`handleRequest` 的 switch）、`packages/sdk/protocol/src/types.ts`（`InitializeParams`）。proposal 引的二手索引 `DSH逆向分析报告.md:691` 基于安装版 **0.2.0-rc.2**，其「只有 initialize / session/prompt / shutdown 三个方法、四个通知」是**过期快照**；master 的一手表列 8 个 client→server 方法、2 个 server→client 请求、6 个通知。

> 父任务列的「多用户边界」并入第 9 项，「可观测」并入第 5/10 项，不另立编号。

| # | 项 | DSH 一手（master da0d984） | mini（本 change） | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 独立库 `@deepseek-ai/dsh-sdk-protocol`：换行分隔 JSON-RPC 2.0，`JsonRpcLineTransport`，请求/响应/通知三类帧；方法为 `initialize` / `session/prompt` / `session/query` / `session/resume` / `session/wait` / `session/working-directory/get` / `session/working-directory/set` / `shutdown`，另有 server→client 请求 `approval/request` / `user-question/ask`；通知共 6 个（`user-question.cancelled` / `session.event` / `session.status` / `session.query.completed` / `subagent.started` / `subagent.finished`）。 | HTTP + SSE；`/health.protocol=1` + `features` + `capabilities`；无 JSON-RPC、无 typed method map、无 codegen。 | **simplified**（角色对应：显式版本化的宿主↔客户端协议；线上形状不同）。代价：没有类型化客户端/SDK，词表漂移靠手写判据而非编译器；proposal 的「形状 aligned」不成立，应改成 simplified 并写明代价。 |
| 2 | 机制 | server 插件 `dsh-sdk-jsonrpc-server` 注册 `handleRequest`；`initialize` 一次性设定 cwd/provider/model/能力；通知由 session 事件驱动，`shutdown` 收尾。 | 每个会话由 `POST /sessions` 建；无握手期，provider/model 在请求体或启动期 flags；SSE 由轮询日志驱动（`EVENTS_POLL_SECONDS`）。 | **simplified**。代价：没有 per-client 初始化/能力协商，服务配置只能启动期定；好处是状态更少。 |
| 3 | 语义 | 未知方法 `-32601`、处理器失败 `-32603`；错误响应 reject pending；坏行忽略；**README「Known Limitations」明写：No protocol-version negotiation，`serverInfo.version`（0.0.1）客户端不校验、无兼容承诺**；`session/resume` 拒绝不可读/不兼容/被占用的会话。 | 固定 HTTP 状态 ↔ `error.code` 映射；`protocol` 不等于 1 时壳 fail-loud；未知 ephemeral 帧/未知 `features` 字符串忽略；加法兼容保持 `1`。 | **simplified**，并需明确：DSH **没有**兼容承诺，mini 的版本纪律是**自定增强**，不是「对齐 DSH」。代价是内核演进变慢；收益是壳稳定。 |
| 4 | 不变量 | 日志 append-only；通知由 `SessionEvent` 派生；协议是纯库，不改日志事实。 | A–F 不变；本 change 零运行时改动；`protocol` 规则把「新增 durable 类型」显式升版，未放宽 A（只追加）。 | **aligned**。 |
| 5 | 面 | 模型面（prompt）、人机面（SDK client）、日志面（SessionEvent）、宿主面（JSON-RPC 通知）四者同源。 | 模型面（回合循环）、人机面（壳）、日志面（JSONL）、宿主面（SSE durable/ephemeral 帧）同源；审批/问答在 DSH 是 server→client 请求，在 mini 是入站 HTTP——属机制差（第 2 项），不是事实差。 | **aligned**。 |
| 6 | 失败与降级 | 未知方法/处理器失败有错误词；传输丢失让 pending 请求 fail-closed；坏行忽略；未知 id 拒绝。 | 404/405/401/409/413/415/429/500 与 `error.code`；`stream/end` 四种 reason；未知帧忽略。 | **simplified**（无 pending 请求模型）。注意：mini 非静态/非工件路径的 405 是 aiohttp 的 `text/plain`，不是 JSON 信封；`POST /commands {"name":"help"}` 实测 500 `text/plain`（m8），与「错误是 JSON 信封」不完全一致——这是既有缺口，本 change 的判据也没覆盖。 |
| 7 | 组合与扩展 | 协议库 + server 插件 + 两个 SDK（TS client、Python SDK），方法按 `HarnessSdk*RequestMap` 组合。 | 单个 aiohttp app，内置路由，无插件/多客户端注册面，唯一消费者是浏览器壳。 | **deferred**。触发条件：出现第二个消费者/多语言 SDK/多实例需要时另立 change；v1 不做。 |
| 8 | 资源与约束 | 协议本身不设预算；由上层 host 约束临时文件/模型输出等（README 未把上限放进 wire 契约）。 | 1 MiB 体量、全局 8/单会话 4 条 SSE、变更类 120 次/分、鉴权失败 10 次/分、`max_sessions=4`、`queue_depth=1`、审批 300 s，均既有；本 change 只通过 `capabilities` 暴露其中五键，不改上限。 | **aligned**（复用既有边界；数值冻结在 `host-api`，不在本规格重复）。 |
| 9 | 信任与授权 | `InitializeParams.approvalRequests` 显式开启 server→client 审批；`ApprovalRequestResult` 只有 `allowed-once` 才授权一次；`user-question/ask` 独立通道。 | Bearer token（含轮换）+ Host/Origin/`Sec-Fetch-Site` 栅栏 + `--allow-*` 启动开关 + 远程 OS 写拒绝；审批/问答走入站 HTTP 回程（`host-api`「审批应答是 HTTP 回程」）。 | **simplified**（授权模型是「服务端启动策略 + 单 Bearer」，没有 per-client 审批能力协商）。**多用户边界 deferred**：ADR-0059 已裁为不排期、非目标；触发：多租户排期。 |
| 10 | 回放与确定性 | `session.event` 通知来自持久日志；`session/resume` 恢复持久会话、不送新输入；历史事件留在存储日志。 | durable SSE 逐行镜像 JSONL；`history/events` 只读回放；snapshot 是消息基线；`model/delta`/`reasoning/delta` live-only、不落日志、不参与游标。 | **aligned**。 |

**对齐侧小结**：mini 的冻结设计本身站得住（它建立在自己已有的 `host-api`/`event-log` 规格上），但 proposal 的对齐叙事**事实过期**：方法/通知清单错、把「形状」标成 aligned 而实际是 simplified、把「GitHub 一手不可达」当成前提（复核时可达到一手）。这不阻塞冻结设计，但必须改文，否则下一个 agent 会照抄错的 DSH 形状（M7）。

---

## 3. 冻结清单事实核对（design §2.1 / §2.2 / §2.3）

### 3.1 §2.1 端点 / 方法 / 成功码

| design 行（`design.md`） | 声明 | 实现与既有规格 | 结论 |
|---|---|---|---|
| `:16` | `GET /health` 200，免 Bearer | `host.py:368,472-480`；中间件 `:447` 放行 health | ✓ |
| `:17` | `GET /sessions` 200 | `host.py:369,563-568` | ✓ |
| `:18` | `POST /sessions` 201 | `host.py:371,586-589`；`host-api/spec.md:22` | ✓ |
| `:19` | `GET /sessions/{id}` 200 | `host.py:372,591-600` | ✓ |
| `:20` | `DELETE /sessions/{id}` **204** | 实测 **200**（`host.py:695-703`）；`host-api/spec.md:204` 明写 200 | **✗ B1** |
| `:21` | `POST /sessions/{id}/messages` 202 | `host.py:373,652-677`；`host-api/spec.md:64` | ✓ |
| `:22` | `POST /sessions/{id}/commands` **202** | 实测：内置命令 200（`skill` 视图）、直接技能展开 202（`host.py:637-650`）；`host-api/spec.md:536` 写 200，`skills/spec.md:74` 写 202 | **✗ B1**（成功码是 200/202 两种，表只写一种） |
| `:23` | `POST /sessions/{id}/cancel` 202 / 200 | `host.py:375,679-686` | ✓ |
| `:24` | `POST /sessions/{id}/resume` 200 | `host.py:376,688-693`；`session-resume/spec.md:47` | ✓ |
| `:25` | `POST .../approvals/{tool_call_id}` 200 | `host.py:378-381,705-720` | ✓ |
| `:26` | `POST .../questions/{question_id}` 200 | `host.py:382-385,737-752` | ✓ |
| `:27` | `GET .../projections/{name}` 200 | `host.py:386,722-735`；`assistant-tools/spec.md:139` | ✓ |
| `:28` | `GET .../events` 200，仅活句柄 | `host.py:387,818-822` | ✓ |
| `:29` | `GET .../history/events` 200，只读回放 | `host.py:388,773-785` | ✓ |
| `:30` | `GET .../artifacts/{path}` 200（GET/HEAD） | `host.py:391,526-561`；`host-api/spec.md:395` | ✓（但另有 `/artifacts`、`/artifacts/` 两条 404 JSON 路由未列，m2） |
| `:31` | `GET /commands` 200 | `host.py:370,602-617` | ✓ |
| `:32` | 静态 `GET/HEAD`（`--static-dir`） | `host.py:392-397` 五条静态路由；`host-api/spec.md:337` | ✓（`OPTIONS` 未列，M2） |
| `:34` | 「未列路径 404，同路径错方法 405」 | 实测 `OPTIONS /protocol` → **204**（`host.py:443-444`）；不带 token 的未列路径 → 401 | **✗ M2**（MUST 不成立） |
| `:34` | 错方法 405 | 状态码 ✓；但非静态/非工件的 405 是 `text/plain`（实测 `PUT /health` → 405 文本，Allow: GET,HEAD），与 `host-api:311` 的 JSON 信封要求冲突（既有缺口） | 状态 ✓ / 正文未冻结（M1、m8） |

### 3.2 §2.2 SSE 帧

| design 行 | 声明 | 实现与既有规格 | 结论 |
|---|---|---|---|
| `:40` | durable：`id:<seq>` + `event:<类型>` + `data:<整行 JSON>`，含 `assistant/chunk` | `serve.sse_frame`；`host-api/spec.md:218` | ✓ |
| `:41` | `snapshot` 仅 `?snapshot=1` | `host.py:831,839-859`；`host-api/spec.md:555` | ✓ |
| `:42` | `session/projection`（如 todos） | `host.py:885-891`；`assistant-tools/spec.md:139` | ✓ |
| `:43` | `model/delta`、`reasoning/delta` v1 保留，live-only、无 id、不落日志 | `host-api/spec.md:218`；ADR-0058 | ✓（ADR-0058 遗留已裁） |
| `:44` | `stream/end` 四种 reason，不落日志 | `host.py:801,811,867,943`；`host-api/spec.md:569-575` | ✓，但 `reason=error` 时 `code` 必填（`host-api:575`）未写进冻结表（m8） |
| `:46` | `serve --stream` 不冻结 | 与 `verification-contract.md:42` 一致 | ✓ |

### 3.3 §2.3 状态码与错误码

`design.md:50` 的 13 个码与 `host-api/spec.md:311` **逐条一致**（`INVALID_ARGUMENT` 400 / `UNAUTHORIZED` 401 / `FORBIDDEN` 403 / `SESSION_NOT_FOUND` 404 / `ARTIFACT_NOT_FOUND` 404 / `SESSION_BUSY` 409 / `WORKSPACE_MISSING` 409 / `PAYLOAD_TOO_LARGE` 413 / `UNSUPPORTED_MEDIA_TYPE` 415 / `TOO_MANY_SESSIONS` 429 / `TOO_MANY_STREAMS` 429 / `RATE_LIMITED` 429 / `INTERNAL` 500）。但有两处冻结表没表达清楚：

1. **`SESSION_BUSY` 的双状态**：`/messages` 队列满返回 **429 `SESSION_BUSY`**（`host.py:666-668`；`host-api/spec.md:64` 场景写死 429），而表与 `host-api:311` 只写 409。壳按「code→status」单值映射会读错（M8）。
2. **静态 404/405 空正文例外只在启用 `--static-dir` 时成立**：静态关闭时 `/assets/nope.js` 是 aiohttp 的 `text/plain` 404，不是空正文（B2）。

### 3.4 实测探针记录（临时 loopback host，已清理）

- `GET /assets/nope.js`（静态关闭，无 token）→ **401** JSON `UNAUTHORIZED`；带 token → **404 `text/plain`**，正文 `404: Not Found`（Content-Length 14）。
- `GET /protocol`（带 token）→ **404 `text/plain`**，正文 `404: Not Found`。
- `OPTIONS /protocol`（无 token）→ **204 No Content**。
- `DELETE /sessions/{id}`（已存在的空闲会话）→ **200** JSON；未知 id → 404 `SESSION_NOT_FOUND`。
- `POST /sessions/{id}/commands {"name":"skill","arguments":"tdd"}` → **200** `{"ok":false,...}`；`{"name":"nope"}` → 400 `INVALID_ARGUMENT`。
- `PUT /health` → **405 `text/plain`**，`Allow: GET,HEAD`。
- `HEAD /sessions`（带 token）→ **200**（aiohttp `add_get` 默认 `allow_head=True`，所有 GET 路由都支持 HEAD）。

---

## 4. 判据 ↔ 坏法逐条射杀表

| 坏法（`verification-contract.md:31-38`） | 声称 | 实际 | 结论 |
|---|---|---|---|
| 1. 清单漏一个已存在端点，或把不存在端点写进清单 | 判据 1 杀 | **实现漏端点**：杀（若逐行断言）；**规格清单漏项**：不杀——测试若照抄同一份清单，spec 漏了测试也漏，判据 1 全绿；把不存在端点写进 spec 且测试独立抄写时会红，但「spec 漏」方向永远绿。 | **半杀 → 不成立**（M5） |
| 2. 同一路径错方法返回 404 | 判据 1 杀 | 带合法 token、断言 405 → 杀；但 `OPTIONS` 是 204，需在测试里排除/单独处理。 | 杀（有例外，M2） |
| 3. `protocol` 改成字符串 `"1"` 或改成 `2` | 判据 2 杀 | 断言 `type is int and == 1` → 杀。 | 杀 |
| 4. `features` 增删或改顺序 | 判据 2 杀 | 断言精确列表 → 杀。 | 杀 |
| 5. `capabilities` 少键或多键 | 判据 3 杀 | 断言键集合 → 杀。 | 杀 |
| 6. 静态关闭时 `/assets/*` 回退 `index.html` | 判据 4 杀 | 若新增 catch-all 返回 200 html → 杀；但判据 4 自身要求「空正文 404」不可达（B2），会先红在错误原因上。 | 杀（判据需先修） |
| 7. 新增 `/sessions/{id}/log` 按路径读文件的入口 | 判据 4 杀 | **不杀**：只断言 404；新入口对不存在的日志文件返回 404 也满足。要杀须用「有日志的会话」请求并断言返回的不是日志内容，或断言 404 的形状是 route-missing（`text/plain`、无 `error` 信封）。 | **不成立**（M3） |
| 8. 反向：删掉一个真实端点后规格照抄 | 判据 1 杀，证明非同义反复 | **删实现、留规格**：仅当断言 404 的正文形状（JSON 信封 vs `text/plain`）才杀；只断状态码不杀。**删规格、留实现**：测试若从规格清单派生，则不会探这个端点，全绿。 | **条件成立/部分不成立**（M4/M5） |
| （缺）成功码被改（200→204/202） | — | 无判据、无坏法。本轮 B1 的两处错误正是这一类。 | 覆盖缺口（M1） |
| （缺）`OPTIONS` 行为变化 | — | 无判据、无坏法；而 `OPTIONS *` 是当前实现里唯一「未列路径也返回 2xx」的入口。 | 覆盖缺口（M2） |

---

## 5. tasks 1.3–1.5 与契约表自洽性

| task | 对应行为/判据 | 自洽性 |
|---|---|---|
| `tasks.md:7` 1.3「端点/方法表与未知道路 404、错方法 405（先红）」 | 行为 1 / 判据 1，并提前覆盖行为 4 的「未知道路 404」 | **部分不自洽**：(a) 与 1.5 的「`/sessions/{id}/log` 与 `/protocol` 不是合法路由」重复；(b) 本 change 预期零运行时改动，新测试若按现有实现写会**直接绿**，「先红」没有合法来源——除非先注入变异（应写进任务）或判据本身测出真实漂移（B1/B2 恰好是错误期望导致的假红）。 |
| `tasks.md:8` 1.4「health 形状」 | 行为 2、3 / 判据 2、3 | 自洽。 |
| `tasks.md:9` 1.5「静态关闭时 `/assets/nope.js` 空正文 404；`/log` 与 `/protocol` 不是合法路由」 | 行为 4 / 判据 4 | **不自洽**：静态关闭时 `/assets/nope.js` 实测 404 `text/plain`（无 token 时 401），「空正文」不可达（B2）；`/protocol`、`/log` 的 404 也是 `text/plain`，与「空正文」措辞混在一起。 |
| `tasks.md:10` 1.6「实现到绿（预期零运行时改动；若判据测出不一致按既有规格修实现）」 | 行为 6 / 判据 6 | **有冲突风险**：若按 design 表写判据（DELETE 204 / commands 202），测出的「不一致」是**判据错**，按既有规格修实现会破坏行为；必须先修 design 表（B1），这条才成立。 |
| — | 判据 5（proposal / ADR / spec 三处对读） | **无 1.x 任务行**，只落在 UAT 场 5（`host-protocol-freeze-uat.md:40-43`）与 `tasks.md:15` 2.2；追不到具体切片。 |

---

## 6. GAPS 清单

### Blocker

**B1 — design §2.1 的成功码表与实现/既有规格冲突，且成功码完全没有判据钉住。**
- 位置：`design.md:20`（DELETE 204）、`design.md:22`（commands 202）。
- 事实：`DELETE /sessions/{id}` 空闲时返回 **200 JSON 会话视图**（`src/mini_harness/cli/host.py:695-703`），`openspec/specs/host-api/spec.md:204` 明写 200；`POST /sessions/{id}/commands` 对内置命令返回 **200**、对直接技能展开返回 **202**（`host.py:637-650`），`host-api/spec.md:536` 写 200、`skills/spec.md:74` 写 202。
- 影响：冻结表是壳的权威输入；按表写判据会在真实实现上红，按表「修实现」会改掉既有行为（违反本 change「零运行时改动」）。成功码列在 `verification-contract.md:11-14,20-25` 里没有任何判据，B1 不会被门禁发现。
- 修法：按既有规格改为 DELETE 200、commands 200/202（注明两种情形）；若要冻结成功码，补判据与坏法（行探针需能触发成功路径）。

**B2 — 判据 4 / tasks 1.5 / UAT 场 4 的「静态关闭时 `/assets/nope.js` 空正文 404」与实测不符。**
- 位置：`verification-contract.md:14,25`；`tasks.md:9`；`design.md:65`；`host-protocol-freeze-uat.md:38`。
- 事实：静态关闭时路由不注册，`GET /assets/nope.js` 无 token 是 **401 JSON**，带 token 是 **404 `text/plain`「404: Not Found」(14 B)**，不是空正文（实测 §3.4；代码 `host.py:368-397,443-454`）。空正文 404 只在启用静态时由 `_static_response` 返回（`host.py:482-496`）。
- 影响：判据按现文案必红，且红在错误原因；实现侧若为满足「空正文」而加路由，直接扩了协议面，违反范围。
- 修法：把「空正文」限定到「启用静态、命中静态路由但文件缺失」；静态关闭时改为断言「404 且不回退 index.html（响应不含 html）」，并明确需带合法 token（否则 401 先到）。

### Major

**M1 — 成功码表与错误码表没有行为/判据，目标句「任何漂移都会被门禁看见」过强。**
- 位置：`verification-contract.md:7,11-16,20-27`；`design.md:14-32,50`。
- 说明：判据只钉「存在性/方法」（行为 1）、health 形状（2/3）、未知道路（4）与既有测试回归（6）；成功码、错误信封、错误码→状态映射无判据。坏法清单也没有「成功码被改」「错误码映射被改」的种子。B1 与 M8 正是这一类。
- 修法：在行为/判据里加「每条冻结路由的成功码」与「错误信封形状（content-type + `error.code`）」；或明确把这两项移出冻结面并改写目标句。

**M2 — 「未列路径 MUST 404 / 同路径错方法 MUST 405」与 `OPTIONS` 通用 204 冲突。**
- 位置：`design.md:34`；`specs/host-protocol/spec.md:9`；实现 `host.py:443-444`。
- 事实：`OPTIONS /protocol`（不带 token）实测 204；中间件对所有 OPTIONS 直接返回 204（`host-api:239` 只豁免「合法的 CORS 预检」，工件路径另按 `host-api:403` 豁免）。「未列路径 404」「错方法 405」对 OPTIONS 都不成立。
- 修法：在新规格里 carve out `OPTIONS`（CORS 预检与工件 OPTIONS 的既有行为），或把 MUST 限定为「非 OPTIONS 方法」；判据同步排除/单列。

**M3 — 坏法 7 杀不死：`/sessions/{id}/log` 只断言 404。**
- 位置：`verification-contract.md:37`；`design.md:63`。
- 说明：新增一个按路径读文件的入口，对不存在的文件返回 404，判据 4 仍绿；这与「不提供原始日志下载」不变量（`host-api/spec.md:602-614`）直接相关。
- 修法：用**有日志的会话**请求 `/sessions/{id}/log`，断言 404 且正文不是日志内容；或断言 404 是 route-missing 形状（`text/plain`、无 `error` 信封），并把它写成显式判据。

**M4 — 判据 1 未定义如何区分「路由缺失 404」与「处理器 404」，反向删除端点不可靠变红；探针参数也没定义。**
- 位置：`verification-contract.md:22`；`design.md:62`。
- 说明：多数冻结路由对不存在的会话 id 合法地返回 404 `SESSION_NOT_FOUND`（既有 `tests/test_cli_host.py:2674-2700` 已用 `response.json()["error"]["code"]` 区分）。若新判据只断状态码，「删掉端点 → 404」会被当成合法 4xx。另有 `/health`、`GET /sessions`、`GET /commands` 不需要会话 id，`POST /sessions` 用合法体会**建会话**（有副作用）——「逐条用不存在的会话 id」不适用于这三行。
- 修法：明写「404 必须是 JSON 信封且 code 属于该路由的预期码；route-missing 是 `text/plain`」；为每个探针给固定 payload/期望码；`POST /sessions` 用非法体并断言 400，不建会话。

**M5 — 坏法 1/8 的「规格清单漏项」方向不可杀；判据 1 的清单来源决定了它是不是同义反复。**
- 位置：`verification-contract.md:31,38`；`specs/host-protocol/spec.md:49-52`。
- 说明：若测试从「spec 清单」派生，spec 删一个端点，测试也少一行，全绿；判据 1 只能证明「实现 ↔ 测试清单」一致，不能证明「spec ↔ 测试清单」一致。spec 的「规格与实现漂移会红」因此只对实现侧成立。
- 修法：测试里保留一份**独立硬编码**的清单，并在判据 5 / UAT 场 5 增加「spec 端点表 ↔ 测试清单 ↔ 路由注册」三方对读；或者把清单做成测试可读的单一 manifest，spec 引用它（但那会改变规格形态，需人裁）。

**M6 — 版本规则三处说法不一致（判据 5 自己会 FAIL）。**
- 位置：`proposal.md:12`；`docs/adr/0060-freeze-host-protocol-v1.md:3`；`specs/host-protocol/spec.md:26`；`design.md:70-77`。
- 差异：spec 的破坏性清单含「改变 `stream/end` reason 语义」与「改 `protocol`/`features`/`capabilities` 语义」；proposal 与 ADR 的括号清单都没有这两项（ADR 只有「删改名、改状态码映射、新增 durable 事件类型」）；design §4 又有。`verification-contract.md:26` 要求逐句无冲突，按现文会 FAIL。
- 修法：以 spec 为准，把 proposal / ADR 的清单补齐到同一集合（或明确「列举而非穷尽」并给出判定原则）。

**M7 — DSH 对齐引用失据且内容过期；「形状 aligned」不成立。**
- 位置：`proposal.md:20`（及 `proposal.md:22-25` 的结论）。
- 一手核实：master `da0d9842537f4ce472691d53ad9467eaa5a0b0a8` 的 `packages/sdk/protocol/README.md` 列 **8 个 client→server 方法**（`initialize` / `session/prompt` / `session/query` / `session/resume` / `session/wait` / `session/working-directory/get` / `session/working-directory/set` / `shutdown`）、**2 个 server→client 请求**（`approval/request` / `user-question/ask`）与 **6 个通知**（含 `session.query.completed`）；`packages/sdk/server/src/server.ts:629-684` 的 `handleRequest` switch 与之一致。proposal 的「方法仅 3、通知 4」来自基于 0.2.0-rc.2 的二手汇编 `DSH逆向分析报告.md:691`，是过期快照。
- 另外：一手 README 的「Known Limitations」明写 **No protocol-version negotiation**、`serverInfo.version`（0.0.1）客户端不校验、无兼容承诺；proposal 把 mini 的版本纪律说成 DSH 对齐，实际是 mini 自定增强。
- 修法：改锚一手 URL + commit，纠正方法/通知清单；「形状」结论改为 **simplified**；「一手不可达」的措辞删除或改成「二手索引仅作索引，不作为冻结依据」。

**M8 — `SESSION_BUSY` 的 409/429 双状态没有在冻结表表达。**
- 位置：`design.md:50`；`specs/host-protocol/spec.md:11`。
- 事实：`/messages` 队列满返回 429 `SESSION_BUSY`（`host.py:666-668`；`host-api/spec.md:64` 场景写死 429），DELETE 轮进行中返回 409 `SESSION_BUSY`（`host.py:700-702`；`host-api:204`）。
- 影响：壳若按单一「code→status」映射，会把 429 当 409 或反之。
- 修法：冻结表加注「同一 code 可对应多个状态，按端点区分」，或按 `host-api` 的端点条款分别引用。

### Minor

- **m1** `tasks.md:7` 1.3 与 `tasks.md:9` 1.5 在「未知道路 404」上重复；判据 5 没有独立任务行；1.3 的「先红」对零运行时改动的 change 没有合法红（建议写成「先注入坏法变异取得红证」）。
- **m2** design §2.1 未列 `/sessions/{id}/artifacts` 与 `/sessions/{id}/artifacts/` 两条 **404 `ARTIFACT_NOT_FOUND`** 路由（`host.py:389-390`；`host-api/spec.md:399`），与「未列路径 404」的说法自相矛盾（它们既是已注册路径，也是 404）。
- **m3** HEAD 在**所有** GET 路由可用（aiohttp `add_get` 默认 `allow_head=True`；实测 `HEAD /sessions` → 200），冻结表只在 artifacts/static 写 HEAD，方法列不完整。
- **m4** design §1 的引用规格清单缺 `session-resume`（resume 的 200/409/400 条款）、`assistant-tools`（projections）、`skills`（commands 的 202），冻结面有端点没有对应「细节以被引用规格为准」的出处。
- **m5** `host-protocol/spec.md:12` 的兼容开关未含 `sessions` 键，但判据 2 与既有 `test_cli_host_capabilities.py:48,51` 都把它作为 health 形状的一部分；建议在 spec 里写明「`sessions` 保留、int、启动期计数」，与 `host-api:501` 对齐。
- **m6** 判据 4 的「空正文」把 `/protocol`、`/sessions/{id}/log` 一并卷入；实测两者是 `text/plain` 404。即使 B2 修了 `/assets`，也要把这两行的措辞改成「不是合法路由（route-missing）」，不要与空正文捆绑。
- **m7** 判据 6 的回归文件只列 `test_cli_host.py` / `test_cli_host_history.py` / `test_cli_host_capabilities.py`；「帧词表未变」还应覆盖 `test_event_log_append.py` / `test_event_vocabulary.py` / `test_session_stream.py`（或直接跑全量）。
- **m8** design §2.2 的 `stream/end` 没写「`reason=error` 时 `code` 必填」（`host-api/spec.md:575`）；壳需要这个字段，冻结表应带一句。（另：既有 `POST /commands {"name":"help"}` 实测 500 `text/plain`——`commands.py:53` 的 RESERVED 含 `help`，但 `execute_command` 无该分支，`session/host.py:245` 的 `assert` 触发；非本 change 引入，建议记账不修。）
- **m9** UAT 场 1（`host-protocol-freeze-uat.md:24`）与场 4（`:38`）继承了契约的同一缺陷：不验成功码、把静态关闭的 404 写成「空正文」。第三半验收会重复第一半的错误，建议与契约同步修。

---

## 7. 结论

**判决：GAPS，2 Blocker / 8 Major / 9 Minor。** 契约与冻结表**必须先改再 apply**；不需要新 ADR（除已有的 `0060` 外）。本轮 DSH 对齐的 simplified 结论（M7）属建议，需人裁后才记账。

最关键的四条：

1. **B1**：`design.md:20,22` 的成功码写错（DELETE 204 实际 200；commands 202 实际 200/202），且成功码没有任何判据——按现契约写测试会红，按表改实现会破坏既有行为。
2. **B2**：`verification-contract.md:14,25`、`tasks.md:9`、UAT 场 4 的「静态关闭时 `/assets/nope.js` 空正文 404」与实测不符（无 token 401；带 token 404 `text/plain`），判据不可达。
3. **M4/M5**：「反向删掉一个真实端点会红」只有在测试独立持有清单、且用 `error.code`/content-type 区分 route-missing 404 时才成立；现契约既没写区分方法，也没防「规格清单漏项时测试跟着漏」的同义反复。判据 1 的核心反漂移主张因此尚未兑现。
4. **M7**（对齐侧）：proposal 的 DSH 形状已过期且可用一手核实（本轮 GitHub 可达）；「形状 aligned」应改为 **simplified**，并改锚 `packages/sdk/protocol/README.md` @ `da0d984`。

---

## 8. 引用列表

### DSH 一手（复核时可达）

- 仓库：`https://github.com/deepseek-ai/deepseek-harness`，master `da0d9842537f4ce472691d53ad9467eaa5a0b0a8`（复核时 `pushed_at` 2026-12-05）
  - `packages/sdk/protocol/README.md`：换行分隔 JSON-RPC 2.0；方法/通知表（8 client→server 方法、2 server→client 请求、6 通知）；「Known Limitations」的 `No protocol-version negotiation`。
  - `packages/sdk/server/src/server.ts:629-684`：`handleRequest` 的 method switch。
  - `packages/sdk/protocol/src/types.ts`：`InitializeParams`（cwd/provider/model/approvalRequests/capabilities）。
- 二手索引（仅索引，不当依据）：`docs/dsh-reference/DSH逆向分析报告.md:691`（基于安装版 0.2.0-rc.2，方法/通知清单已过期）。

### mini 一手（复核时工作树）

- `src/mini_harness/cli/host.py:368-397`（路由）、`:443-454`（OPTIONS/鉴权/405）、`:472-480`（health）、`:249-256`（失败表）、`:318-330`（capabilities）、`:637-650`（commands 200/202）、`:666-668`（SESSION_BUSY 429）、`:695-703`（DELETE 200）、`:773-785`（history）、`:818-943`（events/stream-end）。
- `openspec/specs/host-api/spec.md:64`（队列满 429）、`:204`（DELETE 200）、`:239`（OPTIONS 预检豁免）、`:311`（错误信封表）、`:399`（artifacts 404）、`:536`（commands 200）、`:569-575`（stream/end）、`:602-614`（不提供原始日志下载）、`:708`（history）。
- `openspec/specs/skills/spec.md:74`（技能命令 202）。
- `openspec/specs/assistant-tools/spec.md:139`（projections）。
- `openspec/specs/session-resume/spec.md:47`（resume 200）。
- `tests/test_cli_host.py:2674-2700`（用 `error.code` 区分 404）、`:2518`（OPTIONS 204）；`tests/test_cli_host_capabilities.py:48-51`（health 键顺序与 `sessions` int）。
- `docs/adr/0058-durable-chunks-in-streaming-entries.md:11`（前向不兼容）；`docs/adr/0060-freeze-host-protocol-v1.md:3`（版本规则措辞）。
- `docs/roadmap.md:283,292`（前置与判定）；`docs/prd-web-shell.md:40,616,622`（R1 fail-loud）。
- `docs/verification/host-protocol-freeze-uat.md:24,38,40-43`（UAT 场 1/4/5）。
