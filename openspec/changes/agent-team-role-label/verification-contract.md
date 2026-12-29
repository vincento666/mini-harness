# agent-team-role-label：可执行判据清单（verification contract）

> 基线：apply 时的 `exp/agent-team-0.1.5` tip（2026-12-25 复核时为 `3673af1`）。本文是**判据钉值**清单：每条都能落到一条命令或一次场次观察。**路径**：UAT 骨架暂放本文 §3；apply 时**迁移**到 `docs/verification/agent-team-role-label-uat.md`——`scripts/check-change.sh` 归档前查的就是这个路径。

## 1. 目标 / 非目标 / 唯一写者

**目标**：`team_spawn` 的 `role` 标签（进程内）、`list_agents` 的 `role_label`、`default` 保留值（共用校验器）。

**非目标**：按角色投递（`agent-team-role-delivery`）；`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / 模型；durable 角色；壳面板。

**唯一写者**：一个 apply 会话独占 proposal「改动白名单」列出的全部路径。`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py`、`session/delegation.py`、`tools/registry.py` **不在白名单**，要动即上报。

## 2. 判据（每条都是一个可观察值）

测试名照 `tasks.md` 落地；改名要同步本表与 `tasks.md`。

| # | 判据 | 命令 / 观察 | 证据标注 |
| --- | --- | --- | --- |
| L1 | `team_spawn(name="w1", task=…, role="worker")` 后，活条目 `ChildEntry.role` 是 `"worker"` | `pytest tests/test_team_role_label.py -k a_spawned_member_carries` | inferred（由规格推出，钉实现） |
| L2 | 不传 `role`：有生效 preset → `role_label` 是该 preset id；无 preset → `"default"` | 同上 `-k default_role_is_the_preset` | judged（F2 已裁） |
| L3 | 不落盘：`session/start.payload` 无角色键；`GET /sessions` 与详情仍十键；子日志字节与不传 `role` 时相同 | 同上 `-k never_reaches` | inferred |
| L4 | `list_agents` 成员行多 `role_label`；Lead 的 `role_label` 是 `null`；既有 `role`（`lead` / `member`）与既有键集不变 | 同上 `-k list_agents_shows` | judged（F3 已裁） |
| L5 | 两个成员同 `role="worker"` 都成功；重名仍是 `TEAM_NAME_TAKEN` | 同上 `-k roles_may_repeat` | measured（`TEAM_NAME_TAKEN` 既有行为） |
| L6 | `team_spawn(role="Worker!")` → `TOOL_ARGS_INVALID`；不创建子会话；父日志只多这一对 `tool/call` 与 `tool/result` | 同上 `-k invalid_role_is_the_existing` | measured（`MEMBER_NAME_PATTERN` 既有校验） |
| L7 | `team_spawn` 的描述提到角色与 `role_label` | 同上 `-k description_mentions` | judged |
| L8 | `[team.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`，不起会话 | `pytest tests/test_team_presets.py -k preset_named_default` | judged（F2 已裁；落表范围人裁 2026-12-25） |
| L9 | `[subagent.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE` | `pytest tests/test_subagent_presets.py -k preset_named_default` | judged（同上） |
| L10 | 热重载候选表里新增 `default` → 候选被拒、旧表保留、记一条 `team.presets.reload` rejected | `pytest tests/test_team_preset_catalog.py -k reload_candidate_with_default` | inferred（由 `config/assembly.py:440-475` 的候选路径推出） |
| L11 | 冻结面：`protocol == 1`、事件词表快照不变、十键不变、`ToolOutcome` 仍 39 词 | `pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py tests/test_tool_registry.py -q` | measured（既有测试不改即过） |

**门禁**（apply 收尾，退出码全 0）：`uv run ruff format --diff src tests` · `uv run ruff check src tests` · `uv run mypy --strict src` · `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94` · `openspec validate agent-team-role-label --strict`。

**`openspec validate --all --strict` 基线**（2026-12-25 在 exp tip `3673af1` 实测，measured）：`Totals: 23 passed, 30 failed (53 items)`。失败集合（30 项）：

- change 3 项：`app-auto-update`、`interaction-summary-collapse`、`subagent-live-entry-shape`
- spec 27 项：`assistant-tools`、`chat-streaming`、`chat-tool-events`、`cli`、`config-layering`、`context-budget`、`context-projection`、`eval`、`event-log`、`event-stream`、`fences`、`goal`、`host-api`、`host-protocol`、`memory`、`provider`、`reasoning`、`session`、`session-resume`、`skills`、`subagent-delegation`、`tool-pipeline`、`turn-loop`、`usage-metering`、`web-control-plane`、`web-shell`、`workspace-contract`

apply 时在当时的基线上重跑（tasks 0.5），收尾时失败集合不得新增。

## 3. UAT 场次骨架（apply 时移到 `docs/verification/agent-team-role-label-uat.md`）

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
| --- | --- | --- | --- | --- | --- |
| U1 | 传角色建成员 | Lead 会话 `team_spawn(name="w1", task=…, role="worker")` | `list_agents` 里 `w1` 的 `role_label` 是 `worker`，`role` 仍是 `member`；`GET /sessions` 仍十键、无角色键 | 待填 | 待填 |
| U2 | 不传角色建成员 | `team_spawn(name="scout", task=…, preset="explorer")` | `role_label` 是 `explorer` | 待填 | 待填 |
| U3 | 两个成员同角色 | 再建 `w2`，同样传 `role="worker"` | 两行 `role_label` 都是 `worker`；重名 `w1` 仍回 `TEAM_NAME_TAKEN` | 待填 | 待填 |
| U4 | 非法标签 | `team_spawn(name="w3", task=…, role="Worker!")` | `TOOL_ARGS_INVALID`；`list_agents` 没有 `w3` | 待填 | 待填 |
| U5 | 保留值 | 配置里加一条 `[team.presets].default` 后启动 | 启动失败，错误码 `CONFIG_INVALID_VALUE` | 待填 | 待填 |

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`；判决栏不得由实现者预填（ADR-0050）。**人专场次**：预计 0 个；若实测出现，先问人「继续代跑还是人来跑」。

**不验**：按角色发消息（`agent-team-role-delivery`）、跨重启的角色恢复（路线阶段二）、壳上的角色展示。

## 4. 回滚演练（apply 收尾做一次）

`git revert` 整支 change → 重跑 L6 与 L11：`role` 字段消失，`presets.default` 重新变成合法配置，`ToolOutcome` 仍 39 词。
