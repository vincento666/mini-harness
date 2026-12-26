# agent-team-restart-semantics：design

## 1. 范围与分层

改动只落在两层：

- **宿主读面与恢复面**（`src/mini_harness/session/host.py`）：`resume_session` 的父会话语义**注释定案**（0 行行为改动）。
- **判据**（`tests/test_team_restart_semantics.py`，新）：经真实 host 应用（`HostServer._application` + aiohttp `TestClient`）跑 HTTP，经 `dispatch_call` 跑 Team 工具面。

`cli/host.py` 零改动（`_cancel_session` 的 200/202/404 口径一字不动）；`_scan_session_index`、`ChildEntry`、`roster_of`、`HostState` 零改动；`tools/**`、`loop/**`、`config/**`、`events/**`、`components.py` 零改动；`protocol` 仍 `1`。

## 2. 现状（measured，均在 `7cf9069` 读代码 + 跑探针核过）

| # | 事实 | 赋值点 |
|---|---|---|
| 1 | 索引只收尾部闭合日志，并把成员按 `status="ended"` 收进索引，保留 `parent_session_id` / `depth` / `parent_tool_call_id` | `session/host.py:241-273` |
| 2 | 活登记表 `HostState.children`、`inboxes` 只在内存，重启即空 | `session/host.py:1100-1106` |
| 3 | 取消面：索引里带 `parent_session_id` 的已收尾会话 → `200 {"cancelled": false}`；索引里没有 → `404` | `cli/host.py:911-915` |
| 4 | 恢复面：索引命中即 `_reassemble_session`，**没有父会话守卫**；`assemble` 的 host 入口不接收父链字段，因此复活出来的是 `depth=0`、父链三键 `null` 的根会话 | `session/host.py:1776-1778`、`:1852-1864`；`session/assembly.py` 无父链字段 |
| 5 | 探针实测（成员收尾 → 新 `HostState`）：`resume_session` 返回 idle 句柄，`view()` 为 `{"status":"idle","parent_session_id":null,"depth":0,"parent_tool_call_id":null}`；`list_agents` = `{"agents":[],"max_members":8}`；`send_message(to="scout")` = `TEAM_TARGET_UNKNOWN` | 探针 `/tmp/probe_restart.py`（一次性，不入库） |

**结论**：A 案要的行为**已经存在**，缺的是「这是裁定而不是巧合」的那句话与把它钉住的判据。因此写侧是注释（约 8 行）+ 规格 + 测试，行为零改动。

## 3. 语义：形状、默认值、边界、错误

### 3.1 重启后成员是什么

| 面 | 值 |
|---|---|
| `GET /sessions` / `GET /sessions/{id}` | 一条 `status="ended"`、十键与根条目**完全相同**、父链三键保留的条目 |
| 根会话的 roster 查询（`roster_of` / `list_agents`） | **为空**（roster 只认活表；读面十键里没有 roster 字段） |
| `list_agents` | `{"agents": [], "max_members": 8}`（`max_members` = `MAX_MEMBERS`） |
| `send_message(to=<旧成员名或旧成员 id>)` | `TEAM_TARGET_UNKNOWN` |
| `POST /cancel`（成员） | `200 {"cancelled": false}` |
| `POST /resume`（成员） | `200`，返回 `status="idle"`、`depth=0`、父链三键 `null` 的**根会话**视图 |
| 日志 | 一条不改（恢复本身零写盘，与既有「重装配零写盘」同口径） |

### 3.2 两处口径裁决（读法摆出来，别默默选）

1. **A 案 vs B 案**：人裁 A（允许恢复成根会话）。理由：B 案要新错误码或复用词并承担语义矛盾，属 L3；A 案复用既有行为，当场可写判据。
2. **任务卡 A4 括号里的「`parent_session_id` 仍在读面」**：实测有两种读法——(a) 指**重装配前**的索引条目保留父链；(b) 指重装配**之后**的活句柄也保留父链。实测是 (a)：重装配后是根会话，父链三键为 `null`（§2 #4/#5）。本 change 取 (a)，因为「父链只作历史事实」+「把他当根」两句话合起来只能是这个意思；取 (b) 会让 `parent_session_id` 非空而 `depth=0`，壳按 `depth` 判只读、按 `parent_session_id` 判归属时会打架。判据同时钉两段：重装配前的索引条目有父链，重装配后的视图没有。
3. **任务卡 A4 写的「`POST /messages` 返回 200」**：实测是 **404**（无活句柄），先 `/resume` 之后才 `202`。`/messages` 只认活句柄是既有规格（`host-api`「取消只结束当前轮」同段落的活会话口径），本 change **不改它**，判据按实测写：404（未恢复）→ 202（恢复后）。改成自动恢复会动 `cli/host.py`，超出 A 案白名单。

### 3.3 默认值与边界

- 成员与根共用同一套索引与同一套重装配代码，**没有成员专用的分支或默认值**；本 change 不新增开关、常量或配置项。
- 硬杀（末条不是 `session/end`）：不进索引 → `GET` 与 `cancel` 都是 `404 SESSION_NOT_FOUND`；与既有尾部闭合口径一致，缺口留给 CLI `--resume`。
- 复活后的会话是根：没有 Lead、不在任何 roster 里、不能再给旧队友发消息；它可以继续跑自己的轮（受它自己的 `session/start` 设置约束）。

### 3.4 错误语义

零新增。`404 SESSION_NOT_FOUND`（索引里不存在）与 `409 WORKSPACE_MISSING`（工作区目录被删）沿用既有词与既有信封；不新增 `SESSION_IS_MEMBER` 之类的词。

## 4. 接线点（文件:行，基线 `exp/agent-team-0.1.5@7cf9069`）

| 文件 | 位置 | 改动 |
|---|---|---|
| `src/mini_harness/session/host.py` | `:1755-1778` `resume_session` | 在两处返回前加注释：索引命中的已收尾成员允许重装配；父链只作历史事实；复活后是根；与取消面 200 同口径；禁止在此加父会话守卫（需新错误码，属 L3）。**0 行行为改动** |
| `src/mini_harness/session/host.py` | `:1781-1871` `_reassemble_session` | 同上，在 `assemble(...)` 调用处补一句「host 入口不接收父链字段，所以复活出来的是根」 |
| `tests/test_team_restart_semantics.py` | 新 | A1–A4 与 A6 五组判据（A5 是门禁，不单立用例） |
| `openspec/changes/agent-team-restart-semantics/specs/**` | 新 | `session-resume` / `subagent-delegation` / `host-api` 三份 ADDED delta |
| `docs/verification/agent-team-restart-semantics-*.md` | 新 | UAT 骨架、变异、真实端点、Learning Gate 证据 |

## 5. seam 与测试策略

不新增缝：

- **seam ⑥（宿主 HTTP 面，既有宿主测试面）**：用 `HostServer._application` + `aiohttp.test_utils.TestClient` 跑真实路由与真实中间件（与 `tests/test_host_heartbeat.py` 同手法），钉状态码与 JSON 体。不写 CLI 子进程黑盒：本 change 没有新 CLI 行为。
- **seam ⑦（委派与目标）**：`team_spawn` / `team_stop` / `list_agents` / `send_message` 经 `dispatch_call` 直跑，钉结果词与 `meta`。
- **日志面（seam ④ 的既有工具）**：`read_events` 读成员日志，构造硬杀（截掉末条 `session/end`）并核对事件类型都在词表内。

**重启的模拟**：新建一个 `HostState(defaults=<同一 AssemblyRequest>)` —— 它只从磁盘重扫索引，活表、inbox、句柄全空，与真实进程重启的可见状态一致；不需要起第二份测试数据。

## 6. 已知缺口与不做的事

1. **已收尾根会话的取消面仍 404**：索引里有、但没有父链，`_cancel_session` 落到最后的 404。与成员的 200 不同口径；本 change 不动、也不写判据冻结它（那是另一个待裁的口径，属后续件）。
2. **硬杀成员重启后完全不可见**（ADR-0071 已承认的代价）。
3. **roster / Inbox 不持久化**（ADR-0071 / ADR-0072）：复活成员没有 Lead，旧队友也找不到它。
4. **`/messages` 不做隐式恢复**：跨重启必须先 `/resume`。
5. **不做冷恢复、不引入 `subagent/descriptor`**（BL-13，需 L3 + 协议 +1）。

## 7. 判据的坏法清单（每个 Scenario 先列「怎么把它做坏」）

| 坏法 | 被哪条判据钉住 |
|---|---|
| 手写索引条目、多加一个键（如 `name` / `preset`） | A1 的「键集合与根条目完全相同」 |
| 索引丢父链（`parent_session_id` 回落 `null`） | A1 的父链三键断言 |
| 重启后从日志重建 roster / Inbox（幽灵成员） | A2 的 `roster_of == []` 与 `list_agents == []` |
| 把 `max_members` 也一并清零 | A2 的 `max_members == 8` |
| 对旧成员名「宽容地」投递成功 | A2 的 `TEAM_TARGET_UNKNOWN` |
| 在 `resume_session` 里加父会话守卫、把成员恢复改成 404/409 | A4 恢复面（`POST /resume` 必须 200 且视图是根） |
| 取消面把成员当未知会话回 404 | A4 取消面（同时断言 `status == 200` 与 `body == {"cancelled": false}`） |
| 放宽 `_scan_session_index` 的尾部闭合口径，让硬杀日志也进索引 | A3 的「不在列表、`GET` 404、`cancel` 404」 |
| 复活后父链跟着进活句柄（`parent_session_id` 非空而 `depth=0`） | A4 恢复面的三键为 `null` |
| 顺手改读面十键或加 `capabilities.agent_team` | A6 |

## 8. 规模估算与切段

| 文件 | 估算改动行 |
|---|---|
| `openspec/changes/agent-team-restart-semantics/{proposal,design,tasks,verification-contract}.md` | ~210 |
| `openspec/changes/agent-team-restart-semantics/specs/**`（三份 delta） | ~70 |
| `src/mini_harness/session/host.py`（注释） | +8 |
| `tests/test_team_restart_semantics.py` | ~240 |
| `docs/verification/agent-team-restart-semantics-{uat,mutation,real-endpoint}.md` | ~120 |

合计约 650 行，但**代码与测试合计约 250 行**，在「单 PR ≤400 改动行且 ≤20 文件」之内（文档不计入代码体积；文件数 9）。若测试膨胀越过 400 行，按语义切两段：

1. **S1（读面与 roster）**：A1 / A2 / A6；
2. **S2（恢复面、取消面与硬杀）**：A3 / A4。

顺序不可对调：S2 的判据要在 S1 建好的重启夹具上跑。

## 9. 与既有规格的关系

- `openspec/specs/session-resume/spec.md`：**ADDED**「重启后成员按历史事实重装配为根会话」——`--resume` 的既有 Requirement 只说「已结束会话」，成员属于它的外延，本 change 把成员那一格写清。
- `openspec/specs/subagent-delegation/spec.md`：**ADDED**「重启后 roster 只认活表」——既有四条 Team Requirement 全在讲进程内行为，没有一条写重启后的可见性。
- `openspec/specs/host-api/spec.md`：**ADDED**「已收尾成员的取消面是 200 `cancelled:false`」——`_cancel_session` 的这条分支至今只在代码里，没有规格。
- `openspec/specs/event-log`、`session`、`fences`、`file-tools`、`web-shell` 均**不改**：本 change 不新增事件、不改读面键、不碰壳。
- **不新增 ADR**：三条判据（难回退 / 无上下文会困惑 / 真实取舍）不同时成立——改动是一句注释，回退就是删注释；取舍（A vs B）已由人裁并写进规格；机制本身由 ADR-0071 / ADR-0072 承载。
