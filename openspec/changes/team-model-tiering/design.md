# team-model-tiering（D4）：design

> 成员 preset 的表形状、整表校验器 `_preset_entries`、`TeamPresetTable` / `TeamPresetEntry`、
> 派生快照与 `TeamPresetCatalog` 由本 change 的 P1/P2 落地（热重载的整表交换语义与 `rejected`
> 事件形状随 P3 `change/team-preset-hot-reload`）；本 design 只写 `model` 一位的形状、机制与
> 语义，§6 记已定裁定。**P4 已落地**：§2.3 的 `rebind_model` 一行与 §5 的 S2 线路判据已实现
> （`tests/test_team_model_tiering.py`）；§5 的 S5 / S7 判据与收尾四项仍随 P4 的收尾项，进度见
> `tasks.md` 的勾选。

## 1. 目标与非目标

**目标**：让「模型」成为成员 preset 的一个静态事实——preset 指定就用它、没指定就继承父；
工具面、权限面、预算面都不因它改变，且没有任何运行期选择模型的代码路径。

**非目标**：router / fallback / 自动档位 / 负载均衡 / 跨 provider；独立模型白名单键；
第二张成员 preset 表；`[subagent.presets]` 的模型位；逐成员参数；运行中切模型；
重定义 `[team.presets]` 的热重载机制（`team-preset-hot-reload` 的边界）。

## 2. 形状

### 2.1 配置（部署侧，装配期校验）

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"        # 本 change 新增：静态绑定

[team.presets.implementer]
tools = ["read", "write", "edit", "bash"]
model = "deepseek-reasoner"

[team.presets.reviewer]
tools = ["read"]
# 不写 model = 继承父端点模型
```

校验（全部在会话开始前完成，失败退出码 2、不建日志）：

| 情形 | 码 |
| --- | --- |
| `model` 不是字符串 | `CONFIG_INVALID_VALUE` |
| `model` 是空串或纯空白 | `CONFIG_INVALID_VALUE` |
| 父会话没有端点（`provider = mock`）而任一成员 preset 写了 `model` | `CONFIG_INVALID_VALUE` |
| 成员 preset 出现其它未知键（`tier` / `auto` / `model_name` …） | `CONFIG_UNKNOWN_KEY` |
| `[subagent.presets.<name>].model` | `CONFIG_INVALID_VALUE`，`detail` 指向 `[team.presets.<name>]` |

**「preset 表即白名单」**：写进 `[team.presets.*].model` 的模型名就是被授权的集合，MUST NOT
另立 `[team] allowed_models` 或任何第二处白名单。因此「白名单外模型」这个失败不存在；留下的
失败只有**形状**（§上表）、**归属**（mock 没有端点）与**旧键**（写在 `[subagent]` 表）三类，
都在装配期判掉。

**为什么 mock 下必须失败而不是忽略**：mock 的 `endpoint` 恒为 `None`，模型名在那里没有可替换
的对象；静默忽略会让「配了却没生效」变成不可观察。人裁取「直接失败」。

**为什么在装配期而不是派发期**：模型是部署事实，与「preset 的工具表配错」同一类；装配期失败
与既有配置失败同形（`INVALID_ARGUMENT`、退出码 2、无日志），派发期只保留「preset id 运行期
解析不到」这一种既有失败。

### 2.2 数据

```python
# tools/subagent.py：一条 preset 的编译结果（只读，派生时整体取自快照）
@dataclass(frozen=True)
class TeamPresetEntry:
    tools: tuple[str, ...]
    persona: str | None
    skill_dirs: tuple[str, ...]
    model: str | None          # 本 change 新增；缺省 = 继承父
    registry: ToolRegistry

    def facts(self) -> dict[str, Any]:
        return {..., "model": self.model}   # 进 revision / config_hash

# 派生期只做一次查表（不新增决策分支）
model = None if entry is None else entry.model
endpoint = parent.endpoint
provider = parent.provider
if model is not None:
    endpoint = replace(parent.endpoint, model=model)      # 子日志/审计面上的端点事实
    provider = rebind_model(parent.provider, model)       # 线路上真正生效的那一个
```

`ProviderEndpoint` 是三条结伴事实（`loop/settings.py`），本 change 只替换 `model` 一条，因此
一条会话仍只有一条出口。**模型在 `OpenAICompatProvider` 的构造期固定**，所以换模型必须换实例：
`rebind_model` 克隆活着的父 provider（地址、密钥、代理、重试、超时都随父），只换 `_model`。
只改 `endpoint` 会把「日志里的模型」与「线路上发的模型」拆成两个真相——UAT 抓到过一次
（成员日志写 `deepseek-chat`、请求体是父的 `deepseek-reasoner`），所以两处必须同源。
装配期已拒掉「mock + model」，所以 `model is not None` 时父端点必然存在——mock 那一支
`rebind_model` 原样返回，不写第二条分支。

### 2.3 落点（基线 `b080fbc`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/config/assembly.py` `_PRESET_KEYS` | `tools` / `persona` / `skills` | 加 `model` |
| `src/mini_harness/config/assembly.py` `_preset_entries` | 收工具名 / persona / 技能目录 | 加 `models_allowed` 与 `models`；形状失败、旧键迁移提示 |
| `src/mini_harness/config/assembly.py` `build_team_presets` | 编译 `TeamPresetTable` | 加 `provider` 关键字与 mock 归属失败；每档带 `model` |
| `src/mini_harness/config/assembly.py` `TeamPresetCatalog` | 重载候选复用 `build_team_presets` | 存 `provider`，候选与装配期同一把尺 |
| `src/mini_harness/tools/subagent.py` `TeamPresetEntry` | 工具 / persona / 技能 / registry | 加 `model`；`facts()` 带它 |
| `src/mini_harness/tools/subagent.py` `_child_settings` | 全盘 `replace(parent, …)` | 有绑定时只替换 `endpoint.model`（子日志与审计面的端点事实） |
| `src/mini_harness/tools/subagent.py` `_prepare` | 从快照取 `entry` | 把 `entry.model` 传进子设置，并按它 `rebind_model` 换 provider |
| `src/mini_harness/provider/__init__.py` `rebind_model` | — | 克隆活着的 provider，只换模型（mock 原样返回） |
| `src/mini_harness/session/assembly.py` | 编译 Team 表 / 建 catalog | 传 `provider=provider_name` |
| `src/mini_harness/loop/turn_loop.py`（`model/request`） | 记该步 `settings.endpoint` | **不改**：真相自动正确 |

## 3. 机制（谁在何时做什么）

1. 装配期：`build_team_presets` 用 `_preset_entries` 逐档收 `model`，校验形状、旧键与 mock 归属；
   任一不合法即失败，会话不存在。
2. 派生期：`_prepare` 在深度/额度之后取一次 `TeamPresetTable` 快照 → 解析 preset → 取
   `entry.model` → 有就按它 `rebind_model` 换 provider 并替换子 `endpoint.model`，没有就沿用
   父 provider 与父 `endpoint` → 建子 `SessionEnv`。
3. 重载期：`TeamPresetCatalog.snapshot()` 用同一份 `provider` 事实重新校验整表；失败保持旧表
   （保持上一张好表，MUST NOT 回落旧键表）。**catalog 的事件出口与形状由 hot-reload change
   （P3 `team-preset-hot-reload`）规定**：那是「整表校验、整表交换」的语义，本 change 只钉
   「失败保持上一张好表、不回落旧表」，不在本 delta 定义 `rejected` 事件的 event 名与字段。
   新表对**下一次派生**生效；已派生成员的 provider 与 `SessionSettings.endpoint` 都已冻结，不回读。
4. 调用期：内核照旧把该步 `settings.endpoint` 写进 `model/request`；**没有第二处**决定模型。
5. 观测期：子 `session/start` 的 `model` 与 `components[subagent].config_hash` 一起作为
   「这一派生用的是哪版表」的审计锚点。
6. 预算期：C-08 的判定点在步末读 `usage`，与模型名无关；分层只改变「这一步是哪个模型产生的
   读数和费用」。

## 4. 语义

### 4.1 模型分级与 preset 的关系

- **层不是枚举**：没有 `tier` 概念、没有 `fast/cheap/strong` 档位词，也没有 `tier` 配置键
  （写了是 `CONFIG_UNKNOWN_KEY`）。层 = 一个职责 preset 的部署事实。
- **preset 是唯一入口**：选择模型 = 选择成员 preset；`team_spawn` 的 `preset` 仍受装配期可选
  id 集合 `A0` 约束（`TeamPresetCatalog.allowed`，重载不扩权）。
- **一张表管成员**：成员只读 `[team.presets.*]`；没有这张表时按 C-10 的旧键映射继续用
  `[subagent].presets`（迁移期），但旧键那里没有模型位——`model` 只属于新表。
- **一个 preset 一个模型**：preset 内部 MUST NOT 再按工具/步数/子任务切换模型。

### 4.2 各层工具面

| preset（职责） | 工具面（部署定，不由模型强弱推导） | 模型 |
| --- | --- | --- |
| `verifier` | 无写工具（`read` + 受控检查缝；D10 归 `agent-verification-gate`） | 可绑强模型，但**只读来自工具表，不来自模型** |
| `explorer` | 只读（`read` / `glob` / `grep`） | 可绑便宜模型 |
| `implementer` | 含写工具（`read` / `write` / `edit` / `bash`） | 可绑强模型 |

工具面与模型**两条独立轴**：把 `verifier` 的模型换成最强的那个，它的工具表不动；把
`implementer` 的模型换成最便宜的那个，它仍能写。「模型越强权限越大」的写法一律拒绝。

### 4.3 成本与失败口径

- **成本**：一次调用的费用来自 provider 回传的 `usage.cost_usd`；没有时按 `[pricing.<model>]`
  估算（`metering.py:114`）。分层后同一次运行可能出现多个模型名，因此任何按模型乘总 token 的
  估算都必须改成按每次调用的模型查表再求和（本 change 不碰账单 UI，只把口径写进规格）。
- **失败四分，互不冒充**：

  | 事实 | 表现 | 谁给 |
  | --- | --- | --- |
  | 配置形状不合法 / 旧键 | `CONFIG_INVALID_VALUE` / `CONFIG_UNKNOWN_KEY`，CLI 面上 `INVALID_ARGUMENT` + 退出码 2，无会话 | 装配期 / 重载 |
  | 模型配置在 mock 下无意义 | 同上（`CONFIG_INVALID_VALUE`） | 装配期 / 重载 |
  | preset 不存在 / 未授权 | `TOOL_ARGS_INVALID`（既有词），不建子日志 | 派发期 |
  | 模型服务不可用 | `PROVIDER_ERROR` / `NETWORK_ERROR`（既有词） | 调用期 |
  | 预算超限 | `TEAM_BUDGET_EXCEEDED`（C-08），父结果不是完成 | 步末 |

  模型分级 MUST NOT 新增结果词，也 MUST NOT 把「模型名写错」写成 `PROVIDER_ERROR`：白名单即
  preset 表，写错的模型名是 provider 的事实（第一次调用失败），不是配置形状错误——见 §7。
- **失败不换模型**：任何失败（含 `PROVIDER_ERROR`、含预算熔断）MUST NOT 触发换模型重试；
  重试语义完全沿用基线。

### 4.4 与 C-08 预算的关系

- **记账单位不变**：会话级，成员继承同一份部署上限、各自记账。
- **判定点不变**：每步末、写 `step/end` 之前，三个维度；分层不新增维度、不改优先级。
- **词不变**：`TEAM_BUDGET_EXCEEDED` 一字不改，`NO_CONTINUE_REASONS` 不变。
- **唯一交互**：分层改变「同样的 token 预算下谁烧得更快」，MUST NOT 改变「烧到上限会怎样」。
- **不允许的耦合**：MUST NOT 用「预算剩余」决定用哪个模型；MUST NOT 在熔断后换便宜模型续跑。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑥ CLI 黑盒 / 配置层 | 空串 / 非字符串 `model`、mock 下写 `model` → `CONFIG_INVALID_VALUE`；`tier` → `CONFIG_UNKNOWN_KEY`；CLI 退出码 2、无新日志 | `tests/test_team_model_tiering.py` |
| S2 | ⑦ 委派 × 真 HTTP | 成员 preset 有 `model`：假端点收到的请求体 `model` 是该值，`base_url` 与 `Authorization` 与父逐字相同；子 `model/request.model` 同值 | 同上 |
| S3 | ⑦ 委派 | 成员 preset 无 `model`：子 `model/request.model` 等于父的 | 同上 |
| S4 | ② 工具管线 | `subagent` / `team_spawn` 的 schema 里没有 `model` / `tier` / `auto`（含嵌套） | 同上 |
| S5 | ① 回合循环 / ⑦ | 被预算收尾的成员日志里 `model/request.model` 只有一个取值 | 同上 |
| S6 | ② 工具管线 | 只改 `model` 时子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变 | 同上 |
| S7 | ⑦ / 快照 | 改表后新派生用新模型、旧成员日志不变；只改 `model` 也换 revision | 同上 |
| S8 | ⑥ 冻结面 | `protocol=1`、`features` 两项、事件词表快照不变（无 `model/selected`） | `tests/test_event_vocabulary.py`（零改动复用） |

**坏法清单（变异种子）**：① 空串 / 纯空白 `model` 不校验直接透传 → S1 红；② mock 下静默忽略
`model` → S1 红；③ 没配 `model` 时也替换端点（例如回落到 `""`）→ S3 红；④ schema 多一个
`model` 字段 → S4 红；⑤ `_prepare` 只替换 `settings.endpoint`、不换 provider → S2 的线路断言红
（`model/request` 那一半仍绿，这正是漏判的来源）；⑥ `TeamPresetEntry.facts()` 不带 `model` →
S7 的 revision/hash 断言红；⑦ 熔断后换模型重试一次 → S5 红；⑧ 把 `[subagent.presets].model`
当合法键 → `tests/test_team_presets.py` 的迁移提示红。

## 6. 分叉（2026-12-21 人裁已定，不再讨论）

- **F1 白名单位置**：取「**preset 表即白名单**」。不新增 `[team] allowed_models`：少一个键、
  少一处会与使用漂移的授权事实；代价是「撤销某模型的授权」只能通过改/删用它的 preset 实现。
- **F2 配置段归属**：取 `[team.presets.<name>].model`（O1 的规范名，表由
  `team-preset-hot-reload` 落地）；`[subagent.presets]` 不设模型位，写了是迁移提示。
- **F3 无父端点时（`mock`）**：取**装配期失败**（`CONFIG_INVALID_VALUE`），不静默忽略。
- **F4 装配失败还是派发失败**：取**装配期失败**（含重载候选）；派发期只保留「preset id 运行期
  解析不到」这一种既有 `TOOL_ARGS_INVALID`。
- **F5 与热重载的授权冻结**：`A0`（可选 preset id）仍冻结；模型集合不是独立白名单，改表里的
  `model` 对**下一次派生**生效（这正是「model 进快照 facts」的语义）。热重载 delta 里若出现
  `M0` 措辞，以本 F1 的「preset 表即白名单」为准，由该 change 归档时修正。

## 7. 已知代价

1. **模型名拼写错误不会被装配期拦住**：白名单就是 preset 表，没有第二处「合法模型清单」可比对；
   写错的模型名在第一次调用时以 `PROVIDER_ERROR` 出现（provider 的事实，不是配置形状错误）。
2. **同 provider 内分层**：只能换模型名，不能换 provider / base_url / 密钥；跨 provider 会引入
   第二条出口与第二套密钥，需另立 ADR。
3. **改模型对运行中成员不生效**：派生即冻结（ADR-0051；表的可交换性归 P3
   `change/team-preset-hot-reload` 的 ADR）；新模型只对派生门之后的
   成员生效。换来的是「每个成员用的是哪版表」可审计。
4. **回滚要改配置**：回滚后 `[team.presets.*].model` 重新成为未知键（`CONFIG_UNKNOWN_KEY`），
   部署必须同时删键；这比纯代码回滚多一步人工。
5. **成本估算要按调用求和**：任何「一个模型乘总 token」的旧估算在混合模型下会算错；本 change
   只钉口径，不改账单 UI。

## 8. 回滚

`git revert` 整支 change：`model` 位、`models_allowed` 分支、迁移提示、`_child_settings` 的端点
替换与 `TeamPresetEntry.facts()` 的模型字段一起消失，成员回到整盘继承父端点。见 §7 第 4 条的
配置侧动作。

## 9. DSH 对齐

本 change 不新增 DSH 断言：模型分级的赋值点未复核（proposal §DSH 对齐的三条 `deferred` 与
触发条件）。在拿到一手 URL + commit 之前，「preset 表即白名单」与同 provider 内分层都按
**mini 设计选择**记账，MUST NOT 在后续 change 里被当成 `aligned` 引用。
