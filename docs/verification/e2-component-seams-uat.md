# e2-component-seams — UAT 场次手册

**状态**：2026-12-03 立骨架；未开始实现。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 默认组合跑一次 mock 会话 | `session/start.payload.components` 有 5 条清单 | 默认行为是否与改动前一致 |
| 2 | 注入 fake `ContextPolicy` 跑一次 | `context/assembled` 与 fixture provider 收到的 messages 都含哨兵 | 是否真走接口而非猴子补丁 |
| 3 | 同一进程先 fake 后默认各开一次会话 | 两份清单不同；A 第二轮仍带哨兵、B 不带 | 会话间是否串味 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
