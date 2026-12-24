# 0076 写作用域租约留在进程内、复用 `DENIED_BY_FENCE` 且不落事件

## Status

proposed（2026-12-21，BL-01 propose 时立；待契约与对齐复核后人裁）

## Context

BL-01 要给 agent team 的并行成员加「同一文件同一时刻只有一个写者」。可选的形状有三条岔路：① 在 OS 层加文件锁（DSH 的 `dsh-fs-local` 在 Windows 侧就是这么做的：`LockFileEx`/`UnlockFileEx` 与受限令牌、Job Object 同一批绑定）；② 在进程内加一张会话级租约表，冲突时产出既有结果词；③ 新增事件类型把获取/释放写成 durable 事实。

③ 会把 `protocol` 推到 2，并让 fold、projection、壳、resume 各跟一遍，而租约本身是**可重建的执行期协调状态**，不是事实——与 `goal_runtime` 的「进程内、不落盘」同一条边界。① 的代价是平台矩阵（锁粒度、崩溃释放、跨平台差异）与「围栏不做 OS 级强制」的既有边界相撞，且 BL-01 的目标只是同进程的并行成员。② 的唯一代价是语义分叉：`DENIED_BY_FENCE` 从此有两个来源。

## Decision

写作用域租约 SHALL 是**进程内易失**的会话账本：不写锁文件、不做 OS 级强制、不追加任何事件（含 `error/fence`）、不改 `protocol`、不新增 `ToolOutcome` 与 `error/fence.code` 的词。冲突 SHALL 复用结果词 `DENIED_BY_FENCE` 并以「有没有 `error/fence`」作为来源分野：围栏与审批的拒绝照旧写 `error/fence` 并终止（退出码 3），租约冲突 MUST NOT 写 `error/fence`、MUST NOT 终止回合、MUST NOT 改变退出码。租约表在会话树内共享（子会话用父的那张表），宿主进程给所有根会话注入同一张表。

## Consequences

- 正面：零协议面改动、零事件词表改动、内核（`src/mini_harness/loop/`）零改动；并行成员从「静默丢失更新」变成「拿到一个可重试的结果词」。
- 负面：同一个结果词有两种收尾，读日志的人与下一个 agent 会想「统一」它——因此 fences 的 Requirement「围栏拒绝是终止结果」被 MODIFIED 显式排除租约冲突，并把「唯一分野是 `error/fence`」写进规格而不是只写在注释里。
- 负面：不跨进程、不跨机、不做 fencing token；过期兜底到期后被接管时，原持有者正在执行的那次写不再被拦。
- 可回退性：删掉 `DispatchContext.leases` 与 `dispatch` 的获取/释放即可回退；日志格式与既有回放不受影响（租约不落事件，因此没有历史数据要迁移）。
- 触发条件：若出现跨进程/跨机写者，或有人要求「同一文件的行级并发编辑」，回到 OS 锁或 fencing token 重新评估，并新开 ADR 推翻本条。
