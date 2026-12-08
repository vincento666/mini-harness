# host-static-assets：变异测试一轮

**日期**：2026-12-08。**基线**：`d237de0`（1350 passed / 7 skipped，覆盖率 96.15%）。
每个变异都改坏实现 → 跑全量 `pytest -q` → 记录变红的测试 → 还原并确认 `git diff` 为空。

| # | 变异 | 改法 | 变红的测试 | 结论 |
|---|---|---|---|---|
| M1 | 去掉静态鉴权豁免 | 鉴权条件删掉 `not self._static_exempt(request)` | `test_static_assets_are_served_without_a_token`、`test_the_exemption_does_not_widen_to_api_or_other_methods`、`test_traversal_and_unknown_extensions_are_rejected`、`test_a_symlink_outside_the_root_is_rejected` | 杀死 |
| M2 | 去掉根外围栏 | `if not target.is_relative_to(root) or not target.is_file()` → `if not target.is_file()` | `test_traversal_and_unknown_extensions_are_rejected`（`..%2f..%2f` 变成 200）、`test_a_symlink_outside_the_root_is_rejected` | 杀死 |
| M3 | 白名单改成兜底类型 | `_STATIC_MIME.get(ext)` → `.get(ext, "application/octet-stream")` | `test_traversal_and_unknown_extensions_are_rejected`（`x.bin` 变成 200） | 杀死 |
| M4 | 路由退回单段 | `/assets/{path:.+}` → `/assets/{path}` | `test_static_assets_are_served_without_a_token`（嵌套 `langs/zh.js` 404） | 杀死 |
| M5 | 405 改成 200 | 静态路径方法不匹配时返回 `status=200` | `test_the_exemption_does_not_widen_to_api_or_other_methods` | 杀死 |
| M6 | 去掉 no-store | 删除 `index.html` 的 `Cache-Control: no-store` | `test_static_assets_are_served_without_a_token` | 杀死 |
| M7 | 豁免扩成粗前缀 | `path.startswith("/assets/") and len(...)` → `path.startswith("/assets")` | `test_the_exemption_does_not_widen_to_api_or_other_methods`（`/assets` 从 401 变 404） | 杀死 |
| M8 | manifest 类型写错 | `.webmanifest` → `application/json` | `test_static_assets_are_served_without_a_token` | 杀死 |

**存活的变异**：无（8/8 全杀）。

**没做的变异**：把启动校验移到 bind 之后。这个改法会让进程继续常驻，全量测试挂起而不是变红；
它由 `test_a_bad_static_dir_fails_before_binding` 的「占用端口 + 坏目录」用例直接覆盖，
不拿一个会挂起的 dud mutant 充数。

**还原确认**：最后一个变异还原后 `git diff --stat` 为空；`tests/test_cli_host_static.py` 8 passed。
