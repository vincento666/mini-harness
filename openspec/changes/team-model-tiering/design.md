# team-model-tiering：design

> 基线 `exp/agent-team-0.1.5@7df16aa`，行号以它为准。2026-12-21 人裁三条（preset 表即白名单 / mock 下写 `model` 失败 / 装配期拒绝）已写进下面的形状与语义，§6 只记裁定结果，不再留分叉。

## 1. 目标与非目标

**目标**：让「模型」成为部署 preset 的一个静态事实——preset 指定就用它、没指定就继承父；工具面、权限面、预算面都不因它改变，且没有任何运行期选择模型的代码路径。

**非目标**：router / fallback / 自动档位 / 负载均衡 / 跨 provider；独立模型白名单键；第二张 preset 表；逐成员参数；运行中切模型；验收门本体（`agent-verification-gate`）；壳的选模型入口。

## 2. 形状

### 2.1 配置（部署侧，装配期校验）

```toml
# 模型分级写在既有 preset 表上：C-10 已裁「Team 不新增第二张 preset 表」，
# 所以成员与普通 subagent 共用这一份。
[subagent]
allowed_presets = ["explorer", "implementer"]

[subagent.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"        # 本 change 新增：静态绑定

[subagent.presets.implementer]
tools = ["read", "write", "edit", "bash"]
model = "deepseek-reasoner"

[subagent.presets.reviewer]
tools = ["read"]
# 不写 model = 继承父端点模型
```

校验（全部在会话开始前完成，失败退出码 2、不建日志）：

| 情形 | 码 |
| --- | --- |
| `model` 不是字符串 | `CONFIG_INVALID_VALUE` |
| `model` 是空串或纯空白 | `CONFIG_INVALID_VALUE` |
| 父会话没有端点（`provider = mock`）而任一 preset 写了 `model` | `CONFIG_INVALID_VALUE` |
| preset 表出现未知键（`tier` / `auto` / `model_name` …） | `CONFIG_UNKNOWN_KEY` |

**「preset 表即白名单」**：写进 `[subagent.presets.*].model` 的模型名就是被授权的集合，MUST NOT 另立 `[team] allowed_models` 或任何第二处白名单。因此「白名单外模型」这个失败不存在；留下的失败只有**形状**（§上表）与**归属**（mock 没有端点）两类，都在装配期判掉。`[team.presets.*]` 仍是 `CONFIG_UNKNOWN_KEY`（C-10 的主规格已钉，见 `openspec/specs/config-layering/spec.md:271-293`）。

**为什么 mock 下必须失败而不是忽略**：mock 的 `endpoint` 是 `None`（`session/assembly.py:228-237`），模型名在那里没有任何含义；静默忽略会让「配了却没生效」变成不可观察——部署者以为分了层，日志里却只有一个空 model 字段。人裁取「直接失败」。

**为什么在装配期而不是派发期**：模型是部署事实，与「preset 的工具表配错」同一类；装配期失败与既有配置失败同形（`INVALID_ARGUMENT`、退出码 2、无日志），派发期只保留「preset id 运行期解析不到」这一种既有失败。运行期才发现会让一个错误配置的会话先跑起来、先花钱。

### 2.2 数据

```python
# config/assembly.py 编译产物（只读，装配期定死）
@dataclass(frozen=True)
class DefaultSubagentPolicy:
    ...
    models: Mapping[str, str] = field(default_factory=dict)   # 本 change 新增；缺键 = 继承父

# 派发期只做一次查表（不新增决策分支）
bound = None if preset is None else self.models.get(preset)
endpoint = parent.endpoint
if bound is not None:
    endpoint = replace(parent.endpoint, model=bound)   # provider/base_url/api_key_env 原样
```

`ProviderEndpoint` 是三条结伴事实（`loop/settings.py:66-82`），本 change 只替换 `model` 一条，因此一次运行仍只有一个 provider 与一条出口。装配期已拒掉「mock + model」，所以 `bound is not None` 时父端点必然存在——这一条用一句 assert 钉住，不写第二条运行期分支。

### 2.3 落点（基线 `7df16aa`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/config/assembly.py:34` | `_PRESET_KEYS` = `tools` / `persona` / `skills` | 加 `model` |
| `src/mini_harness/config/assembly.py:84-190` | `_presets` 收工具名 / persona / 技能目录 | 收 `models`；空串 / 纯空白 / 非字符串与 mock 都是 `CONFIG_INVALID_VALUE` |
| `src/mini_harness/config/assembly.py:199-213` | `build_subagent_policy(raw, skills, *, recall_enabled)` | 加 `provider` 关键字，把「父会话有没有端点」传进编译 |
| `src/mini_harness/session/assembly.py:448-452` | 调 `build_subagent_policy` 时 provider 名已在手（`:335`） | 传 `provider=provider_name` |
| `src/mini_harness/tools/subagent.py:76-122` | `DefaultSubagentPolicy` 与 `_deploy_facts` | 加 `models` 字段；`_deploy_facts` 每档带 `model`，`config_hash` 随绑定变化 |
| `src/mini_harness/tools/subagent.py:131-184` | `_child_settings` 全盘 `replace(parent, …)`，`endpoint` 原样 | preset 有 `model` 时只替换 `endpoint.model` |
| `src/mini_harness/loop/turn_loop.py`（`model/request`） | 记该步 `settings.endpoint` | **不改**：子会话的 `settings.endpoint` 已换成绑定后的端点，真相自动正确 |

## 3. 机制（谁在何时做什么）

1. 装配期：读 `[subagent]`，逐档收 `model`，校验形状与 mock 归属；任一不合法即失败，会话不存在。
2. 派发期：`team_spawn` / `subagent` 解析 preset（既有顺序：显式 `preset` / `agent_preset` → 默认档）→ 查 `models` → 有就替换子 `endpoint.model`，没有就沿用父 `endpoint` → 建子 `SessionEnv`。
3. 调用期：内核照旧把该步 `settings.endpoint` 写进 `model/request`；**没有第二处**决定模型的地方。
4. 观测期：壳的会话头按该会话日志最后一条带 `provider` 的 `model/request` 显示（既有判据），子会话被打开时显示它自己的模型。
5. 预算期：C-08 的判定点在步末读 `usage`，与模型名无关；分层只改变「这一步是哪个模型产生的读数和费用」。

## 4. 语义

### 4.1 模型分层与 preset 的关系

- **层不是枚举**：没有 `tier` 概念、没有 `fast/cheap/strong` 档位词，也没有 `tier` 配置键（写了是 `CONFIG_UNKNOWN_KEY`）。层 = 一个职责 preset 的部署事实（`explorer` / `implementer` / `verifier`）。
- **preset 是唯一入口**：选择模型 = 选择 preset；`subagent` 的 `agent_preset` 与 `team_spawn` 的 `preset` 都受既有 `allowed_presets` 约束（`config/assembly.py:164-171`），是枚举而不是自由字符串。
- **一张表管两种会话**：Team 成员与普通 subagent 共用 `[subagent].presets`（C-10 §2.1），因此「preset → model」只有一条查表规则，MUST NOT 出现第二套解析。
- **一个 preset 一个模型**：preset 内部 MUST NOT 再按工具/步数/子任务切换模型。

### 4.2 各层工具面

| preset（职责） | 工具面（部署定，不由模型强弱推导） | 模型 |
| --- | --- | --- |
| `verifier` | 无写工具（`read` + 受控检查缝；D10 归 `agent-verification-gate`） | 可绑强模型，但**只读来自工具表，不来自模型** |
| `explorer` | 只读（`read` / `glob` / `grep`） | 可绑便宜模型 |
| `implementer` | 含写工具（`read` / `write` / `edit` / `bash`） | 可绑强模型 |

工具面与模型**两条独立轴**：把 `verifier` 的模型换成最强的那个，它的工具表不动；把 `implementer` 的模型换成最便宜的那个，它仍能写。「模型越强权限越大」的写法一律拒绝。

### 4.3 成本与失败口径

- **成本**：一次调用的费用来自 provider 回传的 `usage.cost_usd`（`provider/contract.py:66`，OpenRouter 有）；没有时按 `[pricing.<model>]` 估算（`metering.py:114`）。分层后同一次运行可能出现多个模型名，因此**任何按模型乘总 token 的估算都必须改成按每次调用的模型查表再求和**（本 change 不碰账单 UI，只把这条口径写进规格）。
- **失败四分，互不冒充**：
  | 事实 | 表现 | 谁给 |
  | --- | --- | --- |
  | 配置形状不合法（空串 / 非字符串 / 未知键） | `CONFIG_INVALID_VALUE` / `CONFIG_UNKNOWN_KEY`，CLI 面上是 `INVALID_ARGUMENT` + 退出码 2，无会话 | 装配期 |
  | 模型配置在 mock 下无意义 | 同上（`CONFIG_INVALID_VALUE`） | 装配期 |
  | preset 不存在 / 未授权 | `TOOL_ARGS_INVALID`（既有词），不建子日志 | 派发期 |
  | 模型服务不可用 | `PROVIDER_ERROR` / `NETWORK_ERROR`（既有词） | 调用期 |
  | 预算超限 | `TEAM_BUDGET_EXCEEDED`（C-08），父结果不是完成 | 步末 |
  模型分级 MUST NOT 新增结果词，也 MUST NOT 把「模型名写错」写成 `PROVIDER_ERROR`：白名单即 preset 表，写错的模型名是 provider 的事实（第一次调用失败），不是配置形状错误——这条写在 §7 的代价里。
- **失败不换模型**：任何失败（含 `PROVIDER_ERROR`、含预算熔断）MUST NOT 触发换模型重试；重试语义完全沿用基线。

### 4.4 与 C-08 预算的关系

- **记账单位不变**：会话级（C-08 design §7.3），成员继承同一份部署上限、各自记账。
- **判定点不变**：每步末、写 `step/end` 之前，三个维度（token / 墙钟 / 步数）；分层不新增维度、不改优先级（`ABORTED` / `FENCE_DENIED` 先判，预算词压过 `MAX_STEPS` 与 `MODEL_COMPLETED`）。
- **词不变**：`TEAM_BUDGET_EXCEEDED` 一字不改，`NO_CONTINUE_REASONS` 不变。
- **唯一交互**：分层改变「同样的 token 预算下谁烧得更快」，MUST NOT 改变「烧到上限会怎样」；把一个 preset 换成更贵的模型，不改上限也不自动降档。
- **不允许的耦合**：MUST NOT 用「预算剩余」决定用哪个模型（那是 router）；MUST NOT 在熔断后换便宜模型续跑。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑥ CLI 黑盒 / 配置层 | 空串 / 非字符串 `model`、mock 下写 `model` → `CONFIG_INVALID_VALUE`；`tier` → `CONFIG_UNKNOWN_KEY`；CLI 退出码 2、无新日志 | `tests/test_team_model_tiering.py` |
| S2 | ⑦ 委派 | preset 有 `model`：子 `model/request.model` 是该值，父的不变，其余三个端点字段与父逐字相同 | 同上 |
| S3 | ⑦ 委派 | preset 无 `model`：子 `model/request.model` 等于父的 | 同上 |
| S4 | ② 工具管线 | `subagent` / `team_spawn` 的 schema 里没有 `model` / `tier` / `auto`（含嵌套） | 同上 |
| S5 | ① 回合循环 / ⑦ | 被预算收尾的子会话日志里 `model/request.model` 只有一个取值 | 同上 |
| S6 | ② 工具管线 | 只改 `model` 时子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变；`config_hash` 随 `model` 变 | 同上 |
| S7 | ⑥ 冻结面 | `protocol=1`、`features` 两项、事件词表快照不变（无 `model/selected`） | `tests/test_event_vocabulary.py`（零改动复用） |

**坏法清单（变异种子）**：① 空串 / 纯空白 `model` 不校验直接透传 → S1 红；② mock 下静默忽略 `model` → S1 红；③ 没配 `model` 时也替换端点（例如回落到 `""`）→ S3 红；④ schema 多一个 `model` 字段 → S4 红；⑤ `replace(parent.endpoint, model=…)` 顺手把 `provider` 换成从模型名猜的那个 → S2 的 provider 断言红；⑥ `_deploy_facts` 不带 `model` → S6 的 `config_hash` 断言红；⑦ 熔断后换模型重试一次 → S5 红。

## 6. 分叉（2026-12-21 人裁已定，不再讨论）

- **F1 白名单位置**：取「**preset 表即白名单**」。不新增 `[team] allowed_models`：少一个键、少一处会与使用漂移的授权事实；代价是「撤销某模型的授权」只能通过删掉所有用它的 preset 的 `model` 键（或删 preset）来实现。
- **F2 配置段归属**：取 `[subagent.presets.<name>].model`。C-10 已裁 Team 不新增第二张 preset 表，`[team.presets.*]` 是 `CONFIG_UNKNOWN_KEY`；模型位跟着同一张表走。
- **F3 无父端点时（`mock`）**：取**装配期失败**（`CONFIG_INVALID_VALUE`），不静默忽略——静默忽略会让「配了却没生效」不可观察。
- **F4 装配失败还是派发失败**：取**装配期失败**。派发期只保留「preset id 运行期解析不到」这一种既有 `TOOL_ARGS_INVALID`。

## 7. 已知代价

1. **模型名拼写错误不会被装配期拦住**：白名单就是 preset 表，没有第二处「合法模型清单」可比对；写错的模型名在第一次调用时以 `PROVIDER_ERROR` 出现（provider 的事实，不是配置形状错误）。要提前挡住只能联网探测模型列表，那会把部署期变成网络依赖。
2. **同 provider 内分层**：只能换模型名，不能换 provider / base_url / 密钥；真正需要「强模型走 A 家、便宜模型走 B 家」时得另立 ADR（跨 provider 会引入第二条出口与第二套密钥）。
3. **改模型要重启**：preset 在装配期定死（ADR-0051 无热插拔），换档必须重启宿主；换来的是「一次运行的模型组合可预测、可审计」。
4. **回滚要改配置**：回滚后 `[subagent.presets.*].model` 成了未知键（`CONFIG_UNKNOWN_KEY`），部署必须同时删键；这比纯代码回滚多一步人工。
5. **成本估算要按调用求和**：任何「一个模型乘总 token」的旧估算在混合模型下会算错；本 change 只钉口径，不改账单 UI（改 UI 属 `usage-metering` 的另一次变更）。

## 8. 回滚

`git revert` 整支 change：`model` 位、装配期校验、`_child_settings` 的端点替换、`_deploy_facts` 的模型字段与 `build_subagent_policy` 的 `provider` 参数一起消失，子会话回到整盘继承父端点。见 §7 第 4 条的配置侧动作。

## 9. DSH 对齐

本 change 不新增 DSH 断言：模型分级的赋值点未复核（proposal §DSH 对齐的三条 `deferred` 与触发条件）。在拿到一手 URL + commit 之前，「preset 表即白名单」与同 provider 内分层都按 **mini 设计选择** 记账，MUST NOT 在后续 change 里被当成 `aligned` 引用。
