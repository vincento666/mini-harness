# full-access-mode：变异测试一轮

**日期**：2026-12-18。**基线**：`integration/nightly-2026-12-18` @ `08ed1b7`。每个变异改坏一处实现、跑对应判据、记录哪些测试变红，然后还原。

| # | 变异（改法） | 观察到的红 | 结论 |
|---|---|---|---|
| M1 | `scripts/portable/start.sh` 的 host 命令删掉 `--allow-danger-full-access` | `desktop/test/portable-permissions.test.mjs`：`not ok 1 - start.sh 拉起 host 时下发完全访问与自动审批许可`（`# fail 1`） | 杀死 |
| M2 | `scripts/portable/start.cmd` 的 host 参数表删掉 `--allow-auto-approval` | 同一文件的 `not ok 3 - start.cmd 拉起 host 时下发完全访问与自动审批许可`（`# fail 1`） | 杀死 |
| M3 | `session/host.py::create_session` 里把 `allow_danger_full_access=state.allow_danger_full_access` 改成 `False` | `tests/test_cli_host_permission.py::test_full_access_writes_outside_the_workspace_without_approval`：`400 INVALID_ARGUMENT: danger-full-access 需要服务器启动时显式给 --allow-danger-full-access`（`1 failed`） | 杀死 |

还原后各判据回到绿：`desktop/test/portable-permissions.test.mjs` 4/4；`tests/test_cli_host_permission.py` 23 passed。

判据口径：M1/M2 钉的是启动器确实下发许可（值），M3 钉的是宿主按许可放行到「工作区外写真的落地」这一执行层事实，而不是只看 `/health` 的两个布尔。
