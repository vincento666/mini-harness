# agent-team-cancel-propagation：UAT（独立代理跑与判决）

**日期**：2026-12-21（propose 时立骨架；ADR-0025 / ADR-0050）。**执行与判决**：独立验收代理（`agv2_dc7d3d02…`，2026-12-22 跑并判）——执行者与判决者都不是实现者。

执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。本 change 全部场次都可由独立代理用 HTTP / pytest 代跑，不需要人专场。

## 环境（执行者填实测值，不抄实现者叙述）

- 分支与 HEAD：`change/agent-team-cancel-propagation` @ `19fe76b`。判据与四道门禁的读取时刻 HEAD 是 `9912088`；`git diff --stat 9912088..19fe76b -- src tests` 为空、该提交只动 `openspec/changes/agent-team-cancel-propagation/{design,proposal,tasks}.md`，所以读数对 `19fe76b` 同样成立。基线 `exp/agent-team-0.1.5@e121807`。
- 改动范围实测：`git diff --stat e121807 -- src tests` → `src/mini_harness/session/host.py | 30 ++-`、`tests/test_team_cancel_propagation.py | 370 +++`（393 insertions / 7 deletions，2 文件），与白名单一致；`tools/**` / `loop/**` / `cli/host.py` 零改动。
- 工作区：UAT 开始时 `git status --short` 有 3 个未提交的 openspec 文档改动（`design.md` / `proposal.md` / `tasks.md`，+29 −27）；UAT 进行中由另一会话提交为 `19fe76b`（作者 `开发工程师`，只含这 3 个文件）；UAT 结束时 `git status --short` 为空。
- 跑法：`uv run --frozen pytest tests/test_team_cancel_propagation.py -q`；独立复核用本代理自写的探针 `/tmp/uat_bl05_probe.py`（未进仓库，按本次验收约束只许改本文件），原始观测另存 `/tmp/uat_bl05_u{1..5}.json`，并已随本轮产物导出到 `/trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/uat-bl05/`。
- 判据文件读数（原文）：`6 passed in 16.74s`，退出码 0（wall 17 s）。探针读数（原文）：`5 passed in 64.21s (0:01:04)`，退出码 0。
- 观察表只填实际观察到的值，不填期望值。

## 场次与观察表

| 场 | 场景 | 操作 | 原始证据（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 级联主判据 | 根在跑一轮 + 两名成员在跑 → `POST /sessions/{root}/cancel` | 取消前：两成员 `last_type=tool/call`、`last_seq=6`、`derive_member_status=running`、`cancel.is_set()=false`、无 `session/end`。响应 `202`，正文 `{"cancelled": true}`，**响应耗时 0.0016 s**；响应一返回两成员 `cancel.is_set()=true` 且仍无 `session/end`（末条仍是 `tool/call`）。两成员子日志末条 `session/end`，`stop_reason="ABORTED"`，距取消 **0.049 s**，而那条 6 s 慢命令**还剩 5.93 s**（按 `tool/call.ts` ↔ `session/end.ts` 计）。成员尾部事件：`tool/call → tool/result → tool/cancelled → error/abort → step/end → turn/end → session/end`。`children` 该根名下 **0** 条；`GET /sessions` 两条 `status="ended"`；根该轮 `turn/end.stop_reason="ABORTED"`；根 `status="idle"` | **PASS WITH FINDINGS**（判据短板，行为无缺陷：见判词 §1） |
| U2 | 根空闲不级联 | 根空闲 + 一名 `idle` 成员 → `POST /sessions/{root}/cancel` | 取消前根 `status="idle"`、成员 `status="idle"`、`last_seq=7`、日志 6991 B。响应 `200`，正文 `{"cancelled": false}`。**静默窗口 1.5 s、每 50 ms 采样共 30 次，0 次违规**：`last_seq` 恒为 7、仍 `idle`、`cancel.is_set()=false`、无 `session/end`、每次采样的日志字节与前像全等（6991 B → 6991 B）。成员仍在活登记表；末条仍是 `turn/end`（尾部 `model/response → step/end → turn/end`） | **PASS** |
| U3 | 别的根的成员不受牵连 | 两个根各带一名在跑成员，只取消根 A | 响应 `202 {"cancelled": true}`。紧接响应：A 成员 `cancel.is_set()=true`；B 成员 `cancel.is_set()=false`、`last_seq=6` 不变、日志字节全等、`derive_member_status="running"`、无 `session/end`。A 成员的 `session/end` 在取消后 **0.048 s** 内出现、`stop_reason="ABORTED"`，随后又跑 **1.0 s、20 次采样、0 次违规**：B 的 `last_seq` 仍 6、字节仍全等、无 `session/end`、取消位仍为假。形状对照：A 的取消路径 `session/end` 键集合 `["steps","stop_reason"]`，B 的 `team_stop` 路径键集合 `["steps","stop_reason"]`，**完全相同**（`team_stop` 那条的 `stop_reason` 也是 `ABORTED`） | **PASS** |
| U4 | 单目标打断不扩散 | 三名成员在跑，`interrupt_agent(to=<中间那个>)` | `interrupt_agent(to="beta")` 结果 `outcome="OK"`。紧接调用：目标 `cancel.is_set()=true`；`alpha` / `gamma` 均 `cancel.is_set()=false`、`last_seq` 与日志字节全等、`status="running"`、无 `session/end`。目标末条链（日志时间戳）：`tool/call` 09.2916 → `tool/result outcome="TOOL_CANCELLED"` 15.3381（距该调用 **6.047 s**，= 慢命令的自然时长）→ `tool/cancelled` → `error/abort detail="取消被置位"` → `step/end` → `turn/end` → `session/end`，`stop_reason="ABORTED"`；从置位到收尾实测 **6.054 s**。随后 1.0 s、20 次采样、0 次违规；活登记表剩 `alpha`、`gamma` | **PASS** |
| U5 | 退化路径（单元级） | `children` 有成员、`sessions` 无根句柄 → `stop_members(...)` | 造 2 个登记在 `ghost_root="f"*32` 名下的成员，`ghost_root not in state.sessions` 为真。`await asyncio.wait_for(stop_members(state, root_session_id=ghost_root), 1.0)` **未超时**、未抛异常，**实测耗时 0.0 s**（等待上限 `MEMBER_STOP_TIMEOUT_SECONDS = 30.0`）。两成员取消位都为真；`roster_of` 仍为 2 条（只置位、不摘条目） | **PASS** |
| U6 | 形状与不回归 | 四道门禁 + `openspec validate --strict` + 词表 | 门禁：`ruff format --check src tests` 退出码 0（`172 files already formatted`）；`ruff check src tests` 退出码 0（`All checks passed!`）；`mypy --strict src` 退出码 0（`Success: no issues found in 62 source files`）；`coverage report --fail-under=94` 退出码 0，`TOTAL 9376 条语句 / 530 未覆盖 / **94.35%**`（地板 94）。`openspec validate agent-team-cancel-propagation --strict` 退出码 0（`Change 'agent-team-cancel-propagation' is valid`）。形状：成员子日志 `seq` 为 `0..12` **连续无跳号**（13 条）；事件类型全集 `session/start, turn/start, step/start, context/assembled, model/request, model/response, tool/call, tool/result, tool/cancelled, error/abort, step/end, turn/end, session/end`，`is_known_type` 全为真、**无 `team/*`**；成员 `session/start` 键 = 根 23 键 + `delegated` / `depth` / `parent_session_id` / `parent_tool_call_id`；根 `session/start` 键集合与 `tests/test_team_restart_semantics.py::ROOT_START_KEYS` **完全相等**；`tool/cancelled` 在基线 `e121807:src/mini_harness/events/vocabulary.py:24` 已存在，非本 change 新造 | **PASS** |

**PWF 的含义**：行为与规格一致（独立复现过），但判据没有把该场对应的规格 Scenario 钉住——判据短板，不是行为缺陷。

## 判词

**总判：UAT 通过（5 PASS + 1 PASS WITH FINDINGS），无 BLOCKED、无 FAIL。** 六场都由本代理用自写探针（不调用仓库判据函数）独立复现，结论由探针自己的断言得出，非自述。

**§1 U1 判 PWF 的理由（判据短板，不是行为缺陷）。** `specs/host-api/spec.md` 的 Requirement 正文写着「端点 MUST NOT 等成员收尾才返回」，`specs/subagent-delegation/spec.md` 写着取消面「只置取消位（同步、不等待、不摘条目）」。行为我都独立测到了（响应 0.0016 s 返回、返回时两成员已置位且还没有 `session/end`、条目仍在活登记表），但 `tests/test_team_cancel_propagation.py` 的 C1 **没有任何时刻断言**：它只核 `202`、再轮询等 `session/end`，所以「级联改成等待」这一族的坏法在 C1 下不一定变红（把级联挪进一个会被等待的位置，C1 的断言仍全成立，只是变慢）。同理「取消面不摘条目」也没有判据：C1 只等条目最终归零，没有断言「返回时条目还在」。实现者的 `-mutation.md` 对此有一条自辩——`cancel_session` 一旦变成协程，`cli/host.py` 的 `if cancel_session(handle):` 永远为真且从不执行协程体，成员收不到信号，与 M1 同族——在**当前白名单**（不改 `cli/host.py`）下这个自辩成立；但判据短板本身是真实的：它钉的是「最终结果」而非「返回时刻」，一旦以后允许改端点映射，就没有判据拦得住。**不是行为缺陷**：本场行为与两份规格逐条一致。

**§2 U2 / U3 判 PASS。** U2 我在仓库判据的 0.5 s 之外单独跑了 1.5 s / 30 次采样的静默窗口，`last_seq`、`status`、取消位、`session/end`、日志字节五项全部无变化——「根空闲一个成员都没碰」成立；`200 {"cancelled": false}` 口径不变。U3 用 1.0 s / 20 次采样证明 B 侧在 A 收尾之后仍无动静，并用 `team_stop` 收尾 B 取的「非取消路径」`session/end` 与 A 的取消路径逐键对照，同为 `["steps","stop_reason"]`——design §3.4「同形、不新增字段」成立。

**§3 U4 判 PASS，但记一条与实现者叙述的差异。** 单目标语义没被动过：目标收尾、另两名零写入。差异在**时延**：目标从取消位置位到写出 `session/end` 用了 **6.054 s**，其中 `tool/result` 的时间戳（09.2916 → 15.3381）正好落在慢命令跑满的那一刻，`outcome` 仍是 `TOOL_CANCELLED`——即「取消位置位」不等于「成员当前工具调用立刻被打断」，该次调用是跑满之后才结算成取消的。作为对照，U1 里成员从取消到收尾只用 0.049 s（`tool/call` → `tool/result(TOOL_CANCELLED)` 相隔 65 ms）。两条路径（根级 `cancel_session` 级联 vs `interrupt_agent`/`cancel_child` 单目标）的受理点不同，而 `tools/**` 与进程收容本 change 未改动，故这个差异属既有行为、不在本 change 判据面内；它的实际含义是「取消后成员立刻停」不成立，C1 / C3 用 30 s 硬上限等收尾是必要的，不是凑数。

**§4 U5 / U6 判 PASS。** 退化路径实测 0.0 s 返回（上限 30 s）、两成员均置位、条目保留，与 `subagent-delegation` 的 Scenario 一致。门禁四道与 `openspec validate --strict` 原文读数见 U6；形状三项（`seq` 从 0 连续、词表内、无 `team/*`、根 `session/start` 23 键不变）由我的探针独立重算，与 C5 的结论一致。

**§5 判据 ↔ 规格覆盖缺口（本轮发现，供后续 change 处置，不建议在本 change 内改）。** ① 取消面的「不等待 / 不摘条目」（`host-api` 与 `subagent-delegation` 两份 delta 都写了）无判据；② `subagent-delegation` 的「MUST NOT 另写近似条件」靠 C1b 一条反例间接覆盖，可以接受；③ 其余 Scenario（根空闲不级联、别的根不受牵连、单目标不扩散、根句柄缺失只置位）都判据完备。

**§6 与实现者叙述的差异。** (a) 规模：实测 `src` 393 insertions / 7 deletions、2 文件，与 `proposal.md`「代码与测试合计 400 行、11 文件」一致（400 = 23+7+370）。(b) 判据文件 6 个用例、16.74 s 全绿，与 `tasks.md` 4.x 记录一致。(c) U4 的 6.054 s 时延实现者没有写进任何一份文档，是本轮新增观测。(d) 实现者 `tasks.md` 4.4（`code-review` 两轴 + `scripts/check-change.sh`）与 5.2（UAT）**仍未勾选**：5.2 可由本页关闭（实现者勾选），4.4 不属 UAT 判决范围但归档前必须补。

## Attention（交付前证据审计）

- **门禁读数（原文，退出码全 0）**：`ruff format --check src tests` → `172 files already formatted`；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`；`coverage report --fail-under=94` → `TOTAL 9376 530 94.35%`。（`.coverage` 为仓库内已有的合并数据，无 `.coverage.*` partial，故直接 `report`，未重跑全量；判据文件读数单独由 `pytest tests/test_team_cancel_propagation.py -q` 取得：`6 passed in 16.74s`。）
- **规格结构**：`openspec validate agent-team-cancel-propagation --strict` 通过；本代理未跑 `--all`（不在本次任务范围）。
- **真实端点**：`docs/verification/agent-team-cancel-propagation-real-endpoint.md` 在案（DeepSeek，`202` 后成员 `session/end ABORTED`）。UAT 不复跑真实端点（任务卡已把它列为 5.1 的独立证据），故本页不对其结论背书。
- **变异**：`-mutation.md` 记 7/7 全杀、存活 0，其中 M3 首轮存活后由 C2 的静默窗口补杀。我复核了 C2 的静默窗口确在代码里（0.5 s / 20 ms），并用 1.5 s 的更长窗口独立重跑，仍全绿——「补杀」不是放宽判据。
- **有没有为了让判据变绿而放宽 AC 措辞**：逐条对照 `verification-contract.md` 的 C1–C6 与两份 spec delta，字段、口径（`202 {"cancelled": true}` / `200 {"cancelled": false}`）、30 s 上限、`ABORTED` 词都没放宽。两处改动是**事实修正与加强**：C5 的「`seq` 从 1 连续」改成「从 0 连续」（实测 0..12，原措辞是错的），C2 由单次观测改成 0.5 s 静默窗口（加强）。**唯一实质缺口**是 U1 里的那条：取消面的「不等待 / 不摘条目」没有判据，属判据短板，已在本页 §1、§5 记明，留待后续 change 决定是否补。
- **工作区与合并范围**：UAT 期间另一个会话把 3 个 openspec 文档提交成 `19fe76b`（只含 `design.md` / `proposal.md` / `tasks.md`），`src` / `tests` 零改动；UAT 结束时 `git status --short` 为空。`tasks.md` 4.4 未勾选，归档/合入前仍需 `code-review` 两轴与 `scripts/check-change.sh`。
- **证据可复现性**：探针 `/tmp/uat_bl05_probe.py`（按本次约束不进仓库）+ 观测 `/tmp/uat_bl05_u{1..5}.json`，已复制到 `/trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/uat-bl05/`；本页所有数值都取自这两处产物，可逐条重放。
