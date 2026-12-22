# agent-team-restart-semantics：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/agent-team-restart-semantics`（自 `exp/agent-team-0.1.5@7cf9069` 切出）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`7cf9069` = `origin/exp/agent-team-0.1.5` 的 head（`git ls-remote` 核过），本分支自它切出；`git status --short` 干净；`scripts/branch-inventory.sh` 记下 16 个未归档 change（本 change 之前既有账，不处置）。
- [x] 0.2 现状测量（design §2）：读 `session/host.py:241-273` / `:1755-1778` / `:1781-1871`、`cli/host.py:900-915`，并用一次性探针跑「成员收尾 → 新 `HostState`」，记录索引条目、`resume_session` 视图、`list_agents` / `send_message` 结果。结论：A 案行为已存在，写侧只需注释。
- [x] 0.3 口径裁决记录（design §3.2）：A 案由人裁；任务卡 A4 的「`parent_session_id` 仍在读面」取「重装配前的索引条目」读法；A4 的「`POST /messages` 200」按实测改为「先 404、`/resume` 后 202」。三条都写进 design，不默默选。

## 1. seam ⑥（宿主 HTTP 面）：读面与 roster

判据文件 `tests/test_team_restart_semantics.py`（新）。

- [x] 1.1 A1：根 + 1 成员跑完 → 新建 `HostState`（= 重启）→ `GET /sessions`。成员条目 `status=="ended"`、`parent_session_id==<root id>`、`depth==1`、`parent_tool_call_id` 与建立时一致、键集合与根条目**完全相同**（十键）。先红（文件不存在）→ 转绿
- [x] 1.2 A2：`GET /sessions/<root>` 的 roster 为空（`roster_of == []`）；对复活根的 `list_agents` 是 `{"agents": [], "max_members": 8}`；`send_message(to=<旧成员名>)` 的结果词是 `TEAM_TARGET_UNKNOWN`；重启前后成员日志逐字节相等。先红 → 转绿
- [x] 1.3 A6：`session/start` payload 键集合是 23 键字面量；`GET /health` 的 `capabilities` 仍五键；重启夹具里出现的日志事件类型都在词表内、且没有 `team/*` 命名空间。先红 → 转绿

## 2. seam ⑥ + ⑦：恢复面、取消面、硬杀

- [x] 2.1 A4 取消面：重启后对已收尾成员 `POST /cancel` → **同时**断言 `status == 200` 与 `body == {"cancelled": false}`（不是 404）；取消前后成员日志逐字节相等（零写入）。先红 → 转绿
- [x] 2.2 A4 恢复面：`POST /resume` → 200；视图 `status=="idle"`、`depth==0`、`parent_session_id is None`、`parent_tool_call_id is None`；同一条 `GET /sessions/<member>` 变为该根视图；未恢复前 `POST /messages` 是 404（既有口径），`/resume` 之后 `POST /messages` 是 202；`/resume` 本身零写盘；恢复出来的成员对旧根 `send_message` 是 `TEAM_TARGET_UNKNOWN`、旧根 roster 仍空、日志无新 `parent_session_id`（不重建 Lead）。先红 → 转绿
- [x] 2.3 A3 硬杀：把成员日志末条 `session/end` 截掉 → 新建 `HostState` → 该成员不在 `GET /sessions`、`GET /sessions/<member>` / `POST /cancel` / `POST /resume` 都是 404 `SESSION_NOT_FOUND`。先红 → 转绿

## 3. 写侧注释（seam 无关，0 行行为）

- [x] 3.1 `session/host.py::resume_session` 与 `_reassemble_session` 各补一段注释：索引命中的已收尾成员允许重装配、父链只作历史事实、复活后是根、与取消面 200 同口径、禁止在此加父会话守卫（需新错误码，属 L3）。**不改任何语句**

## 4. 门禁与规格

- [x] 4.1 `uv run ruff format --check src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [x] 4.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing`（三步不可拆）：**1672 passed / 29 skipped**，`TOTAL 94.37%`（最终一次全量在判据补齐后重跑）
- [x] 4.3 `openspec validate agent-team-restart-semantics --strict` 通过
- [x] 4.4 `code-review` 两轴（Standards / Spec）与 `scripts/check-change.sh agent-team-restart-semantics`（本卡由父级流程另行安排独立验收）

## 5. 收尾（change 末尾固定四项）

- [x] 5.1 真实端点验收：用真实 provider 跑一轮 Team 会话（`team_spawn` → 收尾 → 重启 → 判据），证据 `docs/verification/agent-team-restart-semantics-real-endpoint.md`；端点不可用时如实记 BLOCKED 与原因，不冒充 PASS
- [x] 5.2 UAT 验收：独立代理跑并独立判决（`docs/verification/agent-team-restart-semantics-uat.md`）；首轮 U1/U6 PASS、U2–U5 PWF（四条规格 Scenario 未被判据钉住）→ 判据补齐（`bebb3a1`）后复判 **U1–U6 全 PASS**；它剩下的两条字面级提示（成员数措辞、`/resume` 后用响应体代替 `GET`）已在下一提交关掉
- [x] 5.3 变异测试一轮：至少覆盖「索引多加键」「索引丢父链」「重启后重建 roster」「`max_members` 清零」「旧成员名投递成功」「恢复面加父会话守卫返回 404」「取消面回 404」「放宽尾部闭合口径」「复活后父链跟着进活句柄」九个变异，记录 `docs/verification/agent-team-restart-semantics-mutation.md`，每个变异都要被至少一条判据杀死；还原前先看 `git status`
- [x] 5.4 Learning Gate：`docs/lessons.md` 收件箱 15/15、全文 259/260 已到顶（`scripts/check-lessons.py` 通过），本轮记 **NO-PROMOTION**；三条候选（`--frozen` 可执行、跨端点口径同源判断、代理/沙箱一次性）与理由写在 `docs/verification/agent-team-restart-semantics-mutation.md` 的 Learning Gate 一节，等下一次消化时再入收件箱
