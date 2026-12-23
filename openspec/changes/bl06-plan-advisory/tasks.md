# bl06-plan-advisory：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/bl06-plan-advisory`（自 `exp/agent-team-0.1.5@353ad33` 切出）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`exp/agent-team-0.1.5` 的远端 head 就是 `353ad33`；自它切出分支；`git status --short` 为空。
- [x] 0.2 现状测量（design §2）：读 `tools/dispatch.py:41-43,72-128`、`events/fold.py:122-183,290-312,405-411`、`commands.py:235-238`、`cli/main.py:995-996`、`session/host.py:736-737`、`tools/registry.py:39-78`、`tools/fences.py:361-398`；核 `ToolOutcome` 39 词（`OK` + 38 个非 OK）、拦截集合八名、`team_stop` 零判据。
- [x] 0.3 引用核验（design §7）：一手 npm 包 `dsh-plan-mode@0.3.0-rc.2`、`dsh-base@0.3.0-rc.2`，三条语义全部 `measured`；无可变 `inferred` 语义。
- [x] 0.4 契约与对齐复核（独立子代理，六项检查 + DSH 十项）：结论 **GAPS**（1 blocker / 5 major / 6 minor）。报告随本分支落在 `docs/verification/bl06-plan-advisory-dsh-review.md`——**内容取自共享盘** `agv2_48859e9eb9148903c07fa348fec9513962cb277c/bl06-dsh-review-20261223/bl06-plan-advisory-dsh-review.md`（平台曾把同一份报告自动提交到另一条 `trae/*` 分支，本分支不从那里搬运提交，只取文件内容；证据包同目录 `00`–`11` 与 `SHA256SUMS`）。六项修订已在本 change 的修订提交里落盘。
- [x] 0.5 人审 D-1（2026-12-23 已签）：接受 `plan/mode` 的 `policy` 版本位，值固定 `"v1"`；删掉写入侧字段等于关掉注入条件、功能失效（design §3.3）。

## 1. 判据（先红）

- [x] 1.1 seam ② `test_plan_mode.py` 改表：plan 下 `write` / `edit` / `bash` 在 `approval=ask` 时各有 `approval/request`，批准后成功且结果不是 `DENIED_BY_PLAN`；`subagent` 仍是 `DENIED_BY_PLAN`、内容恰为「计划模式：先提交计划并获批准，再派生或终止执行体。」、审批门零次询问、无子日志。先红（现状四者全 `DENIED_BY_PLAN`）→ 转绿。
- [x] 1.2 seam ② 新增 `read-only` 场：plan + `--sandbox read-only` 下 `write` 是 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`），不是 `DENIED_BY_PLAN`。先红 → 转绿。
- [x] 1.3 seam ② `test_team_policy_roster.py`：`team_spawn` 与 `team_stop` 在 plan 下都 `DENIED_BY_PLAN`；`send_message` / `list_agents` / `wait_agent` / `interrupt_agent` 在 plan 下结果不是 `DENIED_BY_PLAN`。先红（`team_stop` 现无判据、`send_message` 的「不是 plan 拒」也无人守）→ 转绿。
- [x] 1.4 seam ② 反向闸：非 plan 调 `exit_plan_mode` → `TOOL_ARGS_INVALID`、审批零次、无 `plan/mode`；plan 下批准 → `plan_exit=True` 且随后写 `{"active": false}`。先红（改写现有四工具断言后需重钉）→ 转绿。
- [x] 1.5 seam ④ 新 `tests/test_plan_policy.py`：进入计划模式后的下一次装配，头部含提示段；`{"active": false}` 后的下一次装配不含；`session/start.tools` 在两种模式下逐字相同。先红（`fold` 没有 plan 段）→ 转绿。
- [x] 1.6 seam ④ 段的最小内容：正文含「工具目录」「唯一且最后」「不要用 todo」「留在计划模式直到用户批准」「不要把最终计划贴出来问要不要继续」「优先复用既有功能与模式」六处约束；段在 `append_system_prompt` 之前。先红 → 转绿。
- [x] 1.7 seam ④ 旧日志与版本门：`plan/mode` 不带 `policy` 时头部与改动前逐字节相同（`header_fingerprint` 相等）；带未知版本同样不注入。先红 → 转绿。
- [x] 1.8 seam ⑦ 作用域：父先 `team_spawn` 再进 plan，成员写文件不被拒；子日志无 `plan/mode`；子会话 `fold_plan_mode` 恒 false；子会话调 `exit_plan_mode` 被反向闸拒。先红 → 转绿。
- [x] 1.9 seam ⑥ `test_cli_replay.py`：含 `/plan` 进出的会话 `replay` 退出码 0、无 `REPLAY_MISMATCH`、**输出至少一条 `verified seq=`**（防空日志走 `no_context_assembled` 假绿，钉条数照 `tests/test_cli_replay.py:172` 的既有做法）；`--resume` 后下一次装配的头部指纹与中断前相等且段仍在。先红 → 转绿。
- [x] 1.10 seam ④ 词表：`ToolOutcome` 恰 39 词（`OK` + 38 个非 OK，与 `tests/test_tool_registry.py` 的 `thirty_nine` / `== 39` 一致）、`DENIED_BY_PLAN` 由 `subagent` 路径可达；`test_vocabulary_reachability.py` 改用 `subagent` 触达该词。先红（现用 `write` 触达，改后仍绿；删词会红）→ 转绿。
- [x] 1.11 memory 三处期望改写：`test_memory_tool.py`、`test_memory_consolidation.py`、`test_memory_index.py` 的 plan 场从 `DENIED_BY_PLAN` 改为「按档位/审批判定」，并各补一条「plan + `approval=ask` 先问人」。先红 → 转绿。

## 2. 实现

- [x] 2.1 `tools/dispatch.py:41-43`：`PLAN_BLOCKED_TOOLS` 改为 `{"subagent", "team_spawn", "team_stop"}`；两处拦截分支与反向闸不改（A 案落地后实为一处）。
- [x] 2.2 `events/fold.py`：加 `PLAN_POLICY_VERSION = "v1"`、`PLAN_POLICY_SECTIONS`、`fold_plan_state`；`protected_header` 增加 `plan_policy` 参数并按 §3.3 的位置拼接；`fold` 从 `fold_plan_state` 取值。
- [x] 2.3 `cli/main.py:995-996`、`session/host.py:736-737`：`active` 为真时写 `policy: "v1"`（只这两个写入点；批准退出在 `loop/turn_loop.py:550` 写 `{"active": false}`，不带 `policy`）；`fold_plan_mode` 的返回不变。
- [x] 2.4 `commands.py:238`：进入计划模式回执改文案（见 design §3.6）。
- [x] 2.5 段文本按 design §3.3 的条款冻结成常量（含新增三句）；不引入可配置性、不新增结果词。
- [x] 2.6 `tools/dispatch.py:81,119`：两处 `DENIED_BY_PLAN` 内容从「计划模式：先提交计划并获批准，再执行写操作。」改成「计划模式：先提交计划并获批准，再派生或终止执行体。」，两处共用一个常量或同一字面量（spec 已把整句钉成字面量，A 案落地后实为一处）。

## 3. 文档与规格一致性

- [ ] 3.1 `docs/reference/plan-and-todo.md`：§2.1 状态机、§2.3 三条路径、§4.1/§4.2 边界改成「三条硬拦 + 提示段推导 + 写类释放」；删掉「mini 选择在派发前硬拦四类工具」的旧说法（apply 时做）。
- [x] 3.2 ADR 走推翻路径（2026-12-23 人裁）：新开 `docs/adr/0077-plan-mode-only-blocks-orchestration.md` 承接本决策；`docs/adr/0041-plan-mode-blocks-writes-before-dispatch.md` 保留原文、frontmatter 改为 `status: superseded by ADR-0077`。
- [ ] 3.3 `openspec/changes/bl06-plan-advisory/specs/{assistant-tools,memory}/spec.md`：apply 时按 delta 落地，不改其他 Requirement。
- [ ] 3.4 `docs/CURRENT.md`「开放缺口」补 G-1（`send_message` 绕行口）、G-3（渐进披露未对齐）与 G-4（成员会话无 plan）；归档时做。
- [x] 3.5 三处参考文档的计划口径（本提交已改）：`docs/reference/host-security-threat-model.md`、`docs/reference/memory.md`、`docs/agent-team/03-decisions-and-risks.md` 统一成「plan 只硬拦 `subagent` / `team_spawn` / `team_stop`，写类交由审批与沙箱」。
- [x] 3.6 复核报告进分支：`docs/verification/bl06-plan-advisory-dsh-review.md`（来源见 0.4，取自共享盘，不搬 `trae/*` 分支的提交）。

## 4. 门禁与结构

- [x] 4.1 `UV_FROZEN=1 uv run ruff format --diff src tests`、`ruff check src tests`、`mypy --strict src`、`scripts/check-import-boundaries.py`：退出码全 0。
- [x] 4.2 `coverage erase → coverage run -m pytest -q → coverage combine → coverage report --fail-under=94`：四步不拆，`TOTAL` ≥ 94。
- [x] 4.3 `openspec validate bl06-plan-advisory --strict` 通过；`openspec validate --all --strict` 不得新增红（基线 22 绿 / 30 红，本 change 应为 +1 绿、0 新增红）。口径：基线随 exp 前进，当前 22 绿 / 30 红；本 change 的规格部分已在 exp 上转绿，实现部分不新增绿，判据是失败 id 逐条不变。
- [x] 4.4 `scripts/check-lessons.py` 通过（收件箱上限 15 条）。

## 5. 收尾（change 末尾固定四项）

- [ ] 5.1 真实端点验收：接真实 provider（显式 `--proxy`）跑一场 plan：进入 → 只读探索 → 模型按提示段用 `exit_plan_mode` 提交 → 批准后写；另跑一场 plan 下 `subagent` 被拒。证据落 `docs/verification/bl06-plan-advisory-real-endpoint.md`。
- [ ] 5.2 UAT 验收：独立代理执行并判决（实现者不参与），场次与观察表见 `docs/verification/bl06-plan-advisory-uat.md`；只有 tty 交互/观感场次才升级问人。
- [ ] 5.3 变异测试一轮：按 design §6 的 M1–M16 逐颗改坏 → 跑全量 → 记录「变异 / 改法 / 哪些测试变红」到 `docs/verification/bl06-plan-advisory-mutation.md` → 还原并确认回到基线（还原前先看 `git status`）。存活变异补判据后再跑一轮。
- [ ] 5.4 Learning Gate：按「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；没有就写 `NO-PROMOTION`。

## 6. 不在本 change 的范围（含交办给后续 change）

- **成员会话不提供 plan**（用户 2026-12-23 裁，non-goal）：本 change 只把它写进 proposal「不做什么」与 design §3.5；将来要可见性就挂在任务账本的任务字段（ADR-0073），不开会话级 plan 状态。无实现项。
- **显式 `plan_allowed` 策略闸**（判为**独立小 change** `bl07-plan-allowed-gate`，不是本 change 的 task）：根会话与成员会话 `plan_allowed=False`、`/plan` 直接拒，落点在 `session/host.py:712` 的「运行中会话拒绝」（`SESSION_BUSY`）同位置。独立理由：它改 host（serve）面行为、要自己的一场真实端点与 UAT、且与本 change 的 CLI plan 语义正交；本 change 只写非目标（proposal「不做什么」第 2 条、design §3.5 末两条）。`bl07` 的 tasks 至少含：`plan_allowed` 的判定源（谁是根、谁是成员）、`run_command` 的拒绝分支与报文、seam ⑥ 黑盒判据（根与成员各一场）、serve 面的真实端点证据。
