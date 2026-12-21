# shell-agent-team-mvp：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/agent-team-c09-dsh-parity@6deba49`；apply 基线是 C-04 + C-10 合入后的分支头。

## 1. 目标与非目标

**目标**：让 Web 壳上「有一个团队」这件事可见、可点开、可停——数据全部来自宿主已有真相（十键条目、C-06 roster 投影、C-05 回执、C-08 的 `stop_reason` 词表），壳不新增状态语义。

**非目标**：可操作的任务账本（D5 A 案）、验收徽章（Phase 3 另一件）、人→成员对话、审批上抛、模型选择入口、成员 resume/delete。

## 2. 形状

### 2.1 端点（读数，只读）

```http
GET /sessions/{id}/team        # id 必须是根会话；未知 id → 404 SESSION_NOT_FOUND
200 {"max_members": 8,
     "members": [
       { ...十键条目原样...,
         "member": {"name": "scout", "session_id": "…", "status": "running",
                    "preset": "explorer", "last_seq": 42, "started_at": "2026-12-21T…"} }
     ]}
```

- 每行 = **十键条目原样**（`session_id` / `title` / `status` / `workspace` / `created_at` / `last_seq` / `turns` / `parent_session_id` / `depth` / `parent_tool_call_id`）+ 一个 `member` 子对象。
- `member` 的六个字段名**逐字复用** C-06 的 `MemberView`，不改名、不合并、不新增。
- 传一个 `depth > 0` 的会话 id → `members` 是空数组（C-06 的扁平 roster 语义：成员不能成为 roster 根），不报错。
- 根会话没开 Team → 端点仍 200，`members` 空、`max_members` 仍是 8（上限是常量，不是开关）。

### 2.2 能力声明

```json
{"protocol": 1, "features": ["delta", "chunks"],
 "capabilities": {"…既有五键…": "…", "agent_team": true}}
```

`agent_team` 是布尔加法键：壳在 `GET /health` 里读不到它时 **MUST NOT** 请求 `/team`、MUST NOT 渲染 Team 形态。`protocol` 与 `features` 一字不动。

### 2.3 取消（复用，不新造）

`POST /sessions/{id}/cancel` 的解析顺序从「只认 `state.sessions`」扩为「`state.sessions` → `state.children`」：命中活条目就调既有的 `cancel_child`（`session/host.py:338-348`），返回 200 与既有响应形状；根会话那条路径逐字段不变。壳的停止按钮打的就是这一个端点。

### 2.4 壳的落点

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `shell/src/core/team.ts` | 不存在 | 新增：`memberRowsFrom()`（十键 + `member` → 面板行）、`cardStateOf()`（三级派生，见 §4.2）、`capabilityOn()` |
| `shell/src/runtime/` | 已有 HTTP 客户端 | 新增两个只读请求（`/health` 读能力、`/sessions/{id}/team`），MUST NOT 在 core 里发请求 |
| `shell/src/stores/app.ts` | 已有 `sessions` / `selectSession` | 新增 team roster selector 与「停止成员」意图转发 |
| `shell/src/components/TeamPanel.tsx` | 不存在 | 新增：面板 + 轻任务板 + 打开成员 + 停止按钮 |
| `shell/src/components/SessionHeader.tsx` | 已有会话头 | 加 Team 标识（启用 Team 的根会话），MUST NOT 改既有字段与 `data-testid` |

## 3. 机制（谁在何时做什么）

1. 壳启动/切会话时读 `GET /health`；`capabilities.agent_team` 为真才启用 Team 形态。
2. 打开一个根会话：并行读 `GET /api/sessions`（十键条目）与 `GET /api/sessions/{root}/team`（roster）；**不轮询**。
3. 需要刷新时只有三个触发点：切到该会话、该根会话的 `turn/end` 到达、人的显式刷新（点开面板）。壳 MUST NOT 用定时器推成员状态。
4. 点成员：`running` / `idle` 走 C-04 的 `/events?snapshot=1` 只读直播；`ended` 走 `/history/events?from=0`。
5. 点停止：`POST /api/sessions/{member_id}/cancel` → 收到 `stream/end` 或列表刷新后该行变 `ended`。
6. 卡片终态：父会话自己的 durable 投影里已经有那条 `subagent` 的 `tool/result.subagent`（C-05 八键），壳直接读它，不另存。

## 4. 语义

### 4.1 面板字段来源

| 字段 | 来源 | 缺失时 |
| --- | --- | --- |
| 名字、preset | `/team` 的 `member` | 不渲染该行（匿名成员不存在） |
| 状态 | `/team` 的 `member.status`（C-06 派生） | — |
| 最近活动 | `member.last_seq` + `started_at` | 显示 `—` |
| 生效模型 | 成员日志的 `model/request`（打开成员后由既有会话头显示） | 显示 `—` |
| 终态/原因 | 父日志 `tool/result.subagent.status` / `stop_reason` | 未结束就没这一栏 |

### 4.2 卡片状态派生（三级，唯一算法）

1. 宿主活条目 `running` / `idle` → 原样显示（「运行中」/「空闲」）。
2. 活条目已消失（`ended`）+ 父日志有回执 → 用回执 `status`（`completed` / `blocked` / `needs_decision` / `failed` / `cancelled`）。
3. 回执缺失或 `status` 不认识 → 落 `stop_reason`：词表内的按既有 `STOP_LABEL` 显示（`TEAM_BUDGET_EXCEEDED` → 「团队预算超限」，C-08 已加）；**词表外 MUST 显示「未识别结束原因」，MUST NOT 显示「已完成」**。

### 4.3 空态与回退

- 根会话没开 Team：不渲染面板，界面与既有无 Team 形态逐像素同构。
- 宿主版本旧（`/team` 404 或没有 `agent_team`）：不渲染面板、不报错、不重试。
- 空 roster：面板显示「还没有成员」一行，MUST NOT 显示加载占位或伪造行。
- 未知帧、未知 `stop_reason`：沿用壳既有约定（忽略未知帧、未识别词显式显示），MUST NOT 崩。

### 4.4 只读边界

- 打开成员 MUST NOT 触发 `POST /resume`、`POST /messages`、`DELETE`。
- 停止 MUST 只打 `POST /cancel`；壳 MUST NOT 直接调 `interrupt_agent`（那是模型工具）。
- 壳 MUST NOT 推断子会话 id、MUST NOT 从工具事件重建 roster。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| H1 | ⑥ CLI 黑盒 | `/team` 每行 = 十键 + `member` 六字段；`GET /sessions` 十键不变；`depth>0` 的 id 返回空数组 | `tests/test_cli_host_protocol_surface.py` |
| H2 | ⑥ CLI 黑盒 | `capabilities.agent_team` 存在且为 `true`；`protocol=1`、`features` 两项 | 同上 |
| H3 | ⑥ CLI 黑盒 | 子会话 `POST /cancel` → 200 且子日志以 `aborted` 收尾；根会话 cancel 的响应与帧序列不变 | `tests/test_cli_subagent.py` |
| S1 | 壳 core | `memberRowsFrom()` 对十键 + `member` 的输入产出面板行；缺 `member` 的行被丢弃 | `shell/tests/core/team.test.ts` |
| S2 | 壳 core | `cardStateOf()` 三级派生；`TEAM_BUDGET_EXCEEDED` → 失败态；未知词 → 「未识别结束原因」 | 同上 |
| S3 | 壳 store | 没有 `agent_team` 时不发 `/team` 请求、不渲染面板（用假 runtime 断言调用次数） | `shell/tests/stores/…` |
| S4 | 壳 E2E | 点成员打开只读直播 / 回放；composer 只读；点停止后行变 `ended` | `shell/tests/e2e/…` |

**坏法清单（变异种子）**：① 把 `name` 直接塞进十键条目（变 11 键）→ H1 红；② `/team` 对 `depth>0` 报 500 → H1 红；③ 未知 `stop_reason` 回落「已完成」→ S2 红；④ 没有能力键也渲染面板 → S3 红；⑤ 打开成员时顺手 `POST /resume` → S4 红；⑥ 停止按钮改走 `interrupt_agent` 或新增端点 → H3 红；⑦ 用 `setInterval` 轮询 roster → 边界扫描红 + S3 红。

## 6. 分叉（待人裁）

- **F1 成员行怎么拼**：十键条目 + `member` 子对象（**推荐**：十键形状一字不改，C-06 的六字段逐字复用，不新增条目形状）vs 十键条目原样 + 顶层另给一张 `names` 映射（壳要自己 join，容易漏行）vs 直接往条目里加 `name` / `preset` 变 11/12 键（**拒绝**：C-06 F1 已裁名字不进读面）。
- **F2 停止走哪个端点**：复用 `POST /sessions/{id}/cancel` 并支持活子会话（**推荐**：宿主已有 `cancel_child`，壳只多一个调用点）vs 新增 `POST /sessions/{root}/team/{name}/stop`（语义更贴团队，但多一条端点与一套错误码）。
- **F3 roster 何时刷新**：切会话 + 根会话 `turn/end` + 人点开面板（**推荐**：无定时器，符合「不做第二真相」）vs 固定间隔轮询（简单但把「状态新鲜度」变成客户端时钟的函数）。
- **F4 卡片终态读哪**：父会话自己的 `tool/result.subagent`（**推荐**：C-05 已把回执放在那里，壳的 reducer 已经在读父日志）vs 打开成员后读它自己的 `session/end`（更直接，但要为每张卡开流）。

## 7. 已知代价

1. **每次切会话多一个请求**：`/team` 与 `/sessions` 并行，宿主多一次 roster 投影（O(成员数) 次日志尾读，C-06 §7 已知代价 2）。
2. **不轮询意味着会短暂过期**：别的会话里新建的成员，要等下一次触发点才出现在面板上；换来的是没有客户端时钟参与状态。
3. **卡片终态依赖父日志窗口**：父会话历史很长、已加载窗口不含那条 `tool/result` 时，终态显示 `—`（不猜、不补拉）。
4. **能力键让 `capabilities` 从五键变六键**：C-02 的 UAT 判据里「capabilities 五键」需要随之改成「五键 + 加法键」，这是加法演进，不是协议破坏；旧壳忽略未知键。
5. **结束原因词表靠人维护**：新 `stop_reason` 若忘了加映射，卡片会显示「未识别结束原因」——这是有意的失败可见，不是静默。

## 8. 回滚

`git revert` 整支 change：端点、能力键、面板、`core/team.ts` 与取消的子会话分支一起消失；旧壳对旧宿主仍是 `protocol: 1`。没有 durable 形状变化、没有迁移。

## 9. DSH 对齐

同 proposal：任务板投影 `deferred`（mini 设计选择，DSH 走持久任务 DAG）、会话层级 `simplified`、成员关系与执行状态分层 `aligned`（方向）。一手出处见 `docs/verification/agent-team-dsh-parity-review.md` §3。
