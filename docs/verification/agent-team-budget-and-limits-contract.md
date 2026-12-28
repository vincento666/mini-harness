# agent-team-budget-and-limits（C-08）验证契约

**状态**：2026-12-21 由 propose 期口径 + apply 期实测落定；归档前冻结下面这些读数。
**判据分层**：mock 四道门禁（ruff / mypy / pytest / 覆盖率地板 94.2）+ 真实端点（OpenRouter）+ 独立代理 UAT，三半都要过。

## 被测对象

`src/mini_harness/loop/{turn_loop,settings,goal_driver}.py`（步末三维判定与词表）、`src/mini_harness/config/`（`[team.budget]` 三键与装配期校验）、`src/mini_harness/session/host.py`（运行级收尾）、`src/mini_harness/tools/subagent.py`（父结果映射）、`src/mini_harness/cli/main.py`（退出码 6）；壳侧 `shell/src/core/{groups,notify}.ts` 各一行显示映射。

## 必须成立的行为（判据）

1. **默认关**：未配置 `[team.budget]` 或三维全 0 时，`step/end` / `turn/end` / `session/end` 与基线逐点相同（`MODEL_COMPLETED` / `MAX_STEPS` / 退出码 0）。
2. **三处同词**：任一维超限，该步 `step/end`、`turn/end`、`session/end` 三处都是 `TEAM_BUDGET_EXCEEDED`，其后没有新的 `step/start`。
3. **优先级**：预算词压过 `MAX_STEPS`（轮内软上限）**也**压过 `MODEL_COMPLETED`（这一步本来要收尾）。
4. **不串轴**：无 `error/fence`、无 `error/context`、无 `error/abort`；`turn/start` 的 `sandbox` / `approval` 与基线相同；`protocol=1`、无新事件类型。
5. **父结果非成功**：成员被熔断时父 `tool/result.outcome != OK`、`subagent.stop_reason == TEAM_BUDGET_EXCEEDED`、`subagent.status` 落在既有 `SubagentStatus` 内（取 `io_failed`），父轮照常继续自己的下一步。
6. **壳投影为失败态**：熔断轮的 `endLabelOf` 是「团队预算超限」而非「已完成」，通知文案同理。
7. **退出码**：`TEAM_BUDGET_EXCEEDED` 独占退出码 6（不复用 3 围栏 / 4 溢出 / 5 中止）。

## 判据与证据等级

| # | 判据 | 执行器 | 证据等级 | 读数 |
| --- | --- | --- | --- | --- |
| 1 | 默认关零回归 | `tests/test_team_budget.py::test_the_team_step_cap_wins_over_max_steps_at_the_same_step`（对照组）、全量 1604 条 | 跑到 | 全绿；真实端点 R3 `MODEL_COMPLETED` / exit 0 |
| 2 | 三处同词 | 同上文件四条维度判据；真实端点 R1、R2、R4 | 真实应用复现 | `token 60>30`、`步数 2`、`墙钟 2.9s>1s` 三例都三处同词 |
| 3 | 优先级 | `::test_a_completing_step_still_gets_the_budget_word`、`::test_the_team_step_cap_wins_over_max_steps_at_the_same_step` | 跑到 | 绿；变异 M5/M6 被杀 |
| 4 | 不串轴 | `::test_a_budget_cut_does_not_touch_the_other_axes`、`tests/test_event_vocabulary.py` | 跑到 | 绿 |
| 5 | 父结果非成功 | `::test_a_budget_cut_member_is_not_a_success_in_the_parent_result`；真实端点 R2 | 真实应用复现 | `TOOL_IO_FAILED` + `io_failed`，父轮跑第二步 |
| 6 | 壳失败态 | `shell/tests/groups.test.ts::熔断轮显示失败态，不是已完成`、`shell/tests/core/notify.test.ts` | 跑到 | 绿；删映射行即红（`1 failed / 24 passed`） |
| 7 | 退出码 6 | `::test_the_cli_maps_the_budget_word_to_its_own_exit_code`、`::test_every_stop_reason_maps_to_an_exit_code` | 跑到 | 绿；真实端点 exit 6 |
| 8 | 墙钟读单调时钟不是 `ts` | `::test_going_over_the_wall_clock_limit_cuts_the_step_with_the_budget_word` | 推到 | 读实现 + 单元判据，未独立复现 `ts` 篡改场景 |

证据等级口径：**读到**（只读文档/实现）< **推到**（由实现与相邻判据推断）< **跑到**（本机 mock 或子进程实跑）< **真实应用复现**（真实端点/真实产物）。

## 不验证什么

- 不验证团队合计总账（成员各自记账，design §7 第 3 条；用户裁定 deferred）。
- 不验证逐成员预算、不验证成本/金额熔断（`[pricing]` 只做事后估算）。
- 不验证「成员上限抬到 8 以上」——上限仍是 8，没有对应配置键。
- 不验证壳的真实端点（壳读同一条日志，判据在 reducer 层）。

## 外部依赖与风险

- **真实端点受代理限制**：harness 按 ADR-0006 不读环境代理，必须显式 `--proxy`；不传会 120s `PROVIDER_TIMEOUT`，别误判成端点故障。
- **墙钟精度**：只在步末生效，单次 provider 调用可以越过上限（design §7 第 2 条 / F4）。
- **回滚改变历史解释**：回滚后日志里的该词被旧代码当未知 `stop_reason` 读成内核失败（design §7 第 1 条）。
- **日志未归档**：真实端点会话在沙箱 `/tmp`，不随分支走；重跑命令都在两份 verification 文档里。

## Attention

交付前证据审计：**没有**待用户注意的隐藏失败或未声明让步——三条明确没做到的事（真实端点日志未归档、`chat` 入口无真实端点、成员 8 未跑真实 9 并发）已写进 `...-real-endpoint.md` 与 `...-uat.md` 的 misses 段，未被当成已完成。残留风险按上节四条记。
