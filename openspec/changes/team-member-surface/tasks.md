# team-member-surface：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：apply 已落到 `change/team-member-surface`（自 `cc33c62` 切出，未推送、未合 `main`）；1.x–3.x 全绿，4.1 / 4.2 有未达部分（见各自行）。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [x] 0.1 归档序对齐：C-03 `subagent-live-entry-shape` 已合入本基线（`cc33c62`），读面因此是**十键**（九键 + `parent_tool_call_id`）；1.1 的活登记仍未归档进主规格，所以本 change 的 delta 全是 `ADDED`。**判据按十键读**：proposal / spec 里的「九键」= 基线键集，本 change 一个不加、一个不改（A3 的可观察判据是「与改动前逐项相同」）。
- [x] 0.2 F1–F4 裁定落盘：设计 §6 记为「按推荐落定」，理由写在该节首段（四项都被 proposal 的 A1–A6 判据预设，实现期无新分叉）。

## 1. 成员条目与三态派生（seam ⑦ 委派 / ④ 日志）

- [x] 1.1 `ChildEntry` 加 `name` / `preset` / `roster_root`（判据：`test_a_member_entry_keeps_its_name_preset_and_roster_root`；`view()` 仍是十键、不含这三样）——提交 `f802144`（与 2.2 的查重同一函数，合并为一个红绿循环）
- [x] 1.2 `derive_member_status`：末条 `turn/end` → `idle`，其它 → `running`；按 `last_seq` 缓存（判据：`test_member_status_reads_the_child_log_tail`、`test_an_unreadable_child_log_reads_as_running`）——提交 `647deb8`
- [x] 1.3 `view().status` 改取派生值；无活条目走索引 `ended`（判据：`test_a_member_view_reports_running_then_idle_then_ended`）——提交 `2a939ca`

## 2. roster 与命名（seam ⑦）

- [x] 2.1 `roster_of(state, root)` 只读投影：`name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`（判据：`test_a_roster_projects_only_that_roots_live_members`，含「三份子日志逐字节不变」）——提交 `caae914`
- [x] 2.2 查重：同 `roster_root` 内重名登记返回 `False` 且不产生条目（判据：同上文件的 `test_a_duplicate_member_name_is_refused_within_one_roster`，含跨根独立）——实现随 1.1 的 `f802144`，判据随 `caae914`
- [x] 2.3 名字可复用：成员 `ended` 之后同名可再登记（判据：`test_a_member_name_is_reusable_after_it_ends`）——提交 `caae914`
- [x] 2.4 扁平：成员（`depth == 1`）不能成为 roster 根，`roster_of(member_id)` 返回空（判据：`test_a_roster_projects_only_that_roots_live_members` 末两行）——提交 `caae914`

## 3. 额度与冻结面（seam ⑦ / ⑥）

- [x] 3.1 `maxMembers` 引用 `MAX_ACTIVE_SUBAGENTS`（判据：`test_max_members_is_the_delegation_limit`；`MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8` 且策略默认额度就是它）——提交 `c5f0105`
- [x] 3.2 超限：第 9 个并发成员返回 `ACTIVATION_LIMIT_REACHED`、不产生条目、不留 `running` 残留（判据：`test_the_ninth_member_is_refused_without_an_entry`）——提交 `c5f0105`
- [x] 3.3 冻结面：`protocol=1`、`features` 两项、`capabilities` 五键、`GET /sessions` 十键、端点清单不新增路径、父 SSE 帧序列逐帧不变——既有判据零改动全绿（`tests/test_cli_host_protocol_surface.py`、`tests/test_cli_subagent.py` 18 passed），真实端点复测见 `docs/verification/team-member-surface-real-endpoint.md` R4 / R5
- [x] 3.4 普通 subagent 零回归：不取名时成功 / 失败 / 派发前失败三类 `tool/result` 与三段文本逐字不变——`tests/test_subagent.py` 57 条原有判据一行未改全绿；真实端点复测同上 R6

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/team-member-surface-real-endpoint.md`）——**部分达成**：真实 `deepseek` 端点下观察到子会话 `running → ended`、十键、`protocol=1`、`features` 两项、`capabilities` 五键；「根会话派两个**带名字**的成员 + 查 roster 三态」**不可达**，因为 C-06 没有 `team_spawn`（命名入口是 C-10），已转 C-10 的真实端点场次，未擅自把判据改小
- [ ] 4.2 UAT 验收（记录 `docs/verification/team-member-surface-uat.md`）——**未跑**：等独立代理执行与判决。可达性分析已补进该文件：U2 / U5 可达，U1 的 `idle`、U3、U4 的成员那一半要等 C-10
- [x] 4.3 变异测试一轮（记录 `docs/verification/team-member-surface-mutation.md`）：六个种子逐个改坏，全部被杀死，无存活变异；还原前 `git status` 为空
- [x] 4.4 Learning Gate：本轮教训见下「Learning Gate 收件箱」。**注**：`docs/lessons.md` 不在本任务书的改动白名单里，按纪律没有越界写入，暂存在本节等人或下一个 change 搬进收件箱
- [ ] 4.5 归档时 sync delta 进主规格：本 change 的 delta 进 `openspec/specs/subagent-delegation`，`openspec validate --all --strict` 全量重跑；不手改主规格假绿。**未做**：归档属 change 收尾，本任务只到 apply

## 验收证据（proposal 的 A1–A6）

| # | 判据 | 证据（可执行） | 结论 |
| --- | --- | --- | --- |
| A1 | 起跑即 `running`；`turn/end` 后 `idle`；`session/end` 后活条目消失、索引 `ended` | `tests/test_subagent.py::test_member_status_reads_the_child_log_tail`、`::test_a_member_view_reports_running_then_idle_then_ended`；真实端点的 `running → ended` 见 real-endpoint R1/R2 | PASS（`idle` 为函数级，端到端生产者是 C-10） |
| A2 | 派生是纯函数：同一前缀重算两次结果相同、`replay` 不因本 change 变化 | 同上用例的「日志逐字节不变」+ 两次调用同值；全量 `1582 passed` 含全部 replay 判据 | PASS |
| A3 | 读面键集逐项相同、名字不出现在任何响应 | `tests/test_cli_subagent.py::test_a_running_child_view_carries_the_entry_shape`（十键，未改）；`tests/test_subagent.py::test_a_member_entry_keeps_its_name_preset_and_roster_root`；真实端点 R4 | PASS |
| A4 | 重名登记被拒：第二个不产生条目、不影响第一个 | `tests/test_subagent.py::test_a_duplicate_member_name_is_refused_within_one_roster` | PASS |
| A5 | `maxMembers == MAX_ACTIVE_SUBAGENTS == 8`；第 9 个吃 `ACTIVATION_LIMIT_REACHED` 且无条目 | `tests/test_subagent.py::test_max_members_is_the_delegation_limit`、`::test_the_ninth_member_is_refused_without_an_entry` | PASS |
| A6 | 零回归：不登记成员时既有判据一行不改全绿；`protocol=1`、`features` 两项、`capabilities` 五键 | 四道门禁（见下「门禁实测」）+ `tests/test_cli_host_protocol_surface.py` + 真实端点 R5/R6 | PASS |

## 门禁实测（2026-12-21，`change/team-member-surface`）

| 项 | 结果 |
| --- | --- |
| `ruff format --diff src tests` / `ruff check src tests` | 退出 0 |
| `mypy --strict src` | 退出 0（61 文件） |
| `coverage run -m pytest` + `combine` + `report --fail-under=94.2` | 退出 0：**1582 passed / 29 skipped**，`TOTAL 94.24%`（8819 语句 / 508 未覆盖）；`session/host.py` 92.03%、`session/delegation.py` 100% |
| `npx -y @fission-ai/openspec@2.4.1 validate team-member-surface --strict` | Change 'team-member-surface' is valid（退出 0） |
| 真实端点 / 变异 | 见 §4.1 / §4.3 的两份记录 |

## Learning Gate 收件箱（本轮，待搬进 `docs/lessons.md`）

- **可执行**：「`view()` 现算派生状态」这类改法必须同时钉「查询不写日志」——否则「投影顺手 append」的变异存活。落地方式：本 change 在 `test_a_roster_projects_only_that_roots_live_members` 里用「日志逐字节不变」当判据；下一个做只读投影的 change 照抄这条断言形状。
- **可执行**：propose 写「端到端可观察」的验收前，先找它的生产者是否已存在。C-06 的 4.1 / U3 / U4 都假设了 C-10 的 `team_spawn`，落地时才发现不可达。落地方式：`tasks.md` 的收尾四项里，4.1 / 4.2 每行必须注明「该判据的生产者在哪个 change」。
- **判断**：`idle` 在 C-10 之前没有端到端生产者（one-shot 子会话的 `turn/end` 与 `session/end` 之间没有 await），所以任何「查 `/sessions` 看 idle」的验收都是不可达判据；提这类验收前先确认时间窗。
- **一次性**：本沙箱没有直连出口，真实端点必须显式 `--proxy "$HTTPS_PROXY"`（harness 不读环境代理是既有设计，不是缺陷）。
