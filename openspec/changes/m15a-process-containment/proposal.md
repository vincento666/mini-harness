# 提案：进程收容（M15a）

## 为什么

`bash` 今天只保证**直接子进程**退出：超时/取消时 `killpg(SIGKILL)`，随后 `await process.wait()`（`tools/command_runner.py:60-80`）——孙进程在不在，没有人确认。宿主退出时没有任何主动收尾：正常返回或未捕获异常之后，活着的进程树只能等系统清理；Windows 上连 `taskkill` 都没有机会执行（没有 job object，宿主被硬杀后后代就地变孤儿）。

roadmap 把 M15a 定为无人值守壳的硬前置（`docs/roadmap.md`「M15 围栏增厚」），威胁模型也把「进程收容」编为第 3 号手段（`docs/reference/host-security-threat-model.md:26`）。本 change 把这一步做实，并划清它能保证到哪。

## 要改什么

- **活动树登记**：每次 `bash` 启动的进程树进一张宿主级登记表（POSIX 记 `pgid`，Windows 记根 `pid`），正常结束即注销。
- **退出收尾**：Python 能观察到的退出路径（正常返回、未捕获异常、`sys.exit`、`run` 收到 SIGTERM）在进程结束前，对登记表里所有树同步发 `SIGKILL`。`serve` / `host` 已有的优雅关闭继续走取消路径，登记表只做兜底。
- **超时/取消的收尾阶梯**（对齐 DSH）：`SIGTERM` → 最多 3 秒等整棵树 → `SIGKILL` → 等到树静默才返回。Windows 没有 TERM 语义，立即 `taskkill /T /F`（DSH 同款）。
- **Windows 硬杀收容**：第一次跑 `bash` 时把宿主自己放进 `KILL_ON_JOB_CLOSE` 的 job object；宿主被硬杀时由内核收掉整棵后代。DSH master 的机制是「私有 runner + target 以 suspended 创建、assign 后再 resume」，本 change 取**简化形态**（自入 job，无 runner/IPC）。ctypes 封装失败只告警一次，不阻断 `bash`。
- **边界写清楚**：POSIX 上宿主被 `SIGKILL` 的情况**不保证**——macOS 与 DSH 一致（DSH 的 native containment note 明说 macOS 保留 PGID fallback）；**Linux 上弱于 DSH master**（它用 user-systemd scope 收 `setsid` 逃逸的后代，本 change 不做）。两条都写进设计并同步威胁模型。

## 不做什么

- **不做 POSIX 旁观进程**（每条命令一个 supervisor / 全局 reaper）：人裁 2026-11-28，代价（每条命令多一个进程或一套 IPC）换不回来。
- **不做可配置的 grace 时长**：固定 3 秒，对齐 DSH 的 `graceMs` 默认值；没被要求过的开关不加。
- **不改 `bash` 的输出、超时数值、工具描述与结果词**：`TOOL_TIMEOUT` 仍在超时后产出，只是返回时刻晚一个 grace。
- **不做 inherited-pipe 的 drain grace**：命令 `&` 出去的后代握着管道时，`communicate()` 仍可能等到超时。记进设计 D6 的 deferred，另开 change。

## 影响面

- **规格**：新增 `process-containment` 能力（4 条 Requirement）；`bash-tool` 的「超时或取消之后进程树不得继续运行」措辞不动——本 change 是让它真正可验证。
- **代码**：新增 `src/mini_harness/tools/process_containment.py`；改 `tools/command_runner.py`、`cli/main.py` 的 `run` 退出路径。
- **文档**：`docs/reference/host-security-threat-model.md` 第 3 条按实际保证改写（区分「可观察退出」与「硬杀」）。
