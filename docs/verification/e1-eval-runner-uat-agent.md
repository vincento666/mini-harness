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
| 3 真实基线只读 | PASS WITH FINDINGS | 三份报告 29 字段、split 正确、`success=true`、`replay=0`、无密钥；input / cache / output token 单列，`peak_context` 经日志复算为三者之和最大值；`first_token_ms` 仍 `null`，`bytes_saved` / `cost_usd` 为 `null` |
| 4 复核写回 | PASS WITH FINDINGS | 真实副本复核后 `valid=true`，mock 副本仍 `false`，缺字段报告被拒绝；复核只校验字段存在，不校验类型 |
| 5 用报告做判断 | FAIL | 两次 mock 除计时外一致；`model_latency_ms` 可看聚合延迟，token 可看用量；但无首 token、无成本、无同代码真实重复样本，不能可靠回答「更快 / 更省 / 更稳」 |
| 6 无 key + 近似断网 | PASS | 清空三个 key + 死代理后 mock 3/3 成功；`sandbox-exec` 禁网下 `curl` 对照 exit 7，mock 仍成功 |

## 执行中发现并已修复

提交 `bb68bff`：

- `redact()` 的 `sk-` 正则误伤临时路径（`…-task-jfob…` 被截断），已收窄为带前置边界的模式。
- `report.md` 补 `provider` 行。
- `--review-report` 增加 21 字段完整性校验；缺字段返回 2。

修复后 16 passed；子代理复验场 1 / 2 / 4 / 6 通过。

## 判决

独立判决：**5.2 暂不能勾选**。场 5 的核心缺口是报告无法可靠支撑「更快 / 更省 / 更稳」：

1. `first_token_ms` 为 `null`（streaming 未接入）；`model_latency_ms` 只是非流式请求→响应，不是首 token。
2. `cost_usd` 需要显式单价；本轮未传，仍为 `null`，只能比较 token 量，不能比较钱。
3. 每任务只有 1 个真实样本，无同代码重复运行方差；mock 的稳定不能替代真实波动。
4. `peak_context` 是单次非压缩请求口径；`bytes_saved` 未测。

真实报告与命令见 `docs/verification/eval/2026-12-01/` 与 `docs/verification/e1-eval-runner-real-endpoint.md`；子代理原始记录在 `.tmp/uat-e1/`（临时，不入库）。
