# agent-team-member-receipt：UAT（独立执行与判决）

**日期**：2026-12-22（propose 时立骨架，apply 后由独立代理执行与判决）。**执行**：测试工程师（独立会话 `agv2_f0ca96…`，未参与实现）；**判决**：执行者本人。实现者 = 开发工程师（`agv2_dc7d3d02…`），不参与本轮任何场次的执行或判决；下表证据与判决均按执行者报告原文誊写（报告与原始输出见 `bl08-independent-acceptance-20261222/`，含 `SHA256SUMS`）。

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`。观察表分「原始证据（实测）」与「判决」两栏，判决栏不得由实现者预填。

## 环境（执行者填实测，不抄实现者叙述）

- 交付树：`git fetch origin change/agent-team-member-receipt-bl08` → `bc491b7ff1e397da6b590947ef4b9bbfbd481d13`（远端 head 实拉）；基线 `00d7ae4f6b6a94d91950ceb7db3f700bd42bfe69`。
- 复现：建议 `git worktree add --detach /tmp/bl08-apply <head>`，与本文件同树的 `git status --short` 应为空。
- 跑法：`UV_FROZEN=1 uv run pytest ...`；探针自写，**不复用** `tests/test_team_member_receipt.py` 的断言（否则等于自证）。
- 真实端点：本 change 不要求（通知面是进程内派生，无网络路径）；执行者仍额外跑了一轮 DeepSeek 真实端点（显式 `--proxy`），读数见 U2 与 Attention。

## 场次与观察表

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
|---|---|---|---|---|---|
| U1 | 一张表两面同值 | 造 5 个成员收尾词（`MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `ABORTED`），分别读 Lead 收到的通知正文与 `subagent` 回执 | 通知 `status=` 与回执 `status` 逐字相等；依次 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed` | 扩到 9 个 `STOP_REASONS` + 表外词 + 空串共 11 组参数化探针全过：通知 `status=` 与 `_child_outcome().status`、`subagent_status_of()` 三处同值；`ABORTED` 三处均 `io_failed`（≠ `ok`），通知原文 `成员 builder 收尾：status=io_failed；stop_reason=ABORTED；成员做完了` | PASS |
| U2 | 取消不被读成完成 | Lead 的轮被取消 → 成员级联取消 → 读 Lead 收到的通知 | `status` 不是 `ok`；正文含 `stop_reason=ABORTED`；`session/end` 键集不变 | 真实端点 B（DeepSeek，显式 `--proxy`）：成员 `session/end.stop_reason = ABORTED`，Lead 收到 `成员 cancelled 收尾：status=io_failed；stop_reason=ABORTED；它没有留下收尾文本。`；`session/end` payload 键集 `["steps","stop_reason"]`；取消路径端到端探针另读到 `_to_tool_result` = `TOOL_IO_FAILED`、`meta is None`（回执仍不产出） | PASS |
| U3 | 未识别词 | 子日志末条收尾词改成词表外的串 | 通知 `status != "ok"`；正文原样带出该词；不抛异常 | `SOMETHING_NEW` 与空串两例均 `io_failed`，`stop_reason=` 原样带出，无异常 | PASS |
| U4 | 每成员恰一条 + 批量不丢不重 | ① 1 名成员收尾并重复触发收尾回调；② 2 名成员同时按末轮 `MODEL_COMPLETED` 收尾 | ① 恰 1 条；② 恰 2 条、`from_name` 互不相同、无重复 | 重复回调仍 1 条；除卡上 2 名外另加 8 名，逐条收尾与同一拍连发两种形状均 8 条，`from_name` / `from_session_id` 各 8 个互异，Inbox 深度 0 | PASS |
| U5 | 通知不写日志 + 根已收尾 | ① 通知前后比对子日志字节；② 根 `ended` 后成员收尾 | ① 子日志字节与 `last_seq` 全等；② 不抛异常、`TEAM_TARGET_UNKNOWN`、根 `last_seq` 不变 | ① `path.read_bytes()` 与 `last_seq` 全等；② 不抛异常、`deliver_to_session` 返回 `TEAM_TARGET_UNKNOWN`、根 `last_seq` 不变 | PASS |
| U6 | 形状与门禁 | 四道门禁 + `openspec validate agent-team-member-receipt --strict` + 八键 / 八词 / `/health` 五键 / `protocol` | 全退出码 0、`TOTAL` ≥ 94、`pytest -q` ≥1691 passed；八键与八词逐字不变 | 六道门禁全 exit 0：`174 files already formatted` / `All checks passed!` / `no issues found in 62 source files` / 边界脚本通过 / `1706 passed, 29 skipped`、`Combined 396 files, skipped 202`、`TOTAL 9400 527 94.39%` / 本 change `validate --strict` valid；形状快照与基线 `IDENTICAL`（八键、`SubagentStatus` 八词、`ToolOutcome` 39 词、事件 28、`PROTOCOL_VERSION=1`、`RECEIPT_VERSION=1`、`vocabulary.py` sha256 相同） | PASS |

## 判词

**总判：PASS WITH FINDINGS**（执行者原话：PASS；无 FAIL，无 BLOCKED；F1 需人裁，F2/F3 建议合并前修；F4–F6 为观察 / 既有账务 / 已接受代价）。方法：自写 27 条探针（不复用实现者断言）+ 六道门禁复跑 + 变异 6+1 颗复跑 + 真实端点（DeepSeek）。

发现清单（按严重度，原文摘要）：

| ID | 级别 | 内容 | 处置 |
|---|---|---|---|
| F1 | 需人裁 | 白名单外两处测试期望 + 取消路径父结果词 `OK → TOOL_IO_FAILED`（父侧可见行为变化） | 人审时显式签署；已披露，不阻断验收 |
| F2 | 低（文档自洽） | `verification-contract.md` §3/§6 仍写「`ABORTED → ok` 分支不可达 / 不验可达性」，与 design §7 D-3（实测可达）及实际判据相反 | **已修**（本分支收口提交，见 §6 现状表述） |
| F3 | 低（记账） | `proposal.md` §规模 的分文件明细与最终树不符（分项合计 385 vs 实测 398；头条 `+375/−23 = 398 / 7 文件` 正确） | 未在本轮改，留人裁 |
| F4 | 观察（非缺陷） | 通知正文把 `name` 直插字段段，名字含 `；status=ok；` 会带歪字段；生产入口 `team_spawn` 的 `name` 受 `^[a-z][a-z0-9_-]{0,31}$` 约束，当前不可利用 | 不修 |
| F5 | 信息（既有账务） | `openspec validate --all --strict` 基线上就红（30/53，本 change 新增 1 项通过、0 项新增失败） | 记入 `docs/CURRENT.md` 开放缺口 |
| F6 | 已知代价（已接受） | ① 空闲回收读 `ok`；② 成员 `session/end` 无 `failure_code`，通知面分不出 `denied_by_approval` 与 `denied_by_fence`；③ 成员本来没有回执，两面同值只在共用函数层成立 | 按既定口径接受 |

## Attention（交付前证据审计）

- **门禁读数（执行者在被测树 `bc491b7` 复跑，`UV_FROZEN=1`，退出码全 0）**：`ruff format --diff src tests` → `174 files already formatted`；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`；`python scripts/check-import-boundaries.py` → 通过；`coverage erase → run -m pytest -q → combine → report --fail-under=94` → `1706 passed, 29 skipped in 831.97s`、`Combined 396 files, skipped 202`、`TOTAL 9400 527 94.39%`；`scripts/check-lessons.py` → 通过（收件箱 15/15，`NO-PROMOTION` 合规）。
- **真实端点**：跑了（DeepSeek `deepseek-flash` + 显式 `--proxy`）。A 真 `team_spawn` → 空闲回收 → `status=ok；stop_reason=MODEL_COMPLETED`；B 真取消 → `status=io_failed；stop_reason=ABORTED`；`real_exit=0`。只作验收附加证据，不替代门禁。
- **规格结构**：`openspec validate agent-team-member-receipt --strict` → valid（exit 0）；`openspec validate --all --strict` → **exit 1**（`24 passed, 30 failed`），基线同命令 `23 passed, 30 failed`，本 change 新增 1 项通过、0 项新增失败（F5，既有账务）。
- **有没有为了让判据变绿而放宽 AC 措辞**：N1 的 `ABORTED` 从人裁词面 `failed` 落成八词表里的 `io_failed`（D-1，`failed` 不是 `SubagentStatus` 成员且本卡禁止扩词）；另有 D-3 / D-4 的白名单外两处期望改动（`tests/test_subagent.py` / `tests/test_cli_subagent.py` 的取消路径），执行者判定为「语义修正的必要对齐」而非放宽，但列为 F1 待人工签署。其余判据照卡。

