# e1-task-validity 变异测试

**日期**：2026-12-02。基线：`scripts/eval/tests/test_runner.py` 38 passed。每个变异后运行相关测试，记录变红的用例；随后手工还原并确认回到基线（未用 `git checkout`，工作区还有本轮未提交改动）。

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| 1 | oracle 篡改不设防 | 删除 `validate_task` 里 `task_digest(task_dir) != digest` 分支，只看向 check 退出码 | `test_validate_tasks_rejects_oracle_mutating_task_files`（verdict 仍 fail，但 reason 变成 `null run passed check`，篡改未被单独识别） |
| 2 | null 误判 | `if null_exit == 0` 改为 `if null_exit == 0 and False`，null 通过不再判失败 | `test_validate_tasks_rejects_null_pass`（`validate_tasks` 返回 0） |
| 3 | digest 漏算 check.py | `task_digest` 的文件表删掉 `("check.py", ...)` | `test_digest_tracks_content_but_not_oracle`（改 check 后 digest 不变）与 `test_validate_tasks_rejects_oracle_mutating_task_files`（篡改 check 后 digest 不变，未被发现） |
| 4 | compare 忽略 digest | digest 比较条件加 `and False` | `test_compare_rejects_digest_mismatch`（退出 0 而非 2） |

另做一条输入删除检查（不是代码变异，是任务有效性反向判据）：把 `fix-tests` 复制到 `/tmp` 并删掉 `workspace/test_calc.py`，再跑 `validate_tasks` → 退出 1，`oracle_exit=5`（pytest 无测试），verdict `fail`，reason `check.py exit 5 after oracle`。

**结论**：4 个代码变异全部被至少一条测试杀死，删除输入后验证必红；还原后 `test_runner.py` 38 passed，工作区无残留变异改动。
