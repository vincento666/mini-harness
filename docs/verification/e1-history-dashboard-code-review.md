# e1-history-dashboard — 两轴代码复核

**日期**：2026-12-03　**复核者**：独立子代理（只读；输入为 spec / tasks / `git diff main...HEAD` / README 报告字段契约）。

## 子代理裁决（原文）

```text
verdict: PASS WITH FINDINGS
medium | scripts/eval/history.py:304 | rglob 把安全 canary 的合成 report.json 与 attack/clean 子报告各算一次 trial，同一次运行被计 3 次，成功率被重复放大（真实根目录已复现，验收文档仅记为限制），违反 Scenario 1「不重复计数」。
medium | scripts/eval/history.py:73 | config 仅按 label 归组，break_harness/run_args 不同的臂（真实数据 4 个 factorial 臂与 gaia/tau budget 变体）全并入 default，by_config 与按配置聚合失真，不符 README「按 (commit,task,config) 聚合」。
low | scripts/eval/tests/test_history.py:84 | Scenario 3 只断言退出码 0 与 history.json 字段，未断言 stdout/HTML 的回退提示；2.3 的页面显示也只断言 index.html 存在，删掉提示或段落测试仍绿。
```

## 处置

| # | severity | 处置 | 证据 |
|---|---|---|---|
| 1 | medium | **接受并修复**：`clean/` / `attack/` 子报告在存在同级合成报告时跳过，计入 `security_subreport`；新增 `test_security_subreports_are_not_counted_twice` | 真实数据 105 → 103 trial；变异 #2 同时杀死该判据 |
| 2 | medium | **接受并修复**：配置身份 = `label` + `break_harness` + `run_args`；新增 `test_run_args_make_distinct_configs` | 真实数据 config 由 2 组展开为 9 组 |
| 3 | low | **接受并修复**：baseline 测试断言 HTML 含「回退，仅提示，不阻断」；天花板测试断言 `<td>solved</td><td>2</td>` | `uv run pytest scripts/eval/tests/test_history.py -q` |

## 修复后复验

- `uv run pytest scripts/eval/tests -q`：132 passed。
- 五个变异在 7 条 history 判据上重跑，全部被杀死（见 `e1-history-dashboard-mutation.md`）。
- 真实报告重新生成：103 收录 / 22 跳过 / 成功率 76.7% / 9 个 config（见 `e1-history-dashboard-real-endpoint.md`）。
