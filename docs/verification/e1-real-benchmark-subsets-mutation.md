# e1-real-benchmark-subsets 变异测试

**日期**：2026-12-02　**跑法**：每次只改一处实现 → `uv run pytest scripts/eval/tests/test_external.py -q` → 记录变红的测试 → 还原并回到 9 passed。

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| M1 | DB 哈希加盐 | `common.consistent_hash` 在 `str(value)` 后追加 `b"x"` | `test_consistent_hash_matches_official_shape`、`test_tau_check_terminal_state` |
| M2 | manifest 哈希不符静默通过 | `common.verify_files` 把 mismatch 的 `raise` 换成 `return` | `test_verify_files_detects_tamper` |
| M3 | τ-bench check 永不失败 | `templates/tau_check.py` 不匹配时打印但仍 `return 0` | `test_tau_check_terminal_state` |
| M4 | GAIA 归一化不去小写 | `templates/gaia_check.py` 去掉 `.lower()` | `test_gaia_check_matches_official_normalization`、`test_gaia_check_offline` |
| M5 | GAIA 列表长度不校验 | `templates/gaia_check.py` 把 `len(gt) != len(ma)` 判据换成 `if False` | `test_gaia_check_matches_official_normalization` |
| M6 | `oracle: absent` 失效 | `run.py::validate_task` 的条件改成永不成立的字符串 | `test_validate_task_oracle_absent` |
| M7 | runner 忽略 `--tasks-root` | `run.py::main` 非 validate 路径改回 `discover_tasks(TASKS_ROOT)` | `test_runner_tasks_root` |

**结论**：7/7 全部被至少一条测试杀死；无存活变异。还原后 `test_external.py` 回到 **9 passed**。
