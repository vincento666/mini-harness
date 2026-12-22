# agent-team-member-receipt：UAT（独立执行与判决）

**日期**：2026-12-22（propose 时立骨架，apply 后由独立代理执行与判决）。**执行**：待定（不得是实现者）；**判决**：执行者本人。实现者 = 开发工程师（`agv2_dc7d3d02…`），不参与本轮任何场次的执行或判决。

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`。观察表分「原始证据（实测）」与「判决」两栏，判决栏不得由实现者预填。

## 环境（执行者填实测，不抄实现者叙述）

- 交付树：`git fetch origin change/agent-team-member-receipt-bl08` → 远端 head（填 SHA）；基线 `00d7ae4`。
- 复现：建议 `git worktree add --detach /tmp/bl08-apply <head>`，与本文件同树的 `git status --short` 应为空。
- 跑法：`UV_FROZEN=1 uv run pytest ...`；探针自写，**不复用** `tests/test_team_member_receipt.py` 的断言（否则等于自证）。
- 真实端点：本 change 不要求（通知面是进程内派生，无网络路径）；若要跑，需要 `--proxy` 与密钥。

## 场次与观察表

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
|---|---|---|---|---|---|
| U1 | 一张表两面同值 | 造 5 个成员收尾词（`MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `ABORTED`），分别读 Lead 收到的通知正文与 `subagent` 回执 | 通知 `status=` 与回执 `status` 逐字相等；依次 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed` | 待填 | — |
| U2 | 取消不被读成完成 | Lead 的轮被取消 → 成员级联取消 → 读 Lead 收到的通知 | `status` 不是 `ok`；正文含 `stop_reason=ABORTED`；`session/end` 键集不变 | 待填 | — |
| U3 | 未识别词 | 子日志末条收尾词改成词表外的串 | 通知 `status != "ok"`；正文原样带出该词；不抛异常 | 待填 | — |
| U4 | 每成员恰一条 + 批量不丢不重 | ① 1 名成员收尾并重复触发收尾回调；② 2 名成员同时按末轮 `MODEL_COMPLETED` 收尾 | ① 恰 1 条；② 恰 2 条、`from_name` 互不相同、无重复 | 待填 | — |
| U5 | 通知不写日志 + 根已收尾 | ① 通知前后比对子日志字节；② 根 `ended` 后成员收尾 | ① 子日志字节与 `last_seq` 全等；② 不抛异常、`TEAM_TARGET_UNKNOWN`、根 `last_seq` 不变 | 待填 | — |
| U6 | 形状与门禁 | 四道门禁 + `openspec validate agent-team-member-receipt --strict` + 八键 / 八词 / `/health` 五键 / `protocol` | 全退出码 0、`TOTAL` ≥ 94、`pytest -q` ≥1691 passed；八键与八词逐字不变 | 待填 | — |

## 判词

**总判：待判决。**

## Attention（交付前证据审计）

- **门禁读数**：待填（贴命令与退出码原文）。
- **真实端点**：本 change 无网络路径，不要求；若要跑需密钥与 `--proxy`。
- **规格结构**：`openspec validate agent-team-member-receipt --strict` 待填。
- **有没有为了让判据变绿而放宽 AC 措辞**：N1 的 `ABORTED` 落 `io_failed`（人裁的词面 `failed` 不在 `SubagentStatus` 八词里），见 design §7 的 D-1；执行者请复核这条读法。
