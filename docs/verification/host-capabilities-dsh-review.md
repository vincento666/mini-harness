# host-capabilities 契约与对齐复核（第一道，apply 之前）

- **复核对象**：OpenSpec change `host-capabilities`，分支 `change/host-capabilities`，提交 `915599e`（propose）+ `8a48510`（边界澄清）；读分支尖端即含两者。
- **复核日期**：2026-12-09
- **复核角色**：独立复核子代理，与提案撰写者不共享上下文；只读复核，未改工作树任何已有文件。
- **复核输入**：`proposal.md` / `design.md` / `verification-contract.md` / `tasks.md` / `specs/host-api/spec.md` / `.openspec.yaml`（分支尖端）；main 工作树基线规格与一手代码；DSH 官方一手仓库 / npm 包文档。
- **verdict**：**GAPS**（先改契约，不进 apply；无 blocker，major 2 条，minor 9 条）。simplified / deferred 仅为建议，最终由人裁决，本复核不自行定案。

---

## 一、六项检查

| # | 检查项 | 结论 | gap（位置 / severity） |
|---|---|---|---|
| ① | 可追溯（目标→可观察行为→判据） | **有缺口** | 目标一句→4 条可观察行为→契约判据表逐条对应，主线成立。但行为 1「各字段与启动 flags/常量逐点相等」只被判据 1 部分覆盖：判据 1 只断言两个 allow 布尔，`max_sessions` / `queue_depth` / `approval_timeout_seconds` 的逐点相等落在判据 2 默认值表，且反向（未开启 flag 对应字段为 false）未在判据 1 显式断言。位置：`verification-contract.md` 行为 1 ↔ 判据 1；**minor**。 |
| ② | 可证伪（判据存在能失败的方式，禁同义反复） | **有缺口** | 判据 1/2/3/4 均有可失败断言（flag 错位、默认值漂移、protocol 漂移、类型/泄漏）。两处不可机械证伪：判据 3「只读 protocol/features 的客户端流程不红」——「不红」不是可观察值，无命令/断言；判据 4 密钥扫描未约定注入已知密钥值再扫，环境未注入时是空扫通过。位置：`verification-contract.md` 判据 3、判据 4；**minor**。 |
| ③ | 坏法覆盖（≥3 个「做完但不对」） | **通过** | 坏法清单 4 条：启动快照被请求/会话状态污染、字段名与 flag 错位、密钥/env 值漏入、protocol 数字被改；覆盖快照语义、命名映射、泄漏、兼容漂移四类。≥3 达标。未覆盖类型漂移（float/int）与路径泄漏，见 m2/m3。 |
| ④ | 范围（「不验什么」明确、无实现细节混入、无越界内容） | **有缺口** | 「不验什么」列出运行中修改、独立 `/capabilities` 路由、SSE 上限暴露，明确；spec delta 为需求级，未混入实现细节。范围漂移：roadmap L278 与 PRD OQ16（L648）把 `features` 列在 capabilities 内、字段名 `approval_timeout`；提案把 `features` 保持顶层、改名 `approval_timeout_seconds`。该取舍未在人裁项中显式对齐。位置：`proposal.md` What Changes / 人裁项 2；`design.md` §1；**minor**。 |
| ⑤ | 可读（目标一句非实现者能懂） | **通过** | 目标「壳不建会话就能从 `/health` 事前知道宿主的权限开关与资源上限，非法预设在新建面板即被禁用」非实现者可读懂。 |
| ⑥ | 对齐（同名机制指到一手赋值点；指不到明写「无对照」） | **有缺口** | DSH 锚点错位：提案把对照锚到 `dsh-agent-preset` 的 `standard.patch.yml`，一手核对该包是插件名册预设（`id/plugins/name/description/order`），仓库内未定位到 `standard.patch.yml`；权限预设目录可见的真实赋值点是 web 合成的 `session.permissions` / `session.setPermission` RPC（投影 `ctx.permissionPresets` → `PermissionOption` DTO），UI 侧包为 `@deepseek-ai/dsh-client-ui-permission-presets`（提案误标为 `ui-conversation` README）。位置：`proposal.md`「DSH 对齐（propose 阶段结论）」；`design.md` §4 表；**major（M1）**。 |

### Majors

- **M1（major）DSH 一手锚点错位 / 失据**
  - 位置：`proposal.md`「DSH 对齐（propose 阶段结论）」段；`design.md` §4 对照表。
  - 事实：npm `@deepseek-ai/dsh-agent-preset`（latest 0.1.7-alpha.1，仓库目录 `packages/preset/agent-preset`）README 定义的预设是**插件名册**（子插件 entry 列表），字段为 `id / plugins / name / description / order`；仓库 master 树内未定位到 `standard.patch.yml` 文件。权限预设（Read Only / Workspace Write / Full access / Auto review）目录可见的一手赋值点是 web 宿主的 `session.permissions` RPC（见引用 4）；UI 提交侧包是 `dsh-client-ui-permission-presets`，不是 `dsh-client-ui-conversation`。
  - 影响：对齐检查⑥要求「指到一手实现赋值点」，当前锚到错误包与不存在的文件，DSH 可追溯性不成立；需在 apply 前改锚点（包名 + 路径 + commit），并复核「双轴映射」结论的一手依据。

- **M2（major）`approval_timeout_seconds` 类型契约与代码现状不符**
  - 位置：`specs/host-api/spec.md`「默认 capabilities」Scenario；`verification-contract.md` 判据 4；`design.md` §1 字段来源表。
  - 事实：代码常量 `APPROVAL_TIMEOUT_SECONDS = 300.0`（`src/mini_harness/session/host.py:56`，float）；spec 与契约声明该字段为 `int`，判据 4 断言 capabilities 值类型仅 `bool/int`。Python json 序列化 `300.0` 得 `300.0`，`isinstance(x, int)` 断言会红。
  - 处置（待裁，不定案）：实现处显式 `int(...)` 转换，或 spec/契约把类型放宽为 number；二选一在契约里写死。

### Minors

- **m1（minor）** `queue_depth` 来源归因不准：`design.md` §1 表写「队列深度常量（submit_message 语义）」，代码无命名常量，深度 1 是 `submit_message` 隐式语义（`session/host.py:526-528`：队列非空即 `SESSION_BUSY`）。建议表内改注「submit_message 隐式深度 1，无命名常量」。
- **m2（minor）** 提案 Why 现状描述不准：`_health` 实际返回 `protocol / sessions / features`（`cli/host.py:435-442`），无「版本类信息」字段；既有 `sessions` 计数字段未被提案提及（本 change 不删它，需在 design/spec 确认保留）。
- **m3（minor）** MUST NOT「路径」无对应判据：契约判据 4 只扫 token 与 `*_API_KEY` 值，未覆盖工作区绝对路径泄漏；proposal 非目标与 design §3 都含「不含路径」。建议判据 4 补一条路径形态扫描。
- **m4（minor）** 密钥扫描缺注入约定：判据 4 应约定在测试环境注入一个已知密钥值（环境变量），再断言响应全文不含该值；否则坏法种子 3（漏进 `api_key_env` 值）在未注入环境下不可证伪。
- **m5（minor）** 判据 3「流程不红」表述模糊（见 ②），建议落成可执行断言：断言响应 `protocol` / `features` 与改动前逐点相等（字段名、值、顺序），去掉「流程不红」措辞。
- **m6（minor）** `design.md` §3 错误码分组不精确：`SESSION_BUSY` 按错误信封是 409（基线 `host-api` spec 错误信封段）；`/messages` 消息路径代码把它映射到 429（`cli/host.py:628-630`，注释注明 /messages 场景写 429、DELETE 段才是 409）。「429 `TOO_MANY_SESSIONS`/`SESSION_BUSY`」混了状态码，建议拆分表述。
- **m7（minor）** 字段命名 / 位置与基线漂移：roadmap L278、PRD OQ16 L648 用 `approval_timeout` 且把 `features` 列在 capabilities 内；提案为 `approval_timeout_seconds`、`features` 保持顶层。建议在人裁项显式记录取舍（改名或对齐基线），避免归档时 spec ↔ roadmap/PRD 对不上。
- **m8（minor）** `design.md` §2「响应仍免 Bearer？——否」措辞歧义：现状 `/health` 免 Bearer（`cli/host.py:410` 守卫豁免 `HEALTH_PATH`），结论是鉴权口径保持不变；「否」字易被读成「不再免」。建议改为直述「/health 现状免 Bearer，本 change 不改鉴权口径」。
- **m9（minor）** 契约行为 1 ↔ 判据 1 覆盖不对称（见 ①）：建议判据 1 补反向断言（未开 flag 时对应布尔为 false），或把行为 1 收窄为与判据 1 一致。

---

## 二、十项对齐清单

结论仅 `aligned / simplified / deferred`；`simplified` 写代价与触发条件，`deferred` 写触发条件。DSH 一手提交：`deepseek-ai/deepseek-harness` master `da0d9842537f`（2026-12-05）。

| # | 项 | DSH 怎样（一手出处） | mini 怎样 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 权限预设目录经 `session.permissions` RPC 投影 `ctx.permissionPresets` 为 `PermissionOption` DTO；目录标签 Read Only / Workspace Write / Full access / Auto review（引用 3、4）。`dsh-agent-preset` 包另管插件名册预设，与权限预设不是同一对象（引用 2）。 | `/health.capabilities` = 两个 allow 布尔 + `max_sessions` / `queue_depth` / `approval_timeout_seconds` 三个整数。 | **simplified**：目录可见部分与 DSH 同向；allow 布尔 + 数值上限形状为 mini 自有 **added**。代价：客户端需自行把上限渲染成禁用/标注态；触发条件：壳新建面板要事前禁用非法预设、显示队列深度与倒计时取值。 |
| 2 | 机制 | 预设由 boot 合成给部署默认（`mode`、`approvalPolicy`）；会话经 RPC 或 `/permission <preset>` 命令切换；选项由服务端投影（引用 4、3）。 | `_health` 请求时从启动配置与模块常量装配；启动期快照，运行中不可变，改值须重启（design §3）。 | **simplified**：mini 不提供会话内预设切换（非目标内）；触发条件：远程单用户需要在不发变更请求的前提下事前可知服务端姿态。 |
| 3 | 语义 | fail-safe 默认 `read-only`，`approvalPolicy` 默认 `ask`；无权限合成时服务端给空目录（引用 4、5）。 | 两个 allow flag 默认 `false`；上限 `4 / 1 / 300`（`session/host.py:54-56`）。 | **aligned**（fail-closed 同向）；`approval_timeout_seconds=300` 为 mini 自有 **added**。注意 M2：常量现为 float，类型需在契约写死。 |
| 4 | 不变量 | 策略在服务端解析；模型只收到有效策略，不挂载能力清单（引用 5 README「without an inventory of mounted capabilities」）。 | 拒绝权威在服务端；capabilities 仅声明性，不替代 4xx 强制拒绝，不把 4xx 重定义为服务中断（design §3）；不改 A–F 不变量。 | **aligned**。 |
| 5 | 面（模型/用户/日志/宿主） | 客户端经 RPC 见目录；模型上下文只见有效策略。 | 宿主响应见 capabilities；不进日志、不进模型消息、不进会话记录。 | **aligned**。 |
| 6 | 失败与降级 | 无权限合成 → 空目录，客户端隐藏控件（引用 4）。 | 未知该字段的旧客户端 MUST 继续工作；附加字段不破坏兼容检查（spec delta 场景）。 | **aligned**。 |
| 7 | 组合与扩展 | 预设 / 策略 / 能力靠插件合成注册与分层（引用 2、5）。 | 内置启动 flag + 模块常量；无预设注册表扩展点。 | **deferred**：触发条件——后续若要多预设档位、可配置策略源或插件化能力目录，再补扩展点；本轮不做。 |
| 8 | 资源与约束 | 一手资料未核实到与会话排队深度、审批超时对应的客户端可见上限（**无对照**；web 备注与 sandbox-policy README 未暴露这类数值上限给客户端）。 | 暴露 `max_sessions=4`、`queue_depth=1`、`approval_timeout_seconds=300`；SSE 连接上限（全局 8 / 单会话 4）、慢读者队列 1024 延后不暴露（proposal 非目标、design §5）。 | **deferred**（SSE / 慢读者上限不暴露）；已暴露三项与现状常量 **aligned**。触发条件：UI 决策需要这些运维量时再议。 |
| 9 | 信任与授权 | 预设选择与会话授权分开；审批通道独立（`dsh-user-approval` 系，引用 4）。 | capabilities 只声明能力与上限；allow 开关仍由服务端逐请求强制拒绝；能力 ≠ 授权。 | **aligned**。 |
| 10 | 回放与确定性 | 策略切换 knob 事件保持 turn-enclosed，进 durable 回放（引用 4）。 | capabilities 是启动快照，不进日志；回放 / resume 不依赖它。 | **aligned**。 |

### 专项核对：capabilities 与错误码的边界（design §3）

- **语义自洽性**：design §3 明确 capabilities 是 declarative 事前可知（UI 事前禁用/标注、显示深度与倒计时取值），**不替代** 400 `INVALID_ARGUMENT` / 429 `TOO_MANY_SESSIONS` / `SESSION_BUSY` 的逐请求强制拒绝；它不是服务上下线健康状态，也不把 4xx 重定义为「服务中断」。边界表述自洽，与基线 `host-api` spec 的错误信封、danger/auto 拒绝 Requirement 不冲突。
- **与现行 health Requirement 的关系**：基线「health 报告流式能力」Requirement（protocol=1、features=[delta,chunks]、未知字段客户端继续工作）保持不变；delta 仅在其上追加 capabilities 段。未发现冲突。
- **遗留不精确**：错误码分组把 `SESSION_BUSY` 并入 429 段（m6），属表述问题，不影响边界语义。

---

## 三、需人裁清单（devops-loop §1.1 第 3 类：公开契约 / 字段 / payload）

| # | 待裁项 | 提案现状 | 复核意见 |
|---|---|---|---|
| 1 | 公开契约新增 `/health.capabilities` 对象（附加字段、protocol 不变） | 已列为人裁项 1 | 列全；待裁。附加兼容与 protocol 不变有判据 3 对应。 |
| 2 | 字段集是否含 `queue_depth`、`approval_timeout_seconds` | 已列为人裁项 2，「建议含」 | 列全；建议保留两字段（壳 D4/D5 判据依赖）。注意此为建议，未定案。 |
| 3 | `features` 保持顶层 vs 内嵌 capabilities；字段名 `approval_timeout_seconds` vs 基线 `approval_timeout` | **提案未显式列为待裁** | 建议补入人裁项：roadmap L278 / PRD OQ16 L648 的基线写法与提案不一致，需人裁对齐（改名或改基线记录）。 |
| 4 | `approval_timeout_seconds` 序列化类型：实现处 `int()` 转换，还是 spec 放宽为 number | 未列 | 随 M2 一起裁；契约需写死一种。 |

**兼容与 MUST NOT 判据覆盖核对**：

- 旧客户端忽略附加字段、`protocol` 不变：判据 3 覆盖（建议按 m5 落成逐点相等断言）。
- MUST NOT 密钥值 / env 值 / token：判据 4 覆盖（建议按 m4 补注入已知值扫描）。
- MUST NOT 工作区绝对路径：**无对应判据**（m3），需补。

---

## 四、引用列表（URL + commit / 包版本）

1. DSH 上游仓库（一手）：`https://github.com/deepseek-ai/deepseek-harness`，master commit `da0d9842537f`（2026-12-05T12:54:56Z）。
2. `@deepseek-ai/dsh-agent-preset` README（npm latest `0.1.7-alpha.1`；仓库目录 `packages/preset/agent-preset`）：`https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f/packages/preset/agent-preset`。核对结论：该包预设为插件名册，非权限预设；master 树内未定位到 `standard.patch.yml`。
3. `@deepseek-ai/dsh-client-ui-permission-presets` README（npm `0.0.1-rc.3`；仓库目录 `packages/client/ui-permission-presets`）：`https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f/packages/client/ui-permission-presets`。核对结论：picker 提交 `/permission <preset>` 命令行；目录标签 Read Only / Workspace Write / Full access / Auto review。
4. DSH 一手备注「Web UI permission presets and approval answering」（archived feature，Status: implemented）：`https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f/.agents/notes/archived/feature/2026-07-23-web-permission-and-approval.md`。核对结论：权限选择经 `session.permissions` / `session.setPermission` 两个 unary RPC，投影 `ctx.permissionPresets` 为 `PermissionOption` DTO；boot 默认 `mode=workspace-write`、`approvalPolicy=ask`；无权限合成服务空目录。
5. `@deepseek-ai/dsh-sandbox-policy` README（仓库目录 `packages/sandbox/sandbox-policy`）：`https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f/packages/sandbox/sandbox-policy`。核对结论：部署默认 `mode`（fail-safe `read-only`）+ `workspaceRoot`；模型上下文只见有效策略，不见挂载能力清单。
6. `@deepseek-ai/dsh-client-ui-conversation` README（npm `0.0.1-rc.1`；仓库目录 `packages/client/ui-conversation`）：`https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f/packages/client/ui-conversation`。核对结论：权限芯片 / 预设提交不在该包 README，提案此处引用位置错位（见 M1）。
7. 官方产品页：`https://www.deepseek.com/harness/en/`。**本轮未抓取核实**；提案对产品页「权限预设形态」的引用未在本次复核中一手确认。
8. mini 一手代码（main 工作树）：
   - `src/mini_harness/cli/host.py:435-442`（`_health` 现状响应 `protocol/sessions/features`）；`:410`（`/health` 守卫免 Bearer）；`:628-630`（消息路径 `SESSION_BUSY` → 429）；`:265-266` 见 `src/mini_harness/cli/main.py`（两个 allow flag `store_true`，默认 false）。
   - `src/mini_harness/session/host.py:54-56`（`MAX_SESSIONS=4`、`APPROVAL_TIMEOUT_SECONDS=300.0`）；`:519-533`（`submit_message` 队列深度 1 语义）。
   - 基线规格：`openspec/specs/host-api/spec.md` 鉴权豁免场景（L237-249）、会话上限（L295-307）、错误信封（L309-311）。

**未核实 / 无对照声明**：DSH 一手资料未核实到「服务端启动期 allow 开关布尔值（如 server allows danger-full-access）经 health/info 端点暴露给客户端」的对照；与提案「服务端 allow 开关暴露面无对照」的断言在该层级上成立。DSH 侧存在的对照是预设目录选项经 `session.permissions` RPC 可见（见引用 4），与 mini 的 allow 布尔 + 数值上限暴露面不是同一形状。
