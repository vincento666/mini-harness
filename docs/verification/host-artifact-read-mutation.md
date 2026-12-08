# host-artifact-read：变异测试一轮

**日期**：2026-12-08。**基线**：`8c4f82e`（1358 passed / 7 skipped，覆盖率 96.26%）。
每个变异改坏实现 → 跑全量 `pytest -q` → 记录变红的测试 → 还原并确认 `git diff` 为空。

| # | 变异 | 改法 | 变红的测试 | 结论 |
|---|---|---|---|---|
| M1 | 去掉工作区围栏 | `if not target.is_relative_to(root):` → `if False:` | `test_paths_are_fenced_and_session_logs_are_denied`、`test_a_symlink_outside_the_workspace_is_rejected`（符号链接读到 200） | 杀死 |
| M2 | 越界返回 404 | 围栏分支改 `ARTIFACT_NOT_FOUND` | 同上两条（期望 400，实得 404） | 杀死 |
| M3 | 不拒绝 session-dir | `if target.is_relative_to(self._session_root):` → `if False:` | `test_paths_are_fenced_and_session_logs_are_denied`（日志变 415） | 杀死 |
| M4 | 主动内容真实类型 | `html` → `text/html`、`svg` → `image/svg+xml` | `test_media_types_and_headers` | 杀死 |
| M5 | 未知扩展名兜底 | `return None` → `return "application/octet-stream"` | `test_media_types_and_headers`（`raw.bin` 变 200） | 杀死 |
| M6 | 405 改成 200 | 静态/工件的 `HTTPMethodNotAllowed` 分支 → `status=200` | `test_methods_and_zero_writes`、`test_the_exemption_does_not_widen_to_api_or_other_methods` | 杀死 |
| M7 | 只认活会话 | 索引分支 `return Path(raw)` → `return None` | `test_live_and_ended_sessions_serve_their_own_workspaces`（已结束会话 404） | 杀死 |
| M8 | 工作区根不 resolve | `root = workspace.resolve()` → `root = workspace` | `test_a_symlinked_workspace_root_is_resolved`（合法读取变 400） | 杀死 |

**存活的变异**：无（8/8 全杀）。

**说明**：M1 里编码斜杠用例实际落到 `tmp/../secret.txt`（不存在）而返回 404，真正杀掉围栏的是
符号链接用例；这与 design「`..%2f` 与符号链接都是围栏判据」一致，但变异记录如实写清是哪条
测试杀死的。

**还原确认**：最后一个变异还原后 `git diff --stat` 为空；`test_cli_host_artifacts.py` +
`test_cli_host_static.py` 共 16 passed。
