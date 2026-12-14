# session-model-switch：design

## 1. 端点契约（形状）

`POST /sessions/{session_id}/model`

请求体（JSON 对象，全部键可选但至少要能解析出一次完整选择）：

```json
{
  "provider": "deepseek",
  "model": "deepseek-chat",
  "base_url": "https://api.deepseek.com",
  "api_key_env": "DEEPSEEK_API_KEY",
  "window": 128000,
  "reserve": 4096,
  "fixture": "/abs/path/to/fixture.json"
}
```

- `provider` 缺省时取会话当前选择；未知名字 → `MODEL_UNAVAILABLE`。
- 端点三条（`base_url` / `model` / `api_key_env`）解析顺序：
  1. 请求体显式值；
  2. `provider` 与会话当前选择相同 → 会话当前值（含 `model`）；
  3. `PROVIDER_PRESETS[provider]` 的默认（`deepseek` / `openrouter` 有 `model` 默认，`openai` 没有）；
  4. 仍缺 → `MODEL_UNAVAILABLE`。
- 非 mock 还要求 `api_key_env` 指向的环境变量在宿主进程里非空，否则 `MODEL_UNAVAILABLE`（消息只报变量名，不报值）。非 mock 请求体带 `fixture` → `INVALID_ARGUMENT`（与创建口径一致）。
- `provider=mock`：`fixture` 同样按「请求体 → 会话当前 mock 选择（上一轮实际用过的 fixture）→ 宿主启动 fixture」解析；仍缺 → `MODEL_UNAVAILABLE`。因此「mock 会话只改 `window`」是合法请求（fixture 从会话当前值继承），而「从真实 provider 切到 mock 且不带 `fixture`」是失败。
- `window` / `reserve` 缺省时保持会话当前值；给定值必须是正整数（`window > reserve`），否则 `INVALID_ARGUMENT`。
- `fixture` 只对 mock 有意义；非 mock 带 `fixture` → `INVALID_ARGUMENT`（与创建口径一致）。
- 未知键 → `INVALID_ARGUMENT`。MUST NOT 接受 `workspace` / `session_dir` / `config` / `proxy`（服务器路径与出口事实）。

响应：

```json
{
  "selection": {
    "provider": "deepseek",
    "model": "deepseek-chat",
    "base_url": "https://api.deepseek.com",
    "api_key_env": "DEEPSEEK_API_KEY",
    "window": 128000,
    "reserve": 4096
  },
  "applies": "next_turn",
  "cursor": 42
}
```

- `selection` 是**解析后**的生效值（不含 `api_key_env` 的值，只回显变量名）。
- `applies` 恒为 `"next_turn"`：切换在轮边界生效，不在请求返回时也生效。
- 状态码：会话不存在或已结束 → `404 SESSION_NOT_FOUND`；校验失败 → 400（`MODEL_UNAVAILABLE` 表示缺模型/密钥/provider，`INVALID_ARGUMENT` 表示形状、禁用键或窗口非法）；请求体不是 JSON 对象 → `400 INVALID_ARGUMENT`；成功 → `200`。运行中会话不返回 409。
- 没有 `GET`：当前选择由 durable 记录派生（见 §4），不新增读端点。

错误码 `MODEL_UNAVAILABLE` 是新增码，按 `host-protocol`「新增带通用兜底的错误码」属加法演进，`protocol` 仍为 `1`。

## 2. 选择解析（谁在何时做什么）

```python
@dataclass(frozen=True)
class ModelSelection:          # 解析后的完整选择（进程内）
    provider: str
    model: str | None
    base_url: str | None
    api_key_env: str | None
    window: int
    reserve: int
    fixture: Path | None

@dataclass(frozen=True)
class PendingSelection:        # 已经建好的替换件，等轮边界装上去
    provider: Provider
    endpoint: ProviderEndpoint | None   # mock 为 None
    window: int
    reserve: int
    fixture: str | None         # 仅 mock；写进 SessionSettings.fixture 供日志与 resume 取
```

- `SessionSettings` 增一个内部字段 `fixture: str | None = None`（仅 mock 用，**不进 `session/start.payload`**），让 `model/request.fixture` 与 resume 从同一处取；其余字段不动。

- `select_model(handle, body, environ)`（`session/host.py`）做四件事：解析 → 校验 → **当场**建 `Provider`（复用装配层抽出的同一个建 provider 函数）→ 写入 `handle.pending`。校验失败只返回 `Failure`，不改任何状态（`pending` 与 `env` 都不动）。
- `_begin_turn`（`session/host.py`，所有轮的唯一入口：人类消息、队列消息、目标续轮）在 `create_task` 之前应用 `pending`：

```python
if handle.pending is not None:
    pending, handle.pending = handle.pending, None
    settings = replace(handle.env.settings,
                       endpoint=pending.endpoint,
                       window=pending.window,
                       reserve=pending.reserve,
                       fixture=pending.fixture)
    handle.env = replace(handle.env, provider=pending.provider, settings=settings)
    handle.settings = settings
```

- 因此：运行中的轮**整轮**仍用旧 provider（`run_turn` 在开跑时已经拿到 `env`）；切换只影响下一轮的第一个 `model/request` 起。
- 同一次轮边界上只可能有一个待生效选择：再次切换覆盖 `pending`（后者胜），不排队、不报错。
- 组件组合 `SessionComponents` 不重建：工具面、记忆、技能、上下文策略、审批门都不随模型变化。`session/start.payload.components.provider` 保持**创建时快照**，MUST NOT 因切换改写（只追加约束）；切换后的每调用真相由 `model/request` 承担。
- 装配层抽出 `build_provider(provider_name, base_url, model, api_key_env, proxy, reasoning_effort, fixture, environ) -> (Provider, ProviderEndpoint | None) | Failure`：装配期按层叠值调用，切换期按 §1 的解析值调用；两条路径的错误码与消息形状同源。
- 切换不触碰 `proxy`：出口完全是宿主启动期事实（ADR-0006），请求体里的 `proxy` 被拒。

## 3. 日志字段（`model/request`）

每条 `model/request`（普通步、`purpose: compaction`、请求级压缩后的重试步）追加：

| 字段 | 类型 | 语义 |
|---|---|---|
| `provider` | string | 该次请求实际使用的 provider 名 |
| `model` | string \| null | 端点模型名；mock 为 null |
| `base_url` | string \| null | 端点地址；mock 为 null |
| `api_key_env` | string \| null | 密钥**环境变量名**；mock 为 null |
| `window` | int | 该次请求使用的窗口预算 |
| `reserve` | int | 该次请求使用的保留预算 |
| `fixture` | string | 仅 mock：fixture 路径 |

- 这些值来自**该步实际的 `env`**，不是 `session/start` 的创建快照。
- MUST NOT 记录密钥值；`api_key_env` 只记名字（与 `session/start` 同口径）。
- 旧记录缺这些字段是**合法历史**：`fold` / `replay` / 预算 / 壳投影 MUST NOT 因此失败；需要模型的读取方按「`session/start.payload` 的 endpoint」解释。
- 新增字段 MUST NOT 改变 `fold`、`replay`、预算与入口对齐的结果；四入口对齐判据里这些字段逐项相同（同一 fixture 同一设置），不新增排除项。
- 切换本身不落事件：没有后续请求就没有这次切换的 durable 痕迹（代价见 §8）。

## 4. 读取方（壳与 resume 共用一条派生规则）

「当前选择」= 最后一条**带 `provider` 的 `model/request`** 的那组字段；没有这样的记录时，回落到 `session/start.payload` 的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`。壳侧落在 `core/session-view.ts`（或与 `pending` 同族的纯函数），resume 落在 `session/host.py`，两处只共享这条规则，不共享代码。

## 5. resume（跨重启）

`_reassemble_session` 现有恢复集来自 `session/start`。本轮在其后追加一步：在记录里找最后一条带 `provider` 的 `model/request`，用它的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve` 覆盖恢复集（只覆盖**出现过**的字段）；mock 会话再取该记录的 `fixture`。之后再 `assemble`，因此 provider 与窗口都按最后一次请求重建。`session/start` 仍是缺字段时的兜底；mock 的旧日志（无 `fixture` 字段）回落到宿主启动 fixture，与改动前一致。

## 6. 窗口与压缩（不变量 D）

- `window` / `reserve` 是选择的一部分：切换把新值写进 `env.settings`，下一轮起 `trigger_line` / `pressure_budget` / 压缩保留量全部按新值算（现有代码只读 `settings.*`，不加新参数）。
- 从大窗口切到小窗口：若装配后预算读数超过新压力预算，走既有两条路——先按新触发线尝试一次压缩，压不动或压缩后仍超 → `CONTEXT_WINDOW_EXCEEDED`（`error/context` + `step/end`），不调模型。MUST NOT 为切换新造第三路径。
- 服务端不维护「模型 → 最大上下文」表：窗口是客户端（壳的 `profiles[].window`）给的事实，服务端只校验它是正整数且大于 `reserve`。填大了由 provider 侧超限失败兜底，填小了由溢出路径如实报错。
- 触发线与压力预算都进 `model/request`（§3），因此「这一轮用的是哪个窗口」在日志里可审计；`error/context` 的 detail 仍给出三个数并排。

## 7. 壳

### 7.1 模型配置（`Settings.profiles`）

```ts
export interface Profile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  proxy: string;
  window?: number;   // 该模型的最大上下文；空表示用会话当前值
  reserve?: number;
}
```

- 设置面板「模型组合档案」增两个数字输入（`window` / `reserve`），坏值回落缺省（不写 0、不写负数）；持久化仍在 `runtime/prefs.ts`。
- `planSessionBody` 的 `window` / `reserve` 解析顺序扩成三级：**工作区 `defaults` → 该次会话选中的 profile → 全局 `settings.defaults`**（逐键取第一个有值者）；profile 是模型配置，所以排在全局默认之前。空值不出现；改工作区默认值 MUST NOT 回溯已有会话。

### 7.2 composer 模型控件

- 位置：composer 输入区下方工具行（与既有 `UsageBar` 同一行区间），`data-testid="model-select"`；显示规则与会话头一致：`model` 非空显示 `provider/model`，为空（mock）只显示 `provider`；无选择时显示 `—`。
- 形态按本批视觉口径（人裁 2026-12-14）：**图标按钮 + 浮层下拉**，不做文档流内联展开、不用纯文字按钮；尺寸、前景/背景/描边只取既有 CSS 变量，MUST NOT 引入一次性色值——否则 V5a（菜单浮层化）与 V5d（视觉 token 对齐）会把同一处再改一遍。
- 数据源：`core` 的派生规则（§4），MUST NOT 只信本地状态；刷新后从日志重建。
- 下拉项 = `Settings.profiles`；当前选择命中某条 profile（provider+model 相等）时该项高亮。没有 profiles 时下拉只显示一项「当前模型」+ 「到设置里添加模型配置」的禁用提示，MUST NOT 伪造候选。
- 选中后：`POST /api/sessions/{id}/model`，请求体取该 profile 的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`（空值不带；`proxy` 不带——出口是宿主启动期事实）。
- 成功后 composer 的模型徽标显示「<新模型> · 待生效」（`data-testid="model-pending"`），直到该会话出现一条带新 `provider+model` 的 `model/request` 才去掉；MUST NOT 在请求返回时直接宣称已生效。
- 运行中可切换（不是禁用项）；已结束会话（只读回放）禁用控件并给出 `title` 原因。
- 失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）显示人话错误，保留原选择，MUST NOT 回落、MUST NOT 自动重试、MUST NOT 改写本地 profile。
- 切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 清空画布或草稿、MUST NOT 影响工作区默认值。

### 7.3 会话头

- 「模型组合」字段来源改为 §4 的派生规则（最后一条带选择的 `model/request` → `session/start`），否则切换后会话头与 composer 会互相矛盾。
- 该字段 MUST NOT 用「当前设置」或其它会话的值补齐（既有口径不变）；缺失仍渲染 `—`。

## 8. 关键取舍与代价

1. **切换不落事件**：没有后续请求就没有切换痕迹。好处是保持 DSH 的「请求头即选择」形状、不新增 durable 类型（否则 `protocol` 要加到 2）；代价是「切了但没发消息」不可回放。有意接受（ADR-0065）。
2. **`session/start.components.provider` 会过时**：日志只追加，不能改写创建时快照。代价是审计时要看 `model/request`；已在规格里写明「创建时快照」语义。
3. **窗口由客户端给**：服务端不维护模型→窗口表，填错的窗口不会被宿主拦下。好处是不引入需要人工维护的模型元数据；代价是压缩/溢出的正确性依赖壳侧配置（ADR-0066）。
4. **切到更小窗口先报超限**：不做「自动降级到小窗口可容纳的上下文」的裁剪策略；压不动就 `CONTEXT_WINDOW_EXCEEDED`。这是人裁的当前口径，后续参考其他 harness 再议（记 `docs/CURRENT.md`）。
5. **resume 只能恢复到「最后一次实际请求」**：切换后未发消息就重启，恢复的是上一次请求的选择——与「没有痕迹」同一条代价。
6. **mock 切换带 `fixture` 且会进日志**：fixture 是宿主路径，日志已有 workspace/skill 路径，不新增秘密面；用于 E2E 与本地验证。resume 取最后一条请求的 `fixture`，更旧的 mock 日志回落宿主启动值（与改动前一致）。
7. **不做审批轴**：composer 本轮只有一个新控件，审批控件与侧栏/设置浮层在 V5b 一起做，避免 composer 二次返工。
8. **新增两个 ADR**：0065（选择载体）与 0066（窗口随选择），都满足「难回退 / 无上下文会困惑 / 真实取舍」。

## 9. 测试接缝

- **① 回合循环**：`model/request` 三处（普通、compaction、压缩重试）都带选择字段；窗口换成新值后触发线/压力预算按新值算。
- **④ 日志追加与折叠**：旧日志（无选择字段）`fold` / `replay` 结果不变；新字段不进折叠。
- **⑤ Provider 接口**：mock 两个 fixture，切换后下一轮的 provider 实例换掉（响应文本不同），切换前那一轮不变。
- **⑥ CLI 黑盒（真实 host 子进程）**：端点 404/400/200；切换后下一条消息的 `model/request` 用新值；运行中切换不打断当前轮；resume 后仍用最后一次选择；未知 provider / 缺密钥 fail-loud 且不改状态；旧日志回放仍可读。
- **壳**：`core` 派生规则（node）；composer 控件与待生效（组件测试）；E2E 用两个 fixture 跑「切换 → 下一条消息由新 fixture 回答 → 日志有两条不同 model 的请求」。
- **零协议破坏**：`git diff` 里 `src/` 无新 durable 事件类型；`protocol` 仍为 1。
