# E1 变异测试记录

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**基线 commit**：`c532a26`
**基线命令**：`uv run pytest scripts/eval/tests/test_runner.py -q` → **12 passed**

| ID | 变异 | 改法 | 红掉的测试 | 结果 |
|---|---|---|---|---|
| M1 | check 被绕过 | `success` 从 `check.returncode == 0` 改成恒 `True` | `test_failed_check_is_not_success` | 杀死（`assert True is False`） |
| M2 | 报告少字段 | 从报告字典删掉 `valid` | `test_mock_run_creates_report` | 杀死（写 `report.md` 时 `KeyError: 'valid'`） |
| M3 | mock 读数不确定 | `steps += 1 + (os.urandom(1)[0] % 2)` | `test_repeated_mock_runs_are_stable` | 杀死（同任务两次 `steps` 为 3 / 5；随机变异本轮第一次即红） |
| M4 | 泄漏筛查失效 | `check_leaks` 开头直接 `return 0` | `test_leak_screen_rejects_copied_held_out_text` | 杀死（`0 != 2`） |

## 还原与基线确认

- 四个变异均已还原；`git diff -- scripts/eval/run.py` 为空。
- 还原后重跑 `uv run pytest scripts/eval/tests/test_runner.py -q` → **12 passed**。
- 本轮只变异 runner 的判定与报告路径，不改内核、任务 workspace 或真实 provider。
