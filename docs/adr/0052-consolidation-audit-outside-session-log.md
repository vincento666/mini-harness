---
status: accepted
---

# 巩固审计行在会话日志之外

`memory(action="consolidate")` 的审计写 `$MINIHNS_HOME/consolidations/<session_id>.jsonl`，不写会话日志、不新增事件类型、不参与注入与 `replay`：审计是给人复核的旁路记录，不是第二真源，会话日志仍是唯一可重放的事实源。

代价：记忆写入与审计追加不是原子事务，进程在两者之间崩溃会留下「记忆已变、审计缺失」的窗口，也不能用审计文件重建上下文；换来的是 A 不变量不被改写、日志形状与 `replay` 不变、审计失败可以独立报告而不回滚已写入的记忆。
