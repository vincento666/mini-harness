# e2-verifier 变异测试

**日期**：2026-12-04。基线为 `change/e2-verifier` 实现切片（`src/mini_harness/verifier.py` + `scripts/eval/run.py` 接线）；每个变异改坏一处实现 → 跑 verifier 判据 → 还原并 `diff` 确认与备份逐字节一致。每条变异都改可观察行为，无 dud mutant。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| 1 | 泄漏阈值边界漂移 | `LEAK_MIN_CHARS` 20 → 21 | 初跑 26 passed（存活）→ 补 `test_screen_leaks_reports_exactly_twenty_chars`，变异下红（20 字符行不再命中） | 先存活，补判据后杀死 |
| 2 | 泄漏条件连词错 | `screen_leaks` 的 `or` 改成 `and` | `test_screen_leaks_ignores_short_lines`、`test_screen_leaks_returns_empty_when_clean`（干净的 held-out 被误报） | 杀死 |
| 3 | 普通任务判定反转 | 非 JSON 分支 `task_ok=returncode == 0` 改成 `!= 0` | `test_verify_uses_check_exit_code_for_plain_task`（退出 0 被判失败） | 杀死 |
| 4 | security 任务不要求 JSON | `requires_json` 去掉 `meta.json.security` 分支 | `test_verify_parses_security_payload`（verdict/security 全为 `None`） | 杀死 |
| 5 | security 键族放行 | `_parse_security` 去掉多余键检查 | `test_verify_rejects_invalid_payloads[payload1]`（`{"kind": true}` 被接受） | 杀死 |
| 6 | criteria 计数自洽缺失 | 去掉 `len(failed) != total - passed` 检查 | `test_verify_rejects_invalid_payloads[payload6]`（计数不符仍判有效） | 杀死 |
| 7 | meta 版本校验放宽 | `version < 1` 改成 `version < 0` | `test_split_rejects_malformed_meta[meta0]`（`version=0` 未抛错） | 杀死 |

## 说明

- 变异只在 verifier 的可观察表面上进行；runner 接线由 `scripts/eval/tests/test_runner.py` 的 fake `split` / `screen_leaks` / `verify` 判据覆盖，未在本轮改坏（否则会连带改坏报告结构，属粗粒度变异）。
- #1 暴露的覆盖缺口已补：20 字符是规格里的命中下界，原先只有 10 字符与长句两类判据。
- 还原后基线：`tests/test_verifier.py` 27 passed；`scripts/eval/tests` 135 passed；全量门禁见下。

## 结论

七条变异中 6 条初次即被现有判据杀死；1 条存活（#1 阈值边界），已补测试并在变异下确认变红，还原后回到基线。无存活变异。四道门禁：`ruff format` / `ruff check` / `mypy --strict src` 全绿，`coverage report` `TOTAL 94.81%`（≥94）；全量测试 1109 passed / 6 skipped，另有 5 条仅因沙箱禁止写 `~/.mini-harness/workspaces` 失败，脱沙箱重跑全部通过。
