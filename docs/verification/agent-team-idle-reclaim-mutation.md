# agent-team-idle-reclaim：变异测试（BL-03）

**日期**：2026-12-22。基线 `exp/agent-team-0.1.5@7b8e3eb`；变异前树：`change/agent-team-idle-reclaim@fa0191f`。
每轮做法：改坏一处实现 → 跑**全量** `pytest -q -p no:cacheprovider` → 记录哪些判据变红 → `git checkout -- <file>` 还原 → 复跑确认回到基线。

跑法前缀 `UV_FROZEN=1 uv run …`：本沙箱的 `uv run` 不带 `--frozen` 会重解析依赖并失败（`aiohttp>=3.14.5` 与仓库锁文件的口径冲突），`--frozen` 与 CI 用的是同一份锁。

## 变异清单

| # | 变异（改法） | 改的文件 | 全量读数（原文） | 哪些判据变红 | 判决 |
|---|---|---|---|---|---|
| M1 | `wait_team_message` 忽略 `timeout`：`deadline = None if timeout <= 0 else …` → `deadline = None`（恢复无限等待） | `loop/turn_loop.py` | `2 failed, 1685 passed, 29 skipped in 810.08s` | `test_the_idle_timeout_reclaims_the_member_and_returns_the_quota`（I1）、`test_the_reclaim_reuses_the_last_turn_stop_reason`（I4） | 被杀 |
| M2 | 默认值从 `0` 改成正数：`build_team_idle_timeout` 的 `return 0.0` → `return 0.5`、`raw.get(…, 0.0)` → `raw.get(…, 0.5)` | `config/assembly.py` | `3 failed, 1684 passed, 29 skipped in 785.65s` | `test_the_default_zero_keeps_the_member_idle`（I2）、`test_the_idle_timeout_config_domain`（I6）、**以及既有的 BL-05 反例** `test_team_cancel_propagation.py::test_cancelling_an_idle_root_leaves_its_idle_member_alone`（`idle` 成员被默认上限收走了，条目不在 `children` 里） | 被杀（3 条，含一条既有反例） |
| M3 | 超时路径写「回收专用」词并补一次收尾：在 `if message is None:` 之前插 `end_session(env=env, stop_reason="IDLE_TIMEOUT", steps=steps)` | `loop/turn_loop.py` | `37 failed, 1650 passed, 29 skipped in 785.27s` | 判据文件内 3 条：`test_the_reclaim_reuses_the_last_turn_stop_reason`（I4，`session/end` 2 条）、`test_cancelling_an_idle_member_around_the_deadline_ends_it_once`（I5a，2 条）、`test_cancelling_does_not_wait_out_a_long_deadline`（I5b，2 条）；判据文件外由词表判据兜住：`test_vocabulary_reachability.py::test_every_stop_reason_is_reachable`（左侧多出 `IDLE_TIMEOUT`）等 34 条 | 被杀 |

M3 复现只在判据文件上做过一次（`3 failed, 6 passed in 5.59s`），用来逐个点名；上表的全量读数取自完整跑。

## 存活情况

**3/3 全杀，存活 0。** 三条必跑种子与任务卡 §3 的三条一一对应：

1. 忽略 `timeout`（恢复无限等待）→ I1 红。
2. 默认值 `0` 改成正数 → I2 红（并连带打红 BL-05 的既有反例）。
3. 超时路径写专用词 / 二次收尾 → I4 / I5 红（并由词表可达性判据兜底）。

## 值不值得记的两条观察

1. **M2 打红既有判据是意外收获，也是「默认关」这条契约的最强护栏**：`test_cancelling_an_idle_root_leaves_its_idle_member_alone`（BL-05 C2）本来与空闲上限无关，但它的造场是「根空闲 + 一名 `idle` 成员」，只要默认值不是 `0`，那个成员就会被收走。说明「默认关」不只由新判据守，也由既有反例守——这比再补一条新判据更值。
2. **M3 的两条并发路径都被「收尾唯一」钉住**：M3 的坏法同时踩了 I4（词）与 I5（条数），因为 `if message is None:` 这一支同时承接取消与超时。这也解释了为什么 design §7 D-2 把 I5 的判据写成「取消优先 = 单次收尾 + 词不变」：改判据为「必须是 `ABORTED`」既与实测矛盾，也少钉了「二次收尾」这个真实的坏法。

## 还原确认

三轮都在 `src/` 上 `git checkout --` 还原，随后 `git status --short` 为空；最终树（`97e7650`）复跑全量：`1687 passed, 29 skipped in 824.42s`、`TOTAL 9391 条语句 / 530 未覆盖 / 94.36%`（地板 94）。变异期间未提交任何改动。

## Learning Gate（三条）

- **可执行**：无新增执行器需求——「默认值必须显式配一条反例判据」已被本 change 的 I2 落地，且 M2 证明它有效；`UV_FROZEN=1` 是本沙箱的环境特例，不进仓库脚本（CI 上 `uv run` 不带它也正常）。
- **判断**（候选，未晋升）：**给机制加默认关闭开关时，先找既有的「默认态」反例判据，那条往往比新写一条更能守住默认值**（M2 的意外收获）。
- **一次性**：`--basetemp=.tmp/<name>` 在本沙箱不可用（父目录不存在 → 1313 条 ERROR），全量跑一律用默认 basetemp。属环境事实，与代码无关。

**收件箱状态**：`docs/lessons.md` 收件箱 15/15 已到顶（`grep -c '^### L-'`），本轮**NO-PROMOTION**：上面两条判断类候选留在本页，等下一次消化时再决定是否入箱。
