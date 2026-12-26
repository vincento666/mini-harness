# agent-team-policy-and-roster（C-10）UAT 场次

**状态**：**PASS（2026-12-21）**——独立代理执行与判决（测试工程师，独立上下文，非实现者；未改仓库、未推送、未合并）。被测 `668dccbd1745c104d19de6637d862de7497e82e8`；报告与产物在共享盘 `/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/c10-uat-independent-20261221/`（`c10-uat-independent.md`，`SHA256SUMS` 全 OK）。
**判据来源**：`openspec/changes/agent-team-policy-and-roster/specs/{subagent-delegation,config-layering,assistant-tools}/spec.md`。
**前置**：C-06 / C-07 / C-08 已在同一基线；`[team] enabled = true` 且 `[subagent]` 里有 `allowed_presets`（成员 preset 复用这份白名单，不建 `[team.presets]`）。
**承接**：C-06 的 U1（`idle`）、U3（命名与查重）、U4（额度）三场在 C-06 的端点上不可达，**在本 change 补齐**；C-06 不重复跑。

## 人专场次

预计 0 个——本 change 是宿主数据面 + 工具面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-policy-uat && mkdir -p /tmp/team-policy-uat/sessions /tmp/team-policy-uat/ws
cat > /tmp/team-policy-uat/mini.config.toml <<'TOML'
[team]
enabled = true
[subagent]
allowed_presets = ["explorer", "implementer"]
[subagent.presets.explorer]
tools = ["read", "glob", "grep"]
[subagent.presets.implementer]
tools = ["read", "write", "edit", "bash"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7821 \
  --config /tmp/team-policy-uat/mini.config.toml \
  --provider mock --fixture <Lead 声明 team_spawn 的 fixture> \
  --session-dir /tmp/team-policy-uat/sessions --workspace /tmp/team-policy-uat/ws \
  --allow-auto-approval
```

所有请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`。真实端点那一半（provider `deepseek` + `--proxy`）走 `tasks.md` 4.1，不在本表。

## 场次

### U1 · 建成员与可见性

Lead 调 `team_spawn(name="scout", task="读 AGENTS.md 首段并复述", preset="explorer")`。

看：`GET /sessions` 立刻出现一条 `status=running`、`depth=1`、`parent_session_id` 是 Lead；`list_agents` 能按名字列出它；`GET /sessions` 每项仍是十键（不含 `name` / `preset`）。

### U2 · 重名（C-06 的 U3 接续）

再调一次同名 `scout`。

看：结果是 `TEAM_NAME_TAKEN`；`sessions/` 目录没有新增子日志；列表里 `scout` 仍只有一条，状态与 `last_seq` 不变。

### U3 · idle 与唤醒（C-06 的 U1 接续）

等成员的第一轮收尾（不派新消息）。

看：`status` 变 `idle`（**不是 `ended`**），条目仍在，子日志末条 `turn/end`；再 `send_message(to="scout", …)` 之后它回到 `running`、`turns` +1。

### U4 · 额度（C-06 的 U4 接续）

一个 Lead 连派 8 个成员，再派第 9 个；另跑一次「7 个普通 subagent + 2 个成员」。

看：第 9 个返回 `ACTIVATION_LIMIT_REACHED`、无条目残留；两套入口共用同一份额度（第 8 个成功、第 9 个被拒）。

### U5 · 停止与回收

`team_stop("scout")`；再对一个不存在的名字调一次；然后让一个带 2 个 `idle` 成员的 Lead 收尾。

看：第一次返回时 `scout` 已 `ended`、无 `running` 残留；第二次是 `TEAM_TARGET_UNKNOWN`；Lead 收尾后它的两个成员都 `ended`。

### U6 · 边界

在 plan 模式下调 `team_spawn`；再让一个成员在自己的轮里调 `team_spawn`。

看：前者 `DENIED_BY_PLAN` 且以「计划模式：」开头、无子日志；后者 `DEPTH_EXCEEDED`；成员审批门仍是 `UNAVAILABLE`。

### U7 · 零回归

不写 `[team]` 段起一次会话，跑既有普通 `subagent` 三类路径。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表没有新增 durable 类型。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | `team_spawn(name="scout", preset="explorer")` → `OK`；条目立刻 `running`、`depth=1`、父是 Lead、`turns=1`、`title` 取任务正文；`list_agents` 列出 `scout` 且 `max_members=8`；条目恰十键、无 `name/preset/roster_root` | PASS |
| 2 | U2 | 第二次同名 → `TEAM_NAME_TAKEN`；`sessions/` 文件集不变；首个成员 `status/last_seq` 与子日志 sha256 不变；活登记表仅一条；`delegation.active` 1→1 | PASS |
| 3 | U3 | 轮收尾后 `idle`（非 `ended`），末条 `turn/end`；空等 2.5 s 状态与 `last_seq` 不动；`send_message` 后 `turns=2`、回 `running` 再回 `idle`，消息落成 `user/message(source.kind=agent)`；`team_stop` 后 `ended` | PASS |
| 4 | U4 | 同批 9 次：前 8 个 `OK`、第 9 个 `ACTIVATION_LIMIT_REACHED`；只多 8 份子日志、活登记 8 条；`max_members == MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8`；7 个普通 subagent + 2 个成员同批：第 8 个成功、第 9 个被拒 | PASS |
| 5 | U5 | `team_stop` 返回时已 `ended`、末条 `session/end`、无 `running` 残留；重复 stop → `TEAM_TARGET_UNKNOWN`；`DELETE /sessions/{lead}` 与宿主退出都带走全部成员（running 成员 `session/end stop_reason=ABORTED`） | PASS |
| 6 | U6 | 计划模式下 `team_spawn` → `DENIED_BY_PLAN`、以「计划模式：」开头、无子日志、roster 空；`/plan off` 后正常；成员调 `team_spawn` → `DEPTH_EXCEEDED`、无孙日志；成员 `bash` → `DENIED_BY_APPROVAL` | PASS |
| 7 | U7 | 未开 `[team]` 的宿主工具表无任何 Team 工具；`subagent` 三路径 `OK / TOOL_ARGS_INVALID / DENIED_BY_PLAN`；与基线逐字比对（health、18 个工具名、三条结果文本、事件类型序列、`/sessions` 键集）全一致；事件类型常量集 66 项零差异 | PASS |

## 独立判决摘要（2026-12-21）

**结论：PASS**（U1–U7 七场全过；用户点名的「重名 / 上限 / 生命周期 / 读面 / 零变化」五项都有实测证据）。

- **独立性**：代码 `git archive` 到 `/tmp/uat-c10`，另写一套驱动（`driver/`）起真实 `HostServer` + HTTP 面，只把 Provider 换成按「本轮最后一条 user 消息」取脚本的实现；不复用开发者的测试当判决。零回归用基线跑同一脚本逐字比对。
- **补充竞态**：同一 `AssistantTurn` 里两个 `team_spawn(name="twin")` → `["OK","TEAM_NAME_TAKEN"]`，只留一条活条目、只多一份子日志、`active=1`。
- **门禁（独立跑，`668dccb` 干净树）**：ruff format / check exit 0；`mypy --strict` 62 files no issues；`pytest` **1647 passed / 29 skipped**；覆盖率 **94.33%**（`--fail-under=94`，9304 stmts / 528 miss）。
- **真实端点（DeepSeek，独立实跑）**：建成 → `running → idle`（`turns=1`）→ 十键、无 `name/preset`；`list_agents` 见 `scout`（idle，轮次 1，`max_members=8`）；重名 → `TEAM_NAME_TAKEN` 且文件集不变；`team_stop` → `ended` 无残留；`protocol=1` / `features` 两项 / `capabilities` 五键。8/8 通过（`real-results.json`）。
- **产物**：`c10-uat-independent.md`、`mock-results.json`（59 条判据 / 12 case 全 PASS）、`real-results.json`、`regression-{team-off,baseline}.json`、`gates.log`、`full-mock-run.log`、`driver/`、`SHA256SUMS`。

### 未验证（独立代理明确未跑，不用推断冒充实测）

1. 真实端点上的额度（第 9 个、7+2 共用额度）：真实模型不肯一次发 9 个工具调用；mock 判据全过。
2. 真实端点上的回收路径：`team_stop` 只对 idle 成员跑过；根收尾/宿主退出带走成员是 mock + 读代码。
3. 成员预算熔断（`TEAM_BUDGET_EXCEEDED`）：属 C-08 判据链，开发者用 mock 判，独立代理未复跑。
4. 变异测试：独立代理未复跑。
5. 计划模式的「真人批准后恢复」：用 `/plan off` 代替真人批准，场次只要求 `DENIED_BY_PLAN` + 前缀 + 无子日志。

### 流程偏差（本收口已处理）

- 原 `agent-team-policy-and-roster-mutation.md` 自陈八个变异只跑 seam 三个判据文件（约 41 条），不是纪律要求的全量。**2026-12-21 收口已补跑全量**：见同目录 `agent-team-policy-and-roster-mutation.md` 的「全量复跑」一节。
- `tasks.md` 4.2 / 4.4 / 4.5 已在本收口勾选。

### 观察（不影响判决，供后续）

1. `stop_members` 只从根会话句柄的 `delegation.member_tasks` 取任务来等；句柄不在时只发取消不等待。现网三条路径句柄都在；跨重启恢复成员的语义未定义。
2. `team_stop` / `interrupt_agent` 的可操作集合是「发送方名下的 roster」：成员停不了队友，只有 Lead 能停。设计如此，多 Lead 前要复核。

## Attention（交付前证据审计）

- **真实应用复现**：U1 / U2 / U3 / U5 的重名、idle、唤醒、`team_stop` 由独立代理在真实端点（DeepSeek）上复跑；U4 / U6 / U7 为 mock + 真实 `HostServer` HTTP 面。
- **跑到**：四道门禁（ruff / mypy / pytest 1647 passed / 覆盖率 94.33%）由独立代理在 `668dccb` 干净树重跑；本收口的全量变异由实现侧补跑（不是独立代理复跑，见下条）。
- **推到**：真实端点上的额度（第 9 个、7+2）、预算熔断、根收尾/宿主退出回收成员，均由 mock 判据 + 读代码支撑，未在真实端点复现。
- **读到**：`stop_members` 的句柄缺失路径、跨重启恢复成员语义只有代码阅读，没有判据。
- **偏差已收口**：原变异只跑 seam 三文件；2026-12-21 补跑全量（记录在同目录 mutation 文档），但仍是实现侧执行，独立代理未复跑。
- **结论**：证据等级足以支撑 UAT PASS 与本 change 合入 exp；**不支撑**「真实端点已覆盖全部边界」的说法。


