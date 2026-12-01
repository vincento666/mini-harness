# E1 UAT 独立子代理执行记录

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**授权**：用户要求「UAT 代我派独立子 agent 跑，独立上下文判决，必要时才需要我补」。
**执行**：子代理 A 跑场 1 / 2 / 6；子代理 B 跑场 3 / 4 / 5；第三个独立子代理只读判决。

## 逐场结论

| 场 | 判定 | 证据 |
|---|---|---|
| 1 三任务 mock | PASS | 3/3 `success=true`，21 字段，split 正确，`replay=0`；运行前后 `src/`、`tests/`、`scripts/eval/tasks/` 索引未变 |
| 2 未知任务 / 失败 check | PASS | 未知任务 `exit=2` 并列出可用任务；临时失败 check 使 `success=false`、`valid=false`，未把模型自报当成功 |
| 3 真实基线只读 | PASS WITH FINDINGS | 三份报告 21 字段、split 正确、`success=true`、`replay=0`、无密钥；steps / tool_calls / tokens 可从 JSONL 复算；`first_token_ms=null`，上下文/并发/压缩字段为占位 0 |
| 4 复核写回 | PASS WITH FINDINGS | 真实副本复核后 `valid=true`，mock 副本仍 `false`，缺字段报告被拒绝；复核只校验字段存在，不校验类型 |
| 5 用报告做判断 | FAIL | 两次 mock 除 `wall_clock` 外一致；但报告只能回答通过与否 / token / 端到端耗时，不能回答「更快 / 更省 / 更稳」 |
| 6 无 key + 近似断网 | PASS | 清空三个 key + 死代理后 mock 3/3 成功；`sandbox-exec` 禁网下 `curl` 对照 exit 7，mock 仍成功 |

## 执行中发现并已修复

提交 `bb68bff`：

- `redact()` 的 `sk-` 正则误伤临时路径（`…-task-jfob…` 被截断），已收窄为带前置边界的模式。
- `report.md` 补 `provider` 行。
- `--review-report` 增加 21 字段完整性校验；缺字段返回 2。

修复后 16 passed；子代理复验场 1 / 2 / 4 / 6 通过。

## 判决

独立判决：**5.2 暂不能勾选**。场 5 的核心缺口是报告无法支撑「更快 / 更省 / 更稳」：

1. `first_token_ms` 为 `null`；`peak_context` / `compaction_count` / `bytes_saved` / `max_concurrency` / `approvals` / `denials` 是硬编码占位 0。
2. 无单价 / 成本字段；token 只能给量，不能给钱。
3. 每任务只有 1 个样本，无重复运行方差。
4. `wall_clock` 混入 check / replay / 进程启动，不是模型时延。

真实报告与命令见 `docs/verification/eval/2026-12-01/` 与 `docs/verification/e1-eval-runner-real-endpoint.md`；子代理原始记录在 `.tmp/uat-e1/`（临时，不入库）。
