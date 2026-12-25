# PR #212 独立验收评论只读监控报告

- 仓库：`vincento666/mini-harness`
- PR：https://github.com/vincento666/mini-harness/pull/212
- 监控方式：只读，每 60 秒执行 `gh pr view 212 --comments --json`（未跑验收、未判 PASS/ISSUES、未改 PR/代码/分支、未合并）
- 监控起止：2026-12-25 16:06:48 +08:00 起；2026-12-25 16:31:06 +08:00 检测到新验收结论评论并结束
- 轮询次数（成功）：27 次；未超时（45 分钟上限未触发）

## 结论

监控期间出现 1 条新的验收结论评论，已捕获并结束监控。以下为团队助理原文转述，不做任何二次判定。

## 验收评论元信息

- 作者：`vincento666`
- 评论时间：`2026-12-25T08:30:19Z`（2026-12-25 16:30:19 +08:00）
- 检测时间：`2026-12-25T16:31:06+08:00`
- 评论链接：https://github.com/vincento666/mini-harness/pull/212#issuecomment-8061054003
- 评论标题首行：## 独立验收结论：ISSUES（指定 head `5304be93` 的实现与 A1–A8 全部 PASS；但当前 PR head 已漂移到 `821d6590` 且含超范围文件，需先清理再复验）

## 评论原文（完整转述）

## 独立验收结论：ISSUES（指定 head `5304be93` 的实现与 A1–A8 全部 PASS；但当前 PR head 已漂移到 `821d6590` 且含超范围文件，需先清理再复验）

验收人：测试工程师（新会话独立上下文；只读验收，未改代码/判据、未 merge / push / force）。
验收对象：PR #212（base `exp/agent-team-0.1.5@1ccbb6e0`；任务指定 head `5304be93`；分支 `change/p4-line-model-rebind-v3`）。

### 0. 结论先行（含 head 漂移）

- **对指定 head `5304be93`**：A1–A8 + P4 机制、`git diff 1ccbb6e0..5304be93` = **8 files changed, 378 insertions(+), 15 deletions(-)**、四道门禁、`openspec validate --all --strict` 相对基线无新增红、分支无 force push —— 全部独立复核 **通过**。
- **但验收过程中远端分支 head 已被推进到 `821d6590`**（commit `feat: update workspace`，2026-12-25 16:12:11 +08:00，author `traeagent` / committer `trae-solo-agent`，是 `5304be93` 的快进子提交，非 force）。该提交仅新增 `reports/closeout-206-p4-2026-12-25.md`（+91 行）；当前 PR 实际 diff 为 **9 files +469/−15**，`gh pr view 212` 报 `changedFiles=9, additions=469, deletions=15`，与 PR 正文声称的 8 文件 +378/−15 **不一致**。该报告文件自身写着「本文件为未跟踪产物（`reports/` 不入库；参照 #206 提交 4e6c431a 撤掉 reports/ 的前例）」，属于超范围入库（且仓库 public，内容含内部流程/命令/用户名）。
- **因此对 PR #212 当前状态判 ISSUES**：需作者/人裁移除 `reports/closeout-206-p4-2026-12-25.md`（`821d6590` 只动了这一个文件，`git diff 5304be93..821d6590 -- src tests openspec docs pyproject.toml` 为空；如何处理该提交由人裁决，本验收不自行改写/force），并在清理后的 head 复验门禁与 diff。`5304be93` 本身无代码/判据问题。

### 1. 改动集 / 分支历史核对

- **指定 head 的 diff**：`git diff --shortstat 1ccbb6e0..5304be93` = `8 files changed, 378 insertions(+), 15 deletions(-)`，与声称一致；文件恰为：
  `openspec/changes/team-model-tiering/{design.md,tasks.md,specs/config-layering/spec.md,specs/subagent-delegation/spec.md}`、`src/mini_harness/provider/__init__.py`、`src/mini_harness/provider/openai_compat.py`、`src/mini_harness/tools/subagent.py`、`tests/test_team_model_tiering.py`；无依赖/UI/壳/文档外改动，`git diff --check` 干净。
- **内容基线**：8 文件在 `43b9996` 与 `8493a08` 上 diff 为空（逐字节同内容）；`3673af1..1ccbb6e0`（#206）文件集与本 PR 交集为空；`8493a08..5304be93` 文件集与 #206 改动集完全一致。
- **分支历史**：`5304be93` 为单提交（父 `1ccbb6e0`，commit message 带 cherry-pick 来源 `43b9996`）；PR timeline 仅有 committed / ready_for_review / cross-referenced，**无 `head_ref_force_pushed` 事件**；`821d6590` 是 `5304be93` 的快进子提交（`merge-base --is-ancestor 5304be93 821d6590` 成立），无历史改写。
- **其他 PR**：#187 由 `vincento666` 于 07:42:55Z 关闭（superseded，#212 作者未改它）；#208 保持 OPEN + draft，head `0fd4812` 未动。

### 2. A1–A8 逐条验证（独立脚本，不 import 仓库 tests/，只用生产 API + 自建假端点）

| # | 判据 | 结果 | 独立实测证据 |
|---|---|---|---|
| A1 | 绑定模型落到成员日志/线路，父不变，端点三事实逐字相同 | PASS | 成员假端点请求体 `model=cheap-model`、`Authorization: Bearer <父密钥值>`、路径 `/v1/chat/completions`、`reasoning_effort=low`；子日志 `model/request.model={cheap-model}`、`session/start.model=cheap-model`；父日志 `{parent-model}`；`provider/base_url/api_key_env` 三项与父逐字相同；把环境变量改成 `from-env` 后克隆仍用父密钥值 |
| A2 | 无 `model` 的 preset 继承父 | PASS | `reviewer` 成员日志与请求体均为 `parent-model` |
| A3 | schema 冻结（含嵌套） | PASS | `team_spawn` schema 键集 `[name,preset,task]`；`subagent` 键集 `[max_steps,sandbox,task]`；递归扫描 `model/tier/auto` 命中 0；`SubagentRequest` 无 `model` 字段 |
| A4 | 装配期拒绝 + CLI 退出 2 无日志 | PASS | 空串/纯空白/非字符串/mock 下写 `model` → `CONFIG_INVALID_VALUE`（detail 点名 preset）；`tier`/`auto` → `CONFIG_UNKNOWN_KEY`；`[subagent.presets.explorer].model` detail 指向 `[team.presets.explorer].model`；3 组 CLI 黑盒均退出码 2、`sessions/` 0 个日志 |
| A5 | 无退路（预算熔断只有一个 model 值） | PASS | 成员 `turn/end.stop_reason=TEAM_BUDGET_EXCEEDED`；日志 `model/request.model={cheap-model}`；假端点仅 1 次请求，请求体 `[cheap-model]` |
| A6 | 解耦 | PASS | 仅改 preset `model`：`session/start.tools`、`max_steps`（8）、`turn/start.sandbox=workspace-write`、`approval=auto`、非 subagent 组件逐项相同；请求体分别 `[cheap-model]` / `[review-model]` |
| A7 | 快照语义 | PASS | 只改 `model` 后 `catalog.revision` 变化、`config_hash` 同变；新成员用新模型、旧成员日志字节不变；`team.presets.reload` 事件 `applied`；HTTP 请求体 `[cheap-model, review-model]` |
| A8 | 零回归 | PASS | `PROTOCOL_VERSION=1`、`CONCRETE_EVENT_TYPES` 28 个；`tests/test_event_vocabulary.py` 通过；tests diff 仅新增 1 文件；本地四道门禁全绿 |
| P4 | `with_model` / `rebind_model` 机制 | PASS | `with_model`（`openai_compat.py:461`）透传 base_url / 密钥值 / reasoning_effort / transport（同对象）/ proxy / timeout_s，父实例 `_model` 不变；`rebind_model`（`provider/__init__.py:20-30`、`subagent.py:366`）返回新实例，`FixtureProvider` 原样返回；未原地改 `_model`、未用 `build_provider` 重建 |

- 判据有效性（红）：同一独立脚本在基线 `1ccbb6e0` 上 A1/A5/A6/A7/P4 失败（假端点收到请求体 `parent-model`），在 `5304be93` 上全 PASS；新增 `tests/test_team_model_tiering.py` 在 `5304be93` 5 passed，拷贝到基线 5 failed。
- 证据文件：`/home/trae/qa-pr212/verify_a1_a8.py`、`verify-result-head.json`、`verify-result-base.json`。

### 3. 门禁（measured）

- 已报 run **51745816076**（`workflow_dispatch`，head `5304be93`）三端全 `success`：
  - ubuntu：`1779 passed, 12 skipped`，`coverage TOTAL 9516 494 94.81%`
  - windows：`1745 passed, 46 skipped`，`coverage TOTAL 9516 534 94.39%`
  - macOS：`1778 passed, 13 skipped`，`coverage TOTAL 9516 492 94.83%`
  - 与任务所报读数完全一致。
- 另 PR 事件 run **51749404935**（`pull_request`，head 同为 `5304be93`）也全部 `success`（ubuntu 94.83% / windows 94.39% / macOS 94.85%）。
- 当前 head `821d6590` 触发的 run **51753236002**（截至 2026-12-25 08:29 UTC）：ubuntu `success`（1779 passed / 12 skipped，94.81%），windows/macOS 仍 `in_progress`。
- 本地独立 worktree 复跑（head `5304be93`，uv 环境）：`ruff format --diff` exit 0；`ruff check src tests` exit 0；`mypy --strict src` exit 0；全量 `1760 passed, 31 skipped in 832.66s`；`coverage report --fail-under=94` exit 0（`TOTAL 9516 525 94.48%`）。

### 4. OpenSpec

- `openspec validate --all --strict` 在 `1ccbb6e0` 与 `5304be93` 的输出**逐字节相同**：`Totals: 23 passed, 30 failed (53 items)`，新增红 **0**。
- `openspec validate team-model-tiering --type change --strict` 两处均 `is valid`。

### 5. 非阻塞观察（交回作者/人裁，不自行修改）

1. **超范围提交/PR 正文过期（已计入 ISSUES 主因）**：`821d6590` 的 `reports/closeout-206-p4-2026-12-25.md` 不在正文 8 文件清单内，且该文件自述不应入库；同时 PR 正文仍写「本 PR 自身的三端 gates：待跑」「不合并原因：…尚未跑」「读数随后回填本正文的评论」，与现实（已 ready、两次 gates 全绿、0 条评论）不一致；正文还声称 diff 为 8 文件 +378/−15，当前实际 9 文件 +469/−15。请清理该文件并更新正文。
2. **proposal A1–A8 的 `-k` 测试选择子在本分支收集不到用例**：`openspec/changes/team-model-tiering/proposal.md:95-102` 的 `-k binds_the_child_endpoint / inherits_the_parent / tool_face / budget_break / decoupled / reloaded_model / snapshot_revision` 实测均 `no tests collected`；本 PR 新增 5 条测试（`tests/test_team_model_tiering.py:166/208/238/260/282`），`tasks.md` 的 1.2/1.3/1.6/2.3/2.4/3.1/3.2/3.3 仍勾空（「判据随 P4 补」）。本次已用独立脚本逐条验证行为全部通过；若要求 change 的可执行验收命令能在仓库内直接跑，需后续补齐测试或同步 proposal 选择子（不阻塞本 P4 切片的实现正确性）。
3. 本地 coverage 中 `src/mini_harness/provider/__init__.py:28`（`FixtureProvider` 原样返回分支）未被仓库测试覆盖，仅由独立脚本覆盖；门禁读数仍 ≥94%。

**建议下一步**：由作者/人裁处理 `821d6590`（移除 `reports/closeout-206-p4-2026-12-25.md`，不自行 force 改写历史）、更新 PR 正文；清理后 head 复验三端 gates 与 diff 后再交用户合并。本验收只读，未对 PR 做任何修改或合并。


---

## 检测时刻 PR 状态（只读快照）

- state：`OPEN`
- head：`821d6590abdd9c6fdd5dd4de01f3af2b1d2bcde1`（分支 `change/p4-line-model-rebind-v3`）
- base：`exp/agent-team-0.1.5`
- title：change(p4): 派生期按绑定模型克隆 provider（v3，base exp@1ccbb6e0，取代 #208）
- updatedAt：`2026-12-25T08:30:19Z`

### checks / gates

| check | workflow | status | conclusion | 详情 |
|---|---|---|---|---|
| gates (windows-latest) | gates | IN_PROGRESS | - | https://github.com/vincento666/mini-harness/actions/runs/51753236002/job/159990776411 |
| gates | gates | COMPLETED | SKIPPED | https://github.com/vincento666/mini-harness/actions/runs/51753236506/job/159990780424 |
| auto-pr | auto-pr | COMPLETED | SUCCESS | https://github.com/vincento666/mini-harness/actions/runs/51753230242/job/159990755990 |
| key-check | real-endpoint | COMPLETED | SUCCESS | https://github.com/vincento666/mini-harness/actions/runs/51753230234/job/159990756239 |
| gates (ubuntu-latest) | gates | COMPLETED | SUCCESS | https://github.com/vincento666/mini-harness/actions/runs/51753236002/job/159990776345 |
| gates (macos-latest) | gates | IN_PROGRESS | - | https://github.com/vincento666/mini-harness/actions/runs/51753236002/job/159990775916 |
| real-endpoint | real-endpoint | COMPLETED | SUCCESS | https://github.com/vincento666/mini-harness/actions/runs/51753230234/job/159990834882 |
