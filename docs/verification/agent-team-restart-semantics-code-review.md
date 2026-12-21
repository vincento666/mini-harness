# agent-team-restart-semantics 代码审查（两轴）

**日期**：2026-12-22。**范围**：`git diff 7cf9069..e121807`（`src/mini_harness/session/host.py` 的注释、`tests/test_team_restart_semantics.py`、三份 spec delta、design、UAT / 变异 / 真实端点记录）。**基线**：`exp/agent-team-0.1.5@7b8e3eb`（本 change 已合入 exp；行号按 `7b8e3eb` 读）。两轴：Standards 与 Spec，口径照 `docs/process/devops-loop.md` §4。

**审查者**：独立验收会话（测试工程师 Agent，非实现者）。**未起独立子代理**，属同上下文自审，按 devops-loop §4.6 标注「未隔离」。

**裁决**：`PASS`（无 blocker / major；3 条 minor 记账，不改实现、不改判据也能归档）。**但 4.4 不勾**：4.4 的后半句是 `scripts/check-change.sh agent-team-restart-semantics` 通过，而它仍红在 UAT 观察表缺「原始证据」栏（见文末「复跑证据」），那不是两轴 review 能关的项。

## Standards

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| R1 | `host-api` delta 的第一句立了一条普遍原则「取消面 MUST NOT 与读面口径相反」，紧接的范围句又把已收尾**根**会话排除在外；而根会话的取消面实测仍是 `404`（design §6 第 1 条承认的缺口）。同一段里原则与范围互相拆台 | `openspec/changes/agent-team-restart-semantics/specs/host-api/spec.md:5`；缺口在 `openspec/changes/agent-team-restart-semantics/design.md:76` | minor | 记账：把原则句限定成「带父链的索引条目」，或把根会话那一格也写进同一段。本 change 的行为不受影响，但下一个人按第一句读会以为根会话也该 200 |

Standards 轴逐项核过、判为无问题：**改动面**（`git diff 7cf9069 e121807 -- src/` 只有 `host.py` 两处 docstring 追加，零语句改动，与 `tasks.md:27` 的「不改任何语句」一致）；**注释准确度**（`host.py:1775-1785` 说清「索引命中的已收尾成员走同一路径」「父链只作历史事实」「复活后是根」「与取消面 200 同口径」「禁止在此加父会话守卫」；`host.py:1807-1811` 说清「`assemble` 的 host 入口不接收父链字段，所以复活出来的是根」——两处与 `session/assembly.py` 的实际入参一致）；**单一真源**（「谁是我名下的成员」仍只有 `entry.roster_root` 一个谓词，本 change 没有第二处）；**错误语义**（零新增词，`404 SESSION_NOT_FOUND` / `409 WORKSPACE_MISSING` 沿用既有信封）；**范围控制**（`cli/host.py`、`_scan_session_index`、`ChildEntry`、`roster_of` 零改动，与 design §1 的边界一致）；**测试 harness**（`HostServer._application` + `aiohttp` `TestClient` 跑真实路由与中间件，`dispatch_call` 跑 Team 工具面，未自造装配；「重启」用新 `HostState` 复现真实进程重启的可见状态）。

## Spec

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| R2 | 「恢复前父链仍在读面」这条 Scenario 写的是 `GET /sessions/{member_id}`（详情端点），判据走的是 `GET /sessions`（列表端点）的条目 | Scenario：`openspec/changes/agent-team-restart-semantics/specs/session-resume/spec.md:12-15`；判据：`tests/test_team_restart_semantics.py:150-166`（`_entries` 读列表）。详情端点在恢复**前**的成员视图没有一条断言（`A3` 测的是硬杀成员的详情 404，不是已收尾成员的 200） | minor | 记账：两个端点同源于索引条目，行为大概率一致；但「两条不同端点同值」值得一行断言，免得哪天列表与详情分叉（`subagent-live-registration` 的 C1 就是同类漂移） |
| R3 | 「复活成根」**不是持久事实**：恢复本身零写盘，父链仍写在原始 `session/start` 里，所以**再重启一次**同一条目又回到 `depth == 1`、`status == "ended"` 的成员条目。规格只说「父链只作为历史事实保留在重装配之前的索引条目与日志里」，没写「再重启会回到成员视图」这条边界 | `openspec/changes/agent-team-restart-semantics/specs/session-resume/spec.md:5`；零写盘由 `tests/test_team_restart_semantics.py:256` 断言；索引重建读 `session/start` 的父链（`session/host.py:241-273`，design §2 #1）。本条是**读到**的证据（代码 + 判据的推论），未跑到 | minor | 记账：如果要把它写成判据，需加一场「恢复成根 → 再重启 → 条目回到 depth 1 / ended」；若判定为可接受，应在 design §6 的缺口清单里点名，而不是留给下一个人自己发现 |

Spec 轴其余逐条核过：三份 delta 共 4 条 Requirement / 10 个 Scenario，除 R2 外都有点名的判据——`A1` 十键 + 父链三键（`tests/test_team_restart_semantics.py:150-166`）、`A2` roster 空 / `list_agents` 空表但 `max_members == 8` / `send_message` = `TEAM_TARGET_UNKNOWN` / 成员日志逐字节不变（`:172-198`）、`A3` 硬杀不进索引且 `GET` / `cancel` / `resume` 全 404（`:204-226`）、`A4` 取消面 `200 {"cancelled": false}` + 零写入 + `/messages` 先 404 后 202 + 恢复后三键为 `null` + 不重建 Lead（`:232-301`）、`A6` 形状不漂移（`:307-327`）。**规格与实现不矛盾**：ADDED delta 描述的是 `7cf9069` 已存在的行为，本 change 用注释把「这是裁定不是巧合」写下来，并把人裁 A 案（`design.md:40-42`）与任务卡两处读法的裁决（`design.md:41-42`）摆出来，没有默默选一种。**不新增 ADR** 的理由（三条判据不同时成立）成立。

## 两轴结论

- **Standards**：注释准、边界明确、零行为改动，R1 是规定文字的自相矛盾而非实现问题。
- **Spec**：10 个 Scenario 里 9 个有直接判据，R2 / R3 是判据粒度与边界说明的欠账，都不是行为缺陷。**两轴判 `PASS`**；4.4 仍不勾的唯一原因是它捆着的 `check-change.sh` 红在 UAT 表格式（不属于两轴）。

## 复跑证据

- `UV_FROZEN=1 uv run --frozen pytest -q tests/test_team_restart_semantics.py` → 与另两支合跑 `27 passed in 24.84s`（2026-12-22，本基线）。只证明当前代码与既有判据绿，不证明真实端点或 UAT（真实端点见 `docs/verification/agent-team-restart-semantics-real-endpoint.md`）。
- `UV_FROZEN=1 scripts/check-change.sh agent-team-restart-semantics`：**红，且红项不在 4.4**——`UAT 缺「原始证据」栏：docs/verification/agent-team-restart-semantics-uat.md`（退出码 1）。`docs/verification/agent-team-restart-semantics-uat.md:18-19` 的观察表是「场 / 场景 / 操作 / 观察值（执行者填）/ 判决」五列，没有 ADR-0050 要求的「原始证据」列；命令与读数散在 `:55-68` 的「我跑过的命令」段里。**这不是两轴 review 的发现，也不由本次 4.4 补写**：修法是给观察表加「原始证据」列（或把第 4 列改名并补命令 / 退出码 / 产物路径），属 UAT 记录的格式修复，由父级决定谁改。第一次跑时该项被我 `tail` 截掉，复跑才看见——以本段为准。`docs/verification/agent-team-restart-semantics-uat.md:18-19` 的观察表是「场 / 场景 / 操作 / 观察值（执行者填）/ 判决」五列，没有 ADR-0050 要求的「原始证据」列；命令与读数散在 `:55-68` 的「我跑过的命令」段里。**这不是两轴 review 的发现，也不由本次 4.4 补写**：修法是给观察表加「原始证据」列（或把第 4 列改名并补命令 / 退出码 / 产物路径），属 UAT 记录的格式修复，由父级决定谁改。第一次跑时该项被我 `tail` 截掉，复跑才看见——以本段为准。
