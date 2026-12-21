# team-model-tiering：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审与 D4 拍板后再展开。基线 `exp/agent-team-0.1.5@7f23008`（原 `6deba49`，已 rebase 到 exp），行号以 `7f23008` 为准。

## 1. 目标与非目标

**目标**：让「模型」成为 Team preset 的一个静态部署事实——preset 指定就用它、没指定就继承父；工具面、权限面、预算面都不因它改变，且没有任何运行期选择模型的代码路径。

**非目标**：router / fallback / 自动档位 / 负载均衡 / 跨 provider；逐成员参数；运行中切模型；验收门本体（`agent-verification-gate`）；壳的选模型入口。

## 2. 形状

### 2.1 配置（部署侧，装配期校验）

```toml
[team]
enabled = true                       # C-10 定义；默认 false
allowed_models = ["deepseek-chat", "deepseek-reasoner"]   # 本 change 新增：精确白名单

[team.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"              # 本 change 新增

[team.presets.implementer]
tools = ["read", "write", "edit", "bash"]
model = "deepseek-reasoner"
```

校验（全部在会话开始前完成，失败退出码 2、不建日志）：

| 情形 | 码 |
| --- | --- |
| `allowed_models` 不是非空字符串数组 | `CONFIG_INVALID_VALUE` |
| preset 的 `model` 不在 `allowed_models` 里 | `CONFIG_INVALID_VALUE` |
| preset 的 `model` 是空串 / 非字符串 | `CONFIG_INVALID_VALUE` |
| preset 表出现未知键 | `CONFIG_UNKNOWN_KEY` |

`allowed_models` 缺省是空数组：此时任何 preset 都 MUST NOT 写 `model`（写了就是 `CONFIG_INVALID_VALUE`），整个特性等价于关闭。

### 2.2 数据

```python
# config/assembly.py 编译产物（只读，装配期定死）
@dataclass(frozen=True)
class TeamPreset:
    tools: tuple[str, ...]
    skills: ...            # 形状归 C-10
    persona: str | None
    model: str | None      # 本 change 新增；None = 继承父

# 派发期只做一次查表（不新增决策分支）
child_endpoint = (
    parent.endpoint if preset.model is None
    else replace(parent.endpoint, model=preset.model)   # provider/base_url/api_key_env 原样
)
```

`ProviderEndpoint` 是三条结伴事实（`loop/settings.py:72-82`），本 change 只替换 `model` 一条，因此一次运行仍只有一个 provider 与一条出口。

### 2.3 落点（基线 `7f23008`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/config/load.py:10-45` | 顶层允许键表里没有 `team` | 加 `team`（`dict`）；`[team]` 的子键校验归 C-10 |
| `src/mini_harness/config/assembly.py:91-160` | preset 只接受 `tools` / `skills` / `persona` | `[team.presets.*]` 多接受 `model`，并按 §2.1 校验白名单 |
| `src/mini_harness/tools/subagent.py:124-165` | 全盘 `replace(parent, …)`，`endpoint` 原样 | 按 §2.2 只在 preset 有 `model` 时替换 `endpoint.model` |
| `src/mini_harness/tools/subagent.py:101-119` | `_deploy_facts()` 覆盖默认档、白名单、工具、persona、技能 | 加 `model`，让 `config_hash` 反映模型绑定（改模型 = 改组合事实） |
| `src/mini_harness/loop/turn_loop.py:959-985` | `model/request` 记 `endpoint.model` | **不改**：子会话的 `settings.endpoint` 已换成绑定后的端点，真相自动正确 |

## 3. 机制（谁在何时做什么）

1. 装配期：读 `[team]`，校验白名单与每个 preset 的 `model`，编译成 `TeamPreset` 表；任一不合法即失败，会话不存在。
2. 派发期：`team_spawn` / `subagent` 解析 preset（既有顺序）→ 查 `TeamPreset.model` → 有就替换子 `endpoint.model`，没有就沿用父 `endpoint` → 建子 `SessionEnv`。
3. 调用期：内核照旧把该步 `settings.endpoint` 写进 `model/request`；**没有第二处**决定模型的地方。
4. 观测期：壳的会话头按该会话日志最后一条带 `provider` 的 `model/request` 显示（既有判据），子会话被打开时（C-04）显示它自己的模型。
5. 预算期：C-08 的判定点在步末读 `usage`，与模型名无关；分层只改变「这一步是哪个模型产生的读数和费用」。

## 4. 语义

### 4.1 模型分层与 subagent preset 的关系

- **层不是枚举**：没有 `tier` 概念、没有 `fast/cheap/strong` 档位词。层 = 一个职责 preset 的部署事实（`explorer` / `implementer` / `verifier`）。
- **preset 是唯一入口**：选择模型 = 选择 preset；preset 选择本身受 `allowed_presets`（既有白名单）约束，`team_spawn` 的 `preset` 参数是枚举而不是自由字符串。
- **普通 subagent 也走同一张表**：`[subagent.presets.*]` 与 `[team.presets.*]` 各自独立（C-10 定 team 侧）；两者都只有「preset → model」这一条查表规则，MUST NOT 出现第二套解析。
- **一个 preset 一个模型**：preset 内部 MUST NOT 再按工具/步数/子任务切换模型。

### 4.2 各层工具面

| preset（职责） | 工具面（部署定，不由模型强弱推导） | 模型 |
| --- | --- | --- |
| `verifier` | 无写工具（`read` + 受控检查缝；D10 归 `agent-verification-gate`） | 可绑强模型，但**只读来自工具表，不来自模型** |
| `explorer` | 只读（`read` / `glob` / `grep`） | 可绑便宜模型 |
| `implementer` | 含写工具（`read` / `write` / `edit` / `bash`） | 可绑强模型 |

工具面与模型**两条独立轴**：把 `verifier` 的模型换成最强的那个，它的工具表不动；把 `implementer` 的模型换成最便宜的那个，它仍能写。「模型越强权限越大」的写法一律拒绝。

### 4.3 成本与失败口径

- **成本**：一次调用的费用来自 provider 回传的 `usage.cost_usd`（`provider/contract.py:66`，OpenRouter 有）；没有时按 `[pricing.<model>]` 估算（`metering.py:114`）。分层后同一次运行可能出现多个模型名，因此**任何按模型乘总 token 的估算都必须改成按每次调用的模型查表再求和**（本 change 的判据只钉「两种模型时不串算」，不改账单 UI）。
- **失败三分，互不冒充**：
  | 事实 | 表现 | 谁给 |
  | --- | --- | --- |
  | 配置不合法（模型不在白名单、未知键） | `CONFIG_INVALID_VALUE` / `CONFIG_UNKNOWN_KEY`，退出码 2，无会话 | 装配期 |
  | preset 不存在 / 未授权 | `TOOL_ARGS_INVALID`（既有词），不建子日志 | 派发期 |
  | 模型服务不可用 | `PROVIDER_ERROR` / `NETWORK_ERROR`（既有词） | 调用期 |
  | 预算超限 | `TEAM_BUDGET_EXCEEDED`（C-08），父结果不是完成 | 步末 |
  模型分级 MUST NOT 新增结果词，也 MUST NOT 把「模型不存在」写成 `PROVIDER_ERROR`（它是部署错误，不是服务故障）。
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
| S1 | ⑥ CLI 黑盒 / 配置 | 白名单外模型：退出码 2、`CONFIG_INVALID_VALUE`、无新日志；未知键：`CONFIG_UNKNOWN_KEY` | `tests/test_team_model_tiering.py` |
| S2 | ⑦ 委派 | preset 有 `model`：子 `model/request.model` 是该值，父的不变 | 同上 |
| S3 | ⑦ 委派 | preset 无 `model`：子 `model/request.model` 等于父的；未配 `[team.presets]` 时与基线逐点相同 | 同上 |
| S4 | ② 工具管线 | 工具 schema 快照里没有 `model` / `tier` / `auto`（含嵌套） | 同上 |
| S5 | ① 回合循环 / ⑦ | 熔断后不换模型：被 `TEAM_BUDGET_EXCEEDED` 收尾的成员日志里 `model/request.model` 只有一个取值 | 同上 |
| S6 | ⑤ Provider / 计量 | 一次运行两种模型：按调用模型的 `[pricing]` 求和 ≠ 用单一模型乘总 token 的那个数 | 同上 |
| S7 | ⑥ 冻结面 | `protocol=1`、`features` 两项、事件词表快照不变（无 `model/selected`） | `tests/test_event_vocabulary.py` |

**坏法清单（变异种子）**：① `model` 不校验白名单直接透传 → S1 红；② 没配 `model` 时也用父模型以外的东西（例如回落到某个内置默认）→ S3 红；③ 工具 schema 多一个 `model` 字段 → S4 红；④ 熔断后换模型重试一次 → S5 红；⑤ 成本估算用「当前模型 × 全部 token」→ S6 红；⑥ 加一个 `model/selected` 事件 → S7 红；⑦ `replace(parent.endpoint, model=…)` 顺手把 `provider` 也换成从模型名猜的那个 → S2 的 provider 断言红。

## 6. 分叉（待 D4 拍板与人裁）

- **F1 白名单位置**：`[team] allowed_models` 显式数组（**推荐**：白名单是一份可审计的部署事实，测试能钉「未授权即失败」）vs 白名单就是 preset 表里出现的模型集合（少一个键，但「授权」与「使用」混为一谈，删掉最后一个用它的 preset 就等于撤销授权）。
- **F2 配置段归属**：`[team.presets.<name>].model`（**推荐**，与 C-10 的 Team preset 同表）vs 扩展 `[subagent.presets.<id>].model`（普通 subagent 也能分层，但把 Team 的模型策略塞进子代理节，且 C-10 的 preset 表会与它分叉）。
- **F3 无父端点时（`mock`）**：preset 写了 `model` 而父 `endpoint` 是 `None`（mock）时，**推荐**装配期就失败（`CONFIG_INVALID_VALUE`：mock 下模型无意义）vs 静默忽略 preset 的 `model`。推荐前者：静默忽略会让「配了却没生效」变成不可观察。
- **F4 装配失败还是派发失败**：模型不在白名单 → 装配期失败（**推荐**：部署错误早失败，符合「非法配置不产生日志」）vs 派发期 `TOOL_ARGS_INVALID`。推荐前者；派发期只保留「preset id 运行期解析不到」这一种既有失败。

## 7. 已知代价

1. **同 provider 内分层**：只能换模型名，不能换 provider / base_url / 密钥；真正需要「强模型走 A 家、便宜模型走 B 家」时得另立 ADR（跨 provider 会引入第二条出口与第二套密钥）。
2. **改模型要重启**：preset 在装配期定死（ADR-0051 无热插拔），换档必须重启宿主；换来的是「一次运行的模型组合可预测、可审计」。
3. **回滚要改配置**：回滚后 `[team.presets.*].model` 成了未知键（`CONFIG_UNKNOWN_KEY`），部署必须同时删键；这比纯代码回滚多一步人工。
4. **模型可用性只能靠白名单挡拼写**：白名单不校验模型是否真实存在（那要联网探测），写错的白名单内模型名会在第一次调用时以 `PROVIDER_ERROR` 出现——这是 provider 的事实，不是配置错误。
5. **成本估算要按调用求和**：任何「一个模型乘总 token」的旧估算在混合模型下会算错；本 change 只钉判据，不改账单 UI（改 UI 属 `usage-metering` 的另一次变更）。

## 8. 回滚

`git revert` 整支 change：`model` 位、白名单校验、`_child_settings` 的端点替换与 `_deploy_facts` 的模型字段一起消失，子会话回到整盘继承父端点。见 §7 第 3 条的配置侧动作。

## 9. DSH 对齐

本 change 不新增 DSH 断言：模型分级的赋值点未复核（proposal §DSH 对齐的三条 `deferred` 与触发条件）。在拿到一手 URL + commit 之前，`[team] allowed_models`、同 provider 内分层都按 **mini 设计选择** 记账，MUST NOT 在后续 change 里被当成 `aligned` 引用。
