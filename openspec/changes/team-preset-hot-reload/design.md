# team-preset-hot-reload：design

> 基线 `exp/agent-team-0.1.5@3c2d436`；行号以该提交为准（实现分支基线 `7df16aa`，只多 docs）。
> **本文件只给形状、机制、语义与分叉，不写产品代码**。分叉处已按 §13 的裁定落定。
>
> 前置阅读：C-10 的 design §2.1（成员 preset 复用）与
> `team-model-tiering` 的 D4 五条硬边界。**O1 已裁**：C-10 落地版把成员 preset 指向
> `[subagent].presets`，本 change 按用户裁定统一到 `[team.presets.*]`（C-10 的 delta / design
> 与主规格已同步修正，见 §3.3）。

## 1. 目标与非目标

**目标**：让 `[team.presets.*]` 成为一张**可整表替换的部署事实表**——新表先整体校验，
校验失败旧表继续生效；校验通过后一次替换；已派生成员保持派生时的快照，重载只影响下一次
成员派生。工具面、授权面、预算面、协议面都不因重载改变。

**非目标**：模型分级与 `model` 字段语义（`team-model-tiering`）；普通 subagent preset 热重载；
字段级/逐条 preset 热更；运行中替换工具 schema；后台 watcher / 新依赖；宿主管理端点；
配置其余段的热重载。

## 2. 不变式与术语

本 change 必须同时满足：

- **I1 整表**：一次重载的生效单位是整张 `[team.presets.*]`，不是单条 preset。
- **I2 失败保持旧表**：任一校验错误 → 旧表继续生效，零条新条目生效。
- **I3 派生时快照**：成员的一切预设事实在派生那一刻定死；之后的重载对它零影响。
- **I4 授权冻结**：装配期可选的 preset id 集合与 D4 模型白名单不随重载变化。
- **I5 零模型入口**：工具面永不出现 `model` / `tier` / `auto`；无 fallback、无升降级。
- **I6 可观测且只一条**：每个内容版本恰好一条进程日志；不新增 durable 事件。
- **I7 默认关**：没有 `[team.presets.*]` 或 `[team] enabled` 为假时，行为与基线逐点相同。

**快照**：`(table, revision)`。`table` 是冻结的编译结果；`revision` 是 `table` 的规范化
内容哈希（不是 mtime，也不是文件路径）。**内容版本**：原始文件字节的哈希；同一份字节重复
出现只算一个版本，用于日志去重。

## 3. 形状

### 3.1 配置（部署侧）

```toml
[team]
enabled = true                 # C-10；默认 false

[team.presets.explorer]
tools = ["read", "glob", "grep"]
persona = "你是一位只读探索者。"          # 可选
skills = { kind = "filesystem", dirs = ["skills/explorer"] }  # 可选
model = "deepseek-chat"        # 可选；仅当 D4 / team-model-tiering 已在基线
```

- 条目字段与 C-10 的成员 preset 同形；`model` 的语义归 D4/`team-model-tiering`，本 change
  只把它当作「条目里的一个已有字段」随快照冻结。**基线 `7df16aa` 没有这个字段**：本实现
  只接受 `tools` / `persona` / `skills`，写 `model` 是 `CONFIG_UNKNOWN_KEY`（明确拒绝，
  不静默丢弃）；`model` 的冻结判据随 D4 落地后按同一条快照规则补验。
- **白名单不在本 change 定义**：装配期可选 preset id 集合记作 `A0`（本实现里就是装配那一刻
  `[team.presets.*]` 的 id 集合），模型白名单记作 `M0`（D4 才存在）。它们由 C-10/D4 定义，
  本 change 只消费、不重载。
- 没有 `[team.presets.*]`：本特性关闭；`team_spawn` 的 preset 行为与 C-10 落地版逐点相同
  （成员 preset 映射 `[subagent].presets` + `allowed_presets`，见 §6.4 的迁移口径）。
- `[team] enabled` 不是重载单元：运行中的 Lead 不会因为文件把它改成 `false` 而关闭通道或
  清空表；这类改动要新 Lead 会话生效。

### 3.2 数据

```python
@dataclass(frozen=True)
class TeamPresetEntry:
    tools: tuple[str, ...]
    persona: str | None
    skill_dirs: tuple[str, ...]
    registry: ToolRegistry          # 已编译，派生时直接绑给子组件
    model: str | None               # 仅当基线含 D4；否则不出现

@dataclass(frozen=True)
class TeamPresetTable:
    revision: str                   # 规范内容哈希
    entries: Mapping[str, TeamPresetEntry]
    # 默认档与白名单是装配期事实，不放进可替换表；表只承载条目内容

class TeamPresetCatalog:
    """一个 Lead 会话一份；由会话装配时创建并注入，不是模块全局。"""

    def __init__(
        self,
        path: Path,
        *,
        allowed: tuple[str, ...],       # 装配期 A0，构造时冻结
        table: TeamPresetTable,         # 装配期编译的当前表
        skills: Sequence[Skill] = (),
        recall_enabled: bool = False,
    ) -> None: ...

    def snapshot(self) -> TeamPresetTable: ...
    # 同步：读字节/纯字节哈希/解析/整表校验/一次替换；无 await
```

- **一个 Lead 会话一份 catalog**：装配该会话时创建，随会话结束回收。同一进程里的多个 Lead
  （哪怕指向同一个配置文件）各自持有自己的 active 表与去重状态；不同工作区因此天然隔离。
  没有配置文件路径时没有 catalog（特性关）。
  - 为什么不做进程级共享：`A0` / `M0` 是**会话级**授权事实，两个 Lead 的装配时间可能不同；
    共享一张 active 表会让一个会话的覆盖校验替另一个会话做主。代价是同一坏版本可能被多个
    会话各记一行（见 §9）。
- **旧表不保留引用**：已派生成员只持有编译产物与 `revision`，不持有 `TeamPresetTable`；
  这与 DSH 的 revision 树不同，是 mini 的简化（见 §12）。
- **子组件记录快照**：子会话的 `session/start.payload.components[subagent]` 必须由派生快照
  派生（而不是在子会话起跑时回读当前表）。实现上可以给子组件带一个快照 revision，或在建
  子环境时把 `ComponentInfo` 固定成快照事实；语义判据见 A7。

### 3.3 落点（基线 `3c2d436`）

| 文件 | 现状 | 本 change 的改动面 |
| --- | --- | --- |
| `src/mini_harness/config/load.py:87-120` | `load_config` 读 TOML、校验顶层键/类型 | 复用；catalog 需要「路径 + 原始字节哈希 + 解析结果」 |
| `src/mini_harness/config/assembly.py:84-197` | `_presets` 校验并编译 `[subagent.presets]` | 抽出**同一个**「Team preset 表 → 编译表」入口，启动与重载共用一个校验器 |
| `src/mini_harness/config/assembly.py:229-270` | `[team]` 只接受 `enabled` / `budget` | 接受 `presets` 表；未知子键仍是 `CONFIG_UNKNOWN_KEY` |
| `src/mini_harness/tools/subagent.py:172-260` | `_prepare` 先深度/额度，再按 id 取冻结表 | 在深度/额度之后、取 preset 之前调用一次 `catalog.snapshot()`；其余顺序不变 |
| `src/mini_harness/tools/subagent.py:127-170` | `_child_settings` 复制父设置并填 preset 相关字段 | 字段来自快照；`model` 若存在则只替换 `endpoint.model`（D4 的语义，本 change 不新增） |
| `src/mini_harness/components.py:45-60` | `config_hash` + `ComponentInfo` | 子会话的 subagent 组件信息按快照 revision 固定 |
| `src/mini_harness/loop/turn_loop.py:1204` | `session/start` 写 `env.components.payload()` | **不改**；子组件若已按快照固定，这里自然正确 |

## 4. 机制（谁在何时做什么）

### 4.1 触发

**推荐 T1：派生门懒检查。** 每次 `_prepare` 在深度/额度判定之后、preset 解析之前调用
`catalog.snapshot()`：

1. 读配置路径的原始字节，算内容哈希；与「上次已处理的字节哈希」相同 → 直接返回当前表
   （不重新校验、不重复记）。**版本判据是字节哈希，不是 `stat`**：同尺寸、间隔极短的
   原地改写会得到相同的 `(mtime_ns, size, inode)`，用 stat 短路会静默漏检（UAT I3：
   0 ms 间隔漏 35/40，2 ms 漏 28/40，5 ms 起才稳定检出）。文件是 KB 级，「每次派生读
   一次字节」比漏检便宜；touch 不改内容仍是同一哈希、零行。
2. 解析 + 整表校验（§4.2）。
3. 成功 → 构造新表、算 revision、一次赋值发布；记一行 applied。新表 revision 与当前表相同
   （字节变了但整表逐点相同，如只调换条目顺序）时**不交换、不记**：没有可观察变化。
4. 失败 → 保持旧表；若这是该字节哈希第一次失败，记一行 rejected；否则不记。

不在派生门以外做重载：没有派生就没有消费者，提前换表只会增加竞态面。

### 4.2 校验（整表）

启动与重载**必须共用同一个校验/编译函数**，不允许第二套规则。顺序：

1. `load_config`：TOML 语法、顶层键与类型（未知顶层键/类型错 → 拒绝）。
2. `[team]` 段：`enabled` / `budget` / `presets` 的键形状；未知键 → `CONFIG_UNKNOWN_KEY`。
3. 每个 `[team.presets.<name>]`：id 非空、字段形状、工具名在已知目录内、persona 字符串、
   skills 的 `kind` / `dirs` 形状；任一错 → 拒绝。
4. 覆盖关系：新表必须包含 `A0` 里的每个 id；缺一个 → 拒绝（授权冻结，见 §6.5）。
5. 模型（若基线含 D4）：每个 `model` 必须是非空字符串且在 `M0` 内；否则 → 拒绝。
6. 编译 registry；任一编译失败 → 拒绝。

**拒绝的粒度是整张表**：第 3 步只要有一条 preset 错，其余合法条目也不生效。校验在读到
第一个错误时停止，只报一条（`CONFIG_*` + 键路径），不聚合多条。

### 4.3 原子交换

**推荐 S1：单个不可变引用 + 一次赋值。** `catalog._active` 在整表校验通过后一次性替换为
新的 `TeamPresetTable`；旧表不被就地修改。`snapshot()` 全程同步（无 `await`），因此：

- 在单事件循环里，两个 `_prepare` 不可能在 `snapshot()` 内部交错；先到的完成交换，后到的
  直接读新表。
- 每个 `_prepare` 只在开头读一次引用，之后用局部变量；不会出现「工具面来自旧表、persona
  来自新表」的混合。
- 交换点只有一个：`_active` 赋值。没有第二处更新可替换表的代码。

若未来校验变成异步或多线程，退回 S2（`asyncio.Lock` 或线程锁），但本 change 不引入。

### 4.4 派生快照

`_prepare` 的固定顺序（保持既有结果词优先级）：

1. 深度判定 → 2. 额度判定 → 3. **取快照** → 4. 解析 preset → 5. 建子日志 → 6. 登记 → 7. 起跑。

- 第 3 步只取一次；第 4 步之后的工具表、persona、技能目录、`model` 全部来自这次快照。
- 子环境不持有 catalog，也不在轮循环里回读表。成员 `idle` 后被消息唤醒，仍在同一个
  `SessionEnv` 里开新轮，因此继续用派生时的快照。
- 第 3 步的重载失败**不是派生失败**：旧表继续用，派生按旧表继续；模型看不到配置错误。
- 第 4 步才可能出现 `TOOL_ARGS_INVALID`（preset id 不在快照表里）；此时第 5 步还没发生，
  所以不建子日志、不留 roster 条目（与 C-10 既有顺序一致）。

### 4.5 观测

**推荐 O1：进程级结构化日志 + 子会话 `config_hash`。**

- 成功：每个内容版本一行，含 `outcome=applied`、`old_revision`、`new_revision`、条目数。
- 拒绝：每个内容版本一行，含 `outcome=rejected`、`code`（`CONFIG_*`）、`detail`（键路径）、
  `active_revision`、`candidate_hash`。
- 同一字节哈希重复出现不重复记；文件被 touch 但内容不变不记。
- 不写 session 日志、不新增 durable 事件、不改 `protocol`；配置重载是部署事实，不是某个
  会话的事实（不变量 A 仍成立：会话事实只在会话日志里）。
- 子会话的 `session/start.payload.components[subagent].config_hash` 由快照派生：老成员旧
  hash、新成员新 hash，这是「这次派生用了哪版」的审计锚点。

## 5. 并发与原子性

**要证明的命题**：任意两个成员派生，若它们的 `_prepare` 跨越一次成功交换，则每个派生看到的
预设表要么整体是旧表，要么整体是新表，不存在混合。

**证明要点**：

1. 表是不可变对象；交换是单次引用赋值（§4.3）。
2. `snapshot()` 是同步函数，读引用/校验/赋值之间没有 `await`；单事件循环里其他任务不能在
   这段中间插入。
3. `_prepare` 在第一次 `await` 之前完成快照与全部子环境构造；之后的并发只发生在
   `create_task` / `run_session_env` 里，它们不再读表。
4. 因此「交换前进入 `_prepare`」的派生持有旧表，「交换后进入」的派生持有新表；各自的子
   环境在进入时已经定型。

**文件写入竞态的语义**：若派生恰好读到编辑器写到一半的文件，校验失败 → 保持旧表 → 该次
派生用旧表继续；下一个派生读到完整文件后交换。不会出现半套新表，也不会因配置写入中断派生
（只多一行 rejected 日志）。

## 6. 语义

### 6.1 与 C-10 的 roster / preset 复用关系

- **roster 不动**：`ChildEntry`、名字唯一性、`MAX_MEMBERS`、`team_stop`、`idle` 回收、
  消息投递全部沿用 C-10。本 change 不加工具、不改 `team_spawn` 签名、不改结果词。
- **preset 是同一张表**：C-10 的成员派生是这张表的唯一消费者；本 change 不建第二张表、
  不建第二条 spawn 管线。O1 解决的是「这张表的 TOML 路径叫什么」，不是「要不要第二张表」。
- **派生序列不变**：§4.4 的七步就是 C-10 的四步创建序列加上「取快照」；重名/额度/深度的
  优先级不变。
- **roster 的 `preset` 字段是 id，不是内容承诺**：`list_agents` 仍显示派生时的 id；内容是否
  已被重载改过，看子会话的 `config_hash`，不在 roster 上加字段。

### 6.2 与 D4 的静态白名单关系

- D4 的五条硬边界原样保留：工具面零 `model`/`tier`/`auto`；`[team.presets.*]` 静态绑定；
  无选择函数、无 fallback、无按难度升降级；`model/request` 是每调用真相；模型与权限/工具解耦。
- 重载**不是选择函数**：它只把整张表从一个部署版本换成另一个部署版本，不读任务难度、读
  预算余额、读失败原因。`PROVIDER_ERROR` / `TEAM_BUDGET_EXCEEDED` 都不触发重载或换模型。
- 授权冻结（I4）：`M0` 是装配期白名单，重载只能用 `M0` 内的模型；因此热重载**不能**给运行中
  的团队扩模型权限。若 D4 尚未落地，本 change 只冻结 tools/persona/skills；`model` 判据在
  D4 落地后按同一条快照规则补验。
- `model/request` 仍由内核在每次调用时写当前 `settings.endpoint.model`；成员派生后端点固定，
  所以同一成员的所有 `model/request.model` 只有一个取值，跨 `idle` 唤醒也不变。

### 6.3 错误与结果词

| 情形 | 表现 |
| --- | --- |
| 重载候选非法 | 不产生工具结果；旧表继续；进程日志一行 `rejected` |
| 重载成功 | 不产生工具结果；进程日志一行 `applied`；下一次派生用新表 |
| 坏工具名（CLI 启动面） | `INVALID_ARGUMENT`（退出码 2、detail 带 `[team.presets].<id>.tools` 键路径、不建日志） |
| 坏工具名（reload 候选） | 不产生工具结果；旧表继续；进程日志一行 `rejected`，`code` 是 `CONFIG_INVALID_VALUE` |
| preset id 在快照里不存在 | `TOOL_ARGS_INVALID`（既有词），不建子日志 |
| 深度 / 额度 | `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED`（既有词，优先于 preset 解析） |
| 模型服务失败 / 预算熔断 | `PROVIDER_ERROR` / `NETWORK_ERROR` / `TEAM_BUDGET_EXCEEDED`（既有词），**不**触发重载 |

本 change MUST NOT 新增结果词，MUST NOT 把配置错误写成 `PROVIDER_ERROR`，MUST NOT 让
reload 失败改变一次本来可以成功的派生。

**错误码的两层分工（UAT I2）**：CLI / 参数面保持既有的 `INVALID_ARGUMENT` —— detail 里带
`[team.presets].<id>.tools` 键路径、退出码 2、不建日志；`CONFIG_*`（`CONFIG_INVALID_VALUE`、
`CONFIG_UNKNOWN_KEY` 等）只出现在内核装配失败与 reload 的 `rejected` 行里。两层的判据分开
断言（CLI 断言 `INVALID_ARGUMENT` 且不出现 `CONFIG_*`；内核 / `rejected` 断言 `CONFIG_*`），
不拿一层的结果替代另一层。

### 6.4 默认关与零回归

- 不写 `[team]`：无 Team 通道、无成员工具、无 catalog，行为与基线逐点相同。
- `[team] enabled = true` 但没有 `[team.presets.*]`：没有可重载表，preset 解析照 C-10 落地版；
  改动前后逐点相同。**旧键迁移口径（不静默）**：这时成员 preset 仍是 `[subagent].presets`
  与 `allowed_presets` 的映射，与 C-10 逐点相同；一旦写了 `[team.presets.*]`，它就是成员
  preset 的唯一来源，`[subagent].presets` 只继续服务普通 `subagent`。
- `[team.presets.*]` 在装配期不存在、运行期才出现：**不激活**。当前 Lead 没有这张表的装配期
  基线与 `A0`；要用新表必须新 Lead 会话。这是「不动态改工具面/授权面」的直接代价。
- 普通 `subagent` 的 preset 表不参与本 change；它的 `agent_preset` schema 枚举不变。

### 6.5 新增 / 删除 / 改名

| 变更 | 语义 |
| --- | --- |
| 改已有 id 的 tools / persona / skills / model | 下一次派生用新内容；已派生成员不变 |
| 新增 id | 整表接受，但不在当前 Lead 的 `A0` 里 → 当前 Lead 选它得 `TOOL_ARGS_INVALID`；新 Lead 会话可选 |
| 删除 `A0` 里的 id | **整表拒绝**，旧表继续（新表必须覆盖 `A0`） |
| 把 id 改名（旧删新增） | 等价于删除旧 id → 整表拒绝；要改名需新 Lead 会话 |
| 表整体消失 / 文件缺失 | 拒绝，旧表继续（删除更像是原子写中间态或误操作；启动时缺文件仍合法） |

理由：`A0` 与 `M0` 是授权事实。热重载可以改「已有授权的 preset 长什么样」，不能改「谁被
授权」；否则一次配置文件改动就能给运行中的团队扩权。删除/改名要在新会话里做。

## 7. 分叉与推荐

### 7.1 触发器

| 方案 | 做法 | 优点 | 代价 | 结论 |
| --- | --- | --- | --- | --- |
| **T1 派生门懒检查** | 每次派生读字节 + 纯字节哈希，变了才校验/换 | 零新依赖、跨平台、无后台线程；交换点与消费者同点；测试可确定 | 坏文件要等下一次派生才被发现；每次派生读一次字节 | **推荐** |
| T2 SIGHUP | 进程信号触发 | 显式、零轮询 | Windows 无 SIGHUP；要信号处理与宿主接线；测试重 | 不推荐（本 change） |
| T3 CLI / HTTP 显式 reload | 运维命令或宿主端点 | 可立即返回校验结果；可审计 | 新控制面、鉴权、跨进程协调；范围外 | 可作后续加法，复用同一 `snapshot()` |
| T4 文件 watcher 线程 | inotify/FSEvents/ReadDirectoryChangesW | 编辑即校验、可提前告警 | 新依赖或平台代码、线程与竞态、测试不稳；消费者只在派生门 | 拒绝 |

推荐 T1 的理由：本 change 的唯一消费者就是「下一次派生」；在消费者门口检查，语义最窄、
证明最短。T3 以后要加时，只是多一个调用 `snapshot(force=True)` 的入口，不改变交换逻辑。

### 7.2 原子交换点

| 方案 | 做法 | 结论 |
| --- | --- | --- |
| **S1 单引用 + 一次赋值** | 不可变表；校验通过后 `_active = new` | **推荐**：单事件循环下天然原子，读一次引用 |
| S2 锁 | `snapshot()` 与读取都加锁 | 仅当校验变异步/多线程时退回；本 change 不需要 |
| S3 双缓冲 + epoch | 两个槽位 + 序号 | 过度设计；没有多写者 |

### 7.3 授权是否随重载

| 方案 | 语义 | 结论 |
| --- | --- | --- |
| **A1 冻结 `A0` / `M0`** | 只能改已有授权 preset 的内容；新增 id 当前 Lead 不可选；删除 `A0` 的 id 整表拒绝 | **推荐**：热重载不扩权/不缩权，授权变更走新会话 |
| A2 授权也热重载 | 新表可增删 `A0`；当前 Lead 立即获得/失去可选 id | 更"热"，但把权限变更混进内容重载；需要额外的审计与授权 ADR |

### 7.4 校验范围

| 方案 | 做法 | 结论 |
| --- | --- | --- |
| **V1 TOML + `[team]` 段 + 整张 preset 表** | 复用启动的 `load_config` 与 Team 段校验器；整表全过才换 | **推荐**：与「新会话能不能起来」用同一把尺；不会出现「重载说成功、新会话起不来」的 Team 段漂移 |
| V2 只校验被改的条目 | 改哪条校验哪条 | 拒绝：正是「半套生效」的来源 |
| V3 全文件所有段深度校验 | 连 `[goal]` / `[memory]` 的深层值也跑 | 可选更严；代价是无关段的错会挡住 preset 重载。本 change 不采用，留作 O4 |

V1 的边界要说清：TOML 语法与顶层字段类型是全文件的；`[team]` 段是整段的；其他段的**深层**
值不在本 change 的校验范围（它们不被重载，也不改变旧值）。这不是「半套 preset」，而是
「重载单元只有 Team 预设表」。

### 7.5 可观测性

| 方案 | 做法 | 结论 |
| --- | --- | --- |
| **O1 进程日志 + 子 `config_hash`** | 每内容版本一行；子会话组件清单记录快照 hash | **推荐**：零协议变更、可测试、与不变量 A 不冲突 |
| O2 新 durable 事件 | 在会话日志写 `preset/reload` | 拒绝：协议 v1 冻结、事件词表扩张、非法重载没有会话可写 |
| O3 宿主只读状态端点 | `GET /config/presets` 返回 active/rejected revision | 可选后续加法；壳需要显示时再立，不进本 change |
| O4 子 `session/start` 加 `preset_revision` 键 | 新 payload 字段 | 拒绝：`components[].config_hash` 已能表达，不为可观测性扩协议面 |

## 8. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑥ CLI 黑盒 / 配置 | 无 `[team.presets]` 零回归；`[team.presets]` 坏形状启动即退出码 2、`CONFIG_*`、无日志 | `tests/test_team_preset_hot_reload.py` |
| S2 | ⑦ 委派 | 合法重载后下一次派生的子工具表/persona/skills 是新值；父与已派生成员不变 | 同上 |
| S3 | ⑦ 委派 | 一条 preset 非法 → 旧表继续；同一内容版本只一条 rejected 日志 | 同上 |
| S4 | ⑦ 委派 | 并发两个派生跨一次交换：各自工具表全旧或全新，无混合 | 同上 |
| S5 | ⑦ 委派 | 成员 `idle` 唤醒开新轮后工具面/`model/request.model` 仍为派生快照 | 同上 |
| S6 | ⑦ 委派 | 删除 `A0` id → 整表拒绝；新增 id → 当前 Lead `TOOL_ARGS_INVALID`、新 Lead 可选 | 同上 |
| S7 | ② 工具管线 | `team_spawn` / `subagent` schema 递归无 `model`/`tier`/`auto`；无 fallback 分支 | 同上 |
| S8 | ⑥ 冻结面 | `protocol=1`、事件词表快照不变；子 `config_hash` 随快照变 | `tests/test_event_vocabulary.py` + 同上 |

**坏法清单（变异种子）**：

1. 先交换后校验（或逐条校验逐条写入）→ S3 的「非法一条不生效」红。
2. 每次派生重新读表（不做快照）→ S5 的「运行中不变」红。
3. 交换时就地修改旧表 → S4 的并发混合红（或 S2 的父会话被改）。
4. 新表缺 `A0` 的 id 仍接受 → S6 的删除拒绝红。
5. 新增 id 直接进当前 Lead 的可选集 → S6 的当前 Lead `TOOL_ARGS_INVALID` 红。
6. 同一非法内容每次派生都记一行 → S3 的「只一条」红。
7. 预算熔断/Provider 失败后触发重载或换 preset → S7 的 no-fallback 红。
8. 工具 schema 加 `model`/`tier`/`auto` → S7 红。
9. 子会话 `config_hash` 在起跑时回读当前表 → S8 的「快照 hash」红（构造两次重载的竞态）。
10. 文件缺失时把表清空 → S3/S6 的「旧表继续」红。

## 9. 已知代价

1. **每次派生读一次字节**：文件是 KB 级，本地文件系统上可忽略；换来的是零后台线程、零新依赖。
2. **坏文件要等下一次派生才被发现**：没有 watcher；运维反馈延迟一个派生周期。
3. **新增/删除 preset 要新 Lead 会话**：授权冻结的直接代价；换来的是一次重载不能扩权。
4. **删除/改名会被整表拒绝**：比「删了就生效」更保守；运维需要新会话来收缩授权。
5. **无关段的深层错误不挡重载**：V1 的边界；新会话仍会独立失败，不会静默。
6. **旧表不保留 revision 历史**：只有当前表 + 子会话 hash；需要完整 revision 审计时再立端点。
7. **同一坏版本可能按会话各记一行**：catalog 是会话级的（授权 `A0` / `M0` 也是会话级），
   同进程多个 Lead 不共享去重；换来的是每个会话的授权冻结不被别的会话的重载影响。

## 10. ADR（已落：ADR-0075）

ADR-0051 说「组件组合是会话级的，不是 HMR；运行中的会话不替换、不监听文件、不重载包」。
本 change **不**替换组件实例、不重载包、不改已派生成员，但确实新增了「部署预设表可整表
热交换」的进程级事实。**ADR-0075 已按此边界落盘**（`docs/adr/0075-team-preset-table-is-swappable-not-hmr.md`），
写清了：

- 允许热交换的对象只有 `[team.presets.*]` 的编译产物，不是组件图、不是工具 schema、不是包；
- 已派生成员与当前 Lead 的组件仍冻结；重载只在下一次成员派生被观测到；
- 授权（`A0`）不随重载变化；
- 代价：新增一个会话级 catalog 与文件版本检查；ADR-0051 的「不监听文件」
  改为「只在派生门做一次版本检查」。

## 11. 回滚

`git revert` 整支 change：catalog、快照与重载日志一起消失，成员回到「装配期编译一次、整场
冻结」。没有 durable 格式变更、没有数据迁移；配置里的 `[team.presets.*]` 在回滚后成为未知键
（`CONFIG_UNKNOWN_KEY`），部署需同时删段。详见 proposal「回滚」。

## 12. DSH 对齐

一手口径 `deepseek-ai/deepseek-harness@fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`：

| 断言 | 一手出处 | 结论 |
| --- | --- | --- |
| 非法候选被记录，运行中的引用保持不变 | [`vendor/loader/README.md`](https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/vendor/loader/README.md)（Volatile configuration） | aligned |
| 更新/删除定义会退休旧 revision；已存在的 Agent/子会话保留引用；新 Agent 用当前定义 | [`packages/preset/agent-preset-registry/README.md`](https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/preset/agent-preset-registry/README.md) | aligned |
| 每次写入校验完整 Config、拒绝 stale revision 后才持久化 | [`packages/settings/settings/README.md`](https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/settings/settings/README.md)、[`docs/subsystems/settings.md`](https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/docs/subsystems/settings.md) | aligned |
| preset 是每次会话的插件组合，不是一个全局模型开关 | [`packages/preset/README.md`](https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/preset/README.md) | aligned |
| 事件通知消费者用 `loader/volatile-update`，UI 用 `settings/document-updated` | 同上 settings 文档 | simplified：mini 没有 Cordis 事件面，用进程日志 |
| revision 树与旧 revision 的引用保留 | `agent-preset-registry` 的 implementation internals | simplified：mini 的编译产物是纯数据，旧表可直接回收 |
| profile patch / settings 写入作为触发 | `packages/settings`、`vendor/loader` | simplified：mini 用派生门文件版本检查；不做 watcher |
| 宿主状态查询/UI 展示当前 revision | 未在本 change 复核 | deferred（触发条件：壳要显示 preset revision 时再立加法端点） |

**mini 设计选择（不声称对齐）**：`[team.presets.*]` 的 TOML 路径与整表边界；`A0` / `M0`
装配期冻结；不新增 durable 事件；会话级 catalog。凡上面没列 URL + commit 的形状，
都不在后续 change 里被当成 `aligned` 引用。

## 13. 待拍板开放项

| # | 开放项 | 选项 | 裁定 / 推荐 | 阻塞 apply？ |
| --- | --- | --- | --- | --- |
| O1 | 配置源与 C-10 落地形态冲突 | (a) 按用户裁定统一到 `[team.presets.*]`，修正 C-10 的 spec/实现；(b) 保留 C-10 的 `[subagent].presets`，本 change 改规范名 | **(a) 已裁**（2026-12-21，用户） | 已解除 |
| O2 | ADR-0051 边界 | 新增一份 ADR（见 §10）vs 不立 | **新增，已落 ADR-0075** | 已解除 |
| O3 | 授权是否随重载 | A1 冻结 `A0` / `M0`（新增 id 当前 Lead 不可选、删除 `A0` id 整表拒绝）vs A2 授权也热重载 | A1（实现按此） | 是（决定语义） |
| O4 | 校验范围 | V1 TOML + `[team]` 段 + 整张 preset 表 vs V3 全文件所有段深度校验 | V1（实现按此） | 否（可后续加严） |
| O5 | 触发器 | T1 派生门懒检查 vs T3 CLI/HTTP 显式 reload（T2/T4 已不推荐） | T1（实现按此） | 是（决定形状） |
| O6 | 可观测面 | O1 进程日志 + 子 `config_hash` vs O3 宿主只读状态端点 | O1（实现按此）；O3 留后续 | 否 |
| O7 | 运行中文件缺失 | 拒绝并保持旧表 vs 视为空表 | 拒绝（实现按此） | 否 |
| O8 | D4 时序 | 本 change 先做 tools/persona/skills，`model` 随 D4 补验 vs 等 D4 一起 apply | 先做非模型部分、`model` 判据随 D4（实现按此：基线无 `model`，写它即 `CONFIG_UNKNOWN_KEY`） | 否 |
