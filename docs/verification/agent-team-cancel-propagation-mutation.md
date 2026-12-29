# agent-team-cancel-propagation：变异一轮

**日期**：2026-12-22。**判据面**：`tests/test_team_cancel_propagation.py`（C1 / C1b / C2 / C3 / C4 / C5）。**脚本**：`evidence/mutate_bl05.py`（一次性，随产物导出；应用变异 → 跑对应判据 → `git checkout --` 还原 → 复核 `git status` 与基线）。

判据：每个变异被至少一条判据杀死；存活的算覆盖缺口，补一条能杀死它的判据（先确认它在变异下红）。

## 结果：**8/8 全杀，存活 0**

| # | 变异（改法） | 文件 | 期望 | 实测被杀于 |
|---|---|---|---|---|
| M1 | 删掉级联：`cancel_session` 不再调 `cancel_members` | `session/host.py` | C1 | `test_cancelling_the_root_turn_takes_running_members_with_it` |
| M2 | 放宽筛选：命中条件改成「全部 `children`」（`or True`） | `session/host.py` | C1b | `test_cancelling_one_root_leaves_the_other_roots_member_alone` |
| M3 | 根空闲也级联：把级联提到 `running` 守卫之前 | `session/host.py` | C2 | `test_cancelling_an_idle_root_leaves_its_idle_member_alone` |
| M4 | 只停一个：级联循环里 `break` | `session/host.py` | C1 | `test_cancelling_the_root_turn_takes_running_members_with_it` |
| M5 | 退化路径跳过置位：`stop_members` 在根句柄缺失时直接 `return` | `session/host.py` | C4 | `test_stop_members_without_a_root_handle_sets_the_bits_and_returns` |
| M6 | 打断也扩散：`interrupt` 末尾调 `cancel_members` | `session/host.py` | C3 | `test_interrupting_one_member_does_not_spread_to_the_others` |
| M7 | 成员收尾词写成 `MODEL_COMPLETED` | `loop/turn_loop.py` | C1 | `test_cancelling_the_root_turn_takes_running_members_with_it` |
| M8 | 取消面变成「同步等待」：级联之后阻塞 3.0 s 再返回（模拟把等待塞进取消面） | `session/host.py` | C1 | `test_cancelling_the_root_turn_takes_running_members_with_it`（`assert 2.99 < 2.5` 红） |

运行读数（原文）：`基线：本 change 判据全绿` → 七行「杀死 …」→ `还原后 git status：干净` → `还原后基线：全绿` → `本轮 7 个变异都被杀死`。脚本退出码 0。M8 在 UAT 之后单跑（上面那条 `assert 2.99 < 2.5` 就是它的实测），还原后 `git status` 干净。

## 中途暴露的两个判据短板（当天补掉，判据变红在前）

1. **M3 首轮存活**：C2 在 `POST /cancel` 返回后**只核一次**，而成员的轮询间隔是 20 ms——「被取消了、但还没来得及反应」的坏实现能逃过。补法：C2 改成「静默窗口」（0.5 s 内每 20 ms 复核 `last_seq`、`session/end` 与字节数），先确认 M3 下变红再转绿。
2. **UAT 判了一条判据短板（U1 = PWF）**：规格写着端点「MUST NOT 等成员收尾才返回」，但 C1 只核最终结果、没有时刻断言——「级联改成等待」这一族在 C1 下不一定红。补法：C1 在取消响应返回处加两个时刻断言（耗时 < `SLOW_SECONDS/2`、条目此刻仍在），M8 是它的对表。
3. **失败路径不清理导致 pytest 收尾干等**：断言先红时成员任务还在跑，`pytest-asyncio` 的循环收尾会挂住（实测 4 分钟不返回）。补法：统一 `_cleanup`（停成员 + 等成员收尾通知唤醒的那些轮静止）。这不是判据语义的放宽，而是让「红」也能按时收敛。

## 等价性说明（哪些不算变异）

- 「把级联改成 `await` 等待成员收尾」没有单列：`cancel_session` 一旦变成协程，端点里的 `if cancel_session(handle):` 永远为真且从不执行协程体——成员根本收不到信号，C1 直接红；这条与 M1 同族，不重复计数。
- 只改注释 / 改文案的变异是 dud mutant，不算。

## Learning Gate（收尾四项之一）

本轮可复用教训按三类归档：

| 类 | 内容 | 处置 |
|---|---|---|
| 可执行 | 判「**没发生**」的判据要带静默窗口：只核一次会把「慢反应」的坏实现放过去（M3 实测存活）。执行器：本 change 的 C2 已按此写；后续团队面新判据照此办 | 已落地（`1a61491`） |
| 可执行 | 断言先红时也要把后台成员停掉，否则 `pytest-asyncio` 收尾会挂住整轮（实测 4 分钟）。执行器：`_cleanup` 模式 | 已落地（同一提交） |
| 判断 | 「取消一条已在跑的 `bash` 要等它自己的进程收掉」是既有语义，不是本 change 的缺陷；判据的等待上限要按它取值，别拿 `sleep` 猜 | 记入本文件，不晋升 `docs/lessons.md`（收件箱已满 15 条，按规则先消化再进） |
| 一次性 | 本机 `uv run` 非 frozen 会因 `aiohttp>=3.14.5` 在 `python_full_version >= 3.15` split 上重解析失败；pre-commit hook 同理，提交时带 `UV_FROZEN=1` | 一次性，不晋升 |

**结论**：`NO-PROMOTION`（收件箱 15/15 已到顶，等下一次消化时再把上表两条「可执行」并入收件箱的既有执行器 checklist）。
