# `change/team-model-tiering-v2`（tip `4ef3cd2`）拆分方案

只读盘点，未建分支、未改工作区、未推送。比对基准：`git merge-base origin/exp/agent-team-0.1.5 4ef3cd2` =
`7df16aa`（浅克隆到 `/tmp/mh`，`git diff 7df16aa 4ef3cd2 --numstat` 实测 **32 文件 / +3659 −287**）。

---

## 0. 结论（先行）

1. **10 段做不到**——不是「勉强」，而是缺 1 段。`3659 / 400 = 9.15` 这个算术下界漏掉了两件事：
   ①**依赖粒度**：同文件只能分片串行（`config/assembly.py` 三片、`tools/subagent.py` 两片、
   `session/assembly.py`、三份 `test_team_presets.py` 片），测试片必须与源码同段或在其后；
   ②**单文件粒度**：`openspec/changes/team-preset-hot-reload/design.md` 420 行、
   `tests/test_team_presets.py` 335 行、`tests/test_team_model_tiering.py` 310 行都自带下限。
   实测可落地的最小是 **11 段（按新增行计）**；按「改动行 = 新增 + 删除」计是 **≥13 段**（见 §1.2）。
2. 那个 420 行文件是 `openspec/changes/team-preset-hot-reload/design.md`（**纯 markdown，无 import**）。
   §3 给两种拆法 + 窄豁免文案；拆开之后本方案的 P7/P10 才成立。
3. 十段之外必须记得：`4fe347f` 作为 base 时，`config/assembly.py`、`session/assembly.py`、
   `tools/subagent.py`、`tests/test_cli_subagent.py` 这四个文件在未来 base 上已各自漂移
   （+19/−1、+5/−0、+14/−9、+3/−2），本方案的行数会随 rebase 微调，且这四处是必然的冲突点。

---

## 1. 口径与实测基线

### 1.1 两种读法（需人裁，不是我能定的）

| 口径 | 总量 | 依据 | 本方案 |
| --- | --- | --- | --- |
| **A：新增行**（`+3659`） | 3659 → 10 段下界、实测 11 段 | 与「至少要 10 段」的推法一致 | 主表（§2） |
| **B：改动行 = 新增 + 删除**（`3946`） | 3946 → 平均 394.6/段，余量仅 54 行 | 团队规范 §13「≤ 400 改动行」的严格读法 | ≥13 段；本表 P1、P10 超限 |

两列的差别全在文档改写（`team-model-tiering/design.md` 147/71、`proposal.md` 89/45、
`team-model-tiering-uat.md` 227/36 等）与一次源码重构（`config/assembly.py` +309/−44）。

### 1.2 为什么 10 段不可行（measured + inferred）

- measured：把 41 个可切单元（按文件 / 函数 / hunk）做精确装箱，10×400 = 4000 对 3946，
  总余量 54 行（1.4%）；能做到 10 箱的解里，`test_team_presets.py` 的派生片（需
  `session/assembly.py` 的接线）与接线片被分到了互不相邻的两箱，**依赖顺序破**（派生的
  判据早于它依赖的装配）。
- inferred：按依赖顺序落箱，最少 11 段（口径 A）；口径 B 下我重排了两次，都落到 13 段。

---

## 2. 十一段表

行数写作「**新增 / 删除**」。分支名 `change/team-model-tiering-v2-pN`。

| 段 | 主题 | 包含文件（含切片范围） | 行数 | 依赖 | 独立编译 | 依据 |
| --- | --- | --- | --- | --- | --- | --- |
| **P1** | O1 类型 + 配置源与整表校验器 | `tools/subagent.py`（`TeamPresetEntry`/`TeamPresetTable`/`TeamPresetSource`、`DefaultSubagentPolicy.team_presets`/`snapshot_info`、`_prepare` 取快照与 entry 分支）<br>`config/assembly.py`（`_TEAM_KEYS`、`_preset_entries` 抽取、`_presets` 委托、`build_subagent_policy(team_presets=)`、`build_team_presets`）<br>`tests/test_team_presets.py` 行 1–135（helpers + 配置层 3 例） | 387 / 55 | 无 | **是** | `subagent.py` 新增段自足（`ComponentInfo`/`COMPONENT_VERSION` 基线已有）；`test_team_presets.py` 顶部 import 的 `TeamPresetTable`、`build_team_presets`、`build_subagent_policy(team_presets=)` 全在本段，不依赖 catalog |
| **P2** | O1 成员表目录与装配接线 | `config/assembly.py`（`TeamPresetCatalog` + `_stderr_event`）<br>`config/__init__.py`<br>`session/assembly.py`（catalog 构造 + 传参）<br>`tests/test_team_preset_catalog.py` | 371 / 1 | P1 | **是** | catalog 用到 `config_hash`（P1 已导）与 `load_config`；`config/__init__` 只导出 P1/P2 已存在的符号；catalog 判据只 import `TeamPresetCatalog`/`build_team_presets` |
| **P3** | O1 重载主判据 | `tests/test_team_preset_hot_reload.py`<br>`tests/test_team_preset_reload_candidates.py` 行 1–105（表头 + 前 3 例，后两份切片见 P5） | 354 / 0 | P1, P2 | **是** | 用例只经 `create_session`/`team_spawn` 观测；`_reload_lines` 等 helper 在同文件内，`test_team_preset_reload_candidates.py` 从它 import，故同段 |
| **P4** | D4 模型绑定（源 + 派生判据） | `provider/__init__.py`（`rebind_model`）、`provider/openai_compat.py`（`with_model`）<br>`config/assembly.py`（`_PRESET_KEYS` 加 `model`、`models_allowed`、mock 拒绝、`provider=` 形参）<br>`session/assembly.py`（`provider=provider_name` 两处）<br>`tools/subagent.py`（`_child_settings(model=)`、`endpoint` 替换、`rebind_model` 调用）<br>`tests/test_team_model_tiering.py` | 391 / 0 | P1–P3 | **是（不许再拆）** | `build_team_presets(provider=)` 与调用点必须同段，否则运行期 `TypeError`，不是编译期能抓的；`subagent.py` 的 `from mini_harness.provider import rebind_model` 与 provider 段同段（否则 F401/E402） |
| **P5** | O1 派生判据 + D4 配置判据 + CLI 回归 + 候选尾场次 | `tests/test_team_presets.py` 行 136–335（D4 6 例 + 派生 4 例）<br>`tests/test_team_preset_reload_candidates.py` 行 106–209（D4 1 例 + 授权 2 例）<br>`tests/test_cli_config.py`、`tests/test_cli_subagent.py` | 349 / 2 | P1–P4 | **是** | 这批判据引用 D4（`model` 解析、mock 拒绝）与授权冻结，全部依赖 P4；`test_cli_config.py` 的 3 例属 `[team.presets]` 形状 |
| **P6** | HR 提案骨架（文档） | `changes/team-preset-hot-reload/`：`proposal.md`、`tasks.md`、`specs/config-layering/spec.md`、`specs/subagent-delegation/spec.md` | 394 / 0 | 无 | 是（非代码） | 自带 deltas，`openspec validate team-preset-hot-reload --strict` 单段即可绿 |
| **P7** | HR design §1–5 + ADR + 上游影响面 | `design.md` 行 1–213（§1–5）、`docs/adr/0075-…md`、`agent-team-policy-and-roster/design.md`、`openspec/specs/config-layering/spec.md` | 245 / 18 | P6 | 是 | 实证：在 change 目录里额外放一个 md，`openspec validate … --strict` 仍绿（实测 `Change 'team-preset-hot-reload' is valid`） |
| **P8** | HR design §6–13 + policy spec delta | `design.md` 行 214–420（§6–13）、`agent-team-policy-and-roster/specs/config-layering/spec.md` | 221 / 12 | P7（同文件追加） | 是 | 同文件切成两 PR 追加，第二段必须 rebase 到第一段之后 |
| **P9** | D4 规格 delta + 提案 + 任务 | `team-model-tiering/`：`specs/config-layering/spec.md`、`specs/subagent-delegation/spec.md`、`proposal.md`、`tasks.md`、`docs/agent-team/03-decisions-and-risks.md` | 218 / 92 | 无（与 P1–P5 无编译依赖） | 是 | **顺序有硬约束**：`openspec validate` 对「只有 proposal、没有 delta」的 change 判红（实测 `Change must have at least one delta`），所以 delta 必须与本段同段 |
| **P10** | D4 design + tiering UAT 记录 | `team-model-tiering/design.md`、`docs/verification/team-model-tiering-uat.md` | 374 / 107 | P9 | 是 | — |
| **P11** | 其余验证记录 | `team-model-tiering-real-endpoint.md`、`team-model-tiering-mutation.md`、`team-preset-hot-reload-uat.md` | 355 / 36 | P3, P4（证据对应） | 是 | — |

合计校验：`387+371+354+391+349 = 1852`（源码与测试）+ `394+245+221+218+374+355 = 1807`（文档）
= **3659**，与 `+3659` 逐字相等；文件数上限 6（P5 含 2 份切片），远低于 20。

### 2.1 口径 B 下的两处超限

- **P1 = 442**（387 新增 + 55 删除）。解法只有把 `test_team_presets.py` 行 1–135（135 新增）挪走，
  但那段是 `subagent.py` 类型与校验器的唯一判据，挪走就掉覆盖率地板 → 实际要再拆一段（P1a 源码 /
  P1b 判据 + 借 P2 的目录片），这就是口径 B 至少 13 段的原因。
- **P10 = 481**（374 + 107）。解法：`team-model-tiering/design.md` 独立成段（218 改动），
  `tiering-uat.md`（263）并入 P11 → P11 = 618 仍超 → 再把 `hot-reload-uat.md`（105）单列。

建议按 **口径 A（新增行）** 执行并在 PR 模板里写明口径；这是 L1 决策项（要改判据的是团队规范 §13，不是本方案能自定的）。

---

## 3. 那个 420 行文件：`openspec/changes/team-preset-hot-reload/design.md`

先纠正形状假设：它不是源码，是**纯 markdown**（420 行全部是新增、零删除、无 import、无符号）。
所以「拆成两个文件」改的不是 import，而是**章节归属 + 6 处跨文件 §引用 + 两份文件之间的回指**。

### 3.1 方案 A：拆成两份（要「单文件也 ≤400」时用这个）

| 文件 | 章节（现文件行号） | 职责 | 行数 |
| --- | --- | --- | --- |
| `design.md`（保留） | 1–213：§1 目标与非目标、§2 不变式与术语、§3 形状、§4 机制、§5 并发与原子性 | **形状 + 机制**：表长什么样、谁在何时做什么、为什么交换是原子的 | 213 |
| `design-decisions.md`（新） | 214–420：§6 语义、§7 分叉与推荐、§8 seam 与测试策略、§9 已知代价、§10 ADR、§11 回滚、§12 DSH 对齐、§13 待拍板开放项 | **裁定 + 代价 + 证据面**：默认值/边界/错误、否决了哪些做法、怎么验、怎么退 | 207 |

拆分点选在 §5/§6 之间是唯一自然缝：§5 结尾是并发证明（依赖 §4 的交换点），§6 起全是取值与裁定。

需要改的引用点（逐处实测）：

| 位置 | 现在 | 改成 |
| --- | --- | --- |
| `design.md:4` | 「分叉处已按 §13 的裁定落定」 | `design-decisions.md §13` |
| `design.md:60` | 「见 §6.4 的迁移口径」 | `design-decisions.md §6.4` |
| `design.md:103` | 「见 §9」 | `design-decisions.md §9` |
| `design.md:105` | 「见 §12」 | `design-decisions.md §12` |
| `design.md:149` | 「见 §6.5」 | `design-decisions.md §6.5` |
| `design.md:414` | 「见 §10」 | `design-decisions.md §10` |
| `proposal.md:17` | 「见 design §13（O1–O8）」 | 「见 `design-decisions.md` §13」 |
| `proposal.md:88` | 「见 design §10」 | 「见 `design-decisions.md` §10」 |
| `proposal.md:135` | 「见 design §7」 | 「见 `design-decisions.md` §7」 |
| `proposal.md:139` | 「URL 见 design §12」 | 「URL 见 `design-decisions.md` §12」 |
| `tasks.md:25` | 「按 design §10」 | 「按 `design-decisions.md` §10」 |
| `tasks.md:33` | 「design §7」 | 「`design-decisions.md` §7」 |

`design-decisions.md` 头部加一行回指：`> 形状与机制见 design.md §1–§5；本文只写取值、分叉与代价。`
（`design.md:9` 的「见 §3.3」在文件内，保留不动；`proposal.md:131` 引的是 C-10 的
`agent-team-policy-and-roster/design.md §2.1`，与本文件无关，不动。）

工具影响（实测）：change 目录里多一个 md，`openspec validate team-preset-hot-reload --strict`
仍 `valid`；`openspec archive` 是整目录搬迁，不受影响。代价 = 12 处文案 + 今后「§」引用要带文件名。

### 3.2 方案 B：不拆文件，分两次 PR 追加同一文件（我更推荐）

P7 加 §1–5（213 行），P8 追加 §6–13（207 行）。零引用改动、零新文件、章节号连续；
代价是中间态的 `design.md` 里 §4/§5 指向 §6–13 的引用会短暂悬空——P7 那一版把 12 处引用先写成
「§X（本 change 后续 PR 补）」即可，P8 一次性改回。若只是为了让单 PR ≤400，这条比拆文件便宜。

### 3.3 方案 C：窄豁免申请文案（拆不动时用）

> **申请：`openspec/changes/team-preset-hot-reload/design.md` 单 PR 420 行，超出 400 行上限 5%，申请窄豁免。**
>
> **为什么不能拆**：该文件是 OpenSpec 一个 change 的单一 design 文档，`proposal.md`、`tasks.md`、
> `docs/adr/0075-…md` 与实现分支的 commit message 共 12 处按「§N」引用它的章节；拆成两份后这些
> 引用全部要带文件名，而 change 目录的归档是整目录搬迁、reviewer 的阅读路径是「proposal → design
> → tasks」，拆开会让同一段论证分布在两个文件里，反而增加跳转。它不是代码，没有 import / 符号
> 边界可依，也没有并发写者（同一 change 只有一支实现分支），拆分的收益只有「数字好看」。
>
> **风险**：①reviewer 一次要看 420 行纯文档（约 5% 超出，实测无第二个文件可与之配对——
> 与该 change 其余文档同段会到 500+ 行）；②若后续 change 继续长大，这个是先例。控制手段：
> 本 PR 只含该文件，`-propose-design` 分支单独评审，diff 一眼可读全文。
>
> **为什么不违反 ≤400 的本意**：该上限的目的是控审阅面与冲突面（团队规范 §13 的上下文是
> 「一个 change 只做一件事」+ 自动合并白名单的风险控制）。这份文件一次成文、无人并发修改、
> 不与任何代码同 PR，冲突面为 0；把 420 行拆成 213+207 只会制造 12 处跨文件引用和一次
> 「中间态文档不完整」的窗口。若必须守数字，请批方案 B（同一文件分两个 PR 追加），而不是拆文件。

---

## 4. 段序与并行

```
必修串行（同文件 / 同符号）
P1 ──► P2 ──► P3 ──► P4 ──► P5
 └ subagent.py 类型是 assembly.py import 的上游，P1 内两文件必须同段
                    └ catalog 依赖 P1 的 build_team_presets / config_hash
                                └ 重载判据依赖 catalog.snapshot()
                                            └ D4 改 build_team_presets 签名 + 调用点，必须同段
                                                        └ 剩余候选/CLI 判据依赖 D4

文档串行（同文件或 openspec 校验顺序）
P6 ──► P7 ──► P8      （同一 design.md 的两次追加）
P9 ──► P10 ──► P11    （delta 必须先于 proposal：否则 validate 判「No deltas found」）

可并行
P6/P7/P8  ∥  P1..P5      （文档不影响编译）
P9..P11   ∥  P1..P5      （同上）
P1 与 P9 可同时开；P2..P5 两两不可并行（assembly.py / test_team_presets.py 同文件）
```

同文件冲突点（这些段之间不能并行开工，只能按序 rebase）：
`config/assembly.py`（P1, P2, P4）、`tools/subagent.py`（P1, P4）、`session/assembly.py`（P2, P4）、
`tests/test_team_presets.py`（P1, P5）、`tests/test_team_preset_reload_candidates.py`（P3, P5）、
`team-preset-hot-reload/design.md`（P7, P8）。

并行上限：写任务单线程（规范 §4），所以 P1..P5 串行；可并行的只有「1 写 + 1 读/文档」，
即 P1 与 P6 或 P9 同时开。

---

## 5. 每段验收判据（可直接贴进 PR）

每段都先跑四道门禁；下面只列该段的**选择子**，避免每次全量。

```bash
# 口径统一的四道（AGENTS.md「命令」一节，三步不可拆）
uv run ruff format --diff src tests && uv run ruff check src tests && uv run mypy --strict src
uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine
uv run coverage report --fail-under=94 --show-missing
```

| 段 | 选择子 |
| --- | --- |
| P1 | `uv run pytest tests/test_team_presets.py -q -k "team_presets_table or bad_team_presets or no_team_presets"` |
| P2 | `uv run pytest tests/test_team_preset_catalog.py -q` |
| P3 | `uv run pytest tests/test_team_preset_hot_reload.py -q`；`uv run pytest tests/test_team_preset_reload_candidates.py -q -k "invalid_candidate or touch_without or missing_config"` |
| P4 | `uv run pytest tests/test_team_model_tiering.py -q` |
| P5 | `uv run pytest tests/test_team_presets.py -q -k "member or team_table_wins or model"`；`uv run pytest tests/test_team_preset_reload_candidates.py -q -k "mock_candidate or deleted_authorized or new_preset"`；`uv run pytest tests/test_cli_config.py tests/test_cli_subagent.py -q` |
| P6 | `openspec validate team-preset-hot-reload --strict` |
| P7 | `openspec validate team-preset-hot-reload --strict`；`openspec validate --all --strict` 无新增红（基线实测 **20 passed / 30 failed**，红项都是既有 spec） |
| P8 | 同 P7 |
| P9 | `openspec validate team-model-tiering --strict`（delta 与本段同段才绿） |
| P10 | `openspec validate team-model-tiering --strict`；`openspec validate --all --strict` 无新增红 |
| P11 | 同 P10 |

补充两条判据（本方案特有）：

- **P1/P2** 额外查一次「未用 import」：拆分时 `hashlib`/`json`/`sys`/`Callable`/`Path` 必须跟
  `TeamPresetCatalog` 走（P2），`load_config` 也跟 catalog 走，否则 P1 的 `ruff check` 报 F401。
- **P4** 额外查一次「签名与调用点同段」：`grep -n "provider=" src/mini_harness/config/assembly.py
  src/mini_harness/session/assembly.py` 两侧都要在本段 diff 里。

---

## 6. 留给上级的决策项

| # | 问题 | 选项 | 我的建议 |
| --- | --- | --- | --- |
| D-1 | 「≤400 行」按新增行还是改动行（含删除）算？ | A 新增行 → 11 段；B 含删除 → ≥13 段 | A（与「至少 10 段」的推法同源），但要在规范 §13 写死口径 |
| D-2 | 420 行 design.md 怎么处理？ | A 拆两文件（12 处引用）；B 同文件分两 PR；C 窄豁免 | B；A 作为退路；C 只在「必须 10 段内装下」时用 |
| D-3 | 十段要不要硬凑？ | 凑 → 必然出现「文档 + 代码」混装段，违反「一个 change 只做一件事」 | 不凑，报 11 段 |

证据标注：§1.1/§2 的行数与文件数 **measured**（`--numstat` 逐文件相加，合计与 `+3659−287` 对齐）；
§1.2 的「10 段不可行」「口径 B ≥13 段」 **inferred**（41 单元精确装箱 + 两轮重排，未做完备性证明）；
openspec 的三条行为（额外 md 不参与校验、specs-only 可绿、proposal-only 判红） **measured**（`/tmp` 内实跑）。
