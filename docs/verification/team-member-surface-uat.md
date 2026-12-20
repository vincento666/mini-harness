# team-member-surface（C-06）UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者：本文件的「场次」与「观察表」由独立代理在独立会话里跑并填，实现者只补证据指针与可达性分析。

**判据来源**：`openspec/changes/team-member-surface/specs/subagent-delegation/spec.md`（四条 ADDED Requirement）；基线为 C-06 的 apply 分支 `change/team-member-surface`（自 `cc33c62` 切出）。

**人专场次**：预计 0 个——本 change 是宿主数据面 + 委派面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 可达性（实现者补，实测口径）

C-06 只交付**派生函数与只读投影**，命名入口是 C-10 的 `team_spawn`。所以 propose 时写的五个场次里，有三个在本 change 的端点上**不可达**，不许把不可达读成「跑过了」：

| 场次 | 本 change 可达性 | 依据 |
| --- | --- | --- |
| U1 三态可观察 | **部分**：`running` → `ended` 可达；`idle` 端到端不可达 | 子会话是 one-shot，`turn/end` 之后同一段同步代码里立刻 `session/end`（`turn_loop.py:1981-1999` 之间没有 await），宿主摘条目后只剩索引的 `ended`。`idle` 的证据在函数级判据 |
| U2 读面十键不变 | **可达** | 无权要求命名入口 |
| U3 命名与查重 | **不可达** | 没有 `team_spawn`，模型侧无法产出带名字的成员；`name` 只由宿主回调之外的调用方传入 |
| U4 额度同源 | **部分**：第 9 个派发的拒绝可达；「成员计入同一份额度」只有代码层证据 | 同上：成员无法经端点产生 |
| U5 零回归 | **可达** | 不派成员即基线路径 |

**留给 C-10 的**：U1 的 `idle`、U3 全部、U4 的「7 普通 + 2 成员」场景。C-10 的 UAT 必须包含这三项，否则本 change 的三态与命名只有函数级证据。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-member-uat && mkdir -p /tmp/team-member-uat/sessions /tmp/team-member-uat/ws
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7813 \
  --provider mock --fixture <父轮派一个 subagent 的 fixture> \
  --session-dir /tmp/team-member-uat/sessions --workspace /tmp/team-member-uat/ws \
  --allow-auto-approval
```

`TOKEN` 即 `MINIHNS_HOST_TOKEN`；所有请求带 `Authorization: Bearer $TOKEN`。fixture 只需父轮声明一次 `subagent`（见 `tests/test_cli_subagent.py::_delegating_fixture` 的形状）——U3/U4 需要的「带名字成员 fixture」在 C-06 里不存在。

## 场次

### U1 · 三态可观察

派一个子会话，分别在「刚派发」「子日志出现 `turn/end` 之后」「`session/end` 之后」查条目。

看：`running` → `idle`（派生函数级；端到端 `idle` 在 C-10 之前不可达，记录里必须写明这一点）→ `ended`（活条目消失、索引里一条）。

### U2 · 读面十键不变

查 `GET /sessions` 与 `GET /sessions/{id}`。

看：每项键集合与基线逐项相同（基线是十键——C-03 的 `parent_tool_call_id` 已在，别再按九键数）；任何响应里没有成员名字段。

### U3 · 命名与查重

同根登记两个同名成员；跨根各登记一个同名成员。

看：同根第二个登记失败、第一个不受影响；跨根两个都成功；成员 `ended` 后同名可复用。（**C-06 端点不可达**，留 C-10。）

### U4 · 额度同源

并发派 8 个成员再派第 9 个；另跑一次「7 个普通 subagent + 2 个成员」。

看：`maxMembers == MAX_ACTIVE_SUBAGENTS == 8`；第 9 个返回 `ACTIVATION_LIMIT_REACHED`、无条目残留；两套入口共用同一额度。（成员那半**C-06 端点不可达**，留 C-10。）

### U5 · 零回归

不派成员，跑既有 `subagent` 三类路径。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 五键。

## 实现者自测指针（**不构成 UAT 判决**）

- U1 的 `running → ended` 与 U2、U5：`docs/verification/team-member-surface-real-endpoint.md`（真实 `deepseek` 端点，2026-12-21）。
- U1 的 `idle`、U3、U4 的代码层判据：`tests/test_subagent.py` 的 `test_member_status_reads_the_child_log_tail`、`test_a_duplicate_member_name_is_refused_within_one_roster`、`test_the_ninth_member_is_refused_without_an_entry`。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
