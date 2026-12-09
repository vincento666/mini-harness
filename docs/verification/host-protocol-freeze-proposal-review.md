# host-protocol-freeze：proposal 独立复核

**日期**：2026-12-09
**复核对象**：`openspec/changes/host-protocol-freeze/{proposal,design,tasks,verification-contract}.md`、`specs/host-protocol/spec.md`、`specs/host-api/spec.md`、`docs/verification/host-protocol-freeze-uat.md`、`docs/adr/0060-freeze-host-protocol-v1.md`
**事实基线**：`src/mini_harness/cli/host.py`、`openspec/specs/host-api/spec.md`、`host-stream-sync`、`event-stream`、`event-log`、`docs/roadmap.md:283,292`、`docs/prd-web-shell.md` R1 / 附录 B
**结论**：**GAPS**（契约、规格、UAT 与事实基线存在多处可验证的冲突；修完再进 apply）

---

## 一、六项检查

| 检查 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | 部分 | 行为 1–4 有 seam ⑥ 判据；但冻结面里的 SSE 帧与错误码表没有独立判据，只靠「既有测试回归」（行为 6），且 `proposal.md:15` 的「任何漂移都会红」不成立。 |
| ② 可证伪 | 部分 | 行为 2、3 可失败；行为 6 在「本 change 不改运行时」的前提下近乎同义反复；行为 1 的「不是 404-路由缺失」没有可操作的判别方式；行为 5 是人工对读，且按当前文本必然读出冲突。 |
| ③ 坏法覆盖 | 通过 | 8 条坏法覆盖漏端点、错方法、版本类型、features/capabilities、静态回落、按路径读日志（安全）与反向删除，满足 ≥3 且含安全/兼容类。 |
| ④ 范围 | 部分 | 「不验什么」明确，`serve --stream`、版本协商、认证/TLS 都排除了；但把「壳 fail-loud」写成规格义务（`host-protocol/spec.md:28`），又明确不验（`verification-contract.md:44`），范围与可验证性不一致。 |
| ⑤ 可读 | 通过 | 目标一句话非实现者可读懂。 |
| ⑥ 对齐既有规格/ADR | 不通过 | 见下方 B1–B4、M1–M4：成功码、错误码映射、404/405 口径与既有 `host-api` 冲突。 |

---

## 二、Blockers（修完才能 apply）

### B1. UAT 与契约漏了鉴权上下文，场 1/4 按原文跑会得到 401 而不是 404/405

- **位置**：`openspec/changes/host-protocol-freeze/verification-contract.md:22,24`；`docs/verification/host-protocol-freeze-uat.md:19-24,37-38`；`design.md:62-66`。
- **事实**：`HostServer._guard` 是中间件，先做来源/鉴权再交给路由；除 `/health` 与静态豁免外，无 Bearer 一律 401（`src/mini_harness/cli/host.py:446-453`）。UAT 场 0 只 `export MINIHNS_HOST_TOKEN`（`uat.md:12`），场 1/4 都没有在请求里带 `Authorization: Bearer`。
- **后果**：`GET /protocol`、`GET /sessions/{id}/log`、`GET /assets/nope.js` 在无 token 时全部 401，不是场 4 期望的 404；场 1 的所有会话路由也全部 401，判据无法区分「路由存在但会话不存在」与「鉴权失败」。
- **修法**：契约/UAT 明确每个探测请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`；`/health` 单独注明免鉴权。错误码判别要写进判据（见 B3）。

### B2. 「静态关闭时 `/assets/nope.js` 空正文 404」与实现不符

- **位置**：`verification-contract.md:24`；`tasks.md:9`；`design.md:65`。
- **事实**：静态关闭时根本不注册静态路由（`host.py:392-397`），未命中路由由 aiohttp 默认 404 处理，正文是 `404: Not Found`（已用 aiohttp `TestClient` 实测）；只有静态开启且命中 `_static_response` 时才返回空正文 404（`host.py:485-496`）。
- **后果**：按任务 1.5 写「空正文」判据，测试必红；实现者为让它变绿会去改运行时，违反 `proposal.md:16`「不动运行时代码」。
- **修法**：判据改为「静态关闭时 `/assets/nope.js` 是 404，且不返回 `index.html` 内容」；空正文只在 `--static-dir` 启用时判（既有 `host-api` 的场景也是这个口径，`openspec/specs/host-api/spec.md:323-326`）。

### B3. 「未列路径 404、同路径错方法 405」是过度概括，OPTIONS 与 HEAD 都不符合

- **位置**：`specs/host-protocol/spec.md:9`；`design.md:34,62`；`verification-contract.md:11`。
- **事实**：
  - `OPTIONS` 在 `_guard` 里对所有路径直接回 204，不进入路由（`host.py:443-444`）；既有规格也明确 `OPTIONS /sessions` 返回 2xx（`openspec/specs/host-api/spec.md:290-293`）。因此「未列路径 MUST 404」「错方法 MUST 405」对 OPTIONS 均不成立。
  - aiohttp 的 `add_get` 默认 `allow_head=True`，所有 GET 路由自动接受 HEAD；`HEAD /sessions` 实测 200，不是 405。冻结表只把 `GET|HEAD` 标在工件与静态两行（`design.md:30-32`），其余 GET 行的 HEAD 行为与「错方法 405」字面冲突。
- **后果**：判据 1 若把 OPTIONS 或 HEAD 当「错方法」，测试必红且无法修实现而不扩协议；规格文字本身也冻结了假命题。
- **修法**：规格与判据显式写三条例外：① OPTIONS 对所有路径是 204（CORS 预检），不计入 404/405；② 所有 GET 路由同时接受 HEAD（或明确只冻结 GET 且 HEAD 不参与「错方法」探测）；③ 静态/工件 404/405 空正文例外按 `host-api`。错方法探测只用确定会 405 的方法（如 PUT/PATCH），并在任务里写明。

### B4. 版本规则在 proposal / ADR / design / spec 四处不同口径，契约自己的判据 5 必然失败

- **位置**：`proposal.md:12,30`；`docs/adr/0060-freeze-host-protocol-v1.md:3`；`design.md:74-75`；`specs/host-protocol/spec.md:26`；`verification-contract.md:26`；`uat.md:42-43`。
- **事实**：要求「新增 durable 事件类型 = 破坏性」在四处一致（这一点确实一致），但**破坏性集合**不一致：
  - proposal 与 ADR：只列「删改名、改状态码映射、新增 durable 事件类型」，漏 `stream/end` reason 语义与 `protocol/features/capabilities` 语义；
  - design：包含 `stream/end` reason 与三个开关的语义；
  - spec：包含 `stream/end` reason，但漏三个开关的语义。
  - 契约行为 5 要求 proposal / ADR / spec「逐句无冲突」，UAT 场 5 也按这三处对读；按当前文本必读出冲突。
- **修法（需人裁规范句）**：先定一条 canonical destructive 列表，再让 proposal、ADR、design、spec 逐字对齐；契约与 UAT 的对读清单同步加上 design（四处），否则判据 5 无从取证。

### B5. 判据 1 的「不是 404-路由缺失」没有可操作判别，且 `POST /sessions` 无法用「不存在的会话 id」探测

- **位置**：`verification-contract.md:11,22`；`design.md:62`；`tasks.md:7`。
- **事实**：
  - 所有会话路由对不存在的 32 位 id 都回 `404` 与 `{"error":{"code":"SESSION_NOT_FOUND"}}`（既有测试 `tests/test_cli_host.py:2674-2698`）；路由缺失的 404 是 aiohttp 默认的 `404: Not Found`，无错误信封。仅凭状态码无法区分，必须判 `error.code`。
  - `POST /sessions` 没有会话 id，契约却统一要求「用不存在的会话 id 请求」；若用空/非法 body 探测会得到 400 `INVALID_ARGUMENT`，若不探测又会留下「POST /sessions 是否注册」的空洞。
- **修法**：判据写明：会话路由用 32 位不存在 id + Bearer，断言 `status == 404` 且 `error.code == "SESSION_NOT_FOUND"`；`GET /health` 断言 200；`GET /sessions` 与 `GET /commands` 断言 200；`POST /sessions` 用非法 body 断言 400 `INVALID_ARGUMENT`（不创建会话）。把这些例外写进契约，任务 1.3 才可执行。

---

## 三、Major

### M1. design §2.1 的成功码表有事实错误：DELETE 写成 204、commands 写成 202

- **位置**：`design.md:20-21`。
- **事实**：
  - `DELETE /sessions/{id}` 成功返回 **200**（`host.py:695-703`；既有规格 `host-api/spec.md:204`）。
  - `POST /sessions/{id}/commands` 普通命令返回 **200**（`host.py:645-650`；既有规格 `host-api/spec.md:536` 与场景 `:545-548`），只有技能展开路径返回 **202**（`host.py:632-644`）。
- **后果**：这是「冻结清单」的主表；虽不直接被测试钉住，但会误导后续壳实现与 UAT。
- **修法**：DELETE 改 200；commands 改「200（普通命令）/ 202（技能展开）」。建议在 design 中给每条成功码标注来源规格行号。

### M2. design §2.3 把错误码写成「固定映射」，但 `SESSION_BUSY` 实际同时对应 409 与 429

- **位置**：`design.md:50`；`specs/host-protocol/spec.md:11`。
- **事实**：`/messages` 队列满返回 `429 SESSION_BUSY`（`host.py:666-668`，代码注释也写明「spec 的 /messages 场景写死 429」）；DELETE 轮进行中返回 `409 SESSION_BUSY`（`_FAILURE_TABLE`，`host.py:249-256`；既有测试 `tests/test_cli_host.py:1609-1615` 同时断言 409/429 都叫 `SESSION_BUSY`）。既有 `host-api` 自身写的是「HTTP 状态与 code 固定对应：SESSION_BUSY 409」（`host-api/spec.md:311`），与实现相抵。
- **后果**：新冻结规格把一条实现不满足的「固定映射」升格为 v1 契约；后续壳按 409 判断会漏掉 429 分支。
- **修法（需人裁）**：要么在 `host-protocol` 明写 `SESSION_BUSY` 的双映射（DELETE 409 / messages 429），要么把「修既有 `host-api` 与实现的不一致」列为独立记账（本 change 不改运行时的话只能选前者）。

### M3. 「规格与实现的任何漂移都会红」是过度承诺：帧与错误码没有独立判据

- **位置**：`proposal.md:15`；`verification-contract.md:7,16`；`design.md:66`。
- **事实**：新增判据只钉端点/方法、未知道路、`/health` 形状、capabilities（`design.md:62-66`；`host-protocol/spec.md:47`）。SSE 帧词表、`stream/end` reason 集合、错误码/状态码表都没有本 change 的新判据；行为 6 只是跑既有三个测试文件（`verification-contract.md:27`），且 `test_cli_host_static.py` / `test_cli_host_artifacts.py` / `test_host_slow_consumer.py` 不在列表里。
- **后果**：删掉 `session/projection` 帧、改 `stream/end` reason、改 `INTERNAL` 状态码，都未必有测试变红；冻结面只被部分钉住。
- **修法（需人裁范围）**：要么收窄目标句为「端点/方法 + health 形状冻结」，要么为帧词表与错误码补最小判据（例如用现有 fixture 跑一轮，断言 durable 帧 event 集合的子集与 `stream/end` reason 允许集），并扩大行为 6 的回归文件清单。

### M4. UAT 场次没有覆盖全部可观察行为，且场 1 漏了「错方法 405」的实际请求

- **位置**：`uat.md:19-24,37-38,45-48`。
- **对照**：
  - 行为 1 → 场 1：只列正确方法的请求，**没有任何错方法请求**；`POST /sessions` 的探测方式未写；无 Bearer（B1）。
  - 行为 2 → 场 2：覆盖。
  - 行为 3 → 场 3：覆盖。
  - 行为 4 → 场 4：空正文期望错误（B2），无 Bearer（B1）。
  - 行为 5 → 场 5：按当前文档必然 FAIL（B4）。
  - 行为 6 → 场 6：只跑三个测试文件，未含静态/工件/慢读者等既有帧判据。
  - 冻结表里的「静态资源 200 / GET|HEAD」与工件 200/HEAD：UAT 只在静态关闭、且用不存在会话探测 404，从未验证成功路径。
- **修法**：UAT 场 1 增加错方法请求（PUT/PATCH，明确不用 OPTIONS/HEAD）；增加 `POST /sessions` 非法 body 的 400 探测；场 4 改为「带 Bearer 的 404 + 不回落 index」；场 6 扩到静态/工件/慢读者相关测试；或把静态/工件成功路径明确列入「不验什么」并说明由既有测试覆盖。

### M5. 规格把「壳 fail-loud / 忽略未知帧」写成义务，但本 change 明确不验，且壳未实现

- **位置**：`specs/host-protocol/spec.md:28,40-43`；`verification-contract.md:44`；`proposal.md:33`。
- **事实**：客户端行为（`protocol != 1` 拒绝渲染、未知 ephemeral 帧/features 忽略）没有可执行的验证对象；契约「不验什么」明确排除壳行为。这是一条 normative 但不可证伪的要求。
- **修法（需人裁）**：留在 server 规格里但标 `deferred` 并指到壳规格/PRD R1，或移到壳的规格；不要同时宣称「冻结」又不验。

---

## 四、Minor

1. **M6（判据独立性）**：任务 1.3 若从 `host.py` 的路由表生成探测清单，判据会与实现同源，违反「反向坏法」的初衷。应要求测试文件硬编码冻结清单（至少路径/方法字面量），否则删路由的变异可能杀不死。
2. **M7（加法与「恰为」的张力）**：`capabilities` 写「恰为五键」、`features` 写「恰为 `["delta","chunks"]`」，而版本规则说追加键/字符串是加法兼容；每次追加都必须同时改规格与判据。design §4 已写「改规格 + 判据」，建议在规格里加一句「追加时同步更新冻结判据」，避免读者误以为追加无需动测试。
3. **M8（design 与 spec 重复）**：`design.md:5` 说规格「只做冻结与索引，不复制正文」，但 §2.1/§2.3 复制了端点表与错误码表；加上 UAT 与测试共四处副本，漂移面变大。建议 design 表注明「以 spec 为准」，或直接引用 spec 行号。
4. **M9（UAT 场 0 夹具）**：`--workspace "$work/ws"` 没有 `mkdir`；本 change 的场 1 不建会话所以能跑，但一旦复用到建会话场次会 `WORKSPACE_MISSING`。场 0 也没有清理/停止步骤。
5. **M10（UAT 场 4 的 `{id}`）**：`GET /sessions/{id}/log` 若字面使用 `{id}`，会先被 `_guard` 的 32 位 hex 校验判成 **400 INVALID_ARGUMENT**，不是 404；应写明替换成 32 位不存在 id。
6. **M11（ADR 格式）**：`0060` 首段超过「1–3 句」的建议长度，且没有 `Status` frontmatter；与 0059 风格一致，不阻塞，但若照 ADR-FORMAT 应压缩或补状态。
7. **M12（DSH 对齐）**：`proposal.md:20-25` 的 DSH 结论基于二手索引并自述「本轮 GitHub 一手不可达」，却用了 `aligned`。按引用纪律应写「无对照/未复核」或补一手赋值点；这属于 dsh-review 的门，但 proposal 文本本身不应把二手当已对齐。
8. **M13（版本规则的交叠）**：design §4 同时把「新增端点」列为加法、把「新增 durable 事件类型」列为破坏性；一个新增端点若写出新的事件类型，两条规则同时命中。建议写明优先级：只要新增 durable 类型，就按破坏性处理。
9. **M14（proposal 措辞）**：`proposal.md:16` 说「不动运行时代码（除测试）」，又允许「按既有规格修实现并记账」；应改成「不新增/删除端点、帧、错误码；为对齐既有规格的修正可做，须记账」，避免任务 1.6 被读成可扩协议。

---

## 五、已核对一致的部分（供参考）

- `protocol` 是 int `1`、`features` 为 `["delta","chunks"]`、`capabilities` 五键且值只 bool/int，与 `host.py:472-480,318-330` 一致；`/health` 顶层键顺序也与实现一致。
- ADR-0058 的 live-only `model/delta` / `reasoning/delta` 保留裁决，在 proposal、design、spec、ADR 四处一致。
- `stream/end` 的四个 reason（含 `history_complete`）与 `host-api/spec.md:572-575` 一致；`serve --stream` 的排除在 proposal、design、spec、contract 一致。
- 未新增运行时代码、未新增 central constant / codegen、未把静态资源或 `serve --stream` 拉进冻结面；范围纪律总体良好。
- `openspec validate host-protocol-freeze --strict` 通过。

---

## 六、必须人裁的点

1. **鉴权与 404/405 口径**：测试/UAT 是否统一带 Bearer；未知道路是否用 `error.code` 判别；OPTIONS 204 与 HEAD 200 是否作为冻结面例外写死（B1、B3、B5）。
2. **静态关闭的 404 判据**：改判据为「404 + 不回落 index」，还是允许运行时改动去产生空正文（与 proposal 的「不动运行时」冲突）（B2）。
3. **版本规则的 canonical 文本**：把 `stream/end` reason 语义与 `protocol/features/capabilities` 语义补进 proposal/ADR/spec，还是从 design 删去；对读清单是否改成四处（B4）。
4. **`SESSION_BUSY` 的双映射**：冻结 409/429 两处，还是先修既有 `host-api`/实现的不一致（后者超出本 change 的「不改运行时」）（M2）。
5. **冻结范围是否包含帧与错误码的独立判据**：还是接受目标句收窄为「端点/方法 + health 形状」（M3）。
6. **壳 fail-loud 条款的归属**：留在 `host-protocol` 规格并标 deferred，还是移到壳规格/PRD（M5）。
7. **成功码表的修正**（DELETE 200、commands 200/202）是事实修正，不需要裁决，但应在 apply 前改掉（M1）。

---

## 七、结论

**GAPS**。核心问题不是「冻结」这个方向，而是当前契约把「鉴权后的 404/405」写成了「无条件的 404/405」，把 aiohttp 默认 404 正文写成了「空正文」，并且版本规则在四份文档里各说各话；这三点会让 apply 阶段出现「判据必红 → 改运行时」或「规格冻结假命题」的二选一。另有两处冻结表事实错误（DELETE 204、commands 202）与一处既有 `SESSION_BUSY` 映射不一致。建议先修契约与 UAT，再按 tdd 进入 apply。
