# subagent-live-registration DSH 对齐复核（一手）

**日期**：2026-12-20（重建稿；原落盘 2026-12-18）。**复核对象**：`openspec/changes/subagent-live-registration/` 的 proposal / design / `specs/host-api/spec.md`（delta）/ `verification-contract.md`，以及同一 change 的实现（`session/delegation.py`、`session/host.py`、`tools/subagent.py`、`cli/host.py`）；另核 ADR-0071–0073 与 Phase 2 三形状。

**重建说明**：原提交 `17ab62b` 在本 sandbox 已丢失；本文件从 `edba530` 重建，内容按 1.1 归档证据同口径重新落盘，不冒充原提交。原提交的 `17ab62b` 只作为来源说明，不作为本文件的 head。

**复核边界**：DSH 一手只取 `fcc0ad46` 的 subagent 包文档与 `descriptor.ts`。DSH Agent Team 的独立一手文档不在可复核范围内；涉及 Team 策略 / roster / 消息 / 任务板的行，凡指不到 DSH 赋值点的，一律明写「mini 设计选择」，不冒充 `aligned`。

| 标记 | 一手来源（URL + commit） | 用途 |
| --- | --- | --- |
| [S] | `packages/subagent/subagent/README.zh.md` @ `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent/README.zh.md>） | `subagent/catalog`、`subagentCatalog` 投影、`listDescendants()`、成员关系 |
| [C] | `packages/subagent/tool-subagent-control/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/tool-subagent-control/README.zh.md>） | manager、成对事件、取消、所有权 |
| [T] | `packages/subagent/tool-subagent/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/tool-subagent/README.zh.md>） | 工具面、结果交付 |
| [P] | `packages/subagent/spawn-in-process/README.zh.md` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/spawn-in-process/README.zh.md>） | 进程内 spawn、句柄与生命周期 |
| [D] | `packages/subagent/subagent/src/descriptor.ts` @ `fcc0ad46`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent/src/descriptor.ts>） | `subagent/descriptor` 的持久形状 |

**结论口径**：只用 `aligned / simplified / deferred`。指不到一手赋值点的，按 `docs/process/devops-loop.md` §0.4 ⑥ 写「**mini 设计选择**」，不冒充 `aligned`；`simplified` 写代价，`deferred` 写触发条件。

## ADR 复核（0071–0073）

### ADR-0071 共享委派底座，两套策略面

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 71-1 | 派发成功即成对登记：spawn 起点一个通知、收尾一个通知 | [S]「本地创建成功后，无论结果交付给谁，都会向父 Session 追加 `subagent/catalog` 事实」；[C] manager「发布成对事件」 | `DefaultSubagentPolicy.spawn` 在 `create_task` 之前调 `on_child_started`，`finally` 先 `drop_child` 再 `on_child_finished`；两者都 `suppress(Exception)` | aligned（成对性落在同一位置；判据 S1/S2） |
| 71-2 | 只共用 `AgentSession` / `SessionEnv` / `EventLog` 底座，禁止第二套 `TeamSession` / `TeamLoop` / 独立消息总线 | [S] 一个 subagent 服务 + 具名提供方；[C] manager 统一受理、取消、所有权；一手资料里没有 `TeamSession` / `TeamLoop` 类型 | 只给既有 `DelegationState` 加一个回调；没有新会话类型、没有新总线 | aligned（结构同向；没有新增第二套生命周期） |
| 71-3 | Team 策略 opt-in、默认关、不热插拔 | 一手 subagent 文档没有 Team profile / Team 策略的赋值点 | ADR 只立结构；Team 策略留给 Phase 2 的 change，默认关 | deferred（**mini 设计选择**；触发条件：Phase 2 propose 前拿到 DSH Agent Team 一手文档，或确认其没有公开形状） |
| 71-4 | 普通 subagent 的同步 one-shot 契约不变；Team 只加策略面 | [S] `startActivation()`「仅在子级已接受且句柄可取消该次执行后返回」；[C] 取消与所有权由 manager 收口 | 父轮仍 `asyncio.shield` 等待最终结果；新回调只是通知，不改结果形状、不改默认值 | aligned（普通路径逐点不变；Team 面本身仍 deferred） |
| 71-5 | 不写 durable `subagent/catalog`，运行中子会话只在宿主进程内存 | [S] catalog 是父日志里的 durable 事实，重启后仍可发现；`listDescendants()` 每行带 `path` | `HostState.children` 平表，硬杀后那次子会话完全不可见（R-1） | simplified（代价：重启后不可发现；触发条件已写入 ADR-0071「再议触发条件」） |
| 71-6 | 冷恢复需要 `subagent/descriptor` 等价物 | [D] descriptor 承载子会话身份与装配参数，是冷恢复的持久形状；[S] catalog 只记成员关系，不替代 descriptor | mini 两者都没有；1.1 只做进程内活登记 | deferred（触发条件：出现冷恢复 / 跨重启继续那次子会话的真实需求，另立 ADR 并协议 +1） |

### ADR-0072 团队消息复用 `user/message`，在步边界投递

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 72-1 | 成员与 Lead 的消息写进接收方既有 `user/message`，payload 加法 `source.kind="agent"` | `fcc0ad46` 的 subagent 包文档没有 agent-to-agent 消息载体；没有 `message/*` 事件 | ADR-0072 只立载体与语义，未实现 | deferred（**mini 设计选择**；触发条件：Phase 2 propose 前拿到 DSH Agent Team 消息一手文档，或确认无公开形状） |
| 72-2 | 只在步 / 轮边界投递；运行中接收方排队到最近边界；v1 不做 mid-step steer | 一手资料没有 Team 消息投递时机的赋值点 | 设计选择：步边界投递，`QUEUE_DEPTH=1` 口径待 Phase 2 判 | deferred（**mini 设计选择**；触发条件同上） |
| 72-3 | 不新增 `message/*` durable 事件，`protocol` 保持 `1` | [S] 只有 `subagent/catalog`，没有 Team 消息事件；不能据此推出消息载体 | 设计选择：复用 `user/message`，零协议变更 | deferred（**mini 设计选择**；与 72-1 同一触发条件） |
| 72-4 | 队列只在宿主进程内，跨重启不承诺并在 UI 明示 | 一手资料没有 Team 消息队列的持久性语义 | 设计选择：进程内队列，跨重启丢失 | deferred（**mini 设计选择**；触发条件：出现跨重启消息需求） |
| 72-5 | 人直接向 teammate 发消息走同一载体，不另开旁路 | 一手资料没有该入口 | 设计选择：同一 `user/message`，不另开旁路 | deferred（**mini 设计选择**；触发条件：Phase 4 决定是否做该入口） |

### ADR-0073 任务账本按触发条件门控，Phase 2 只用会话派生视图

| # | 条款 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 73-1 | Phase 2 任务板 = 会话树只读派生；每个委派 / 成员会话就是一张任务卡 | [S] `subagent/catalog` + `listDescendants()` 提供会话树派生面；没有任务实体 | 设计选择：任务卡由会话状态与结构化回执派生 | simplified（派生面与 DSH 同向；任务卡形状是 **mini 设计选择**） |
| 73-2 | 不引入任务实体、不新增 `task/*` durable 事件 | 一手资料没有 `task/*` 事件，也没有任务实体 | 设计选择：不新增事件、不新增实体 | deferred（**mini 设计选择**；触发条件：73-3 的四个触发条件任一成立） |
| 73-3 | 只有触发条件与进入判据同时成立，才另立 ADR 在 A / C 之间选型 | 一手资料没有任务账本选型 | ADR 只冻结触发条件与判据，不选型 | deferred（**mini 设计选择**；触发条件：跨轮未决任务、争抢、重开 / 释放、验收独立于会话生命周期四类证据出现） |

## Phase 2 三形状复核

| # | 形状 | DSH 一手依据 | mini 现状 | 结论 |
| --- | --- | --- | --- | --- |
| 2-1 | Team profile + 扁平 roster + 生命周期（默认关，Lead 建 / 停成员） | [S] catalog / `listDescendants()` 能表达命名子会话与父子关系；没有 Team profile、roster 上限、成员状态词的赋值点 | 设计选择：复用会话树，Team profile opt-in；roster 扁平、进程内、不跨重启 | deferred（**mini 设计选择**；会话树部分 aligned，Team profile 部分无依据；触发条件：Phase 2 propose 前拿一手文档） |
| 2-2 | 成员与 Lead 的消息、等待、打断（步边界投递） | `fcc0ad46` 没有 Team 消息 / 等待 / 打断的一手定义 | 设计选择见 ADR-0072；未实现 | deferred（**mini 设计选择**；触发条件同 72-1） |
| 2-3 | 轻任务板 = 会话树派生投影，不是可自由建 / 领 / 重开的持久账本 | [S] catalog + `listDescendants()` 可作为派生源；没有任务板 UI / 任务卡字段定义 | 设计选择见 ADR-0073；Phase 2 只做只读派生 | simplified（派生源 aligned；任务板形状是 **mini 设计选择**） |

## 十项对照

| # | 项 | DSH 一手（原文 / 赋值点） | mini（本 change） | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 形状 | 成员关系是**父日志里的会话事件**：`subagent/catalog` + `subagentCatalog` 投影；「目录仅在创建时记录一次成员关系，不携带执行状态」。载荷 v0–v3 记录 `mode` 与子级名称；`listDescendants()` 每行带 `path` | 不新增事件、不新增投影：进程内 `HostState.children` 平表，条目是会话视图的**九键**，另在进程内多持一个 `parent_tool_call_id` | simplified（代价：重启后不可发现，R-1 已裁）；`parent_tool_call_id` 见下行 |
| 1b | 形状（主动加法） | [S] 的 catalog 载荷字段清单（v0–v3：`mode`、子级名称）**没有**「父会话里那次 `tool/call` 的 id」 | 进程内 `ChildEntry.parent_tool_call_id`，**1.1 不出读面**（列表 / 详情仍九键），直播面字段形状留 1.2 | deferred（**mini 设计选择**；触发条件：1.2 直播面需要把子会话挂回那次 `tool/call`） |
| 2 | 机制 | [S]「本地创建成功后，无论结果交付给谁，都会向父 Session 追加 `subagent/catalog` 事实」；「直接列表读取一个父级投影」；[C] `startActivation()`「仅在子级已接受且句柄可取消该次执行后返回」；manager「发布成对事件」 | `DefaultSubagentPolicy.spawn`：建子日志 → `on_child_started`（`create_task` **之前**）→ 起跑；`finally` 先摘活条目再 `on_child_finished`；读面合并「活根 → 活子 → 磁盘索引」 | aligned（「派发成功即登记」落在 DSH「创建成功即写事实」的同一位置；成对回调对成对事件） |
| 3 | 语义 | 目录「不携带执行状态」；容量耗尽以 `ACTIVATION_LIMIT_REACHED` 拒绝，不排队 | 条目 `status` 恒 `running`、`turns` 恒 `0`，收尾后由索引出 `ended`；超限词与深度词不变 | simplified（代价：读面只区分「在跑 / 已收尾」，没有进度；1.1 不承诺进度，1.2 再定） |
| 4 | 不变量 | 「查询不会激活 Session」；`listDescendants()`「报告不可读分支而不激活 Agent」 | 查询只读 `EventLog.last_seq`，不写日志、不激活子会话；A（日志唯一真源）与 F（全程可观测）不动 | aligned（判据：两次 `GET` 前后子日志字节相等） |
| 5 | 面 | catalog 是宿主 / UI 面的事实，不进模型历史 | 活登记只出现在 HTTP 读面；父会话 SSE 帧序列与子 `session/start`、模型上下文一字不变 | aligned（判据 S6 逐帧一致 + `capabilities` 五键） |
| 6 | 失败与降级（退出） | [S]「宿主必须在释放根句柄前等待 `drainDescendants([root])`，以停止所有成员并等待正在启动的工作」 | 无等价物；父轮取消靠 `asyncio.shield` + `child_cancel` 传播，进程级强杀不在判据内 | deferred（触发条件：宿主需要「退出即收干净全部成员」或 Phase 2 出常驻成员；风险 R-2 已写进 proposal §实施说明） |
| 6b | 失败与降级（重启） | catalog 是父日志里的 durable 事实 → 重启后仍可发现已创建子级 | 只登记在进程内存；硬杀后那次子会话「完全不可见」（列表与详情都没有） | simplified（代价即 R-1，ADR-0071「已知代价」已裁并写再议条件） |
| 7 | 组合与扩展 | [S]/[C] 一个服务 + 具名提供方（spawn / fork / ACP / SDK / Codex / Claude Code），共享受理、取消、所有权与发现 | 只有 `DefaultSubagentPolicy`（preset 已在 M14 落），无提供方维度 | deferred（触发条件：需要外部后端时另立 change；本 change 不新增提供方） |
| 8 | 资源与约束 | `maxActiveSubagents` 每树默认 `8`、根不占名额；新建与冷恢复「在让出执行前预留」、释放后归还；「正在停止的 activation 仍计入容量」；「名额仅存在于当前进程」 | 每父 `MAX_ACTIVE_SUBAGENTS = 8`、深度 `MAX_DEPTH = 1`；根配额 `MAX_SESSIONS = 4` 只数 `state.sessions`，活子会话不入该表 | aligned（判据 S4：4 根各带活子 → 列表 8 条、第 5 个 `POST /sessions` 仍 429） |
| 9 | 信任与授权 | 消息与中断按 Session id 授权，「父级或 global 授权不意味着子级访问权」 | 本 change 不新增路径、方法或授权面；读面沿用 Bearer + Host / Origin / `Sec-Fetch-Site` 栅栏；子会话仍无 `cancel` / `DELETE` | aligned（零新增授权面；旧壳点开 `running` 子会话仍是 404，R-4） |
| 10 | 回放与确定性 | catalog 进父日志，回放可取；activation 的在线状态只在当前进程 | 运行中子会话不进任何日志，回放看不到；收尾后由既有 `register_child_session` 写索引（基线语义） | simplified（与 R-1 同一代价，不重复记账） |

## 六项契约复核（§0.4）

| 项 | 结论 | 依据 |
| --- | --- | --- |
| ① 可追溯 | PASS | 三条 ADDED + 一条 MODIFIED 每条都有可观察行为；行为到判据的映射在 `verification-contract.md` 的表格里，判据落在 seam ⑥/⑦ 的测试函数 |
| ② 可证伪 | PASS | 每条判据都能被写坏：回调挪到 `create_task` 之后、只摘不登记、只登记不摘、塞进 `state.sessions`、不去重、`last_seq` 缓存、`view()` 多吐键（design §5 七个种子） |
| ③ 坏法覆盖 | PASS | 7 个「做完但不对」的样子，覆盖时序、成对性、配额、去重、活性、字段面 |
| ④ 范围 | PASS | 「明确不做」与「不验什么」都列了：直播、`cancel`/`DELETE`、重启重建成员关系、总配额、壳渲染 |
| ⑤ 可读 | PASS | 三条 Requirement 的目标句是「派发成功即可查 / 不占根配额 / 收尾清理」，非实现者可直接读 |
| ⑥ 对齐 | PASS（含 2 条 mini 设计选择） | 十项每条都有结论；`parent_tool_call_id` 与 Team 形状明写「mini 设计选择」，未当成 aligned |

## 复核发现并已修掉的矛盾（GAPS → 已修）

1. **ADDED 与 MODIFIED 自相矛盾**：ADDED 要求条目「额外带 `parent_tool_call_id`」，MODIFIED 的条目清单是九键、不含该字段。→ 降级为「只在进程内持有，1.1 的读面不加字段」，并补判据 S7 / 任务 2.4（`tests/test_cli_subagent.py::test_a_running_child_view_stays_nine_keys`；把 `view()` 改回多吐一个键即变红）。
2. **design 与实现签名不一致**：design §2.1 写两参 `(env, tool_call_id)`、§2.2 的 `register_child_started` 缺第三参，实现与 tasks 1.1 是三参。→ 统一为 `(env, parent_tool_call_id, task)`，并写明第三参的必要性：登记发生在子日志写出 `session/start` 之前，标题只能由委派任务正文派生。
3. **运行中 `turns` 未写死**：实现恒 `0`，规格没写。→ delta spec / design / verification-contract 三处都写死「`turns` 恒 `0`，1.1 不承诺进度，1.2 再定」。
4. **design 内部合并顺序矛盾**：§2.2 与 §7 F3 的顺序写法互相打架，且与实现不符。→ 按实现写成 `sessions → children → index`（详情逐层查；列表 dict 覆盖、`children` 最后写，因此最高优先），并保留「刚收尾不显示旧 `ended`」的理由。

## 未消除的缺口（不进「已对齐」）

- **主规格未 sync**：`openspec/specs/host-api/spec.md` 仍是基线（「在收尾时出现」），delta 只在 change 目录；本机没有 `openspec` CLI，`sync delta` 与 `validate --all --strict` 待归档时在有 CLI 的环境执行（tasks 4.5），不手改主规格假绿。
- **真实端点 BLOCKED**：没有可用端点密钥，本里程碑的「父派子、运行中查到、收尾收敛」未在真实端点跑过；mock 全绿不算完成（tasks 4.1）。实测入口、命令、退出码与输出见 `docs/verification/subagent-live-registration-real-endpoint.md`。
- **UAT 不是本文件判的**：UAT 场次记录在 `evidence/subagent-live-registration-uat@afe73fc`（S1–S4 PASS），但总判决仍为 BLOCKED；本文件只承担对齐复核，不代替独立判决。
- **变异与 Learning Gate**：变异一轮已落盘（`docs/verification/subagent-live-registration-mutation.md`，7 个种子，M4/M5 补判据后杀死）；Learning Gate 已记，但归档前仍需按流程复核。
- **R-1 / R-2 / R-4** 是已裁或已记账的代价，不作为缺陷验，也不写成通过判据。
- **独立性**：本复核是重建稿，仍由实现者同一上下文执行，不满足「复核者与撰写者不共享上下文」。独立契约复核与独立判决仍由测试工程师在新会话补做（PR 内留结论）。

## 判决

对齐复核 **PASS**：十项都有结论，`aligned` 没有冒认，矛盾已改到规格与代码同口径；ADR-0071–0073 与 Phase 2 三形状中，无 DSH 一手依据的部分均明写「mini 设计选择」并给 `deferred` 触发条件。**change 不达归档条件**：真实端点仍 BLOCKED、主规格未 sync、独立验收未做。
