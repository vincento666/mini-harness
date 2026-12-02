# e1-trace-contract — UAT 场次手册

**状态**：2026-12-02 立骨架；未开始实现。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 真实会话导出 OTel | tool/call 与 span id 一一对应 | 是否够跨工具分析 |
| 2 | 缺 model_snapshot 的 fixture | `reproducibility: partial` | 是否说明原因 |
| 3 | 改 prompt 后重跑 | prompt_hash 变化 | 是否可回溯漂移 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
