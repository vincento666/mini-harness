# 决策台账、ADR 对照与风险

**状态**：草案 v0.2 · 2026-12-17 起草 / 2026-12-18 入库并修订术语 · **实施基线** `integration/nightly-2026-12-18@24db8fe`（起草时为 `main@dd45448`）
**对应路线**：[01-roadmap.md](01-roadmap.md) · [02-architecture-and-boundaries.md](02-architecture-and-boundaries.md)

本文把前序讨论收敛成可拍板的 D1–D11、与既有 ADR 的关系、主要风险与评审检查表。**「建议」不等于已拍板；未拍板项不得直接进入实现。**（2026-12-20 新增 D11；D9 与 ADR-0072 已按用户裁定落为 `accepted`。）

## 1. 决策台账（D1–D11）

| 编号 | 决策点 | 建议（作为路线基线） | 状态 | 影响阶段 | 理由 / 代价 |
| --- | --- | --- | --- | --- | --- |
| **D1** | 是否重开 gap-decisions 里 deferred 的「多 agent 编排 / 任务板 / 团队预设」 | **重开，但限最小对齐集**：运行中子会话登记、独立只读活流、结构化回执、Team 策略实验；任务账本与团队产品化按阶段门推进，不一次性全放开 | 待拍板 | Phase 0 / 1 | 运行中可见是 Web 壳团队体验的硬前置；不重开则所有团队能力都被 deferred 挡住 |
| **D2** | 子代理 / 成员权限：能否问人、能否由父/Lead 代答、团队写入怎么给 | **不开父/Lead 模型代答通道**；成员审批门仍 `UNAVAILABLE`；Team 写入仅由部署显式 `--allow-auto-approval` + `workspace-write` + 带写工具的 preset + 写作用域租约；「teammate 审批呈到根会话 UI 由真人批」留 Phase 4 opt-in ADR | 建议已收敛，待最终拍板 | Phase 2 / 4 | 父代答＝审批逃逸；`auto` 只是不问人，不放大沙箱；多数产品（DSH、mini 现有语义）子代理不直连人类 |
| **D3** | 单运行时共享底座，还是普通 subagent / Team 两套 | **共享 `SessionEnv` / 日志 / 装配**（宿主句柄是 `HostSession`）；普通 subagent 保持同步 one-shot 默认；Team 是同一底座上的 opt-in 策略（默认关），不建 `TeamSession` / `TeamLoop` | 讨论已收敛 | Phase 2 | DSH Agent Team 也是同一 subagent 底座上的策略与工具面；两套运行时会复制生命周期、权限、日志、UI 投影 |
| **D4** | 子代理 / 成员模型分层 | 仅 `[team.presets.<name>].model` **静态绑定**，**preset 表即白名单**（不新增 `[team] allowed_models`）；默认关闭；工具不接受 `model`/`tier`/`auto`；无选择函数、无 fallback、无按难度升降级；模型与权限/工具解耦；`model/request` 是每调用真相 | **已拍板（2026-12-21）**：preset 表即白名单、mock 写 `model` 拒绝、非法模型在装配期拒绝 | Phase 3 | 避免「模型分级」变 router；代价是模型切换需改部署配置而非运行中自动优化 |
| **D5** | 任务板真相源：A 新 durable `task/*` 事件 / B 只读会话派生 / C 独立账本文件 | **Phase 2 先做 B（轻板＝会话树派生，零协议变更）**；Phase 3 只有出现真实触发证据才立账本，建议 A（日志内事件，协议 +1、新 ADR、壳 fail-loud），不推荐 C（第二真相源） | 待拍板；Phase 3 仍有二次门 | Phase 2 / 3 | 还没真实任务账本需求就改协议，成本大于收益；A 保真但破坏兼容，C 会与事件溯源冲突 |
| **D6** | worktree / 文件隔离 | **默认不做**；首版用写作用域租约/单写者；若未来同文件并发写成为真实瓶颈，Phase 4 以 opt-in 引入由宿主托管生命周期与清理 | 待拍板 | Phase 4 | 代价与 `git worktree` 同级且还牵涉会话工作区、工件端点、权限根、崩溃清理；DSH 团队本身也是共享 checkout |
| **D7** | plan 模式与团队工具 / 计划审批 | **`team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`**；计划审批只走真人；不复制「Lead 模型自动批计划」 | 讨论已收敛 | Phase 2 / 3 | 保持 ADR-0077 的三条硬拦（plan 只拦编排类，写类交审批与沙箱）与 `exit_plan_mode` 真人复核；避免模型自批计划 |
| **D8** | 是否豁免 gap-decisions 的 E1 基线 + 真实多子任务场景门槛 | **不豁免**；Phase 1 先补必要基线测试，Phase 2 必须有真实多子任务场景与 E1 读数，不靠 PPT 式验收 | 待拍板 | Phase 0 / 2 | 仓库已有「三半」验收与 E1 口径；豁免会重演「功能做完但无法证明」的债 |
| **D9** | 团队成员消息写在哪、以什么事件呈现、队列是否跨重启 | 推荐：入站消息写接收方日志的既有 `user/message`，payload 加法 `source.kind="agent"` + `from_session_id`；轮边界投递；**不新增 durable 事件**；队列 v1 仅进程内，跨重启不承诺并在 UI 明示。若 OpenSpec design 发现与标题/队列/goal 语义冲突，停下立 ADR（可能协议 +1） | **已拍板（2026-12-20，L3）：ADR-0072 转 `accepted`**；四处消费者与两条落账纪律由 C-07 的规格钉住 | Phase 2 | 零协议变更是 Phase 2 目标；但不允许隐蔽加事件或写旁路；冲突时宁停不绕 |
| **D10** | 验证器如何在不写工作区的前提下跑测试 | 独立 verifier 会话 + 无写工具；测试执行走受控 check-runner 缝（白名单检查命令）或经证明不可改产物的独立沙箱配置；不得给写权限；用后以代码层门判定 | 待拍板 | Phase 3 | 当前 `read-only` 会把 `bash` 判为变更工具，直接给写权=自审风险；需 design 给出可验方案 |
| **D11** | 团队预算/熔断的结果怎么承载（评审 S-05 指出 D1–D10 无对应项） | **预算/熔断结果词进 `stop_reason` 词表**：新增一个词 `TEAM_BUDGET_EXCEEDED`，`step/end` / `turn/end` / `session/end` 同词；不新增 durable 事件、`protocol` 仍 `1`；父会话拿到的成员结果 MUST NOT 读成完成。维度（token / 墙钟 / 步数）与默认值（关闭）由 C-08 的 design 定 | **已拍板（2026-12-20，L3）**，落在 C-08 | Phase 2（C-08）/ Phase 3 | 不改协议就能显式失败；代价是新增一个词后必须复核 `_child_outcome` 的映射（否则熔断会被读成 `ok`） |

## 2. 与既有 ADR 的关系

### 2.1 保持不变、作为护栏的 ADR

| ADR | 内容 | 本路线如何遵守 |
| --- | --- | --- |
| ADR-0033 | 工具并发类别与 barrier | Team 工具按既有并发类别注册；不另造调度器 |
| ADR-0035 | 不做 fork 与插件容器 | Team 首版只用 spawn；不借「共享上下文」偷做 fork |
| ADR-0036 | 委派只 spawn、每父 8、sandbox 只收窄、失败结果词 | 普通 subagent 原样；Team 是扩展策略，仍只 spawn、sandbox 不收宽、失败不静默 |
| ADR-0037 | 子工具集只由部署 preset 决定 | Team 工具只由 Team preset 暴露；不开放运行中 `tools` 参数 |
| ADR-0077（推翻 ADR-0041） | plan 模式只硬拦 `subagent` / `team_spawn` / `team_stop`，写类交审批与沙箱 | 拦截表补 `team_*`（D7）；计划复核仍走真人 |
| ADR-0042 | 单目标 + 任务并行；todo 轮作用域 | 不把 `todo`/`goal` 改造成任务板 |
| ADR-0050 | UAT 由独立代理跑并判决 | 每个 change 的 UAT 仍独立；验收门另立产品门，不复用此条偷换 |
| ADR-0051 | 组件会话级组合、无热插拔 | Team 策略/验证门在装配期固定，运行中不换 |
| ADR-0060 | 宿主协议 v1 冻结 | Phase 1–2 不新增 durable 事件；只加法端点/字段/能力声明；破坏性升级必须协议 +1、壳 fail-loud |
| ADR-0065 | `model/request` 为每调用模型真相 | 模型分级不再加 `model/selected` 事件 |
| ADR-0067 | `turn/start` 为每轮权限真相 | 不新增权限事件；`auto` 语义不变 |
| ADR-0058 / 0063 | durable chunk / 壳流式 | 子会话独立流沿用同一语义，不混进父流 |

### 2.2 预计需要新增 ADR（已落为 0071–0074；其中 0072 于 2026-12-20 转 `accepted`，0071 / 0073 仍 `proposed`）

1. **Team 委派策略与共享底座**：在 0036/0037 上扩展 Team 策略（opt-in、扁平 roster、异步/跨轮（进程内）成员、消息与打断），明确不改变普通 subagent 默认。
2. **团队消息载体与投递语义**（D9）：`user/message` 的 `source.kind="agent"`、边界投递、队列持久性边界。
3. **产品验收门**（Phase 3）：扩展 0050 的精神到运行时 gate，明确 verifier 权限、check runner、人工覆盖与审计。
4. **任务账本与协议 v2**（Phase 3 条件项，D5）：新增 durable 任务事件、CAS、旧壳 fail-loud。
5. **teammate 审批呈到根会话 UI**（Phase 4 opt-in，D2）：只允许真人一次性批准、无真人即拒、Lead 模型不得代答。
6. **worktree 隔离**（Phase 4 opt-in，D6）：宿主托管生命周期、清理、合并责任。
7. 若模型静态白名单改变配置契约且不被 Team ADR 覆盖，可另立小 ADR，或并入 Team ADR 的 config 章。
8. **ACP 外部成员支撑轨**（[05 §5](05-acp-external-member.md)）：真相边界、协议、权限与只读、身份、上限、传输 seam、配置、协议版本、隔离与失败共 9 条，待 A1–A13 裁决后在 M0 落笔。

**原则**：需要改旧 ADR 默认语义的，用新 ADR 明确取代/扩展对应条款，不在 change 里顺手改。

## 3. 容易越界的重构点与护栏（浓缩版）

| 越界改动 | 碰到的旧约束 | 越界信号 | 护栏 / 什么时候允许 |
| --- | --- | --- | --- |
| 子代理异步化、后台化 | ADR-0036 父轮同步 `await`；M12 父日志只有 `tool/call` + `tool/result` | 改普通 `subagent` 默认行为；子结果变 `user/message` 灌进普通父上下文 | 只放在 Team 策略；普通 subagent 保持同步；Team 完成通知只给 Lead 会话 |
| 子会话持久/续聊 | `MAX_SESSIONS=4`、收尾才登记 | 子会话白占根会话槽、孤儿句柄、跨重启不恢复但壳显示运行中 | 独立子配额、idle/回收策略、运行中登记；重启语义在 design/UI 明示 |
| 共享上下文 / fork | ADR-0035 不做 fork | 复制父事件前缀给队友、共享日志 | 首版 spawn-only；fork 需独立 ADR 与边界 |
| 任务板 / 消息事件 | ADR-0060 协议冻结、ADR-0042 单目标、todo 轮作用域 | 偷加 `task/*`/`message/*` 或塞进 `todo`/`goal`/旁路文件 | Phase 2 用 B 派生板 + `user/message` 载体；账本走 D5 门 |
| 审批上抛 / 代答 | ADR-0067、M12、ADR-0036/0077 | Lead 模型批准、parent 代答、自动批计划、给子 `ask_user` | 子审批保持 `UNAVAILABLE`；Phase 4 才评估 UI 路由真人审批；playbook 写死拒绝模型代答 |
| 动态工具 / 动态模型 | ADR-0037 / 0051 / 0065 | 工具参数给 `tools`/`model`；运行中换工具/模型；策略路由 | preset 与模型在装配期固定；工具 schema 无 model 字段；无 fallback |
| 验证门 / 审计 | ADR-0050 独立 UAT | verifier 有写工具；作者自审；门在提示词；无真人自动过 | 独立会话 + 无写工具 + 代码层门 + 证据；check runner 走 D10 |
| worktree / 文件隔离 | 共享 checkout 与 advisory scope | 首版就要求每个成员 worktree、自动合并清理 | 默认不做；写作用域租约；Phase 4 opt-in、宿主托管 |
| 提高深度 / 并发 / 多目标 | `MAX_DEPTH=1`、每父 8、`MAX_SESSIONS=4`、ADR-0042 | 队友再生队友；无上限扇出；把 goal 变调度器 | 扁平 roster、仅 Lead 建成员、根级预算/熔断；超限结果词显式 |
| 团队另起运行时 | D3 / ADR-0051 | 新 `TeamSession`、`TeamLoop`、独立日志格式、独立权限系统 | 复用同一 `SessionEnv` / 事件 / 装配；只新增策略与工具面 |

## 4. 风险登记

| 风险 | 触发信号 | 影响 | 缓解 / 对应门 |
| --- | --- | --- | --- |
| 运行中子会话资源泄漏 | 取消/宿主退出后仍见 `running`；配额不释放；重启后幽灵节点 | 会话槽耗尽、宿主不稳 | spawn 即登记 + 统一 finally 清理 + 配额测试 + 孤儿巡检；Phase 1 退出判据 |
| 子流污染父会话 | 父 SSE 混入子帧；父上下文出现成员 `model/*`/`tool/*` | 破坏上下文隔离与 `seq`/replay | 架构硬约束：子会话独立流；父只收消息/回执；测试逐帧比对父流 |
| 第二真相源 | 任务板/roster 存在提示词或旁路 JSON；重启后 UI 与日志不一致 | 无法 replay、审计漂移 | 只允许日志或只读派生；D5 拒绝默认 C |
| 协议偷渡 / 破坏 | Phase 1–2 出现新 durable type、旧壳崩溃 | 违反 ADR-0060；客户端兼容破裂 | 事件词表测试 + 协议版本断言；新增事件必须 ADR + protocol+1 + 壳 fail-loud |
| 审批逃逸 | Lead 模型批 teammate 请求；给子 `ask_user`；plan 自动过 | 权限模型失效 | 子审批 `UNAVAILABLE` 回归测试；plan 拦截 `team_*`；D2/D7 写入评审检查表 |
| 模型分级变 router | 工具/IAM 出现 `model` 参数；按任务选模型；失败换模型 | 不可复现、成本失控、审计缺失；越界成推理路由产品 | D4 五条硬边界；code review 专门查 `model` 分支；schema 快照断言 |
| 验证失效 | verifier 自审/能写文件；只有提示词；超时被判通过 | 假通过、交付不可信 | 独立会话 + 无写工具 + 代码门 + 显式 `needs_human`/不可用失败；D10 先解决测试执行 |
| 消息重启语义误导 | UI 显示持久队列，重启后消息丢失；成员 idle 状态不对 | 用户信任受损 | v1 明确仅进程内；UI 标注；跨重启另立 ADR；测试宿主重启场景 |
| 写冲突（共享 checkout） | 多成员同时改同一文件；CAS 失败被当「工具故障」 | 工作区损坏、任务返工 | 单写者/写作用域租约；冲突显式回执；不做自动合并；worktree 后置 |
| 照搬 DSH 实验包 | 复制其 experimental 配置、名字/UI、默认工具名，忽略其限制 | 产品不匹配、隐藏未实现承诺（无 worktree/嵌套/自动释放） | 只借内核形状；逐项列「不照搬」；Phase 2 限制写进 UI/文档 |
| 任务板/团队 UI 过度设计 | 在协议未定前先画可拖拽看板；壳先行猜状态 | 返工、壳与宿主契约漂移 | Phase 2 只做派生只读板；Phase 3 账本另议；壳只投影已有真相 |
| 过早立账本 | 没有触发证据就做 D5 A/C | 协议债、时间成本、旧壳不兼容 | D5 触发条件清单；Phase 3 二次门；不满足就保持 B |

## 5. 评审检查表（每个 change 必填）

- [ ] 普通 `subagent` 默认路径是否完全不变？关闭 Team/模型/验证开关是否与基线等价？
- [ ] 是否新增 durable 事件或改 `protocol`？若是，是否有 ADR、协议 +1、壳 fail-loud、旧客户端行为说明？
- [ ] 新状态是否存在单一真相源？是否只读派生、无旁路文件/提示词板？
- [ ] 子会话/成员是否可被父模型代答审批、拿到 `ask_user`、或运行中扩大沙箱？（必须全为否）
- [ ] plan 模式是否拦截新增团队/编排工具？`exit_plan_mode` 是否仍由真人复核？
- [ ] 模型相关：工具 schema 是否无 `model` 字段？是否有任何 fallback/自动选择分支？（必须无）
- [ ] 验证器是否独立上下文、无写工具、不能自批？测试执行方案是否满足 D10？
- [ ] 子会话流是否独立于父 SSE？父日志是否没有子 `model/*`/`tool/*`/delta？
- [ ] 配额、取消、宿主退出、超时是否有回收路径与结果词？是否可能留孤儿？
- [ ] 默认值是否为关？开关失效是否回退基线？是否可以在部署侧回滚？
- [ ] `replay` 是否逐点相等？旧日志是否可读/迁移是否明确？
- [ ] UAT 是否独立执行并记录？真实端点与变异是否覆盖新护栏？
- [ ] 若涉及 worktree/直接对话/审批 UI 路由：是否已单独立 ADR，且默认关闭？

## 6. 开工 Definition of Ready

**现状（2026-12-21）**：Phase 1.1 已落地但**未归档**——三份记录已补齐、真实端点已 PASS；仍差 4.5 主规格 sync、UAT 观察表回填与独立验收人审（C-09 的判决见 `docs/verification/agent-team-dsh-parity-review.md` §4）。**2026-12-20 已按用户裁定落盘**：D3 / D7 / D9 / D11 拍板，ADR-0072 转 `accepted`，`maxMembers` 保持 8（不突破 ADR-0036 默认），预算/熔断结果词进 `stop_reason` 词表。

- **Phase 1 可开工**：D1 拍板；确认「Phase 1 不动协议、不新增事件」；写出 `subagent-live-registration` / `subagent-live-visibility` / `subagent-structured-receipt` 三个 OpenSpec 提案中的第一个；确认运行中子会话注册不占根会话槽的配额测试口径。
- **Phase 2 可开工**：D3/D7/D9/D11 拍板（已满足）；Phase 1 已归档（**未满足**，由 C-09 补）；team 配置默认关、扁平 roster、`maxMembers = 8`、消息限额初值（`maxPendingMessagesPerMember 64` / `maxMessageBytes 64K`）、消息载体 spec 评审通过。
- **Phase 3 可开工**：D4/D10 拍板；确定验证器测试执行方案；D5 的账本触发证据（如触发）与 A/C 选择有 ADR。
- **Phase 4 仅作另轨**：D2 的审批 UI 路由、D6 的 worktree 各自独立 ADR，不阻塞前三阶段。
- **ACP 支撑轨可开工**（[05 §3](05-acp-external-member.md)）：A1–A13 经 L3 裁决后，M0 才可 propose；M1 起**不要求 C-11**，M2b 在 UI 解冻前冻结。

## 7. 仍待回答的开放问题（进入对应 change 前必须收敛）

1. **Team 配置的最终命名与形状**（`[team]` / `[team.presets.*]` / 会话创建时显式开启）以及是否由 host 启动期开关控制。
2. **Team 成员 idle 的生命周期**：停留在 `idle` 多久、何时自动回收、宿主重启后如何显示（不可恢复时是否标 `ended`）。
3. **消息队列的持久性边界**：v1 仅进程内是否可接受；若不可接受，D9 需升级为持久队列 + 协议/存储 ADR。
4. **人→teammate 直接消息**是否属 Phase 2 还是 Phase 4；若做，是否复用同一 `user/message` 载体与现有权限。
5. **验证器执行测试的受控 check-runner 接口**（D10）与验收结果落在哪份日志、是否需要新事件。
6. **写作用域租约的粒度**（路径前缀/文件集）与冲突结果词；没有 worktree 时如何保证不互相踩。
7. **E1/观测口径**：团队级成功率、成员利用率、消息延迟、验收通过率、成本/模型分布如何从既有日志派生（优先不加计数器）。