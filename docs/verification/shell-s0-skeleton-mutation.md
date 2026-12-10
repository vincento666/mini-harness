# shell-s0-skeleton — 变异记录

**日期**：2026-12-10。**基线**：`npm run test`（26 条）与 Playwright（19 条）全绿。

每轮只改一处实现 → 跑对应测试 → 记录变红的判据 → 还原。E2E 轮先 `npm run build` 再跑。
存活变异为零；其中一次是语义等价的 dud，已按规则替换。

| # | 变异 | 改法 | 变红的测试 | 判决 |
|---|---|---|---|---|
| M1 | 去重边界 | `reduce` 的 `seq <= lastSeq` → `<`（同 seq 重复帧放行） | `reduce.test`「同一帧喂两次只出现一次，游标取最大值」 | 杀死 |
| M2 | 游标不前进 | `reduce` 返回 `lastSeq: state.lastSeq` | `reduce.test` 3 条（去重/乱序/游标）＋ `transcript.test` 的 visibleCanvas | 杀死 |
| M3 | 两段切换边界 | `visibleCanvas` 的 `< baseline.lastSeq` → `<=`（提前一帧丢基线） | `transcript.test`「未追平基线时显示 snapshot，追平后原子切到投影」 | 杀死 |
| M4 | 分页阈值（原改法） | `countBusiness(records) <= limit` → `<` | 无 | **dud**：恰好等于阈值时 `kept == limit`，循环条件也不触发，结果等价；不算存活 |
| M4b | 分页保留边界 | `while (kept > limit …)` → `>=`（多折一轮） | `paging.test`「超过 2000 时按 turn/start 整轮截头并报折叠轮数」 | 杀死 |
| M5 | 退避公式 | `2 ** (failures-1)` → `failures-1`（线性 0/1/2…） | `connection.test`「退避按 1/2/4… 指数增长并以 30s 封顶」 | 杀死 |
| M6 | 无游标回放 | `/events` URL 追加 `?from=0` | E2E「活会话两段式…」断言无 `from`；E2E「事件时间线…」断言 `seq=0` 行存在 | 杀死（2 条） |
| M7 | `stream/end` 不重连 | 终态分支 `return` → `throw`（落进重连 catch） | E2E「session_ended 后显示终态且不再重连」 | 杀死 |

**覆盖缺口与补救**：M3 首次暴露 `visibleCanvas` 没有单测（只有 E2E，无法区分“早一帧切”）；已在 `shell/tests/core/transcript.test.ts` 补「未追平基线 → snapshot、追平 → 投影」的判据后才杀死 M3。M4 的原改法确认是 dud，改用 M4b 才触达可观察行为。

**还原确认**：`git status --short` 只显示本轮预期的新增验证文档与测试，实现文件无 diff；随后 `SHELL_GATES_SKIP_INSTALL=1 ../scripts/shell-gates.sh` 回到全绿。
