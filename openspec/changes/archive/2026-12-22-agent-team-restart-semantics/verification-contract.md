# agent-team-restart-semantics：验证契约（任务契约卡）

**日期**：2026-12-21（propose 时立）。本页是实施契约，也是任务契约卡：apply 前由人审、apply 中逐条对照、收尾时逐条取证。

## 0. 目标与非目标

**一句话目标**：把「宿主重启后，已收尾的 Team 成员是什么」钉成一组判值判据，并写明同一条日志在取消面与恢复面上的口径——A 案：允许恢复成根会话，父链只作历史事实。

**非目标（逐条列为不可做）**：

1. 不加父会话守卫拒绝恢复（B 案，需新错误码，属 L3）；不新增任何错误码 / 结果词 / 事件类型。
2. 不改读面十键、不改 `_scan_session_index` 的尾部闭合口径、不改 `ChildEntry` / `roster_of`。
3. 不做 roster / Inbox 持久化（ADR-0071 / ADR-0072），不做冷恢复，不改 `protocol`（仍 `1`）。
4. 不碰 UI / 壳，不加 `capabilities.agent_team`，不改 `/messages` 的活句柄口径。
5. 不碰 `tools/**`、`loop/**`、`config/**`、`events/**`、`components.py`。

## 1. 可执行验收标准

| # | 判据（钉值） | 证据等级 |
|---|---|---|
| A1 | 成员收尾 → 新 `HostState` → `GET /sessions`：成员 `status=="ended"`、`parent_session_id==<root>`、`depth==1`、`parent_tool_call_id` 与建立时一致、键集合与根条目完全相同（十键） | 跑到（回归） |
| A2 | `GET /sessions/<root>` 的 roster 为空；`list_agents` = `{"agents": [], "max_members": 8}`；`send_message(to=<旧成员名>)` 结果词 `TEAM_TARGET_UNKNOWN`；重启前后成员日志逐字节相等 | 跑到（回归） |
| A3 | 成员日志末条不是 `session/end` → 重启后不在 `GET /sessions`；`GET` / `cancel` / `resume` 都是 404 `SESSION_NOT_FOUND` | 跑到（回归） |
| A4 | 取消面：`POST /cancel` **同时** `status==200` 且 `body=={"cancelled": false}`，前后日志零写入；恢复面：`POST /resume` 200、视图 `status=="idle"` 且父链三键为 `null`（`depth==0`）、恢复零写盘；未恢复前 `POST /messages` 404，恢复后 202；恢复后不重建 Lead（旧根 `send_message` → `TEAM_TARGET_UNKNOWN`、旧根 roster 空、日志无新 `parent_session_id`） | 跑到（本 change 主判据） |
| A5 | 四道门禁全绿：`ruff format --check` / `ruff check src tests` / `mypy --strict src` / `coverage report --fail-under=94`；`pytest -q` 全绿 | 跑到 |
| A6 | `session/start` payload 键集合 = 23 键字面量；`GET /health.capabilities` = 五键；重启夹具里的事件类型都在词表内、无 `team/*` 命名空间 | 跑到（形状防漂移） |

**反例（必须有判据、且能杀死实现）**：若把恢复面改成「两面都 404」，A1 仍绿而 A4 的取消面与恢复面同时变红——所以 A4 的取消面必须同时断言 `status==200` 与 `body=={"cancelled": false}`。

**与任务卡 A4 的两处实测偏差（已写进 design §3.2）**：

- 卡里写「A 案 `POST /messages` 返回 200」——实测未恢复时 404、恢复后 202；`/messages` 只认活句柄是既有口径，本 change 不改。
- 卡里写「`parent_session_id` 仍在读面」——取「重装配**前**的索引条目保留父链」读法；重装配后是根会话，父链三键为 `null`。

## 2. 改动白名单

- `openspec/changes/agent-team-restart-semantics/**`（本 change 文档与 delta）
- `src/mini_harness/session/host.py`（**仅** `resume_session` / `_reassemble_session` 的注释，0 行行为改动）
- `tests/test_team_restart_semantics.py`（新）
- `docs/verification/agent-team-restart-semantics-{uat,mutation,real-endpoint}.md`
- `docs/lessons.md`（Learning Gate 收件箱，流程要求）

白名单外一律不碰；确需越界先停手并上报。

**唯一写者**：一个 apply 会话独占上述文件；与 BL-05 同写域，禁止并行（BL-05 排在本卡之后）。

## 3. 依赖与阻塞

- **已满足**：ADR-0071（跨重启不承诺恢复）、ADR-0072（消息仅进程内）、C-10 的活表与 `stop_members`、BL-01 已合入基线。
- **基线**：`exp/agent-team-0.1.5@7cf9069`；本分支自它切出，行号以它为准。
- 无新增运行时依赖；不动 `pyproject.toml` 与覆盖率地板。

## 4. 回滚与可逆性

- **回滚方式**：`git revert` 该 change 的提交；删掉 `tests/test_team_restart_semantics.py` 与两处注释即回到基线行为。
- **验回滚有牙**：revert 后 `pytest tests/test_team_restart_semantics.py` 必须整体红（文件不存在），否则说明判据没有钉住行为。
- **数据**：不新增事件类型、不改 `session/start` 字段、不写新字段 → 旧日志仍可读，无需数据修复。

## 5. 坏法清单（变异种子，收尾必跑）

见 design §7 的十行表；至少执行九条：索引多加键 / 索引丢父链 / 重启后重建 roster / `max_members` 清零 / 旧成员名投递成功 / 恢复面加父会话守卫 / 取消面回 404 / 放宽尾部闭合口径 / 复活后父链进活句柄。

## 6. 不验什么

- 不验已收尾**根**会话的取消面（既有口径 404，已知不一致，design §6）。
- 不验冷恢复、`subagent/descriptor`、跨重启 roster 恢复（非目标）。
- 不验 UI 表现（无 UI 改动）。
- 不验 CLI `--resume` 对硬杀日志的缺口处理（既有能力，不在本卡）。

## Attention（交付前证据审计，apply 收尾填）

propose 阶段无交付证据；apply 收尾时在此写：门禁四道读数、真实端点的判决来源与可用性、UAT 的执行者与判词、变异存活情况、以及「有没有为了让判据变绿而放宽 AC 措辞」的结论。
