# agent-team-member-receipt：design

## 1. 范围与分层

改动只落在「一处表 + 两个调用点」：

- **词表层**（`src/mini_harness/components.py`）：新增模块级表 `_STOP_REASON_STATUS` 与纯函数 `subagent_status_of(stop_reason, failure_code=None) -> SubagentStatus`。**不改** `SubagentStatus`（八词）与 `SubagentOutcome` 的任何字面量。
- **回执侧**（`src/mini_harness/tools/subagent.py`）：`_child_outcome` 的五条分支改为取共用函数的值；`detail` / `failure_code` / `final_text` 不动。
- **通知侧**（`src/mini_harness/session/host.py`）：`_member_receipt` 返回 `SubagentStatus` + 原词 + summary；`notify_lead` 的正文模板追加 `stop_reason=` 段。
- **判据**（`tests/test_team_member_receipt.py`，新）+ `tests/test_team_messaging.py:748` 一条期望按 C-1 收紧 + `tests/test_subagent.py` 的两条取消路径期望随共表改口径（**白名单外**，见 D-4）。

零改动：`events/**`、`protocol`（仍 `1`）、`ToolOutcome` 词表、`user/message` 的 payload 形状、`session/end` / `turn/end` 的键集、`loop/**`、`config/**`、`cli/host.py`、`derive_member_status` 三态。

## 2. 现状（measured，均在 `00d7ae4` 读代码核过；§1 的探针表由任务卡实跑给出）

| # | 事实 | 赋值点 |
|---|---|---|
| 1 | 回执口径由 `_child_outcome` 从 `RunOutcome.stop_reason` 派生，`_receipt` 装进八键 | `tools/subagent.py:525-587`、`:462-478` |
| 2 | 通知口径由 `_member_receipt` **自己再算一次**，返回二值 `ok` / `failed` | `session/host.py:617-632` |
| 3 | 成员不产生 `SubagentOutcome`：`spawn_member` / `_run_member` 丢弃 `run_session_env` 的返回值，因此成员没有 `tool/result` | `tools/subagent.py:320-342`、`:344-360` |
| 4 | 空日志 / 读失败时 `notify_lead` 提前 return，**不发**通知 | `session/host.py:637-639` |
| 5 | `child_finished` 在 `drop_child` **之前**发通知，所以条目一摘就不会重复发（天然幂等） | `session/host.py:606-609` |
| 6 | 根会话已 `ended` 时投递被拒为 `TEAM_TARGET_UNKNOWN`（`notify_lead` 不看返回值） | `session/host.py:475-478` |
| 7 | 正文上限 `NOTICE_SUMMARY_LIMIT = 600`，只截 summary 段 | `session/host.py:614`、`:641` |
| 8 | `session/end` 的 payload 恰两键 `stop_reason` / `steps`，**没有** `failure_code` | `loop/turn_loop.py:1869` |
| 9 | 既有两处判据断的是 `status=ok` / `status=failed` 的子串 | `tests/test_team_messaging.py:448`、`:748` |
| 10 | `ABORTED ∈ STOP_REASONS`，`_child_outcome` 的 else 分支把它落 `ok` | `loop/turn_loop.py:85-95`、`tools/subagent.py:582-587` |

**结论**：缺的不是「对齐两份现成产物」，而是让通知**复用**回执那张表——成员根本没有回执。

## 3. 语义：形状、默认值、边界、错误

### 3.1 形状

| 面 | 值 |
|---|---|
| 表 | `dict[str, SubagentStatus]`，键恰是 `STOP_REASONS` 的九词（判据钉死，见 §5） |
| 函数 | `subagent_status_of(stop_reason: str \| None, failure_code: str \| None = None) -> SubagentStatus` |
| 通知 status | 与 `_child_outcome` 的 `status` **逐字相等**（同一函数） |
| 正文 | `成员 {name} 收尾：status={status}；stop_reason={reason}；{text}`（前缀不变，只追加一段） |
| 通知条数 | 一个成员收尾恰一条；两次收尾回调不产生第二条 |

### 3.2 映射表（唯一真相）

| `stop_reason` | `status` | 依据 |
|---|---|---|
| `MODEL_COMPLETED` / `TOOL_CALLS` / `MAX_STEPS` / `CONTEXT_WINDOW_EXCEEDED` | `ok` | 沿用 `_child_outcome` 的 else 分支，零行为变化 |
| `PROVIDER_ERROR` / `NETWORK_ERROR` | `io_failed` | 既有语义（模型调用失败） |
| `FENCE_DENIED` | `denied_by_approval`（`failure_code` 以 `APPROVAL_` 开头）/ 否则 `denied_by_fence` | 既有语义，分支条件搬到表里 |
| `TEAM_BUDGET_EXCEEDED` | `io_failed` | C-08 / F2 裁定：复用既有词，不新造 |
| `ABORTED` | `io_failed` | **人裁 L1-1**：落失败侧、正文带原词；不新增 `cancelled`（L3） |
| 表外任意词（含 `""`） | `io_failed` | **人裁 L1-5**：兜底失败、正文保留原词（N2） |

**读法缺口 D-1**：人裁写的是「记 `failed`」，而 `SubagentStatus` 八词里没有 `failed`。要满足「通知与回执逐字相等」且「不新增词」，唯一落点是 `io_failed`（表里已有的通用失败词）。本 change 按 `io_failed` 实施并把这条挂到 §7。

**与控制台实测不符的 D-3**：任务卡判「`_child_outcome` 的 `ABORTED → ok` 分支不可达」（inferred），实测**可达**——`tests/test_subagent.py::test_a_cancelled_child_leaves_the_parent_result_without_a_receipt` 就是子会话被取消、父轮仍活着的那条路径，基线在这条路径上断言父结果 `OK`。人裁要求「不让 `_child_outcome` 把它落 `ok`」，本 change 因此在这条路径上把结果词从 `OK` 改成既有映射里的 `TOOL_IO_FAILED`（模型可见摘要从「结束（ABORTED）」变成「失败（ABORTED）」），并同步那条判据的期望。`meta` 仍为 `None`（取消的子会话不产出回执），C-02 的「取消不带回执」逐字不变。

### 3.3 默认值与等价性

- **零配置项**：没有开关、没有默认值可调；表是编译期常量。
- **对既有回执逐点等价**：除 `ABORTED` 一项外，`_child_outcome` 对每个词的 `status` 与基线完全相同（`test_subagent` / `test_team_budget` 全量复跑钉住）。
- **通知口径的可见变化**：五种失败原因从「四个 `failed` 不可分辨」变成四个可分辨的词；`ABORTED` 仍属失败侧但与其它失败靠 `stop_reason=ABORTED` 区分。

### 3.4 边界

| 情形 | 行为 |
|---|---|
| 子日志里同时有 `turn/end` 与 `session/end` | 取**最后一条**（现状不变）：`session/end` 在 `turn/end` 之后，所以取到的是收尾词 |
| 只有 `turn/end`（无 `session/end`） | 用最后一条 `turn/end` 的词（现状不变） |
| 一条 `turn/end` / `session/end` 都没有 | 原词为空串 → `io_failed`；但空日志会先被 `notify_lead` 的早退挡掉，实际不发通知 |
| 词表外自造词 | `io_failed`，正文原样带出该词 |
| `FENCE_DENIED` 且日志里没有 `failure_code` | 落 `denied_by_fence`（`session/end` 只有两键，读不到审批前缀；回执侧有 `RunOutcome.failure_code`，能分出审批拒绝） |
| summary 超过 600 字符 | 只截 summary 段，`status=` / `stop_reason=` 前缀不参与截断 |
| 根会话已 `ended` 或已重启（成员只剩 `ended` 索引条目） | 不发通知：投递被拒 `TEAM_TARGET_UNKNOWN`、`notify_lead` 不抛异常；**不补发**（ADR-0072：通知不是 durable 事实） |

### 3.5 错误语义

零新增词、零新增异常。`notify_lead` 对投递失败**静默**（与基线一致）：通知是尽力而为的唤醒，不是 durable 投递；因此 N5 钉的是「不抛异常 + 根日志 `last_seq` 不变」，不是「一定送达」。

## 4. 接线点（文件:行，基线 `00d7ae4`）

| 文件 | 位置 | 改动 |
|---|---|---|
| `src/mini_harness/components.py` | `SubagentStatus`（`:227-236`）之后 | 新增 `_STOP_REASON_STATUS` 与 `subagent_status_of`；**不动**八词字面量 |
| `src/mini_harness/tools/subagent.py` | `:525-587` `_child_outcome` | 五条分支改取 `subagent_status_of(...)`；`status: SubagentStatus = (...)` 那个局部三元删掉 |
| `src/mini_harness/tools/subagent.py` | `:19-29` 的 `components` import | 加 `subagent_status_of` |
| `src/mini_harness/session/host.py` | `:617-632` `_member_receipt` | 返回 `(SubagentStatus, 原词, summary)` |
| `src/mini_harness/session/host.py` | `:635-650` `notify_lead` | 解包三段；正文模板追加 `stop_reason=` 段 |
| `src/mini_harness/session/host.py` | `:19` 的 `components` import | 加 `SubagentStatus` / `subagent_status_of` |
| `tests/test_team_member_receipt.py` | 新 | N1–N7、N9 |
| `tests/test_team_messaging.py` | `:748` | 期望按 C-1 收紧（`status=io_failed` + `stop_reason=ABORTED`） |
| `tests/test_subagent.py` | `:615-668` | **白名单外**（D-4）：取消路径的两条期望随共表改口径（`TOOL_IO_FAILED` / 「失败（ABORTED）」） |
| `tests/test_cli_subagent.py` | `:1024-1029` | **白名单外**（D-4，同一处口径）：CLI 黑盒里同一条取消路径的两条期望 |
| `openspec/changes/agent-team-member-receipt/specs/subagent-delegation/spec.md` | 新 | **只新增**一节 Requirement |
| `docs/verification/agent-team-member-receipt-{uat,mutation}.md` | 新 | UAT 骨架（propose 立）、变异记录 |

**不碰**：`_receipt` / `_to_tool_result` / `_RESULT_WORDS` / `spawn` / `spawn_member` / `_run_member`；`derive_member_status` / `roster_of`；`stop_members` / `cancel_members`。

## 5. seam 与测试策略

不新增缝：

- **seam ④（日志追加与折叠）**：N6 判「通知不写子日志」用**字节相等**（`path.read_bytes()`）而不是数 `seq`——比 BL-01 的口径更硬。
- **seam ⑦（委派与目标）**：N1 / N2 / N3 / N4 用真实 `run_session_env` 成员 + `child_finished` 收尾回调，不 mock 通知路径；N3 的第二次回调是手工重放，用来钉幂等。
- **单元级**：N1 的表驱动等价直接 import 共用函数，对同一组 `stop_reason` 断言「通知值 == 回执值 == 表值」，**不许各写一份期望**（三处共用一个 `CASES` 常量）。
- **形状守卫**：N9 用 `get_args(SubagentStatus)` 与 `_receipt` 的键集合钉「不新增词、不加第九键」。

**坏法清单（每条都要有判据变红）**：

| # | 坏法 | 杀它的判据 |
|---|---|---|
| M1 | `ABORTED` 表项改回 `ok` | N1 |
| M2 | 表外词的 default 落 `ok` | N2 |
| M3 | `_member_receipt` 只看最后一条 `turn/end`（丢 `session/end`） | N1 的 `session/end` 场景 |
| M4 | 正文模板删掉 `status=` 前缀 | 既有 `test_team_messaging.py:448` |
| M5 | `_member_receipt` 往 `session/end` 补 `failure_code` 键 | N6 / N9 |
| M6 | `notify_lead` 在空日志时不早退（发一条空通知） | N9（既有早退判据） |

## 6. 与已合入 BL 的语义关系

- **BL-05（取消级联）**：`ABORTED` 的落点由 L1-1 定，本 change 只让它落失败侧并带原词；不新增 `cancelled`。
- **BL-03（空闲回收）**：超时收尾沿用末轮 `MODEL_COMPLETED` → 通知读成 `ok`，这是**已知代价**（不为回收造词，L3）。N4 只钉「条数 == 成员数、不重复、不丢」。
- **BL-04（跨重启）**：重启后成员只剩索引里的 `ended` 条目，没有活条目 → 不触发收尾回调 → **不补发**通知（ADR-0072）。写进 delta，避免将来有人「重放日志补通知」。
- **BL-01（写租约）**：无交集；可复用的是记账口味——通知不写子日志（N6）。

## 7. 契约缺口（上报，不自行定案）

- **D-1（`failed` 不是八词之一）**：人裁 L1-1 / L1-5 用的词面是 `failed`，`SubagentStatus` 只有八词、且本卡禁止扩词。按 `io_failed` 实施；若人要词面 `failed`，那是新增第九词（连带 `_RESULT_WORDS` 必须补映射、通知与回执才有同一张表），请裁。**翻案成本**：改表里一行 + 两处判据期望。
- **D-2（BL-03 / C-07 的 delta 未 sync 进主规格）**：属既有账务（A-1），本 change 不替它们 sync，也不改那两节；本 change 的 delta 只**新增**一节。
- **D-3（`ABORTED → ok` 分支可达）**：任务卡的 inferred 结论（不可达）与控制台实测相反——`tests/test_subagent.py::test_a_cancelled_child_leaves_the_parent_result_without_a_receipt` 走的正是这条路径。人裁要求「不让它落 `ok`」，本 change 照做并把那条判据的期望改成 `TOOL_IO_FAILED`（**该文件不在任务卡的改动白名单内**，属本 change 主动扩大的一处，见 D-4）。
- **D-4（白名单外的两处改动，上报）**：为了让人裁的「`_child_outcome` 不落 `ok`」落地，`tests/test_subagent.py`（单测）与 `tests/test_cli_subagent.py`（seam ⑥ 黑盒）里同一条**取消路径**的两条期望必须同步（结果词 `OK` → `TOOL_IO_FAILED`、摘要「结束（ABORTED）」→「失败（ABORTED）」）。不写就留红；写就超出任务卡 §5 的允许清单。本 change 选择**写并上报**，翻案成本是改回表里一行 + 这两处判据各两行。C-02 已归档规格里能读到的只有「取消的父结果不带回执」与「结果词 MUST NOT 因本回执而改变」——`TOOL_IO_FAILED` 是既有映射里的词、回执仍然不产出，两条都没被放宽；被改的只有这两条判据的**具体字面值**。
