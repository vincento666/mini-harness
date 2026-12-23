# agent-team-role-addressing：design

> 基线 `exp/agent-team-0.1.5@353ad33`。**提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。

## 1. 目标与非目标

**目标**：让 Lead 与成员能用「职责」而不是「记住的名字」把一条消息交给一个具体的活实例，且不改变 `protocol`、不写新 durable 事实、不改名字语义与单写者纪律。

**非目标**：`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / model 映射；durable 角色标签；壳面板；SSE 预算；团队预算（BL-02）。

## 2. 形状

### 2.1 数据（全部进程内）

```python
# session/host.py：活条目上多一个字段，和 name / preset 同一层
@dataclass
class ChildEntry:
    ...
    name: str | None = None
    preset: str | None = None
    role: str | None = None          # 新增：角色标签，非空表示可按角色寻址
    roster_root: str | None = None

# session/host.py：选择结果（唯一的「谁被选中」事实）
@dataclass(frozen=True)
class _RolePick:
    session_id: str
    name: str | None
```

- 不进 `ChildEntry.view()`（`GET /sessions` 仍十键）、不进 `session/start`、不进索引、不进 `MemberView` 的落盘面；宿主重启即消失（与 roster 同一条代价，ADR-0071）。
- `MemberView` 加 `role: str | None`（只给进程内消费者，`session/host.py:369-381` 已声明「不进任何现有响应」）。

### 2.2 接口

- `TeamSpawnArgs.role: str | None = Field(default=None, pattern=MEMBER_NAME_PATTERN)`。
- `SendMessageArgs`：`to: str | None = None`、`role: str | None = None`、`content: str`；`model_validator(mode="after")` 断言**恰有一个**非空，否则 `ValueError`（既有路径把它映射成 `TOOL_ARGS_INVALID`）。
- `SubagentRequest.role: str | None = None`（`components.py:215-224`）→ 策略 spawn → `register_child_started(..., role=...)`（`session/host.py:501-509`）。
- `register_child_started` 与 `roster_of` / `MemberView` 各加一个 `role` 字段透传；**不新增函数签名之外的语义**。
- 选择函数（宿主私有，唯一实现点）：`_pick_by_role(state, sender_id, role) -> _RolePick | None`。`sender_id` 的唯一用途是从候选里剔除发送方本人（F4）。
- `TeamChannel` 协议加一个方法（而不是给 `deliver` 加参数）：

```python
def deliver_to_role(self, *, sender: SessionEnv, role: str, content: str) -> TeamDelivery: ...
```

  理由：`deliver(target=…)` 的语义是「按名字/id 寻址到唯一目标」，把 role 塞进同一个参数就会长出魔法串；两个方法各自只有一个读法。`deliver_to_role` 内部复用 `deliver_to_session`（`host.py:469-490`），队列满、目标 ended 等既有分支一字不改。

### 2.3 落点（基线 `353ad33`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/tools/team_messaging.py:186-204` | `TeamSpawnArgs` 三字段 | 加 `role`（可选） |
| `src/mini_harness/tools/team_messaging.py:145-158` | `SendMessageArgs.to` 必填 | `to` 改可选、加 `role`、加二选一校验 |
| `src/mini_harness/tools/team_messaging.py:296-368` | 六个工具定义 | `send_message` / `team_spawn` 的描述补角色一句；`wait_agent` / `interrupt_agent` / `team_stop` 的描述写明「只按名字或会话 id」 |
| `src/mini_harness/session/host.py:277-308` | `ChildEntry` 无角色 | 加 `role` |
| `src/mini_harness/session/host.py:383-401` | `roster_of` | `MemberView` 带 `role` |
| `src/mini_harness/session/host.py:430-448` | `_resolve_target` | **不动**（`to` 的解析规则不变） |
| `src/mini_harness/session/host.py:501-509` | `register_child_started(..., name, preset)` | 加 `role` 关键字 |
| `src/mini_harness/session/host.py:1159-1208` | `HostTeamChannel.roster` / `deliver` | `roster` 的成员行填 `role_label`；新增 `deliver_to_role` |
| `src/mini_harness/components.py:215-224` | `SubagentRequest` 无角色 | 加 `role` |
| `src/mini_harness/config/assembly.py:119-121` | preset id 只校验「非空字符串」 | 加一条：id 为 `default` → `CONFIG_INVALID_VALUE`（F2 的保留值） |
| `src/mini_harness/tools/registry.py` | `ToolOutcome` 词表 | 加 `TEAM_ROLE_UNKNOWN` |

## 3. 机制（谁在何时做什么）

1. **建成员时打标签**：Lead 调 `team_spawn(name="w1", task=…, role="worker", preset="explorer")`。工具把 `role` 原样放进 `SubagentRequest`；策略在 spawn 成功、登记活条目时把它写进 `ChildEntry.role`。**缺省值在这一步结算**：`role is None` → `preset or "default"`；结算后的值就是标签，之后不可改（改标签要停掉重建）。
2. **发消息时选实例**：模型调 `send_message(role="worker", content=…)`。工具只做参数校验，然后调 `channel.deliver_to_role`。宿主：
   a. 取发送方的团队根（复用 `_team_root`，`host.py:410-419`）；根为 `None`（普通 subagent / 非团队会话）→ 没有 Team 面，返回 `TOOL_IO_FAILED` 的既有文案。
   b. 候选取 `roster_of(root)` 里 `role == role` 的条目，**再剔除 `session_id == sender_id` 的那一条**（F4：发送方不能被自己选中；剔除发生在两档判定之前，档二同样看不到自己）。
   c. 按候选的**插入序**（`roster_of` 的遍历序）两档挑选，见 §4。
   d. 有命中 → 构造 `AgentMessage`（发送方 id + `from_name`）→ `deliver_to_session` → 把 `to_session_id` / `to_name` / `role` 放进 `meta` 返回 `OK`。
   e. 无命中（含「剔除发送方后候选为空」，即只有发送方自己带这个标签）→ `TEAM_ROLE_UNKNOWN`，不构造消息、不碰任何队列与日志。
3. **接收方照旧落账**：消息在接收方下一个轮边界经它自己的 `run_turn(..., message_source=agent)` 写成 `user/message`（ADR-0072 一字不改）。角色只影响**选谁**，不影响**怎么写**。
4. **读面**：`list_agents` 的成员行多一个 `role_label`。Lead 可见全部成员的角色；成员可见 Lead（`role_label` 为 `null`）与队友的角色。

## 4. 语义（默认值、边界、错误）

- **默认值（F2 已裁）**：`team_spawn.role` 缺省 = 本次生效的 preset id；本次没有 preset（继承父组合）时缺省 `"default"`。
- **`default` 是保留角色值**：`[subagent.presets]` 里出现 id 为 `default` 的条目，一律在装配期拒绝（`ConfigFailure("CONFIG_INVALID_VALUE")`，与 `config/assembly.py:119-121` 现有的 preset id 校验同一条路径），**不是**工具期结果词。理由：若允许重名，「没 preset 的成员」与「preset 就叫 `default` 的成员」会共用同一个标签，模型与评审都无法从契约区分这两类事实。代价是 preset 命名多一个禁用词。
- **发送方不入选（F4 已裁）**：候选集先剔除 `from_session_id`，两档都在剔除后的集合上判定；剔除后为空 → `TEAM_ROLE_UNKNOWN`。理由：`send_message` 的语义是「把一条消息交给别人」；让自己入选项会把「发给谁」变成「发给我自己」，弱模型最容易在只有一个同角色成员时撞上这个格子。**实际最常撞的是档二**：发送方在自己的工具调用里读作 `running`，不剔除就会把自己排成「同序第一个 live」。
- **档一（可接新活）**：`status == idle` **且** Inbox 为空。加「Inbox 为空」的理由：`idle` 是日志末条派生的，投递到它开新一轮之间有一个窗口，窗口里它仍读作 `idle`；不排除「已有一条未取件消息」的实例，同批两次投递就会都落到同一个人身上（A2 要杀的就是这种重复）。
- **档二（全忙）**：没有任何档一候选时，取同序第一个 live 实例（同样是剔除发送方之后的集合）。语义与今天 `send_message(to=…)` 对 `running` 目标一致：排队到它的轮边界，不 mid-step 注入（ADR-0072）。
- **无候选**：该角色在这支团队里没有可投的活实例（从未建、已 `ended`、只在别的团队里、或剔除发送方后为空）→ `TEAM_ROLE_UNKNOWN`。**结束态不算活实例**（roster 只含活条目，`host.py:383-401`）。
- **角色不是身份**：可重复、可缺省、不参与 `TEAM_NAME_TAKEN`；两个同名角色谁先被选中只看顺序与档位，不看「谁更闲」的其它指标（不引入负载均衡）。发送方与接收方可以是同角色，但同一条消息不会回到发送方。
- **错误词**：只新增 `TEAM_ROLE_UNKNOWN` 一个；参数形状错（二选一不成立、标签不合模式）走既有 `TOOL_ARGS_INVALID`；队列满走既有 `TEAM_QUEUE_FULL`；没有 Team 通道走既有 `TOOL_IO_FAILED`。
- **不冻结面**：`GET /sessions` 十键、`session/start` 键集、事件词表、`protocol` 全部不变。
- **单写者**：角色寻址只写发送方自己的 `tool/call` + `tool/result`；消息正文在接收方轮边界由接收方写。发送方 MUST NOT 直接写接收方日志。

## 5. seam 与测试策略

只写在既有缝上，不新增缝：

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ② 工具管线 | 二选一：`to`+`role` 同给 / 都不给 → `TOOL_ARGS_INVALID`；`to="role:worker"` → `TEAM_TARGET_UNKNOWN` | `tests/test_team_role_addressing.py` |
| S2 | ② 工具管线 | 三个工具 schema 键集不含 `role`；传 `role` → `TOOL_ARGS_INVALID`；描述文本含「只按名字或会话 id」 | 同上 + `tests/test_team_messaging.py` 的 schema 快照 |
| S2b | ② 装配（preset 校验） | `[subagent.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`，进程不建会话 | `tests/test_subagent_presets.py` |
| S3 | ⑦ 委派 | 缺省标签 = preset；`list_agents` 的 `role_label`；`ChildEntry.role` 不进 `GET /sessions` 十键、不进 `session/start` | `tests/test_team_role_addressing.py` |
| S4 | ⑦ 委派 / ④ 日志 | 两 idle 落首个；并发双投落两个不同实例；全忙落首个 live；无活实例 `TEAM_ROLE_UNKNOWN`；**发送方不入候选**（唯一 idle 恰是发送方时不自投；并发双投时不自投） | 同上 |
| S5 | ④ 日志 | 投递前后双方日志字节与 `replay` 逐字节相同；接收方落账后 `seq` 连续、无跳号 | 同上 |
| S6 | ⑥ 冻结面 | `protocol=1`、事件词表不变、`GET /sessions` 十键不变 | `tests/test_event_vocabulary.py`、`tests/test_cli_host_protocol_surface.py` |

**坏法清单（变异种子）**：① 档一不看 Inbox 是否为空 → S4 的并发双投红；② 档二退化成「返回 TEAM_ROLE_UNKNOWN」→ S4 的全忙红；③ 选择按 `status` 排序（把 idle 排到最前）→ S4 的「首个」红；④ `deliver_to_role` 直接写接收方日志 → S5 红（`seq` 撞车 / 记录落在 `turn/start` 之前）；⑤ `role` 在二选一之外还从 `to` 的前缀解析 → S1 红；⑥ 缺省标签不结算（留 `None`）→ S3 与 A8 红；⑦ `role` 顺手写进 `ChildEntry.view()` → S6 红；⑧ 给 `wait_agent` 也加 `role` → S2 红；⑨ 候选集不剔除 `from_session_id`（F4 退化）→ S4 的两条发送方反例红（唯一 idle 是发送方时自投、并发双投时自投）；⑩ 允许 `presets.default` 装配通过（F2 退化）→ A12 红（保留值与「无 preset」的缺省混为一谈）。

## 6. 已裁分叉（人裁 2026-12-23）

四项命名决定已定稿，不再作为 apply 前的开放项；F5 沿用既有，不另裁决。

- **F1 已裁：无活实例的结果词是 `TEAM_ROLE_UNKNOWN`。** 不新增第二个词、不复用 `TEAM_TARGET_UNKNOWN`：「团队里没这个人」与「这个角色今天没人当班」是两类事实，复用会让模型去改名字而不是改分工。
- **F2 已裁：无 preset 时缺省标签 `default`，且 `default` 是保留角色值。** 规格里写明「preset 不得与 `default` 重名」，重名按**装配期拒绝**（配置失败 `CONFIG_INVALID_VALUE`，`config/assembly.py` 的 preset id 校验），不是工具期结果词。理由：备选「留空」会让同一批工位里有的人可寻址、有的人不可，模型无法从契约推出差别；而允许 preset 叫 `default` 会让两条来源不同的标签撞成同一个值。
- **F3 已裁：读面键是 `role_label`。** 既有 `AgentMember.role`（`lead` / `member`）**一字不动**——它是结构身份、不是职责，两个字段并存；代价是模型要认两个词，故工具描述里写一句「`role_label` 就是 `send_message` 的 `role`」。
- **F4 已裁：发送方不能被自己选中。** 候选集显式排除 `from_session_id`，两档都排除；剔除后为空 → `TEAM_ROLE_UNKNOWN`。A1（两个 idle 落首个）与 A2（并发双投）两处判据都要带「唯一 idle 恰好是发送方」这个反例。
- **F5 沿用既有**：成员有没有 Team 通道就能按角色发——成员工具面继承 Team 通道（C-07 已定），本 change 不加权限判断，也不给成员发消息新增门槛。

## 7. 已知代价

1. **标签不跨重启**：宿主重启后角色全消失，`send_message(role=…)` 一律 `TEAM_ROLE_UNKNOWN`。这与 roster 同族（ADR-0071），但对「按角色派活」更刺眼——阶段二把标签 durable 化正是为它还债（见路线）。
2. **只看「空闲」不看「擅长」**：选择规则只是顺序 + 空闲，没有任何能力/负载判断；一个角色里最忙的工位可能一直拿不到消息，另一个一直拿。这是刻意不做 router 的代价。
3. **档二可能排到「已经有一条」的人**：全忙时按序排给第一个 live，不摊平队列深度；队列上限 64 时仍有 `TEAM_QUEUE_FULL` 的可能（既有词）。
4. **`role_label` 与 `role` 两个词并存**：模型可能把 `role=member` 传进 `send_message.role`。代价是常态误用；缓解只能是描述文案（不改既有键名）。
5. **发送方不能给自己派活（F4 的代价）**：团队里只有它一个带该标签时，`send_message(role=…)` 一律 `TEAM_ROLE_UNKNOWN`，即使它就是想让「下一轮的我」接着干。它必须找别人（或由 Lead 派）。这是为了守住「发给别人」这个单一读法而付的代价。
6. **`preset` 不能叫 `default`（F2 的代价）**：既有部署若真有一个叫 `default` 的 preset，升级后会变成装配期配置失败，需要改名。这是唯一会打到存量配置的一条，故写在回滚说明之外单列。

## 8. 回滚

`git revert` 整支 change：`role` 参数、`role_label`、`_pick_by_role`、`deliver_to_role`、`default` 保留值校验与 `TEAM_ROLE_UNKNOWN` 一起消失，`SendMessageArgs.to` 回到必填。已发出的角色消息在日志里本来就是普通 `user/message(agent)`，回滚后无需重新解释；没有 durable 格式变更、没有迁移。

## 9. DSH 对齐

同 proposal：一条**沿用已复核**的 aligned（DSH 没有独立名册，成员目录派生），一条**未复核**（DSH 是否有按角色寻址的等价机制）。后者作为 apply 前置项（tasks 0.2）处理，本 design 不替它下结论。若结论是「DSH 没有对应机制、这是 mini 自有设计」，先补 ADR `docs/adr/0077-*`（当前最大 `0076`，落笔前再扫一次最大号）记代价，再 apply。
