# 只读盘点：P3 `team-preset-hot-reload` 与重复 / 自动草案 bot PR

- **日期**：2026-12-25（Asia/Shanghai）
- **仓库**：`vincento666/mini-harness`
- **盘点基线**：`exp/agent-team-0.1.5@3673af1`（2026-12-25 04:04:56 +0800）；`main@dd45448`
- **只读声明**：本次未改实现、未建本地分支、未开 PR、未改/未关任何 PR；仅 `git fetch` 取远端分支到 remote-tracking refs、`gh pr view/list` 读取元数据、`git show/diff/grep/merge-tree` 读取树与做无工作区改动的冲突探测。盘点期间 `git status --short` 为空；落盘后工作区唯一新增是本报告文件。
- **证据口径**：`[measured]` = 直接来自 `gh` API 返回、`git show/diff/merge-tree` 或文件内容；`[inferred]` = 基于上述事实的判断/推论，未实跑验证。本次**未跑**测试、覆盖率、`mypy`、`ruff`、`openspec validate`、真实端点、UAT、变异。

## 结论先行（三态）

| 项 | 结论 | 一句话 |
| --- | --- | --- |
| A. P3 `change/team-preset-hot-reload`（PR #147） | **BLOCKED** | 不能按现状进实现/验收：PR #147 只是 propose（0/30），最新实现在 #159（24/30，剩 4.3 + 6.1–6.5），但该链基于旧 exp `7df16aa`、落后当前 exp 121 个提交、与 exp/P4/1a 有多处冲突；exp 已通过 tiering v2 P1/P2（#180）吸收 P3 核心代码并加入 D4 `model`，P3 的 4.3 与 D4 F1/F5 语义冲突；收尾四项（真实端点/UAT/变异/Learning Gate）与归档 sync 全未做。 |
| B. 重复 / 自动草案 bot PR 清单 | **ISSUES** | 清单已列出（11 组同 head 重复对 + 3 条被取代链 + P3 自动草案栈）；未关闭、未修改任何 PR，等 18:00 用户决定。 |

### 口径偏差必须先说明

1. **tasks 实测为 30 项，不是 37 项** `[measured]`：`openspec/changes/team-preset-hot-reload/tasks.md` 在 PR #147 head `e670382` 与 #159 head `9fc16b5` 上均为 30 个复选框（0.1–0.5、1.1–1.5、2.1–2.4、3.1–3.3、4.1–4.5、5.1–5.3、6.1–6.5）；`grep -c '\[[ x]\]'` = 30，所有 11 条 `change/team-preset-hot-reload*` 分支均为 30。未找到 37 项清单；若你手上有另一份（例如把 7 个其他条目并入计数），请给路径我再补核。下文逐项覆盖全部 30 项。
2. **PR #147 的 732 文件 / +79212 −2462 是 base=`main` 造成的** `[measured]`：它包含整个 exp 历史；对实际基线 `3c2d436` 的真实增量只有 6 个 docs 文件 / +833（proposal、design、tasks、两个 spec delta、UAT 骨架）。
3. **P3 的实现不在 PR #147 上** `[measured]`：#147 只有 3 个 docs 提交；实现与后续文档在 #149/#151/#152–#159 的堆叠链上，最新完整树是 #159 `docs-v3@9fc16b5`。

---

# A. P3：`change/team-preset-hot-reload`

## A.1 PR #147 与 P3 分支群现状

| PR | 分支 @ head | base | 作者 / 触发 | 状态 | 实际内容 | 关系 |
| --- | --- | --- | --- | --- | --- | --- |
| #147 | `change/team-preset-hot-reload@e670382` | `main` | `app/github-actions`（bot，`[auto]`，auto-pr） | OPEN draft；0 评论 0 review；checks 仅 auto-pr / key-check / real-endpoint，无 gates；`mergeStateStatus=BLOCKED` | 对 `3c2d436` 仅 6 个 docs 文件 +833；30/30 tasks 全未勾 | 用户所指的 P3 主 PR；实际是 propose 自动草案，base 错、已 4 天未更新 `[measured]` |
| #149 | `change/team-preset-hot-reload-impl@b080fbc` | `main` | `app/github-actions`（bot，`[auto]`） | OPEN draft；0 评论 0 review | 早期合并实现（2 提交 `c81ff28`、`b080fbc`），基于 `7df16aa`；对 exp 基线 17 文件 +1954 −84 | 被 #159 取代的早期实现链 `[measured]` |
| #151 | `change/team-preset-hot-reload-docs@e416ec9` | `main` | `app/github-actions`（bot，`[auto]`） | OPEN draft；0 评论 0 review | 早期文档+实现链（`f0f4c9a`、`0304486`、`e416ec9`），基于 `7df16aa`；19 文件 +2162 −84 | 被 #159 取代的早期链 `[measured]` |
| #152 | `...-propose-spec@fc8ab99` | `main` | bot `[auto]` | OPEN draft | propose 第一段（proposal/tasks/两 spec delta） | 新堆叠链起点 `[measured]` |
| #155 | `...-propose-design@aaf7500` | `main` | bot `[auto]` | OPEN draft | +design | 链中间 `[measured]` |
| #153 | `...-propose-uat@a672f7c` | `main` | bot `[auto]` | OPEN draft | +UAT 骨架 | 链中间 `[measured]` |
| #154 | `...-o1-config@be28980` | `main` | bot `[auto]` | OPEN draft | O1 配置源修正 | 链中间 `[measured]` |
| #156 | `...-o1-bind@9bf35e5` | `main` | bot `[auto]` | OPEN draft | 成员派生读 `[team.presets.*]` | 链中间 `[measured]` |
| #157 | `...-catalog@491ecff` | `main` | bot `[auto]` | OPEN draft | `TeamPresetCatalog` | 链中间 `[measured]` |
| #158 | `...-wiring@c5cbfce` | `main` | bot `[auto]` | OPEN draft | 派生门接 catalog | 链中间 `[measured]` |
| #159 | `...-docs-v3@9fc16b5` | `main` | bot `[auto]` | OPEN draft；0 评论 0 review | 最新完整链：`7df16aa..9fc16b5` 共 9 提交；对基线 20 文件 +2257 −86；tasks 24/30 勾选 | **P3 最新内容事实上的 head**；但仍 base=`main`、未 rebase 到当前 exp `[measured]` |

关键事实 `[measured]`：

- 当前 exp `3673af1` 比 P3 链的基线 `7df16aa` 前进 **121 个提交**（`git rev-list --count 7df16aa..origin/exp/agent-team-0.1.5`）。
- exp 已通过 **#180（`aea1260`，tiering v2 P1+P2）** 包含 P3 的核心实现：`[team.presets.*]` 配置源与校验器、`TeamPresetCatalog`（`src/mini_harness/config/assembly.py:353`）、`TeamPresetSource`/`TeamPresetTable`/`TeamPresetEntry` 与派生门快照（`src/mini_harness/tools/subagent.py:77,99,116,279`）、会话级 catalog 接线（`src/mini_harness/session/assembly.py:454-475`）、子 `session/start` 的 `components[subagent].config_hash` 取快照 revision。
- exp 同时已落地 **D4 / team-model-tiering P1/P2**：`_PRESET_KEYS` 含 `model`、`TeamPresetEntry.model` 进 `facts()`/revision、mock 下写 `model` 拒绝、`[subagent.presets.*].model` 迁移提示；P4 #208（`rebind_model` 上线路）仍是 draft 未合入。
- exp 的测试已有 `tests/test_team_preset_catalog.py`（10 条，与 #159 同文件仅 docstring 差 2 行）与 `tests/test_team_presets.py`（6 条，tiering 版）；**缺** #159 的 `tests/test_team_preset_hot_reload.py`（4 条派生门集成）、`tests/test_team_preset_reload_candidates.py`（5 条候选/授权集成）与 `tests/test_cli_config.py` 新增的 3 条 CLI 黑盒。
- exp **缺** P3 的 `openspec/changes/team-preset-hot-reload/**`、`docs/verification/team-preset-hot-reload-uat.md`、`docs/adr/0075-team-preset-table-is-swappable-not-hmr.md`（exp 的 ADR 序列是 0074 → 0076，0075 空缺）。
- exp 主规格 `openspec/specs/config-layering/spec.md:276` 仍保留 C-10 原文「MUST NOT 新增 `[team.presets]` 或第二个 preset 表」，与 exp 实际代码（接受 `[team.presets.*]`）矛盾；`team-model-tiering` 的 delta 已写 REMOVED 这条旧需求，但该 change 仍未归档、未 sync 到主规格；C-10 `agent-team-policy-and-roster` 也仍是 active change。
- exp `docs/agent-team/README.md` 仍是 2026-12-21 旧状态（称 C-10 未开工、`team_spawn` 不存在、D4 未拍板），与 exp 实况不符（P3 proposal 自己也报告过这一点）。

## A.2 30 项 tasks 逐项现状

> 列说明：**PR#147** = `e670382` 上 tasks.md；**#159** = `docs-v3@9fc16b5` 上 tasks.md 勾选；**exp 现状** = 当前 `3673af1` 的代码/测试/文档。状态用「完成 / 部分 / 未完成 / 阻塞」。每行末标注 `[measured]` 或 `[inferred]`。

### 0. 开工前置

| 任务 | PR#147 | #159 | exp 现状（代码/文档） | 依赖 | 与 exp / P4 #208 / 1a #169 的冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1 O1 配置源裁定 `[team.presets.*]` vs `[subagent].presets` | 未勾 | 已勾 | **完成（代码）**：exp `config/assembly.py` 接受 `[team.presets.*]`，`_TEAM_KEYS` 含 `presets`；旧键映射保留。**未同步**：exp 的 C-10 design/spec delta 与主规格仍写「不新增 `[team.presets]`」 | C-10 归档、tiering 归档 | P3 #159 直接改了 `openspec/specs/config-layering/spec.md` 与 C-10 delta；与 exp 当前主规格（已加 `idle_timeout_seconds`）冲突；tiering delta 也 REMOVED 同一条旧需求，存在双重 sync 冲突 | 主规格/C-10 delta 未与 exp 实现对齐；`openspec validate --all --strict` 未在最终树跑 | `[measured]` 代码/冲突；`[inferred]` sync 顺序风险 |
| 0.2 ADR 落盘（ADR-0075） | 未勾 | 已勾 | **部分**：ADR-0075 只在 #159；exp **缺** 0075（0074→0076） | ADR 编号协调 | 1a #169 契约写「exp tip 最大 0077，0075 空缺，不回填；#206/#201 都占 0078，1a 取 0079」；P3 若合入会填入 0075，与 1a 的编号说明需对齐 | ADR 未进 exp；ADR-0051 的「不监听文件」收窄说明只在 ADR-0075 文本里，ADR-0051 本身未见标注 | `[measured]` |
| 0.3 D4 状态确认 | 未勾 | 已勾 | **已完成但 P3 文档过期**：D4 于 2026-12-21 拍板，exp P1/P2 已接受 `model` 并把 `model` 纳入 `facts()`/revision；P4 #208 的 `rebind_model` 未合入 | D4 / P4 #208 | #159 的 design/spec/测试仍按「基线无 D4、`model` 是 `CONFIG_UNKNOWN_KEY`」写；`tests/test_team_presets.py::test_a_model_field_is_refused_until_d4_lands` 在 exp 上会红（exp 接受 `model`） | 需按 D4 现况重写 0.3/4.3 及对应测试；P4 上线路未合入 | `[measured]` 代码/测试；`[inferred]` 会红 |
| 0.4 C-10 基线复核 | 未勾 | 已勾 | **部分**：按 `7df16aa` 复核过；exp 之后又进了 `idle_timeout_seconds`、D1 双读（#201 draft）、tiering P1/P2 等 | 当前 exp tip | #159 的 `_TEAM_KEYS` 只有 `enabled/budget/presets`，无 `idle_timeout_seconds`；直接套用会丢 exp 既有键 | 未按当前 exp 重核七步顺序/词表/`MAX_MEMBERS`/`idle_timeout_seconds` | `[measured]` |
| 0.5 O2–O5 裁定写回 design §7 | 未勾 | 已勾 | **部分/需补签**：design §13 只有 O1 明确「已裁（2026-12-21，用户）」、O2 已落 ADR；O3（A1 授权冻结）、O5（T1 触发器）标「实现按此」而非「已裁」，O8 仍写「基线无 D4」已过时 | 用户 / 架构规划师 | O3/O5 在 §13 标「阻塞 apply？是」；但分支已按实现推进；按流程「未裁项不进入 apply」需补正式裁定或记录追认 | 无用户裁定记录；O8 过时 | `[measured]` 文档；`[inferred]` 流程缺口 |

### 1. 配置源与整表校验

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1.1 `[team.presets.<name>]` 字段形状 + 启动期校验 | 未勾 | 已勾 | **部分**：exp 代码 + `test_team_presets.py` 有（未知键/坏工具名/坏形状/空 id）；**CLI 黑盒 team.presets 测试只在 #159**（3 条） | 无 | #159 的 CLI 测试有一条断言 `model` 为未知键（D4 后过时）；#159 的 `_PRESET_KEYS` 无 `model`，与 exp 冲突 | exp 缺 CLI 侧退出码 2 / `INVALID_ARGUMENT` / 无日志判据；需按 D4 更新 | `[measured]` |
| 1.2 `[team]` 接受 `presets`、`enabled` 缺省 false | 未勾 | 已勾 | **完成**：exp 代码 + `test_team_presets.py`（表可编译、无表特性关） | 无 | #159 `_TEAM_KEYS` 缺 `idle_timeout_seconds`；合并需保留 exp 现有键 | 无表/`enabled=false` 零回归最终树未跑 | `[measured]` |
| 1.3 启动与重载共用同一校验/编译函数 | 未勾 | 已勾 | **部分**：exp `TeamPresetCatalog._candidate()` 复用 `load_config` + `build_team_budget` + `build_team_presets`；exp 目录单测覆盖 rejected `CONFIG_*`；CLI/内核两层错误码判据只在 #159 | 无 | #159 新增的 CLI 两层码测试需按 exp 的 `idle_timeout`/D4 适配 | exp 缺「启动与重载同一 `code`+键路径」的显式 CLI 判据 | `[measured]` |
| 1.4 重载候选非法 → 旧表继续（好条目也不生效） | 未勾 | 已勾 | **部分**：exp 目录单测 `test_an_invalid_candidate_keeps_the_old_table_and_logs_once`（GOOD 有两条 preset，explorer 写坏，整表保持旧表）；**派生门集成判据只在 #159** | 无 | #159 集成测试直接跑在旧基线上，需移植到 exp 的 HostState/新代码 | exp 缺派生门级「好条目也不生效」集成判据 | `[measured]` |
| 1.5 同一内容版本只记一条错误；touch 零行 | 未勾 | 已勾 | **完成**：exp 目录单测覆盖重复快照 1 行、touch 0 行、同尺寸 0/2ms 改写仍检出 | 无 | 无 | 无（最终树门禁未跑） | `[measured]` |

### 2. 派生快照与运行中不变

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2.1 `_prepare` 深度/额度后、preset 解析前取一次快照；新派生用新表、父与旧成员不变 | 未勾 | 已勾 | **部分**：exp `_prepare` 代码有 `catalog.snapshot()`（在深度/额度后、preset 解析前）；**集成判据只在 #159**（`test_a_legal_reload_only_affects_the_next_derivation`） | 无 | #159 的 `_prepare`/测试按无 `model` 写；exp 的 `_prepare` 已带 `model`/`_child_settings(model=...)`，需合并 | exp 缺派生门集成判据；D4 `model` 随快照变化未在 P3 判据里 | `[measured]` |
| 2.2 子环境不持有 catalog、不在轮循环回读；idle 唤醒仍用快照；`model/request.model` 单值 | 未勾 | 已勾 | **部分**：exp 无轮循环回读路径；但子 `child_components.subagent` 是 `replace(self, snapshot_info=...)`，**仍保留 `team_presets` catalog 引用**（实测读码）；idle 唤醒集成判据只在 #159；model 单值只在 P4 #208 的两成员/父隔离测试，未覆盖 idle 唤醒+熔断 | P4 #208（model 上线路） | 字面「子环境不持有 catalog」在 exp/`#159` 代码里都不成立（结构上仍持有，仅行为上不回读）；P4 改动 `_prepare` 的 provider 选择 | 缺 idle 唤醒集成判据；缺 `model/request.model` 单值判据（含重载+唤醒）；需澄清/收紧 2.2 措辞或重构 | `[measured]` 代码；`[inferred]` 语义风险 |
| 2.3 子 `components[subagent].config_hash` 由快照派生；「派生后、起跑前又改表」竞态 | 未勾 | 已勾 | **部分**：exp 代码有 `snapshot_info=ComponentInfo(..., table.revision)`；exp 无测试；#159 的 `test_the_child_component_hash_follows_the_snapshot` 只比较「先建 A 等 start → 改表 → 再建 B」两个成员的 hash 不同 | 无 | 测试写在旧基线；需移植 | **竞态判据未真正构造**：没有「派生完成、子会话尚未写 `session/start` 时又重载」的确定性用例（读 #159 测试确认） | `[measured]` 代码/测试 |
| 2.4 preset 在快照里不存在 → `TOOL_ARGS_INVALID`；不建子日志/roster；深度/额度优先 | 未勾 | 已勾 | **部分**：exp 代码 `entry is None` → `invalid_args`；exp `test_team_presets.py::test_the_new_table_wins...` 覆盖旧表独有 id 拒绝且不建第二份子日志；新 id 当前 Lead 不可选/新 Lead 可选集成用例只在 #159；深度/额度优先有既有测试 | 无 | 无直接冲突 | exp 缺「重载新增 id 当前 Lead 不可选/新 Lead 可选」集成判据；需确认深度/额度优先判据仍覆盖新路径 | `[measured]` |

### 3. 原子交换与并发

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3.1 单引用 + 一次赋值；`snapshot()` 无 `await`；交换点一处 | 未勾 | 已勾 | **部分**：exp `TeamPresetCatalog._table` 单处交换、`snapshot()` 同步无 `await`（读码）；未见两轴 `code-review` 记录 | 无 | 无 | 缺 code review 记录；无自动化判据钉「无 `await`/单赋值」 | `[measured]` 代码；`[inferred]` review 缺口 |
| 3.2 并发两个派生跨一次交换：各自全旧或全新 | 未勾 | 已勾（带注） | **部分**：代码单赋值 + 旧表不可变；**无确定性并发用例**；#159 tasks 自己注明「没有两个并发 `team_spawn` 的确定性用例，以一次赋值+旧表事后不变覆盖」 | 无 | 无 | proposal A3 `-k atomic_swap` 无对应测试；并发判据实际未测 | `[measured]` |
| 3.3 文件写到一半的竞态：旧表成功 + 一行 rejected；下一个派生用完整新表 | 未勾 | 已勾 | **部分**：exp 目录单测覆盖非法候选保持旧表；#159 `test_an_invalid_candidate_keeps_the_old_table_and_logs_once` 含坏 TOML（`tools = [`）与坏工具名/未知键，派生两次都按旧表成功、一行 rejected；但**未在同一用例里继续写完整新表验证下一个派生换新表** | 无 | 无 | 「下一次派生用完整新表成功、不出现半套」缺组合断言 | `[measured]` 测试内容 |

### 4. 授权冻结与边界

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4.1 新表必须覆盖装配期 `A0`；删 id 整表拒绝、旧表继续 | 未勾 | 已勾 | **部分**：exp 代码 `_candidate()` 检查 `missing`；exp 目录单测 `test_a_deleted_authorized_preset_rejects_the_whole_table`；派生门集成判据只在 #159 | 无 | 无 | exp 缺派生门集成判据 | `[measured]` |
| 4.2 新增 id 当前 Lead 不可选；新 Lead 可选 | 未勾 | 已勾 | **部分**：exp 代码 `allowed = catalog.allowed`（装配期冻结）；exp 测试只覆盖旧表独有 id 拒绝；#159 `test_a_new_preset_is_selectable_only_by_a_new_lead` 覆盖新增 id 场景 | 无 | 无 | exp 缺新增 id + 新 Lead 用例 | `[measured]` |
| 4.3 模型白名单 `M0` 冻结（若 D4 在基线） | 未勾 | **未勾** | **阻塞**：exp 已有 D4 P1/P2（`model` 接受、进 facts/revision、mock 拒绝），但 D4 F1/F5 明确「**preset 表即白名单**，不另立 `allowed_models`；改表里的 `model` 对下一次派生生效；热重载 delta 若出现 `M0` 措辞以 F1 为准，由 P3 归档时修正」；P4 #208 负责线路上 `rebind_model`（draft） | D4 F1/F5 裁定、P4 #208 | **直接语义冲突**：P3 原 4.3 要「重载不能扩模型权限/`M0` 冻结」，D4 F5 要「`model` 可改、下次派生生效、旧成员冻结」；#159 的 spec scenario「基线没有 model 时写它是明确拒绝」与测试 `test_a_model_field_is_refused_until_d4_lands` 在 exp 上会红；proposal A2 还写「白名单外 model」已不存在 | 需用户/架构师确认按 F5 重写 4.3 与 spec/测试（或推翻 F1）；补 model 进 reload revision、旧成员 model 不变、mock+model 重载拒绝等判据；P4 未合入 | `[measured]` 代码/文档；`[inferred]` 会红/需裁定 |
| 4.4 工具 schema 冻结：`team_spawn`/`subagent` 递归无 `model`/`tier`/`auto`；签名与结果词不变 | 未勾 | 已勾 | **部分**：exp 代码未改 schema/结果词；但**未见显式递归扫描 schema 的判据**（exp 测试未见 `no_model_surface` 类用例；P4 #208 测试也只测请求体/模型隔离） | 1a #169（契约） | 1a #169 的 `agent-team-role-label` 将给 `team_spawn` 增加可选 `role`；`agent-team-role-delivery` 将新增结果词 `TEAM_ROLE_UNKNOWN`（ToolOutcome 39→40）。P3 的「签名与结果词不变」需限定为「不引入 model/tier/auto；1a 的 role/结果词变更属另一 change」 | 缺 schema 递归扫描判据；需改写 4.4 措辞避免与 1a 冲突 | `[measured]` 代码/契约；`[inferred]` 冲突 |
| 4.5 无 fallback：`PROVIDER_ERROR`/`TEAM_BUDGET_EXCEEDED` 不触发重载或换 preset；revision 不变、成员单模型 | 未勾 | 已勾 | **部分**：exp 代码只在 `_prepare` 调 `catalog.snapshot()`，provider 失败/预算熔断路径不调用；但**无显式测试**（P4 #208 只测模型隔离/父不串，不测熔断；tiering tasks 3.3 仍未勾） | P4 #208（若断言 model 单值） | 无直接文件冲突；依赖 P4 模型上线路才能断言线路/日志单模型 | 缺 PROVIDER_ERROR / 预算熔断前后 revision 不变、无新 applied、成员日志单模型的判据 | `[measured]` 代码；`[inferred]` 判据缺口 |

### 5. 可观测与零回归

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5.1 成功/拒绝日志每个内容版本一行；字段含 outcome、revision、code、键路径 | 未勾 | 已勾 | **完成（目录层）**：exp `_emit` 写 stderr 一行 JSON `team.presets.reload`；exp 目录单测覆盖 applied 一行、rejected 一行、`code=CONFIG_INVALID_VALUE`、detail 含 `[team.presets].explorer.tools`、`active_revision`；派生门 stderr 计数在 #159 | 无 | #159 的 detail 键路径格式已与 exp 对齐（`[team.presets].<id>.tools`） | 派生门集成 stderr 计数未进 exp；最终树未跑 | `[measured]` |
| 5.2 无新 durable 事件、`protocol=1`、事件词表快照不变 | 未勾 | 已勾 | **完成（设计+复用）**：exp 未新增事件；复用 `tests/test_event_vocabulary.py` | 无 | 1a 也保持 protocol=1、无新 durable 事件，兼容 | 最终树未跑词表测试 | `[measured]` 代码；`[inferred]` 最终门禁 |
| 5.3 默认关零回归（无 `[team.presets]` / `enabled=false` / 普通 subagent） | 未勾 | 已勾 | **部分**：exp 代码 + `test_team_presets.py::test_no_team_presets_table_keeps_the_feature_off`；#159 有 U8 场次与特性关测试 | 无 | 合并时需保留 exp 的 `idle_timeout_seconds` 与 D4 行为，不能回退 | 四道门禁未在合并后树实测 | `[measured]` |

### 6. 收尾

| 任务 | PR#147 | #159 | exp 现状 | 依赖 | 冲突点 | 验收判据缺口 | 标注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6.1 真实端点验收（`docs/verification/team-preset-hot-reload-real-endpoint.md`） | 未勾 | **未勾** | **未完成**：所有 P3 分支与 exp 均无该文档；未跑 | 实现合入/可运行分支、真实端点可用 | 端点条件与 D4 model 场次需重定 | 整个证据缺失；任务要求不具备条件时保持 BLOCKED 并写恢复路径，不得伪 PASS | `[measured]` 文件不存在 |
| 6.2 UAT 验收（`docs/verification/team-preset-hot-reload-uat.md`；独立代理） | 未勾 | **未勾** | **未完成**：#159 只有骨架（U1–U9 全「未跑/未判」，判决记录待填）；#147 骨架更旧（无 U9） | 实现合入；独立执行者与判决者（非实现者） | 需更新 U9/模型场次；独立代理要求 | 9 场全部无实测与判决 | `[measured]` 文件内容 |
| 6.3 变异测试一轮（`docs/verification/team-preset-hot-reload-mutation.md`；design §8 十种子） | 未勾 | **未勾** | **未完成**：无该文档；未跑 | 实现稳定、判据齐 | 种子 7（熔断/provider 失败）依赖 P4/模型判据 | 10 个种子全部无「变异/改法/哪些测试变红」记录 | `[measured]` 文件不存在 |
| 6.4 Learning Gate（`docs/lessons.md` 收件箱） | 未勾 | **未勾** | **未完成**：无 P3 Learning Gate 记录 | 6.3 后 | 无 | 缺可执行/判断/一次性分类或 `NO-PROMOTION` | `[measured]` |
| 6.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`）+ `openspec validate --all --strict` | 未勾 | **未勾** | **未完成**：未 sync；exp 主规格仍与代码矛盾；#159 反而**直接改了主规格** `openspec/specs/config-layering/spec.md`（流程上应在归档时 sync） | C-10 归档、tiering 归档/同步 | 与 exp 当前主规格冲突；tiering delta 也改同一需求（REMOVED 旧条 + ADDED 新条）；P3 再 sync 会撞车 | 缺最终 `openspec validate --all --strict` 全量结果；归档顺序（C-10 → tiering P3/P4 → P3）未定 | `[measured]` 文件/冲突；`[inferred]` 顺序风险 |

### 30 项汇总

- PR #147：**0 / 30 完成**（全部未勾，仅 propose）`[measured]`。
- #159 `docs-v3`：**24 / 30 勾选，6 项未勾**（4.3、6.1–6.5）`[measured]`。
- 对当前 exp：核心实现已由 #180（tiering P1/P2）吸收，但 P3 的集成测试、CLI 测试、ADR、change 文档、spec delta 未合入；4.3 语义与 D4 冲突；6.x 全未做 `[measured]` 代码/文件，`[inferred]` 状态判断。

## A.3 冲突点与依赖矩阵

### 与 exp（`3673af1`）

1. **基线落后 + 合并冲突** `[measured]`：`git merge-tree --write-tree origin/exp/agent-team-0.1.5 origin/change/team-preset-hot-reload-docs-v3` 报 7 个冲突文件：
   - `openspec/specs/config-layering/spec.md`
   - `src/mini_harness/config/__init__.py`
   - `src/mini_harness/config/assembly.py`
   - `src/mini_harness/session/assembly.py`
   - `src/mini_harness/tools/subagent.py`
   - `tests/test_team_preset_catalog.py`（添加/添加）
   - `tests/test_team_presets.py`（添加/添加）
   （对 #149 `impl` 分支的 merge-tree 也报同类 6 文件冲突。）
2. **实现重复/回退风险** `[measured]`：#159 的 `src` 改动与 exp 已有实现大面积重叠，但 #159 的 `_PRESET_KEYS` 无 `model`、`_TEAM_KEYS` 无 `idle_timeout_seconds`、`build_team_presets` 无 `provider` 参数、`TeamPresetCatalog` 无 `provider` 校验；直接套用会回退 D4 与 exp 既有键。正确做法是以当前 exp 为基线，只保留 P3 尚未落地的文档/ADR/spec/测试并重写差异，而不是合并旧实现。
3. **规格矛盾** `[measured]`：exp 主规格 `openspec/specs/config-layering/spec.md:276` 仍写「MUST NOT 新增 `[team.presets]`」，与 exp 代码接受 `[team.presets.*]` 矛盾；#159 直接改主规格并删旧条，与 exp 当前文本冲突；tiering change 的 delta 也 REMOVED 同一条，但 tiering 尚未归档。
4. **PR 形态问题** `[measured]`：#147 是 base=`main` 的自动草案，含整个 exp 的 732 文件 diff；若走 PR 评审会不可读；且自 2026-12-21 起未更新，落后 exp 121 提交。`#149/#151/#152–#159` 同样 base=`main`。

### 与 P4 #208（`change/p4-line-model-rebind-v2@0fd4812`，draft，base exp，8 文件 +378 −15）

- **文件/代码冲突** `[measured]`：P4 改 `src/mini_harness/tools/subagent.py`（`_prepare` 里 `provider=parent.provider if model is None else rebind_model(parent.provider, model)`）、`src/mini_harness/provider/{__init__,openai_compat}.py`、`tests/test_team_model_tiering.py`，以及 `openspec/changes/team-model-tiering/{design,tasks}.md` 与两个 spec delta。P3 #159 也改 `tools/subagent.py` 的 `_prepare`/`_child_settings`，且 P3 版本没有 `model` 参数/`rebind_model`；rebase 必须把两者合并。
- **语义冲突** `[measured]`：P3 的 design/spec/tests 仍按「基线无 D4、写 `model` 是 `CONFIG_UNKNOWN_KEY`」；exp 已有 D4 P1/P2，P4 是 D4 的 P4 上线路。tiering design §6 F5 明确：「热重载 delta 里若出现 `M0` 措辞，以 F1（preset 表即白名单）为准，由 `team-preset-hot-reload` 归档时修正」。
- **依赖** `[measured]`：P4 #208 仍是 draft（handoff：等 #206 后 rebase/gates/验收），#187/#188 已被 #208/#209 取代；P3 的 4.3 与 2.2/4.5 的 model 断言需要 P4 合入或至少一起验收。
- **merge-tree** `[measured]`：`git merge-tree` 显示 P4 与 #159 同样在 7 个文件冲突（因 #159 旧基线），其中 `tools/subagent.py` 是直接语义重叠。

### 与 1a #169（`change/agent-team-role-addressing@0306a6b`，draft，base exp，13 文件 +914 −170，docs-only）

- **当前无代码冲突** `[measured]`：1a 目前只有契约文档（`docs/agent-team/01-roadmap.md`、两个新 change `agent-team-role-label` / `agent-team-role-delivery` 的 proposal/design/tasks/spec delta/verification-contract、dsh-review），零 `src/`/`tests/` 改动。
- **未来实现写域重叠** `[measured]`（来自 1a 契约的改动白名单）：
  - `src/mini_harness/config/assembly.py` 的 `_preset_entries`（1a 加 `default` 保留角色值拒绝；P3 改同一校验器及 reload 候选路径）；
  - `src/mini_harness/tools/subagent.py` 的 `_child_settings`（1a 设角色字段；P3/P4 也改该文件）；
  - `tests/test_team_presets.py`、`tests/test_team_preset_catalog.py`（1a 计划各加一条判据；P3 #159 已改这两份）；
  - `openspec/specs/subagent-delegation/spec.md`（两边都有 delta，归档 sync 时会叠加）。
- **语义依赖** `[measured]`：1a 的 `default` 保留值场景明确写「`[team.presets]` 热重载候选里出现 id=`default` 的条目 SHALL 被同一校验器拒绝，旧表不变，记录一条 `team.presets.reload` 且 `outcome=rejected`、`code=CONFIG_INVALID_VALUE`」——这依赖 P3 的 rejected 事件形状/字段与共享校验器（行为在 exp 代码里已有，但 P3 的事件形状规格只在 #159，未进 exp 规格）。
- **契约措辞冲突** `[measured]`：1a 的 `agent-team-role-label` 给 `team_spawn` 加可选 `role`；`agent-team-role-delivery` 新增结果词 `TEAM_ROLE_UNKNOWN`（ToolOutcome 39→40）。P3 任务 4.4「`team_spawn` 签名与结果词不变」需改写为「不引入 `model`/`tier`/`auto`；1a 的 `role`/结果词变更不属 P3」。
- **ADR 编号协调** `[measured]`：1a 契约写「exp tip 最大 0077（0075 空缺，不回填）；#206 与 #201 都占 0078；1a 取 0079」；P3 的 ADR-0075 只在未合并分支上。P3 若合入会填上 0075，需要和 1a 的编号说明对齐（不撞 1a 的 0079，但「不回填」表述会失真）。
- **merge-tree** `[measured]`：`git merge-tree origin/change/agent-team-role-addressing origin/change/team-preset-hot-reload-docs-v3` 报冲突，但根因是 #159 旧基线对 exp 的冲突；1a 自身 docs-only 未碰这些 src 文件。

### 归档/同步顺序依赖

`[measured]`：exp 上 `agent-team-policy-and-roster`（C-10）与 `team-model-tiering` 都还是 active change；P3 proposal 明确写「C-10 归档 / 主规格 sync 未完成；本 change 的 delta 在其后 sync；归档顺序不得颠倒」。tiering 的 `tasks.md` 5.1 又把 `rejected` 事件形状交付给 P3。因此存在循环/顺序约束：**C-10 归档 → tiering P3/P4（含 4.3 裁定与 P4 合入）→ P3 归档 sync**，需要统一排期。

## A.4 P3 结论：能否进实现 / 验收；缺什么、谁定

**结论：BLOCKED。** 现在不能按 PR #147 / #159 直接进实现或验收。`[inferred]`（基于上述 measured 事实）

- **为什么不能进实现**：P3 的核心实现已通过 #180（tiering P1/P2）在 exp 里，剩余工作不是「按 #147 实现」而是「在 exp 上重建 P3 的文档/ADR/spec/测试并补齐验收」；#159 基线落后 121 提交、与 exp 7 文件冲突、且会把 exp 的 D4 `model` 与 `idle_timeout_seconds` 回退。PR #147 本身是 base=`main` 的 propose 自动草案（732 文件假 diff），不能作为实现 PR 使用。
- **为什么不能进验收**：6.1 真实端点、6.2 UAT（9 场）、6.3 变异（10 种子）、6.4 Learning Gate、6.5 归档 sync 全未做；4.3 的语义与 D4 F1/F5 冲突且未裁定；P4 #208 未合入；1a #169 的契约会改同一校验器/工具签名/结果词；ADR-0075 与 P3 change 文档不在 exp。
- **缺什么、谁定**：
  1. **用户 / 架构规划师（L2/L3）**：
     - 裁定 4.3：是否按 D4 F1/F5 把「`M0` 冻结」改写为「preset 表即白名单；改 `model` 对下一次派生生效、已派生成员冻结；mock+model 在重载候选同样拒绝」，或推翻 F1。按流程改判据/放宽语义需人裁，agent 不得自定。
     - 补签或追认 O3（A1 授权冻结）、O5（T1 派生门懒检查）、O6/O7 等「实现按此」项（§13 标 O3/O5 阻塞 apply）；更新过时的 O8（D4 已在基线）。
     - 定 ADR-0075 去留/编号（与 1a 的「0075 空缺不回填」及 #206/#201 的 0078 冲突说明对齐）。
     - 定归档顺序与归口：C-10 归档 → tiering P3/P4（含 #208 合入）→ P3 sync；以及是否弃用 PR #147 的 base=`main` 自动草案、改用基于 exp 的干净 change 分支/PR。
  2. **开发工程师 / 实现者**：
     - 以当前 exp 为基线重建 P3 变更：丢弃已由 #180 落地的重复实现，只保留并重写 P3 的 proposal/design/tasks/spec delta/ADR-0075/UAT 骨架；合并时保留 exp 的 `model`、`provider`、`idle_timeout_seconds` 等。
     - 移植 #159 的 3 组测试（`test_team_preset_hot_reload.py`、`test_team_preset_reload_candidates.py`、`test_cli_config.py` 3 条）到 exp 的新形状；按 D4 更新 `test_team_presets.py`（删/改 `test_a_model_field_is_refused_until_d4_lands`）。
     - 补判据缺口：2.3「派生后、起跑前改表」竞态；3.2 并发确定性用例（或正式豁免记录）；3.3 修复后下一个派生换完整新表；4.4 schema 递归扫描；4.5 PROVIDER_ERROR/预算熔断不触发重载 + revision 不变 + 成员单模型；2.2 idle 唤醒 + model 单值；2.2「子环境不持有 catalog」的措辞或代码收紧；4.3 按裁定后的 model 重载判据。
     - 归档时 sync delta 到主规格（不要像 #159 那样手改主规格）；跑四道门禁 + `openspec validate --all --strict`；做两轴 `code-review`。
  3. **独立验收代理（非实现者）**：跑 6.1 真实端点、6.2 UAT（独立执行与判决，更新 9 场并补模型场次）、6.3 变异一轮（design §8 十种子 + 新判据）、6.4 Learning Gate；产出对应 verification 文档并回填观察表。
  4. **团队助理 / 协调**：排期与解阻塞（#206 合并后 #208 的 rebase/gates/验收；1a #169 的 apply 时点与 P3 的先后；P3 自动草案栈清理决策）；把 18:00 决策项与 L3 项上报用户。

---

# B. 重复 / 自动草案 bot PR 清单

> 只列清单，未关闭、未修改任何 PR；等 18:00 用户决定。所有元数据来自 `gh pr list/view`（2026-12-25 盘点时点）`[measured]`。`head sha` 用 7 位短 SHA。

## B.1 同 head 重复对（OPEN，11 组）

| 主 PR | head sha | base | 作者 / 触发 | 状态 | 重复 / 自动草案 PR | head sha | base | 作者 / 触发 | 状态 | 关系 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| #206 | `f98b47c` | `exp/agent-team-0.1.5` | `vincento666`（人工） | OPEN ready | #207 | `f98b47c` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #207 重复 #206 `[measured]` |
| #208 | `0fd4812` | `exp/agent-team-0.1.5` | `app/github-actions`（bot；标题/正文非 `[auto]`，base=exp） | OPEN draft | #209 | `0fd4812` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #209 重复 #208 `[measured]` |
| #201 | `a501309` | `exp/agent-team-0.1.5` | `vincento666`（人工，D1） | OPEN draft | #200 | `a501309` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #200 重复 #201 `[measured]` |
| #193 | `60a3021` | `exp/agent-team-0.1.5` | `vincento666`（人工，ACP 路线） | OPEN draft | #194 | `60a3021` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #194 重复 #193 `[measured]` |
| #190 | `aa4db3e` | `exp/agent-team-0.1.5` | `vincento666`（人工） | MERGED ready | #191 | `aa4db3e` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #191 是已合并 #190 的残留重复 `[measured]` |
| #187 | `43b9996` | `exp/agent-team-0.1.5` | `vincento666`（人工，tiering P4） | OPEN ready | #188 | `43b9996` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #188 重复 #187；两者均被 #208/#209 取代（#208 正文称重绑 #187，tree 与 `43b9996` 逐字节一致）`[measured]` |
| #198 | `da6b108` | `exp/agent-team-0.1.5` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #199 | `da6b108` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | 同 head 双 bot 重复；均被 #203（`60e2b42`）→ #206（`f98b47c`）取代 `[measured]` |
| #79 | `d406ff7` | `change/skill-import-s8-shell-e2e` | `app/github-actions`（`[auto]`，堆叠 base） | OPEN ready | #80 | `d406ff7` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #80 重复 #79；自 2026-12-18 未动 `[measured]` |
| #84 | `05419d7` | `integration/nightly-2026-12-18` | `vincento666`（人工） | MERGED draft | #82 | `05419d7` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #82 是已合并 #84 的残留重复 `[measured]` |
| #95 | `4ea8ed7` | `integration/nightly-2026-12-18` | `vincento666`（人工） | MERGED ready | #92 | `4ea8ed7` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #92 是已合并 #95 的残留重复 `[measured]` |
| #87 | `dfdb7e2` | `integration/nightly-2026-12-18` | `vincento666`（人工） | MERGED ready | #88 | `dfdb7e2` | `main` | `app/github-actions`（`[auto]`，auto-pr） | OPEN draft | #88 是已合并 #87 的残留重复 `[measured]` |

## B.2 同分支不同 head：被取代 / 重绑链（OPEN）

| 链 | PR 列表（head sha / base / 作者 / 状态） | 关系 | 标注 |
| --- | --- | --- | --- |
| N2 覆盖率 | #198（`da6b108` / exp / bot draft）、#199（`da6b108` / main / bot draft）→ #203（`60e2b42` / exp / bot ready，OPEN）、#205（`de62226` / main / bot draft，CLOSED）→ #206（`f98b47c` / exp / human ready，OPEN）+ #207（`f98b47c` / main / bot draft，OPEN） | #198/#199 是旧 head；#203 是「换最终 head 重跑三端（承接 #198）」；#206 正文写「组合 #203 + #204」，即 #203 被 #206 取代；#205 已关 | `[measured]` 元数据/正文 |
| P4 模型上线路 | #187（`43b9996` / exp / human ready，OPEN）、#188（`43b9996` / main / bot draft，OPEN）→ #208（`0fd4812` / exp / bot draft，OPEN）+ #209（`0fd4812` / main / bot draft，OPEN） | #208 正文「把 #187 的唯一提交 `43b9996` 原样带到当前 exp；本 PR head `0fd4812`（revert 误提交后）；内容与 `43b9996` 逐字节一致」；#209 是 #208 的 main-base 自动重复 | `[measured]` 元数据/正文 |
| P3 热重载 | 见 B.3：11 个 `change/team-preset-hot-reload*` PR 全 OPEN draft bot base=`main` | #159 是最新完整链；#147/#149/#151 及其余中间支均被 #159 取代或为中间堆叠支 | `[measured]` 分支树/任务勾选 |

## B.3 P3 自动草案栈（OPEN，11 个；全 `app/github-actions` / `[auto]` / base=`main` / draft / 0 评论 0 review）

| PR | 分支 @ head | 提交数 / 内容 | 关系 | 标注 |
| --- | --- | --- | --- | --- |
| #147 | `change/team-preset-hot-reload@e670382` | 3 docs 提交（propose，基于 `3c2d436`）；30 tasks 全未勾 | 用户所指 P3 主 PR；propose 自动草案，已被 #159 内容覆盖 | `[measured]` |
| #149 | `...-impl@b080fbc` | 2 提交（`c81ff28`、`b080fbc`），早期实现，基于 `7df16aa` | 早期实现链，被 #159 取代 | `[measured]` |
| #151 | `...-docs@e416ec9` | 3 提交（`f0f4c9a`、`0304486`、`e416ec9`），早期文档+实现 | 早期链，被 #159 取代 | `[measured]` |
| #152 | `...-propose-spec@fc8ab99` | 1 提交，propose 第一段 | 新堆叠链起点 | `[measured]` |
| #155 | `...-propose-design@aaf7500` | 2 提交（含 #152） | 中间支 | `[measured]` |
| #153 | `...-propose-uat@a672f7c` | 3 提交（含 #152/#155） | 中间支 | `[measured]` |
| #154 | `...-o1-config@be28980` | 4 提交（含 #153） | 中间支 | `[measured]` |
| #156 | `...-o1-bind@9bf35e5` | 5 提交（含 #154） | 中间支 | `[measured]` |
| #157 | `...-catalog@491ecff` | 6 提交（含 #156） | 中间支 | `[measured]` |
| #158 | `...-wiring@c5cbfce` | 7 提交（含 #157） | 中间支 | `[measured]` |
| #159 | `...-docs-v3@9fc16b5` | 9 提交（`7df16aa..9fc16b5`），最新完整树；24/30 tasks 勾选 | 最新/取代 #147/#149/#151 及中间支 | `[measured]` |

## B.4 计数与已清理对（供 18:00 决策）

- 全量 PR（含 closed/merged）200 条；其中 OPEN 的 `app/github-actions` + draft + base=`main` 共 **117** 条 `[measured]`。
- 117 条中：**11 条**属于 B.1 的同 head 重复对；其余 **106 条**为无同 head 对的 base=`main` 自动草案（含 P3 栈 11 条、`#148 team-model-tiering`、`#167 team-model-tiering-v2` 及 12-17～12-21 的历史自动草案；本次未逐条列出，若需要可另出全量 CSV）`[measured]`。
- 已关闭/已合并的同 head 重复对（无需再处理，仅作对照）：`#170/#173`、`#172/#174`、`#168/#171`、`#179/#180`、`#182/#175`、`#90/#97`、`#91/#96`、`#81/#86`、`#83/#85` `[measured]`。
- 相关但不属于同 head 重复：`#148`（`change/team-model-tiering@a2e8126`，bot draft base main）、`#167`（`change/team-model-tiering-v2@4ef3cd2`，bot draft base main）、`#193/#194`（ACP 路线）等 `[measured]`。

## B.5 B 结论

**ISSUES。** 清单已出：11 组同 head 重复对（其中 4 组对应已合并主 PR 的残留、1 组双 bot、1 组已被取代）、3 条被取代/重绑链、11 个 P3 自动草案栈；另有 106 个无同 head 对的 base=`main` 自动草案。本次未关闭、未改任何 PR，等 18:00 用户决定清理/关闭/保留策略。`[measured]` 清单；`[inferred]` 结论分级。

---

## 附：证据来源（可复核命令）

- PR 元数据：`gh pr view 147/149/151..159/169/187..209 --repo vincento666/mini-harness --json ...`；`gh pr list --state all --limit 200 --json ...`（2026-12-25 盘点）。
- 分支/树：`git fetch origin refs/heads/<branch>:refs/remotes/origin/<branch>`；`git show <ref>:<path>`；`git diff --stat <base> <head>`；`git log --oneline <base>..<head>`；`git merge-tree --write-tree --messages <refA> <refB>`。
- 任务计数：`git show origin/change/team-preset-hot-reload-docs-v3:openspec/changes/team-preset-hot-reload/tasks.md | grep -c '\[[ x]\]'` → 30。
- 未实测项：四道门禁、覆盖率、`mypy --strict`、`ruff`、`openspec validate --all --strict`、真实端点、UAT、变异；这些需要在目标分支/合并后树执行。
