# agent-team-cancel-propagation 代码审查（两轴）

**日期**：2026-12-22。**范围**：`git diff e121807..7b8e3eb`（`src/mini_harness/session/host.py` 的 `cancel_members` / `stop_members` / `cancel_session`、`tests/test_team_cancel_propagation.py`、两份 spec delta、design、UAT / 变异 / 真实端点记录）。**基线**：`exp/agent-team-0.1.5@7b8e3eb`（= 本 change 分支 head）。两轴：Standards 与 Spec，口径照 `docs/process/devops-loop.md` §4。

**审查者**：独立验收会话（测试工程师 Agent，非实现者）。**未起独立子代理**，属同上下文自审，按 devops-loop §4.6 标注「未隔离」。

**裁决**：`PASS`（无 blocker / major；2 条 minor 记账）。

## Standards

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| C2 | 规格写「『一个根会话名下的成员』SHALL 只有一个谓词」，但同文件里还有一个近似谓词：`roster_of` 用的是 `entry.name is not None and entry.roster_root == root_session_id`，比取消 / 收尾面多一个条件；两处为什么可以不同，规格没写 | `openspec/changes/agent-team-cancel-propagation/specs/subagent-delegation/spec.md:5`；`src/mini_harness/session/host.py:400`（`roster_of`）对 `:653-663`（`cancel_members`）。差别有理由（无名条目无法按名单呈现），但没写下来 | minor | 记账：在 `subagent-delegation` 那段加一句「读面 roster 另需 `name` 非空，因为要按名字呈现」，避免下一个人把 `roster_of` 也「统一」成同一个谓词后读面塌掉 |

Standards 轴逐项核过、判为无问题：**单一真源**（取消面与收尾面确实共用 `cancel_members`，`host.py:1720` 与 `:676`）；**只置位不等待**（`cancel_members` 只 `cancel_child`，`cancel_child` 只 `entry.cancel.set()`，`host.py:543-553`）；**收尾面不变**（`stop_members` 的等待段一字未动，`host.py:678-684`，上限仍是 `MEMBER_STOP_TIMEOUT_SECONDS`）；**退化路径**（根句柄缺失时 `tasks` 为空即 `return`，不白等，`host.py:677-679`，与注释一致）；**幂等与并发**（`list(state.children.items())` 先快照再逐个 `cancel_child`，条目被并发摘掉时 `cancel_child` 返回 `False` 而不是抛 `KeyError`）；**接口不扩**（无新端点、无新词、`protocol` 仍 `1`、事件类型零新增）；**范围**（`cli/host.py`、`interrupt_agent`、`tools/subagent.py` 零改动，`interrupt_agent` 的单目标语义由 `tests/test_team_cancel_propagation.py:275-301` 防回归）。

## Spec

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| C1 | 规格写了「级联 MUST NOT 清空它的队列」，但没有任何判据读根会话的待办队列 | Requirement：`openspec/changes/agent-team-cancel-propagation/specs/host-api/spec.md:5`；判据 `tests/test_team_cancel_propagation.py:146-190` 只断言 `202` / `{"cancelled": true}` / 受理耗时有界 / 条目仍在 / 成员 `ABORTED` / 列表 `ended` / 根 `turn/end` 与 `idle`，没有一条在取消前后比较根会话队列（`handle.queue` / `state.inboxes`） | minor | 记账：实现确实没碰队列（`cancel_session` 的 `host.py:1716-1727` 只置位 + 塌未决 question / approval），所以是「承诺未判据」，不是「判据不达标」。若要补，一条「取消前后根队列条数不变」即可 |

Spec 轴其余逐条核过：**命中集合**（`roster_root == 根` 而不是「全部 `children`」）有两条正反判据——`C1`（名下两名成员全部 `ABORTED`，`:146-190`）与 `C1b`（另一个根的成员取消位未置、`last_seq` / 字节 / `status` 全不变、无新增 `session/end`，`:196-226`）；**根空闲不级联**（`200 {"cancelled": false}` + 0.5 s 静默窗口内成员 `idle`、字节相等，`:235-266`）；**不等待**（受理耗时 < `SLOW_SECONDS / 2` 且此刻条目仍在，`:158-164`；UAT 指出的「不等待 / 不摘条目」时刻判据已在 `65abd09` 补上，变异 M8 证明有牙）；**只置位不摘条目**（同上 `:164`）；**收尾面退化路径**（根句柄缺失：不抛、两位都置真、`wait_for(1.0)` 不超时，`:323-338`）；**单目标不扩散**（`:275-301`）；**形状不漂移**（子日志 `seq` 连续、`session/start` 键集合不变、事件类型都在词表内、无 `team/*`，`:344-370`）。**口径冲突已核**：与 `POST /cancel` 的 200 / 202 映射、与 `cancel_child` 的单目标分支、与 `stop_members` 的三条既有调用点都没有矛盾（`cli/host.py` 零改动，`design.md` §3.3 逐条记了）。

## 两轴结论

- **Standards**：新增函数小、谓词单一、退化路径明确、既有等待段零改动，C2 是一句说明的欠账。
- **Spec**：两条 Requirement / 4 个 Scenario 都有点名的判据（含反例与隔离），C1 是一条「承诺未判据」的 minor。按「无 blocker / major」判 `PASS`，4.4 可勾。

## 复跑证据

- `UV_FROZEN=1 uv run --frozen pytest -q tests/test_team_cancel_propagation.py` → 与另两支合跑 `27 passed in 24.84s`（2026-12-22，本基线）。只证明当前代码与既有判据绿，不证明真实端点或 UAT（真实端点见 `docs/verification/agent-team-cancel-propagation-real-endpoint.md`）。
- `UV_FROZEN=1 scripts/check-change.sh agent-team-cancel-propagation`：勾 4.4 之前红项只有 `tasks.md:35` 的 4.4；勾后转绿（原始输出见交付说明）。
