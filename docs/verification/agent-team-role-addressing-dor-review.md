# 1a 角色寻址（`agent-team-role-addressing`）· 任务契约卡复核版

> 复核对象：PR #169 `vincento666/mini-harness`，head `c7b6097`（draft，PR 标注 base = `main`）。
> 对照基线：`exp/agent-team-0.1.5@3673af1`（下称 exp tip）。
> 性质：只读复核。本文是**未跟踪的评审产物**，不属于 #169 的改动，不得随 #169 提交。
> 复核日期：2026-12-25。

## 0. 结论：**ISSUES（需裁决）**

- DoR 八项在 #169 里都有内容，change 结构合法（`openspec validate agent-team-role-addressing --strict` → valid，measured）。
- **不能进入实现**：原盘点的五个缺口里，3 个需要人裁决（DSH 复核、ADR 号、`default` 落表），2 个需要团队助理处置（roadmap 避让、PR base）。
- 复核中新发现 **2 个白名单缺口**（均为 measured）：#169 写的角色传递路径在代码上不连通；新增结果词会让两条白名单外的既有测试必红。不补则四道门禁不可能全绿。
- 另有 1 个体积问题：#169 改动 744 行，超过团队规范的单 PR ≤ 400 行上限。

## 1. 复核范围与命令（均可重跑）

```bash
git fetch origin 'refs/pull/169/head:refs/remotes/origin/pr/169' 'refs/pull/193/head:refs/remotes/origin/pr/193' \
  'refs/heads/exp/agent-team-0.1.5:refs/remotes/origin/exp/agent-team-0.1.5'
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
git merge-base origin/pr/169 origin main            # dd45448
git merge-base origin/pr/169 origin/exp/agent-team-0.1.5   # 353ad33
git log --oneline origin/exp/agent-team-0.1.5..origin/pr/169          # 恰 3 个提交
git diff --stat origin/exp/agent-team-0.1.5...origin/pr/169            # 7 文件 +573 −171
git merge-tree --write-tree origin/exp/agent-team-0.1.5 origin/pr/169 # 无冲突
git merge-tree --write-tree origin/pr/169 origin/pr/193               # 冲突：docs/agent-team/01-roadmap.md
for b in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin/); do git ls-tree --name-only $b docs/adr/ | grep -E '007[89]' | sed "s|^|$b: |"; done
# 规格结构：把 #169 的 openspec/ 导出到临时目录后
openspec validate agent-team-role-addressing --strict                # Change 'agent-team-role-addressing' is valid
```

## 2. 任务契约卡

### 2.1 目标 / 非目标

**目标**（沿用 #169 design §1，已核对与 exp tip 代码事实一致）：

1. `team_spawn` 增可选 `role` 标签，只活在进程内活条目上。
2. `send_message` 增独立 `role` 字段，与 `to` 二选一。
3. 一条确定性的选择规则：同团队、活条目、同标签、剔除发送方，按 spawn 序，先取「`idle` 且收件箱空」，再取首个 live，否则 `TEAM_ROLE_UNKNOWN`。
4. `list_agents` 成员行加 `role_label`。

**非目标**：`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / 模型映射；durable 角色；`protocol` 变更；新事件类型；`GET /sessions` 十键变化；name 语义变化；壳面板；SSE 预算；团队预算；`docs/agent-team/01-roadmap.md` 的路线合入。

### 2.2 可执行验收标准

A1–A12 沿用 #169 `verification-contract.md` §2（测试名已与 `tasks.md` 逐条对上，measured）。A13 / A14 为本次复核补入。测试名照 #169 `tasks.md` 落地，改名须同步本表。

| # | 判据（可观察值） | 命令 |
| --- | --- | --- |
| A1 | 两个同标签成员都 `idle` 且收件箱空 → 落先 spawn 者，收件箱深度 `1 / 0`；唯一 `idle` 恰是发送方 → 不自投 | `pytest tests/test_team_role_addressing.py -k "two_idle_members_take_the_first or sender_is_never_picked"` |
| A2 | 同批两次按角色发 → 两个不同实例，各深度 1；发送方是唯一 `idle` 时两条都不回发送方 | 同上 `-k concurrent_double_send` |
| A3 | 全 `running` → 落同序首个 live，`OK` | 同上 `-k all_busy` |
| A4 | 无活实例 → 恰为 `TEAM_ROLE_UNKNOWN`，双方日志 `last_seq` 与 `sha256` 不变 | 同上 `-k without_a_live_instance` |
| A5 | `to`+`role` 同给 / 都不给 → `TOOL_ARGS_INVALID`；`to="role:worker"` → `TEAM_TARGET_UNKNOWN` | 同上 `-k mutually_exclusive` |
| A6 | 三工具键集不含 `role`，传 `role` → `TOOL_ARGS_INVALID` | 同上 `-k take_no_role` |
| A7 | 投递前后双方日志字节不变；接收方落账后 `seq` 连续 | 同上 `-k "writes_nothing or only_writer"` |
| A8 | 不传 `role` → 标签为生效的 preset id；无 preset → `default` | 同上 `-k default_role_is_the_preset` |
| A9 | 候选顺序 = `HostState.children` 插入序 | 同上 `-k two_idle_members_take_the_first` |
| A10 | `protocol == 1`、事件词表不变、`GET /sessions` 十键不变、`session/start` 无角色键 | `pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py tests/test_team_role_addressing.py -k "never_reaches"` 加两文件全量 |
| A11 | 标签不合模式 → `TOOL_ARGS_INVALID`，不建子会话、不写日志 | 同 A5 / A6 |
| A12 | preset id 为 `default` → 装配失败 `CONFIG_INVALID_VALUE`（落哪张表见 §3 D3） | 待 D3 裁决后定命令 |
| **A13** | `ToolOutcome` 词表恰 **40** 词，含 `TEAM_ROLE_UNKNOWN` | `pytest tests/test_tool_registry.py -k thirty_nine`（改名随实现，值钉 40） |
| **A14** | `TEAM_ROLE_UNKNOWN` 可达：每个结果词都被某条测试实际产出 | `pytest tests/test_vocabulary_reachability.py -k every_tool_outcome_is_reachable` |

**门禁**（apply 收尾，退出码全 0）：`uv run ruff format --diff src tests` · `uv run ruff check src tests` · `uv run mypy --strict src` · `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94` · `openspec validate agent-team-role-addressing --strict`。

**完成判据三半**：mock 四道门禁 + 真实端点（#169 tasks 4.1）+ 独立代理 UAT（#169 tasks 4.2，场次 U1–U6 在 `verification-contract.md` §3，apply 时迁到 `docs/verification/agent-team-role-addressing-uat.md`）。另有变异一轮（design §5 十个种子）与 Learning Gate。

### 2.3 改动白名单

#169 原定（measured，`verification-contract.md` §1）：

`src/mini_harness/tools/team_messaging.py` · `session/host.py` · `components.py` · `config/assembly.py` · `tools/registry.py` · `tests/test_team_role_addressing.py`（新增）· `tests/test_subagent_presets.py`（只加一条）。

**必须补入**（见 D3 / D6 / D7，裁决后生效）：

| 文件 | 为什么 |
| --- | --- |
| `src/mini_harness/loop/settings.py`、`src/mini_harness/tools/subagent.py` | 角色从策略传到宿主的现有通路只有子会话 settings（D6） |
| `tests/test_tool_registry.py` | 钉死词表 39 词（D7） |
| `tests/test_vocabulary_reachability.py` | 要求每个结果词可达（D7） |
| `tests/test_team_presets.py`（或 `test_team_preset_catalog.py`） | 若 D3 裁定两表同尺，成员表也要一条判据 |

**明确不写**：`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py`、`session/delegation.py`（除非 D6 选备选 b）、任何 `openspec/specs/**` 主规格（归档时才 sync）。白名单外要动即停并上报。

### 2.4 依赖与阻塞

| 项 | 状态 | 性质 |
| --- | --- | --- |
| C-06 roster / C-10 `team_spawn` / C-07 消息 | 已在 exp tip | 无阻塞 |
| ADR-0071、ADR-0072 | accepted，本 change 不改写 | 无阻塞 |
| **DSH 一手复核**（tasks 0.2） | **未做** | **硬阻塞 apply**（D1） |
| **ADR 号** | #169 写的 `0077` 在 exp tip 已占用 | 阻塞 ADR 落笔（D2） |
| **`default` 保留值落表** | 规格与代码事实不符 | 阻塞 task 2.4（D3） |
| **角色传递路径** | 规格所述通路不连通 | 阻塞 task 1.1（D6） |
| **词表冻结测试** | 白名单外两条测试会红 | 阻塞门禁（D7） |
| PR base 与 roadmap 冲突 | 不阻塞实现，阻塞审阅与合入（D4 / D5） |

### 2.5 唯一写者

一个 apply 会话独占 §2.3 全部路径。`session/host.py`、`tools/team_messaging.py` 与 `[team.presets]` 相关文件是写热点，期间不得并行派发其它触碰这些文件的 change。

### 2.6 回滚

`git revert` 整支 apply 分支。无 durable 格式变更、无迁移。已发出的角色消息在日志里本来就是普通 `user/message(agent)`，回滚后无需重新解释。回滚后重跑 A5 / A6 / A10：`role` 字段消失，`TEAM_ROLE_UNKNOWN` 不在词表，词表回到 39。

### 2.7 可逆性

代码与语义均可逆。两条不可自动恢复的点：① 升级期间若有配置使用 `default` 作 preset id，装配会失败，需改名（回滚即恢复）；② 回滚后同批工位的分工信息消失，回到按名字寻址。

### 2.8 证据标注

| 说法 | 标注 |
| --- | --- |
| #169 相对 exp 恰 3 提交（`a0695cb` / `ae44e76` / `c7b6097`）、7 文件、+573 −171 | measured |
| #169 相对 `main` 是 330 提交 / 846 文件；与 exp tip 的共同祖先是 `353ad33` | measured |
| #169 与 exp tip `3673af1` 无文本冲突（`merge-tree` 干净） | measured |
| change 结构 `--strict` valid | measured |
| exp tip ADR 最大号 `0077`；`0075` 空缺；`0078` 在 5 条未合并分支上被占用（N2 四支、D1 一支）；`0079` 空闲 | measured（仅限当前远端 tip，未覆盖未推送的本地分支） |
| `_preset_entries` 是两张 preset 表的共用校验器；`team_spawn` 读 `[team.presets]`，无该表时回落 `[subagent].preset` | measured |
| 成员身份经子会话 settings 到达宿主；`on_child_started` 是四参回调 | measured |
| `ToolOutcome` 现为 39 词且被两条测试钉住 | measured |
| `re/verified/dsh` 不在任何远端 tip 上 | measured（未查其它沙箱的本地目录） |
| A1–A9 的标注 | 沿用 #169 proposal「证据标注」表，未重新逐条复核 |
| 「基线 30 红 / 21 绿」的 `openspec validate --all --strict` 结果 | **未复测**；#169 的数取自 `353ad33`，exp tip 已前进 50 提交，apply 前须重测 |

## 3. 缺口处置与裁决点

每条写：事实 → 缺什么 → 谁定 → 建议选项 → 契约落法。

### D1（缺口 1）DSH 一手复核未做

- **事实**：#169 tasks 0.2 写明「未做完不许 apply」。`re/verified/dsh` 不在仓库任何远端 tip 上；exp tip 的 `.dsh/` 只有 6 个 openspec 技能文件，没有上游源码。既有复核都钉上游 `deepseek-ai/deepseek-harness@fcc0ad46`。
- **缺什么**：一份对「DSH 的 `AgentTeam` 任务分配按成员 id 还是按角色」的一手结论，带 URL 与 commit。
- **谁定**：做复核的人选由团队助理派（调研分析师或有上游网络访问的执行者）；是否豁免只能由人决定（L3）。
- **建议选项**：
  - a（建议）apply 前完成，产出 `docs/verification/agent-team-role-addressing-dsh-review.md`，结论只用 `aligned / simplified / deferred`。
  - b 人明示豁免。此时需 ADR 记「未复核即设计」的代价。
- **契约落法**：硬前置。未闭合则 apply 为 BLOCKED，不因其它裁决通过而放宽。

### D2（缺口 2）ADR 编号

- **事实**：#169 三处写「当前最大 `0076`，故 `0077`」（`proposal.md:43`、`design.md:132`、`tasks.md:8`）。exp tip 上 `0077-plan-mode-only-blocks-orchestration.md` 已存在。`0078` 被两份不同内容占用：N2 的 `0078-windows-coverage-gap-…`（`change/n2-windows-coverage`、`change/windows-coverage-n2`、`-v2`、`change/n2-plus-shell-encoding`、`verify/win-shell-vitest-encoding-on-203`）与 D1 的 `0078-preset-double-read-migration-window.md`（`change/d1-preset-double-read`）。两者都未合入 exp。
- **缺什么**：① N2 与 D1 谁保留 `0078`；② 1a 用哪个号。
- **谁定**：① 团队助理（L2，跨分支号段）；② 随 ① 的结果，由人确认。
- **建议选项**：#169 不写死号，改成规则「apply 时扫 exp tip 现有最大号 +1，并避开未合并分支已占用的号」。按当前远端状态，1a 的候选是 `0079`。
- **契约落法**：ADR 只在 D1 结论为 `simplified` 或 `deferred`（属 mini 自有设计）时才立；立之前重扫一次号。

### D3（缺口 3）`default` 保留值检查落在哪张表

- **事实**：#169 的规格、A12、task 2.4、S2b 都只写 `[subagent.presets]`，测试只放 `tests/test_subagent_presets.py`。exp tip 上：`team_spawn`（成员）读的是 `[team.presets]`（`tools/subagent.py:280`），没有这张表时才回落 `[subagent].preset`（`:283-285`）。两张表共用同一个校验器 `_preset_entries`（`config/assembly.py:100-131`），其 docstring 写明「两处不允许出现第二套规则」。`[team.presets]` 还走热重载：候选表校验失败时保留旧表并发 `team.presets.reload` rejected（`config/assembly.py:440-475`）。
- **缺什么**：按 #169 原文实现，`[team.presets.default]` 仍合法，它的成员标签与「无 preset 成员」的 `default` 撞值，F2 想避免的混淆原样存在。
- **谁定**：人。F2 是人裁的分叉，这是对其适用面的澄清。
- **建议选项**：
  - a（建议）检查落在共用校验器 `_preset_entries`，两张表同尺。测试：成员表一条、普通 subagent 表一条、热重载候选被拒一条。A12 的命令相应改为覆盖 `tests/test_team_presets.py` 与 `tests/test_subagent_presets.py`。
  - b 只落 `[team.presets]`。不推荐：普通 subagent 表仍可定义 `default`。
  - c 照 #169 原文只落 `[subagent.presets]`。不推荐，理由同上。
- **契约落法**：裁决后同步修订 #169 的 `design.md` §4 与 §2.3、`tasks.md` 2.4、`verification-contract.md` A12、delta spec 的 Scenario「preset 与保留角色值重名被装配期拒绝」。

### D4（缺口 4）与 #193 的 roadmap 冲突

- **事实**：`merge-tree` 显示 #169 与 #193 在 `docs/agent-team/01-roadmap.md` 第 42–53 行内容冲突。#193 只在 Phase 表末尾加一行（ACP 外部成员支撑轨，+1 行）。#169 把 Phase 0–4 整张表改写为三阶段表（该文件 +103 −171），并在 §8 保留新旧对应。
- **缺什么**：两支的合入顺序，以及 1a 侧改写后的表是否承载 #193 那一行。
- **谁定**：团队助理（L2，跨 PR 顺序）。#193 按要求保持不动。
- **建议选项**：
  - a（建议）把 roadmap 改写从 #169 拆成独立的文档 PR，#169 只留 change 目录 6 个文件。1a 的实现与验收不依赖 roadmap 是否合入。拆分后 #169 为 470 行，roadmap 为 274 行，体积问题也一并缓解（仍未到 400 以下，见 §4）。
  - b 保留在 #169，但改写后的表原样带上 #193 的 ACP 行，并在 §8 登记。语义不丢，但 git 冲突仍在，由后合入者重锚。
  - c 维持现状，谁后合谁解。不推荐：解冲突时容易丢掉 #193 的那一行。
- **契约落法**：无论选哪个，1a 的白名单在 apply 阶段都不含 `docs/agent-team/01-roadmap.md`。

### D5（缺口 5）PR base 是 `main`

- **事实**：#169 是从 exp 的 `353ad33` 切出的，不是从 `main`。PR 页面显示的 330 提交 / 846 文件是 exp 相对 `main` 的全部差异。真实改动是 3 个文档提交、7 个文件。exp tip 比 #169 多 50 个提交，无文本冲突。
- **缺什么**：PR 的 base 需要指向 `exp/agent-team-0.1.5`，否则审阅与 CI 都在算错误的 diff。
- **谁定**：合并目标属 L3，由用户确认；改 base 的操作由 PR 作者或团队助理执行。
- **建议选项**：把 base 改为 `exp/agent-team-0.1.5`。不必为此 rebase（无文本冲突）；apply 时以当时的 exp tip 为基线重测。
- **契约落法**：本契约的审阅、验收一律以 3 提交 7 文件为准。#169 `tasks.md` 0.1 写的基线 `353ad33` 应改为「apply 时的 exp tip」。

### D6（新发现）角色从策略到宿主的传递路径不连通

- **事实**：#169 design §2.2 写「`SubagentRequest.role` → 策略 spawn → `register_child_started(..., role=...)`」。exp tip 上 `register_child_started` 只有一个调用点（`session/host.py:1332`），在 `on_child_started` 回调里，成员身份读的是子会话 settings：`name=settings.team_member_name`、`preset=settings.subagent_preset`。`on_child_started` 是四参回调（`session/delegation.py:128`），`SubagentRequest` 不经过它。`team_member_name` 在 `tools/subagent.py` 的 `_child_settings` 里写入，字段定义在 `loop/settings.py:162`。这些文件都不在 #169 白名单内。
- **缺什么**：角色标签走哪条通路。
- **谁定**：架构层面按建议选项 a 处理即可；因涉及扩大白名单，需在修订 #169 时由人确认。
- **建议选项**：
  - a（建议）仿 `team_member_name`：在 `loop/settings.py` 加 `team_member_role`（进程内、不进 `session/start.payload`），在 `tools/subagent.py` 的 `_child_settings` 里赋值，宿主 `on_child_started` 读取后传给 `register_child_started`。不动回调签名。
  - b 加宽 `on_child_started` 的回调签名。要改 `session/delegation.py` 的协议与两处调用，波及面更大。
- **契约落法**：白名单补入 `loop/settings.py` 与 `tools/subagent.py`。A10 的「`session/start` 无角色键」同时钉住新字段不外溢。

### D7（新发现）新增结果词会让两条白名单外测试必红

- **事实**：`tests/test_tool_registry.py:115-118` 的 `test_the_outcome_vocabulary_has_thirty_nine_values_and_no_not_implemented` 断言 `len(outcomes) == 39`。`tests/test_vocabulary_reachability.py:242` 的 `test_every_tool_outcome_is_reachable` 断言「观察到的结果词 == 全词表」。exp tip 的 `ToolOutcome` 现为 39 词。#169 新增 `TEAM_ROLE_UNKNOWN` 后变 40 词，两条测试都会红，而两个文件都不在白名单内。
- **缺什么**：无信息缺口。这是 #169 白名单的事实性遗漏。
- **谁定**：无需裁决，但需在修订 #169 时确认补入。
- **建议选项**：只有一个合理做法：白名单补入两个测试文件，A13 与 A14 进验收表。词表可达性测试里需要在既有 Team 消息词那段补一次产出 `TEAM_ROLE_UNKNOWN` 的调用。
- **契约落法**：见 §2.2 的 A13 / A14 与 §2.3 的补入表。

## 4. 其它发现（不阻塞，供团队助理汇总）

| # | 发现 | 标注 |
| --- | --- | --- |
| F1 | #169 改动 744 行（+573 −171，7 文件），超过单 PR ≤ 400 行上限。即便按 D4-a 拆分，两部分仍各超 400。 | measured |
| F2 | A11（标签不合模式时不建子会话、不写日志）没有独立测试名，写的是「同 A5 / A6」。 | measured |
| F3 | `openspec validate --all --strict` 的基线「30 红」未在 exp tip 复测。 | inferred |
| F4 | #169 的 design 自述「提纲，不是终稿」。D6 说明它对基线代码的落点描述确有一处不准，人审时其余落点行号建议一并对照 exp tip。 | judged |

## 5. 进入实现前需要闭合的事项（按顺序）

1. **人**：D1（是否要求 apply 前完成 DSH 复核）、D3（`default` 落表）、D6 与 D7 的白名单补入确认、D5（base 改向 exp）。
2. **团队助理**：D2 的 `0078` 号段归属、D4 的 roadmap 处置与合入顺序、F1 的体积处置、派发 D1 的执行人。
3. **#169 修订**（由 PR 作者执行，本文不代改）：按上述结论更新 design / tasks / verification-contract / delta spec，至少包括 ADR 号改为规则、基线改为 apply 时的 exp tip、`default` 落表、角色传递路径、A13 / A14、白名单。
4. 以上闭合后重跑一次本复核，结论转为 PASS 才派实现。
