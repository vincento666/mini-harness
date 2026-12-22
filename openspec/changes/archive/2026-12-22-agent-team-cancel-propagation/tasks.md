# agent-team-cancel-propagation：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/agent-team-cancel-propagation`（自 `exp/agent-team-0.1.5@e121807` 切出）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`e121807` = `origin/exp/agent-team-0.1.5` 与 `origin/change/agent-team-restart-semantics` 的共同 head（`git ls-remote` 核过），本分支自它切出；`git status --short` 干净；`scripts/branch-inventory.sh` 记下 17 个未归档 change（本 change 之前既有账，不处置）。**偏差**：任务卡写基线 `@7cf9069`，实况是 `@e121807`（BL-04 已合入），以 `e121807` 为准。
- [x] 0.2 现状测量（design §2）：读 `session/host.py:543-553` / `:653-674` / `:1692-1711`、`cli/host.py:900-915`、`tools/subagent.py:284-360`、`loop/turn_loop.py:2027-2038`；确认级联通道（`cancel_child`）与筛选谓词（`roster_root`）都已存在，写侧只需接一次遍历。
- [x] 0.3 口径与冲突记录（design §3.3 / §6）：A 案由人裁；与 `POST /cancel` 的 200/202 口径、`cancel_child` 单目标分支、`stop_members` 三条既有调用点逐条核对无冲突；「`202` 先于成员收尾」记为 A 案代价，不改端点映射。

## 1. seam ⑥：级联主判据与隔离

判据文件 `tests/test_team_cancel_propagation.py`（新）。

- [x] 1.1 C1：根在跑一轮 + 两名成员在跑 → `POST /sessions/<root>/cancel` 立即 `202 {"cancelled": true}`；≤30 s 内两成员子日志末条 `session/end` 且 `stop_reason=="ABORTED"`；`children` 该根名下归零；`GET /sessions` 两条 `ended`；根该轮 `turn/end.stop_reason=="ABORTED"` 且根仍 `idle`。先红（级联不存在，等 30 s 超时）→ 转绿
- [x] 1.2 C1b：两个根各带一名在跑成员，只取消根 A → A 的成员收尾；B 的成员取消位与子日志都不动（水位、字节、状态、无 `session/end`）。先红 → 转绿

## 2. seam ⑥ + ⑦：反例与单目标

- [x] 2.1 C2：根空闲 + 一名成员停在 `idle` → `POST /sessions/<root>/cancel` 是 `200 {"cancelled": false}`；0.5 s 静默窗口内该成员仍 `idle`、子日志 `last_seq` 不变、逐字节相等。先红 → 转绿
- [x] 2.2 C3：三名成员在跑，`interrupt_agent(to=<中间那个>)` → 只有目标收尾；另两个不置位、`last_seq` / `status` 不变、无旁支 `session/end`。先红 → 转绿（既有行为的防回归）
- [x] 2.3 C4（单元级）：`state.children` 有某根的成员、`state.sessions` 无该根句柄 → `stop_members(state, root_session_id=…)` 不抛异常、成员取消位为真、`asyncio.wait_for(..., 1.0)` 不超时。先红 → 转绿
- [x] 2.4 C5：成员子日志 `seq` 从 0 连续无跳号；`session/start` payload 键集合与既有 23 键一致；夹具里的事件类型都在词表内、没有 `team/*` 命名空间。先红 → 转绿

## 3. 写侧（seam ⑦ 的宿主取消面）

- [x] 3.1 `session/host.py` 新增 `cancel_members`：按 `entry.roster_root == root_session_id` 逐个 `cancel_child`，只置位、不等待、不写记录。
- [x] 3.2 `cancel_session` 在置自身取消位之后调用 `cancel_members`；docstring 写清 A 案、命中集合、与「只置位不等待」的理由。`stop_members` 改用 `cancel_members`，等待部分一字不动。

## 4. 门禁与规格

- [x] 4.1 `uv run --frozen ruff format --check src tests` exit 0（`172 files already formatted`）、`ruff check src tests` exit 0（`All checks passed!`）、`mypy --strict src` exit 0（`no issues found in 62 source files`）
- [x] 4.2 `uv run --frozen coverage erase && coverage run -m pytest -q && coverage combine && coverage report --fail-under=94`：**1678 passed / 29 skipped**（822.79 s，最终树），`TOTAL 9376 条语句 / 528 未覆盖 / 94.37%`（地板 94）
- [x] 4.3 `uv run --frozen openspec validate agent-team-cancel-propagation --strict` 通过（`Change 'agent-team-cancel-propagation' is valid`）
- [x] 4.4 `code-review` 两轴（Standards / Spec）与 `scripts/check-change.sh agent-team-cancel-propagation`（本卡由父级流程另行安排独立验收；本会话只跑到「其余全过、只差 4.4 与 5.2」）

## 5. 收尾（change 末尾固定四项）

- [x] 5.1 真实端点验收：DeepSeek `deepseek-chat`（显式代理），真实 Lead + 成员各自跑长命令 → `POST /cancel` `202 {"cancelled": true}` → 成员子日志末条 `session/end` 且 `stop_reason=="ABORTED"`、`children` 归零、列表 `ended`、根该轮 `ABORTED`；证据 `docs/verification/agent-team-cancel-propagation-real-endpoint.md`、`evidence/bl05-real.json`
- [x] 5.2 UAT 验收：独立代理（`agv2_dc7d3d02…`，2026-12-22）跑并判，场次 U1–U6 = **5 PASS + 1 PWF，无 FAIL/BLOCKED**；PWF 指 C1 缺「不等待 / 不摘条目」的时刻判据，已在 `65abd09` 补上并以 M8 验证有牙。记录 `docs/verification/agent-team-cancel-propagation-uat.md`
- [x] 5.3 变异测试一轮：**8/8 全杀，存活 0**（删级联 / 放宽成全部 `children` / 根空闲也级联 / 只停一个 / 退化路径跳过置位 / `interrupt_agent` 也级联 / 成员收尾词写成 `MODEL_COMPLETED` / 取消面改成同步等待）；M3 首轮存活 → C2 补静默窗口后转红；M8 由 UAT 的 PWF 催生；记录 `docs/verification/agent-team-cancel-propagation-mutation.md`，还原后 `git status` 干净、基线复跑全绿
- [x] 5.4 Learning Gate：`NO-PROMOTION`（收件箱 15/15 已到顶）。两条「可执行」教训（**判「没发生」要带静默窗口**、**失败路径也要清理后台任务**）已当场落进本 change 的判据（`7db157e` / `1a61491`）；「判断」与「一次性」两条写在 `-mutation.md` 的 Learning Gate 一节
