# agent-team-role-addressing：可执行判据清单（verification contract）

> 基线 `exp/agent-team-0.1.5@353ad33`。本文是**判据钉值**清单：每条都能落到一条命令或一次场次观察，不写「应当正确」这类不可判的句子。**路径**：本轮 UAT 骨架暂放本文 §3（本分支白名单只允许 change 目录与路线文档）；apply 时**迁移**到 `docs/verification/agent-team-role-addressing-uat.md`——`scripts/check-change.sh:24` 归档前查的就是这个路径。

## 1. 目标 / 非目标 / 唯一写者

**目标**：`team_spawn` 的 `role` 标签（进程内）、`send_message` 的独立 `role` 字段、以及一条确定性的选择规则。

**非目标**：`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / 模型；durable 角色；壳面板（C-11）；SSE 预算；团队预算（BL-02）；快照 `status`（独立小 change）。

**唯一写者**：一个 apply 会话独占 `src/mini_harness/{tools/team_messaging.py,session/host.py,components.py,config/assembly.py,tools/registry.py}` 与 `tests/test_team_role_addressing.py`、`tests/test_subagent_presets.py`（只加 `default` 保留值一条判据）。`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py` **不在白名单**，要动即上报。

## 2. 判据（每条都是一个可观察值）

| # | 判据 | 命令 / 观察 | 证据标注 |
| --- | --- | --- | --- |
| A1 | 同角色两个成员都 `idle` 且收件箱空时，投递落**先 spawn** 的那个；两收件箱深度 `1 / 0`。**反例**：唯一 `idle` 恰是发送方时不自投——落同序下一个 live，发送方深度 `0` | `pytest tests/test_team_role_addressing.py -k "two_idle_members_take_the_first or sender_is_never_picked"` | inferred（顺序取自插入序，见 A9；反例取 F4 已裁口径） |
| A2 | 同批两次 `send_message(role=…)` 落**两个不同**实例，各自深度 1，无重复无丢失。**反例**：发送方自己是唯一 `idle` 时，两条都按档二排到同序首个非发送方，发送方深度 `0`、无丢失 | 同上 `-k concurrent_double_send` | inferred（反例取 F4 已裁口径） |
| A3 | 全 `running` 时落同序首个 live，`OK`，消息在它下一边界成 `user/message(source.kind="agent")` | 同上 `-k all_busy` | inferred |
| A4 | 无活实例 → 结果词恰为 `TEAM_ROLE_UNKNOWN`，双方日志 `last_seq` 与 `sha256` 不变 | 同上 `-k without_a_live_instance` | judged（**F1 已裁**，人裁 2026-12-23） |
| A5 | `to` 与 `role` 同给 / 都不给 → `TOOL_ARGS_INVALID`；`to="role:worker"` → `TEAM_TARGET_UNKNOWN` | 同上 `-k mutually_exclusive` | measured（既有词表） |
| A6 | `wait_agent` / `interrupt_agent` / `team_stop` 键集不含 `role`，传 `role` → `TOOL_ARGS_INVALID` | 同上 `-k take_no_role` | measured（`extra="forbid"` 既有行为） |
| A7 | 投递前后双方日志 `sha256` 与 `replay` 逐字节相同；接收方落账后 `seq` 连续、发送方只有一对 `tool` 记录 | 同上 `-k "writes_nothing or only_writer"` | measured（ADR-0072 载体不变） |
| A8 | 缺省标签 = preset（无 preset 时 `default`）；`list_agents.role_label` 可见；`send_message(role=…)` 命中它 | 同上 `-k default_role_is_the_preset` | judged（**F2 / F3 已裁**，人裁 2026-12-23） |
| A9 | 候选顺序 = `HostState.children` 插入序，与状态无关 | 同上 `-k two_idle_members_take_the_first` | measured（`session/host.py:383-401`） |
| A10 | 冻结面：`protocol == 1`、事件词表快照不变、`GET /sessions` 与详情仍十键、`session/start` 无角色键 | `pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py -q` | measured（ADR-0060/0071） |
| A11 | 参数形状错（标签不合模式、二选一不成立）不产生子会话、不写日志 | 同 A5 / A6 | measured |
| A12 | `[subagent.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`，不起会话（`default` 是保留角色值） | `pytest tests/test_subagent_presets.py -k preset_named_default` | inferred（由 `config/assembly.py:119-121` 现有校验路径推出；F2 已裁） |

**门禁**（apply 收尾）：`ruff format --diff` / `ruff check` / `mypy --strict` / `coverage run → combine → report --fail-under=94` 四道退出码 0；`openspec validate agent-team-role-addressing --strict` valid；`openspec validate --all --strict` 与基线失败集合逐项相同（2026-12-23 实测基线 **30 红 / 21 绿（51 items）**）。表里的 `-k` 选择子与 `tasks.md` 写的测试名一一对应，apply 时测试名照 `tasks.md` 落地；改名要同步改本表。

## 3. UAT 场次骨架（apply 时移到 `docs/verification/agent-team-role-addressing-uat.md`；归档前 `scripts/check-change.sh` 只认这个路径）

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
| --- | --- | --- | --- | --- | --- |
| U1 | 建两个同角色成员 | Lead 会话 `team_spawn(role="worker")` 两次 | `list_agents` 两行 `role_label` 都是 `worker`；`GET /sessions` 仍十键、无角色键 | 待填 | 待填 |
| U2 | 按角色发第一条 | `send_message(role="worker", content="…")` | 结果 `OK`、`meta` 三键、`to_session_id` 是 `w1`；`w1` 下一边界看到 `user/message(agent)` | 待填 | 待填 |
| U3 | 两个都忙时发 | 两个成员都在 `running` 时发一条 | `OK`，落 `w1`，它本轮收尾后新轮里看到消息；`w2` 日志不变 | 待填 | 待填 |
| U4 | 角色不存在 | `send_message(role="ghost", content="…")` | `TEAM_ROLE_UNKNOWN`；两侧日志 `last_seq` 不变 | 待填 | 待填 |
| U5 | 不扩的工具面 | 对 `wait_agent` / `interrupt_agent` / `team_stop` 传 `role` | 三次都 `TOOL_ARGS_INVALID`，无收尾、无打断 | 待填 | 待填 |
| U6 | 发送方不被自己选中 | 成员 `w1`（`role_label="worker"`，`idle`）自己调 `send_message(role="worker", content="…")`；另一同角色 `w2` 在跑 | 落 `w2`（`meta.to_session_id` 非 `w1`），`w1` 收件箱保持 0；若团队里只有 `w1` 一个 `worker`，结果是 `TEAM_ROLE_UNKNOWN` 且两侧日志不变 | 待填 | 待填 |

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`；判决栏不得由实现者预填（ADR-0050）。**人专场次**：预计 0 个（宿主数据面与工具面，无 tty、无屏幕观感）；若实测出现，先问人「继续代跑还是人来跑」。

**不验**：壳上的角色展示（C-11）、跨重启的角色恢复（阶段二）、按角色选模型（BL-10）、角色级预算（BL-02）。

## 4. 回滚演练（apply 收尾做一次）

`git revert` 整支 change → 重跑 A5/A6/A10/A12：`role` 字段消失后 `send_message(to=…)` 逐字段回到基线，`TEAM_ROLE_UNKNOWN` 不在 `ToolOutcome` 词表里，`presets.default` 重新变成合法配置，历史日志不需要重新解释（角色从不落盘）。

## 5. 与三阶段路线的关系

本 change 是路线阶段一的**第一件**；阶段一的第二件是「快照 `status` 写死 `running`」的独立小 change。C-11 / SSE 预算 / 团队预算（BL-02）**都不是阶段一的准入条件**，归属见 `docs/agent-team/01-roadmap.md` §5。阶段二 / 三的入口门槛不在本文的判据范围内。
