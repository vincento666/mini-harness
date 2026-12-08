# host-single-user-remote 变异测试一轮

**日期**：2026-12-08 · **平台**：macOS。每次变异只改一处实现，跑对应判据，记录变红的测试，然后还原并确认 `git status` 只剩本轮正常改动。

| # | 变异 | 改法 | 哪些测试变红 | 结论 |
|---|---|---|---|---|
| 1 | 来源栅栏失效 | `_source_allowed` 开头直接 `return True`（Host/Origin 检查变成死代码） | `test_trusted_host_fence_and_cors`（evil Host 得到 200） | 杀死 |
| 2 | `Origin: null` 放行 | `_source_allowed` 的 Origin 判断改为 `origin is None or origin == "null" or ...` | `test_trusted_host_fence_and_cors`（null 得到 200） | 杀死 |
| 3 | trusted-host 校验放水 | `parse_trusted_hosts` 对非法条目不再返回 `None`，直接塞回原串 | `test_trusted_hosts_are_all_or_nothing` | 杀死（CLI 层用例因远程门槛先返回 2，未单独区分，单元判据钉住） |
| 4 | 远程门槛漏掉 trusted-host | `remote = not loopback or bool(trusted)` → `remote = not loopback` | `test_remote_gates_require_write_deny_and_forbid_danger_full_access`（测试挂起到被手动终止，判据不通过） | 杀死（非干净失败：该用例会起一个真实 host 并等待退出；已记录） |
| 5 | 远程工作区不固定 | `_create_session` 的工作区比较改成恒假 | `test_remote_workspace_is_fixed_at_startup`（异路径得到 201） | 杀死 |
| 6 | 变更限流差一 | `MUTATING_RATE_LIMIT` 120 → 121 | `test_mutating_rate_limit_and_retry_after`（第 121 条得到 404） | 杀死 |
| 7 | 非 loopback 明文门槛删除 | `if not loopback and cert is None` → `if False and ...` | `test_non_loopback_without_tls_is_rejected`（stderr 变成绑定失败、没有 TLS） | 杀死 |

## 结论

七个变异全部被至少一条判据杀死，无存活变异。变异 4 的判据会挂起而不是立即失败（`_cli` 等待一个本应拒绝的常驻进程），属于用例鲁棒性缺口，已记录；不影响「变异未存活」的结论。变异 3 暴露 CLI 用例对 trusted-host 校验的间接覆盖（远程门槛先于解析失败），解析值由单元判据直接钉住。
