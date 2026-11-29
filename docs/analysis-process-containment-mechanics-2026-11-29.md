# 进程收容：核心机制与关键决策（2026-11-29 现状笔记）

**定位**：这份笔记回答「宿主怎么保证自己启动的进程树被收干净」，面向接手者与评审。它不是规格
（规格在 `openspec/specs/process-containment/spec.md`），也不是 M15a 的过程记录（那份在
`openspec/changes/archive/2026-11-29-m15a-process-containment/` 与 `docs/verification/m15a-*`）。

**适用范围**：`main@c781a58`。实现集中在 `src/mini_harness/tools/process_containment.py`，
接入点是 `tools/command_runner.py` 与 `cli/main.py` 的三个入口（`run` / `serve` / `chat`）。

**图索引**：图 1 进程的三层标识（§1.1）· 图 2 收尾阶梯（§2.1）· 图 3 宿主退出的三条路径（§3.1）·
图 4 登记表的生命周期（§3.2）。四张图都用 Mermaid 写在正文里，随文档一起版本化。

---

## 0. 一句话

`bash` 起的每棵树都进一张**活动登记表**；超时/取消按 **TERM → 3 秒宽限 → KILL** 收；
宿主能观察到的退出（正常返回、未捕获异常、`SIGTERM`）在进程消失前把所有登记树强杀；
**硬杀**只有 Windows 靠 job object 兜住，POSIX 明确不保证。

## 1. 问题形状：一棵树，三个时机

`bash` 的一条命令不是「一个进程」：`/bin/sh -c "a | b & c"` 会生出一棵含孙进程的树。宿主必须在
三个时机对它负责：

1. **超时/取消**——命令还在跑，要把它请走（`terminate_tree`）。
2. **宿主可观察退出**——宿主自己要走，不能把后代留给终端（`atexit` / `SIGTERM`）。
3. **宿主被硬杀**——`SIGKILL` 下宿主没有任何代码能跑；能不能收只能靠内核或旁观者。

前两个时机是「主动收」，第三个是「结构上能不能收」。M15a 的绝大多数取舍都来自这条分界。

### 1.1 三层标识

```mermaid
flowchart TD
    H["宿主进程<br/>pid=1000"] -->|"spawn /bin/sh -c"| R["根 shell<br/>pid=2000 · pgid=2000 · sid=2000"]
    R --> C1["sleep 60<br/>pid=2001 · pgid=2000"]
    R --> C2["子 shell<br/>pid=2002 · pgid=2000"]
    C2 --> C3["孙进程<br/>pid=2003 · pgid=2000"]
    H -.->|"start_new_session=True：根成为新会话与组长"| R
```

**图 1**：`pid` 只指一个进程，`pgid` 指一组，`sid` 指一个会话；收树要以 `pgid` 为单位，`pid` 只是组号。

`asyncio.create_subprocess_shell(..., start_new_session=True)`（`command_runner.py:46`）让根 shell
`setsid()`：它成为新会话首进程，`pgid == pid`。于是宿主拿到 `process.pid` 就等于拿到了**整组的句柄**：
`killpg(pid, sig)` 一次覆盖根、子、孙。POSIX 没有「杀一棵树」的 API，这是最接近的原语。

代价：命令自己再 `setsid`（或 reparent 到别的组）就脱离了这组，收不到——见 §5 的边界。

## 2. 收尾阶梯：先礼后兵

### 2.1 状态与时限

```mermaid
stateDiagram-v2
    state "运行中" as Running
    state "已发 TERM" as Termed
    state "已发 KILL" as Killed
    state "已静默" as Silent
    state "告警返回" as Warned
    [*] --> Running
    Running --> Termed : 超时 / 取消
    Termed --> Silent : 组空且根已回收
    Termed --> Killed : 3 秒宽限到
    Killed --> Silent : 2 秒内组空
    Killed --> Warned : 2 秒仍可见
    Silent --> [*]
    Warned --> [*]
```

**图 2**：`TERM` 给命令清理窗口；宽限到点才 `KILL`；`KILL` 之后也只等 2 秒，不无界阻塞。

常量在 `process_containment.py:21-24`：`GRACE_SECONDS = 3.0`、`KILL_WAIT_SECONDS = 2.0`、
轮询间隔 `20ms`。`terminate_tree`（`:120`）的实现顺序：

1. `killpg(pid, SIGTERM)`；
2. `_wait_group`（`:108`）每 20ms 检查两件事：**直接子进程已被 `waitpid` 回收**（`process.returncode`
   非空）**且整组已空**（`killpg(pid, 0)` 抛 `ProcessLookupError`）；
3. 3 秒内满足 → 返回（命令自己清理完，墙钟只多几十毫秒）；
4. 否则 `killpg(pid, SIGKILL)`，再等 2 秒；
5. 仍可见 → 有界地收一下传输层（`wait_for(process.wait(), 0.1)`），stderr 写「进程树 … 仍可见」。

「等整组」而不是「等根」是关键：根被 TERM 打死、后代忽略 TERM 时，只等根会提前返回并跳过 KILL
（变异 M2 就是这条，见 `m15a-process-containment-mutation.md`）。

**时间语义**：`timeout_seconds=2` 的墙钟约 **5 秒**（2 + 3 grace），不是卡死。这是 DSH `graceMs`
默认 3000ms 的同构取舍。

### 2.2 收尾窗口内的 Ctrl-C

`_ignoring_sigint`（`:95`）在阶梯执行期间把 `SIGINT` 设为 `SIG_IGN`，结束后恢复原处理器。理由：
用户连按两次 Ctrl-C 时，第二次会打断清理，留下半棵树。只在主线程安装；非主线程直接放行。
变异 M5 验证了这条：去掉忽略后，子进程会被 `KeyboardInterrupt` 打断，后代残留。

## 3. 宿主退出：三条路径，两种保证

### 3.1 路径与覆盖

```mermaid
flowchart TD
    A["宿主退出方式"] --> B["正常返回 / 未捕获异常 / 未处理拒绝"]
    A --> C["SIGTERM（systemd / docker stop）"]
    A --> D["SIGKILL / 断电"]
    B --> E["atexit → REGISTRY.kill_all()"]
    C --> F["处理器：kill_all → 恢复 SIG_DFL → 重新自杀<br/>退出码保持 143"]
    D --> G{"平台"}
    G -->|Windows| H["KILL_ON_JOB_CLOSE：内核收整棵后代"]
    G -->|POSIX| I["无保证：后代可能残留"]
```

**图 3**：前两条是「宿主还能跑代码」的路径；第四条能不能收，取决于平台有没有内核级收容。

- **`atexit`**：第一次 `track` 时注册（`:34-38`），退出时遍历登记表 `kill_now`（POSIX `killpg(SIGKILL)`、
  Windows `taskkill /T /F`），失败吞掉，不影响退出码。
- **`SIGTERM`**：`sigterm_cleanup`（`:299`）装处理器——先 `kill_all`，再把 `SIGTERM` 恢复默认并
  `os.kill(self, SIGTERM)` **重新自杀**，所以 shell 看到的仍是 **143**，不会被悄悄变成「正常取消 0」。
  三个入口（`cli/main.py:355`、`:409`、`:1029`）都包了这一层。
- **`SIGKILL`**：`atexit` 与信号处理器都不会执行。Windows 由 job 兜住；POSIX 无解（§5）。

### 3.2 登记表只注销「死透」的树

```mermaid
stateDiagram-v2
    state "已登记" as Tracked
    state "已注销" as Released
    [*] --> Tracked : spawn 后 track(pid)
    Tracked --> Released : 正常结束且组已空
    Tracked --> Tracked : 正常结束但组仍活（后代留在后台）
    Tracked --> Released : kill_all()（退出 / SIGTERM）
```

**图 4**：命令正常结束不等于树死；只要组里还有后代，登记表继续持有它，等退出时兜底。

`release_if_tree_gone`（`:43`）在 `command_runner` 的 `finally` 里调用：POSIX 上用 `killpg(pid, 0)`
探活，组还活着就**不注销**。这覆盖了 `cmd &` 这类「命令返回、后代还在」的形状；Windows 没有组探活，
装了 job 时归属由 job 负责，直接注销。

## 4. Windows：宿主自己进 job

`install_kill_on_close_job`（`:179`）：第一次跑 `bash` 时创建 job，写
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`（`0x2000`），再把**宿主自己** `AssignProcessToJobObject`。
之后所有子进程靠继承成为 job 成员：宿主被硬杀 → job 最后一个句柄由内核关闭 → 整棵后代被 KILL。

- **为什么自入**：DSH master 是「私有 runner 拥有 job + `CREATE_SUSPENDED` → assign → resume + IPC」。
  mini 没有常驻 runner，自建 `CreateProcessW` 要绕开 asyncio 的 spawn 路径；自入 job 没有 assign 窗口，
  成员身份在 spawn 前就由继承决定（ADR-0044）。
- **代价**：依赖外层 job 允许嵌套；失败只能 **fail-open**（stderr 告警一次，`bash` 继续可用）；
  整个宿主共用一个 job，不能按命令单独终止。
- **运行期收尾**仍走 `taskkill /PID <pid> /T /F`（`:141`），没有组探活，等根退出即算边界。

## 5. 边界矩阵

| 时机 | POSIX（macOS / Linux） | Windows |
|---|---|---|
| 超时 / 取消 | TERM → 3s → KILL → 2s 静默上界 | `taskkill /T /F` → 等根 2s |
| 正常退出 / 未捕获异常 | `atexit` 强杀登记树 | 同上 + job 兜底 |
| `SIGTERM` | 处理器收树后自杀（143） | 信号语义有限，仍靠 `atexit` / job |
| `SIGKILL` 硬杀 | **不保证**（无 pdeathsig、无旁观者） | job 内核收后代 |
| 后代 `setsid` / reparent 逃逸 | 收不到（ADR-0045） | 不适用（job 按进程成员，不按组） |
| 子进程环境 | 继承全部环境变量（ADR-0046，已知缺口） | 同 |

两条「不保证」都是**明确边界**，不是遗漏：macOS 与 DSH 一致（DSH 的 native containment note 明确保留
PGID fallback）；Linux 弱于 DSH master 的 `systemd-run --user --scope`（ADR-0045 记了触发条件）。

## 6. 代码落点

| 关注点 | 落点 |
|---|---|
| 常量与阶梯 | `process_containment.py:21-24`、`terminate_tree:120`、`_wait_group:108` |
| 组信号与探活 | `_signal_group:79`、`_group_alive:84`、`kill_now:63` |
| 登记表 | `_TreeRegistry:27`、`REGISTRY:60`、`release_if_tree_gone:43` |
| 退出钩子 | `sigterm_cleanup:299`；`atexit` 注册在 `:34` |
| 接入点 | `command_runner.py:46`（`start_new_session`）、`:54`（track）、`:64`（release） |
| CLI | `cli/main.py:355/409/1029`（run / serve / chat） |
| Windows job | `install_kill_on_close_job:179`、`_CtypesJobApi:205`（flag `0x2000`） |

## 7. 已知坑与取舍

1. **后代握着 stdout 管道**：`cmd &` 的后代若没重定向，`communicate()` 会一直等到超时才返回；现象是
   「命令早就结束了、工具却报超时」。这是 `design.md` D6 的 deferred，测试与 UAT 用 `>/dev/null 2>&1`
   绕开。修它要自己做管道 drain，不在 M15a 范围。
2. **墙钟多 3 秒**：超时结果的返回时间 = `timeout_seconds` + 最多 3 秒宽限。调用方不能把
   `timeout_seconds` 当硬墙钟。
3. **收尾窗口忽略 SIGINT**：清理期间 Ctrl-C 无效，最长 5 秒；这是为了不留半棵树。
4. **非主线程装不了处理器**：`_ignoring_sigint` / `sigterm_cleanup` 在非主线程直接放行；嵌入方要自己保证
   在主线程进入会话。

## 8. 与 DSH 的对照

| 机制 | DSH `47f9438` | DSH master | mini | 口径 |
|---|---|---|---|---|
| 树根与整组终止 | 进程组 / `taskkill /T` | 同左 | 同左 | aligned |
| TERM → grace → KILL | `graceMs` 默认 3000 | 同左 | 固定 3s | aligned（去可配置） |
| 等整树静默 | `waitForExit` 轮询 `kill(-pgid,0)` | 同左 | 轮询 + 2s 上界 | aligned（加上界） |
| 宿主可观察退出 | `'exit'` 同步强杀 | 同左 | `atexit` + SIGTERM | aligned + added |
| Windows 硬杀 | 无 | runner 拥有 job（suspended → assign → resume） | 宿主自入 job | **simplified** |
| Linux 逃逸后代 | 无 | user-systemd scope | 进程组 | **simplified** |
| 子进程环境 | `scrubbedParentEnv` | 同左 | 继承全部 | **未对齐**（ADR-0046） |

**一句话读法**：mini 在「可观察退出」上比 DSH 多做了一层（显式 SIGTERM 与 143），在「硬杀」上
Windows 用更简单的 job 形态、Linux 主动放弃 scope；三处差异都有 ADR 与触发条件，不是沉默的缺口。
