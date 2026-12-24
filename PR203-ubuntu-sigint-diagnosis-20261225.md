# PR #203 ubuntu SIGINT 超时只读定性报告

- 日期：2026-12-25
- 对象：`vincento666/mini-harness` PR #203，run `51667713036`，ubuntu job `159712142550`
- 提交：`60e2b4222dab1e819ee401ceb855a09e48da87d5`（分支 `change/windows-coverage-n2-v2`，base `exp/agent-team-0.1.5`）
- 失败用例：`tests/test_cli_serve.py::test_sigint_in_a_serve_subprocess_exits_with_five`
- 性质：**只读诊断；未改代码、未改判据、未 merge/push**。仅新增本报告文件。

---

## 一、结论先行

**判定：真实的产品 abort 路径竞态（不是单纯的测试时序 flake，也不是「abort 永不回收子进程」）。**

- 正常路径下 abort 是回收的：SIGINT 后约 0.1s 内 `terminate_tree` 按进程组 SIGTERM→SIGKILL 收树，日志落 `tool/result(TOOL_CANCELLED)`、`tool/cancelled`、`error/abort`，退出码 5，无 `sleep 30` 残留。
- 存在一个窄竞态窗口：**SIGINT 在 `await asyncio.create_subprocess_shell(...)` 进行中到达**（Popen 已 fork 出 `/bin/sh -c "sleep 30"`，但该调用尚未返回）。此时取消落在 Python 3.12 的 `create_subprocess_shell` 内部清理里：
  - `SelectorEventLoop._make_subprocess_transport` 捕获 `BaseException` 后执行 `transp.close(); await transp._wait()`；
  - `transp.close()` 只 `self._proc.kill()` **直接子进程 sh**，不杀进程组；孙进程 `sleep 30` 变成孤儿（`ppid=1`，仍在原 session/pgid）并继续握着 stdout/stderr 管道写端；
  - `_try_finish()` 要求「直接子进程已回收且所有管道 disconnected」，管道 EOF 要等孤儿 `sleep 30` 自然结束，于是 `await transp._wait()` 卡满 ~30s；
  - `command_runner.run()` 里的 `except asyncio.CancelledError: await terminate_tree(...)` 只有等 `create_subprocess_shell` 返回/抛出后才进得去，这个窗口里**根本没机会调用 `terminate_tree`**。
- 该用例的 fixture 恰好是 `sleep 30` + `timeout_seconds: 30`，测试的 `communicate(timeout=30)` 也是 30s；竞态命中时 serve 约在 SIGINT 后 30.9s 才退出，测试在 30s 边界抛 `TimeoutExpired`。这与 CI 失败签名完全一致。

因此：**放宽 timeout 不能作为首选修复**（只会掩盖 abort 延迟）；需要修产品 abort 路径（或在 ADR 中明确该窗口的取舍）。已按要求停在 09:00 裁决点，未动代码与判据。

---

## 二、CI 证据（run / job / 日志）

### 1. 失败 run

- run：`51667713036`（event `pull_request`，head `60e2b42`）
- ubuntu job：`159712142550`，started `2026-12-24T21:11:25Z`，completed `21:28:59Z`
- pytest step：`21:11:47Z → 21:28:53Z`（1026.03s），结果 `1 failed, 1773 passed, 12 skipped in 1026.29s`
- 失败行（job log 第 422/438 行）：

```text
FAILED tests/test_cli_serve.py::test_sigint_in_a_serve_subprocess_exits_with_five - subprocess.TimeoutExpired: Command '[... python -m coverage run ... serve --http -p 任务 --port 57895 ...]' timed out after 30 seconds
```

- 工作流用 `pytest -q --tb=no -rf`，job log 里没有 traceback；对应测试断言位置是 `tests/test_cli_serve.py:830` 的 `process.communicate(timeout=30)`（SIGINT 在第 829 行发出）。
- 失败用例的 fixture 参数（`tests/test_cli_serve.py:782-841`，60e2b42）：
  - bash 工具：`command = "sleep 30"`，`timeout_seconds = 30`（第 795 行）
  - 轮询 `sessions/*.jsonl` 直到出现 `"tool/call"`，间隔 0.1s，最多 200 次（第 820-824 行）
  - 发 `signal.SIGINT`（第 829 行）后 `communicate(timeout=30)`（第 830 行）
  - 断言：退出码 5、stderr 恰一行 `ABORTED`、无 `Traceback`、日志尾部为 `error/abort, step/end, turn/end, session/end`、末条 `stop_reason=ABORTED`

### 2. 同 sha 上一轮 run（成功）

- run：`51659147479`（event `workflow_dispatch`，同一 head `60e2b42`）
- ubuntu job：`159696994865`（PR 评论中提到的 attempt-1 job `159683818747`），started `20:11:18Z`，completed `20:29:38Z`
- pytest：`1774 passed, 12 skipped in 1034.97s`，ubuntu success
- 失败 run 内其余平台：macOS job `159712142077` success（macOS 不 skip 该用例）；Windows job `159712142511` failure（N2 自身覆盖问题，与本用例无关）。

### 3. 两次 run 的负载与耗时对比

按 pytest 进度行（每 72 个用例一行，[4%]…[100%]）统计每段耗时：

| 段 | 失败 run 耗时 | 通过 run 耗时 | 差 |
|---|---:|---:|---:|
| [4%] | — | — | 0 |
| [8%]–[24%]（1–6 段） | 87.1 / 117.7 / 119.3 / 53.6 / 111.0 | 91.5 / 122.0 / 121.6 / 56.1 / 117.6 | −2.3 ~ −6.6s |
| **[28%]（第 7 段，含失败用例）** | **178.8s** | **153.7s** | **+25.1s** |
| [32%]–[100%]（8–25 段） | 96.6 … | 101.1 … | −4.5 ~ +0.1s |

- 总 pytest 时间：1026.29s（失败） vs 1034.97s（通过），整体没有变慢；失败 run 其余段甚至略快。
- 失败用例在收集顺序第 485 个（第 7 段第 53 位）；通过 run 同一位置是 `.`，失败 run 是 `F`。
- 第 7 段多出的 +25.1s 与本用例 30s 超时（正常约 1.4s，慢路径约 30s）吻合：**耗时异常只集中在该用例**，不是整机变慢。
- 失败 run 与通过 run 的 runner 不同（`1000004417` vs `1000004404`）；PR #203 对 base 的 diff 仅 coverage pragma 与 `test_cli_web`，不改运行时行为，说明该竞态在 base 上已存在。

---

## 三、本地/容器复现与观测

环境：在 `/tmp/qa203/repo` 克隆并检出 `60e2b42`，`uv sync --frozen`（先 Python 3.13.5，后切 Python 3.12.14；CI 为 3.12.16）。子进程命令与测试一致（`python -m coverage run ... serve --http ... --provider mock --fixture ... --yes`）。

### 1. 无额外负载

| 批次 | 结果 | 耗时 |
|---|---|---|
| 串行 15 次（3.13） | 15/15 PASS | 每次约 1.44s |
| 4 路并行共 100 次（3.13） | 100/100 PASS | 平均约 1.95s |
| 串行 20 次（3.12.14） | 20/20 PASS | 每次约 1.5s |
| 竞争负载下真实 pytest 36 次（2 CPU + 4 忙循环） | 36/36 PASS | 每次约 11s（负载导致启动慢） |

正常路径时间线（探针实测）：

- 0.925s 看到 `tool/call` → 发 SIGINT → **1.037s 进程退出**（SIGINT→exit 约 **112ms**）
- 日志尾部：`tool/result(TOOL_CANCELLED)` → `tool/cancelled` → `error/abort` → `step/end` → `turn/end` → `session/end`
- `ps` 无 `sleep 30` 残留；stderr 恰 `serve 监听 ...` + `ABORTED`

结论：**正常路径 abort 确实回收了 bash 工具子进程（整组）**，不是「abort 不回收」。

### 2. 竞争负载下复现 30s 边界（与 CI 同 fixture）

在 2 CPU（`taskset -c 0,1`）+ 4 个 CPU 忙循环下，用与测试相同的 serve 命令/fixture（`sleep 30`、`timeout_seconds: 30`）跑探针（100 次，4 worker）：

- **97/100 正常**（SIGINT→exit 约 0.6s）
- **3/100 慢路径**：SIGINT→exit **30.89s / 30.92s / 30.95s**，退出码 5，stderr 有 `ABORTED`，日志尾部仍为 `TOOL_CANCELLED` + `error/abort`；`sig+0.2s`、`sig+0.6s` 时 serve 仍存活。
- 由于 `30.9s > communicate(timeout=30)`，测试在该时刻必然抛 `TimeoutExpired`——与 CI 失败一致。

再用 `sleep 8` + `timeout_seconds: 8` 的同类 fixture 在竞争负载下复现（更快迭代）：

- 三轮探针分别出现 1/30、2/36、4/30 慢样本；
- 会话日志时间戳显示 `tool/call → tool/result(TOOL_CANCELLED)` 恰好相隔 **8.05s**（等于 `sleep 8` 自然时长）；
- 慢样本进程快照：serve 单线程停在 `do_epoll_wait`；`/proc/<pid>/status` 的 `SigPnd=0 / ShdPnd=0 / SigBlk=0`（SIGINT 已被处理，不是信号挂起/被阻塞）；`sleep 8` 的 `ppid=1`、`pgid/sid=被杀的 sh pid`，即直接子进程 sh 已死、孙进程 sleep 被孤儿化并存活。

### 3. 插桩定位（仅改 `/tmp` 克隆，已还原）

在 `/tmp/qa203/repo` 临时加 trace（随后已用备份还原，`git status` 干净），慢样本时间线：

```text
RACE_START cancel_set=False
RACE_WAIT
SPAWN_BEFORE
SIG_HANDLER_ENTER
SIG_HANDLER_EXIT
RACE_WAKE running_done=False watcher_done=True
RACE_CANCELLED_PENDING
... 8.04s 后 ...
RACE_GATHERED DispatchOutcome
```

- 没有 `SPAWN_AFTER`、没有 `COMM_BEFORE`、没有 `COMM_CANCELLED`：说明取消发生在 `await asyncio.create_subprocess_shell(...)` 内部（Popen 已发生，但尚未返回）。
- `RACE_CANCELLED_PENDING` 到 `RACE_GATHERED` 间隔 8.04s，与 `sleep 8` 自然退出时间一致。

### 4. 机制的最小确定性复现

Python 3.12 `SelectorEventLoop._make_subprocess_transport` 的取消清理：

```python
try:
    await waiter
except (SystemExit, KeyboardInterrupt):
    raise
except BaseException:
    transp.close()
    await transp._wait()
    raise
```

- `_UnixSubprocessTransport.close()` 只执行 `self._proc.kill()`（只杀直接子进程 sh，不是进程组）；
- `_try_finish()` 需要 `self._returncode is not None` 且 `all(p is not None and p.disconnected for p in self._pipes.values())`；
- 孙进程 `sleep 8` 继承并握着管道写端 → 管道直到 sleep 自然退出才 EOF → `await transp._wait()` 阻塞到那一刻。

最小复现（独立脚本，非产品代码）：把 `loop.connect_read_pipe` 延迟 0.2s 放大 `create_subprocess_shell` 的 waiter 窗口，0.05s 时取消任务：

```text
cancel_latency=8.011s
```

即取消在 spawn 窗口内命中时，取消延迟 ≈ 工具自然时长（8s；测试里是 30s），且孤儿 sleep 在结束前一直握着管道。

---

## 四、对「flake vs 真实缺陷」的判定依据

| 假设 | 证据 | 判定 |
|---|---|---|
| 单纯测试时序 flake（机器慢/边界紧） | 失败 run 其余段不慢（多数还快 2–6s），仅含该用例的第 7 段 +25.1s；本地无负载 135+ 次全过；同 sha 上一轮 ubuntu、同 run macOS 均过 | 不是整机慢导致的普通 flake；但 30s==30s 边界放大了症状 |
| 「abort 不回收工具子进程」是常态 | 正常路径 SIGINT→exit ~112ms，`tool/result TOOL_CANCELLED`，ps 无残留；135+ 次本地全过 | 常态不成立 |
| 产品 abort 路径存在竞态窗口 | 竞争负载下探针复现 SIGINT→exit 30.9s（3/100，同 30s fixture）；8s fixture 多轮复现；插桩显示取消卡在 `create_subprocess_shell` 内部清理 8.04s；最小脚本复现 `cancel_latency=8.011s`；机制与 Python 3.12 源码一致 | **成立（真实缺陷）** |

**最终定性：真实的产品 abort 竞态缺陷。** 触发条件：SIGINT 恰在 `create_subprocess_shell` 已 Popen、尚未返回的窗口内被处理（CPU 竞争/coverage 开销下窗口变宽；正常空闲机器窗口亚毫秒级，所以表现为低频 flake）。命中后产品未能在该窗口调用 `terminate_tree`，asyncio 清理只杀直接子进程 sh，孤儿 sleep 握管道使 `transp._wait()` 等到工具自然结束（30s）；测试的 `communicate(timeout=30)` 因此超时。

附带观察（不构成本次失败主因）：该用例断言只看尾部事件与退出码，未检查 `tool/result` 的 outcome；若 abort 失效但工具在 30s 前先超时，serve 仍可能以 `TOOL_TIMEOUT` + `ABORTED` 退出 5，测试有概率误过。这属于判据强度问题，按要求未改。

---

## 五、建议（待 09:00 裁决，本次未实施）

1. **首选修产品 abort 路径**（不要只放宽 timeout）：
   - 让取消在 spawn 窗口内也能作用到进程组：例如把 `create_subprocess_shell` 放进可取消的子任务并 `shield`，取消时先拿到 pid 调 `terminate_tree`（`killpg`），或在 `run()` 中把 spawn 也包进会触发 `terminate_tree` 的保护；避免只让 asyncio 的 `transp.close()` 杀直接子进程。
   - 或确保 spawn 期间取消后能立即 SIGTERM/SIGKILL 整个进程组，而不是等 `transp._wait()` 的管道 EOF。
2. **若暂不修产品**，需要 ADR 明确该窗口的取舍（代价：SIGINT 落在 spawn 窗口时 abort 延迟到工具自然结束/超时），并考虑把测试 `communicate` 超时放到工具时长之上（如 35s）——但这只是掩盖，不推荐作为唯一措施。
3. 可补一条针对 spawn 窗口取消的回归判据（例如注入延迟放大窗口，断言取消后进程组被收且不残留 `sleep`），并顺手校验 `tool/result` outcome == `TOOL_CANCELLED`。

---

## 六、产物与复现材料位置

- 本报告：`/workspace/mini-harness-tp5ojxpr/PR203-ubuntu-sigint-diagnosis-20261225.md`
- 临时复现材料（非交付、在 `/tmp/qa203/`）：
  - `fail_ubuntu.log` / `pass_ubuntu.log`、`job_fail.json` / `job_pass.json`
  - `probe.py`（同命令/fixture 探针）、`probe2.py`（带进程/信号状态采样）
  - `slow_*.json`（慢样本时间线）、`stress_w*.out`、`real_stress/w*.log`
  - `/tmp/qa203/repo`：`60e2b42` 的克隆（已还原插桩，`git status` 干净）
- 工作区仓库：未改代码/判据，未 commit/push/merge；仅本报告为未跟踪文件。
