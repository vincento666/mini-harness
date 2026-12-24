# N1：Windows Ctrl-C 收尾退出码 —— 差分证据（可复核）

结论先行：**判据本身是一个时序竞态；#187 的 8 个文件没有一个改过 Ctrl-C 投递，CI 真正跑的合并树里
投递代码与基线逐字节相同。基线那次绿、#187 三次红，是同一个竞态的不同落点，不是 #187 带进来的缺陷。**
证据全部在 windows runner 上实测，run/job id 见第 5 节。

## 0. 一句话答案

一次 Ctrl-C 只要落在 `_PySignal_Fini` 之后（解释器收尾，约 10 ms 宽）就足以把已经写好 `session/end`
的进程按平台默认处置杀掉，退出码 `0xFFFFFFFF`、stderr 无 traceback——**基线树上 9/10 可复现**；
整跑 + 负载下这条判据的失败率约 36%–48%（基线 12/25、#187 合并树 9/25），所以「基线绿、#187 3/3 红」
是同一分布里的两次抽样。收尾静音（本 change）把这个窗口彻底关掉：两种模式各 0/10、0/25，CI 两次 windows
整跑也全绿。

## 1. #187 相对 exp（3da2602）逐文件定位 —— 没有任何一个文件改投递

我先前说「#187 把投递从同步广播换成 20 ms 注入」**是错的**，在此纠正。

| 事实 | 读数 |
|---|---|
| #187 相对**自己的 base** `d07c267` 的改动 | 8 个文件：4 份 openspec 文档 + `src/mini_harness/provider/__init__.py`、`provider/openai_compat.py`、`tools/subagent.py`、新增 `tests/test_team_model_tiering.py`（**不含** `tests/cli_blackbox.py`） |
| `tests/cli_blackbox.py` 的 blob | `d07c267` → `0637eae991782cef26c58efffe2002dece0b273c`；`43b9996` → **`0637eae…`（同上）**；`3da2602` → `41c4c2ef94d449a710f84b03b8f49bcae7b6ac04` |
| 那 `41c4c2e` 是什么 | 是 #186（`b0c7fde`/`3da2602`「windows Ctrl-C 改用控制台广播投递」）换成的**一次性同步广播**实现；#187 的 base 早于 #186，所以它自己树上还是老的注入实现 |
| `git merge-base 3da2602 43b9996` | `d07c267`（= #187 的 base，不含 #186） |
| CI 实际 check 出的东西（attempt 3 日志） | `fetch … +1e66726…:refs/remotes/pull/187/merge` → `HEAD is now at 1e66726 Merge 43b99963481a6e755cb2f759956eda57c1febb87 into 3da2602fdc590c47cb65e98384e5244563b1fbaa` |
| 那棵合并树里的投递与判据 | `git ls-tree refs/pr187/merge tests/cli_blackbox.py` → `41c4c2e…`（广播）；`tests/test_cli_chat.py` → `a90079f…`（与基线同） |
| 我的本地复刻 | `probe/merge-187@623804c` 的树 `f4ad8f4…` **等于** CI 的 `refs/pull/187/merge` 树 `f4ad8f4…`（可 `git rev-parse` 复核） |

**所以：失败的三次跑用的是与基线完全相同的投递代码（`41c4c2e` 广播）与完全相同的判据（`a90079f`）。
「投递时序被 #187 改了」这个假设被逐字节否定。**

产品侧那三个文件也不在 `chat --provider mock --fixture` 这条路径上：`rebind_model` 只在有模型绑定时
被 `DefaultSubagentPolicy` 调用，目标用例不开子代理；`provider/__init__.py` 新增的 `openai_compat`
导入在基线也已经由 `session/assembly.py` 走通，导入图不变。新增的 `test_team_model_tiering.py` 文件名
字母序在 `test_cli_chat.py` 之后，跑在它后面。

## 2. A/B（同基线、同判据动作、同 runner 规格）

三棵树，两种模式，各一棵一份代码（`scripts/probe/ctrl_c_window.py`）：

- `base` = `3da2602`（CI 上绿的那棵树）
- `merge187` = `623804c`（树等于 CI 的 `1e66726`）
- `fix` = `aa4db3e`（本 change）

模式 `window`：等 `session/end` 落盘、再等注入的慢 `__del__` 写下标记（那一刻在 `_PySignal_Fini`
之后），**只送一次**。模式 `spray`：照抄判据的动作（提示符上送一次 → 关 stdin → 最多再连发 40 次、
`session/end` 一落盘就停手），并起 4 个忙循环压 CPU，复现整跑时的机器状态。

| 树 | `window`（10 轮） | `spray`（25 轮，带负载） |
|---|---|---|
| `base` 3da2602 | **9/10 红**，rc 只有 `{0, 4294967295}` | **12/25 红** |
| `merge187` 623804c | **9/10 红** | **9/25 红** |
| `fix` aa4db3e | **0/10 红** | **0/25 红** |

读数原文（每个 job 的日志里都有）：

```
RESULT base window rounds=10 reds=9 late_events=1 rounds_with_late=1 max_late_ms=34.1 rc_values=[0, 4294967295]
RESULT base spray rounds=25 reds=12 late_events=0 rounds_with_late=0 max_late_ms=0.0 rc_values=[0, 4294967295]
RESULT merge187 window rounds=10 reds=9 late_events=1 rounds_with_late=1 max_late_ms=48.6 rc_values=[0, 4294967295]
RESULT merge187 spray rounds=25 reds=9 late_events=0 rounds_with_late=0 max_late_ms=0.0 rc_values=[0, 4294967295]
RESULT fix window rounds=10 reds=0 late_events=0 rc_values=[0]
RESULT fix spray rounds=25 reds=0 late_events=0 rc_values=[0]
```

**关键否定证据**：`base` 自己也 12/25 红。所以「基线免疫、#187 引入缺陷」不成立；两棵树在这个判据上
的失败率（12/25≈48%、9/25≈36%）在抽样误差内一致，3/3 红对一个 p≈0.4 的竞态是完全正常的抽样结果，
而基线那一次绿是同一分布里的另一次抽样。

## 3. 窗口与迟到事件（数量 + 时间差）

每轮读数：`sends`（判据实际投了几发）、`end`（`session/end` 在盘上）、`receipts`（CLI 的 SIGINT 处理器
真正被叫到的次数，由 `sitecustomize` 套壳记录）、`late`（其中时间戳晚于 `session/end` 的）、
`send_to_death_ms`（最后一次投递到进程死亡）。

```
[base window r1] rc=0 sends=2 end=True mark=True receipts=2 late=1 max_late_ms=34.1 end_to_mark_ms=0.0 send_to_death_ms=138.5
[base window r2] rc=4294967295 sends=2 end=True mark=True receipts=1 late=0 max_late_ms=0.0 end_to_mark_ms=0.0 send_to_death_ms=9.8
[base window r3] rc=4294967295 sends=2 end=True mark=True receipts=1 late=0 max_late_ms=0.0 end_to_mark_ms=0.0 send_to_death_ms=9.8
[base spray r2] rc=4294967295 sends=2 end=True mark=False receipts=1 late=0 max_late_ms=0.0 send_to_death_ms=59.4
[base spray r3] rc=4294967295 sends=2 end=True mark=False receipts=1 late=0 max_late_ms=0.0 send_to_death_ms=72.0
[merge187 spray r4] rc=4294967295 sends=2 end=True mark=False receipts=1 late=0 max_late_ms=0.0 send_to_death_ms=99.0
```

怎么读：

1. **一发就够**（window）：`session/end` 落盘 → 标记已写下（`end_to_mark_ms=0.0`，同一毫秒）→ 送一发 →
   进程在 **9.8–12.4 ms** 后死亡，rc=`0xFFFFFFFF`，没有 traceback。这一发落在 `_PySignal_Fini` 之后，
   Python 层根本接不住（`receipts` 停在 1，没有第 2 条）。
2. **落在窗口之前的那一发是安全的**：`window r1` 有一次 `late=1`（`session/end` 之后 34.1 ms 才送达），
   但那一次在 `_PySignal_Fini` 之前，被 `_suppress_sigint` 接住，rc=0。所以「晚」本身不致命，
   「晚过 `_PySignal_Fini`」才致命。
3. **整跑形状（spray）里致命的那一发不留 receipt**：红的轮次 `sends=2`、`end=True`、`receipts=1`、
   `late=0`——第二发既没有出现在 receipt 日志里，进程又在投递后 **59.4–99.0 ms** 死亡，且 `session/end`
   早已在盘上。这就是「迟到事件落在无处理器窗口」的直接读数：它发生在 Python 层看不见的地方。
4. `fix` 树同样的两发下去 `receipts=0`、`rc=0`：控制台那一层就已经把 CTRL_C 忽略掉，Python 层连被叫到
   的机会都没有——这正是修复的作用面。

## 4. measured / inferred

**measured**
- #187 的 8 个文件不含 `tests/cli_blackbox.py`；`d07c267` 与 `43b9996` 的该文件 blob 同为 `0637eae…`
  （第 1 节全部行）。
- CI 跑的是合并树 `1e66726`（树 `f4ad8f4…`），其中 `tests/cli_blackbox.py`=`41c4c2e…`（广播）、
  `tests/test_cli_chat.py`=`a90079f…`；与基线同一份（第 1 节）。
- 基线上「一发落进收尾窗口」→ `0xFFFFFFFF`：9/10；#187 合并树 9/10（第 2 节 window）。
- 整跑形状 + 负载下的失败率：基线 12/25、#187 合并树 9/25（第 2 节 spray）。
- 致命窗口宽度 ≈ 9.8–12.4 ms（投递到死亡）；致命那一发在 Python 层没有任何 receipt（第 3 节）。
- 收尾静音后：window 0/10、spray 0/25；windows 整跑两次全绿（run `51616777309`/`51620133486`）。

**inferred（合理但未被单独观测）**
- 「基线那次 CI 绿是竞态赢了」：由 12/25 的失败率直接推得，但没有对基线连跑三次 CI 整跑来复现 3/3（成本另计）。
- 具体是哪一跳（conhost 的 CTRL_C 派发 / csrss 注入线程 / CRT 默认处置）把退出码定成 `0xFFFFFFFF`
  而不是 `0xC000013A`：只观测到这两个非 0 取值，C 层跳数未逐跳取证；机制结论（「无处理器 → 平台默认处置」）
  由 CPython 3.12 源码顺序支撑（`pylifecycle.c`：`flush_std_files` → `_PySignal_Fini` → `PyGC_Collect`
  → `finalize_modules`；`signalmodule.c` 的 `_PySignal_Fini` 对自定义处理器调 `PyOS_setsig(sig, SIG_DFL)`）。

## 5. 产物 / run 与 job 清单

- 取证分支：`probe/merge-187`（`623804c` = 与 CI 同树的合并；其上再带取证工作流
  `.github/workflows/probe-ctrl-c-diff.yml` 与 `scripts/probe/ctrl_c_window.py`）、`probe/ctrl-c-diff`
  （误建的空分支，内容等同 `3da2602`，未使用）。
- 取证 run：`51627307391`
  - base：job `159577694334`
  - merge187：job `159577693930`
  - fix：job `159577694401`
  - 上一轮（脚本有个 cp1252 打印 bug，数值同向）：run `51626396626`，base job `159574604986`、
    merge187 `159574605155`、fix `159574604649`
- 目标用例红跑原文（#187，attempt 3，run `51539277818` / job `159535016973`）：
  `FAILED tests/test_cli_chat.py::test_ctrl_c_at_the_prompt_ends_the_session_without_traceback … assert 4294967295 == 0`
  + `1 failed, 1744 passed, 46 skipped in 1036.26s`；attempt 2 job `159298011588` 同款。
- 修复的 windows 整跑：run `51616777309` / job `159542366498`（`1740 passed, 46 skipped in 865.40s`，
  覆盖率地板 `TOTAL 92.47%` 红 = N2）；run `51620133486` / job `159553700565`（`1740 passed, 46 skipped
  in 1414.08s`，覆盖率地板同样红）。
- 变异（撤静音）：run `51616790917` / job `159542414064` → 目标用例 `FAILED … assert 4294967295 == 0`
  （`1 failed, 1739 passed`）。
