# m15b-write-deny 变异测试一轮

**日期**：2026-12-08 · **平台**：macOS（Seatbelt 真执行）。每次变异只改一处实现，跑
`tests/test_write_deny.py` 与 `tests/test_cli_os_write_deny.py`（必要时加 `tests/test_cli_run.py`），
记录变红的判据，然后还原并确认 `git status` 只剩本轮正常改动。

| # | 变异 | 改法 | 哪些测试变红 | 结论 |
|---|---|---|---|---|
| 1 | 可写根漏掉工作区 | `writable_roots` 首项改成 `[os.path.realpath(workspace)][1:]`（空清单） | `test_seatbelt_profile_lists_exactly_the_writable_roots` | 杀死；真实写测试因工作区落在系统临时目录里、临时根仍放行而未红——由 profile 判据钉住清单值 |
| 2 | `danger-full-access` 也被包装 | runner 条件从 `os_write_deny and sandbox == "workspace-write"` 改成 `os_write_deny` | `test_danger_full_access_bypasses_the_layer`（seam ② 与 seam ⑥ 两条） | 杀死 |
| 3 | 探针失败后 fail open | `assemble` 的 `except SandboxUnavailable` 改成 `pass`（不返回 Failure） | `test_a_failed_probe_rejects_startup_before_the_log` | 杀死 |
| 4 | 可写根扩大一层 | `writable_roots` 首项改成 `os.path.realpath(os.path.join(workspace, ".."))`（父目录） | `test_seatbelt_profile_lists_exactly_the_writable_roots` | 杀死；外部写测试未红的原因同上（工作区与父目录都在临时区） |
| 5 | 去掉私有 PID 命名空间 | Linux argv 里删 `--unshare-pid` | `test_bwrap_argv_has_private_pid_and_writable_workspace` | 杀死（该判据在 macOS 上也跑，不依赖 bwrap 存在） |
| 6 | 去掉 `/dev/null` 放行 | Seatbelt profile 的 `(literal "/dev/null")` 删掉 | `test_seatbelt_profile_lists_exactly_the_writable_roots`、`test_seatbelt_allows_workspace_and_temp_writes_and_denies_outside`（`echo drop > /dev/null` 退出码 1） | 杀死 |

## 结论

六个变异全部被至少一条判据杀死，无存活变异。第 1、4 条的「真实写」判据没有变红，暴露了一个覆盖缺口：
真实执行测试的工作区建在系统临时目录里，临时根本身就是可写根，所以「漏掉/放大工作区根」在行为层面不可观察；
清单值由 profile 判据钉住。临时目录之外的隔离写由 `OUTSIDE_BASE`（`/private/var/tmp` 或 `/var/tmp`）覆盖。
