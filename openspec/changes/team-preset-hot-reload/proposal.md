# team-preset-hot-reload：proposal

> 基线 `exp/agent-team-0.1.5@3c2d436`。用户给的 `153f1ee` 已被 `a9e7453`（1.2 真实端点证据）与
> `3c2d436`（合并）两次 docs/verification 合入推进；`153f1ee` 是 `3c2d436` 的祖先，**取最新 exp 头**。
> C-10 已由 `6c8bd91` 合入 exp。**只写规格，不含实现**；UAT 骨架见
> `docs/verification/team-preset-hot-reload-uat.md`。
>
> **基线与配置源的偏差（O1，已裁）**：C-10 的落地 design §2.1 与 spec delta
> 「不新增 Team preset 表」把成员 preset 指向 `[subagent].presets`，并规定
> `[team.presets.*]` 是 `CONFIG_UNKNOWN_KEY`。**O1 已按用户裁定取 (a)**：
> `[team.presets.*]` 是唯一规范名；C-10 的 spec delta / design 与主规格同步修正，
> `[subagent].presets` 只服务普通 `subagent`。旧键不静默：部署里没有 `[team.presets.*]`
> 时，成员 preset 仍按 `[subagent].presets` + `allowed_presets` 映射（与 C-10 落地版逐点
> 相同）；一旦写了 `[team.presets.*]`，它就是成员 preset 的唯一来源。实现分支
> `change/team-preset-hot-reload-impl`，见 tasks 的「实现落点」。
> `docs/agent-team/README.md` 仍写 C-10「propose 已落盘 / 未开工」，与 exp 实况不符；
> 按本 change 的白名单不修该文件，只报告。待拍板项汇总见 design §13（O1–O8）。

## 术语

- **预设表**：`[team.presets.<name>]` 的整张编译结果（工具面、persona、技能层；若基线含
  D4/`team-model-tiering`，还包括 `model`）。它不是第二套实现，就是成员派生消费的那张表。
- **快照**：一次成员派生开始时取到的不可变预设表 + 内容版本（revision）的合称。
- **内容版本**：按字节哈希去重的文件版本；同一份字节只算一个版本，与 mtime 无关。
- **派生**：一次 `team_spawn` 建成员的创建序列（深度/额度 → 建子日志 → 登记 → 起跑）。
- **装配期集合**：Lead 会话装配时已确定的「可选 preset id 集合」与「允许的模型集合」；
  本 change 把它们当授权事实，**不随重载变化**。

## Why

今天成员 preset 是**装配期一次编译、整场运行冻结**的：

1. `DefaultSubagentPolicy` 把 `registries` / `personas` / `skill_dirs` 冻在组件里
   （`src/mini_harness/tools/subagent.py:45-135`），`_prepare()` 的每次派生只按 id 取这份表
   （`:172-260`）。改一条 preset 的工具面或 persona 必须重启宿主；正在跑的 Lead 换不了。
2. **没有「新表」概念**：配置只在装配期读一次；即便文件改了，运行中的 Lead 的组件仍是旧表，
   既不能整表校验，也没有「非法则保持旧表」的落点。
3. **没有「这次派生用的是哪版」**：子会话的 `session/start.payload.components` 只反映装配期
   `config_hash`；文件改过之后，新成员与老成员在观测上不可区分。

不做的后果：调整团队分工（例如给 `verifier` 加只读检查工具、给 `explorer` 换更便宜模型）
都要中断整场团队运行；而「改配置即生效」如果做成零散字段级热更，又会绕过整表校验与授权边界。

## What Changes

1. **配置源与开关**：成员的预设来源是 `[team.presets.<name>]`；`[team] enabled` 缺省
   `false`，没有该表时本特性关闭、行为与基线逐点相同。本 change 不新增工具、不改
   `team_spawn(name, task, preset?)` 签名、不新增结果词。
2. **整表校验、整表交换**：重载先读取并校验**整张表**（所有条目 + 装配期可选 id 覆盖 +
   若基线含 D4 则每个 `model` 在装配期白名单内）。任一错误 → **旧表继续生效**，不应用任何
   一条合法条目，只记一条错误；校验通过 → 以一次不可变对象的整体替换发布新表，
   不允许就地改旧表。
3. **派生时快照，运行中不变**：成员在派生开始时取一次快照，子会话的工具面、persona、
   技能层、模型全部由该快照派生；快照之后的重载对已派生成员**零影响**，包括它 `idle` 后
   被消息唤醒开的新轮。重载只改「下一次派生用什么」。
4. **授权冻结**：装配期可选 preset id 集合与 D4 模型白名单是会话级授权事实，本 change
   **不重载**。新表必须覆盖装配期已可选的 id，否则整表拒绝；表里新增的 id 不会被当前 Lead
   选中，只在新 Lead 会话可选。这样热重载不能给运行中的团队扩权或换模型档位。
5. **可观测**：进程级结构化日志，每个内容版本**恰好一行**（成功一行、拒绝一行）；不新增
   durable 事件、不改 `protocol`、不写 session 日志。子会话的
   `session/start.payload.components[subagent].config_hash` 由派生快照派生，作为「这版」
   的审计锚点。
6. **与 D4 的关系**：只冻结预设条目里已有的字段。D4 的「静态 model 白名单、工具面零
   `model/tier/auto`、无 fallback、无升降级、`model/request` 是每调用真相」原样成立；
   本 change 不定义模型字段、不做选择函数，也**不把重载当失败/预算后的换模型触发器**。

## 明确不做

- 不并进 `team-model-tiering`：不定义 `[team] allowed_models`、不实现 `model` 字段、
  不做模型分级；本 change 只保证「若字段已在基线，它随快照冻结」。**基线 `7df16aa` 的
  preset 条目没有 `model` 字段**（D4 仍是 propose），所以本 change 冻结的是
  tools / persona / skills；`model` 的「新成员用新模型、老成员不变」判据随 D4 落地后按同一条
  快照规则补验，本 change 不伪 PASS。
- 不做字段级热更、不做逐条 preset 的局部生效、不做运行中替换工具 schema。
- 不做后台文件监听线程 / 新运行时依赖；不做 SIGHUP 专用信号面；不做宿主管理端点。
- 不重载 `[subagent].presets`（普通 subagent 的 `agent_preset` 是 schema 枚举，
  换集合要重生成 schema，另立 change）。
- 不重载 `[team] enabled`、成员额度、预算、roster、消息与回收；这些仍是装配期/进程内事实。
- 不做跨 provider 切换、模型 fallback、按难度升降级、失败换模型重试。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-10 `agent-team-policy-and-roster` | **已合入 exp**（`6c8bd91`），未归档、主规格未 sync | 消费其 roster / 派生序列 / 成员额度；本 change 不改 roster、不改成员生命周期 |
| O1 配置源冲突 | **待裁** | `[team.presets.*]`（用户裁定）vs C-10 落地的 `[subagent].presets`；未裁不得 apply |
| D4（模型分层硬边界） | **待拍板** | 本 change 不依赖 D4 才能 propose；若基线无 `model` 字段，只冻结 tools/persona/skills，`model` 判据随 D4 一起验收 |
| ADR-0051（组件会话级组合、无热插拔） | 已 accepted | 本 change 需要一个 ADR 明确边界：只换「部署预设表」，不换组件实例/工具 schema/已派生成员；见 design §10 |
| C-10 归档 / 主规格 sync | 未完成 | 本 change 的 delta 在其后 sync；归档顺序不得颠倒 |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/team-preset-hot-reload/**` 与
`docs/verification/team-preset-hot-reload-uat.md`。`src/**`、`shell/**`、`tests/**`、
`openspec/specs/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支）：`src/mini_harness/config/load.py`（若需暴露配置路径/字节版本）、
`src/mini_harness/config/assembly.py`（`[team.presets.*]` 的同一套编译/校验入口）、
`src/mini_harness/tools/subagent.py`（派生门取快照、子组件用快照事实）、
`src/mini_harness/components.py`（快照 revision 进组件清单）、`tests/test_team_preset_hot_reload.py`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 合法改一条 preset 的 tools：下一次派生的子 `session/start.tools` 是新表，父会话与已派生成员逐字不变 | `uv run pytest tests/test_team_preset_hot_reload.py -k next_derivation` |
| A2 | 非法表（一条 preset 的未知键 / 坏工具名 / 白名单外 model）：旧表继续生效，下一次派生仍用旧工具面；同一内容版本只出现一条错误日志 | 同上 `-k invalid_keeps_old`、`-k one_error` |
| A3 | 原子性：一次重载同时改两条 preset，并发两个派生看到的要么全旧、要么全新，不出现「一条新一条旧」 | 同上 `-k atomic_swap` |
| A4 | 运行中不变：成员已派生后连改两次表，它的工具面/persona/技能/`model/request.model` 不变；`idle` 唤醒的新轮也不变 | 同上 `-k frozen_member` |
| A5 | 授权冻结：删除装配期可选的 preset id → 整表拒绝、旧表仍在；新增 id → 当前 Lead 不可选、新 Lead 会话可选 | 同上 `-k frozen_allowed` |
| A6 | 零模型入口：`team_spawn` / `subagent` schema 递归扫描无 `model` / `tier` / `auto`；预算熔断与 `PROVIDER_ERROR` 都不触发重载或换模型 | 同上 `-k no_model_surface`、`-k no_fallback` |
| A7 | 可观测：子 `session/start.payload.components[subagent].config_hash` 在重载前后不同；日志每个内容版本恰好一行；无新 durable 事件、`protocol=1` 不变 | 同上 `-k observable` + `tests/test_event_vocabulary.py` |
| A8 | 默认关零回归：不写 `[team.presets]` / `[team] enabled` 缺省时，既有判据一行不改、全绿 | 四道门禁 + `tests/test_team_policy_roster.py` |

## 回滚

`git revert` 整支 change：快照门与重载源一起消失，成员回到「装配期编译一次、整场冻结」。
没有 durable 格式变更、没有数据迁移；配置里多出的 `[team.presets.*]` 在回滚后是未知键
（`CONFIG_UNKNOWN_KEY`），部署需同时删段。

## 可逆性

**代码完全可逆**。唯一持久痕迹是各子会话 `session/start` 的 `config_hash`；它的形状不变，
只是取值随快照变化。协议、事件词表、宿主端点、日志格式都不变。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 成员 preset 在装配期编译、运行期只按 id 取表（`tools/subagent.py:45-135`、`:172-260`） | measured（读码，基线 `3c2d436`） |
| C-10 落地把成员 preset 指向 `[subagent].presets` 并拒绝 `[team.presets]` | measured（`agent-team-policy-and-roster/design.md` §2.1、spec delta） |
| `[team] enabled` 缺省 false，`[team]` 目前只接受 `enabled` / `budget` | measured（`config/assembly.py:229-270`） |
| 配置在每次会话装配时重新读取（`session/assembly.py:324-333`），但子会话直接继承父组件、不回读 | measured（读码） |
| `session/start.payload.components` 来自 `env.components.payload()`（`loop/turn_loop.py:1204`） | measured（读码） |
| 热重载只对「下一次派生」有意义是合理取舍 | judged（本 change 的边界，见 design §7） |

## DSH 对齐

一手口径 `deepseek-ai/deepseek-harness@fcc0ad46`（URL 见 design §12）：

- **aligned**：整表校验后才发布；非法候选保持旧引用（`vendor/loader` 的 volatile 配置：
  invalid candidate is logged and leaves the running references unchanged）；已存在的 Agent
  保留既有组合，新 Agent 用当前定义（`packages/preset/agent-preset-registry`）。
- **simplified（mini 设计选择）**：DSH 用 Loader revision 树并保留旧 revision 的引用；
  mini 的 preset 是纯数据编译产物，已派生成员只持有编译结果与 revision，旧表可直接回收。
  DSH 的 preset 是插件树，mini 是 TOML 表；DSH 由 profile patch / settings 写入驱动，
  mini 用派生门的文件版本检查。
- **deferred**：DSH 的 `loader/volatile-update` 到宿主状态查询/UI 的完整链路；触发条件：
  壳需要显示「当前预设 revision」时再立加法端点。
