# 1a 角色寻址 · 契约收口报告（六条逐条对应）

> 对象：PR #169 `vincento666/mini-harness`，<https://github.com/vincento666/mini-harness/pull/169>
> head `0306a6bd`（在原 `c7b6097` 上快进一个提交，无 force）· base 已从 `main` 改为 `exp/agent-team-0.1.5` · 保持 draft
> 对照基线：`exp/agent-team-0.1.5@3673af1`
> 日期：2026-12-25。本文是评审产物，在本地工作区里，不属于 #169 的改动。

## 0. 结论：**ISSUES（契约已备，待人审与三件协调事项）**

- 六条都已落到 #169：契约拆成两个 change，DSH 一手复核真做并写入，白名单补齐，roadmap 冲突只改文档，拆分清单与各自判据已写，两项未决项写明。
- **今晚没有写任何实现**：#169 相对 exp tip 只改 `openspec/changes/**`、`docs/agent-team/01-roadmap.md` 和一份 `docs/verification/` 复核文件。
- 仍需处理的事（都不在本次边界内）：
  1. 人审两份契约（#169 的 proposal / design / spec / tasks）。
  2. #201 的 ADR `0078` 需要改号（#206 保留 `0078`）。
  3. #169 约 1080 改动行，超过单 PR 400 行上限，是否再拆由团队助理定。

## 1. 六条逐条对应

| # | 要求 | 落在哪里 | 状态 |
| --- | --- | --- | --- |
| 1 | 契约 PR base 改 exp；ADR 重新编排；`default` 落共用校验器 | #169 的 base 已改为 `exp/agent-team-0.1.5`；`agent-team-role-label/proposal.md`「ADR 编号」；`agent-team-role-label/design.md` §3 | 已做 |
| 2 | DSH 一手复核必须真做，结论写进契约 | `docs/verification/agent-team-role-addressing-dsh-review.md`；两份 proposal 的「DSH 对齐」 | 已做 |
| 3 | 白名单补齐 | 两份 proposal 的「改动白名单」；`agent-team-role-delivery/verification-contract.md` D10 / D11 | 已做 |
| 4 | 与 #193 的 roadmap 冲突只改文档口径 | `docs/agent-team/01-roadmap.md` 总览表 | 已做 |
| 5 | 实现拆不少于 2 个 change，每个不超过 400 行 | `agent-team-role-label`、`agent-team-role-delivery` | 已拆，行数是估算 |
| 6 | 两项未决项写明 | 基线已复测；A11 已有独立测试名 | 已闭合 |

### 第 1 条：契约 PR、ADR 编号、`default` 落点

**契约 PR**。#169 只有文档，没有实现，所以直接用作契约 PR，没有另建。处理了三件事：

- base 从 `main` 改为 `exp/agent-team-0.1.5`。改后 PR 显示 13 个文件、+914 −170。
- 在原分支 `change/agent-team-role-addressing` 上快进一个提交 `0306a6bd`。分支名没有改。
- 标题改为「[contract] 角色寻址 1a 契约…」，正文按团队规范重写（目标 / 非目标、change 列表、证据、风险与回滚、不合并原因）。

原 change 目录 `agent-team-role-addressing` 已并入下面两个 change，不再保留。

**ADR 编号**。

- 1a 的契约不写死编号。规则是 apply 时扫 exp tip 上 `docs/adr/` 的最大号加一，并避开未合并分支已占用的号。
- 截至 2026-12-25 的远端状态：exp tip 最大号是 `0077`；`0078` 被 #206（N2）和 #201（D1）同时占用；`0079` 空闲。
- 方案：#206 保留 `0078`；**#201 的 `0078-preset-double-read-migration-window.md` 需要改号**，由 #201 的作者在合入前改成当时的下一个空号。这一项单列给团队助理，我没有动 #206 和 #201。
- 1a 只在 `agent-team-role-label` apply 前立一份 ADR。若 #206 与 #201 都还没合入，按规则取 `0079`。

**`default` 落点**。检查加在 `_preset_entries`（`config/assembly.py:100-131`）。它是 `[subagent.presets]` 与 `[team.presets]` 共用的校验器，也是 `[team.presets]` 热重载候选走的同一个入口。一处检查覆盖三处，规格里写明不得另起第二套。判据三条：`tests/test_team_presets.py`、`tests/test_subagent_presets.py`、`tests/test_team_preset_catalog.py` 各一条（L8–L10）。

### 第 2 条：DSH 一手复核

- 来源：上游 `deepseek-ai/deepseek-harness`，commit `e018ed8b99eca2bef24dcd5299146e4e9ab002c4`。克隆后直接读 `packages/team` 与 `packages/subagent` 的源码。
- 结论：**simplified**。DSH 没有「按角色寻址」：
  - 任务归属和消息目标都是具体的 `SessionId`（`task-board.ts` 的 `resolveAssignee`，`types.ts` 的 `ownerId` / `targetId`）。
  - 名字经 `resolveName` 解析：`lead`、完整名字路径，或 `SessionId`。
  - 团队与子代理包的源码里没有 `role` 这个概念。
- 与 DSH 一致的两点：名字在兄弟间唯一；保留值在定义层拒绝（DSH 拒绝保留名 `lead`，mini 在共用校验器里拒绝 preset id `default`）。
- mini 自有的设计有三点，写进 ADR 的代价：角色标签只在进程内；按角色挑选只看顺序与空闲；发送方不入候选。
- 没有做的：此前的复核钉的是 `fcc0ad46`，本次没有比对它与 `e018ed8` 之间的差异；上游的测试与文档没有读。两点都写在复核文件末尾。

### 第 3 条：白名单补齐

**角色传递路径**（`agent-team-role-label`）。

- 做法：在 `loop/settings.py` 加进程内字段 `team_member_role`，仿 `team_member_name`；在 `tools/subagent.py` 的 `_child_settings` 里赋值；宿主在 `on_child_started` 里读取后传给 `register_child_started(role=…)`。
- `on_child_started` 的四参回调签名不动，`session/delegation.py` 不在白名单内。
- 缺省值在登记活条目时结算（`role` 为空时取生效的 preset id，否则 `default`）。

**词表两条测试**（`agent-team-role-delivery`）。

| 文件 | 预期的红 | 修法 | 判据 |
| --- | --- | --- | --- |
| `tests/test_tool_registry.py:115-118` | 断言 `len(outcomes) == 39`，加词后变 40 | 断言改为 40，必备词集合加 `TEAM_ROLE_UNKNOWN`，测试名随改 | D10 |
| `tests/test_vocabulary_reachability.py:242` | 断言观察到的结果词等于全词表，新词没被产出 | 在 `_run_team_message_words` 里补一次产出 `TEAM_ROLE_UNKNOWN` 的调用；并要求删掉这次调用时该测试必须变红 | D11 |

### 第 4 条：与 #193 的 roadmap 冲突

- 处理：#169 改写后的总览表原样带上 #193 的「支撑轨 · ACP 外部成员」一行，锚点 `05-acp-external-member.md` 与措辞都没有改，表下加了一句说明来源。
- #193 没有动。
- 需要知道的一点：这样处理保住的是内容。#169 改写了整张表，两支在 git 上仍会冲突，由后合入的一方保留这一行。

### 第 5 条：实现拆分

| change | 范围 | 白名单（源码） | 新增测试 | 验收判据 |
| --- | --- | --- | --- | --- |
| `agent-team-role-label` | `team_spawn` 的 `role`、`list_agents` 的 `role_label`、`default` 保留值 | `loop/settings.py`、`tools/subagent.py`、`tools/team_messaging.py`、`components.py`、`session/host.py`、`config/assembly.py`、一份 ADR | `tests/test_team_role_label.py`；三个 preset 测试文件各加一条 | L1–L11 |
| `agent-team-role-delivery` | `send_message` 的 `role`、选择规则、`TEAM_ROLE_UNKNOWN` | `tools/team_messaging.py`、`session/host.py`、`tools/registry.py` | `tests/test_team_role_delivery.py`；改 `test_tool_registry.py`、`test_vocabulary_reachability.py` | D1–D12 |

- 顺序：串行。`agent-team-role-delivery` 以 `agent-team-role-label` 归档合入为硬前置。
- 最早开工时间：两份 `tasks.md` 都写了 2026-12-26 晚；delivery 要等 label 合入之后。
- 每个都走完整验收：四道门禁、真实端点、独立代理 UAT、变异一轮、Learning Gate。变异种子 label 九个、delivery 十个，写在各自的 design §5。
- 行数是估算，不是实测：label 约 60 行源码加 180 行测试，delivery 约 110 行源码加 230 行测试。delivery 离 400 行上限较近，apply 时超了就要再拆，不打包。

### 第 6 条：两项未决项

| 未决项 | 处理 | 结果 |
| --- | --- | --- |
| 「30 红」基线未在 exp tip 复测 | 在 `3673af1` 上把 `openspec/` 导出到临时目录后跑 `openspec validate --all --strict` | 已复测：`Totals: 23 passed, 30 failed (53 items)`。失败集合（3 个 change 加 27 个 spec）逐项记在 `agent-team-role-label/verification-contract.md`，两个 change 的 apply 时各自在当时的基线上重跑一次，收尾时失败集合不得新增 |
| A11 没有独立测试名 | 给了独立测试名 | label：`test_an_invalid_role_is_the_existing_args_word`（L6，`team_spawn` 的非法标签）；delivery：同名测试（D9，`send_message` 的非法标签） |

## 2. 证据

以下命令均可重跑。

```bash
# PR 状态
gh api repos/vincento666/mini-harness/pulls/169 --jq '{base: .base.ref, head: .head.sha, draft, additions, deletions, changed_files}'
# → base exp/agent-team-0.1.5 · head 0306a6bd… · draft true · +914 −170 · 13 files

# 两个 change 的规格结构（在 #169 head 的检出里）
openspec validate agent-team-role-label --strict      # Change 'agent-team-role-label' is valid
openspec validate agent-team-role-delivery --strict   # Change 'agent-team-role-delivery' is valid

# 基线（把 exp tip 的 openspec/ 导出到临时目录后）
openspec validate --all --strict                      # Totals: 23 passed, 30 failed (53 items)

# 提交前检查（pre-commit 在提交 0306a6bd 时实际运行）
# 174 files already formatted / All checks passed! / Success: no issues found in 62 source files

# DSH 源码
git clone --depth 1 --filter=blob:none --sparse https://github.com/deepseek-ai/deepseek-harness.git
# HEAD e018ed8b99eca2bef24dcd5299146e4e9ab002c4
```

CI 结果（head `0306a6bd`）：`key-check`、`auto-pr`、`real-endpoint` 通过；`gates` 在这次推送上被跳过。

## 3. 没有做的事

- 没有改任何实现代码，没有动 #193、#206、#201。
- 没有 force push，没有合并，#169 仍是 draft。
- 没有合并 exp tip 到 #169 的分支（合并需要时再做；两边没有文本冲突）。
