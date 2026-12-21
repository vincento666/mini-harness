# agent-team-idle-reclaim：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/agent-team-idle-reclaim`（自 `exp/agent-team-0.1.5@7b8e3eb` 切出）。

## 0. 落码之前（不进代码）

- [ ] 0.1 基线核实：`7b8e3eb` = `origin/change/agent-team-cancel-propagation`（BL-05）的 head，与本 change 任务卡写的一致；`git status --short` 干净；`scripts/branch-inventory.sh` 记未归档 change 账。
- [ ] 0.2 现状测量（design §2）：读 `loop/turn_loop.py:2024-2038` / `:2063` / `:2082-2114`、`loop/settings.py:154-160`、`tools/subagent.py:156-170` / `:352-360`、`session/host.py:596-610`、`config/assembly.py:229-270`、`session/assembly.py:365-372` / `:499-527`；**实跑** probe 确认 `idle` 成员被取消后的 `session/end.stop_reason` 是最后一轮的词（契约缺口 D-2）。
- [ ] 0.3 口径与冲突记录（design §6 / §7）：与 `subagent-delegation` 三条既有 Requirement、`config-layering` 的 `[team]` 键表逐条核对；D-1（必须动 `build_team_budget` 一行字面量）与 D-2（I5 的 `ABORTED` 与实测矛盾）写进 design 并存进任务卡，上报人裁。

## 1. 配置面（seam ② 的装配期）

- [ ] 1.1 I6：`build_team_idle_timeout` 的取值域（缺省 / 缺键 → `0.0`；`0` / `0.5` / `2` 接受；`-1` / `true` / `"1"` → `CONFIG_INVALID_VALUE`）；`[team] max_members = 2` 仍 `CONFIG_UNKNOWN_KEY`，而 `[team] idle_timeout_seconds = 0.3` 被接受。先红 → 转绿
- [ ] 1.2 `config/assembly.py` 新增 `build_team_idle_timeout`（紧随 `build_team_budget`），并把 `"idle_timeout_seconds"` 加进 `[team]` 的已知键字面量（D-1）。
- [ ] 1.3 `loop/settings.py` 新增 `team_idle_seconds: float = 0.0`；`session/assembly.py` 的装配点调用新 builder 并填进 `SessionSettings`。

## 2. 等待面（seam ⑦ 的成员等待）

- [ ] 2.1 I1：配了 `idle_timeout_seconds = N`、成员收尾后不再发消息 → ≤5N 内子日志末条 `session/end`、`GET /sessions` 为 `ended`、`children` 不含它、`delegation.active == 0`、`member_tasks == {}`、Lead 恰 1 条 agent 来源 `user/message`。先红（今日永不收尾，等 5N 超时）→ 转绿
- [ ] 2.2 I2：默认（不写该键）→ 10N 静默窗口内仍 `idle`、`last_seq` 不变、无 `session/end`、条目仍在。先绿（基线行为），变异 M2 后必须变红
- [ ] 2.3 I3：超时前收到消息 → `turn/start` 计数 +1、无 `session/end`、条目仍在。先红 → 转绿
- [ ] 2.4 I4 / I5：回收终态词 == 最后一轮 `turn/end.stop_reason`、`session/end` 键集合 `["steps","stop_reason"]`、全事件在词表内且无 `team/*`；取消优先时 `session/end` 恰 1 条。先红 → 转绿
- [ ] 2.5 `loop/turn_loop.py`：`wait_team_message` 加 `timeout` 与单调时钟死线（`<= 0` 不建死线）；`:2085` 传 `env.settings.team_idle_seconds`。

## 3. 形状与不回归

- [ ] 3.1 I7：根 `session/start` 键集合 == `ROOT_START_KEYS`；`team_idle_seconds` 不出现在 payload。
- [ ] 3.2 既有 Team 判据不回归：`pytest tests/test_team_budget.py tests/test_team_messaging.py tests/test_team_cancel_propagation.py tests/test_team_restart_semantics.py tests/test_team_policy_roster.py -q`

## 4. 门禁与规格

- [ ] 4.1 `uv run --frozen ruff format --check src tests`、`ruff check src tests`、`mypy --strict src` 退出码 0
- [ ] 4.2 `coverage erase && coverage run -m pytest -q && coverage combine && coverage report --fail-under=94`：全绿且 `TOTAL` ≥ 94%（基线 1678 passed / 94.37%）
- [ ] 4.3 `openspec validate agent-team-idle-reclaim --strict` 通过
- [ ] 4.4 `code-review` 两轴（Standards / Spec）与 `scripts/check-change.sh agent-team-idle-reclaim`

## 5. 收尾（change 末尾固定四项）

- [ ] 5.1 真实端点验收：本沙箱无 `DEEPSEEK_API_KEY` / `OPENROUTER_API_KEY`（实测 `env` 无匹配），未跑；留给有密钥的独立会话，场次与判据见 verification-contract §1（I1 / I4）。
- [ ] 5.2 UAT 验收：独立代理跑并判（`docs/verification/agent-team-idle-reclaim-uat.md` 骨架已在 propose 立）；执行者与判决者都不是实现者。
- [ ] 5.3 变异测试一轮：三条必跑种子（忽略 `timeout` / 默认值改成正数 / 超时路径写专用词或二次收尾）+ 可选第四条；记录 `docs/verification/agent-team-idle-reclaim-mutation.md`，还原后确认回到基线。
- [ ] 5.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`。
