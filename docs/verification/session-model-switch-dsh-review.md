# session-model-switch：契约与对齐复核（apply 前）

**总判决：GAPS**（high severity gap 5 条）

复核输入：proposal / design / tasks / verification-contract / 四份 delta spec、UAT 骨架、`docs/process/devops-loop.md` §0.4、`docs/reference/dsh-alignment-checklist.md`、现行主规格与相关实现文件（只读）。一手资料：npm 包页 `@deepseek-ai/dsh-agent-default-model@0.1.0-rc.6` 与 `@hydra1902/harness-host-apiproxy@0.1.1-rc.2`（后者是 `MaiHongPhong1902/Hydra-Harness` fork 镜像，非官方上游）。

## §1 六项检查

| 项 | 结论 | 依据与 gap |
|---|---|---|
| ① 可追溯 | **GAPS** | 主体对得上：design §1–§7 的每条 SHALL 基本在契约里有一行（端点 9 行、生效边界 6 行、窗口 3 行、日志 5 行、壳 9 行）。缺口（medium）：§7.1「档案 `window` 坏值丢弃 / 刷新保留」与 §7.2「MUST NOT 清空画布、草稿」「无档案时只显示当前模型」在 `verification-contract.md` 壳段没有判据行（只在 `tasks.md` 5.1 与 UAT U9）；（low）§1 末尾「`selection` 只回显变量名」只有「缺密钥」行间接覆盖。 |
| ② 可证伪 | **GAPS** | 无同义反复行，但两处无法判真假：design §1「`provider=mock` 必须有 `fixture`」与同节「端点三条缺省取会话当前值」在 mock 上冲突——「只改 `window` 的 mock 切换」是否合法未定义，契约也没有这一行（medium）；design §7.1「`planSessionBody` 把 **profile** 的 `window`/`reserve` 带进新建请求体」与 tasks 5.2 / 契约「工作区 `defaults` 显式值优先」不是同一件事，按 profile 还是按 settings 默认取数无法判定（medium）。 |
| ③ 坏法覆盖 | **GAPS** | 契约整体坏法充足，但按「每条判据 ≥3 个坏法」抽查最弱行不达标（medium）：日志段 5 行里 3 行只有 1 个坏法（「三处都带」「密钥不落盘」「不进折叠」），壳段 9 行里 8 行只有 1 个（「派生规则」「旧日志回落」「待生效」「运行中可切」「已结束禁用」「失败态」「不带 proxy」「不改会话」）。变异种子密度不足以覆盖「改了但看起来对」的中间态。 |
| ④ 范围 | **PASS（附一条 low）** | `不验什么` 5 条明确、无实现细节混入。low：未排除「窗口占用条的分母来源」，而它正是本次会失效的既有判据（见 §3 H5）。 |
| ⑤ 可读 | **PASS** | 目标那一句「不丢上下文、不换会话的前提下换模型，且这一轮用的哪个模型、哪个窗口在日志里可查」非实现者可懂。 |
| ⑥ 对齐 | **GAPS** | 大部分机制能指到一手赋值点（选择三层解析、下一次 prompt assembly 生效、开轮前 `model-unavailable`、运行中可调用、`session.models`/`routable`、部署默认 `saveSelection`）。两处不准（low/medium）：① 提案称 DSH「请求头是 RPC 帧」，一手 README 原文是 “the session's latest logged `request/header`”——是**日志记录**而非帧，这一误述削弱了「DSH 有进程内层可读」的对比论证；② 「非 mock 缺密钥」是 mini 主动加的校验，一手 README 明确 “does not validate catalog membership … consumer that actually opens a model request owns availability diagnostics”，提案未把它标成「无对照」。 |

## §2 DSH 十项

| # | 项 | DSH 怎样 | mini 怎样 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | `ModelSelection{provider, model, reasoningEffort?}`；目录与 `routable` 另一路 | `{provider, model, base_url, api_key_env, window, reserve}`，mock 加 `fixture` | simplified：无 effort、加窗口与 fixture、无目录；代价=审计面不同，触发条件=要切 effort 时 |
| 2 | 机制 | 每次访问三层解析（进程内 → 最近一条 logged `request/header` → 部署默认），`selectModel` 在下一次 prompt assembly 生效 | 两层派生（最近一条 `model/request` → `session/start`），`_begin_turn` 应用 `pending` | simplified：缺进程内层与部署默认层；代价=「切了没发消息」无痕（U7）；触发条件=需要未发消息即可读的当前选择时 |
| 3 | 语义 | 不可用 provider / 不支持的 effort → `model-unavailable`（RPC 错误分支）；未收录模型仍接受 | `MODEL_UNAVAILABLE` + 400；旧日志缺字段回落 `session/start` | simplified：本仓把「缺字段=合法历史」写成显式规则（DSH 靠 header 自带）；代价=回落源缺 `fixture`（见 §4 M1） |
| 4 | 不变量 | A/F 靠 header 落日志 | 只往 `model/request` 追字段、不新增 durable 类型；`components.provider` 保持创建快照 | aligned（A、F 都守住），但 F 的代价是切换本身不可见（design §8.1） |
| 5 | 面 | `session.models` 同时给 current、目录、`routable`、失败 | 只从日志派生 current；目录归壳侧 `profiles` | simplified：客户端无法判 provider 是否可服务；触发条件=要做可用性探测/目录时（已 deferred） |
| 6 | 失败与降级 | 存储失败只记日志、不回滚会话选择；非法输入 `model-unavailable` | 校验失败 `pending` 与 `env` 都不动，不回落不重试 | aligned（存储那一路 mini 无部署默认 → deferred） |
| 7 | 组合与扩展 | 组件/设置层叠加载 | 组件不重建，只换 provider 实例，`build_provider` 单点 | aligned |
| 8 | 资源与约束 | 窗口由 adapter/catalog 侧决定（一手材料未给窗口字段） | 窗口由客户端携带，服务端只校验正整数与 `window > reserve` | simplified/deferred：无服务端窗口表；代价=填错不被拦（design §8.3）；触发条件=要服务端能力表时。**窗口字段无对照**，提案已如实标注 |
| 9 | 信任与授权 | host 不持密钥，选择由客户端给 provider 名 | 密钥只从宿主进程环境读；切换拒绝 `proxy`/`workspace`/`session_dir`/`config` | aligned + 一处加法（缺密钥当场拒，无 DSH 对照，见 §1 ⑥） |
| 10 | 回放与确定性 | 选择从「最近一条 logged `request/header`」取，回放同源 | 从 `model/request` 取，缺字段回落 `session/start`；resume 取最后一条 | aligned（结构同构，差在无进程内层） |

## §3 与主规格的冲突清单

MODIFIED 完整性核对（无静默丢条款）：
- `host-protocol`「宿主协议 v1 的冻结面」：6 条 bullet 与 6 个 Scenario 全部保留，端点表加 `/model`、错误码段加 `MODEL_UNAVAILABLE` → 完整。
- `host-protocol`「协议版本策略」：加法/破坏性两表各补一项，原 3 个 Scenario 保留并新增「追加字段不改旧记录语义」→ 完整。
- `web-shell`「会话头」/「设置面板与主题」/「工作区与工作区默认值」：三段原文与 Scenario 均保留（会话头 6+1、设置 6+1、工作区 7+1），工作区段唯一删除是「（换模型 = 新会话）」，与本次人裁一致 → 完整。

冲突（会影响正确性）：

| ID | severity | 位置 | 内容 |
|---|---|---|---|
| H1 | high | delta `specs/session/spec.md`「会话内模型选择与每轮重建」第 9 段 vs `design.md` §1 第 29 行 / 契约「坏窗口」/ tasks 2.2 | session 规格把「非法窗口」列入 `MODEL_UNAVAILABLE` 一族，design 与契约都写 `INVALID_ARGUMENT`。两轴必有一红，须先定一处。 |
| H2 | high | `openspec/specs/host-api/spec.md`「错误是 JSON 信封」第 328 行 | 该条把状态↔码写成**固定对应**且「唯一例外是 `SESSION_BUSY`」，表里没有 `MODEL_UNAVAILABLE`；delta 只在 `host-protocol` 写「按通用兜底、未识别按 `INVALID_ARGUMENT` 形状呈现」，而 `host-api` 里并不存在「通用兜底」这一概念。`protocol` 仍为 1 的加法论证缺这一环，`host-api` 必须一起 MODIFIED。 |
| H3 | high | delta `specs/host-protocol/spec.md` + 未被修改的 `host-api` | `POST /sessions/{id}/model` 只进了冻结**路径清单**与 405 场景；请求体字段、`200 {selection, applies, cursor}`、400/404 映射、禁用键**没有任何 Requirement 承载**（design 不是归档后的规格）。契约里 9 行端点判据因此没有规格锚点。对照现行规格：`/messages`、`/cancel`、`/commands` 各有自己的 Requirement。 |
| H4 | high | `openspec/specs/context-budget/spec.md`「窗口预算由 window 与 reserve 两个参数决定」第 10 行 | 原文口径是「一次 run 的窗口预算」「非法值在 session 开始之前失败」「有效值 SHALL 进 `session/start`」。本次让 `window/reserve` 每轮可变、且切换后的值不进 `session/start`——「一次 run / 会话开始之前」的外延被扩大而未 MODIFIED。 |
| H5 | high | `openspec/specs/web-shell/spec.md`「计量、窗口预算与压缩呈现」第 784 行 | 「窗口占用 SHALL 以 `session/start.payload.window` 为分母」未改。切到更小窗口（本 change 的头号场景）后占用条仍按旧窗口算，与「窗口随模型」直接矛盾；delta 也没有对应用户可见口径。 |
| M7 | medium | `openspec/specs/session/spec.md`「会话级组件组合与清单」第 8 行末句 | 「组合只在会话开始时发生；运行中的会话 MUST 不受后续替换影响」是「一律」措辞，而 `session/start.payload.components` 里确有 `provider/<name>` 项（`components.py`）。delta 只在 ADDED Requirement 里声明例外、未 MODIFIED 该句 → 归档后两句并存。 |
| L5 | low | `host-api`「请求体、SSE 连接与速率上限」 | 新端点是否计入「变更类请求」120 次/分与 1 MiB 请求体上限未说明（按现状中间件大概率自动覆盖，但规格没写）。 |

## §4 实现矛盾清单

一致的断言（逐条核对过代码，不成立的反而不多）：
- 「`_begin_turn` 是所有轮的唯一入口」——一致：`submit_message` 空闲路径、`_run_turn` 收尾的队列消息、goal `continue`、`run_command` 的 `/goal resume` 四条都经它（`src/mini_harness/session/host.py`）。
- 「`_run_steps` 在轮首快照 provider/settings」——一致：`turn_loop.py` 函数开头 `provider = env.provider` / `settings = env.settings`。
- 「`model/request` 只有三处」——一致：`turn_loop.py` 的普通步、`purpose: compaction`、请求级压缩后的重试步各一处。
- 「`Provider.generate()` 不吃 model」——一致（`provider/contract.py`）。
- 「切换不改出口代理」——一致：`proxy` 只在装配期校验并进 `OpenAICompatProvider` 构造参数。
- 「会话头读 `session/start`」——一致（`shell/src/core/session-view.ts`）。
- 「`Profile` 缺 `window`/`reserve`」——一致（`shell/src/runtime/prefs.ts` 的 `Profile` 只有六字段；`window`/`reserve` 在 `SettingsDefaults` 上）。

不一致 / 不完整（按 severity）：

| ID | severity | 提案断言 | 代码事实 |
|---|---|---|---|
| M1 | medium | design §3 要求 mock 的 `model/request` 记 `fixture`、§5 要求 resume「mock 会话用 `fixture` 时同时覆盖」、event-log ADDED 要求旧记录回落 `session/start` | `fixture` 只活在 `AssemblyRequest`（瞬时）：`SessionSettings` 无该字段（`loop/settings.py`），`start_session` 的 payload 不写 `fixture`（`turn_loop.py`），`_RESUME_SETTING_FIELDS` 不含它（`session/host.py`）。→ 没有承载点，「旧日志回落 `session/start`」对 mock 无源；需明确新增 `SessionSettings.fixture`（或不写该字段并改规格）。 |
| M2 | medium | design §7.2「mock 显示 `mock`」＋ delta「会话头与 composer 一致」 | 新规则下两处都从 `provider/model` 派生，mock 的 `model` 是 `null` → 头显示 `—`，composer 按 design 显示 `mock`，自己写的「切换后头与 composer 一致」在 mock 上不成立（UAT U1「两处显示同一模型」同受影响）。 |
| M3 | medium | design §7.1「`planSessionBody` 把 profile 的 `window`/`reserve` 带进新建请求体」 | 现状 `planSessionBody` 已写 `window/reserve`，但取自 `工作区 defaults → settings.defaults`（`shell/src/core/workspaces.ts` 的 `firstNumber`），**不读 profile**；契约与 tasks 5.2 也只写「工作区显式值优先」。两处口径不同。 |
| L3 | low | 契约「成功回显」断言 `selection.base_url` 与 `window` | 未断言 `selection.api_key_env` 回显的是**变量名**（design §1 明确要求「只回显变量名」）。 |
| L4 | low | host-protocol「冻结面的变更流程」要求 seam ⑥ 用**独立硬编码**端点清单钉住新增项 | `tasks.md` 没有更新该清单测试的任务；契约「只加一个端点」有判据但没落成 task。 |
| L6 | low | 契约要求 `GET /sessions/{id}/model` 是 405 | `tasks.md` 无对应任务（2.x 只覆盖 POST 的成功/失败/生效边界）。 |

## §5 待人裁（会改变规格的分叉）

1. **`MODEL_UNAVAILABLE` 的归宿**：为它 MODIFIED `host-api`「错误是 JSON 信封」的固定映射（新增一行 400），还是放弃独立码、并入 `INVALID_ARGUMENT`。两种都会改变客户端可见面与「`protocol` 仍为 1」的论证方式。
2. **壳的窗口占用条是否随选择换分母**：保持 `session/start.payload.window`（切换后占用条失真），还是 MODIFIED `web-shell`「计量、窗口预算与压缩呈现」改为「最后一条带选择的 `model/request.window`」。
3. **mock 的 `fixture` 是否进 `session/start.payload`**：进则旧日志回落与 resume 只靠一条规则、且 `session/start` 形状变化；不进则只在 `model/request` 记、旧日志对 mock 无回落源（M1）。

## §6 未能核到的一手资料

- DSH 的 `request/header` 是否携带窗口/预算类字段：一手 README 只说明它是「latest logged」的选择载体，字段集合未给出 → 本提案「`model/request` 同记 `window/reserve`」按**无对照**记账（提案已如此记）。
- `session.selectModel` 的返回体形状：README 只写「assigns the complete selection for the next prompt assembly」，没有响应字段 → mini 的 `{selection, applies, cursor}` 属自我设计。
- `session.models` 的目录项与 `routable` 的字段级形状：只到行为描述层，未核到 schema。
- `@hydra1902/harness-host-apiproxy` 是 fork 镜像（仓库 `MaiHongPhong1902/Hydra-Harness`），不是官方上游；本复核对它的引用仅作「与官方 README 一致的第二手印证」，冲突时以 `@deepseek-ai/*` 为准。

## §7 第二轮复核（2026-12-14）

| # | 项 | 判定 | 理由 |
|---|---|---|---|
| 1 | H1 非法窗口错误码 | **PASS** | `specs/session` 第 9 段（非法窗口 → `INVALID_ARGUMENT`）、design §1（坏窗口条目）、契约「坏窗口」、tasks 2.2 四处一致；仅 design §1 末的摘要句（「校验失败 → 400 `MODEL_UNAVAILABLE`」）未跟着收窄（N4 low）。 |
| 2 | H2 `host-api` 固定映射 | **PASS** | 已 MODIFIED：`MODEL_UNAVAILABLE` 400 进固定表并加「模型选择不可用是 400」场景；host-protocol 的「按通用兜底」是对未升级客户端的说明，与表内新增不冲突。 |
| 3 | H3 端点形状有 Requirement | **PASS（附 N1/N3/N5）** | `host-api` ADDED「会话内模型选择端点」承载请求体七键、解析顺序、200/400/404、禁用键、GET 405、速率上限，与 design §1 大体逐项对上；但解析顺序里 `model` 能否从会话当前继承两处结论不同（N1）、design 响应示例漏 `api_key_env`（N3）、「非 mock 带 `fixture`」规格未定（N5）。 |
| 4 | H4 `context-budget` | **PASS** | 已 MODIFIED：保留 CLI 口径与两个原场景，新增「每轮预算取该轮值」「`session/start` 只作创建快照」「切换时非法值 400 且不改状态」；原「窗口−预留≤0」那条独立 Requirement 未被削弱。 |
| 5 | H5 占用条分母 | **PASS** | 已 MODIFIED 为「最后一条带 `window` 的 `model/request`，没有则回落 `session/start`」，13 个原场景全部保留并加「切换模型后占用条换分母」；旧日志回落写清。 |
| 6 | M1 mock `fixture` 承载 | **PASS** | session delta 第 13 段、design §5 与 §8.6、event-log delta 第 9 段、契约「旧日志可读」与「不验什么」统一成「取最后一条请求的 `fixture`，更旧日志回落宿主启动值」，不再要求 `session/start` 承载。 |
| 7 | M2 mock 显示规则 | **PASS** | design §7.2、web-shell ADDED 第 1 段与「会话头」段、契约「旧日志回落/会话头一致」统一为「`model` 非空显示 `provider/model`，为空只显示 `provider`」；`model:"mock"` 的旧固定载荷仍显示 `mock/mock`，两者不冲突。 |
| 8 | M3 `planSessionBody` 取数顺序 | **STILL-GAPS（low）** | design §7.1 与 tasks 5.2 已统一成三级（工作区 → 选中 profile → `settings.defaults`），但 web-shell「工作区与工作区默认值」仍写「两级 + `Settings`（`profiles[]` 与 `defaults`）」、未给 profile→defaults 的优先级，契约也没有对应判据行（N7）。 |
| 9 | M7 组件组合例外 | **PASS** | 未 MODIFIED 可接受：session delta 第 11 段明写本 Requirement 是「组合只在会话开始时发生」的**唯一例外**，且例外只换 `Provider` 实例与 `window`/`reserve`；旧句「运行中的会话不受后续替换影响」在该例外下仍成立（正在进行的轮不动），两句射程互补、不产生相反指令。 |
| 10 | L3/L4/L5/L6 | **PASS** | L3 契约「成功回显」加 `api_key_env` 变量名；L4 新增 task 2.6（冻结面硬编码清单）；L5 `host-api` 端点段写入 120 次/分与 1 MiB；L6 task 2.1 与 `host-api` 场景钉住同路径 `GET` 405。 |
| 11 | 可追溯 / 可证伪 / 坏法覆盖 | **PASS（附 N8）** | ③ 每条判据已足 3 个坏法（新增「运行中可调用」「占用条换分母」「档案坏窗口」三行）；② 两处歧义已销账（mock 只改 `window` 在 design §1 与契约里定义；profile 取数改三级）；① 仍缺一行「无 `profiles` 时只显示当前模型且不发请求」（规格与 UAT 有，契约没有，N8 low）。 |
| 12 | 新引入矛盾 | **GAPS（medium ×2 + low ×5）** | N1（medium）`host-api` 解析顺序允许 `model` 在 `provider` 相同时继承会话当前值，design §1「`model` 必须显式或来自预设」与之冲突——同一请求「已是 openai 且只发 `{provider:"openai"}`」两处结论相反。N2（medium）design §2 的 `PendingSelection` 与 `_begin_turn` 片段不含 `fixture`，而 §3/契约要求 mock 切换后该轮 `model/request.fixture` 是新值——按 design 实现会记旧 fixture、契约「生效边界」行会红。low：N3 design 响应示例 `selection` 缺 `api_key_env`；N4 design §1 摘要句仍把「校验失败」统称 `MODEL_UNAVAILABLE`；N5 `host-api` 未规定「非 mock 带 `fixture`」的结果；N6 proposal「composer 显示当前选择」把回落顺序写成「`session/start` → 最后一条请求」（与其余各处相反）；N7 见第 8 行。三份 delta 之间无相互冲突，delta 与现行主规格亦无新增冲突（`context-budget` 另一条「窗口−预留≤0」仍只约束 CLI 装配，与切换期 400 并行不悖）。 |

**第二轮总判决：PASS**（存活 high = 0）。仍有 2 条 medium（N1 `model` 继承口径、N2 `pending` 未携带 `fixture`）与 7 条 low，都不构成进入 apply 的阻断，但建议在 apply 前一句话补齐 N1/N2，其余随手带上。
