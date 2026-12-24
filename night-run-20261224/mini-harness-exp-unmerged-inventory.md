# mini-harness 未合 change 只读盘点 + P4 / 1a / P3 范围与依赖核对

- 时间：2026-12-24 23:59 – 00:15（Asia/Shanghai）· 仓库 `vincento666/mini-harness`
- 方式：全程只读。唯一本地写入是 `git fetch` 到 `refs/remotes/origin/*`（远端跟踪引用）；没有建分支、切分支、push、开 PR、改 PR、合并；工作区保持干净。
- 标注：`measured` = 本次用 git / GitHub API 实测；`inferred` = 由实测推出，未单独验证。未跑任何测试，也没有跑 `openspec validate`（那需要检出别的提交）。

## 0. 结论先行

1. **exp 实际 tip 是 `3da2602`**（measured，`git ls-remote`）。记录里的 `d07c267` 是它的第一个父提交（#185），两说都对，但 tip 是 `3da2602`。
2. **exp tip 自身不是三端全绿**（measured）：`gates` 的 ubuntu、macOS 成功，Windows 在「覆盖率地板」一步失败（`TOTAL 92.46% < 94`；pytest 1740 passed / 46 skipped）。
3. **今晚的真正阻塞在 exp 与既有 nightly 的分叉**（measured）：`integration/nightly-2026-12-22` 已含热重载栈与 tiering v1，exp 上是 tiering v2 的 P1/P2（#180）。两者做三方合并会在 15 个文件冲突，其中 5 个在 `src/`，并且 ADR 编号 0076、0077 两边各指不同的 ADR。这件事需要裁决，不是靠合并顺序能绕过的。
4. **P4（#187）相对 exp tip 无冲突**（measured：`git merge-tree` 干净；自它的基线以来 exp 上没有提交碰过那 8 个文件）。它在 Windows 上的红是一条与 P4 无关的 Ctrl-C 用例（measured）。
5. **1a（#169）的规格可以干净地落在 exp 上**（measured），但有 4 个缺口，其中 2 个要在 apply 前裁决：DSH 一手复核未做；ADR 编号写的是 0077，而 exp 上 0077 已被占用。详见第 3 节。
6. **任务给 P3 的前提不成立**（measured）：`e670382` 只有 6 个文档文件，不碰 `subagent.py`。「与 P4 同改 `subagent.py`」的是热重载的实现分支，不是这个提交。
7. open PR 共 136 个（measured）：base 是 exp 的只有 4 个（#187、#190、#193、#195）；120 个是 `auto-pr` 对 `main` 自动建的草稿，另有 12 个是堆叠 PR。

## 1. exp 实际 tip、合入记录与 gates

### 1.1 tip

| 分支 | tip | 备注 |
| --- | --- | --- |
| `exp/agent-team-0.1.5` | `3da2602fdc590c47cb65e98384e5244563b1fbaa` | measured（`git ls-remote`） |
| `exp/agent-team` | `93500bf` | 旧 exp，比 0.1.5 少 3 个提交，其中一个是「update workspace」（measured） |
| `main` | `dd45448` | measured，与记录一致；是 exp 的祖先 |
| `trial/agent-rd` | `4ecb2f8` | measured |

### 1.2 最近 10 个合入提交（first-parent）

这 10 个都是双父提交，且 `merge_commit_sha` 等于 exp 的 first-parent 提交（measured：父数与 PR API）。所以合并方式都是 **merge commit**，没有 squash。「合并方式」这一判断是由父数推出的（inferred）。

| # | 提交 | PR | 来源分支 | 标题 |
| --- | --- | --- | --- | --- |
| 1 | `3da2602` | #186 | `fix/windows-ctrl-c-injection-v2` | test(cli): windows Ctrl-C 改用控制台广播投递 |
| 2 | `d07c267` | #185 | `docs/lessons-compact` | docs(lessons): 消化收件箱并归档五条 |
| 3 | `f9e598a` | #184 | `fix/session-start-team-tools` | fix(team): session/start 记录接线后的 Team 工具面 |
| 4 | `aea1260` | #180 | `change/tiering-p2` | feat(team): 成员模型档位 P1 预设表 + P2 热重载目录 |
| 5 | `d8cbbad` | #175 | `change/bl06-plan-advisory-impl` | feat(plan): plan 只硬拦编排类（BL-06 A 案） |
| 6 | `a8f5eff` | #181 | `fix/fences-case-insensitive-fixture` | test(fences): 折叠用例不依赖大小写敏感文件系统 |
| 7 | `30d6171` | #178 | `merge/n1-main-gate-fix` | merge: N1 main 门禁修复合入 exp |
| 8 | `7b6318b` | #174 | `change/path-key-case-ambiguity-uat` | Merge pull request #174 |
| 9 | `94a7a6b` | #173 | `change/bl06-plan-advisory` | Merge pull request #173 |
| 10 | `dbac0e4` | #171 | `change/path-key-case-ambiguity-impl` | Merge pull request #171 |

自 `main` 以来 exp 的 first-parent 上有 158 个提交，其中 46 个是合并提交（measured）。

### 1.3 gates workflow

来源是 exp tip 上的 `.github/workflows/gates.yml`（measured）。

- **触发**：`push` 到 `main` 与 `integration/**`；`pull_request` 的 `opened / synchronize / reopened / ready_for_review`；`workflow_dispatch`。
- **不触发**：推送到 `exp/**` 不会跑 gates，只能靠 PR 事件或集成分支的 push。
- **草稿 PR**：run 仍会被创建，但 job 的 `if` 让它变成 skipped。
- **三端 job 名**：`gates (windows-latest)`、`gates (ubuntu-latest)`、`gates (macos-latest)`。
- **同批触发的其它 workflow**：`change/**` 上的 push 会触发 `auto-pr`（对 `main` 建 draft）、`real-endpoint`，以及按路径触发的 `desktop-package`。`integration/**` 上的 push 会触发 `gates` 和 `desktop-package`。

### 1.4 各头的 gates 实测

| 头 | ubuntu | macOS | Windows | 备注 |
| --- | --- | --- | --- | --- |
| exp tip `3da2602` | 成功 | 成功 | 失败：覆盖率地板 92.46% | measured |
| #187 头 `43b9996` | 成功 | 已取消 | 失败：pytest 1 条红 | 红的是 `tests/test_cli_chat.py::test_ctrl_c_at_the_prompt_ends_the_session_without_traceback`（1744 passed）。measured |
| #190 头 `aa4db3e` | 早先一次成功 | 早先一次成功 | 早先一次失败 | 00:10 时有一轮新的在跑，尚无结论。measured |

## 2. P4：#187

### 2.1 事实

- PR：base `exp/agent-team-0.1.5`，头 `43b9996`，非草稿，`mergeable_state = clean`（measured）。
- **提交清单只有 1 个**：`43b99963`（2026-12-24）`fix(team): 派生期按绑定模型克隆 provider，模型在请求体上生效（tasks 2.1/2.2/2.5）`。
- 基线是 `d07c267`，比 exp tip 只少 #186。
- 改动 8 个文件，+378 / −15（measured）：

| 文件 | 改动 |
| --- | --- |
| `src/mini_harness/provider/openai_compat.py` | 新增 `with_model` |
| `src/mini_harness/provider/__init__.py` | 新增 `rebind_model` |
| `src/mini_harness/tools/subagent.py` | 两处：import 与装配子 `SessionEnv` 时的 `provider=` |
| `tests/test_team_model_tiering.py` | 新文件，317 行 |
| `openspec/changes/team-model-tiering/{design,tasks}.md` | 勾选 2.1 / 2.2 / 2.5 |
| 同上 `specs/config-layering/spec.md`、`specs/subagent-delegation/spec.md` | delta 规格 |

### 2.2 与最新 exp 的冲突预判

- `git merge-tree`（exp tip + #187 头）干净，退出码 0（measured）。
- 自 `d07c267` 以来，exp 上没有任何提交碰过这 8 个文件（measured）。
- 结论：与 exp tip 无冲突（measured）。与 #190、#193、#195 的文件互不相交，三方合并也干净（measured）。

### 2.3 #187 没有覆盖的部分

`team-model-tiering` 的 tasks 里，#187 只勾了 2.1、2.2、2.5。以下仍未勾（measured，读 #187 头上的 `tasks.md`）：

- 1.2、1.3、1.6（形状失败、mock 拒绝、CLI 黑盒判据）
- 2.3、2.4
- 3.1、3.2、3.3
- 4.1–4.5（真实端点、UAT、变异、Learning Gate、归档 sync）

也就是说，P4 在 tasks 里的三项「线路生效、模型绑定判据、收尾四项」只完成了第一项。这个 change 现在还不能归档。

### 2.4 从最新 exp 新开分支的方案（未执行）

1. 从 `3da2602` 新开分支。
2. `git cherry-pick 43b99963`。只带这 1 个提交；三方合并已实测干净，预计能直接落下（inferred）。
3. 推送后开 draft PR，base 设为 `exp/agent-team-0.1.5`。

是否真的需要另起：单从冲突看不需要，#187 本身就能干净地合入 exp tip（measured）。另起的理由只有两条：

- #187 现有的 gates 证据是在 #186 之前的基线上产生的，Windows 那条红是 #186 之前就有的 Ctrl-C 用例。重挂到 `3da2602` 之后的新一轮 gates 才是对当前 tip 的证据（inferred）。
- 重跑 #187 自己的 gates 也能得到同样的证据。两种做法等价，由人选择。

分支命名要注意：名字若落在 `change/**` 下，推送后会再次触发 `auto-pr` 对 `main` 建 draft（#188 就是这样来的）（measured：`auto-pr.yml` 的触发面）。

### 2.5 新 PR 正文要点

- **目标**：成员绑定的模型在 HTTP 请求体上生效。**非目标**：不动 `protocol=1`、事件词表、`ToolOutcome`、`receipt:1` 八键与 `session/start.payload.model` 的形状（引自 #187 正文）。
- **沿用哪些提交**：只有 `43b99963`，cherry-pick 后树内容与 #187 头相同。
- **为什么另起**：写明 2.4 的理由。
- **#187 如何处置**：不删除、不改写、不关闭。新 PR 正文注明「承接 #187 的同一提交」，关不关、怎么关由人决定。#188 是 `auto-pr` 为同一分支对 `main` 建的副本，同样不动。
- **可执行证据**：新头的三端 gates 结果；正文里那张修前修后的请求体对照表要标明是在 `d07c267` 基线上测的。
- **风险与回滚**：单个提交 `revert`，无数据格式与迁移（引自 #187 正文）。
- **不合并原因**：team-model-tiering 的收尾四项未做；独立验收未做。

## 3. 1a：#169（角色寻址契约）

### 3.1 事实

- PR：**base 是 `main`，不是 exp**。草稿，正文是 `auto-pr` 的模板（measured）。
- 因为 base 是 `main`，PR 显示 330 个提交、846 个文件，不能作为审阅单元（measured）。
- 真正的内容是 3 个提交（measured）：
  - `a0695cb8` docs(openspec): 立「角色寻址 1a」change 契约，路线改写为三阶段
  - `ae44e760` docs(openspec): 判据表的 -k 选择子对齐 tasks 里的测试名（A1–A9）
  - `c7b6097` docs(openspec): 角色寻址四项命名裁决进 design / spec / tasks（tasks 0.3）
- 基线 `353ad33`，比 exp tip 落后 10 个合入。
- 改动 7 个文件，+573 / −171，全部是文档，`src/` 与 `tests/` 零改动（measured）：

| 文件 | 改动 |
| --- | --- |
| `docs/agent-team/01-roadmap.md` | 路线改写为三阶段 |
| `openspec/changes/agent-team-role-addressing/proposal.md` | 新增 |
| `…/design.md` | 新增 |
| `…/tasks.md` | 新增 |
| `…/verification-contract.md` | 新增 |
| `…/specs/assistant-tools/spec.md` | delta |
| `…/specs/subagent-delegation/spec.md` | delta |

- 与 exp tip 的三方合并干净，且自 `353ad33` 以来 exp 上没有提交碰过这 7 个文件（measured）。
- **与 #193（ACP 路线文档）在 `docs/agent-team/01-roadmap.md` 上有内容冲突**（measured：`git merge-tree`）。

### 3.2 契约摘要

三件机制，全部在进程内，不改协议：

1. `team_spawn` 增加可选的 `role`。缺省取 preset id，没有 preset 时取 `default`。`default` 是保留值，preset 不得重名。`list_agents` 的成员行增加一个键 `role_label`。
2. `send_message` 增加独立的 `role` 字段，与 `to` 二选一。
3. 选择规则由宿主实现：候选是同一团队内、同一角色、且不含发送方的活成员，顺序按 spawn 先后。优先选第一个「空闲且收件箱为空」的；没有就选第一个活着的；一个都没有则返回新词 `TEAM_ROLE_UNKNOWN`，不写日志。

明确不做：`interrupt_agent`、`team_stop`、`wait_agent` 不支持角色；不做角色到模型或 preset 的映射；不加持久化事实；不改 `GET /sessions` 的十键。

四项分叉 F1–F4 已由人裁定（2026-12-23），记录在 design §6。

### 3.3 现有验收判据

- **A1–A12**：写在 `verification-contract.md` §2，每条带命令，都落在 `tests/test_team_role_addressing.py` 的 `-k` 选择子上。
- **U1–U6**：6 个场次，目前只在 `verification-contract.md` §3 里有骨架，证据与判决两栏都是「待填」。
- **门禁**：四道门禁加 `openspec validate`，要求与基线的失败集合逐项相同（文档里记的基线是 30 红）。
- 现状：测试文件尚不存在，因为还没 apply。上述判据是契约，不是已取得的证据。

### 3.4 DoR 逐项核对

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 目标 / 非目标 | 有 | proposal 的「What Changes」与「明确不做」，以及 contract §1 |
| 可执行验收标准 | 有 | A1–A12 与 U1–U6；命令和测试名已对齐（提交 `ae44e760`） |
| 改动白名单 | 有，但目标文件已漂移 | 本分支只写 change 目录与路线文档。apply 面列了 6 个文件。见缺口 G3 |
| 依赖与阻塞 | 有，且含硬阻塞 | C-06 / C-10 / C-07 已在基线；DSH 一手复核未做。见缺口 G1 |
| 唯一写者 | 有 | 一个 apply 会话独占那 6 个文件与 2 个测试文件；`turn_loop.py`、`dispatch.py`、`cli/host.py` 不在白名单 |
| 回滚方式 | 有 | `git revert` 整支 change；角色不落盘，历史日志不需要重新解释 |
| 可逆性 | 有 | 完全可逆。代价是回滚后分工信息消失 |
| 证据标注 | 有 | proposal 与 contract 里逐条标了 measured / inferred / judged |

### 3.5 缺口（列出后停，不替人裁决）

- **G1 DSH 一手复核未做**。tasks 0.2 写明「未做完不许 apply」。这挡的是 apply，不挡把规格合入 exp（inferred，因为合入规格只是文档）。
- **G2 ADR 编号写错**。proposal 与 tasks 都写「下一号 0077」，但 exp tip 上已有 `0077-plan-mode-only-blocks-orchestration.md`（measured）。当前空着的最小号是 0078（measured）。
- **G3 apply 面的两个文件在基线之后被改过**（measured：`353ad33` 到 exp tip）。`config/assembly.py` 增加了 361 行（#180 的 P1/P2），`session/host.py` 改了 35 行（#184）。由此带来一个语义问题：F2 的「`default` 保留值、preset 重名按装配期拒绝」是针对 `[subagent.presets]` 写的（tasks 2.4、判据 A12）。但 exp tip 上 `team_spawn` 的 preset 是从成员 preset 表解析的（measured：`tools/subagent.py` 里的 `team_presets`）。保留值检查应该落在哪张表上，需要重新定（inferred）。
- **G4 PR 形态不可用**。base 是 `main`，正文是模板。需要按 P4 的做法，从 exp tip 新开分支带上这 3 个提交，另开 base 为 exp 的 PR。
- **G5 与 #193 抢同一个文件**。`docs/agent-team/01-roadmap.md` 两边都改了，内容冲突（measured）。谁先合、谁解冲突，需要定。

另有一项我没有验证：文档里记的 `openspec validate` 基线（30 红）。按只读约束，我没有检出该分支去跑。

## 4. P3：`e670382`（team-preset-hot-reload 线）

### 4.1 `e670382` 本身

- 分支 `change/team-preset-hot-reload`，PR #147（base `main`，草稿，自动建）。
- 3 个提交，全部是文档，6 个文件，+833 行（measured）：
  - `2d7ee48` propose 预设配置热重载（整表校验、派生快照）
  - `186d2ec` 修正 catalog 为会话级
  - `e670382` 收紧重载边界措辞（不替换组件实例）
- 文件：`openspec/changes/team-preset-hot-reload/{proposal,design,tasks}.md`、它的两份 delta 规格、`docs/verification/team-preset-hot-reload-uat.md`。
- **不碰 `subagent.py`**，也不碰任何 `src/` 与 `tests/`（measured）。
- 基线 `3c2d436`（12-21）。与 exp tip 的三方合并干净（measured）。
- 在 tiering 的 tasks 里，P3 指的是「`rejected` 事件的形状与热重载语义，交 `change/team-preset-hot-reload` 交付」（measured，读 exp tip 上的 `tasks.md`）。

### 4.2 依赖

- **热重载实现分支才改 `subagent.py`**（measured）。这条线一共 11 个分支：#147、#149、#151 到 #159。其中 `team-preset-hot-reload-impl` 改 `subagent.py` 116 行，`-wiring` 改 10 处。
- **这 11 个分支已经合进了 `nightly-2026-12-22`**（measured：nightly 的 first-parent 上有 8 条对应的合并提交）。
- **exp 上走的是另一条路**：#180 落了「P2 热重载目录」（`TeamPresetCatalog`），但没有 `team-preset-hot-reload` 这个 change 目录，也没有 `tests/test_team_preset_hot_reload.py`（measured）。
- **实现分支与 exp 直接合并会在 6 个文件冲突**（measured：exp tip 加 `team-preset-hot-reload-impl`）：

| 文件 | 冲突类型 |
| --- | --- |
| `src/mini_harness/config/assembly.py` | 内容冲突 |
| `src/mini_harness/config/__init__.py` | 内容冲突 |
| `src/mini_harness/session/assembly.py` | 内容冲突 |
| `src/mini_harness/tools/subagent.py` | 内容冲突 |
| `tests/test_team_presets.py` | 两边都新增 |
| `openspec/specs/config-layering/spec.md` | 内容冲突 |

### 4.3 与 P4 在 `subagent.py` 上的交点

- P4 只改两处：第 47 行的 import，以及原第 362 行的 `provider=parent.provider,`，改成按绑定模型调用 `rebind_model`（measured）。
- `-wiring` 改动的位置在原第 15、75–128、143–146、153–155、165–166、178–180、265–288、307–323 行（measured）。
- 两边的改动行不重叠，文本上预计能自动合并（inferred）。但两边改的是同一条派生路径，后合入的一方必须保住 `rebind_model` 这一处（inferred）。
- `nightly-2026-12-22` 上没有 `rebind_model`，即 nightly 那边没有 P4（measured）。

### 4.4 从最新 exp 重挂的方案（未执行）

- **规格部分**：从 `3da2602` 新开分支，cherry-pick 那 3 个文档提交，开 base 为 exp 的 draft PR。三方合并已实测干净。
- **实现部分**：不能 cherry-pick，因为有 4.2 列出的 6 个文件冲突。需要先裁决「热重载以哪边为准」，再在 exp 上重建。
- 提交信息里写的基线（`3c2d436`）与 O1 冲突（`[team.presets.*]` 对 `[subagent].presets`）都已过时：#180 落的就是 `[team.presets.*]`。合入前要把文档里的这些表述对齐（inferred）。

## 5. 其余未合入 exp 的 open PR 与分支

判定方法：对每个 PR 头，看它是否已是 exp 的祖先；再用 `git cherry` 按补丁内容比对；最后看它改动的文件在 exp 上是否字节相同（measured）。在这三种判定下，136 个里有 3 个的头已是 exp 的祖先，1 个的补丁内容已在 exp 上，其余 132 个都含有 exp 上没有的内容。但补丁比对认不出「在 exp 上重建后再合入」的情况，所以下面的分组还参照了 exp 的合并提交标题。

### 5.1 与 exp 相关、未合入（按依赖排序）

| 顺序 | PR | 分支 | 内容 | 与 exp tip 的关系 | 是否 exp→nightly 的必要前置 |
| --- | --- | --- | --- | --- | --- |
| 1 | #187 | `change/tiering-p4-wire-model` | P4 代码，1 个提交，8 个文件 | 无冲突 | 看是否要求 tiering 在 nightly 里完整；不是合并本身的前置 |
| 2 | #190 | `change/ctrl-c-after-session-end` | 取消在收尾后一律 no-op，4 个提交，改 `cli/main.py` 与 `tests/test_cli_chat.py` | 无冲突 | 是修 Windows 红的候选。正文还是「占位：验证跑完再补正文」，gates 在跑 |
| 3 | #195 | `docs/sandbox-three-platforms` | 新增 1 个文档文件 | 无冲突 | 否，纯文档 |
| 4 | #193 | `change/acp-external-member-roadmap` | ACP 路线文档，5 个文件 | 无冲突，但与 #169 冲突 | 否，纯文档 |
| 5 | #169 | `change/agent-team-role-addressing` | 1a 规格，3 个文档提交 | 无冲突 | 否。它是路线阶段一的第一件，还没 apply |
| 6 | #147 | `change/team-preset-hot-reload` | P3 规格，3 个文档提交 | 无冲突 | 否。它卡在第 6 节 D1 的裁决上 |

结论：**没有任何一个未合 PR 是「把 exp 推到待合 nightly」在技术上必须先合入的前置**（inferred，依据是上表）。真正的前置是第 6 节 D1 与 D2 两项裁决。

### 5.2 不应合并的辅助 PR

- **#192、#196**（`change/ctrl-c-after-session-end-mutation` 与 `-v2`）：里面是变异提交，故意把实现改坏来验证判据能抓住。它们只应作为变异记录的来源，不应合入（inferred）。
- **#188、#191、#194**：`auto-pr` 为上面几个分支对 `main` 自动建的副本。

### 5.3 内容已在 exp 上，PR 因为 base 是 `main` 而一直开着

- **头已是 exp 的祖先**（measured）：#23、#28、#29。
- **exp 上已合入重建后的版本**（inferred，依据是 exp 的合并提交标题）：
  - #108：C-02 的 propose，实现提交已在 exp 的历史里
  - #128、#131、#138、#139：Phase 2 / C-09 / 1.1 归档 / Phase 3 立项，exp 合的是 `-exp` 与 `-rebased` 变体
  - #136：C-07，exp 合的是「修复版」
  - #22、#24：1.1 实现与路线文档，exp 已合入对应内容
- **待确认**：#148（2 个「update workspace」提交）、#146（`openspec-lint-green`，合进了 nightly，exp 上合的是 `openspec-error-zero`）。

### 5.4 不在今晚范围

| 组 | PR | 说明 |
| --- | --- | --- |
| 热重载实现栈 | #149、#151–#159 | 已在 nightly-12-22，与 exp 冲突，见第 4 节 |
| tiering v1 | #167 | 17 个提交，合进了 nightly，exp 上是 v2 的 P1/P2 |
| 凭据 / provider | #110、#114–#117、#119–#125、#127、#129、#130、#150 | 共 15 个分支；`credentials-provider-v3` 已合进 nightly-12-21（measured） |
| 调度器 | #35–#47（v1）、#48–#67（v2） | 33 个，壳层为主 |
| 技能导入 | #72–#80 | 10 个，堆叠 PR |
| 图片对齐 | #82、#85、#86 | 壳层与 provider |
| 折叠、换行、状态栏、模型切换 | #93、#94、#98、#99、#100、#88 | 多数已合进历史 nightly（measured，读 nightly 合并标题） |
| 推理强度 | #92、#96、#97、#118 | 已合进 nightly-12-18 |
| UI 对齐、门户、会话续接、提示词裁剪 | #102、#105、#106、#109、#111、#112、#113 | UI 侧挂起 |
| 图标、发布签名 | #32、#33、#34、#69 | 发布轨 |
| 12-17 的旧分支 | #6、#7、#11、#12、#13、#14、#16–#21、#25、#26、#30、#31 | 基线早于 exp 的团队线 |
| 试运行总览 | #1 | `trial/agent-rd`，对 `main` 有 1334 个提交（measured），不整支合入 |
| #70 | `change/ci-gates-platform-green` | 已合进 nightly-12-18；是否也该进 exp 待确认 |

### 5.5 没有 open PR 的分支

远端共有 572 个引用，其中 194 个是 `pull/N/head`，另有 378 个分支（measured）。不在 exp 里的有 236 个（measured）。我没有逐个核对内容，下面只列与今晚相关的：

- **5 条历史 nightly**：`integration/nightly-2026-12-17`、`-18`、`-20`、`-21`、`-22`。12-22 是最新的一条，相对 exp 多 40 个提交、少 111 个。
- **`chore/coverage-windows-scope`**（`0b60b597`，多 2 个提交）：从名字看与 Windows 覆盖率有关，可能与 exp tip 的 Windows 红相关（inferred，未核对内容）。
- **`fix/windows-ctrl-c-injection`**（多 1 个提交）：#186 合的是它的 v2，这一支可能已过时（inferred）。
- **`fix/live-visibility-snapshot-and-failed-entry`**、**`change/path-key-case-ambiguity`**、**`fix/adr-lease-ref`**、**`docs/c10-closeout`**、**`change/team-write-scope-lease`**：各多 1–2 个提交，名称对应 exp 上已合入的 change。是否还有未合入的尾巴，需要逐个看，我没有做。
- **145 个 `trae/agent-*`**：代理沙箱分支，不是交付物。
- **5 条 `trial/*`**：s2–s5 的隔离与平台试验分支，加上 `trial/agent-rd`。

## 6. 需要上报裁决的事项

- **D1（L2/L3）exp 与 nightly-12-22 的双重实现**（measured）。两边都实现了 tiering 与热重载，做法不同。合并冲突的 15 个文件：

| 类别 | 文件 |
| --- | --- |
| 源码 | `src/mini_harness/config/__init__.py`、`config/assembly.py`、`session/assembly.py`、`session/host.py`、`tools/subagent.py` |
| 测试 | `tests/test_team_preset_catalog.py`、`tests/test_team_presets.py` |
| tiering change 的规格 | `openspec/changes/team-model-tiering/` 下的 `design.md`、`proposal.md`、`tasks.md` 与两份 delta |
| 主规格 | `openspec/specs/config-layering/spec.md`、`openspec/specs/subagent-delegation/spec.md` |
| 验证记录 | `docs/verification/team-model-tiering-uat.md` |

  ADR 编号也撞了（measured）：

  | 编号 | nightly-12-22 | exp tip |
  | --- | --- | --- |
  | 0075 | `openspec-long-requirement-is-debt` | 无 |
  | 0076 | `team-preset-table-is-swappable-not-hmr` | `write-scope-lease-in-process` |
  | 0077 | `statusbar-rate-is-ttft-tpot-only` | `plan-mode-only-blocks-orchestration` |

  需要人定：以哪一边为准，另一边如何退让，ADR 如何改号。今晚能做到的是把 exp tip 整理成「待合候选」并附这份清单，不建议在没有裁决的情况下合并。

- **D2（L2）exp tip 的 Windows gates 是红的**（measured：覆盖率 92.46%）。按发布门禁「三端全绿」，exp tip 现在不满足。是补 Windows 的覆盖，还是把 Windows 列为已知问题，需要定。

- **D3（L1）P4 用新 PR 还是在 #187 上重跑 gates**。两者在技术上等价。

- **D4（L1）1a 的三处更新**：ADR 编号改为 0078；F2 的保留值检查落到哪张 preset 表；DSH 一手复核安排在 apply 之前。

- **D5（L1）P3 的定位**：`e670382` 只是规格。实现以哪边为准，取决于 D1。

- **D6（L1）#169 与 #193 的冲突**：谁先合，谁解 `01-roadmap.md`。

## 7. 方法与局限

- 所有「无冲突」的结论都来自 `git merge-tree --write-tree`。它只做文本层面的三方合并，不跑测试。合并后的测试结果没有验证。
- 「内容已在 exp 上」的分组是 inferred，依据是 exp 的合并提交标题，没有逐文件比对。
- 5.5 节里没有 open PR 的分支，只按名称归类，没有核对内容。
- 没有检出任何非 `main` 的提交，所以没有跑测试，也没有跑 `openspec validate`。
- GitHub 的状态是 00:10 前后读的。#190 的 gates 当时正在运行，其它代理可能同时在推分支。
