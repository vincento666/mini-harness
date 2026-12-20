# subagent-structured-receipt：真实端点验收

- 状态：**BLOCKED（缺密钥）**
- 时间：2026-12-20（GMT+8），分支 `change/subagent-structured-receipt@88e0c2ec`
- 原因：本沙箱没有 provider 密钥（`DEEPSEEK_API_KEY` 等均未注入），`minihns run --provider deepseek` 无法起真实模型调用；按 AGENTS.md「缺 key 时记 BLOCKED」，本轮不伪造读数。
- mock 一侧：全量门禁 1559 passed / 29 skipped、`TOTAL 94.23%`；回执的八键、三段文本、派发前失败、坏日志、CLI 历史路径都有 mock 判据。**mock 全绿不算验收**。

## 拿到 key 之后要跑的场次

| # | 命令（示意） | 观察 |
|---|---|---|
| R1 | `minihns run --provider deepseek -p "用 subagent 让子会话读 inbox.md 并总结成一句话" --yes` | 父日志那条 `tool/result` 的 `subagent` 恰为八键；`child_session_id` == 子日志 `session_id`；`stop_reason == "MODEL_COMPLETED"`；`content` 三行：摘要 / `子会话最后的文本：` / 文本 |
| R2 | 同上，但让子会话读一个不存在的文件后收尾 | 失败路径的 `content`：摘要（`失败（…）`）/ `它没有留下收尾文本。` 或文本 / 诊断段，三段分行；结果词仍是有既有词 |
| R3 | `-p "不派子代理，直接回答" --yes` | 父日志里没有 `subagent` 键的新增，旧行为不变（回执只属于委派） |

## 判据

- 每条回执都能用 `jq` 从日志里读出，且 `receipt == 1`；
- 回执里没有任何工具入参、文件内容、环境变量或凭据（人工过一遍八个值）；
- 与 `docs/verification/subagent-structured-receipt-dsh-review.md` 的四段顺序一致。

填完这张表才允许勾 `tasks.md` 的 1.2 / 4.1。
