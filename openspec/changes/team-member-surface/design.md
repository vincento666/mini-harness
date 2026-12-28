# team-member-surface：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/subagent-live-control-impl@1cd6063`，行号以该提交为准。

## 1. 目标与非目标

**目标**：把「运行中子会话」升级成「有名字、有三态、归属于某个 roster 的成员」，并且让宿主成为 roster 的唯一持有者；`maxMembers` 与既有每父额度同源（8）。

**非目标**：Team 开关、preset、`team_*` 工具、跨轮唤醒与 `idle` 回收（C-10）；消息（C-07）；预算熔断（C-08）；壳面板与壳的加法端点（C-11）；普通 subagent 默认路径。

## 2. 形状

### 2.1 数据（`session/host.py`）

```python
@dataclass
class ChildEntry:
    log: EventLog
    parent_session_id: str | None
    parent_tool_call_id: str | None
    title: str
    workspace: str
    created_at: str
    depth: int
    cancel: asyncio.Event
    # 新增（C-06）：成员身份。全部只在进程内，不进 view()。
    name: str | None          # roster 内唯一；None = 不是成员（普通 subagent）
    preset: str | None        # 创建方给的 preset id，壳/roster 只读
    roster_root: str | None   # 所属根会话 id（= 祖先根，深度 0）
    stamped: bool = False
    turns: int = 0
    turns_seq: int = -1
    status_seq: int = -1      # 新增：派生状态缓存打折用的 seq 水位
    status_cache: str = "running"
```

### 2.2 接口

- `register_child_started(state, env, parent_tool_call_id, task, cancel, *, name=None, preset=None)`：多收两个**仅关键字**参数，写进条目；`name` 非空时先在同 `roster_root` 的条目里查重，重复即不登记、返回 `False`（调用方把它变成自己的结果词）。
- `derive_member_status(entry) -> str`（新增，`session/host.py`）：纯函数式派生（见 §4），按 `entry.log.last_seq` 缓存。
- `roster_of(state, root_session_id) -> list[MemberView]`（新增）：返回该根名下成员的只读投影（`name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`）。**只给进程内消费者**（C-07 的 `list_agents`、C-10 的策略、C-11 将来的加法端点），不直接序列化进任何现有响应。
- `ChildEntry.view()`：**零改动**，仍是九键、`status` 改为取 `derive_member_status(self)`（对普通 subagent 等价于 `running`，因为它们是 one-shot、`session/end` 即消失）。

### 2.3 落点（基线 `1cd6063`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/session/host.py:253-309` | `ChildEntry` 七字段 + `cancel` + `view()` 九键、`status` 常量 | 加 `name` / `preset` / `roster_root` / 状态缓存；`view()` 的 `status` 改派生 |
| `src/mini_harness/session/host.py:312-345` | `register_child_started` 四参 + `cancel` | 加两个仅关键字参数与查重；返回布尔 |
| `src/mini_harness/session/delegation.py:16` | `MAX_ACTIVE_SUBAGENTS = 8` | 不改；`maxMembers` 取同一常量，不新加常量 |
| `src/mini_harness/session/host.py`（`_child_outcome` / `child_finished` 一带） | 收尾摘条目、写索引 | 不改：`ended` 仍由索引承载，活条目消失即不再是成员 |

## 3. 机制（谁在何时做什么）

1. 创建方（今天是 `DefaultSubagentPolicy.spawn`，C-10 之后是 Team 策略）决定这次派发是不是成员：是成员就带 `name` / `preset`。
2. `spawn` 调 `register_child_started(...)`；宿主先查重，再写条目。**查重与写入在同一次同步调用里**，不存在「两个同名成员都登记成功」的窗口。
3. 读面查询时 `view()` 现算状态：`derive_member_status` 读子日志末条记录类型（按 `last_seq` 缓存），不写任何记录。
4. 子会话收尾 → `child_finished` 摘活条目 → 后续查询走索引，`status == "ended"`。
5. roster 只由宿主在查询时投影出来；C-07 / C-10 / C-11 都是消费者，MUST NOT 自建列表。

## 4. 语义

- **三态派生规则**（唯一真相是子日志末条记录 + 活条目是否存在）：

  | 条件 | `status` |
  | --- | --- |
  | 活条目存在，末条是 `turn/end` | `idle` |
  | 活条目存在，其它（含还没有任何记录） | `running` |
  | 无活条目、索引里有 | `ended` |

  末条是 `session/end` 但活条目还在（收尾竞态）时读取 `running`：条目会在同一次同步收尾里被摘掉，不承诺这一瞬的可观察值。
- **默认值**：`name=None` 时条目行为与本 change 之前逐点相同（普通 subagent 不取名、不查重）。
- **唯一性**：查重范围是同一 `roster_root` 下的活条目；已 `ended` 的成员名**可以复用**（成员已不存在，名址随之失效）。
- **`maxMembers`**：值是 8，**引用** `MAX_ACTIVE_SUBAGENTS` 而不是抄一份；成员与普通 subagent 共用 `DelegationState.active`，因此「8 个成员」与「8 个子代理」是同一个额度，超限词是既有的 `ACTIVATION_LIMIT_REACHED`。
- **`idle` 的可达性**：今天是 one-shot，`turn/end` 后紧跟 `session/end`，所以端到端 `idle` **不可达**；本 change 只用日志 fixture 在派生函数上钉 `idle`，端到端生产者是 C-10。这一条必须写进 spec 的场景说明，避免下一个 agent 写出不可达的验收（lessons Active #1）。
- **错误**：日志读不出时（1.1 的既有缺口）按 `running` 读并保留条目；查重失败是登记失败（不抛异常打断父轮），结果词由调用方决定。
- **协议**：不新增端点、字段、事件、能力键；`protocol` 仍 `1`。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | 派发一个成员：立刻 `status == "running"`；子会话 `turn/end` 之后（用日志 fixture 驱动派生）`status == "idle"`；收尾后从活条目消失、索引 `ended` | `tests/test_host_children.py` 或 `tests/test_subagent.py` |
| S2 | ④ 日志追加与折叠 | 派生是纯读：同一 `last_seq` 连查三次不写记录、结果相同；`replay` 逐点相等 | `tests/test_host_children.py` |
| S3 | ⑦ 委派 | 重名：同 roster 第二个同名成员登记失败、第一个不受影响；`ended` 之后同名可复用 | `tests/test_host_children.py` |
| S4 | ⑦ 委派 | 额度：`maxMembers` 与 `MAX_ACTIVE_SUBAGENTS` 相等；第 9 个并发成员吃 `ACTIVATION_LIMIT_REACHED`、无条目残留 | `tests/test_host_children.py` |
| S5 | ⑥ CLI 黑盒 | 读面九键一字不差；`protocol=1`、`features` 两项、`capabilities` 五键、端点清单不新增路径 | `tests/test_cli_host_protocol_surface.py` |
| S6 | ② 工具管线 | 零回归：普通 subagent（不取名）的成功 / 失败 / 派发前失败三类结果与基线逐字相同 | `tests/test_subagent.py` |

**坏法清单（变异种子）**：① 派生函数恒返回 `running`（回到常量）→ S1 红；② 查重只比 `name` 不比 `roster_root` → S3 的跨根场景红；③ 查重跳过已 `ended` 的判断反了（活条目里允许重名）→ S3 红；④ `view()` 里把 `name` 也吐出去 → S5 红（十键）；⑤ `maxMembers` 抄成字面量 16 → S4 红；⑥ roster 投影顺手 `append` 一条记录 → S2/S5 红。

## 6. 分叉（落定记录）

**2026-12-21 落定口径**：四个分叉都按各自「推荐」那一支实现，理由是 proposal 的 A1–A6 判据已经预设了这些选择（A3 要求读面无新键 → F1；A1 要求查询即得当前状态 → F2；A4 要求「重名不产生条目」而词表留给 C-10 → F3；A5 要求 `maxMembers == MAX_ACTIVE_SUBAGENTS` → F4），实现期间没有出现新的分叉。若人裁另择，改动面就写在每条末尾。

- **F1 名字放哪** → **只放成员条目 + `roster_of` 投影**（落定）。名字与 `preset` 不进 `view()`、不进任何响应；端点清单不新增路径。另择的代价：动 `GET /sessions` 的键集就作废 C-02 / C-03 已 PASS 的冻结面判据与 UAT 证据（现读面是十键，见 tasks 0.1）。
- **F2 `status` 由谁算** → **宿主在 `view()` 里现算**（落定）：`derive_member_status` 纯读子日志末条，按 `last_seq` 折扣重算，没有定时器与第二份真相。另择的代价：后台刷新要新增任务与失效语义。
- **F3 查重失败怎么表达** → **登记返回 `False`、由调用方给结果词**（落定）：宿主不持结果词表，`TEAM_NAME_TAKEN` 之类的词留 C-10。另择的代价：宿主得先有一张 Team 结果词表。
- **F4 `maxMembers` 是常量还是配置** → **引用常量 8**（落定）：`session/delegation.py` 的 `MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS`，不加 `[team] max_members` 配置项。另择的代价：等于开一个抬上限的口，且 C-08 的预算还没到位。


## 7. 已知代价

1. **`idle` 端到端不可达**：C-06 单独合入时 `idle` 只有函数级判据；真值要等 C-10。写进 spec 场景说明与 UAT 观察表，避免被读成「功能没做完」。
2. **每次查询多一次日志尾读**：与 `live_turns` 同价；成员多时列表查询是 O(成员数) 次 `read_events`，C-11 若要做 16 人面板需先做批量投影（不在本 change）。
3. **名字只活在进程内**：宿主重启后成员不存在（1.1 R-1），名字随之消失；任何「按名字找历史成员」的需求都要走 C-09 的冷恢复议题。
4. **与 C-03 / C-04 同写面**：`ChildEntry` 与宿主读面三处改动串行；后合者 rebase。

## 8. 回滚

`git revert` 整支 change：三个字段与派生函数消失、`view().status` 回到常量、登记签名回到四参。没有 durable 形状、协议面、配置项与迁移。

## 9. DSH 对齐

同 proposal 的 DSH 段（一手 `fcc0ad46`）：三条 `aligned`（名字可寻址且不授权、两层状态、单份额度）、一条 `simplified`（无 descriptor）、一条 `deferred`（`idle` 回收与 `wait_agent`）。逐条出处见 `docs/verification/agent-team-dsh-parity-review.md`。
