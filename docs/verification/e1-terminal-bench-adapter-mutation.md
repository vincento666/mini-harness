# e1-terminal-bench-adapter 变异测试

**日期**：2026-12-02。基线：`scripts/eval/tests/test_harbor_adapter.py` 7 passed。每个变异后运行同一份测试，记录变红的用例；随后 `git checkout -- scripts/eval/harbor_adapter.py` 还原并确认回到基线。

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| 1 | 去掉流式 | `build_command` 不再传 `--stream` | `test_mock_run_writes_logs_and_result`（JSONL 无 `"streamed": true`） |
| 2 | 模式脱敏失效 | `redact` 只保留 env 值替换，删掉 `SECRET_PATTERN.sub(...)` | `test_secret_pattern_is_redacted_even_when_not_in_env`（首次跑存活，补该测试后杀死） |
| 3 | 超时不杀 | `subprocess.run` 去掉 `timeout=args.timeout_sec` | `test_timeout_terminates_and_marks_result`（退出 0 而非 124） |
| 4 | adapter 自判成功 | 结果里加 `"success": True` 并写 `logs/reward.txt` | `test_mock_run_writes_logs_and_result`（出现 `reward.txt` / `success` 键） |
| 5 | fixture 不 resolve | `str(args.fixture.resolve())` 改回 `str(args.fixture)` | `test_relative_fixture_path_is_resolved_for_the_child`（子进程 cwd=workspace 找不到相对路径，退出 2） |

**结论**：5 个变异全部被至少一条测试杀死；变异 2 首次存活，已补测试并确认在变异下变红。还原后 7 passed，工作区无残留改动。
