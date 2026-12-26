# agent-team-role-delivery：可执行判据清单（verification contract）

> 基线：`agent-team-role-label` 已合入的 `exp/agent-team-0.1.5` tip。本文是**判据钉值**清单。**路径**：UAT 骨架暂放本文 §3；apply 时**迁移**到 `docs/verification/agent-team-role-delivery-uat.md`——`scripts/check-change.sh` 归档前查的就是这个路径。

## 1. 目标 / 非目标 / 唯一写者

**目标**：`send_message` 的独立 `role` 字段、一条确定性的选择规则、结果词 `TEAM_ROLE_UNKNOWN`。

**非目标**：角色标签本身（`agent-team-role-label`）；`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / 模型；durable 角色；壳面板；SSE 预算；团队预算。

**唯一写者**：一个 apply 会话独占 `src/mini_harness/tools/team_messaging.py`、`src/mini_harness/session/host.py`、`src/mini_harness/tools/registry.py` 与 `tests/test_team_role_delivery.py`（新增）、`tests/test_tool_registry.py`、`tests/test_vocabulary_reachability.py`。`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py`、`session/delegation.py`、`config/assembly.py` **不在白名单**，要动即上报。

## 2. 判据（每条都是一个可观察值）

测试名照 `tasks.md` 落地；改名要同步本表与 `tasks.md`。

| # | 判据 | 命令 / 观察 | 证据标注 |
| --- | --- | --- | --- |
| D1 | 同角色两个成员都 `idle` 且收件箱空 → 落**先 spawn** 者，两收件箱深度 `1 / 0`。**反例**：唯一 `idle` 恰是发送方时不自投，落同序下一个 live，发送方深度 `0` | `pytest tests/test_team_role_delivery.py -k "two_idle_members_take_the_first or sender_is_never_picked"` | inferred（顺序取自插入序） |
| D2 | 同批两次 `send_message(role=…)` 落**两个不同**实例，各深度 1。**反例**：发送方是唯一 `idle` 时两条都不回发送方、无丢失 | 同上 `-k concurrent_double_send` | inferred |
| D3 | 全 `running` → 落同序首个 live，`OK`，消息在它下一边界成 `user/message(source.kind="agent")` | 同上 `-k all_busy` | inferred |
| D4 | 无活实例 → 恰为 `TEAM_ROLE_UNKNOWN`，双方日志 `last_seq` 与 `sha256` 不变 | 同上 `-k without_a_live_instance` | judged（F1 已裁） |
| D5 | `to` 与 `role` 同给 / 都不给 → `TOOL_ARGS_INVALID`；`to="role:worker"` → `TEAM_TARGET_UNKNOWN` | 同上 `-k mutually_exclusive` | measured（既有词表） |
| D6 | `wait_agent` / `interrupt_agent` / `team_stop` 键集不含 `role`，传 `role` → `TOOL_ARGS_INVALID` | 同上 `-k take_no_role` | measured（`extra="forbid"` 既有行为） |
| D7 | 投递前后双方日志 `sha256` 与 `replay` 逐字节相同；接收方落账后 `seq` 连续；发送方只有一对 `tool` 记录 | 同上 `-k "writes_nothing or only_writer"` | measured（ADR-0072 载体不变） |
| D8 | 不传 `role` 建的成员，按其生效 preset id（或无 preset 时的 `default`）寻址命中 | 同上 `-k default_role_label_is_addressable` | judged（F2 已裁） |
| D9 | `role` 不合模式 → `TOOL_ARGS_INVALID`，不投递、不写日志 | 同上 `-k invalid_role_is_the_existing` | measured（`MEMBER_NAME_PATTERN` 既有校验） |
| D10 | `ToolOutcome` 恰 **40** 词，含 `TEAM_ROLE_UNKNOWN` | `pytest tests/test_tool_registry.py -k forty_values` | measured（现 39 词 + 1） |
| D11 | `TEAM_ROLE_UNKNOWN` 可达：观察到的结果词等于全词表 | `pytest tests/test_vocabulary_reachability.py -k every_tool_outcome_is_reachable` | measured |
| D12 | 冻结面：`protocol == 1`、事件词表快照不变、`GET /sessions` 与详情仍十键、`session/start` 无角色键 | `pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py -q` | measured（ADR-0060/0071） |

**门禁**（apply 收尾，退出码全 0）：`uv run ruff format --diff src tests` · `uv run ruff check src tests` · `uv run mypy --strict src` · `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94` · `openspec validate agent-team-role-delivery --strict`。

**`openspec validate --all --strict` 基线**：见 `agent-team-role-label/verification-contract.md` §2 末（2026-12-25 在 `3673af1` 实测 23 过 / 30 败）。本 change apply 时在当时的基线上重跑（tasks 0.4），收尾时失败集合不得新增。

## 3. UAT 场次骨架（apply 时移到 `docs/verification/agent-team-role-delivery-uat.md`）

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
| --- | --- | --- | --- | --- | --- |
| U1 | 建两个同角色成员 | Lead 会话 `team_spawn(role="worker")` 两次 | `list_agents` 两行 `role_label` 都是 `worker` | 待填 | 待填 |
| U2 | 按角色发第一条 | `send_message(role="worker", content="…")` | 结果 `OK`、`meta` 三键、`to_session_id` 是 `w1`；`w1` 下一边界看到 `user/message(agent)` | 待填 | 待填 |
| U3 | 两个都忙时发 | 两个成员都在 `running` 时发一条 | `OK`，落 `w1`，它本轮收尾后新轮里看到消息；`w2` 日志不变 | 待填 | 待填 |
| U4 | 角色不存在 | `send_message(role="ghost", content="…")` | `TEAM_ROLE_UNKNOWN`；两侧日志 `last_seq` 不变 | 待填 | 待填 |
| U5 | 不扩的工具面 | 对 `wait_agent` / `interrupt_agent` / `team_stop` 传 `role` | 三次都 `TOOL_ARGS_INVALID`，无收尾、无打断 | 待填 | 待填 |
| U6 | 发送方不被自己选中 | 成员 `w1`（`role_label="worker"`，`idle`）自己调 `send_message(role="worker", content="…")`；另一同角色 `w2` 在跑 | 落 `w2`（`meta.to_session_id` 非 `w1`），`w1` 收件箱保持 0；若团队里只有 `w1` 一个 `worker`，结果是 `TEAM_ROLE_UNKNOWN` 且两侧日志不变 | 待填 | 待填 |

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`；判决栏不得由实现者预填（ADR-0050）。**人专场次**：预计 0 个；若实测出现，先问人「继续代跑还是人来跑」。

**不验**：壳上的角色展示（C-11）、跨重启的角色恢复（路线阶段二）、按角色选模型（BL-10）、角色级预算（BL-02）。

## 4. 回滚演练（apply 收尾做一次）

`git revert` 整支 change → 重跑 D5 / D6 / D12 与 `tests/test_tool_registry.py`：`role` 字段消失后 `send_message(to=…)` 逐字段回到基线，`TEAM_ROLE_UNKNOWN` 不在 `ToolOutcome` 词表里，词数回到 39。
