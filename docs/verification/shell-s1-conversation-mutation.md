# shell-s1-conversation — 变异测试

**日期**：2026-12-10。方法：逐个改坏实现 → 跑对应判据 → 记录哪些测试变红 → 还原并回基线。每个变异都改变可观察行为。

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| M1 | 定稿追加而非替换 | `core/transcript.ts`：`model/response` 收口时把 `slot.message.text = text` 改成 `+= text` | `tests/core/stream.test.ts` 的「model/response 原子替换流式缓冲」「定稿后迟到 chunk 不再进入画布」「attempt 部分内容移除」等 3 条 | 杀死 |
| M2 | 无限等待被当成倒计时归零 | `core/pending.ts`：`remainingSeconds` 在 `timeoutSeconds <= 0` 时返回 `0` 而不是 `null` | `tests/core/pending.test.ts` 的 `remainingSeconds` 用例 | 杀死 |
| M3 | 手动展开仍被自动折叠 | `core/transcript.ts`：`turn/end` 折叠条件改成恒真 `if (true)` | `tests/core/stream.test.ts` 的「手动展开的轮保留过程行」 | 杀死 |

## 基线确认

- 还原后 `npm run test`：14 个测试文件、59 条全绿。
- `npm run typecheck`、`npm run build`、`shell-gates.sh` 全绿。

## 结论

三个变异均被至少一条测试杀死，无存活变异；本轮不需要补覆盖缺口。更细的审批超时、404 退场、工具失败态已由 RTL/E2E 判据覆盖，未在本轮重复变异。
