# shell-s2-workbench — 变异测试（一轮）

**日期**：2026-12-10。**范围**：壳（`shell/src`）S2 投影与路由。判据：每个变异至少被一条测试杀死；本轮无存活变异。

## 变异记录

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| 1 | Todo 轮清空失效 | `deriveTodos` 不再在 `turn/start` 清空 | `tests/core/todos.test.ts` › turn/start 清空上一轮 |
| 2 | 轮次取值错位 | `goalRounds` 的 `round` 改用 `revision` | `tests/core/goals.test.ts` › 轮次取 source.round、revision 不当轮次 |
| 3 | 忽略 edit 唯一匹配 | 去掉 `matches > 1 && !replaceAll` 拒绝分支 | `tests/core/files.test.ts` › edit 的 before/after 与 replace_all |
| 4 | 围栏文案错位 | `STALE_EDIT` 文案换成「先 read 再 write/edit」 | `tests/core/fences.test.ts` › 七条码到文案逐字固定 |
| 5 | 工件路径编码错误 | `encodeArtifactPath` 整条 `encodeURIComponent`，把 `/` 编掉 | `tests/core/artifacts.test.ts` › 路径逐段编码且保留分隔符 |
| 6 | 危险协议放行 | `classifyTarget` 不再拦 `file:`/`javascript:`/`data:` | `tests/core/links.test.ts` › 危险协议与裸路径不生成链接 |

## 还原与基线

每个变异跑完都还原并确认：`grep -rn "MUTATION" src tests` 无残留；随后 `npm run typecheck` 与全量 vitest（28 文件 / 110 测试）恢复全绿。

## 覆盖缺口

- 本轮未变异 UI 组件的 Tailwind 类选择（形状断言只钉 `aria-label` 与 `data-*`），视觉回归不在 S2 判据。
- 真实端点帧快照见 tasks 6.3/6.4：`shell/tests/fixtures/s2-goal-real.jsonl` 由会话 `6965a6ea…` 捕获，`tests/core/fixture.test.ts` 逐项断言。
