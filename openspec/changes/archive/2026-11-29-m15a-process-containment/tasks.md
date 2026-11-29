# Tasks

## 1. 登记表与退出收尾（seam ⑥：CLI 黑盒 + 子进程真实退出）

- [x] 1.1 红：黑盒起一个 `run`，让 `bash` 跑 `sleep 60 & echo $!` 后正常结束；断言宿主退出后那个 pid 已不存在（今天会红，孤儿仍在）
- [x] 1.2 实现 `tools/process_containment.py` 的登记表 + `atexit` 收尾（POSIX `killpg(SIGKILL)`、Windows `taskkill /T /F`），判据转绿
- [x] 1.3 红：`run` 期间对宿主发 `SIGTERM`；断言退出码 143 且 `bash` 起的后代消失（今天会红，进程直接死、树残留）
- [x] 1.4 实现 `run` 的 SIGTERM 处理器（收树 → 恢复默认处理器 → 重新自杀），判据转绿

## 2. 收尾阶梯与静默等待（seam ②：工具管线 + 真实进程）

- [x] 2.1 红：一条 `trap '' TERM; sleep 60` 的命令超时；断言返回后组内无进程、且墙钟 ≥ 3 秒（今天会绿得太早：SIGKILL 立刻发，但不等孙进程）
- [x] 2.2 实现 POSIX 阶梯（TERM → 20ms 轮询 3 秒 → KILL → 再等 2 秒）与 Windows 的 `taskkill` 分支，判据转绿
- [x] 2.3 红：一条捕获 TERM 后写标记文件再退出的命令超时；断言标记文件存在且结果仍是 `TOOL_TIMEOUT`
- [x] 2.4 把收尾窗口内的 SIGINT 设为忽略并在结束后恢复；补一条判据断言恢复后 Ctrl-C 仍然生效

## 3. Windows job object（假 API 单测，本机不跑真 API）

- [x] 3.1 红：`install_kill_on_close_job(api=fake)` 单测——断言 `create → set(0x2000) → assign(当前进程)` 的调用序列；假 API 在 `create` 抛错时断言只告警一次且返回 `False`
- [x] 3.2 实现 ctypes 封装与模块级句柄（从不显式 Close）；`Win32CommandRunner` 第一次 `run` 时调用，失败 fail-open
- [x] 3.3 断言非 win32 平台调用是 no-op（不触碰 Windows 专属符号）

## 4. 规格、文档与边界

- [x] 4.1 `docs/reference/host-security-threat-model.md` 第 3 条按设计 D4 的矩阵改写（区分可观察退出与硬杀）
- [x] 4.2 `docs/CURRENT.md` 活动 change 条目更新；`openspec validate --all --strict` 绿
- [x] 4.3 设计 D6 的 deferred（inherited-pipe drain、POSIX 硬杀）在威胁模型或 CURRENT 留触发条件
- [x] 4.4 新增 ADR，记账两处 simplified 的代价：Windows 自入 job（DSH 是 runner + suspended assign）、Linux 无 systemd scope（DSH master 有）
- [x] 4.5 DSH 有而 mini 没有的「子进程环境清理」（`scrubbedParentEnv`）记进 CURRENT 开放缺口，触发条件写清（不塞进本 change）

## 5. 收尾

- [x] 5.1 真实端点验收（`docs/verification/m15a-process-containment-real-endpoint.md`：超时阶梯 11.045 秒、`TERM` 标记、`killpg` ESRCH；pgid == pid ≠ 宿主组）
- [x] 5.2 UAT 验收（2026-11-29 agent 代跑，**非人跑手感**；五场通过：2.034s / 5.036s / atexit 收 pid / rc 143 / `kill -9` 预期残留后清理。执行环境拒绝 `ps`，用 `os.kill`/`os.killpg` 等价判定，见手册「代跑记录」）
- [x] 5.3 变异测试一轮（6 种子全杀；M2/M5 首轮存活，补「根死后代活」与「子进程注入 SIGINT」两条判据后被杀；记录 `docs/verification/m15a-process-containment-mutation.md`）
- [x] 5.4 Learning Gate：**部分晋升**——`ps` 假阴性已记 L-106；「会话中断 ≠ 变异被杀」并入既有纪律（`merge-reasoning-stream-mutation.md` 的「变异必须死在断言上」），不单独立条；M2 的「根活掩盖整组判据」写进变异记录的教训节
