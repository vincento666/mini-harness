# agent-team-role-delivery：design

> 基线：`agent-team-role-label` 已合入的 `exp/agent-team-0.1.5` tip。行号按 `3673af1`，label 合入后可能整体下移。

## 1. 目标与非目标

**目标**：让 Lead 与成员能用「职责」而不是「记住的名字」把一条消息交给一个具体的活实例，且不改变 `protocol`、不写新 durable 事实、不改名字语义与单写者纪律。

**非目标**：角色标签本身（`agent-team-role-label`）；`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / model 映射；durable 角色标签；壳面板；SSE 预算；团队预算（BL-02）。

## 2. 形状

### 2.1 接口

- `SendMessageArgs`：`to: str | None = None`、`role: str | None = None`、`content: str`；`model_validator(mode="after")` 断言**恰有一个**非空，否则 `ValueError`（既有路径把它映射成 `TOOL_ARGS_INVALID`）。
- 选择函数（宿主私有，唯一实现点）：`_pick_by_role(state, sender_id, role) -> _RolePick | None`。`sender_id` 的唯一用途是从候选里剔除发送方本人（F4）。
- `TeamChannel` 协议加一个方法（而不是给 `deliver` 加参数）：

```python
def deliver_to_role(self, *, sender: SessionEnv, role: str, content: str) -> TeamDelivery: ...
```

  理由：`deliver(target=…)` 的语义是「按名字/id 寻址到唯一目标」，把 role 塞进同一个参数就会长出魔法串；两个方法各自只有一个读法。`deliver_to_role` 内部复用 `deliver_to_session`（`host.py:469`），队列满、目标 ended 等既有分支一字不改。

- `ToolOutcome` 加 `TEAM_ROLE_UNKNOWN`（`tools/registry.py`）。

### 2.2 落点

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/tools/team_messaging.py:145-158` | `SendMessageArgs.to` 必填 | `to` 改可选、加 `role`、加二选一校验 |
| `src/mini_harness/tools/team_messaging.py:296-368` | 六个工具定义 | `send_message` 的描述补角色一句；`wait_agent` / `interrupt_agent` / `team_stop` 的描述写明「只按名字或会话 id」 |
| `src/mini_harness/tools/team_messaging.py:111` | `TeamChannel` 协议 | 加 `deliver_to_role` |
| `src/mini_harness/session/host.py:430-448` | `_resolve_target` | **不动**（`to` 的解析规则不变） |
| `src/mini_harness/session/host.py:1159-1208` | `HostTeamChannel.deliver` | 新增 `deliver_to_role` 与 `_pick_by_role` |
| `src/mini_harness/tools/registry.py:39-78` | `ToolOutcome` 39 词 | 加 `TEAM_ROLE_UNKNOWN`，变 40 词 |
| `tests/test_tool_registry.py:115-140` | 断言 `len == 39` 与必备词集合 | 改为 40，必备词加 `TEAM_ROLE_UNKNOWN`，测试名随改 |
| `tests/test_vocabulary_reachability.py:172`、`:242` | `_run_team_message_words` 产出既有两个 Team 词 | 补一次产出 `TEAM_ROLE_UNKNOWN` 的调用 |

## 3. 机制（谁在何时做什么）

1. **发消息时选实例**：模型调 `send_message(role="worker", content=…)`。工具只做参数校验，然后调 `channel.deliver_to_role`。宿主：
   a. 取发送方的团队根（复用 `_team_root`，`host.py:410`）；根为 `None`（普通 subagent / 非团队会话）→ 没有 Team 面，返回 `TOOL_IO_FAILED` 的既有文案。
   b. 候选取 `roster_of(root)` 里 `role == role` 的条目，**再剔除 `session_id == sender_id` 的那一条**（F4：剔除发生在两档判定之前，档二同样看不到自己）。
   c. 按候选的**插入序**（`roster_of` 的遍历序）两档挑选，见 §4。
   d. 有命中 → 构造 `AgentMessage`（发送方 id + `from_name`）→ `deliver_to_session` → 把 `to_session_id` / `to_name` / `role` 放进 `meta` 返回 `OK`。
   e. 无命中（含「剔除发送方后候选为空」）→ `TEAM_ROLE_UNKNOWN`，不构造消息、不碰任何队列与日志。
2. **接收方照旧落账**：消息在接收方下一个轮边界经它自己的 `run_turn(..., message_source=agent)` 写成 `user/message`（ADR-0072 一字不改）。角色只影响**选谁**，不影响**怎么写**。

## 4. 语义（默认值、边界、错误）

- **发送方不入选（F4 已裁）**：候选集先剔除 `from_session_id`，两档都在剔除后的集合上判定；剔除后为空 → `TEAM_ROLE_UNKNOWN`。发送方在自己的工具调用里读作 `running`，不剔除就会把自己排成「同序第一个 live」。
- **档一（可接新活）**：`status == idle` **且** Inbox 为空。`idle` 是日志末条派生的，投递到它开新一轮之间有一个窗口，窗口里它仍读作 `idle`；不排除「已有一条未取件消息」的实例，同批两次投递就会都落到同一个人身上。
- **档二（全忙）**：没有任何档一候选时，取同序第一个 live 实例。语义与今天 `send_message(to=…)` 对 `running` 目标一致：排队到它的轮边界，不 mid-step 注入（ADR-0072）。
- **无候选**：该角色在这支团队里没有可投的活实例（从未建、已 `ended`、只在别的团队里、或剔除发送方后为空）→ `TEAM_ROLE_UNKNOWN`。结束态不算活实例（roster 只含活条目，`host.py:383-401`）。
- **角色不是身份**：可重复，不参与 `TEAM_NAME_TAKEN`；不引入负载均衡。发送方与接收方可以是同角色，但同一条消息不会回到发送方。
- **错误词**：只新增 `TEAM_ROLE_UNKNOWN` 一个；参数形状错（二选一不成立、标签不合模式）走既有 `TOOL_ARGS_INVALID`；队列满走既有 `TEAM_QUEUE_FULL`；没有 Team 通道走既有 `TOOL_IO_FAILED`。
- **冻结面**：`GET /sessions` 十键、`session/start` 键集、事件词表、`protocol` 全部不变。
- **单写者**：角色寻址只写发送方自己的 `tool/call` + `tool/result`；消息正文在接收方轮边界由接收方写。

## 5. seam 与测试策略

只写在既有缝上，不新增缝：

| # | seam | 判据 | 测试文件 |
| --- | --- | --- | --- |
| S1 | ② 工具管线 | 二选一；`to="role:worker"` → `TEAM_TARGET_UNKNOWN`；按名字的行为不变 | `tests/test_team_role_delivery.py` |
| S2 | ② 工具管线 | 三工具 schema 键集不含 `role`；传 `role` → `TOOL_ARGS_INVALID`；描述含「只按名字或会话 id」 | 同上 |
| S3 | ② 工具管线 | `ToolOutcome` 40 词；新词被一条测试实际产出 | `tests/test_tool_registry.py`、`tests/test_vocabulary_reachability.py` |
| S4 | ⑦ 委派 / ④ 日志 | 两 idle 落首个；并发双投落两个不同实例；全忙落首个 live；无活实例 `TEAM_ROLE_UNKNOWN`；发送方不入候选 | `tests/test_team_role_delivery.py` |
| S5 | ④ 日志 | 投递前后双方日志字节与 `replay` 逐字节相同；接收方落账后 `seq` 连续 | 同上 |
| S6 | ⑥ 冻结面 | `protocol=1`、事件词表不变、`GET /sessions` 十键不变 | `tests/test_event_vocabulary.py`、`tests/test_cli_host_protocol_surface.py` |

**坏法清单（变异种子）**：① 档一不看 Inbox 是否为空 → S4 的并发双投红；② 档二退化成「返回 TEAM_ROLE_UNKNOWN」→ S4 的全忙红；③ 选择按 `status` 排序（把 idle 排到最前）→ S4 的「首个」红；④ `deliver_to_role` 直接写接收方日志 → S5 红；⑤ `role` 还从 `to` 的前缀解析 → S1 红；⑥ 给 `wait_agent` 也加 `role` → S2 红；⑦ 候选集不剔除 `from_session_id` → S4 的两条发送方反例红；⑧ 新词加进 `ToolOutcome` 但可达性测试没补 → S3 红（这条是测试本身的判据：删掉可达性调用后 `test_every_tool_outcome_is_reachable` 必须变红）；⑨ 二选一校验放宽成「都给时取 `to`」→ S1 红；⑩ `meta` 里不带 `role` → S4 的投递形状红。

## 6. 已裁分叉（人裁）

- **F1 已裁**（2026-12-23）：无活实例的结果词是 `TEAM_ROLE_UNKNOWN`，不复用 `TEAM_TARGET_UNKNOWN`。
- **F4 已裁**（2026-12-23）：发送方不能被自己选中，两档都排除。
- **F5 沿用既有**：成员有没有 Team 通道就能按角色发，本 change 不加权限判断。

## 7. 已知代价

1. **只看「空闲」不看「擅长」**：选择规则只是顺序 + 空闲，一个角色里最忙的工位可能一直拿不到消息。
2. **档二可能排到「已经有一条」的人**：全忙时按序排给第一个 live，不摊平队列深度。
3. **发送方不能给自己派活**：团队里只有它一个带该标签时，`send_message(role=…)` 一律 `TEAM_ROLE_UNKNOWN`。
4. **词数变化**：`ToolOutcome` 从 39 词变 40 词，引用「39 词」的文档性描述（如 ADR-0077 的 Cost 段）是历史记录，不回改。

## 8. 回滚

`git revert` 整支 change：`role` 字段、`_pick_by_role`、`deliver_to_role`、`TEAM_ROLE_UNKNOWN` 一起消失，`SendMessageArgs.to` 回到必填，词数回到 39。已发出的角色消息在日志里本来就是普通 `user/message(agent)`，回滚后无需重新解释。

## 9. DSH 对齐

见 `docs/verification/agent-team-role-addressing-dsh-review.md`。
