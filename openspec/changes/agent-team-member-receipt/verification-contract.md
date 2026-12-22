# agent-team-member-receipt：验证契约（任务契约卡）

**日期**：2026-12-22（propose 时立）。apply 前由人审、apply 中逐条对照、收尾时逐条取证。

## 0. 目标与非目标

**一句话目标**：同一个成员收尾事实只有一张 `stop_reason → status` 表——宿主通知里的 `status` 与结构化回执由同一函数算出、逐字相等，且正文用 `stop_reason=` 带出原词。

**非目标（逐条列为不可做）**：

1. 不新增 status 词 / `ToolOutcome` 词 / `stop_reason` 词；不新增事件类型；不改 `protocol`（仍 `1`）。
2. 不改 `tool/result.subagent` 八键（不加第九键 `summary`）、不改 `session/end` / `turn/end` 的 payload 键集。
3. 不给 `user/message.payload.source` 加任何键（durable 形状 + 壳消费 + replay）。
4. 不合并 / 抑制批量通知、不改 Inbox 投递策略、不改 `derive_member_status` 三态。
5. 不碰 `events/**`、`loop/**`、`config/**`、`cli/host.py`、UI / 壳、`_receipt` / `_to_tool_result` / `_RESULT_WORDS` / `spawn*`。
6. 不替 BL-03 的回收 delta 与 C-07 的「完成通知」delta 做 sync。

## 1. 可执行验收标准

跑法：`UV_FROZEN=1 uv run pytest tests/test_team_member_receipt.py -q`。成员用真实 `run_session_env` + 真实 `child_finished` 收尾回调，不 mock 通知路径。

| # | 场景 | 期望值（钉死） | 证据等级 |
|---|---|---|---|
| N1 | 五种收尾词各造一段成员日志 | 通知 `status=` 依次 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed`；且与同一 `stop_reason` 下 `_child_outcome` 的 `status`、与 `subagent_status_of` 的返回值三处逐字相等（共用一份 `CASES` 常量，不各写一份） | 跑到（主判据） |
| N2 | 收尾词是词表外自造串 `SOMETHING_NEW` | 通知 `status != "ok"`；正文含 `stop_reason=SOMETHING_NEW`（原样，不改写、不报错） | 跑到 |
| N3 | 成员收尾后再手工调一次 `child_finished` | Lead 日志里该成员的 `user/message` 恰 1 条；`state.inbox(lead)` 深度 0 | 跑到（幂等） |
| N4 | 两名成员各按末轮 `MODEL_COMPLETED` 收尾（空闲回收的收尾形状） | 通知条数 == 2；`from_name` 互不相同；两条 `status` 都是 `ok`；无重复、无丢失 | 跑到（批量） |
| N5 | 根会话已 `ended` 后成员才收尾 | `notify_lead` 不抛异常；`deliver_to_session` 返回 `TEAM_TARGET_UNKNOWN`；根日志 `last_seq` 不变 | 跑到 |
| N6 | 通知前后对比 | 子日志 `path.read_bytes()` 与 `last_seq` 全等；Lead 只多一条 `user/message(source.kind=agent)` | 跑到 |
| N7 | 模型响应 2000 字符 | summary 段 ≤ `NOTICE_SUMMARY_LIMIT`(600) 且是原文前缀；`status=` / `stop_reason=` 段不被截断 | 跑到 |
| N9 | 形状不漂移 | `_receipt` 仍恰八键（`receipt` / `child_session_id` / `status` / `stop_reason` / `turns` / `steps` / `duration_ms` / `failure_code`）；`SubagentStatus` 仍八词；映射表键集合 == `STOP_REASONS`；表值全在八词内 | 跑到（守住） |
| N8 | 不回归 | `tests/test_team_messaging.py`（`:748` 按 C-1 收紧后）、`test_team_policy_roster.py`、`test_subagent.py`、`test_team_budget.py`、`test_cancel_propagation` / `test_team_idle_reclaim` 全绿；四道门禁退出码 0；`pytest -q` ≥1691 passed | measured（基线 1691 passed）/ 跑到（改后） |

**能杀死实现的变异（收尾时至少跑这五条，记入 `-mutation.md`）**：

1. `ABORTED` 的表项改回 `ok` → N1 必须红（证明「复用 `_child_outcome` 的 else 分支」是错的）。
2. 表外词的 default 落 `ok` → N2 必须红。
3. `_member_receipt` 只看最后一条 `turn/end`（丢 `session/end`）→ N1 的 `session/end` 场景必须红。
4. 正文模板删掉 `status=` 前缀 → 既有 `test_team_messaging.py:448` 必须红。
5. `_member_receipt` 顺手往 `session/end` 补一个 `failure_code` 键 → N6 / N9 必须红。
6. （附加）`notify_lead` 在空日志时不早退 → 既有早退判据必须红。

## 2. 改动白名单

允许：

- `openspec/changes/agent-team-member-receipt/**`（本 change 文档与 delta）
- `src/mini_harness/components.py`（**仅新增** `_STOP_REASON_STATUS` 与 `subagent_status_of`）
- `src/mini_harness/tools/subagent.py`（**仅** `_child_outcome` 的 status 取值 + `components` import 一行）
- `src/mini_harness/session/host.py`（**仅** `_member_receipt`、`notify_lead`、`components` import 一行）
- `tests/test_team_member_receipt.py`（新）
- `tests/test_team_messaging.py`（**仅** `:748` 那条期望）
- `tests/test_subagent.py`（**白名单外，已上报 D-4**：`:615-668` 那条取消路径期望随共表改口径）
- `tests/test_cli_subagent.py`（**白名单外，已上报 D-4**：`:1024-1029` 同一条取消路径的 CLI 黑盒期望）
- `docs/verification/agent-team-member-receipt-{uat,mutation}.md`
- `docs/lessons.md`（Learning Gate 收件箱）

**禁止**（出现即停手回报）：`events/**`、`protocol` 相关文件、`ToolOutcome` 字面量、`user/message` payload 形状、`session/end` / `turn/end` 键集、`loop/**`、`config/**`、`cli/host.py`、`components.py` 既有字面量、任何 UI / 壳目录。

## 3. 依赖与阻塞

- **已满足**：C-05（八键回执）、C-07（通知载体与 Inbox）、C-10（成员生命周期）、BL-03 / BL-04 / BL-05（均在 `00d7ae4`）。
- 无新增运行时依赖；不动 `pyproject.toml` 与覆盖率地板。
- **阻塞上报项**：**D-1**（人裁的「记 `failed`」不是 `SubagentStatus` 成员，本 change 落 `io_failed`）见 design §7，待裁；**D-2**（BL-03 / C-07 delta 未 sync）属既有账务；**D-3**（`ABORTED → ok` 分支**实测可达**，原件里 inferred 的「不可达」已被控制台推翻，见 design §7）已写进 delta 与判据（N1 + `tests/test_subagent.py` 取消路径）。

## 4. 回滚与可逆性

- **回滚方式**：`git revert` 该 change 的提交；回滚后通知恢复二值 `ok` / `failed`、正文没有 `stop_reason=` 段。
- **验回滚有牙**：revert 后 N1 / N2 必须红，N3 / N5 / N6 必须仍绿（只退口径、不退投递纪律）。
- **数据**：零数据面改动（不写事件、不改 payload、无迁移）；旧日志无需迁移。

## 5. 坏法清单（变异种子，收尾必跑）

见 design §5 的 M1–M6 表；至少执行 M1–M5，M6 作为附加。

## 6. 不验什么

- 不验 UI（无 UI 改动）。
- 不验「空闲回收与正常完成在词面上可区分」（本 change 明示不区分，见 delta 的已知代价）。
- `ABORTED → ok` 分支**已从「不验」转正**：实测可达（design D-3；`tests/test_subagent.py::test_a_cancelled_child_leaves_the_parent_result_without_a_receipt` 走的正是这条路径），可达性由 N1 与那条判据的 `TOOL_IO_FAILED` 期望钉住。
- 不验真实端点（本沙箱无密钥），留给验收会话。

## Attention（交付前证据审计，apply 收尾填）

- **门禁读数（原文，退出码全 0）**：`ruff format --diff src tests` → `174 files already formatted`；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`；`coverage run -m pytest -q` → `1706 passed, 29 skipped in 842.28s`；`coverage combine` → `Combined 396 files, skipped 202`；`coverage report --fail-under=94` → `TOTAL 9400 527 94.39%`；`openspec validate agent-team-member-receipt --strict` → valid；`scripts/check-import-boundaries.py` → 通过。基线 `00d7ae4` 是 1691 passed / 94.36%，本 change +15 条判据。
- **跑法偏差**：本沙箱所有 `uv run` 前置 `UV_FROZEN=1`（与 CI 同锁）。
- **真实端点**：未跑（无密钥、无 `--proxy`），留给验收会话。
- **UAT**：待独立代理，实现者未自我判定。
- **变异**：六颗种子的结果见 `docs/verification/agent-team-member-receipt-mutation.md`。
- **有没有为了让判据变绿而放宽 AC 措辞**：N1 的 `ABORTED` 取值从人裁的词面 `failed` 落成八词表里的 `io_failed`（D-1，因为 `failed` 不是 `SubagentStatus` 的成员，且本卡禁止扩词）；N1 的同一行还带来**一处白名单外改动**（D-3 / D-4）：任务卡判 `_child_outcome` 的 `ABORTED` 分支不可达，实测可达（`tests/test_subagent.py` 的取消路径），该路径父结果词从 `OK` 变成既有映射里的 `TOOL_IO_FAILED`，那条判据的两条期望随之改口径。其余判据照卡。
- **回滚有牙**：M1 就是「实现侧回滚 ABORTED 那一行」，它让 N1 变红而 N3 / N5 / N6 仍绿，与 §4 的回滚判据一致。
