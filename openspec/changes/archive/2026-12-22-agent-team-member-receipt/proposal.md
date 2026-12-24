# agent-team-member-receipt：proposal

> 需求来源：BL-08「成员收尾回执与 Lead 通知面」，任务卡 `/trae/shared/agv2_48859e9e…/BL-08-task-card-2026-12-22.md`（SHA256 `bc05f9cb…`）。
> 基线：`exp/agent-team-0.1.5@00d7ae4`（= BL-01 + BL-03 + BL-04 + BL-05；远端 head 与它同一个提交）。本分支 `change/agent-team-member-receipt-bl08` 自它切出，行号以它为准。
> 人已裁六条 L1：`ABORTED` 落失败侧 + 正文带 `stop_reason=ABORTED`（不新增 `cancelled` 词）；表放模块级；正文用 `stop_reason=<word>` 键值；批量逐条发、只钉条数；未识别 reason 兜底失败、原词保留；不加结构化载荷。

## 做什么

同一个「成员收尾」事实今天有两套 status 口径：结构化回执（`tool/result.subagent.status`，八词 `SubagentStatus`）与宿主给 Lead 的通知正文（二值 `ok` / `failed`）。本 change 把它们并成一张表：

1. `components.py` 新增纯函数 `subagent_status_of(stop_reason, failure_code=None) -> SubagentStatus` 与它背后的模块级表——**唯一**的 `stop_reason → status` 脑图，`tools/subagent.py` 与 `session/host.py` 都从它 import，不再各算一份。
2. `_child_outcome`（`tools/subagent.py:525-587`）的五条分支改为调用共用函数：`detail` 文案、`failure_code` 归一、`final_text` 取值一律不动。
3. `_member_receipt`（`session/host.py:617-632`）改返回 `SubagentStatus` + 原词 + summary；`notify_lead` 正文追加 `stop_reason=` 段：`成员 {name} 收尾：status={status}；stop_reason={reason}；{text}`。
4. 新增 `tests/test_team_member_receipt.py`：表驱动等价、未识别不冒充、每成员恰一条、批量不丢不重、不写子日志、长度上限、词表与八键不漂移。
5. 规格 delta 在 `subagent-delegation` 里**只新增**一节「成员收尾口径」（BL-03 的回收 delta 与 C-07 的完成通知 delta 尚未 sync 进主规格，本 change 不替它们做 sync）。

## 不做什么

- **不新增 status 词**（不加 `cancelled` / `unrecognized` / `failed` 这类第九词）：`SubagentStatus` 仍是八词，`ToolOutcome` 词表不动（不变量 B）。
- **不加结构化载荷**：不往 `user/message.payload.source` 加 `status` / `stop_reason` 键（durable 形状 + 壳消费 + replay，属 L3）。
- **不新增 durable 事件**、不动 `protocol=1`、不动 `events/vocabulary.py`。
- **不改** `tool/result.subagent` 八键（含不加第九键 `summary`）、不改 `session/end` / `turn/end` 的 payload 键集。
- **不给 idle 回收新增专属 `stop_reason`**：BL-03 的「超时收尾读成 `ok`」是已记账的已知代价，本 change 只钉「条数 == 成员数、不重复、不丢」。
- **不合并/抑制批量通知**、不改 Inbox 投递策略、不改 `derive_member_status` 三态、不碰壳与 `cli/host.py`、不加配置开关。

## DSH 对照

- **DSH 这么做**：子会话的结果是父侧拿到的一份结构化产物，读写两端共用同一套结果语义；宿主不另立一套「通知口径」。
- **mini 版故意简化**：mini 的成员跨轮存活（C-10），收尾信号经 `user/message(agent)` 的自然语言正文到达 Lead（ADR-0072），因此通知正文必须自带 `status`。本 change 只让正文的 `status` 与回执**同表同值**，不给正文加可解析的结构（那是 durable 载荷，L3），也不为「取消 / 回收」造新词。代价：`ABORTED` 与普通失败在词面仍同属 `io_failed`，区分只能靠正文里的 `stop_reason=` 原词。

## 风险与代价

- **读法缺口 D-1（已上报，按约束实施）**：人裁的「`ABORTED` 记 `failed`」里 `failed` 不是 `SubagentStatus` 的成员（八词无 `failed`）。要逐字相等又不得扩词，唯一落点是既有通用失败词 `io_failed`。若人要的是词面 `failed`，则必须新增第九词 → 与本卡的「不新增词」硬约束冲突，请裁。见 design §7。
- **被扶正的分支与一处口径变化**：任务卡把 `_child_outcome` 的 `ABORTED` 分支判为不可达（inferred），实测**可达**（`tests/test_subagent.py` 与 `tests/test_cli_subagent.py` 里都有子会话被取消、父轮仍活着的判据）。人裁要求「不让它落 `ok`」，因此这条路径的父结果词从 `OK` 变成既有映射里的 `TOOL_IO_FAILED`（摘要「结束」→「失败」），回执仍然不产出。这一处要改那两个测试文件里的同一条取消路径期望——它们**不在任务卡的改动白名单内**，属本 change 主动扩大的范围，已上报（design §7 D-3 / D-4）。
- **判据的坏法**：`ABORTED` 改回 `ok`、未识别词落 `ok`、删 `stop_reason=` 段、只读最后一条 `turn/end`、往 `session/end` 补键，五条都必须变红（见 verification-contract §5）。

## 规模

实测（`git diff --numstat 00d7ae4..df7fb0a -- src tests`，取本 change 触碰的 7 个文件）：**代码与判据 +375 / −23 = 398 改动行 / 7 个文件**（`components.py` +31、`session/host.py` +15 −7、`tools/subagent.py` +12 −9、`tests/test_team_member_receipt.py` +304、`tests/test_cli_subagent.py` +3 −2、`tests/test_subagent.py` +7 −4、`tests/test_team_messaging.py` +3 −1）。同一区间另有 `session/delegation.py` 与 `tools/dispatch.py` 各 +1 −1，来自 `25747b2` 的租约 ADR 引用注释，不是本 change 的判据，不计入这 7 个文件。另有 5 份 change 文档与 2 份 verification 文档（不计入代码行数）。在单 PR ≤400 改动行、≤20 文件之内，不拆段。
