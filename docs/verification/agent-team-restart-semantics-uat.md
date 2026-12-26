# agent-team-restart-semantics：UAT（独立代理跑与判决）

**日期**：2026-12-21（propose 时立骨架；ADR-0025 / ADR-0050）。**执行与判决**：2026-12-21 由独立验收代理完成（Team Agent ID `agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8`，非实现者）；同日按 `bebb3a1` 的补判据复判一次（见文末「复判」段）。

执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。本 change 全部场次都可由独立代理用 HTTP / pytest 代跑，不需要人专场。

## 环境

- 分支 `change/agent-team-restart-semantics`（基线 `exp/agent-team-0.1.5@7cf9069`）。**树在验收过程中移动过**：开始验收时 HEAD 是 `f027500`，验收中途（23:32:32）出现了新提交 `7627255`（只改 `tests/test_team_restart_semantics.py` 的夹具竞态与 `-real-endpoint` / `-mutation` / `tasks.md`），因此本表所有判决以 **`7627255` + 工作区落盘**为准，并且在 HEAD 移动**之后**重跑了本 change 判据与四道快速门禁。
- 判决时 `git status --short` 只有两项：`M docs/verification/agent-team-restart-semantics-uat.md`（即本文件，我写）与 `M openspec/changes/agent-team-restart-semantics/specs/subagent-delegation/spec.md`（**非我所改**、未提交的措辞修订，见判词「缺口 5」）。`src` / `tests` 无未提交改动。
- 全量那一次的起跑时刻（≈23:32:26）晚于判据文件的最后修改（23:32:14），即覆盖的是最终版判据文件；`src` 自 `f027500` 起未再变。
- 跑法：`uv run --frozen pytest tests/test_team_restart_semantics.py -q`；需要独立复核时按场次手搓 `HostServer` + `TestClient`。
- 观察表只填实际观察到的值，不填期望值。
- 独立探针：`/tmp/uat_restart.py`（U1–U5 主探针，含两成员场景）、`/tmp/uat_restart2.py`（重启前后日志字节、`/resume` 零写盘、两成员条目补测）。两者都只用仓内既有 helper（`tests/test_team_messaging.py::_lead/_drain`、`tests/tool_harness.py::dispatch_call`），不入库。

## 场次与观察表

| 场 | 场景 | 操作 | 观察值（执行者填） | 原始证据（命令 → 原始输出） | 判决 |
|---|---|---|---|---|---|
| U1 | 重启后成员条目形状 | 建根 + 1 成员跑完 → 新 `HostState` → `GET /sessions` | `status="ended"`；`parent_session_id` = 根 id；`depth=1`；`parent_tool_call_id="c1"`（与建立时一致）；成员条目键集合 = 根条目键集合 = 10 键 `{session_id,title,status,workspace,created_at,last_seq,turns,parent_session_id,depth,parent_tool_call_id}`；重启前后成员日志字节逐字节相等；两成员场景（scout + probe）两条条目均 `ended` / `depth=1` / 父链保留 / 同样十键| `uv run --frozen pytest tests/test_team_restart_semantics.py -q` → `5 passed in 1.61s`（A1 十键 + 父链断言）；`uv run --frozen python /tmp/uat_restart.py` → exit 0，打印两成员条目 `ended/depth=1/parent 保留/keys=10`；`git show f027500 -- src/` → 仅 docstring/注释，无语句变化 | PASS |
| U2 | 重启后 roster 与寻址 | 同上 → `GET /sessions/{root}` / `list_agents` / `send_message(to=旧名)` | `roster_of(restarted, root) == []`（2 成员场景亦为 0）；`GET /sessions/{root}` 200，正文十键、**无 `roster` 字段**（读面本身不含 roster）；复活根的 `list_agents` = `{"agents": [], "max_members": 8}`，`8 == MAX_MEMBERS`；`send_message(to="scout")` / `(to="scout1")` / `(to=<旧成员 id>)` 结果词均为 `TEAM_TARGET_UNKNOWN`；`restarted.children == {}`、`len(restarted.inboxes) == 0`；重启前后成员日志逐字节相等（复判：`bebb3a1` 起由 A2 断言钉住）| `uv run --frozen pytest tests/test_team_restart_semantics.py -q` → `5 passed in 1.61s`（A2：`roster_of == []`、`{"agents": [], "max_members": 8}`、`TEAM_TARGET_UNKNOWN`、`read_bytes() == before_restart`）；`uv run --frozen python /tmp/uat_restart.py` → exit 0，`roster=0`、`list_agents={"agents":[],"max_members":8}`、三种寻址均 `TEAM_TARGET_UNKNOWN`；`uv run --frozen python /tmp/uat_restart2.py` → exit 0，`children={}`、`inboxes=0` | PASS |
| U3 | 取消面 | 同上 → `POST /sessions/{member}/cancel` | `200`，正文 `{"cancelled": false}`；成员日志 sha256 前后相等（零写入）；代码侧同口径分支见 `src/mini_harness/cli/host.py:911-915`（索引命中且 `parent_session_id` 非空 → 200）；复判：`bebb3a1` 起由 A4 的「取消前后字节相等」钉住零写入| `uv run --frozen pytest tests/test_team_restart_semantics.py -q` → `5 passed in 1.61s`（A4：`status == 200` + `{"cancelled": false}` + `read_bytes() == before_cancel`）；`uv run --frozen python /tmp/uat_restart.py` → exit 0，`cancel=200 {"cancelled": false}`、日志 `sha256` 前后一致；`sed -n '905,920p' src/mini_harness/cli/host.py` → 该分支在 `:911-915` | PASS |
| U4 | 恢复面 | 同上 → `POST /sessions/{member}/resume` → `POST /messages` | 未恢复时 `POST /messages` = `404 SESSION_NOT_FOUND`；`/resume` = `200`，视图 `status="idle"`、`depth=0`、`parent_session_id=null`、`parent_tool_call_id=null`，键集合仍十键；恢复后 `GET` 同一条 = `idle` / `depth=0` / 父链 `null`；恢复后 `POST /messages` = `202`（`turn_id="s2"`，续写同一份日志：记录 9 → 20 条）；`/resume` 本身零写盘（sha256 相等）；恢复后的**成员** `send_message(to="lead")` 与 `(to=<旧根 id>)` 均 `TEAM_TARGET_UNKNOWN`，旧根 roster 仍 0，日志里 `session/start` 的 `parent_session_id` 只有原来那一条、无新 `team/*` 事件；复判：`bebb3a1` 起由 A4 的「成员侧 `send_message` = `TEAM_TARGET_UNKNOWN`、旧根 roster 仍空、无新 `parent_session_id`、`/resume` 零写盘」钉住| `uv run --frozen pytest tests/test_team_restart_semantics.py -q` → `5 passed in 1.61s`（A4：`404` → `200 idle/0/null` → `GET` 复读 `0/null/null` → `202`、`/resume` 前后 `read_bytes()` 相等、`send_message(to=root_id)` = `TEAM_TARGET_UNKNOWN`、`roster_of(root) == []`、非 `session/start` 记录无 `parent_session_id`）；`uv run --frozen python /tmp/uat_restart.py` → exit 0，`turn_id="s2"`、记录 9 → 20 | PASS |
| U5 | 硬杀 | 截掉成员日志末条 `session/end` → 新 `HostState` → 列表 / `GET` / `cancel` | 不在 `GET /sessions`（列表只剩根）；`GET /sessions/{member}` = `404`、`error.code="SESSION_NOT_FOUND"`；`POST /cancel` = `404` 同 code；`POST /resume` = `404` 同 code（复判：`bebb3a1` 起 A3 直接断言 `resume` 的 404 与 code；上一轮由我手工补测）| `uv run --frozen pytest tests/test_team_restart_semantics.py -q` → `5 passed in 1.61s`（A3：`GET` / `cancel` / `resume` 三个 `404` + `SESSION_NOT_FOUND`）；`uv run --frozen python /tmp/uat_restart.py` → exit 0，列表只剩根、三项均 `404 SESSION_NOT_FOUND` | PASS |
| U6 | 不回归 | 四道门禁与 `openspec validate … --strict` | 本 change 判据在 `7627255` 上重跑 `5 passed in 1.61s`；`ruff format --check` exit 0（`171 files already formatted`）；`ruff check` exit 0（`All checks passed!`）；`mypy --strict src` exit 0（`no issues found in 62 source files`）；全量 `coverage run -m pytest -q` → `1672 passed, 29 skipped in 796.84s`，`coverage combine` → `Combined 396 files, skipped 202`，`coverage report --fail-under=94` exit 0，`TOTAL 9372 528 94.37%`；`openspec validate agent-team-restart-semantics --strict` exit 0（`Change 'agent-team-restart-semantics' is valid`）| `uv run --frozen ruff format --check src tests` → exit 0（`171 files already formatted`）；`uv run --frozen ruff check src tests` → exit 0（`All checks passed!`）；`uv run --frozen mypy --strict src` → exit 0（`no issues found in 62 source files`）；`uv run --frozen coverage erase && uv run --frozen coverage run -m pytest -q && uv run --frozen coverage combine && uv run --frozen coverage report --fail-under=94 --show-missing` → `1672 passed, 29 skipped in 796.84s`、`Combined 396 files, skipped 202`、`TOTAL 9372 528 94.37%`，exit 0；`uv run --frozen openspec validate agent-team-restart-semantics --strict` → exit 0（`Change 'agent-team-restart-semantics' is valid`）；复判 HEAD `331e4de` 重跑 → `5 passed in 0.77s`、ruff/mypy/openspec 均 exit 0（171 files / 62 files） | PASS |

**PWF 的含义**：行为与规格一致（我已独立复现），但 `tests/test_team_restart_semantics.py` 没有把该场对应的规格 Scenario 钉住——见下「判据 ↔ 规格覆盖缺口」。这是判据短板，不是行为缺陷；是否在归档前补一条断言由人裁（改判据属需人裁项）。

> **2026-12-21 复判**：实现者按上表指出的四条缺口补了断言（`bebb3a1`，其后 `331e4de` 为纯文档）。复判认定四条缺口已真正关闭，**U2 / U3 / U4 / U5 改判 PASS**，细节见下「复判（2026-12-21，HEAD `331e4de`）」。下表与「判据 ↔ 规格覆盖缺口」保留为上一轮（`f027500` / `7627255`）的原始记录。

## 判词

**独立性声明**：执行者与判决者均为独立于实现者的代理；下列观察值全部由我在本机重跑命令与会话获得，未采用实现者 `-real-endpoint.md` / `-mutation.md` 的结论。

### 逐场判据依据（上一轮，HEAD `7627255`；下面 U2–U5 的 PWF 已在复判中关闭）

- **U1 PASS**：`GET /sessions` 里成员条目是 `ended` + 父链三键（`parent_session_id`/`depth=1`/`parent_tool_call_id="c1"`），键集合与根条目**完全相同且恰为十键**（不多 `name`/`preset`/`roster`）；两个成员同时存在时同样成立（spec「重启后 roster 为空」场景写的是 2 成员，判据只用 1 个，我用 2 个补跑）。判据 `test_a_restarted_member_entry_keeps_its_parent_chain` 与 `specs/session-resume`、`specs/subagent-delegation` 的条目形状条款一一对应。
- **U2 PWF**：`roster_of == []`、复活根的 `list_agents` 为 `{"agents": [], "max_members": 8}`、三种寻址（旧名 ×2、旧 id）都是 `TEAM_TARGET_UNKNOWN`，活表与 Inbox 重启后为 `{}` / 0 个，与 `specs/subagent-delegation` 一致。缺口：该 spec 的 Scenario「重启不改成员日志」（重启前后逐条相等）在判据里没有对应断言——`test_the_restart_surface_does_not_drift_in_shape` 只在重启**后**读一次日志、核事件类型在词表内且无 `team/*`；我用「重启前后日志字节相等」补测通过。
- **U3 PWF**：`POST /cancel` 对索引里带父链的已收尾成员回 `200 {"cancelled": false}`，与 `GET` 的 200 同口径，符合 `specs/host-api` 的主条款与「不是 404」的 MUST NOT。缺口：该 spec 的 Scenario 还要求「该会话的日志零写入」，判据只断了状态码与正文；我用 sha256 前后相等补测通过。
- **U4 PWF**：`/resume` 200 + `idle`/`depth=0`/父链 `null`、`GET` 前后从 `depth=1(ended)` 变 `depth=0(idle)`、`/messages` 从 404 到 202，三处与 `specs/session-resume` 的两个 Scenario 逐字对上；`/resume` 零写盘、新轮续写同一份日志。缺口：同一 spec 的 Scenario「恢复不重建 Lead」（让**恢复出来的成员**跑新一轮后：旧根 roster 里没有它、它对旧根/旧队友的 `send_message` 是 `TEAM_TARGET_UNKNOWN`、日志无新 `parent_session_id`）在判据里没有对应断言——`test_a_finished_member_cancels_as_not_running_and_resumes_as_a_root` 只到 `/messages` 202 就结束，`send_message` 那半条测的是复活**根**的（A2）。我补跑：成员侧 `send_message` 两个目标都 `TEAM_TARGET_UNKNOWN`，旧根 roster 仍为 0，`session/start` 的 `parent_session_id` 未新增，无 `team/*` 事件。
- **U5 PWF**：硬杀后不可见、`GET`/`cancel` 都是 `404 SESSION_NOT_FOUND`。缺口：`specs/session-resume` 的「硬杀成员不进索引」Scenario 要求 `POST /resume` 也是 `404 SESSION_NOT_FOUND`，而 A3 只钉了 `GET` 与 `cancel`；我补测 `resume` = 404 同 code（实现正确）。
- **U6 PASS**：四道门禁 + 规格校验全部退出码 0，覆盖率 `TOTAL 94.37%` ≥ 地板 94。注意：任务给的报告命令里的 `--show-total` 在 coverage 7.16.2 里不是合法选项（`no such option: --show-total`，原样执行会在最后一步 exit 1），我按 `AGENTS.md` 的 `--show-missing` 跑；这是 UAT 命令本身的笔误，不影响结论。另外实现者提交信息记的是 `TOTAL 94.34%`，我这次实测 `94.37%`（同一份代码、两次运行的覆盖差异，量级可忽略）。

### 判据 ↔ 规格覆盖缺口（PWF 的依据，共 4 条 + 2 条措辞；上一轮记录）

> 关闭状态（2026-12-21 复判）：1–4 已由 `bebb3a1` 补判据关闭；5 已随同一提交改 `specs/subagent-delegation` 与 design §3.1 的措辞；6 仍成立但不阻断（断言信息量偏低，非缺口）。

1. `specs/subagent-delegation`「重启不改成员日志」：无判据（只有单侧读日志 + 事件类型在词表内）。补测：字节相等。
2. `specs/host-api`「该会话的日志零写入」：A4 未断日志。补测：sha256 相等。
3. `specs/session-resume`「恢复不重建 Lead」的成员侧断言（`send_message` / roster / 无新 `parent_session_id`）：无判据。补测：全部通过。
4. `specs/session-resume`「硬杀成员不进索引」里的 `POST /resume` 404：A3 未测。补测：404 `SESSION_NOT_FOUND`。
5. 措辞：`specs/subagent-delegation` 与 design §3.1 写「`GET /sessions/{root}` 的 roster 为空」，但读面十键里**没有 `roster` 字段**，这条只能经 `roster_of()` / `list_agents` 观察。判决时工作区里已有一处**非我所作、未提交**的修订（把该句改成「宿主对根会话的 roster 查询（`roster_of` 与 `list_agents`）SHALL 为空」，Scenario 的 WHEN 也从「查询 `GET /sessions/{root}`」改成「查询该根会话的 roster，并 `GET /sessions` 读列表」），方向与我的观察一致；我按落盘实况核过，行为无偏。**复判补记**：`bebb3a1` 已把 design §3.1 的那一行一并改成「根会话的 roster 查询（`roster_of` / `list_agents`）」，本条关闭。
6. 措辞/强度：A2 里 `roster_of(restarted, root_id) == []` 与 `restarted.children == {}` 是同一条事实的两种说法（结构上必然同时成立），真正能杀「从日志重建 roster」变异的是 `children == {}` 那一条；不影响结论，仅提示该断言的信息量偏低。

### 我跑过的命令（本机、`uv run --frozen`）

```
pytest tests/test_team_restart_semantics.py -q                  → 5 passed in 0.85s（`f027500` 落盘）
pytest tests/test_team_restart_semantics.py -q                  → 5 passed in 1.61s（`7627255` 上重跑）
python /tmp/uat_restart.py                                      → 见观察表（U1–U5 全量探针，exit 0）
python /tmp/uat_restart2.py                                     → 两成员条目 / resume 零写盘 / roster 0，exit 0
ruff format --check src tests                                   → exit 0（171 files already formatted）
ruff check src tests                                            → exit 0（All checks passed!）
mypy --strict src                                               → exit 0（62 source files）
coverage erase && coverage run -m pytest -q && coverage combine → 1672 passed, 29 skipped in 796.84s；Combined 396 files
coverage report --fail-under=94 --show-missing                  → exit 0，TOTAL 9372 528 94.37%
openspec validate agent-team-restart-semantics --strict         → exit 0（`7627255` + 未提交 spec 修订上重跑）
```

### 与实现者叙述的差异

- design §4 写「`tests/test_team_restart_semantics.py` 新 | A1–A6 六组判据」，实际只有 A1 / A2 / A3 / A4 / A6 五组（A5 缺号），且上述 4 条 Scenario 没有被判据直接钉住；行为本身没有偏差，我用独立探针逐条补过。
- 实现者在 design §1 声明「行为零改动」，我核对 `git show f027500 -- src/`：`session/host.py` 的改动全是 docstring / 注释，无语句变化，一致。
- 真实端点证据 `/tmp/bl04-real.json` 我读过（成员答「2」、恢复后 `resume_view` 三键为 `idle/0/null`、`cancel` 200 `{"cancelled": false}`），与我的 mock 探针同向；但 U3/U4 的 HTTP 判据是我自己重跑过的，不依赖该文件。
- 验收期间实现者又提交了 `7627255`（夹具竞态修复 + 证据文档），任务卡给的被测提交是 `f027500`。我在新 HEAD 上重跑了本 change 判据与四道快速门禁（均绿），全量那次的起跑时刻晚于判据文件最后修改，结论对新 HEAD 仍成立；但**验收对象与任务卡写的 `f027500` 已不一致**，请父级确认以 `7627255` 为准。

### 复判（2026-12-21，HEAD `331e4de`）

- **复判对象**：`bebb3a1`（补判据）与 `331e4de`（纯文档）。`git diff --stat f027500 HEAD -- src/` 为空——被测行为自 `f027500` 起一字未改，本轮变的只有判据与规格措辞，所以上一轮的行为观察值继续有效。
- **逐条核「断言 + 赋值点」（不是看字样）**：
  1. 缺口 1「重启不改成员日志」→ A2：`before_restart = log_path.read_bytes()` 取在 `_restart(state)`（即 `HostState.__init__` 重扫索引）**之前**，末尾在 `resume_session(root)` + `list_agents` + `send_message` 之后断言 `read_bytes() == before_restart`。会红：任何在扫描索引、复活根、工具调用路径上对该成员日志的 write/append（例如补写 `session/start`、或往索引条目回写）。**关闭**。
  2. 缺口 2「取消的日志零写入」→ A4：`before_cancel` 取在 `_restart` 之前，`POST /cancel` 回 200 与正文之后立刻断言字节相等；`cli/host.py::_cancel_session` 的「索引命中且带父链 → 200」分支只要插一条日志写或改 `last_seq` 就会红。**关闭**。
  3. 缺口 3「恢复不重建 Lead」→ A4 在 `/messages` 202 后 `_drain(handle)` 让成员真的跑完一轮，再断：`send_message(to=root_id)` 结果词 `TEAM_TARGET_UNKNOWN`（若 Lead/roster 从日志或 `session/start` 重建，旧根就可寻址 → 红）；`roster_of(restarted, root_id) == []`（若把复活的成员塞回 `children` → 红）；`[type].count("session/start") == 1` 且「非 `session/start` 记录里没有 `parent_session_id`」（若重装配补写 `session/start` 或把父链带进后续记录 → 红）。另加 `/resume` 前后字节相等断「零写盘」。**关闭**。
  4. 缺口 4「硬杀成员 `POST /resume` 404」→ A3 直接断言 `resume.status == 404` 且 `error.code == "SESSION_NOT_FOUND"`。若放宽 `_scan_session_index` 的尾部闭合口径让硬杀日志进索引，`resume_session` 会命中索引转重装配 → 200 → 红；若 `resume_session` 对索引命中改回错误码也会红。**关闭**。
- **命令与结果**（`uv run --frozen`，HEAD `331e4de`）：`pytest tests/test_team_restart_semantics.py -q` → `5 passed in 0.77s`；`ruff format --check src tests` exit 0（171 files）；`ruff check src tests` exit 0（All checks passed!）；`mypy --strict src` exit 0（62 files）；`openspec validate agent-team-restart-semantics --strict` exit 0。
- **残留缺口（2 条字面级，不改变 PASS）**：
  - `specs/subagent-delegation`「重启后 roster 为空」的 WHEN 仍写「根会话带 **2 个**已收尾成员」，而 A2 只建 1 个成员，因此「两条成员条目仍是 `ended`、父链三键不变」里的「两条」没有被判据覆盖。我用两成员探针（上一轮 `/tmp/uat_restart.py` / `/tmp/uat_restart2.py`）实测两条均 `ended` / `depth=1` / 父链保留 / 十键，行为一致；建议把 A2 夹具改成 2 成员，或把 spec 的 WHEN 改成 1 个。
  - `specs/session-resume`「恢复前父链仍在读面」的「恢复之后同一条 `GET` 返回根视图」：A4 用 `/resume` 的响应体代替再发一次 `GET`。两者都走同一个 `view()`，行为等价；但若出现「`GET` 路由优先读索引而不是活句柄」这类变异，这一步抓不到（A1 只看 `GET /sessions` 列表、A4 只看 `POST /resume` 的响应体）。上一轮我用 GET-after-resume 实测为 `idle` / `depth=0` / 父链 `null`。
- **结论**：四条缺口已**真的**被判据钉住（改坏对应实现会红），U2 / U3 / U4 / U5 由 PWF 改判 **PASS**；上面两条残留属字面级覆盖不足，建议顺手补，不构成行为缺陷，也不改变本轮判决。复判时 `git status --short` 只有本文件一行改动（`M docs/verification/agent-team-restart-semantics-uat.md`），`src` / `tests` / `openspec` 无未提交改动。

### 复现路径（FAIL/PWF 均可重跑）

- 判据文件：`uv run --frozen pytest tests/test_team_restart_semantics.py -q`。
- 缺口 1/2/3/4 的补测：`uv run --frozen python /tmp/uat_restart.py`（U1–U5）与 `uv run --frozen python /tmp/uat_restart2.py`（重启前后字节、`/resume` 零写盘、两成员）；两个脚本自建 `tempfile` 目录，不写仓内文件。
- 覆盖率：`coverage erase && coverage run -m pytest -q && coverage combine && coverage report --fail-under=94 --show-missing`（`--show-total` 不可用）。

**判决汇总（上一轮 `7627255`）**：U1 PASS、U2 PWF、U3 PWF、U4 PWF、U5 PWF、U6 PASS。行为层面无 FAIL；PWF 均为「判据未钉住规格 Scenario」的覆盖缺口，建议在归档前给 U2/U3/U4/U5 各补一条断言（约 20 行）后转 PASS。实现者已在 `bebb3a1` 照此补齐。

**最终判决（2026-12-21 复判，HEAD `331e4de`）**：**U1 PASS、U2 PASS、U3 PASS、U4 PASS、U5 PASS、U6 PASS**。U2–U5 由 PWF 改判 PASS（四条缺口已被真实断言关闭）；残留两条字面级覆盖不足（2 成员场景、GET-after-resume）已在「复判」段列出，不构成行为缺陷，建议顺手补但不阻塞归档。

## 不验什么

- 不验 UI / 壳（无改动）。
- 不验已收尾根会话的取消面（已知不一致，design §6）。
- 不验冷恢复与跨重启 roster 恢复（非目标）。
