# team-model-tiering（Agent Team Phase 3）：proposal

> 基线 `exp/agent-team-0.1.5@7df16aa`。**2026-12-21 人裁三条已定**：① **preset 表即白名单**，只换 `endpoint.model`，工具面不带 `model` / `tier` 字段，不新增 `[team] allowed_models`；② mock provider 下写 `model` **直接失败**，不静默忽略；③ 非法模型在**装配期**拒绝，不在派发期。
> 三条把原提案的两个形状作废：`[team.presets.*]` 归 C-10 裁为不新增（preset 复用 `[subagent].presets`），`[team] allowed_models` 由人裁砍掉。仓内 id 仍取 `docs/agent-team/01-roadmap.md` §3.3 的 2026-12-20 口径变更。

## 术语

- **模型分级**：给每个部署 preset 静态绑一个模型名，部署期一次定死。
- **preset**：`[subagent.presets.<id>]` 的一整套「工具面 + 技能 + persona + 模型」，按职责命名；Team 成员与普通 subagent 共用这一张表（C-10 §2.1）。
- **父端点**：父会话生效的 `ProviderEndpoint`（`base_url` / `model` / `api_key_env`）。

## Why

Phase 3 只剩模型分级（预算与熔断已前移到 C-08），而今天「谁用什么模型」只有整进程一个答案：

1. **子会话整盘继承父端点**：`_child_settings` 用 `replace(parent, …)` 全盘复制 `SessionSettings`（`src/mini_harness/tools/subagent.py:131-184`），`endpoint` 也在其中，所以成员只能跟父用同一个模型。
2. **preset 没有模型位**：`[subagent.presets.<id>]` 只接受 `tools` / `skills` / `persona`（`src/mini_harness/config/assembly.py:34`），`_PRESET_KEYS` 里没有 `model`，写了就是 `CONFIG_UNKNOWN_KEY`。
3. **成本口径说不出「哪一层烧的」**：`model/request` 已是每调用真相（ADR-0065），但一次运行里只会出现一个模型名，费用与失败都归不到层上；而按价格/难度自动选模型是明令禁止的（D4、ADR-0065），所以**静态绑定是唯一允许的补法**。

不做的后果：团队只有一种推理档位，验证器与实现者同模型（Phase 3 的信任层因此缺一半）；`[pricing]` 的按模型估算（`src/mini_harness/metering.py:114`）永远只命中一行。

## What Changes

1. **配置位只有一个**：`[subagent.presets.<name>].model`（非空字符串）。**preset 表就是白名单**——能写进它的模型名即被授权，因此不新增 `[team] allowed_models`，也不新增第二张 preset 表；`[team.presets.*]` 仍是 `CONFIG_UNKNOWN_KEY`（C-10 已钉）。
2. **装配期校验、错误词沿用既有词表**：`model` 是空串 / 纯空白 / 非字符串 → `CONFIG_INVALID_VALUE`；preset 表里出现 `tier` 等未知键 → `CONFIG_UNKNOWN_KEY`；父会话没有端点（`provider = mock`）而任何 preset 写了 `model` → `CONFIG_INVALID_VALUE`，**MUST NOT 静默忽略**。三者都在会话开始之前以退出码 2 结束、不建日志，`detail` 里点名是哪一档 preset。
3. **解析规则只有一个**：preset 指定 `model` → 用它；没指定 → 继承父 `endpoint.model`；preset id 在运行期解析不到 → 既有 `TOOL_ARGS_INVALID`，**MUST NOT 回落父模型**。
4. **只换模型名**：`provider` / `base_url` / `api_key_env` 仍随父；`model/request` 仍由内核按该步 `settings.endpoint` 写（ADR-0065），本 change 不改它的形状、不加 `model/*` 事件。
5. **工具面零模型字段**：`team_spawn`（C-10）与 `subagent` 的 schema MUST NOT 出现 `model` / `tier` / `auto` 或等价字段；`SubagentRequest` MUST NOT 携带模型。
6. **无决策、无退路**：无选择函数、无按难度升降级、无失败换模型重试、无负载均衡、无 provider 切换。
7. **与权限/工具解耦**：改 preset 的 `model` MUST NOT 改变沙箱、审批模式、工具表或 `max_steps`。
8. **与 C-08 预算的关系**：预算仍按**会话**记账、上限与判定点不变；熔断后 MUST NOT 换模型续跑（那等于把预算当 router 触发器），`TEAM_BUDGET_EXCEEDED` 一字不改。

## 明确不做

- 模型 router / fallback / 自动档位 / 按任务难度分类 / 负载均衡 / provider 切换（D4、ADR-0065）。
- `[team] allowed_models`、`[team.presets.*]`、逐成员模型参数、运行中切模型、热插拔 preset（ADR-0051）。
- 跨 provider 分层（同一运行只用一个 provider 与一条出口）。
- 验收门本体（Phase 3 的另一件 `agent-verification-gate`）；`verifier` preset 只是本 change 的一个配置样例。
- 壳的「选模型 / 升档」入口；壳侧零改动（会话头已按 `model/request` 显示）。
- C-10 的 `team_*` 工具面、C-07 的消息、C-08 的预算判定。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| D4（模型分层的硬边界） | **人裁已下三条（2026-12-21）** | 本 change 是 D4 的载体；落库状态列由团队助理同步 |
| C-10 `agent-team-policy-and-roster` | 已在本基线（`team_spawn` / `team_stop` 在 `tools/team_messaging.py`） | 提供 preset 复用与工具面；本 change 只加 `model` 一位 |
| C-08 `agent-team-budget-and-limits` | 已在本基线（`TEAM_BUDGET_EXCEEDED` 在 `STOP_REASONS`） | 预算词与会话级记账是前置事实，不重定义 |
| ADR-0065（`model/request` 是每调用真相） | 已定 | 不新增 `model/selected`；preset 来源从子 `session/start.payload.preset` 追溯 |

## 改动白名单（唯一写者）

规格面：`openspec/changes/team-model-tiering/**`、`docs/verification/team-model-tiering-uat.md`。
实现面：`src/mini_harness/config/assembly.py`（`model` 位与装配期校验）、`src/mini_harness/session/assembly.py`（把 provider 事实传进 preset 编译）、`src/mini_harness/tools/subagent.py`（preset → 子 `endpoint.model`、`_deploy_facts`）、`tests/test_team_model_tiering.py`。`shell/**`、`openspec/specs/**`（归档时才 sync）、`main` 一律不碰。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | preset 绑定模型：成员子日志的 `model/request.model` 是该 preset 的模型名，父会话的同名字段不变 | `uv run pytest tests/test_team_model_tiering.py -k preset_model` |
| A2 | 无 `model` 的 preset：子 `model/request.model` 等于父的 | 同上 `-k inherit` |
| A3 | schema 冻结：`team_spawn` / `subagent` 的入参 JSON schema（含嵌套）里没有 `model` / `tier` / `auto` | 同上 `-k schema` |
| A4 | 装配期拒绝：空串 / 纯空白 / 非字符串 `model` 与 mock 下写 `model` → `CONFIG_INVALID_VALUE`；`tier` 未知键 → `CONFIG_UNKNOWN_KEY`；CLI 退出码 2、无新日志 | 同上 `-k model`、`-k mock`、`-k tier` |
| A5 | 无退路：一个被检查的成员/子会话整个日志里 `model/request.model` 只有一个取值；无 fallback 分支 | 同上 `-k no_fallback` |
| A6 | 解耦：只改 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变 | 同上 `-k decoupled` |
| A7 | 零回归：不配 `model` 时既有判据一行不改、全绿；`protocol=1`、事件词表快照不变 | 四道门禁 + `tests/test_event_vocabulary.py` |

## 回滚

`git revert` 整支 change：`model` 位、装配期校验、`_child_settings` 的端点替换与 `_deploy_facts` 的模型字段一起消失，子会话回到整盘继承父端点。已写下的 `model/request.model` 仍是合法记录（旧代码不读它做决策），日志可读、不需迁移；配了 `model` 的部署在回滚后要删掉该键，否则 `CONFIG_UNKNOWN_KEY`——这一点写进 design §7。

## 可逆性

**完全可逆**。没有 durable 格式变更、没有新事件、没有新端点、没有协议面变化、没有数据迁移；唯一持久痕迹是各会话自己日志里的 `model/request`，本 change 一个字不改它的形状。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 子会话整盘继承父 `SessionSettings`（含 `endpoint`）（`tools/subagent.py:131-184`） | measured（读码，基线 `7df16aa`） |
| `_PRESET_KEYS` 只接受 `tools` / `persona` / `skills`（`config/assembly.py:34`） | measured（读码） |
| `model/request` 记 `provider` / `model` / `base_url` / `api_key_env`（`loop/turn_loop.py`） | measured（读码） |
| `ProviderEndpoint` 是三条结伴事实（`loop/settings.py:72-82`） | measured（读码） |
| `provider = mock` 是唯一「没有端点」的入口（`session/assembly.py:186-237`） | measured（读码） |
| `[pricing]` 按模型名取单价（`metering.py:114`） | measured（读码） |
| 静态绑定是唯一合规的成本控制手段 | judged（D4 与 ADR-0065 的直接推论） |
| 壳侧零改动 | measured（`web-shell` 的「会话头」已按 `model/request` 显示） |

## DSH 对齐

**证据等级：未复核（`deferred`）**。C-09 的一手复核覆盖 1.1 与 Phase 2 的三形状（`docs/verification/agent-team-dsh-parity-review.md` §3），**不含**模型分级的赋值点；本 change 手上没有 `packages/team/*` 里 `model` 字段的一手 URL + commit，因此不写 `aligned`：

- `deferred`：preset 静态绑定模型——触发条件：拿到 DSH `packages/team/*` 或 `packages/subagent/*` 里决定子会话模型的那处赋值点（文件 + commit），再判 `aligned` 或 `simplified`。
- `deferred`：未授权模型即失败——拿到同一处赋值点后一并判。
- **mini 设计选择（不声称对齐）**：preset 表即白名单（没有独立的白名单键）；只在同 provider 内换模型名、不做跨 provider 分层。
