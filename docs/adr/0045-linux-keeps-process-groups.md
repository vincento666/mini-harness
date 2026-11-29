---
status: accepted
---

# Linux 继续用进程组，不引入 user-systemd scope

Linux 上的收尾继续以独立进程组为单位，不引入 DSH master 的 user-systemd scope。DSH 的形状在归档 note `2026-08-28-subprocess-native-containment` 里：`systemd-run --user --scope --quiet --collect --expand-environment=no` 先把 launcher 注册进 scope，再由一次性 bootstrap 以 `execve` 变成 target；`waitForExit` 查 `LoadState` / `ActiveState` / `TasksCurrent` 证明 range 为空。mini 不做这一层：当前没有 Linux 部署，scope 需要 bootstrap 协议、范围状态查询与失败语义三套新东西，而收益只在「后代 `setsid` 或 reparent 逃出进程组」时体现。

Considered options：现在补 scope——否，收益与成本不匹配，且会把 M15a 从「收尾语义」扩成「进程宿主」；永远不做——否，触发条件写在这里，不是遗忘。

**人裁（2026-11-29）**：接受「Linux 无 systemd scope」的简化，代价与触发条件按本 ADR 记账。

Consequences：Linux 上逃出进程组的后代不被收；macOS 与 DSH 一致（它的 native containment note 明确把 macOS 留在 PGID fallback）。触发条件：要在 Linux 上跑无人值守或不可信任务时，按 DSH 的 `systemd-run` 方案补 scope。
