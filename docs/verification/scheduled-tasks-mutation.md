# scheduled-tasks：变异测试（一轮）

- 时间：2026-12-18（Asia/Shanghai）
- 被测基线：调度栈顶 `783bef32`（20 支 `change/scheduler-0.1.5-v2-*` 线性栈顶；见文末「基线偏差」）
- 判据命令：`uv run --no-sync pytest -q --tb=no <对应测试文件>`
- 环境：Python 3.13.5、uv 0.12.5；`UV_DEFAULT_INDEX=https://pypi.org/simple uv sync --all-groups` 装依赖；未改仓库配置。
- 结果：**15/15 全杀，无存活变异**。每个变异后 `git checkout -- <file>` 还原，`git status --short` 回到干净。

## 变异清单

| # | 面积 | 变异（改坏一处） | 被杀的判据（红） | 判决 |
|---|---|---|---|---|
| M1 | cron 表达式 | 删掉周字段 `7 → 0` 的折算（`if False and 7 in weekdays`） | `TestParseCron::test_sunday_seven_folds_to_zero`（`(7,) != (0,)`） | KILLED |
| M2 | cron 表达式 | 日与周都限定时把「或」改成「与」（`day_ok and weekday_ok`） | `TestNextRun::test_day_and_weekday_are_or`（下一次变成 2027-08-13） | KILLED |
| M3 | DST 春季缺口 | `_localize` 去掉往返校验（缺口墙钟不再返回 `None`） | `TestNextRun::test_spring_forward_gap_is_skipped`（返回 03-08 07:30Z） | KILLED |
| M4 | DST 秋季回拨 | `_localize` 的 `fold=0` 改成 `fold=1` | `test_fall_back_runs_once`、`TestDst::test_fall_back_does_not_double_run` | KILLED |
| M5 | interval 表达式 | 分钟单位系数 `60 → 1`（`15m` 变 15 秒） | `TestParseInterval::test_units[15m-900]` | KILLED |
| M6 | interval 表达式 | 零间隔不再报错（`seconds <= 0` → `seconds < 0`） | `TestParseInterval::test_bad_interval_is_error[0m]`（未抛 `ScheduleError`） | KILLED |
| M7 | store 落盘 | 去掉临时文件的 `_chmod(0600)` | `TestPermissions::test_file_is_0600_and_dir_is_0700`（`420 != 384`） | KILLED |
| M8 | store 坏记录 | 单条坏记录只丢自己不报数（原因返回 `None`） | `TestBadFile::test_one_bad_record_drops_only_itself` | KILLED |
| M9 | runtime 补跑 | 到期后不消费计划时刻（删掉 `last_slot = moment`） | `test_missed_days_run_once_only`、`test_missed_intervals_run_once_only`、`test_last_slot_survives_restart`、`TestDst::test_fall_back_does_not_double_run` 等 5 条 | KILLED |
| M10 | runtime 单飞 | 关掉在途守卫（`if False and self._inflight is not None`） | `TestBusy::test_same_task_skips_while_running`、`test_other_task_skips_while_running` | KILLED |
| M11 | runtime 连续失败暂停 | 阈值比较 `>=` 改成 `>`（第 3 次失败不暂停） | `TestFailures::test_three_failures_pause_the_task`（`True is False`） | KILLED |
| M12 | runtime 跳过语义 | 忙时跳过也把连续失败 +1 | `TestBusy::test_skip_does_not_count_as_failure`（`1 != 0`） | KILLED |
| M13 | trigger 注入 | `run_task` 投递消息时删掉 `trigger={"kind":"schedule","id":...}` | `TestRunTask::test_runs_a_fresh_session_with_trigger`（`KeyError: 'trigger'`） | KILLED |
| M14 | store 坏文件 | 坏 JSON 不再降级，直接重新抛出 | `TestBadFile::test_corrupt_json_degrades_with_reason`（`JSONDecodeError`） | KILLED |
| M15 | model 记录解析 | 缺省 `enabled` 从「非 false 即 true」改成「必须显式为 true」 | `TestPayload::test_defaults_for_minimal_record`（`False is True`） | KILLED |

## 观察

- **补跑（M9）由 5 条判据交叉覆盖**：`last_slot` 不消费会同时破坏「错过只补一次」「重启不重跑」「DST 回拨不重跑」，说明该状态是这套机制的单点真源，不是某一条测试的自指。
- **DST 两条方向各自有判据**：春季缺口（M3）与秋季回拨（M4）分别被杀，没有用「时区换算」一条笼统判据糊过去。
- **跳过与失败是两个语义**：M12 把跳过计入连续失败会立刻撞上「跳过不计失败」；M11 又单独守暂停阈值，二者不互相兜底。
- **trigger 是外部可观察值**：M13 不靠内部字段，直接命中会话日志 `user/message.payload.trigger` 的 `KeyError`。
- 未发现语义等价的存活变异；本轮无需写「为什么等价」。M9 的 5 条红里有 1 条在输出尾部被 `tail` 截断，表中按失败计数记为「等 5 条」。

## 基线偏差（必须记录）

任务单写「v2 栈 20 支已合入 nightly，nightly 头 `c25a8cfc`」。仓库实况：`origin/integration/nightly-2026-12-18` 头确为 `c25a8cfc`，但其树里不含 `src/mini_harness/schedule/**`、`openspec/changes/scheduled-tasks/**` 与 `docs/verification/scheduled-tasks-uat.md`；20 支 `scheduler-0.1.5-v2-*` 是一个从 `a2a3435` 到 `783bef32` 的线性栈，**没有任何集成分支包含它**（`git branch -r --contains c674136` 只列出栈内分支）。因此本轮以栈顶 `783bef32` 为被测基线切出 `verify/scheduled-tasks-gates`，而不是从 `c25a8cfc` 直接切出（后者跑不了这些判据）。归档前需先把 20 支栈合入 nightly，验收才对本 change 生效。
