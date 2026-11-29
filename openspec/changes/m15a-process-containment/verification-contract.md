# 验证契约

**日期**：2026-11-28。这是人审的那一页；通过后进入 apply。

## 目标

宿主启动的进程树，在超时、取消与宿主退出时都能被收干净；Windows 硬杀宿主时由内核兜住——每条保证都能用 `ps` 看见。

## 可观察行为

1. `bash` 的进程树自成一组（POSIX `pgid == 根 pid`），正常结束即从登记表注销。
2. 超时/取消：SIGTERM → 3 秒 → SIGKILL，**返回时**组里已无进程；结果词仍是 `TOOL_TIMEOUT`。
3. 宿主正常退出 / 未捕获异常 / `run` 收到 SIGTERM：登记表里的树在进程消失前被强杀；SIGTERM 退出码保持 143。
4. Windows：宿主加入 `KILL_ON_JOB_CLOSE` job（flag `0x2000`）；安装失败只告警一次，命令照跑。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：命令输出 `ps -o pgid= -p $$` 与 `$$` 相等，且不等于宿主 pgid；跑完后再触发收尾不报错 |
| 2 | seam ⑥ + ②：`trap '' TERM; sleep 60` 超时后 `ps` 查不到该组；墙钟 ≥ 3 秒；`outcome` 是 `TOOL_TIMEOUT`；TERM 友好命令的标记文件存在 |
| 3 | seam ⑥：`sleep 60 & echo $!` 后宿主正常退出，pid 消失；`run` 收 SIGTERM 退出码 143 且树消失；未捕获异常路径用单元判据直接调收尾钩子 |
| 4 | 单元：假 `JobApi` 断言调用序列与 `0x2000`；`create` 抛错 → 告警一次 + 返回 `False`；非 win32 no-op |

## 坏法清单（变异种子）

1. 只发 SIGTERM 就返回——命令不退，树还在写工作区。
2. 只等直接子进程（`process.wait()`）不等整组——孙进程活着，`ps` 能查到。
3. `atexit` 只注销不杀——正常退出后孤儿仍在。
4. job flag 写成 `0`——安装「成功」，但硬杀时不收后代。
5. 收尾窗口不忽略 SIGINT——第二次 Ctrl-C 打断清理，留下半棵树。
6. `run` 的 SIGTERM 处理器返回 0——退出码语义被吞。

## 不验什么

- Windows 真机上的 job 行为（本机 macOS，只能证明调用序列与降级路径；真机留 UAT）。
- POSIX 宿主被 `SIGKILL` 后的残留（macOS 与 DSH 一致，设计边界；UAT 只做记录，不作通过判据）。
- Linux 上 DSH master 的 user-systemd scope（本 change 不做，setsid 逃逸的后代弱于 DSH）。
- 子进程环境清理（DSH 有 `scrubbedParentEnv`，mini 没有；不属于本 change，另议）。
- `cmd &` 的后代握着 stdout 管道导致的「命令已退出、工具仍报超时」（design D6 的 deferred）。
- 命令自己 `setsid` 逃出进程组的情况（与进程组实现同源的限制；Linux 上 DSH 用 scope 覆盖，本 change 不覆盖）。

## 待裁决

- 无（三个分叉已于 2026-11-28 人裁：POSIX 不做硬杀；Windows job 本轮写；收尾阶梯用 TERM → 3s → KILL）。
