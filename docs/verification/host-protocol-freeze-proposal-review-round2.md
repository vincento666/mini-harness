# host-protocol-freeze：proposal 独立复核（第二轮）

**日期**：2026-12-09
**复核对象**：`openspec/changes/host-protocol-freeze/{proposal,design,tasks,verification-contract}.md`、`specs/host-protocol/spec.md`、`specs/host-api/spec.md`、`docs/verification/host-protocol-freeze-uat.md`、`docs/adr/0060-freeze-host-protocol-v1.md`
**事实基线**：`src/mini_harness/cli/host.py`、`openspec/specs/host-api/spec.md`、`docs/verification/host-protocol-freeze-dsh-review.md`、`tests/test_cli_host.py`；另用本机 aiohttp 3.14.1 对「未匹配路径是否经过中间件 / 404 正文 / 405 Allow」做了最小实测。
**复核性质**：第二轮（`docs/process/devops-loop.md` §0.4 规定同一契约最多复核两轮，再不过升级人裁）。
**结论**：**GAPS**。第一轮 5 个 Blocker 中 B1/B2/B3/B5 完全闭合、B4 部分闭合；但修订引入了 1 个新 Blocker（B6：401 规则没有给 OPTIONS 留例外，规格冻结了一句假命题）与 2 个 Major（N1 版本规则对读清单自相矛盾；N2 坏法 10 的射杀关系与判据探针不一致），另有若干 Minor。`openspec validate host-protocol-freeze --strict` 通过。

---

## 一、六项检查（重新跑）

| 检查 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | 部分 | 行为 1–6、8 都有可执行判据；行为 7 的「读哪几份」在行为句、判据行、UAT 场 8 三处互不一致（N1），且 tasks 1.3–1.7 与判据 1–8 不是 1:1（N3）。 |
| ② 可证伪 | 通过（附注） | 每条判据都有失败方式；但行为 2 的「无 Bearer 一律 401」本身是假命题（B6），能被证伪的是「判据只测 GET」而非规格句。 |
| ③ 坏法覆盖 | 部分 | 10 条坏法 ≥3，含安全类；但坏法 10 声称用「带日志的会话」杀，判据 1 实际只用不存在的 id（N2）；坏法 3 声称由「本 change 端点探针」暴露，但新判据不钉成功码（N5）。 |
| ④ 范围 | 通过 | `不验什么` 明确（`serve --stream`、版本协商、壳 fail-loud、逐条帧/错误码、认证/TLS、静态启用成功路径），与 proposal 非目标一致。 |
| ⑤ 可读 | 通过 | 目标句非实现者可读；「端点/方法与兼容开关」范围清楚。 |
| ⑥ 对齐 | 部分 | 端点/成功码/方法口径/SESSION_BUSY 双映射与实现基本一致（见 §四）；但 401 通用句与实现相抵（B6），`host-api` 的 SESSION_BUSY 单值映射仍是矛盾规范（N7），静态/工件空正文例外表述不精确（N8）。 |

---

## 二、第一轮问题闭合表

### 2.1 Blocker

| 编号 | 结论 | 依据 |
|---|---|---|
| B1 鉴权上下文 | **CLOSED** | UAT 通用约定（`uat.md:7`）要求除 `/health`、`OPTIONS`、静态豁免外每个请求带 `Authorization: Bearer`；场 1 用 `$AUTH`，场 4/6 纳入通用约定，场 2/3 的例外写明。契约行为 1/2 也补了 Bearer 与 401 口径。 |
| B2 静态关闭 404 口径 | **CLOSED** | 判据改为「带 Bearer 时 404 且不回退 `index.html`」（`verification-contract.md:11,69`；`design.md:69`），「空正文 404」只在 `--static-dir` 启用时判（`verification-contract.md:59`；`host-protocol/spec.md:10` 的「按 `host-api`」）。与 `host.py:482-500`、`host-api/spec.md:323-326` 一致。 |
| B3 OPTIONS/HEAD 例外 | **CLOSED**（404/405 轴） | `host-protocol/spec.md:10`、`design.md:36`、proposal 人裁项 6、契约行为 3、UAT 场 3 都写了 OPTIONS 204、所有 GET 路由接受 HEAD、错方法探测只用 PUT/PATCH。**但同一段的 401 规则漏了 OPTIONS 例外，另立 B6。** |
| B4 版本规则五处一致 | **PARTIAL** | 内容已一致：proposal §2、design §4、ADR 0060、spec「协议版本策略」、contract §版本规则在加法/破坏性/「同时命中取破坏性」上语义相同。**但**proposal 写「逐字一致」而 ADR 实际是压缩改写；对读判据（`verification-contract.md:17,30`）与 UAT 场 8 只读 proposal/design/ADR，漏掉 spec 的「协议版本策略」，契约自己的 §版本规则也只出现在行为句的括号里（N1）。 |
| B5 404 判别与 POST /sessions | **CLOSED** | 判据 1 现在要求会话路由用 32 位不存在 id + Bearer，断言 404 且 JSON `error.code` 属于预期码（`verification-contract.md:24`）；`POST /sessions` 用非法 body 断言 400 `INVALID_ARGUMENT` 且不建会话（行为 4 / 判据 4）。与 `host.py:570-589`、`977-993`、既有 `test_cli_host.py:2674-2698` 一致。 |

### 2.2 Major

| 编号 | 结论 | 依据 |
|---|---|---|
| M1 成功码事实错误 | **CLOSED** | design §2.1 已改为 DELETE **200**、commands **200（普通）/202（技能展开）**（`design.md:20,22`），与 `host.py:637-650,695-703`、`host-api/spec.md:204,536` 一致；其余成功码也逐条核对无误（§四）。 |
| M2 SESSION_BUSY 双映射 | **CLOSED**（附残留） | design §2.3、spec line 12、ADR「Known exceptions」都写明 DELETE 409 / messages 429；与 `host.py:251,666-668`、`test_cli_host.py:1604-1615` 一致。残留：`host-api/spec.md:311` 仍写「SESSION_BUSY 409」单值，两份规范仍互相矛盾，只是被 ADR 记为已知例外（N7）。 |
| M3 目标句过宽 | **CLOSED** | 目标收窄为「端点/方法 + route-missing/鉴权形状 + health 形状 + capabilities」（`verification-contract.md:7`）；帧词表与错误码逐条判据明列不验（`:57`），行为 8 改为回归。 |
| M4 UAT 覆盖 | **CLOSED**（附 Minor） | 场 1 增加 PUT/PATCH 405；场 4 增加 `POST /sessions` 非法 body；场 6 改为带 Bearer 且不回落 index；场 9 扩到 `test_cli_host*` / `test_event_*` / `test_session_stream*` / `test_host_*`（已核对四个 glob 实际覆盖 `test_cli_host_static.py`、`test_cli_host_artifacts.py`、`test_host_slow_consumer.py` 等）。仅漏 `/artifacts` 与 `/artifacts/` 两行固定 404（N4）。 |
| M5 壳 fail-loud 条款 | **CLOSED** | 已从 `host-protocol` 规格移出：`spec.md:14`、`design.md:56` 只写「宿主报告、不协商」，客户端义务归壳规格/PRD R1；契约「不验什么」同步。 |
| M6 判据独立性 | **CLOSED** | proposal 人裁项 10、design §1/§3、spec「冻结面的变更流程」、契约判据 1 都要求测试清单**独立硬编码**，不从实现/规格派生。 |
| M7 加法与「恰为」张力 | **CLOSED** | `design.md:57-58` 写明追加时同步更新冻结判据；spec「冻结面的变更流程」要求先改规格与判据。 |
| M8 design/spec 重复 | **CLOSED** | `design.md:5` 声明 design 表是导读、冲突以规格为准、不复制正文。 |
| M9 UAT 场 0 夹具 | **CLOSED** | `uat.md:12-13` 已 `mkdir -p "$work/ws" "$work/sessions"`，`:21` 有清理/停止步骤；CLI flag 与模块入口已核对存在（`main.py:261-274`、文件末尾 `__main__`）。 |
| M10 UAT `{id}` 写成 32hex | **CLOSED** | 场 1/6 均写 `000…0`（32 位），避免 `_guard` 的 400（`host.py:454-456`）。 |
| M11 ADR 格式 | **OPEN（非阻塞）** | `docs/adr/0060-freeze-host-protocol-v1.md:3` 仍是超过 1–3 句的长段，且无 `Status` frontmatter；与 0059 的既有风格一致，但不符合 ADR-FORMAT。 |
| M12 DSH 对齐 | **CLOSED** | proposal `:20-25` 改锚一手 commit `da0d984…`、`packages/sdk/protocol/README.md`，方法/通知清单与 `host-protocol-freeze-dsh-review.md` 的一手核对一致，「形状 simplified、版本纪律是 mini 自定增强」也已写明。仅引用未带完整 URL（小瑕疵）。 |
| M13 版本规则交叠 | **CLOSED** | proposal §2、design §4、spec line 38、契约 §版本规则都写了「同时新增端点与新 durable 事件类型时，只要含新 durable 类型就按破坏性处理」。 |
| M14 proposal 措辞 | **CLOSED** | `proposal.md:16` 改为「不新增/删除端点、帧、错误码；若判据暴露实现与既有规格不一致，按既有规格修实现并记账」，与「不动运行时」不再冲突。 |

---

## 三、新增问题

### B6（Blocker，新）：401 规则没有给 OPTIONS 留例外，规格冻结了一句假命题

- **位置**：`specs/host-protocol/spec.md:10` 末句；`design.md:36` 末句；`verification-contract.md:12`（行为 2）；`spec.md:26-29` 的 Scenario「鉴权先于路由」；对照 `uat.md:35-38` 场 3。
- **事实**：实现里 `OPTIONS` 在 `_guard` 中于鉴权之前直接返回 204（`host.py:442-444`），所以 `OPTIONS /protocol`（无 Bearer）是 204，不是 401。但三处文档都写「无 Bearer 的非 `/health`、非静态请求是 401，与路径是否存在无关」，且 spec 的 Scenario 写「不带 Bearer 请求 `GET /sessions` 或**任意未列路径**都是 401」——`OPTIONS /protocol` 正是未列路径，返回 204。
- **后果**：冻结规格自相矛盾（同一 bullet 里先说 OPTIONS 一律 204，后说无 Bearer 一律 401）。判据 2 只测 `GET`，UAT 场 2 也只测 `GET`，所以这条假命题不会被门禁发现；这正是第一轮 B3 那类「冻结假命题」的残留。
- **修法**：把 401 规则限定为「除 `OPTIONS` 外的请求」，Scenario 改写为「不带 Bearer 的 `GET /sessions` 或不带 Bearer 的未列 **GET** 路径」；contract 行为 2 同步加「非 OPTIONS」。判据 2 可保持 GET 探针，或显式写明 OPTIONS 由行为 3 单独判。

### N1（Major，新）：版本规则「对读清单」三处不一致，spec 不在判据/UAT 的读单里

- **位置**：`verification-contract.md:17`（行为 7 说「规格、design、ADR 三处」+ 本 contract）、`:30`（判据行只列 `proposal.md` §2、`design.md` §4、ADR）、`uat.md:60-63`（场 8 只列 proposal/design/ADR）；对照 `proposal.md:11`（声明「proposal / design / ADR / 规格四处逐字一致」）。
- **后果**：行为 7 自己说要读「规格」，判据行和 UAT 却跳过 `host-protocol/spec.md` 的「协议版本策略」；契约自己的 §版本规则也只被行为句括号提到。执行者按判据行做，就漏掉五处中的两处（spec 与 contract）。另 proposal 写「逐字一致」，ADR 实际是压缩改写，不能按字面成立。
- **修法**：统一成「proposal §2 / design §4 / ADR 0060 / spec「协议版本策略」/ contract §版本规则」五处对读（或至少四处 + contract），行为句、判据行、UAT 场 8 用同一份清单；把「逐字一致」改成「逐句/语义一致（ADR 为压缩版）」。

### N2（Major，新）：坏法 10 的射杀关系与判据 1 的探针不一致，安全类变异可能存活

- **位置**：`verification-contract.md:50`（坏法 10 声称「判据 1 用**带日志的会话**与 `text/plain` 形状杀」）、`:24`（判据 1 实际用「32 位**不存在**的 id」）、`design.md:64,69`（同样用不存在的 32hex id，且写「不含日志内容」）。
- **事实**：用不存在的会话 id 探测 `/sessions/{id}/log`，route-missing 是 404 `text/plain`；若有人新增一个按路径读日志的入口，对不存在的文件返回 404 `text/plain` 或空正文，判据 1 仍会绿。要杀死它，必须对**真实存在且已有日志**的会话请求 `/log`，断言 404 `text/plain` 且正文不含日志内容。
- **后果**：这是「不提供原始日志下载」安全不变量（`host-api/spec.md:602-614`）的直接保护；按现文，apply 的临时变异取证拿不到声称的红证，收尾变异轮可能暴露为存活变异。
- **修法**：判据 1 增加一条探针：`POST /sessions` 建一个 mock 会话并写至少一条日志，`GET /sessions/{real_id}/log`（带 Bearer）断言 404、`text/plain`、不含该日志任一行的内容；UAT 场 6 同步增加这一真实会话探针（或在场 4 建会话后追加）。

### Minor（新）

1. **N3（tasks ↔ 判据非 1:1）**：task 1.4 一条覆盖判据 2/3/4，且漏了判据 4 的 `GET /sessions`、`GET /commands` 200；task 1.5 覆盖判据 5/6；判据 7/8 没有对应 task；task 1.7 指向 UAT 场 7（端点三方对读），不是契约判据 7（版本规则对读）。建议每行标明对应判据编号，或把判据 7/8 挂到 2.2/2.3。
2. **N4（UAT 漏两行固定 404）**：场 1 未探 `GET /sessions/{id}/artifacts` 与 `/artifacts/`，而 spec line 9 与 design `:31` 冻结了它们的固定 404 `ARTIFACT_NOT_FOUND`。建议场 1 增加两行；同时把行为 1 的「每个（方法, 路径）都存在」限定为「除静态资源（启用时）外」，否则与「不验静态成功路径」冲突。
3. **N5（坏法 3 的射杀来源写错）**：坏法 3 声称成功码改动由「既有回归 + 本 change 端点探针共同暴露」，但新判据不钉任何成功码；实际只有既有回归（如 `test_cli_host.py:606-607,2153`）会杀。建议删掉「本 change 的端点探针」，或明确本 change 不冻结成功码。
4. **N6（HEAD 措辞）**：spec line 10 的「已注册路径的错方法（非 OPTIONS/HEAD）SHALL 是 405」容易被读成「HEAD 永远不会 405」；对 POST-only 路径发 HEAD 实际是 405。建议改成「错方法**探测**只用 PUT/PATCH，HEAD 不参与探测」。
5. **N7（host-api 仍写单值映射）**：`host-api/spec.md:311` 的「SESSION_BUSY 409」与新 spec 的双映射并存；ADR 的 Known exceptions 不是规范文本。建议在 `host-api` MODIFIED delta 里补一句例外（或在 host-api 该条注明「SESSION_BUSY 见 host-protocol」），否则两份规范继续互相否定。
6. **N8（空正文例外表述）**：spec line 10 的「静态与工件的 404/405 空正文例外」与 design `:52` 的「静态资源 404 / 405」都不精确：`host-api` 只把**静态 404** 和**静态/工件 405** 定义为空正文，工件 404 是 JSON `ARTIFACT_NOT_FOUND`。建议照 `host-api/spec.md:311,403` 逐项写。
7. **N9（ADR 格式，承接 M11）**：0060 首段超长、无 `Status`；不阻塞但未闭合。
8. **N10（先红的取证步骤）**：临时变异取红可执行，但 tasks 1.3 / design `:73` 未写「还原后确认 `git status` 干净、重跑基线」；AGENTS.md 的变异纪律要求这一步，建议补一句，避免把临时变异误提交。

---

## 四、事实抽查（design §2.1 / §2.3 与实现、既有规格）

### 4.1 成功码

| 行 | design 声明 | 实现/规格 | 结论 |
|---|---|---|---|
| `:16` | GET/HEAD `/health` 200（免 Bearer） | `host.py:447,472-480` | ✓ |
| `:17` | GET/HEAD `/sessions` 200 | `host.py:369,563-568` | ✓ |
| `:18` | POST `/sessions` 201 | `host.py:371,586-589` | ✓ |
| `:19` | GET/HEAD `/sessions/{id}` 200 | `host.py:372,591-600` | ✓ |
| `:20` | DELETE `/sessions/{id}` **200** | `host.py:695-703`；`host-api/spec.md:204` | ✓（第一轮 M1 已修） |
| `:21` | POST `/messages` 202 | `host.py:652-677` | ✓ |
| `:22` | POST `/commands` **200 / 202** | `host.py:632-650`；`host-api/spec.md:536` | ✓（第一轮 M1 已修） |
| `:23` | POST `/cancel` 202 / 200 | `host.py:679-686` | ✓ |
| `:24` | POST `/resume` 200 | `host.py:688-693` | ✓ |
| `:25-26` | POST approvals / questions 200 | `host.py:705-720,737-752` | ✓ |
| `:27` | GET projections 200 | `host.py:722-735` | ✓ |
| `:28-29` | GET events / history/events 200 | `host.py:773-943` | ✓ |
| `:30` | GET artifacts/{path} 200 | `host.py:526-561` | ✓ |
| `:31` | GET artifacts、artifacts/ 固定 404 `ARTIFACT_NOT_FOUND` | `host.py:389-390,511-512` | ✓ |
| `:32` | GET `/commands` 200 | `host.py:370,602-617` | ✓ |
| `:33` | 静态启用 200 / 缺失空正文 404 | `host.py:482-500`；`host-api/spec.md:323-326` | ✓ |
| `:34` | OPTIONS 任意路径 204 | `host.py:442-444` | ✓ |

### 4.2 方法口径

- **route-missing 404**：`GET /protocol`、`GET /sessions/{32hex}/log`（带 Bearer）走 aiohttp 默认 404，正文 `404: Not Found`、`text/plain`、无 JSON 信封；本机 aiohttp 3.14.1 实测一致（且中间件确实先于路由解析执行，因此「未列路径不带 Bearer 是 401」成立）。
- **错方法 405**：`PUT/PATCH` 已注册 GET 路由返回 405，`Allow: GET,HEAD`（实测一致）；静态/工件路径由 `_guard` 捕获并返回空正文 405（`host.py:461-467`）。
- **HEAD**：`add_get` 默认 `allow_head=True`，所有 GET 路由接受 HEAD；`HEAD /sessions` 200。**但** HEAD 在 POST-only 路由上是 405，spec 的「非 OPTIONS/HEAD」措辞需要按 N6 收窄。
- **唯一不符**：401 规则未排除 OPTIONS（B6）。

### 4.3 SESSION_BUSY 双映射

- DELETE 轮进行中：`_FAILURE_TABLE["SESSION_BUSY"] = (409, ...)`（`host.py:251`），`test_cli_host.py:1604-1615,2143-2144` 断言 409。
- `/messages` 队列满：`host.py:666-668` 显式返回 `429 SESSION_BUSY`，注释也写明「spec 的 `/messages` 场景写死 429」；`test_cli_host.py:209-210,2225-2226` 断言 429。
- 结论：design §2.3、spec line 12、ADR Known exceptions 与**实现**一致；与既有 `host-api/spec.md:311` 的「固定对应」相抵（N7，属人裁范围内已记账的例外）。

---

## 五、其余专项核对

### 5.1 目标句是否收窄到判据覆盖范围

基本是：「端点/方法 + route-missing/鉴权形状 + `/health` 形状 + capabilities」都有对应判据；成功码与逐条帧/错误码已明确移出冻结面（design 表是导读，判据不钉）。唯一未闭合的是行为 7 的读单（N1）与 B6 的 401 假命题。

### 5.2 tasks 1.3–1.7 与 contract 判据 1:1

**不是 1:1**：1.3↔判据 1；1.4↔判据 2/3/4（且漏判据 4 的两个 200）；1.5↔判据 5/6；1.6 不对应判据；1.7 指向 UAT 场 7 而非判据 7；判据 7/8 无 task 行。见 N3。

### 5.3 UAT 场 1–9 是否覆盖全部可观察行为

行为 1→场 1/6、2→场 2、3→场 3、4→场 4、5/6→场 5、7→场 8、8→场 9，覆盖齐。缺口：场 1 漏 `/artifacts` 与 `/artifacts/` 两行固定 404（N4）；静态启用成功路径已明确不验。

### 5.4 「先红」改为临时变异取证是否可执行

可执行：判据落盘即绿，apply 时用删路由 / 改 DELETE 状态 / 改 `protocol` 类型等临时变异取红。前提是补上「还原 + `git status` + 重跑基线」步骤（N10）；坏法 10 的取红按现探针拿不到（N2）。

---

## 六、必须人裁的点

1. **B6 措辞修正**：给 401 规则加「除 OPTIONS 外」，并改 spec Scenario 与契约行为 2；属规范正确性修正，不需新设计，但会动规格/判据文字。
2. **N1 对读清单**：五处对读（proposal/design/ADR/spec/contract）还是四处；「逐字一致」是否改成「逐句/语义一致（ADR 为压缩版）」。
3. **N2 安全探针**：是否在判据 1 / UAT 场 6 增加「真实有日志会话的 `/log` 探针」；这是判据变更，按 §0.4 需人裁后进 apply。
4. **N7 host-api 例外**：是否在 `host-api` MODIFIED delta 里补 SESSION_BUSY 双映射例外，还是维持「只在 ADR 记已知例外」。
5. **M11 ADR 格式**：是否按 ADR-FORMAT 压缩到 1–3 句并补 `Status`，还是接受与 0059 一致的现状（非阻塞）。
6. **流程**：按 `docs/process/devops-loop.md` §0.4，这是第二轮仍 GAPS，应升级人裁，不再开第三轮自动复核。

---

## 七、结论

**GAPS。** 第一轮的事实性错误（成功码、静态 404、404/405 判别、SESSION_BUSY、壳 fail-loud、DSH 一手对齐）基本修净；剩余问题集中在「文字与判据的最后一公里」：新引入的 B6 让规格在同一段里同时主张「OPTIONS 一律 204」和「无 Bearer 一律 401」；N1 让版本规则的对读清单在契约与 UAT 之间自相矛盾；N2 让安全类坏法 10 的射杀关系落空。三者都是小改，但都在 apply 之前必须定稿；建议按 §0.4 升级人裁后一次性改完。
