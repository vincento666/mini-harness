# team-model-tiering（Agent Team Phase 3）：proposal

> 基线 `exp/agent-team-0.1.5@7f23008`（原 `change/agent-team-c09-dsh-parity@6deba49`，已 rebase 到 exp）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/team-model-tiering-uat.md`。
> 仓内 id 取 `docs/agent-team/01-roadmap.md` §3.3 的 2026-12-20 口径变更（原 `agent-team-model-tiering` → `team-model-tiering`），不另编号。

## 术语

- **模型分级**：给 Team 的每个 preset 静态绑一个模型名，部署期一次定死。
- **preset**：部署配置里的一整套「工具面 + 技能 + persona（+ 本 change 的模型）」，按职责命名。
- **父端点**：父会话生效的 `ProviderEndpoint`（`base_url` / `model` / `api_key_env`）。

## Why

Phase 3 只剩模型分级（预算与熔断已前移到 C-08），而今天「谁用什么模型」只有整进程一个答案：

1. **子会话整盘继承父端点**：`_child_settings` 用 `replace(parent, …)` 全盘复制 `SessionSettings`（`src/mini_harness/tools/subagent.py:124-165`），`endpoint` 也在其中，所以成员只能跟父用同一个模型。
2. **preset 没有模型位**：`[subagent.presets.<id>]` 只接受 `tools` / `skills` / `persona`（`src/mini_harness/config/assembly.py:91-160`）；`[team.presets.*]` 由 C-10 定义，同样没有模型位。
3. **成本口径说不出「哪一层烧的」**：`model/request` 已是每调用真相（ADR-0065），但一次运行里只会出现一个模型名，费用与失败都归不到层上；而按价格/难度自动选模型是明令禁止的（D4、ADR-0065），所以**静态绑定是唯一允许的补法**。

不做的后果：团队只有一种推理档位，验证器与实现者同模型（Phase 3 的信任层因此缺一半）；`[pricing]` 的按模型估算（`src/mini_harness/metering.py:114`）永远只命中一行。

## What Changes

1. **配置位**：`[team.presets.<name>].model`（非空字符串）+ `[team] allowed_models`（精确白名单数组）。preset 写模型但不在白名单里 → `CONFIG_INVALID_VALUE`；preset 表的未知键 → `CONFIG_UNKNOWN_KEY`；都在会话开始前以退出码 2 结束、不建日志。
2. **解析规则只有一个**：preset 指定 `model` → 用它；没指定 → 继承父 `endpoint.model`；preset 解析不到 → `TOOL_ARGS_INVALID`（既有词），**MUST NOT 回落父模型**。
3. **只换模型名**：`provider` / `base_url` / `api_key_env` 仍随父，本 change 不做跨 provider 分层。
4. **工具面零模型字段**：`team_spawn`（C-10）与 `subagent` 的 schema MUST NOT 出现 `model` / `tier` / `auto` 或等价字段；`SubagentRequest` MUST NOT 携带模型。
5. **无决策、无退路**：无选择函数、无按难度升降级、无失败换模型重试、无负载均衡、无 provider 切换；不新增 `model/*` 事件，`model/request` 仍是每调用真相。
6. **与权限/工具解耦**：改 preset 的 `model` MUST NOT 改变沙箱、审批模式、工具表或 `max_steps`。
7. **与 C-08 预算的关系**：预算仍按**会话**记账、上限与判定点不变；分层只改「谁在烧」，MUST NOT 改 `TEAM_BUDGET_EXCEEDED` 的词、判定时机与优先级；熔断后 MUST NOT 换模型续跑（那等于把预算当 router 触发器）。

## 明确不做

- 模型 router / fallback / 自动档位 / 按任务难度分类 / 负载均衡 / provider 切换（D4、ADR-0065）。
- 逐成员模型参数、运行中切模型、热插拔 preset（ADR-0051）。
- 跨 provider 分层（同一运行只用一个 provider 与一条出口）。
- 验收门本体（Phase 3 的另一件 `agent-verification-gate`）；`verifier` preset 只是本 change 的一个配置样例。
- 壳的「选模型 / 升档」入口；壳侧零改动（会话头已按 `model/request` 显示，`openspec/specs/web-shell/spec.md:159` 的「会话头」）。
- C-10 的 `team_*` 工具面、C-07 的消息、C-08 的预算判定。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| D4（模型分层的五条硬边界） | **待拍板**（`docs/agent-team/03-decisions-and-risks.md:15`） | 本 change 是 D4 的载体；**D4 不拍板不进入 apply**（Phase 3 的 DoR，`03` §6） |
| C-10 `agent-team-policy-and-roster` | 同步 propose | 提供 `[team.presets.*]` 与 `team_spawn`；**本 change 串行在 C-10 之后**（同写 config 节与派发面） |
| C-08 `agent-team-budget-and-limits` | 本分支已含（代码在，未归档） | 预算词与会话级记账为本 change 的前置事实，不重定义 |
| ADR-0065（`model/request` 是每调用真相） | 已定 | 不新增 `model/selected`；preset 来源从 `tool/call` 与子 `session/start.payload.preset` 追溯 |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/team-model-tiering/**` 与 `docs/verification/team-model-tiering-uat.md`。`src/**`、`shell/**`、`tests/**`、`openspec/specs/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支）：`src/mini_harness/config/assembly.py`（`[team.presets.*].model` 与白名单校验）、`src/mini_harness/config/load.py`（顶层键 `team`）、`src/mini_harness/tools/subagent.py`（preset → 子 `endpoint` 的解析）、`tests/test_team_model_tiering.py`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | preset 绑定模型：成员子日志的 `model/request.model` 是该 preset 的模型名，父会话的同名字段不变 | `uv run pytest tests/test_team_model_tiering.py -k preset_model` |
| A2 | 无 `model` 的 preset：子 `model/request.model` 等于父的 | 同上 `-k inherit` |
| A3 | schema 冻结：`team_spawn` / `subagent` 的入参 JSON schema 里没有 `model` / `tier` / `auto`（含嵌套对象） | 同上 `-k schema` |
| A4 | 白名单外模型：装配期 `CONFIG_INVALID_VALUE`、退出码 2、会话目录无新日志；preset 表未知键 → `CONFIG_UNKNOWN_KEY` | `uv run pytest tests/test_team_model_tiering.py -k allowlist` |
| A5 | 无退路：被预算熔断的成员，其日志里只出现过一个 `model` 值；熔断后不出现第二个模型的 `model/request` | 同上 `-k no_fallback` |
| A6 | 解耦：只改 preset 的 `model` 时，子会话的 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变 | 同上 `-k decoupled` |
| A7 | 零回归：不配 `[team.presets.*].model` 时既有判据一行不改、全绿；`protocol=1`、事件词表快照不变 | 四道门禁 + `tests/test_event_vocabulary.py` |

## 回滚

`git revert` 整支 change：`model` 位与白名单校验消失、子会话回到整盘继承父端点。已写下的 `model/request.model` 仍是合法记录（旧代码不读它做决策），日志可读、不需迁移；配了 `model` 的部署在回滚后要么删掉该键（否则 `CONFIG_UNKNOWN_KEY`），要么按旧形状重写配置——这一点写进 design §7。

## 可逆性

**完全可逆**。没有 durable 格式变更、没有新事件、没有新端点、没有协议面变化；唯一持久痕迹是各会话自己日志里的 `model/request`，本 change 一个字不改它的形状。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 子会话整盘继承父 `SessionSettings`（含 `endpoint`）（`tools/subagent.py:124-165`） | measured（读码，基线 `7f23008`） |
| `[subagent.presets.*]` 只接受 `tools` / `skills` / `persona`（`config/assembly.py:91-160`） | measured（读码） |
| `model/request` 已记 `provider` / `model` / `base_url` / `api_key_env`（`loop/turn_loop.py:959-985`） | measured（读码） |
| `ProviderEndpoint` 是三条结伴事实（`loop/settings.py:72-82`） | measured（读码） |
| `[pricing]` 按模型名取单价（`metering.py:114`） | measured（读码） |
| 静态绑定是唯一合规的成本控制手段 | judged（D4 与 ADR-0065 的直接推论） |
| 壳侧零改动 | measured（`web-shell` 的「会话头」已按 `model/request` 显示；判据见 `openspec/specs/web-shell/spec.md:161`） |

## DSH 对齐

**证据等级：未复核（`deferred`）**。C-09 的一手复核覆盖 1.1 与 Phase 2 的三形状（`docs/verification/agent-team-dsh-parity-review.md` §3），**不含**模型分级的赋值点；本 change 手上没有 `packages/team/*` 里 `model` 字段的一手 URL + commit，因此不写 `aligned`：

- `deferred`：preset 静态绑定模型——触发条件：拿到 DSH `packages/team/*` 或 `packages/subagent/*` 里决定子会话模型的那处赋值点（文件 + commit），再判 `aligned` 或 `simplified`。
- `deferred`：模型白名单与「未授权即失败」——同上。
- **mini 设计选择（不声称对齐）**：只在同 provider 内换模型名、不做跨 provider 分层；`[team] allowed_models` 是 mini 自定的白名单位。
