# C-10 `agent-team-policy-and-roster` 独立 UAT（2026-12-21）

**结论：PASS**（U1–U7 七场全部通过；用户点名的五项全部有实测证据）。
另有 **5 项未验证**、**1 项流程偏差**、**2 条观察**，见文末三节；其中「变异只跑 seam 三文件」
与 `tasks.md` 4.4 Learning Gate 未勾选是归档/合并前的人裁项，不是 UAT 失败。

- **被测**：`change/agent-team-policy-and-roster` @ `668dccbd1745c104d19de6637d862de7497e82e8`
- **基线**：`65fd9d9`（零回归对比用）
- **执行者/判决者**：测试工程师（独立上下文，非实现者）；**未改仓库、未推送、未合并**
- **环境**：Python 3.13.5 / uv 0.12.5；`uv sync --frozen`；DeepSeek 真实端点经显式 `--proxy`
- **判据来源**：`openspec/changes/agent-team-policy-and-roster/specs/{subagent-delegation,config-layering,assistant-tools}/spec.md` + `docs/verification/agent-team-policy-and-roster-uat.md`

## 方法与独立性

1. 代码从远端取到 `668dccb` 后用 `git archive` 解到 `/tmp/uat-c10`，基线解到 `/tmp/uat-base`；
   工作区仓库只做了 `git fetch`（未切换分支、未写文件）。
2. **不复用开发者的测试当作判决**：另写一套驱动（`/tmp/uat-run/`），起**真实 `HostServer` +
   真实 HTTP 面**（`POST /sessions`、`POST /messages`、`GET /sessions`、`GET /health`、
   `DELETE /sessions/{id}`、`POST /commands`），只把 Provider 换成**按「本轮最后一条 user 消息」
   取脚本的可编程实现**——这样并发下也复现，且能精确制造重名、9 连派、同批竞态。
3. 零回归用**基线跑同一脚本再逐字比对**（只有随机 session id 不同）。
4. 真实端点另跑一遍（DeepSeek，`deepseek-chat`，`--proxy $HTTPS_PROXY`）。

## 门禁实测（我在 `668dccb` 干净树上独立跑）

| 门 | 命令 | 结果 |
| --- | --- | --- |
| 格式 | `ruff format --diff src tests` | exit 0（169 files already formatted） |
| 风格 | `ruff check src tests` | exit 0（All checks passed） |
| 类型 | `mypy --strict src` | exit 0（62 files，no issues） |
| 测试 | `coverage run -m pytest -q` | exit 0（**1647 passed, 29 skipped**，744.83 s） |
| 覆盖率 | `coverage report --fail-under=94` | exit 0（**TOTAL 94.33%**，9304 stmts / 528 miss） |

> 环境注意（与 C-10 无关）：本机 Python 3.13.5 下裸 `uv run` 会因
> `aiohttp>=3.14.5` 被 yank 而解析失败；`uv sync --frozen` / `uv run --frozen` 正常。

## 场次判决

| # | 场次 | 观察值（实测） | 判决 |
| --- | --- | --- | --- |
| 1 | U1 建成员与可见性 | `team_spawn(name="scout", preset="explorer")` → `OK`；`/sessions` 立刻出现成员条目 `status=running`、`depth=1`、`parent_session_id=Lead`、`turns=1`、`title` 取任务正文；`list_agents` 列出 `scout`（`running`）且 `max_members=8`；条目**恰十键**，无 `name/preset/roster_root` | PASS |
| 2 | U2 重名 | 第二次同名 → `TEAM_NAME_TAKEN`（内容「成员名字 scout 已经被占用」）；`sessions/` 文件集不变；成员 `status/last_seq`（idle/7）不变；活登记表里 `scout` 仅一条；`delegation.active` 1→1；成员子日志 sha256 不变 | PASS |
| 3 | U3 idle 与唤醒 | 轮收尾后 `status=idle`（**不是 `ended`**），子日志末条 `turn/end`；空等 2.5 s 状态与 `last_seq` 均不动；`send_message` 后 `turns=2`、状态回 `running` 再回 `idle`，消息落成 `user/message(source.kind=agent)` | PASS |
| 4 | U4 额度 | 同一批 9 次 `team_spawn`：前 8 个 `OK`、第 9 个 `ACTIVATION_LIMIT_REACHED`；`sessions/` 只多 8 份子日志；活登记表恰 8 条；`list_agents.max_members=8`、`len(agents)=8`；`MAX_MEMBERS is MAX_ACTIVE_SUBAGENTS == 8` | PASS |
| 5 | U5 停止与回收 | `team_stop("scout")` → `OK`，返回时成员已 `ended`、子日志末条 `session/end`、无 `running` 残留；再来一次 → `TEAM_TARGET_UNKNOWN`；`DELETE /sessions/{lead}` 后两个 idle 成员都 `ended`；宿主退出（`shutdown`）同样两个 `ended`、无孤儿 | PASS |
| 6 | U6 边界 | 计划模式下 `team_spawn` → `DENIED_BY_PLAN`、内容以「计划模式：」开头、无子日志、roster 空；`/plan off` 后正常建成；成员调 `team_spawn` → `DEPTH_EXCEEDED`、无孙日志；成员 `bash` → `DENIED_BY_APPROVAL`（审批门 UNAVAILABLE） | PASS |
| 7 | U7 零回归 | 未写 `[team]` 的宿主：工具表无任何 Team 工具；`subagent` 三条路径结果词 `OK / TOOL_ARGS_INVALID / DENIED_BY_PLAN`；与基线逐字比对——`health`、18 个工具名、三条 `tool/result` 文本、Lead/子会话事件类型序列、`/sessions` 条目键集**全部一致**（仅随机 session id 不同）；事件类型常量集 66 项与基线**零差异** | PASS |

补充：**同批同名竞态**（一个 AssistantTurn 里两个 `team_spawn(name="twin")`）→ `["OK","TEAM_NAME_TAKEN"]`，
只留一条活条目、只多一份子日志、`active=1`（查重与写入确实在同一次同步调用里）。

## 用户点名的五项

1. **重名**：`TEAM_NAME_TAKEN` 成立；无新子日志、无新条目、无「在跑但不在 roster」、额度不吞
   （`active` 1→1）；日志与 roster 一致（Lead 日志 1×`OK` + 1×`TEAM_NAME_TAKEN`，活登记表 1 条）。
   **真实端点复验同样通过**（见下），且同批竞态也通过。
2. **上限**：同批 8 个占满后第 9 个 `ACTIVATION_LIMIT_REACHED`，不产生条目与子日志；
   `list_agents.max_members == MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8`（同源常量，非字面量）；
   「7 个普通 subagent + 2 个成员」同批实测：7 个 `subagent` 全 `OK`、第 8 个（成员）成功、
   第 9 个（成员）被拒 → 两套入口共用同一份额度。
3. **生命周期**：`running → idle` 后不自动回收（空等 2.5 s / 3 s 两处，状态与日志均不动，无定时器）；
   `team_stop` 对 idle 与 **running** 成员都返回 `OK` 并收敛到 `ended`（running 那个子日志
   `session/end stop_reason=ABORTED`）；根收尾（`DELETE /sessions`，且成员**正在跑**）与宿主退出
   都带走全部成员、活登记表清空。
4. **读面**：`GET /sessions` 每一项**恰十键**（`session_id/title/status/workspace/created_at/
   last_seq/turns/parent_session_id/depth/parent_tool_call_id`），不出现 `name/preset/roster_root`；
   `GET /health` 的 `protocol=1`、`features=["delta","chunks"]`、`capabilities` 五个键不变。
5. **零变化**：见 U7；另外 Team 工具只在宿主装配了投递通道时出现（未开 `[team]` 时工具表里
   `team_spawn/team_stop/send_message/list_agents/wait_agent/interrupt_agent` 全不出现）。

## 真实端点那一半（DeepSeek，独立实跑）

`minihns host --http` 同一条 HTTP 面（我用自己的驱动起 `HostServer`，provider `deepseek`，
`--proxy $HTTPS_PROXY`，`deepseek-chat`），Lead `5039fd59…`，成员 `ddb8b658…`：

- 建成成员 → `running → idle`（`turns=1`，条目仍在）→ 十键、无 `name/preset` 键；
- `list_agents` 看到 `scout`（idle，轮次 1），`max_members=8`；
- **重名**第二次 `team_spawn(name="scout")` → `TEAM_NAME_TAKEN`，`sessions/` 文件集不变；
- `team_stop` → `OK`，成员 `ended`、无 `running` 残留、子日志末条 `session/end`；
- `protocol=1` / `features` 两项 / `capabilities` 五键。

8/8 项通过（`real-results.json`）。

## 未验证（明确未跑，不用推断冒充实测）

1. **真实端点上的额度**（第 9 个、7+2 共用额度）：真实模型不肯一次发 9 个工具调用，跑不动；
   mock 判据全过。
2. **真实端点上的回收路径**：`team_stop` 只对 idle 成员跑过；根收尾/宿主退出带走成员是 mock + 读代码。
3. **成员预算熔断**（`TEAM_BUDGET_EXCEEDED`）：属 C-08 判据链，开发者用 mock 判；我未独立复跑。
4. **变异测试未独立复跑**：见下「流程偏差」。
5. **计划模式的「真人批准后恢复」**：我用 `/plan off` 代替真人批准计划；场次只要求
   `DENIED_BY_PLAN` + 前缀 + 无子日志。

## 流程偏差（需人裁，不是 UAT 失败）

- `agent-team-policy-and-roster-mutation.md` 自陈：八个变异**只跑 seam 的三个判据文件（约 41 条）**，
  而不是纪律要求的**全量**（`AGENTS.md`「每个变异跑全量测试」）。八个变异都被杀死这点我用读代码
  与独立场景旁证（M1/M2 对应我的重名+竞态、M3 对应 8/9、M6 对应根收尾、M8 对应 idle 唤醒），
  但「全量」这一条**没有满足**。
- `tasks.md` 4.4（Learning Gate）仍未勾选：`docs/lessons.md` 收件箱 15/15、全文 260/260，
  按预算要先消化再入。归档条件因此尚不齐（4.2 由本报告补上）。

## 观察（不影响本 change 判决，供后续）

1. `stop_members` 只从**根会话句柄**的 `delegation.member_tasks` 里取任务来等；句柄不在时只发取消
   不等待。现网路径（`DELETE`/`shutdown`/根轮收尾）句柄都在，未触发；跨重启恢复成员的语义未定义。
2. `team_stop` / `interrupt_agent` 的可操作集合是「发送方名下的 roster」：**成员停不了队友**，
   只有 Lead 能停。与 C-10 判据不冲突（设计如此），但接入多 Lead 前要复核。

## 证据与复现

共享盘目录（`/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/c10-uat-independent-20261221/`）：

| 文件 | 内容 |
| --- | --- |
| `c10-uat-independent.md` | 本报告 |
| `mock-results.json` | 59 条判据（12 个 case，全 PASS） |
| `real-results.json` | 真实端点 8 条 |
| `regression-team-off.json` / `regression-baseline.json` | 零回归两侧产物（逐字比对用） |
| `gates.log` | 四道门禁原始输出 |
| `full-mock-run.log` | mock 全量 UAT 控制台输出 |
| `driver/` | 我写的驱动（harness + 5 个场景 + 真端点脚本） |
| `SHA256SUMS` | 以上文件的校验和 |

复现（在 `668dccb` 的解包树上）：

```bash
export UV_CACHE_DIR=$PWD/.tmp/uv-cache
uv sync --frozen
uv run --frozen ruff format --diff src tests
uv run --frozen ruff check src tests
uv run --frozen mypy --strict src
uv run --frozen coverage run -m pytest -q
uv run --frozen coverage report --fail-under=94 --show-missing
uv run --frozen python /tmp/uat-run/main.py          # mock 全量 UAT
DEEPSEEK_API_KEY=… HTTPS_PROXY=… uv run --frozen python /tmp/uat-run/real_endpoint.py
```

## 观察表（对应 `agent-team-policy-and-roster-uat.md` 的表）

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | 建成即 `running`、`depth=1`、父是 Lead；idle 后十键、无 `name/preset` | PASS |
| 2 | U2 | `TEAM_NAME_TAKEN`；无新子日志/条目，首个成员与额度均不变 | PASS |
| 3 | U3 | `idle` 非 `ended`；2.5 s 不回收；消息唤醒 `turns=2`；`team_stop` 到 `ended` | PASS |
| 4 | U4 | 8 个占满、第 9 个 `ACTIVATION_LIMIT_REACHED`；`max_members=8` 同源；7+2 共用额度 | PASS |
| 5 | U5 | `team_stop` OK/`TEAM_TARGET_UNKNOWN`；根收尾与宿主退出带走 idle 与 running 成员 | PASS |
| 6 | U6 | `DENIED_BY_PLAN`（「计划模式：」前缀、无子日志）；成员 `DEPTH_EXCEEDED`；审批门 `UNAVAILABLE` | PASS |
| 7 | U7 | 与基线逐字一致（工具名/结果文本/事件序列/读面键集/health） | PASS |
