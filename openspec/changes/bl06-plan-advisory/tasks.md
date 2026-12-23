# bl06-plan-advisory：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/bl06-plan-advisory`（自 `exp/agent-team-0.1.5@353ad33` 切出）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`exp/agent-team-0.1.5` 的远端 head 就是 `353ad33`；自它切出分支；`git status --short` 为空。
- [x] 0.2 现状测量（design §2）：读 `tools/dispatch.py:41-43,72-128`、`events/fold.py:122-183,290-312,405-411`、`commands.py:235-238`、`cli/main.py:995-996`、`session/host.py:736-737`、`tools/registry.py:39-89`、`tools/fences.py:361-398`；核 `ToolOutcome` 38 词、拦截集合八名、`team_stop` 零判据。
- [x] 0.3 引用核验（design §7）：一手 npm 包 `dsh-plan-mode@0.3.0-rc.2`、`dsh-base@0.3.0-rc.2`，三条语义全部 `measured`；无可变 `inferred` 语义。
- [ ] 0.4 契约与对齐复核（子代理，六项检查 + DSH 十项）：逐条核 proposal/design/spec/tasks ↔ 一手资料，结论只用 `aligned / simplified / deferred`，产物 `docs/verification/bl06-plan-advisory-dsh-review.md`；本步通过才可 apply。
- [ ] 0.5 人审 D-1：`plan/mode` 的 `policy` 版本位是否接受；不接受则改走「旧日志可破一次」的删门方案。

## 1. 判据（先红）

- [ ] 1.1 seam ② `test_plan_mode.py` 改表：plan 下 `write` / `edit` / `bash` 在 `approval=ask` 时各有 `approval/request`，批准后成功且结果不是 `DENIED_BY_PLAN`；`subagent` 仍是 `DENIED_BY_PLAN` 且审批门零次询问、无子日志。先红（现状四者全 `DENIED_BY_PLAN`）→ 转绿。
- [ ] 1.2 seam ② 新增 `read-only` 场：plan + `--sandbox read-only` 下 `write` 是 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`），不是 `DENIED_BY_PLAN`。先红 → 转绿。
- [ ] 1.3 seam ② `test_team_policy_roster.py`：`team_spawn` 与 `team_stop` 在 plan 下都 `DENIED_BY_PLAN`；`send_message` / `list_agents` / `wait_agent` / `interrupt_agent` 在 plan 下结果不是 `DENIED_BY_PLAN`。先红（`team_stop` 现无判据、`send_message` 的「不是 plan 拒」也无人守）→ 转绿。
- [ ] 1.4 seam ② 反向闸：非 plan 调 `exit_plan_mode` → `TOOL_ARGS_INVALID`、审批零次、无 `plan/mode`；plan 下批准 → `plan_exit=True` 且随后写 `{active:false}`。先红（改写现有四工具断言后需重钉）→ 转绿。
- [ ] 1.5 seam ④ 新 `tests/test_plan_policy.py`：进入计划模式后的下一次装配，头部含提示段；`{active:false}` 后的下一次装配不含；`session/start.tools` 在两种模式下逐字相同。先红（`fold` 没有 plan 段）→ 转绿。
- [ ] 1.6 seam ④ 段的最小内容：正文含「工具目录」「唯一且最后」「不要用 todo」三处约束；段在 `append_system_prompt` 之前。先红 → 转绿。
- [ ] 1.7 seam ④ 旧日志与版本门：`plan/mode` 不带 `policy` 时头部与改动前逐字节相同（`header_fingerprint` 相等）；带未知版本同样不注入。先红 → 转绿。
- [ ] 1.8 seam ⑦ 作用域：父先 `team_spawn` 再进 plan，成员写文件不被拒；子日志无 `plan/mode`；子会话 `fold_plan_mode` 恒 false；子会话调 `exit_plan_mode` 被反向闸拒。先红 → 转绿。
- [ ] 1.9 seam ⑥ `test_cli_replay.py`：含 `/plan` 进出的会话 `replay` 退出码 0、无 `REPLAY_MISMATCH`；`--resume` 后下一次装配的头部指纹与中断前相等且段仍在。先红 → 转绿。
- [ ] 1.10 seam ④ 词表：`ToolOutcome` 恰 38 词、`DENIED_BY_PLAN` 由 `subagent` 路径可达；`test_vocabulary_reachability.py` 改用 `subagent` 触达该词。先红（现用 `write` 触达，改后仍绿；删词会红）→ 转绿。
- [ ] 1.11 memory 三处期望改写：`test_memory_tool.py`、`test_memory_consolidation.py`、`test_memory_index.py` 的 plan 场从 `DENIED_BY_PLAN` 改为「按档位/审批判定」，并各补一条「plan + `approval=ask` 先问人」。先红 → 转绿。

## 2. 实现

- [ ] 2.1 `tools/dispatch.py:41-43`：`PLAN_BLOCKED_TOOLS` 改为 `{"subagent", "team_spawn", "team_stop"}`；两处拦截分支与反向闸不改。
- [ ] 2.2 `events/fold.py`：加 `PLAN_POLICY_VERSION = "v1"`、`PLAN_POLICY_SECTIONS`、`fold_plan_state`；`protected_header` 增加 `plan_policy` 参数并按 §3.3 的位置拼接；`fold` 从 `fold_plan_state` 取值。
- [ ] 2.3 `cli/main.py:995-996`、`session/host.py:736-737`：`active` 为真时写 `policy`；`fold_plan_mode` 的返回不变。
- [ ] 2.4 `commands.py:238`：进入计划模式回执改文案（见 design §3.6）。
- [ ] 2.5 段文本按 design §3.3 的条款冻结成常量；不引入可配置性、不新增结果词。

## 3. 文档与规格一致性

- [ ] 3.1 `docs/reference/plan-and-todo.md`：§2.1 状态机、§2.3 三条路径、§4.1/§4.2 边界改成「三条硬拦 + 提示段推导 + 写类释放」；删掉「mini 选择在派发前硬拦四类工具」的旧说法。
- [ ] 3.2 `docs/adr/0041-plan-mode-blocks-writes-before-dispatch.md` 已在本 change 改写为 accepted；apply 时核对其指针与 §3.1 一致。
- [ ] 3.3 `openspec/changes/bl06-plan-advisory/specs/{assistant-tools,memory}/spec.md`：apply 时按 delta 落地，不改其他 Requirement。
- [ ] 3.4 `docs/CURRENT.md`「开放缺口」补 G-1（`send_message` 绕行口）与 G-3（渐进披露未对齐）；归档时做。

## 4. 门禁与结构

- [ ] 4.1 `UV_FROZEN=1 uv run ruff format --diff src tests`、`ruff check src tests`、`mypy --strict src`、`scripts/check-import-boundaries.py`：退出码全 0。
- [ ] 4.2 `coverage erase → coverage run -m pytest -q → coverage combine → coverage report --fail-under=94`：四步不拆，`TOTAL` ≥ 94。
- [ ] 4.3 `openspec validate bl06-plan-advisory --strict` 通过；`openspec validate --all --strict` 不得新增红（基线 20 绿 / 30 红，本 change 应为 +1 绿、0 新增红）。
- [ ] 4.4 `scripts/check-lessons.py` 通过（收件箱上限 15 条）。

## 5. 收尾（change 末尾固定四项）

- [ ] 5.1 真实端点验收：接真实 provider（显式 `--proxy`）跑一场 plan：进入 → 只读探索 → 模型按提示段用 `exit_plan_mode` 提交 → 批准后写；另跑一场 plan 下 `subagent` 被拒。证据落 `docs/verification/bl06-plan-advisory-real-endpoint.md`。
- [ ] 5.2 UAT 验收：独立代理执行并判决（实现者不参与），场次与观察表见 `docs/verification/bl06-plan-advisory-uat.md`；只有 tty 交互/观感场次才升级问人。
- [ ] 5.3 变异测试一轮：按 design §6 的 M1–M16 逐颗改坏 → 跑全量 → 记录「变异 / 改法 / 哪些测试变红」到 `docs/verification/bl06-plan-advisory-mutation.md` → 还原并确认回到基线（还原前先看 `git status`）。存活变异补判据后再跑一轮。
- [ ] 5.4 Learning Gate：按「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；没有就写 `NO-PROMOTION`。
