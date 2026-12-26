# team-model-tiering（Agent Team Phase 3）：proposal

> 基线：`[team.presets.*]` 的 O1 重命名、整表校验器 `_preset_entries`、派生快照与
> `TeamPresetCatalog` 已由本 change 的 P1/P2 落地；热重载的整表交换语义与它的 ADR 随 P3
> `change/team-preset-hot-reload`（本 delta 不定义 `rejected` 事件形状）。本 change **只加
> `model` 这一位**，不重新定义成员 preset 表。**2026-12-21 人裁三条已定**：① **preset 表即白名单**，只换
> `endpoint.model`，工具面不带 `model` / `tier` 字段，不新增 `[team] allowed_models`；② mock
> provider 下写 `model` **直接失败**，不静默忽略；③ 非法模型在**装配期**拒绝，不在派发期。
> 仓内 id 取 `docs/agent-team/01-roadmap.md` §3.3 的 2026-12-20 口径变更。

## 术语

- **模型分级**：给每个成员 preset 静态绑一个模型名，部署期一次定死。
- **成员 preset**：`[team.presets.<name>]` 的一整套「工具面 + 技能 + persona + 模型」，按职责命名；
  普通 `subagent` 的 `agent_preset` 仍只读 `[subagent].presets`，两张表的消费面不混。
- **父端点**：父会话生效的 `ProviderEndpoint`（`base_url` / `model` / `api_key_env`）。
- **快照**：成员派生开始时取到的不可变表（`TeamPresetTable`）与 revision；本 change 让
  `model` 进它的 facts。

## Why

Phase 3 只剩模型分级（预算与熔断已前移到 C-08），而今天「谁用什么模型」只有整进程一个答案：

1. **子会话整盘继承父端点**：`_child_settings` 用 `replace(parent, …)` 全盘复制
   `SessionSettings`（`src/mini_harness/tools/subagent.py`），`endpoint` 也在其中，所以成员只能
   跟父用同一个模型。
2. **成员 preset 没有模型位**：`_PRESET_KEYS` 只接受 `tools` / `persona` / `skills`
   （`src/mini_harness/config/assembly.py`），写了 `model` 就是 `CONFIG_UNKNOWN_KEY`。
3. **成本口径说不出「哪一层烧的」**：`model/request` 已是每调用真相（ADR-0065），但一次运行里
   只会出现一个模型名，费用与失败都归不到层上；而按价格/难度自动选模型是明令禁止的
   （D4、ADR-0065），所以**静态绑定是唯一允许的补法**。

不做的后果：团队只有一种推理档位，验证器与实现者同模型（Phase 3 的信任层因此缺一半）；
`[pricing]` 的按模型估算（`src/mini_harness/metering.py:114`）永远只命中一行。

## What Changes

1. **配置位只有一个**：`[team.presets.<name>].model`（非空、非纯空白的字符串）。
   **preset 表即白名单**——能写进它的模型名即被授权，因此不新增 `[team] allowed_models`，
   也不新增第二张 preset 表。
2. **校验进既有表校验器**：`model` 的形状校验放进 `_preset_entries`（启动与重载共用同一把尺）；
   空串 / 纯空白 / 非字符串 → `CONFIG_INVALID_VALUE`；`tier` / `auto` 等其它未知键仍是
   `CONFIG_UNKNOWN_KEY`；父会话没有端点（`provider = mock`）而任一成员 preset 写了 `model`
   → `CONFIG_INVALID_VALUE`，**MUST NOT 静默忽略**。三者都在会话开始之前以退出码 2 结束、
   不建日志，`detail` 里点名是哪一档 preset。
3. **旧键是迁移提示**：`[subagent.presets.<name>].model` 不是合法配置位，
   `CONFIG_INVALID_VALUE` 的 `detail` 指向 `[team.presets.<name>].model`；`[subagent].presets`
   继续只服务普通 subagent 的模型配置，MUST NOT 与成员表并存同一份模型配置；D1 的迁移窗口
   （ADR-0079）里它仍被成员侧双读补 `allowed_presets` 白名单内的缺口，补进来的条目没有模型位。
4. **解析规则只有一个**：派生快照里的 preset 有 `model` → 用它；没有 → 继承父 `endpoint.model`；
   preset id 在运行期解析不到 → 既有 `TOOL_ARGS_INVALID`，**MUST NOT 回落父模型**。
5. **只换模型名**：`provider` / `base_url` / `api_key_env` 仍随父；`model/request` 仍由内核按该步
   `settings.endpoint` 写（ADR-0065），本 change 不改它的形状、不加 `model/*` 事件。
6. **进快照事实**：`model` 进 `TeamPresetEntry.facts()` 与 `TeamPresetTable.revision`：改表后
   **新派生用新模型**，已派生成员的日志与 revision 不变（派生时已写进子 `SessionSettings`）。
7. **工具面零模型字段**：`team_spawn`（C-10）与 `subagent` 的 schema MUST NOT 出现 `model` /
   `tier` / `auto` 或等价字段；`SubagentRequest` MUST NOT 携带模型。
8. **无决策、无退路**：无选择函数、无按难度升降级、无失败换模型重试、无负载均衡、无 provider
   切换；熔断后 MUST NOT 换模型续跑（那等于把预算当 router 触发器），`TEAM_BUDGET_EXCEEDED`
   一字不改。
9. **与权限/工具解耦**：改 preset 的 `model` MUST NOT 改变沙箱、审批模式、工具表或 `max_steps`。

## 明确不做

- 模型 router / fallback / 自动档位 / 按任务难度分类 / 负载均衡 / provider 切换（D4、ADR-0065）。
- `[team] allowed_models`、第二张成员 preset 表、逐成员模型参数、运行中切模型。
- 重定义 `[team.presets.*]` 的表形状、校验器或热重载机制（那是 `team-preset-hot-reload`）。
- 跨 provider 分层（同一运行只用一个 provider 与一条出口）。
- 验收门本体（Phase 3 的另一件 `agent-verification-gate`）；`verifier` preset 只是配置样例。
- 壳的「选模型 / 升档」入口；壳侧零改动（会话头已按 `model/request` 显示）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| `team-preset-hot-reload` 实现（`b080fbc`） | 本分支的基线，未合入 `exp` | `[team.presets.*]`、整表校验器、派生快照都取自它；本 change 只加 `model` |
| D4（模型分层的硬边界） | **已拍板（2026-12-21）** | 本 change 是 D4 的载体；落库见 `docs/agent-team/03-decisions-and-risks.md` |
| C-10 `agent-team-policy-and-roster` | 已在基线（`team_spawn` / roster / 成员额度） | 提供成员派生序列；本 change 只加模型位 |
| C-08 `agent-team-budget-and-limits` | 已在基线（`TEAM_BUDGET_EXCEEDED`） | 预算词与会话级记账是前置事实，不重定义 |
| ADR-0065（`model/request` 是每调用真相） | 已定 | 不新增 `model/selected`；来源从子 `session/start.payload.preset` 追溯 |

## 改动白名单（唯一写者）

规格面：`openspec/changes/team-model-tiering/**`、`docs/verification/team-model-tiering-uat.md`、
`docs/agent-team/03-decisions-and-risks.md`（D4 状态）。
实现面：`src/mini_harness/config/assembly.py`（`model` 位与既有校验器）、
`src/mini_harness/tools/subagent.py`（快照 facts 与子 `endpoint.model`）、
`src/mini_harness/session/assembly.py`（把 provider 事实传进 Team 表编译与重载候选）、
`tests/test_team_model_tiering.py`、`tests/test_team_presets.py`、`tests/test_cli_config.py`。
`shell/**`、`openspec/specs/**`（归档时才 sync）、`main` 一律不碰。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 成员绑定模型：成员子日志的 `model/request.model` 是该 preset 的模型名，父会话的同名字段不变，另两条端点事实逐字相同 | `uv run pytest tests/test_team_model_tiering.py -k binds_the_child_endpoint` |
| A2 | 无 `model` 的成员 preset：子 `model/request.model` 等于父的 | 同上 `-k inherits_the_parent` |
| A3 | schema 冻结：`team_spawn` / `subagent` 的入参 JSON schema（含嵌套）里没有 `model` / `tier` / `auto` | 同上 `-k tool_face` |
| A4 | 装配期拒绝：空串 / 纯空白 / 非字符串与 mock 下写 `model` → `CONFIG_INVALID_VALUE`；`[subagent.presets].model` → 迁移提示；CLI 退出码 2、无新日志 | 同上 `-k model`、`-k mock`、`-k cli` |
| A5 | 无退路：被预算熔断的成员，其整份日志里 `model/request.model` 只有一个取值 | 同上 `-k budget_break` |
| A6 | 解耦：只改成员 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变 | 同上 `-k decoupled` |
| A7 | 快照语义：改表后新派生用新模型，已派生成员的日志与 revision 不变；`model` 进 revision / `config_hash` | 同上 `-k reloaded_model`、`-k snapshot_revision` |
| A8 | 零回归：不配 `model` 时既有判据一行不改、全绿；`protocol=1`、事件词表快照不变 | 四道门禁 + `tests/test_event_vocabulary.py` |

## 回滚

`git revert` 整支 change：`model` 位、迁移提示、快照 facts 与子端点替换一起消失，成员回到整盘
继承父端点；`[team.presets.*].model` 重新成为 `CONFIG_UNKNOWN_KEY`。已写下的 `model/request.model`
仍是合法记录（旧代码不读它做决策），日志可读、不需迁移。

## 可逆性

**完全可逆**。没有 durable 格式变更、没有新事件、没有新端点、没有协议面变化、没有数据迁移；
唯一持久痕迹是各会话自己日志里的 `model/request`，本 change 一个字不改它的形状。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 成员派生在深度/额度之后取一次 `TeamPresetTable` 快照（`tools/subagent.py`） | measured（读码，基线 `b080fbc`） |
| `_preset_entries` 是启动与重载共用的唯一校验器（`config/assembly.py`） | measured（读码） |
| `_child_settings` 全盘 `replace(parent, …)`，`endpoint` 原样 | measured（读码） |
| 子 `session/start` 记 `base_url` / `model` / `api_key_env` 三格 | measured（`loop/turn_loop.py`） |
| `ProviderEndpoint` 是三条结伴事实 | measured（`loop/settings.py`） |
| `provider = mock` 是唯一「没有端点」的入口 | measured（`session/assembly.py`） |
| `[pricing]` 按模型名取单价 | measured（`metering.py:114`） |
| 静态绑定是唯一合规的成本控制手段 | judged（D4 与 ADR-0065 的直接推论） |
| 壳侧零改动 | measured（`web-shell` 的会话头已按 `model/request` 显示） |

## DSH 对齐

**证据等级：未复核（`deferred`）**。C-09 的一手复核覆盖 1.1 与 Phase 2 的三形状
（`docs/verification/agent-team-dsh-parity-review.md` §3），**不含**模型分级的赋值点；本 change
手上没有 `packages/team/*` 里 `model` 字段的一手 URL + commit，因此不写 `aligned`：

- `deferred`：preset 静态绑定模型——触发条件：拿到 DSH `packages/team/*` 或
  `packages/subagent/*` 里决定子会话模型的那处赋值点（文件 + commit），再判 `aligned` 或 `simplified`。
- `deferred`：未授权模型即失败——拿到同一处赋值点后一并判。
- **mini 设计选择（不声称对齐）**：preset 表即白名单（没有独立的白名单键）；只在同 provider
  内换模型名、不做跨 provider 分层。
