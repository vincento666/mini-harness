# session-model-switch：验证契约

## 0. 目标与证据等级

**一句话目标**：让一个已经在跑的会话在**不丢上下文、不换会话**的前提下换模型，且「这一轮用的哪个模型、哪个窗口」在日志里可查，窗口与压缩按新模型如实判定。

**可观察行为（按 seam）**：

1. 日志：每条 `model/request` 带该步实际使用的选择字段；旧日志仍可读（seam ④）。
2. 内核：切换只在轮边界生效，运行中的轮不被打断；下一轮用新 provider 与新窗口（seam ①）。
3. 协议：一个加法端点，成功回显解析后的选择，失败 fail-loud 且不改状态（seam ⑥）。
4. 壳：composer 能显示与切换模型，待生效如实，会话头、占用条与 composer 同一来源（壳组件 + E2E）。
5. 范围：`protocol` 仍为 1、没有新增 durable 事件类型、切换本身不落事件。

**证据等级**：日志/内核/端点判据 = 跑到（pytest，含真实 host 子进程）；壳 = 跑到（vitest + Playwright）；模型真的换了 = 真实应用复现（真实端点 + UAT）。

**不验什么**：

- 不验审批/沙箱热切换（未实现，V5b）。
- 不验服务端模型目录、`routable`、可用性探测（未实现）。
- 不验 reasoning effort 切换与部署默认（未实现）。
- 不验「切了但没发消息」的可回放性——这是已接受的代价（design §8 第 1 条），判据反面钉住「切换不落事件」。
- 不验窗口值与模型真实最大上下文是否相等（客户端填错不被宿主拦，design §8 第 3 条），只验「按配置值工作」。
- 不验 mock 在两个宿主进程之间的 fixture 记忆（旧日志回落宿主启动值，design §8 第 6 条）。

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## 日志字段（`model/request`）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 普通步带选择 | 从 `session/start` 抄创建时的值；用 `env.settings.endpoint` 但漏 provider；只在首条请求上写 | 创建后用 mock 切到 fixture B 并发一条消息 → 该 `model/request` 的 `provider` 是 `"mock"`、`fixture` 指向 B；切换前那条指向 A；同一会话两条记录的 `provider` 都是字符串 |
| 三处都带 | 只改普通步，compaction 与压缩重试漏改；压缩请求写空 `tool` 但漏选择字段；重试步复用上一条的 payload | 触发一次装配内压缩 → 带 `purpose: compaction` 的 `model/request` 同组字段齐全且 `window` 等于该轮设置；压缩后重试步的记录与正式步字段相同 |
| 密钥不落盘 | 把密钥值写进 payload；把 `api_key_env` 写成 `api_key` 的解析值；在 `detail` 里回显密钥 | 全日志全文不含环境变量里的密钥值；`api_key_env` 只出现变量名；`model/request` 的 `base_url` 不含 userinfo（`@` 前的凭据段） |
| 旧日志可读 | 缺字段被当成损坏；读取方对缺字段补默认模型；旧 mock 记录按空 fixture 解释 | 手写一份只有 `{step_id, tools}` 的 `model/request` → `fold` 成功、`replay` 退出码 0、预算读数与改动前相同；旧 mock 记录按宿主启动 fixture 解释 |
| 不进折叠 | 新字段被当成 assistant 消息；`window` 被记进 usage 聚合；`fixture` 进模型上下文 | 折叠后的 messages 与改动前逐点相同；usage 聚合逐桶相同；`context/assembled` 不含这些字段 |

## 端点（真实 host 子进程）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 成功回显 | 回显请求体而不是解析结果（缺省项为空）；回显密钥值而不是变量名；`applies` 写成 `"immediate"` | 只发 `{provider:"deepseek", model:"deepseek-chat"}`（环境里已有密钥）→ `selection.base_url` 是 `https://api.deepseek.com`、`selection.window` 等于会话当前值、`selection.api_key_env` 是变量名、`applies` 是 `"next_turn"` |
| 未知 provider | 静默回落旧 provider；返回 200 但实际没换；返回 500 | `{provider:"nope"}` → 400 `MODEL_UNAVAILABLE`；随后一条消息的 `model/request.provider` 仍是旧值 |
| 缺密钥 | 只报 500；写入空密钥继续；detail 回显密钥值 | `{provider:"openrouter", api_key_env:"MISSING_KEY"}` 且该变量未设 → 400 `MODEL_UNAVAILABLE`，detail 含变量名、不含值 |
| 缺 model | 用空串继续装配；拿 `session/start.model` 兜底 | `{provider:"openai"}`（openai 预设无 model 默认）→ 400 `MODEL_UNAVAILABLE`，会话状态不变 |
| mock 缺 fixture | 沿用宿主启动时的 fixture 假装成功；把 fixture 当可选 | 会话当前是真实 provider、宿主启动时没有 fixture，切 `{provider:"mock"}` → 400 `MODEL_UNAVAILABLE`；当前已是 mock 且只改 `window` → 200（fixture 从会话当前值继承）；宿主启动时有 fixture 时切 mock 且不带 → 200 且用宿主的 fixture |
| 坏窗口 | 接受 0 / 负数 / `window <= reserve`；把坏值夹到下限 | 三种各返回 400 `INVALID_ARGUMENT`，且下一条消息的 `model/request.window` 不变 |
| 禁用键 | 接受 `proxy` / `workspace`；接受后静默忽略 | `{provider:"mock", fixture:"…", proxy:"http://x"}` → 400 `INVALID_ARGUMENT`；日志与 `session/start` 里没有任何代理变化 |
| 不存在/已结束 | 200 假装成功；404 但写了日志 | 不存在的 id → 404 `SESSION_NOT_FOUND` 且 `last_seq` 不变；对 `ended` 会话 → 404 |
| 只加一个端点 | 顺手加 `GET .../model`；新增其它路径 | 冻结端点清单只多出 `POST /sessions/{id}/model`；同路径 `GET` 是 405；清单外路径仍是 route-missing 404 |
| 运行中可调用 | 返回 409 要求先停轮；请求挂起等本轮结束 | 轮进行中发请求 → 立即 200，`turn/end` 不受影响，下一轮才换 |

## 生效边界（host）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 下一轮生效 | 切换立刻替换 `env`，当前轮下一步就用新模型；只在第一步生效；下一轮仍读 `session/start` | A 的慢 fixture 在跑时切到 B → 该轮所有 `model/request` 的 `fixture` 都是 A，`turn/end` 正常；下一轮的是 B |
| 连续切换 | 第一次的 pending 覆盖第二次；两次都排队各生效一轮 | 连续两次切换 A→B→C（同一轮间隙）→ 下一条消息用 C；只产生一轮用 C 的记录 |
| 失败不改状态 | 解析失败也写了 pending；失败时先清了旧 pending | 先切到 B（成功），再发一条失败切换到缺密钥档案 → 下一条消息用 B；紧邻的失败请求不会把会话打回 A |
| 不落事件 | 为切换新增 durable 记录；切换写 `session/start` 续条 | 成功切换后、下一条消息之前，日志 `last_seq` 与切换前相同，事件类型集合不变 |
| resume 恢复 | 回落到 `session/start`；只恢复 provider 不恢复 window；mock 丢 fixture | 从 D 切到 O 跑完一轮 → 重启宿主 → resume → 下一条消息的 `provider/model/window` 都是 O 的；mock 切到 B 后重启仍用 B |
| 组件不重建 | 切换顺带重建工具面/审批门；重写 `session/start` | 切换前后的 `session/start.payload.components` 相同；`session/start` 不新增记录 |

## 窗口（内核）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 新窗口生效 | 仍用创建时的 window；只改占用条不改预算；改 window 不改 reserve | 从 128000 切到 8000（reserve 1000）→ 下一条 `model/request.window` 是 8000、`reserve` 是 1000；触发线与压力预算按新值 |
| 先压缩后报错 | 直接调模型让 provider 报超限；不压缩就报错；压缩后不重算读数 | 上下文读数超过新压力预算且有可遮蔽段 → 先出现 `compaction/summary`；压缩后仍超 → `error/context` 的 detail 含新压力预算，该步没有 `model/request` |
| 压不动就报错 | 无可遮蔽时仍调模型；报 `error/model`；不写 `step/end` | 无可遮蔽段且超新压力预算 → `error/context` + `step/end`，无 `model/request`、无 `error/model` |

## 壳（core + 组件 + E2E）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 派生规则 | 只读 `session/start`；把第一条请求当最后一条；把 `pending` 当已生效 | 记录里 `session/start.model=M1` 且最后一条请求 `model=M2` → 显示 M2；中间一条 M3 不影响结果 |
| 旧日志回落 | 缺字段时分不清；mock 显示 `—/mock`；两条都没有时硬编默认 | 只有 `session/start` → 显示其 `model`；mock 的 `model` 为 null → 显示 `mock`（不是 `—/mock`）；两者都没有 → 显示 `—` |
| 待生效 | 请求一返回就宣称已生效；下一条 `model/request` 到了仍挂着；失败也挂 | 切换后 `model-pending` 存在；下一条 `model/request` 到达后消失；失败时不存在 |
| 运行中可切 | 控件在 running 时禁用；切换顺带取消当前轮 | `status=running` 时 `model-select` 可用；点击发出一次 `POST .../model`，`/cancel` 调用 0 次 |
| 已结束禁用 | 只读会话仍可切换；禁用后仍发请求 | `status=ended` → 控件禁用、`title` 给原因、点击不发请求 |
| 失败态 | 失败后把本地选择改掉；自动重试；弹错误横幅挡住 composer | 400 `MODEL_UNAVAILABLE` → 显示人话、控件仍是旧模型、网络里没有第二次请求 |
| 不带 proxy | 把 profile 的 proxy 也发过去；把空 `window` 发成 0 | 请求体不含 `proxy` 键，也不含空值与 0 |
| 不改会话 | 复用创建端点；切换后重新拉列表；清空画布或草稿 | 网络里只有 `POST .../model`，没有 `POST /api/sessions`；画布、草稿、`replay.active` 不变 |
| 会话头一致 | 头仍读 `session/start`；头与 composer 各用一套派生 | 切换并跑一轮后，头部模型字段与 composer 相同（mock 两条都显示 `mock`） |
| 占用条换分母 | 仍按 `session/start.window` 算；分母换了但 `title` 没换；缺新记录时不回落 | 从 128000 切到 32000 跑一轮 → 占用条 `title` 的 window 是 32000；没有带 `window` 的请求时回落 `session/start` |
| 档案坏窗口 | 坏值写 0；坏值让整条档案消失；坏值阻塞加载 | 档案 `window=0` 或 `window <= reserve` → 该键被丢弃、其它字段保留、页面正常渲染 |
| 无档案降级 | 伪造候选列表；自动发一次切换请求；把档案区做成必填 | `profiles` 为空 → 下拉只有当前模型与「到设置里添加模型配置」提示，网络里 0 次 `POST .../model`，composer 仍可发消息 |
| 新建取窗口顺序 | 只看全局默认；只看档案；工作区显式值被档案覆盖 | 档案 `window=32000`、全局默认 128000、工作区未写 → 新建请求体 `window=32000`；工作区写 8000 → 8000 |

## 范围与门禁

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 版本不变 | 顺手把 `protocol` 改 2；往 `features` 加字符串 | `GET /health` 的 `protocol` 是 `1`，`features` 仍是 `["delta","chunks"]` |
| 无新事件类型 | 新增 `session/model`；复用 `plan/mode` 记切换 | `events/vocabulary.py` 的类型集合与改动前逐项相同 |
| 门禁 | — | ruff / mypy / coverage（三条命令不可拆）/ shell test + typecheck / shell-gates / `openspec validate --all --strict` 全绿 |
