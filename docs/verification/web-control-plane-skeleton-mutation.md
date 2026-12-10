# web-control-plane-skeleton — 变异测试

**日期**：2026-12-10。**结论**：14 个变异，13 个被杀；1 个为 dud（可观察行为等价），不是覆盖缺口。

种子取自 `verification-contract.md` 的坏法清单。每条：改一处实现 → 跑相关 seam ⑥ 判据 → 记录红掉的测试 → 还原（`git status` 每次收尾均为 clean）。

| # | 变异 | 改法 | 结果 | 红掉的判据 |
|---|---|---|---|---|
| M1 | 反代缓冲 SSE | `body_stream` 收齐所有块后一次 `yield` | killed（判据 120 s 未结束，挂起即红） | `test_sse_is_not_buffered_causal_order`（超时） |
| M2 | 原样转发浏览器 `Host` | `headers["host"] = request.headers["host"]` | killed | `test_upstream_sees_only_server_side_semantics` |
| M3 | 透传用户令牌 | 不覆盖 `Authorization` | killed | `test_upstream_sees_only_server_side_semantics`、`test_table_driven_consistency_with_direct_host` |
| M4 | 断连后不显式关上游 | 删掉 `finally` 里的 `upstream_response.aclose()` | **dud** | 判据仍绿：任务取消会关闭 httpx 流，上游活跃流仍 1→0；可观察行为等价，保留 `aclose` 作纵深防御 |
| M5 | 上游不可达回 200 | 502 分支改 `Response(200)` | killed | `test_unreachable_upstream_is_502_envelope` |
| M6 | 上游错误改写成 502 | 4xx/5xx 先返回 502 | killed | `test_upstream_errors_pass_through_unchanged` |
| M7 | 关掉用户鉴权 | `if not _authorized(...)` → `if False` | killed | `test_user_auth_precedes_routing_and_does_not_touch_upstream`、`test_eleventh_auth_failure_is_rate_limited` |
| M8 | 路径穿越透传 | 跳过 `_has_traversal` | killed | `test_encoded_path_traversal_is_rejected` |
| M9 | 给上游加 `X-Forwarded-For` | 转发时补该头 | killed | `test_upstream_sees_only_server_side_semantics` |
| M10 | 体量上限降到 512 KiB | 上限常量改小 | killed | `test_body_limit_boundary` |
| M11 | 给上游设 1 ms 读超时 | `read=0.001` | killed | `test_sse_is_not_buffered_causal_order` |
| M12 | SSE 加 `Content-Length` | 响应头补 `Content-Length: 0` | killed | `test_sse_is_not_buffered_causal_order` |
| M13 | 静态托管整段关掉 | `_is_static_path` 分支短路 | killed | `test_static_files_are_exempt_from_bearer_but_not_from_fence` |
| M14 | 误改 host 让直连退化 | `PROTOCOL_VERSION = 2` | killed | `test_protocol_and_capabilities_are_unchanged`、`test_host_standalone_without_control_plane` |

## 判定与后续

- **M4 是 dud**：本轮判据观测的是「客户端断连后上游活跃流 5 s 内回落」，取消链路本身已达成；显式 `aclose` 只在正常完成/异常路径上提前释放连接，不改这条可观察行为。若要把它变成可杀变异，需要一条观测「上游 socket 立即 EOF」的判据，收益低于成本，记入 Learning Gate 的「一次性」。
- **M14** 证明「host 零改动」不靠自觉：只要 host 的可观测行为退化，独立调试回归与协议冻结判据就会红。
- 收尾前 `git status --short` 为 clean，所有变异均已还原；随后重跑四道门禁（1485 passed / 7 skipped，覆盖率 `TOTAL 94.76%`）。
