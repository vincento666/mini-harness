# 验证契约

**日期**：2026-12-08。人审已过（proposal 的「已裁」），apply 完成后据此验收。

## 目标

`minihns host` 可以安全地在本机反代或跨机部署下使用：来源先于身份、远程强制 TLS 与 OS 写拒绝、token 可轮换、资源有上限。

## 可观察行为

1. 启动门槛：通配地址、hostname、TLS 半套、坏证书、非 loopback 无 TLS、远程可达无 `--os-write-deny`、远程可达给 `--allow-danger-full-access`、非法 `--trusted-host`、相同双 token——都退出 2，且不建日志、不占端口。
2. 来源栅栏：`Host` 必须是 loopback / 绑定地址 / trusted-host；`Origin` 必须同 authority；`Origin: null`、跨站 Fetch、缺 Host 被拒；`/health` 同样受 Host 栅栏；CORS 只回显允许的 origin，不下发 `*`。
3. token：current 与 previous 两个都可用；错误 token 401，连续失败第 11 次 429；token 不进日志/argv。
4. 资源上限：请求体 >1 MiB 413；变更类 120/min 后 429 + `Retry-After`；SSE 每会话 4、全局 8 后 429；慢读者队列 1024 条后标记并在下一轮检查时写 `stream/end(slow_consumer)` 断开。
5. 远程工作区固定：启动期 `--workspace`（缺省 cwd）写入会话默认值，请求体带另一个路径被 400 拒绝；缺省请求使用固定值。
6. 本地行为不变：loopback 默认、既有 token、`run`/`chat`/`serve` 的 flag 表不变；`serve` 不获得远程语义。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：`tests/test_host_remote.py` 的启动门槛组（8 条）与 `test_host_remote.py::test_run_does_not_know_host_only_flags` |
| 2 | seam ②/⑥：`tests/test_host_trust.py` 的 Host/Origin 单元组；`test_host_remote.py::test_trusted_host_fence_and_cors`（含缺 Host 与 `/health`） |
| 3 | seam ⑥：`test_rotation_window_accepts_both_tokens`、`test_identical_rotation_tokens_are_rejected`、`test_auth_failure_rate_limit`；装配层 token 只从环境变量读，日志只记变量名（既有判据） |
| 4 | seam ⑥ + ②：`test_request_body_over_one_mib_is_413`、`test_mutating_rate_limit_and_retry_after`、`test_per_session_sse_limit_is_four`、`test_global_sse_limit_is_eight`；`test_host_trust.py::test_slow_reader_queue_is_bounded_and_marked` 与 `SlidingWindow` 组；`test_host_slow_consumer.py` 把队列上限压到 2、在同步突发里打满，断言真的发出 `stream/end(slow_consumer)` |
| 5 | seam ⑥：`test_remote_workspace_is_fixed_at_startup` |
| 6 | 既有：`tests/test_cli_run.py` 的 `_RUN_SWITCHES`、`tests/test_cli_serve.py`、`tests/test_cli_host.py` 全量 |

## 坏法清单（变异种子）

1. 通配/映射通配仍能绑定（只判字符串 `0.0.0.0`）。
2. 远程可达漏判（只看非 loopback、漏 `--trusted-host`），或漏强制写拒绝。
3. Host 栅栏在 token 之后才判（或用 `X-Forwarded-*` 建立信任）。
4. `Origin: null` 放行 / 只校验非空。
5. trusted-host 不归一化（zero-padded 端口、percent-encoding 混过）。
6. 限流窗口按总次数而非每分钟（不滑窗），或鉴权失败不单列。
7. SSE 计数器只加不减（第二个连接就被拒）。
8. 远程工作区只在默认值层做、请求体仍能覆盖。
9. 坏证书时回退明文监听。

## 不验什么

- 多用户/多租户、账号体系。
- 证书自动续期、ACME。
- 反代后面的真实公网域名与 DNS。
- 慢读者的 1024 条积压黑盒复现（读者完全不读时内核缓冲会吸收数据；机制由 `test_host_slow_consumer.py` 的确定性积压判据钉住，真实断开由 UAT 场次观察）。
- `serve` 的远程语义。
- Windows 远程（明确不可用）。

## 待裁决

无（proposal 的「已裁（2026-12-08）」已锁定 token B、TLS A、限流 A、慢读者 A、拒绝通配、`Origin: null` 403、远程固定 workspace）。
