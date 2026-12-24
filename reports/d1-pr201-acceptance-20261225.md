# D1 独立验收报告 · PR #201（`change/d1-preset-double-read`）

- **验收人**：测试工程师（独立新会话，只读，未参与实现）
- **日期**：2026-12-25
- **对象**：vincento666/mini-harness PR #201（draft，OPEN）
  - base：`exp/agent-team-0.1.5@1140016`（`1140016381f041e7c2c1e4d78605bbfce1021a24`）
  - head：`8f1e203`（`8f1e20357588edac54964f799d3f010c758e3fda`）
  - 分支：`change/d1-preset-double-read`
  - 声明：5 文件 / +255 −31；实际 `git diff --numstat 1140016..8f1e203` 完全一致
  - 提交：`e0b0664`（实现 + ADR）、`8f1e203`（白名单判据收紧）
- **验收范围**：语义与边界、测试与门禁证据、偏离项、diff/分支完整性
- **只读声明**：未 merge、未 push、未修改 PR 分支代码；仅在 `/tmp` 临时 worktree 复跑与做变异实验，实验后已还原；验收结束时工作区保持干净。

---

## 结论（三态）：**ISSUES**

**功能语义、边界、测试与本地门禁全部 PASS；但规格与流程偏离未闭合，阻塞「D1 PASS / 可归档 / 可合入」。**

- 代码行为符合用户 02:00 裁决语义：v2 优先、v1 兼容并告警、同名冲突 v2 胜并告警、仅 v1 不造合并表、v1 独有 id 仍受 `[subagent] allowed_presets` 限制、告警只走 stderr、不写会话日志、不新增 durable 事件、`protocol` 仍 1。
- 本地四道门禁与 PR 自述逐项一致：ruff format / ruff check / `mypy --strict` 全绿；**1763 passed / 31 skipped**；`TOTAL 94.40%`；4 条变异经独立复跑全部被杀死。
- 阻塞项均为规格/流程面（非功能缺陷）：① `openspec` 规格与实现直接矛盾且未改写；② `src/mini_harness/session/assembly.py` 超出白名单；③ 未建 OpenSpec change、无 change-id 变异/UAT/真实端点/Learning Gate 记录；④ 三端 `gates` 因 draft 被 skip（CI 未验证），合入前须转 ready 并三端全绿。

---

## 1. 语义与边界核对（PASS）

| 核对项 | 结论 | 独立证据 |
|---|---|---|
| v2 `[team.presets]` 优先 | PASS | `build_team_presets` 先编译 v2，`_legacy_fallback(..., taken=tuple(tool_names))` 排除 v2 已有 id；单测 `test_a_preset_defined_in_both_tables_warns_and_the_new_table_wins` 断言 `catalog.snapshot().entries["explorer"].persona == "新表"`、`tools == ("read",)`；变异 M2（删 `preset_id not in taken`）被该测与 `test_a_broken_new_table_keeps_the_last_good_table` 杀死 |
| v1 `[subagent.presets]` 继续可用并标 deprecated | PASS | 仅 v1 时 `build_team_presets(None, legacy=...) is None`，stderr 一行 `config.preset_deprecated`（含全部 id 与 `replacement: "[team.presets]"`）；两表并存时 v1 独有 `legacy` 可派生成员，子日志 `session/start.preset == "legacy"`、`tools == ["read", "glob"]` |
| 同名冲突 v2 胜并告警 | PASS | 两表并存 CLI 退出码 0，stderr 出现 `{"event": "config.preset_conflict", "preset": "explorer", "winner": "[team.presets]", "shadowed": "[subagent.presets]"}`；变异 M3（删 conflict 告警）被单测与 seam ⑥ 黑盒杀死 |
| 仅 v1 时不造合并表 | PASS | 代码 `if raw is None: return None`（在 deprecated 告警之后）；单测 `test_a_legacy_only_config_still_warns_but_keeps_the_old_path` 断言 `table is None` 且只有 deprecated 告警；实测 CLI 仅 v1 配置退出码 0 |
| `allowed_presets` 限制合理且不扩大授权 | PASS | `_legacy_fallback` 只纳入 `preset_id in permitted`（`allowed_presets` 内）且不在 v2 的 id；`catalog.allowed = team_table.ids()` 因此 v1 缺口仍受白名单门；单测 `test_a_legacy_id_outside_allowed_presets_is_not_selectable` 断言 `invalid_args` / `未知的 preset：legacy` 且无子日志；变异 M1（删白名单过滤）被杀。注：`allowed_presets` 缺省时 fallback 为空，与 C-10 的 `allowed=()` 一致，未放宽 |
| 告警形态：stderr JSON | PASS | 实测两表并存 stderr 两行合法 JSON（deprecated + conflict）；另有一行既有 CLI 输出「工作区 …」（非 JSON，改动前既有行为） |
| 不写会话日志 | PASS | 实测仅 v1 与两表并存两种配置：`grep -c "config.preset" sessions/*.jsonl` 均为 `0`；会话日志事件类型集合与改动前一致 |
| 不新增 durable 事件 | PASS | diff 未触碰 `events` 词表；全量 `tests/test_event_vocabulary.py` 等通过；`config.preset_deprecated/conflict` 只在 `config/assembly.py` 与测试/ADR 出现 |
| `protocol` 仍 1 | PASS | `src/mini_harness/cli/host.py:91 PROTOCOL_VERSION = 1` 未改；全量 protocol 相关测试通过 |
| 热重载候选同尺合并、不重复告警 | PASS | `TeamPresetCatalog._candidate` 传 `legacy=values.get("subagent")`、`on_warning=None`；单测 `test_a_reload_keeps_the_legacy_fallback` 通过；独立脚本验证重载只记 `team.presets.reload`，无重复 deprecated/conflict |
| 边界：坏 v1 表两个入口同码同文案 | PASS | 单测 `test_a_bad_legacy_entry_fails_the_same_way_with_or_without_the_new_table` 通过 |
| 边界：`[subagent] allowed_presets` 写 v2 独有 id | 观察（非 D1 回归） | 实测退出码 2：`INVALID_ARGUMENT: allowed_presets 里有未定义的 preset：explorer`。这是 C-10 既有校验（`allowed_presets` 只对照 v1 `presets`），迁移期可能踩到；建议在 ADR-0078 Cost 或下个 spec delta 写明 |

---

## 2. 测试与门禁核对（本地复跑 PASS；CI gates 未跑）

环境说明：本沙箱直接 `uv run …` 会在依赖解析阶段失败（`aiohttp>=3.14.5` 因 `4.0.0a0` yanked 不可解），与 PR 无关（`pyproject.toml` / `uv.lock` 未改）；改用 `uv run --frozen`（与 CI `uv sync --frozen` 同锁）复跑，全部通过。

### 2.1 本地门禁原文

```text
$ cd /tmp/d1-verify && uv run --frozen ruff format --diff src tests
177 files already formatted
exit=0

$ uv run --frozen ruff check src tests
All checks passed!
exit=0

$ uv run --frozen mypy --strict src
Success: no issues found in 62 source files
exit=0

$ uv run --frozen coverage erase
$ uv run --frozen coverage run -m pytest -q
1763 passed, 31 skipped in 842.58s (0:14:02)
pytest_exit=0

$ uv run --frozen coverage combine
Combined 401 files, skipped 202
$ uv run --frozen coverage report --fail-under=94 --show-missing
TOTAL                                            9611    538  94.40%
src/mini_harness/config/assembly.py               325     14  95.69%
src/mini_harness/session/assembly.py              219      5  97.72%
cov_exit=0
```

与 dev 自述逐项一致：ruff/mypy 绿、**1763 passed / 31 skipped**、**coverage 94.40%**、`config/assembly.py 95.69%`。

### 2.2 变异复跑（4/4 被杀，独立复现）

在 `/tmp/d1-verify` 对 `src/mini_harness/config/assembly.py` 逐个改坏 → 跑 `tests/test_team_presets.py` + `tests/test_cli_config.py::test_the_legacy_preset_table_warns_on_stderr` → `git checkout` 还原：

| 变异 | 改法 | 变红的判据（原文） |
|---|---|---|
| M1 删白名单逐 id 过滤 | `_legacy_fallback` 去掉 `and preset_id in permitted` | `FAILED test_a_legacy_id_outside_allowed_presets_is_not_selectable - AssertionError: assert 'ok' == 'invalid_args'` |
| M2 v1 覆盖 v2 | `_legacy_fallback` 去掉 `and preset_id not in taken` | `FAILED test_a_preset_defined_in_both_tables_warns_and_the_new_table_wins - AssertionError: assert '旧表' == '新表'`；`FAILED test_a_broken_new_table_keeps_the_last_good_table - assert ['read', 'glob', 'grep'] == ['read']` |
| M3 删 conflict 告警 | 删除 conflict 告警循环 | `FAILED test_a_preset_defined_in_both_tables_warns_and_the_new_table_wins - assert [] == ['explorer']`；`FAILED test_cli_config.py::test_the_legacy_preset_table_warns_on_stderr - assert 'config.preset_conflict' in ...` |
| M4 删 deprecated 告警 | 删除 deprecated 告警块 | `FAILED test_a_legacy_only_config_still_warns_but_keeps_the_old_path - assert [] == ['config.preset_deprecated']`；`FAILED test_cli_config.py::test_the_legacy_preset_table_warns_on_stderr - assert 'config.preset_deprecated' in ...` |

还原后：`18 passed`，`git status --short` 为空。

### 2.3 CI run/job 核对

```text
$ gh pr checks 201
gates        skipping  0    .../runs/51649255446/job/159650883330
auto-pr      pass     10s   .../runs/51649221061/job/159650712655
key-check    pass      3s   .../runs/51649220899/job/159650712889
real-endpoint pass    18s   .../runs/51649220899/job/159650779244

$ gh api .../actions/runs/51649255446/jobs
gates completed skipped 2026-12-24T19:03:50Z 2026-12-24T19:03:42Z []
```

- `gates` 被 skip 的原因在 base 分支 `.github/workflows/gates.yml` 的 job 条件：
  `if: github.event_name != 'pull_request' || github.event.pull_request.draft == false`；本 PR 是 draft，因此**三端 gates 尚未产生任何 CI 证据**。
- 旁证：`desktop-package` 在旧提交 `e0b0664` 的 push run `51646796919` 为 failure，原因是 `打包与冒烟（macos-arm64-dmg）` cancelled（其余 job success），属桌面打包基础设施/取消，与 D1 改动无直接关系；head `8f1e203` 未再触发该 workflow。
- 合入前须转 ready_for_review 让三端 `gates`（ubuntu/windows/macos）实跑全绿。

---

## 3. 偏离项与阻塞判断 + 修复范围

| # | 偏离项 | 是否阻塞 D1 PASS | 修复范围 |
|---|---|---|---|
| 1 | `openspec/**` 未动，规格与实现矛盾：`openspec/changes/team-model-tiering/specs/config-layering/spec.md` 仍写「一旦写了新表，它就 MUST 是成员 preset 的唯一来源」且场景「旧表独有的 id 不被选中」；`subagent-delegation/spec.md` 也写「成员 preset 的唯一来源」 | **阻塞（规格面）** | 改写对应 delta：MODIFIED「成员 preset 来自部署的 Team 预设表」正文与场景——两表并存双读、v2 同名胜出、v1 独有 id 在 `allowed_presets` 内可派生、不在白名单仍 `TOOL_ARGS_INVALID`；补 deprecated/conflict 告警的 Requirement/Scenario（钉事件名与字段）；同步 `subagent-delegation` 中「唯一来源」措辞。ADR-0078 不能替代规格正文。改后跑 `openspec validate team-model-tiering --strict`（或新 change 名）并留输出 |
| 2 | `src/mini_harness/session/assembly.py` 增加 `legacy=layered.subagent`（+注释共 2 行），超出任务白名单 | **阻塞（契约面）** | 该行是功能必需（只有 session 装配层持有 `layered.subagent`，`build_team_presets` 无第二个入口；回退会让功能失效）。需把该文件补进任务白名单并留用户/负责人确认；若白名单不可扩，则按停点规则上报人裁，不要静默保留 |
| 3 | 未建 OpenSpec change（`change/d1-preset-double-read` 分支无 `openspec/changes/.../proposal|design|tasks`），无 `docs/verification/d1-*`：缺 change-id 变异记录、UAT 场次/观察表、真实端点记录、Learning Gate | **阻塞（收尾流程）** | 建立 change 目录（或把 D1 作为 `team-model-tiering` 的显式 P 段写进其 tasks）：补 proposal/design/tasks（tasks 末尾固定四项）；补 `docs/verification/d1-preset-double-read-mutation.md`（本次已独立复现 4/4 全杀，可记录复跑命令与结果）；补 `-uat.md`（独立代理跑判；本次验收可作为独立验证输入，但仍需按流程落表）；补 `-real-endpoint.md`（配置面改动如以 mock 黑盒覆盖，需写明理由与端点不涉及点）；Learning Gate 写 `NO-PROMOTION` 或收件箱条目 |
| 4 | 未跑 `openspec validate` | **部分阻塞（记录/基线）** | 本次实测：head 与 base 的 `openspec validate --all --strict` 结果逐项相同，均为 `23 passed, 30 failed (53 items)`、exit 1；`change/team-model-tiering` 本身为 `✓`。D1 未引入新失败，但仓库基线并非全绿（多为长 Requirement/占位 Purpose 的 strict 警告）；合入门禁要求全绿，需在 PR 记录受影响 change 的 validate 原文，并把基线 30 项失败作为项目级阻塞上报 |
| 5 | 三端 `gates` 因 draft 被 skip | **合入前阻塞（CI）** | PR 转 ready_for_review 后跑三端 `gates`（ubuntu/windows/macos）并确认全绿；当前只能提供本地复跑证据 |

---

## 4. 其他观察（非阻塞，建议顺手处理）

1. **冲突场景的端到端断言变弱**：旧测试 `test_the_new_table_wins_and_the_legacy_table_is_not_a_source` 曾断言子会话 `session/start` 的 `preset_persona == "新表"`、`tools == ["read"]`；新测试改为只断言 `catalog.snapshot().entries["explorer"]`。建议补回子会话派生断言（当前仅由 `test_a_broken_new_table_keeps_the_last_good_table` 间接覆盖 `tools == ["read"]`）。
2. **两条不变量缺少显式判据**：新告警「不写会话日志」与「`protocol` 仍 1」由全量既有测试与本次人工实测覆盖，但新增 CLI 测试未直接断言会话日志中不含 `config.preset_deprecated/conflict`。建议在 seam ⑥ 新测试里加两行断言锁住。
3. **覆盖缺口**：`config/assembly.py` 未覆盖行含 `_legacy_fallback` 的两个防御分支（313：`presets` 非 dict；316：`allowed_presets` 非 list）。这些坏形状随后会被 `build_subagent_policy` 以配置失败接住，风险低；如要抬覆盖可补一条。
4. **ADR 格式**：ADR-0078 编号紧接 0077、有 `status: accepted` frontmatter、含 Considered options/Cost，符合本仓近期风格；正文是长段落而非 ADR-FORMAT 的 1–3 句（0077 亦如此），不阻塞。
5. **迁移摩擦**：`[subagent] allowed_presets` 仍只对照 v1 `[subagent.presets]` 校验，写 v2 独有 id 会退出码 2（见 §1 表末行）。建议在 ADR-0078 的 Cost 或下一份 spec delta 写明「迁移窗口内 `allowed_presets` 的 id 必须仍在 v1 表中有定义」。
6. **stderr 噪声**：仅 v1 配置、甚至未启用 `[team]` 的会话每次装配都会打印一行 `config.preset_deprecated`（符合 ADR「每次装配」措辞），且 stderr 仍有既有非 JSON「工作区 …」行；依赖 stderr 全量 JSON 解析的下游需知悉。

---

## 5. 附录：分支与 diff 完整性证据

```text
$ git rev-parse refs/remotes/origin/pr-201-head refs/remotes/origin/exp/agent-team-0.1.5
8f1e20357588edac54964f799d3f010c758e3fda
1140016381f041e7c2c1e4d78605bbfce1021a24

$ git rev-list --parents -n 2 8f1e203
8f1e203... e0b0664...
e0b0664... 1140016...
（base 1140016 是 head 的祖先，2 个提交线性叠加）

$ gh api .../compare/1140016...8f1e203
status ahead ahead 2 behind 0 files 5 commits ['e0b0664', '8f1e203']

$ git diff --numstat 1140016..8f1e203
11  0   docs/adr/0078-preset-double-read-migration-window.md
97  13  src/mini_harness/config/assembly.py
2   0   src/mini_harness/session/assembly.py
28  0   tests/test_cli_config.py
117 18  tests/test_team_presets.py

$ gh api --paginate .../issues/201/timeline  （筛选 head_ref_force_pushed / force_pushed / base_ref_changed）
（无输出：无 force push、无 base 变更事件）
```

- diff 仅含 PR 声明的 5 个文件，行数 +255 −31 与 PR 元数据一致。
- base 指向 `exp/agent-team-0.1.5@1140016`，head 指向 `8f1e203`，与任务描述一致；`mergeable = MERGEABLE`，`mergeStateStatus = CLEAN`。
- PR 当前无评论、无 review。

---

## 6. 建议的放行路径（最小闭环）

1. 改写 `team-model-tiering` 的 `config-layering`（及 `subagent-delegation`）delta，补告警 Requirement/Scenario；跑并记录 `openspec validate <change> --strict`。
2. 把 `src/mini_harness/session/assembly.py` 补进白名单并留确认（或人裁）。
3. 补 change 目录与 `docs/verification/d1-preset-double-read-{mutation,uat,real-endpoint}.md`、Learning Gate 记录（变异可直接引用本次 4/4 复跑证据）。
4. PR 转 ready_for_review → 三端 `gates` 全绿 → 复验后给 PASS。
