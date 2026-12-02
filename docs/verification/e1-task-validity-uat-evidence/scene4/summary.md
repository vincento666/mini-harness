# 场 4：三层一致读数（fix-tests）

| 层 | 证据文件 | 关键读数 | 判据 |
|---|---|---|---|
| oracle 基线 | `baseline-validation.json`（来自 `.tmp/eval-validate/validation.json`） | `tasks["fix-tests"].oracle_exit = 0`、`null_exit = 1`、`verdict = pass`、`reason = null` | 要求 oracle_exit=0 → **满足** |
| null 报告 | `null/report.json`（本次新跑，`--mode null`） | `mode = null`、`success = false`、`valid = false`、`digest = 012cab4e...` | 要求 success=false → **满足** |
| 真实报告 | `real-report.json`（来自 `.tmp/eval-real-task-validity/report.json`） | `mode = real`、`provider = openrouter`、`success = true`、`digest = 012cab4e...` | 要求 success=true → **满足** |

三层 digest 一致：`012cab4e411ce739c1f7cde93c7ab83d05836e940cf0b9210b356f06f504ac3b`。

结论：oracle 能过 check、空工作区过不了 check、真实模型能过 check，三层读数自洽。
