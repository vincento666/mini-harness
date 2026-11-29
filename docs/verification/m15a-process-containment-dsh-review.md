# m15a-process-containment — DSH 对齐复核

**日期**：2026-11-29。对齐对象：proposal / design / `process-containment` delta（4 条 Requirement、10 个 Scenario）/ tasks / 验证契约。

**DSH 出处**：`deepseek-ai/deepseek-harness@47f943859bef60e4160492346772ded9b24f765a`（2026-08-13，本仓库引用纪律钉定的版本）；master 上后来新增的原生收容——`packages/subprocess/win32-process`（`src/process.ts` 的 `createKillOnCloseJob` / `spawnCurrentTokenJobProcess`）与归档 note `2026-08-28-subprocess-native-containment`（Archived 2026-09-30）；seam 形状见 `docs/subsystems/subprocess.md` 与 `packages/shell/bash-local/src/index.ts`。

**结论**：与 `47f9438` 逐条对齐；与 master 的差异集中在 Windows job 的形态与 Linux scope，两处都记成 `simplified` 并落在 ADR-0044 / 0045；环境清理记成 `deferred`（ADR-0046）。没有「看起来对齐但未验证」的项；Windows 真机行为明确留给 UAT。

| # | 类别 | 对照点 | DSH 说什么 | 本 change 是什么 | 结论 | 记账 |
|---|---|---|---|---|---|---|
| 1 | 提案 | 进程树根 | POSIX `detached` 自成组；Windows 按根 pid `taskkill /T /F` | 同（`start_new_session=True`；`taskkill /T /F`） | aligned | — |
| 2 | 提案 | 收尾阶梯 | `terminate()`：TERM → `graceMs` → KILL，整组 | TERM → 固定 3 秒 → KILL，整组 | aligned | 去掉可配置性；`graceMs` 默认 3000 见 bash-local |
| 3 | 提案 | 整树静默 | `waitForExit` 轮询 `kill(-pid,0)`，Linux 再查 `/proc` | 同，另加 2 秒上界与一行告警 | aligned | 上界是实现补充；DSH 由调用方 signal 限时 |
| 4 | 提案 | 宿主可观察退出 | `process.prependListener('exit')` 同步强杀 | `atexit` + `run` 的 SIGTERM | aligned | `atexit` 覆盖正常/未捕获异常/`sys.exit` |
| 5 | 提案 | SIGTERM | subprocess 层没有；'exit' 在信号下不触发 | 收树 → 恢复默认处理器 → 自杀，退出码 143 | added | 未逐行核实 DSH 宿主层是否另装信号处理器，记为 mini 补充 |
| 6 | 提案 | Windows 硬杀 | master：私有 runner 拥有 job、`CREATE_SUSPENDED` → assign → resume、IPC 交回结果 | 宿主自入 `KILL_ON_JOB_CLOSE` job，子进程继承 | simplified | ADR-0044 |
| 7 | 提案 | Linux 逃逸后代 | master：`systemd-run --user --scope`，查 `LoadState`/`ActiveState`/`TasksCurrent` 判空 | 进程组 | simplified | ADR-0045 |
| 8 | 提案 | macOS 硬杀 | note 明确把 macOS 留在 PGID fallback | 同，不保证 | aligned | — |
| 9 | 提案 | 子进程环境 | `scrubbedParentEnv` 丢 `KEY/PASSWORD/SECRET/TOKEN` 与 `DSH_*` | 继承全部环境 | deferred | ADR-0046；触发条件见 CURRENT 开放缺口 |
| 10 | 规格 | R1：树可寻址、登记与注销 | 同（`live` set + 组/根 pid） | 同 | aligned | — |
| 11 | 规格 | R2：TERM→3s→KILL 并等静默 | 同（`graceMs` + `waitForExit`） | 同 | aligned | Windows 直接 `taskkill`，与 DSH 的 Windows 分支一致 |
| 12 | 规格 | R2：TERM 友好命令能清理 | DSH 的阶梯天然给出窗口 | 同 | aligned | — |
| 13 | 规格 | R3：退出前收所有登记树 | 同（dispose + 'exit'） | 登记表 + `atexit`；serve/host 走取消路径 | aligned | `atexit` 不能 await 静默，只同步强杀 |
| 14 | 规格 | R4：Windows kill-on-close job | master：每进程一个 job，flag `0x2000` | 宿主一个 job，flag `0x2000` | simplified | ADR-0044 |
| 15 | 规格 | 边界：POSIX 硬杀不保证 | macOS fallback；Linux 有 scope | macOS 不保证；Linux 不做 scope | aligned / simplified | 按平台拆开，见 #7、#8 |
| 16 | 验收 | 契约「不验什么」 | — | Windows 真机、POSIX 硬杀、Linux scope、env 清理都排除 | aligned | 每一项都写了理由，没有静默消失 |
| 17 | tasks | 2.4 收尾窗口忽略 SIGINT | DSH 无对应物 | 加 | added | 纯 mini 取舍，防第二次 Ctrl-C 打断清理 |
| 18 | tasks | 4.4 / 4.5 记账 | — | ADR-0044/0045/0046 + CURRENT 缺口 | aligned | 本复核与 proposal 同一提交链 |
| 19 | 范围外 | PTY / terminal 原语 | 有（`spawnTerminal`、`node-pty`、前台组检查） | mini 没有终端工具 | deferred | 不在 M15a；引入交互式终端时另立 change |
| 20 | 范围外 | spawn spec 全显式、可执行文件解析、per-stream stdio | 有 | mini 的 `CommandRunner` 是窄协议，命令经 shell 解析 | deferred | 形状不同，不是缺口；`bash` 的输出上限与 spill 在 M10 已有 |
| 21 | 范围外 | inherited-pipe drain grace | `graceMs` 同时兜住管道排空 | 不做 | deferred | design D6；触发条件：出现「命令已退出、工具仍报超时」的真实案例 |

**逐条判据的坏法覆盖**：契约的 6 条坏法分别对应 #2（只发 TERM）、#3（只等直接子进程）、#4（只注销不杀）、#6（flag 写 0）、#17（不忽略 SIGINT）、#5（SIGTERM 返回 0）；每条都有一条能变红的判据，未出现「判据只钉形状」的项。
