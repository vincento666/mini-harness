# team-write-scope-lease：验证契约（任务契约卡）

**日期**：2026-12-21（propose 时立）。本页是实施契约，也是任务契约卡：apply 前由人审、apply 中逐条对照、收尾时逐条取证。

## 0. 目标与非目标

**一句话目标**：同一工作区路径在同一时刻只允许一个成员处于「已获准写、尚未写完」的状态；第二个成员要么等到它写完，要么拿到既有的 `DENIED_BY_FENCE` 结果词继续干活，**不整轮被打死**。

**非目标（逐条列为不可做）**：

1. 不做 UI：无界面、无提示、无状态展示；`protocol` 仍为 `1`。
2. 不做跨机协调：不写锁文件、不做 OS 级锁（`LockFileEx` 一类）、不跨进程。
3. 不做细粒度段落锁：无行/hunk 级、无读写两态、无优先级队列。
4. 不改事件 schema：不新增事件类型与 payload 字段，不写 `error/fence` 记录租约，不改 fold / projection。
5. 不扩词表：`ToolOutcome`、`FenceCode`、`session/end.stop_reason` 都不新增值；不新增工具。
6. 不覆盖 `bash`（无目标路径）、记忆存储工具（ADR-0048 的「最后写入者胜」不动）、跨调用的读后写窗口。
7. 不碰 `src/mini_harness/loop/`、`tools/file_tools.py`、`tools/registry.py`、`shell/`、`openspec/specs/` 的既有正文（只有 delta）。

## 1. 可执行验收标准

| # | 判据（钉值） | 证据等级 |
|---|---|---|
| AC1 | 两个共享一张表的会话同一时刻写同一路径，**持有者的执行段停住超过等待上限（默认 5 s）** → 恰一次 `OK`、一次 `DENIED_BY_FENCE`；文件内容恰等于成功那次；无异常逃出（实测：默认 5 s 下持有 0.2 s 是两写都 `OK`；持有 6.5 s 时后到者在 5.006 s 被拒） | 跑到 |
| AC2 | 同一文件的两条成员同时写同一文件（**失败用例一**）：第二次的 `tool/result.outcome` 是 `DENIED_BY_FENCE`，文案含持有者会话标识 | 跑到 |
| AC3 | 另一条失败用例（**失败用例二**）：父与子同时写同一文件 → 父 `OK` 且**不等待**（耗时远小于 `LEASE_WAIT_SECONDS`），子等到释放后 `OK` 或超时 `DENIED_BY_FENCE`；父的结果不被子影响 | 跑到 |
| AC4 | `a.md` 与 `./sub/../a.md` 互斥；`a.md` 与 `b.md` 并发都 `OK`；同路径一读一写时 `read` 不等待 | 跑到 |
| AC5 | 同会话顺序两次写同一文件都 `OK`；执行段抛 `OSError` 或被打断后，同路径立即可被他人写 | 跑到 |
| AC6 | 冲突拒绝**没有**配对 `error/fence`；同一步后续调用照常派发；`stop_reason != "FENCE_DENIED"`；退出码不为 3 | 跑到 |
| AC7 | 子会话与父共用一张表（seam ⑦）；宿主两个根会话互斥、不同工作区互不牵连 | 跑到 |
| AC8 | 范围：`git diff --name-only main...HEAD -- src/mini_harness/loop/` 为空；`openspec validate team-write-scope-lease --strict` 通过；日志事件类型集合无新增 | 跑到 |
| AC9 | 真实端点：两个子成员并发改同一文件 + 被拒后重试成功（见 `<id>-real-endpoint.md`） | 真实应用复现 |
| AC10 | UAT：`docs/verification/team-write-scope-lease-uat.md` U1–U4 全 PASS（独立代理跑并判决） | 真实应用复现 |

**安全/正确性所依赖的事实**：租约不落事件、不改协议、不扩词表，因此「日志仍是唯一真源」不受影响；档位与工作区边界仍是唯一权限来源（租约只加互斥），因此不变量 E 不被放宽。这两条以 AC8 与 code-review 的 Spec 轴取证。

## 2. 改动白名单

**只允许碰这 5 个实现文件 + 3 个测试文件**（`src/` 5 个，`tests/` 3 个）：

- `src/mini_harness/session/delegation.py`（表与常量）
- `src/mini_harness/tools/fences.py`（`DispatchContext.leases`）
- `src/mini_harness/tools/dispatch.py`（获取 / 释放）
- `src/mini_harness/tools/subagent.py`（子会话共享表）
- `src/mini_harness/session/host.py`（宿主共享表）
- `tests/test_write_scope_lease.py`（新）
- `tests/test_subagent.py`（追加）
- `tests/test_host_tool_gating.py`（追加）

**白名单外一律不碰**；确需越界先停手并上报（属流程第 ⑥ 类：跨出 E1 轨道改核心行为）。

**唯一写者**：一个 apply 会话独占上述 8 个文件；并行准入按「写路径单线程」，同一时刻不派第二个写任务到 `src/`。

## 3. 依赖与阻塞

- **BL-04 不必先做**（结论见 proposal §依赖）。待核项：BL-01 原文是否反向声明依赖（`tasks.md` 0.3）。
- **基线**：任务书给 `exp/agent-team-0.1.5@7df16aa`，本沙箱只有 `main@dd45448`；apply 前按符号重锚（`tasks.md` 0.2）。
- 无新增运行时依赖；不动 `pyproject.toml` 与覆盖率地板。

## 4. 回滚与可逆性

- **回滚方式**：`git revert` 该 change 的提交即可（单 PR、单分支）；或手工删 `DispatchContext.leases` 与 `dispatch` 的获取/释放两处，行为立刻回到「两写都成功」。
- **可逆性**：完全可逆。不落事件 ⇒ 无历史数据需要迁移；不改协议 ⇒ 无客户端兼容问题；不改日志格式 ⇒ 既有 `replay` 与 fold 不受影响。

## 5. 坏法清单（变异种子，收尾必跑）

| # | 坏法 | 应被哪条判据杀死 |
|---|---|---|
| M1 | 去掉 `finally` 释放 | AC5 |
| M2 | 释放时把别人的租约也放掉 | AC1（两个方向各跑一次） |
| M3 | 用入参写法（`resolve_target`）当键 | AC4 |
| M4 | 冲突时顺手写 `error/fence` | AC6 |
| M5 | 冲突时 `stop.set()` | AC6 |
| M6 | 子会话拿到新表（不共享） | AC7 / AC3 |
| M7 | 后代抢占祖先 | AC3 |
| M8 | 无界等待 | AC6（超时须落在 `LEASE_WAIT_SECONDS` 附近） |
| M9 | 给 `read` 也取锁 | AC4 |

## 6. 不验什么

- 不验 `bash` 与 `write` 混写的互斥（已声明缺口，UAT U4 只确认行为与 design §6 一致）。
- 不验跨进程/跨机互斥、fencing token（非目标）。
- 不验记忆存储的并发写（ADR-0048 原样保留）。
- 不验 UI 表现（无 UI 改动）。

## Attention（交付前证据审计，apply 收尾填）

propose 阶段无交付证据；apply 收尾时在此写：门禁四道读数、真实端点与 UAT 的判决来源、变异存活情况、以及「有没有为了让判据变绿而放宽 AC 措辞」的结论。
