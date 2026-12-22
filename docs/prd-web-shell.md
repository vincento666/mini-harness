# mini-harness Web 壳 PRD（初稿 v0.9）

> 状态：**初稿，未经人审**。v0.1 按 WorkBuddy / Codex / Trae 范式写就；**v0.2（2026-12-01）吸收 DSH Web UI 一手资料修订**（ui-conversation / ui-tool / ui-workspace 包 README、官方仓库与产品页、本地逆向报告），带 ⟪DSH⟫ 标记的条款有出处（附录 D）；**v0.3（2026-12-02）按原图像素重提取木棉轮廓，并补齐 WorkBuddy 圈选控件对照**；**v0.4（2026-12-02）按 TRAE 官方 SOLO/工具面板契约补齐折叠行手势与代码变更面板**；**v0.5（2026-12-07）人裁把 v1 目标定为「单用户远程」（一个 owner，多设备/标签页），多用户（账号、归属、隔离、配额、审计）无限期后置、不排期；流式依赖改为壳前 P2/P3 的统一 chunk（ephemeral 形状 → durable 回放）**；**v0.8（2026-12-09）按《Web 壳 PRD 检查与多用户架构方案分析报告》修必修/应修缺陷**：围栏双轴改具名预设（D1）、历史回看闭环依赖 `host-history-access`（D2）、远程安全文案对齐 ADR-0057（D3）、队列深度如实写 1（D4）、审批超时与多设备竞态呈现（D5/D6）、bash 写入 diff 盲区声明（D7）、工件预览升级路径（D8）、chunk 粒度性能判据重标（D9）；缺口账 A 账扩为 5 条（新增 OQ15/OQ16），通知与移动审批记 OQ17 待人裁**；**v0.9（2026-12-10）人裁把控制面提前到单用户阶段**：新增 `minihns web`（FastAPI + uvicorn）作唯一浏览器入口，浏览器面职责上移、host 零代码改动（ADR-0061），部署模式增「单用户 + 控制面」一行，新增 OQ19**；**v0.10（2026-12-10）人裁壳 S0 技术栈与控制面托管**：前端用 React 18 + Zustand（ADR-0062），事件投影/传输/连接状态放框架无关的 `shell/src/core` 与 `shell/src/runtime`，UI 层只做渲染与适配；无登录页、首访/401 用 token 弹窗，壳代码落本仓库 `shell/`，S0 含已结束会话只读回放**；**v0.11（2026-12-13）人裁补「分组 + 预设」**：新建会话每次手填十来个字段是真实痛点，主流 harness 把「目录/工作区」当持久实体、模型与权限从分组默认继承（DSH 的 `workspace` 域、Codex 的 `config.toml` + `--profile`、WorkBuddy「只有描述任务必填」），故新增 §4.7（壳侧分组实体 + 分组默认值 + 分组内零表单新建）、修订 §4.2 分组与 F2 新建面板、新增 OQ20（分组持久化位置）；composer 内切模型/审批仍按 §3.3 不做**；**v0.12（2026-12-13）口径变更**：实体「项目」改名「分组」（mini 不是编码助手），删除「用户级」内置分组（全局默认只作配置层，不占侧栏分组位、无 `userLevelSessionIds`），未归类会话归「默认」组（恒排最后、无菜单但「＋」常显），顶栏「新建会话」在未选中分组时落「默认」；§4.1/§4.2/§4.7/F2/OQ20 同步改名**；**v0.13（2026-12-13）口径变更（分组→工作区）**：侧栏那层实体定名**工作区**（对齐 DSH 的 workspace），未归类会话的派生组改名**「未分组」**且**没有任何按钮**（点组头 = 取消选中工作区）；工作区组头**不可折叠**（无 chevron、无 collapse 状态）；顶部「新会话」零表单落到**最后一次选中的工作区**（`lastSelectedWorkspaceId` 跨刷新保留），无选中或没有自建工作区时落「未分组」且请求体不带 `workspace`；§4.1/§4.2/§4.7/F2/OQ20 同步改名**；**v0.14（2026-12-13）人裁放开原始事件日志下载**：壳内可由 `/history/events?from=0` 全量重建 durable 事件并导出 JSONL（单 owner、token 鉴权，风险自担）；仍不提供 host 文件路径写盘、ZIP 附件打包与「复制全文」按钮；§1.3/F12/F13/OQ15 同步更新**；**v0.15（2026-12-13）人裁 S6 范围**：会话头 + 状态语义（待决琥珀 ＞ 运行中 ＞ 空闲/已结束）+ 会话项菜单图标化；待决态只对当前会话可判（宿主 `/sessions` 无 `pendingInteraction`），跨会话待决记入 B 账（10 → 11 条）；不做隐藏已结束、占位新会话行与子会话缩进**。**v0.16（2026-12-15）人裁 V5b**：composer 给**会话内可切**的权限模式（`POST /sessions/{id}/permission`，双轴显式、`turn/start` 为每轮真相，ADR-0067）；左栏改标题行四图标（新建会话 / 自定义新建 / 新建分组 / 设置），分组与会话菜单改锚定浮层，设置与两个新建表单进居中浮窗；界面文案把「工作区」叫「分组」；§3.3 / §4.2 / §4.4 / §4.7 / F5 / F9 / R1 同步**。**v0.17（2026-12-21）统计行速率口径收敛**：只显示 TTFT 与 TPOT，删除「思考 R tok/s · 正文 T tok/s」分列；F12 同步，ADR-0063 由 ADR-0077 取代**。分歧点集中在「范式取舍表」（§3.3）、§3.4 吸收表与「开放问题」（§10）等人裁。
> 性质：产品需求文档，不是 OpenSpec change。落地时按 §9 的 S0–S3 切分，每个 S 单独立 change 走 propose → apply 流程。
> 术语纪律：与仓库一致——**轮**（turn）、**步**（step）、**会话**（session）、**围栏**、**审批**、**投影**、**工件**、**装配**、**折叠**。

---

## 1. 背景

### 1.1 mini-harness 现状（能力盘点）

写这份 PRD 时（2026-11-30），以下能力已在 `main` 上：

| 能力 | 现状 |
|---|---|
| 宿主会话 API（H1） | `minihns host`：常驻多会话 HTTP 服务，Bearer token 鉴权，17 条基础路由注册 + 可选静态 5 条（§附录 B；v0.8 计数更新） |
| 流式与事件回显（H2） | SSE 事件流（durable 帧 + ephemeral `model/delta` / `reasoning/delta`），游标续读，`stream/end` 终止语义；四入口（chat / run / serve / host）共用会话层 chunk 流，`serve --stream` 与 host 帧序列等价（2026-12-09 `session-stream`）；流式入口把 chunk 写成可回放的 `assistant/chunk` durable 记录（2026-12-09 `durable-stream-chunks`） |
| 事件词表 | 28 个具体事件类型（含 `assistant/chunk`）+ `error/*` 开放命名空间，schema v2，只追加日志为唯一真源 |
| 投影框架 | `GET /projections/{name}`，现只有 `todos`；壳按已定契约做「客户端过滤 + 客户端投影」 |
| 工具面 | bash（进程收容 M15a）、文件 read/write/edit（写前必读 CAS + 围栏）、memory（read/append/replace/write/search/delete + topic）、goal 三工具、todo/plan/ask_user/present（M14c）、技能 |
| 目标轮次（M13） | `goal/updated`、自动续跑、`[轮] n/cap`、stalled / paused / armed |
| 审批与问答 | `approval/request` → approve/deny 端点；`question/asked` → answer 端点 |
| 技能与斜杠命令（M14） | `GET /commands` 目录 + `POST /commands` 展开，渐进披露 |
| 记忆（MEM1/1b/2） | MEMORY.md 锚 + topic Wiki，`memory/loaded` 每轮注入 |
| 计量 | `usage` CLI（离线 JSON）、`usage.reasoning_tokens`、轮内 tool_calls |
| Provider | openai / deepseek / openrouter / mock 预设，显式 `--proxy`（ADR-0006） |
| 会话工作区 | 默认 `$MINIHNS_HOME/workspaces/<session_id>/`，显式指定；CLI `--resume` 从日志恢复；**host resume 仅同进程句柄**，跨重启重装配见 OQ15 |

一句话：**内核、宿主协议、事件流、投影、审批、技能、记忆、目标轮次全部就绪，缺的只是一个消费者**。

### 1.2 为什么现在提前做壳

roadmap 把「加壳」排在第三阶段（宿主协议冻结之后）。提前的理由：

1. **壳是宿主协议的第二个消费者**（第一个是 `chat` REPL）。契约缺口（snapshot 非全量、会话无标题、工件无法读取）只有真实 UI 才会暴露，越晚暴露越贵。
2. roadmap 自己已经把「壳时」工作清单列好了（§1.3），等于协议侧的准备工作已做完，壳是把它产品化。
3. UAT 至今靠 tty 场次，人工成本高、体验天花板低；壳能直接改善日常真实使用（这是最终目的，不是验证手段）。

**提前的代价**：宿主协议 v1 已在壳开工前冻结（`host-protocol-freeze`，2026-12-09，ADR-0060）；壳实现期间仍只允许加法演进。缓解：壳所有事件消费集中在一个客户端 reducer（§8.2），`/health` 的 `protocol: 1` + `features: ["delta","chunks"]` 做兼容开关；协议每动一次，只动 reducer 一处。

### 1.3 与 roadmap「壳时」清单的关系

roadmap「Host / Web 壳同步」一节划定的壳时工作，全部纳入本 PRD 范围，逐条对应：

| roadmap 壳时条目 | 本 PRD 归属 |
|---|---|
| UI projection：消息 / tool / approval / error / interrupted 行 | §5 F3–F7、附录 A |
| 首屏全量 replay | F3 |
| snapshot 快速基线 | F3 |
| gap / 重连状态机 | F14 |
| Turn 对齐分页 | F3 |
| 客户端按 seq 去重 | F3、§8.2 |
| 收到 `stream/end` 不重连 | F14 |
| 物理断线 wire 验证 | §11 验收 |
| attempt「先吐部分再失败」fixture | F4、§11 验收 |
| host↔chat 同 fixture 差分 | §11 验收 |
| R2 折叠/展开视觉 UAT | §11 验收 |

「更后」清单（active assistant stream baseline、`surfaceOp replace`、投影缓存、fork、日志导出 API、服务端事件 allowlist）**不在本 PRD**，与 ADR-0002 / host-stream-hardening 已定契约一致：snapshot 是消息基线不是 UI 全量、服务端不做投影。**2026-12-13 人裁修订**：原始事件日志下载放开为壳内经 `/history/events?from=0` 全量重建并导出 JSONL；仍不新增 host 侧日志导出 API、不读宿主文件路径。

---

## 2. 产品定位

### 2.1 一句话定位

**单用户、可远程访问的个人 agent 工作台：它不是「另一个聊天 app」，而是事件日志的投影**——界面上的每个元素都必须能回答「你来自日志的哪一条事件」。v1 只有一个 owner，可多设备/标签页访问；多用户无限期后置、不排期。

### 2.2 用户与场景

v1 用户只有一个：开发者本人（单 owner，可多设备/标签页）。多用户（账号、会话归属、隔离、配额）无限期后置、不排期。五个核心场景：

- **S1 派活**：一句话任务 → 壳建会话 → 目标自动分轮续跑 → 人在旁看轮次推进，随时插话。
- **S2 审阅**：审批卡弹出 → 看 diff / 命令 → approve/deny；围栏错误（写前必读、越界路径）可视化呈现。
- **S3 应答**：`ask_user` 问题卡 → 直接在卡片里回答，答案作为人类轮写回日志。
- **S4 回看**：历史会话列表 → 打开顶层已结束会话即自动续聊（resume）；恢复失败回退只读历史，子代理子会话只读查看，并可看事件时间线。
- **S5 管账**：看当前会话 token 消耗、窗口占用、记忆注入了什么 topic。

### 2.3 非目标（明确不做）

继承既有决策，不重新讨论：多租户与多人协作（无限期后置、不排期）、WebSocket mux、多模型路由、fork、插件容器、定时任务、应用市场/发现、生图视频、语音输入、移动端适配（桌面浏览器优先，能用即可）。**原始日志下载原为 v1 非目标，2026-12-13 人裁放开**：壳内经 `/history/events` 导出事件日志 JSONL，不开 host 文件路径与 ZIP 附件。**v1 远程不是匿名公网服务**：单 owner、HTTPS/反代、token 鉴权；公网匿名访问与多用户隔离不在 v1。

### 2.4 部署模式与阶段

| 模式 | 适用 | 必须满足 | 不包含 |
|---|---|---|---|
| 本地 loopback | 开发/单机 | 默认绑定 `127.0.0.1`；单 token | 远程访问、TLS |
| **v1 单用户远程** | 一个 owner 从其它设备访问 | HTTPS（内置或受信反代）、token 只走 `Authorization`、Origin/CSRF、限流与体量上限、M15b 写拒绝、协议冻结、durable chunks 重连 | 账号体系、会话归属、每用户隔离、配额 |
| **单用户 + 控制面（v0.9 新增，C1 在飞）** | 同上，但浏览器只连控制面 | `minihns web`（FastAPI + uvicorn）持用户令牌 `MINIHNS_WEB_TOKEN`、托管静态 UI、承担来源栅栏/CORS/per-client 限流；`minihns host` 只绑 loopback、不传 `--static-dir`、持服务令牌 `MINIHNS_HOST_TOKEN`；**host 零代码改动**、`protocol` 仍 `1`（ADR-0061） | 租户表、账号/IdP、PG/Redis、粘性路由、温池与进程编排、多副本 |
| **多用户（无限期后置）** | 多人共享一个 host | 若启动：账号/IdP、会话 owner、每用户 workspace、密钥/记忆隔离、审批归属、配额与审计、管理员 | **不排期**；只有人重新裁决才立项 |
| 公网匿名访问 | — | — | 不做 |

**阶段判定**：v1 壳前只做「本地 loopback + 单用户远程」；多用户无限期后置、不排期，不阻塞壳 v1。

---

## 3. 设计范式与原则

### 3.1 参照系的公共范式（2025–2026 主流 AI 助手）

WorkBuddy（截图两份）、Codex、Trae 的大众产品形态提炼出七条共同语言；**DSH 的 Web UI 是「架构照抄对象」的原厂实现**（React 18 + Vite，UI 按域拆包：会话骨架 / 工具行 / 侧栏各一个包），其交互细则在 §3.4 逐条吸收：

1. **三栏布局**：左 = 导航与历史（会话/任务列表、工作区、状态点）；中 = 对话画布 + composer；右 = 工件/内容面板（可折叠）。
2. **中央 composer 是第一公民**：大输入框 + `@` 上下文 + `/` 技能与命令 + 模型选择 + 权限开关 + 发送。
3. **代理工作透明化**：工具调用渲染为可折叠卡片（名称、参数、结果、失败态、耗时）；思考单独折叠区流式呈现。
4. **权限前置**：`允许完全访问` 类开关放在输入区，审批请求以打断式卡片弹出。
5. **产物双栏**：对话归对话，代码/diff/文档归右栏，点击可开。
6. **进度可感知**：todo / 计划 / 目标进度以侧板或内联卡实时呈现（goal rounds = 任务推进的脉搏）。
7. **信任徽标**：AI 免责声明常驻底部、会话与状态点（跑着 / 等输入 / 结束）一目了然。

### 3.2 六条运行时不变量 → 六条 UI 原则

产品的骨架直接从仓库的六条不可让步不变量推导，一一映射：

| 不变量 | UI 原则 |
|---|---|
| **A** 日志唯一真源，只追加 | 界面**没有自己的状态机**：一切可见内容由事件流（snapshot 基线 + durable 事件）经 reducer 推导；刷新 = 重放；不提供「编辑历史」 |
| **B** 工具是能力契约，失败也是结果 | 工具卡片三态齐全：成功 / **失败（与成功同权呈现，不隐藏不美化）** / 取消；截断与退出码如实显示 |
| **C** 回合主循环显式 | 轮与步是**视觉语言**：`[轮 n/cap]` 分隔线、步容器、`已用尽` / `目标已暂停` 终态横幅——与 CLI 的 stderr 行同构 |
| **D** 窗口预算与 `CONTEXT_WINDOW_EXCEEDED` | 计量条常驻（token / 窗口占用）；`error/context` 渲染为可解释的横幅而非裸错误 |
| **E** 围栏两条独立轴 + 工作区边界 + 写前必读 CAS | 权限预设映射 `sandbox` / `approval` **两个独立字段**（v0.8 修 D1：不得把 sandbox 档位当审批模式值）；CAS 体现为 diff 视图（先读后写的 before/after）；越界与未读写入渲染为围栏错误卡 |
| **F** 全程可观测 | 事件抽屉（F13）：任意时刻可展开原始 durable 事件按 seq 查看；界面元素的「来源事件」可追溯 |

### 3.3 范式取舍表（抄什么、改什么、不抄什么）

| WorkBuddy/Codex/Trae 元素 | 处置 | 理由 |
|---|---|---|
| 三栏布局、左栏会话/工作区/状态点 | **抄**（P0） | 与单用户多会话模型天然吻合 |
| composer：`/` 命令面板、模型选择、权限开关、建议词、免责 footer | **抄**（P0） | `GET /commands`、会话设置、审批模式全部有对应物 |
| composer：`@` 上下文 | **改**（P1）：v1 `@` 是路径引用提示（模型用 read 工具自取），不做服务端文件浏览 | 宿主 API 无文件列举端点；浏览 API 是协议扩展（OQ5） |
| composer：`+` 附件上传 | **不抄**（v1） | 无上传 API；`@` 路径引用替代；用户自己把文件放进 workspace |
| composer：语音输入 | 不抄 | 无此能力 |
| 模型选择器在 composer 里随切随用 | **改**：模型组合是**会话级**设置（建会话时选定，会话内不可换） | 与「多模型路由不做」决策一致；换模型 = 开新会话 |
| 右栏浏览器（打开任意 URL） | **不抄**：右栏只开**工作区内工件**（F10） | 无 web 浏览工具；右栏浏览器是 WorkBuddy 的产品面，不是 mini 的 |
| Codex 式 diff 审阅 | **抄**（P1） | CAS 天然提供 before/after 语义（OQ6 钉回执形状） |
| Trae 式 artifact 预览 | **抄**（P1） | `present/artifact` 就是为此设计的（M14c） |
| 定时任务、发现应用、专家/连接器市场、资料库 | 不抄 | 无对应能力；记忆管理 v1 仍走 CLI（F11） |
| 会话标题/摘要列表 | **抄**（P0）| 但宿主列表无标题字段（OQ2），见 F2 |
| 状态点 | **抄**（P0） | `status` 字段现成：跑着 / 等输入 / 空闲 / 结束 |

### 3.4 DSH Web UI 逐域吸收表（⟪DSH⟫ 条款出处见附录 D）

| 域 | DSH 机制（一手实测/包文档） | 壳 v1 处置 |
|---|---|---|
| 骨架 | resident shell：会话切换不换 DOM 骨架，同一 scrollport 与 composer 保留 React 身份 | **抄**（P0，§4.3） |
| 骨架 | 不可发送状态用 block 契约：输入区禁用、原因写进 placeholder，不弹错误窗 | **抄**（P0，F5） |
| 视图 | 会话体是视图 tab 环（chat / trajectory / 插件视图） | **抄**（P1，F13） |
| 画布 | Think row：折叠摘要一行滚动跟随流式增量，展开后移除跟随、settle 恢复定稿首行 | **抄**（P0，F4） |
| 画布 | 重试投影成一条静默状态行：倒计时锚定客户端接收时间、shimmer、`∞`、错误文案不回显凭据片段 | **抄**（P0，F4） |
| 画布 | 等首个 token **不用骨架条**：只有真实信号——思考行跟随真实 reasoning 增量、重试行文本 shimmer、静默状态行 | **抄**（P0，F4） |
| 画布 | 过程行视觉：文字与图标同色（tertiary 静置 / hover secondary），图标与 chevron 随字号缩放；运行指示是品牌鲸鱼动图（28×28 图、14×14 CSS 显示） | **抄配色与缩放**（P0，F4）；**鲸鱼不抄**，改用 Trae 式灰阶点阵块图标 + `正在X` 相位文案 |
| 画布 | 压缩渲染为 checkpoint 位置的单条折叠行：不替换上方 transcript、显示被替换条目数与估算 token | **抄**（P0，F12） |
| 画布 | 非用户消息默认折叠披露行：头行 = 角色名 + 生产者名；体按生产者声明的形式渲染（catalog 列条目、instructions 列文件），141px 滚动上限 | **抄**（P0，F3） |
| 输入坞 | TodoDock（order 0）/ Goal / QueueDock 依次挂 composer 上方；空表自隐藏、折叠头带按状态计数（零段省略） | **抄**（P1，F5/F8） |
| 输入坞 | 队列 ≥2 行折叠为「n 条排队消息」（180px 滚动上限）；每行可编辑/删除/严格转向 | **半抄**（P0 只读展示；队列操作 API 缺，OQ11） |
| composer | 审批/问答**原位接管 composer**（琥珀条 + 理由标题 + 一次性 allow/refuse），无遗留占位卡 | **抄**（P0，F7） |
| composer | 权限芯片在底行：安全预设即时提交 `/permission`；Full access 走页内 Modal + 知情勾选 | **抄形态**（P0，F7；v0.16 起会话内可切换，v1 只读口径作废） |
| composer | Enter/Cmd+Enter 语义可配（Queue/Steer）；Shift+Enter 换行；草稿跨会话保留（InputHub 镜像 store） | **半抄**（P0，F5；Steer 语义 mini 缺，OQ9） |
| 工具 | 行内卡 + 详情共享同一**纯卡片模型**；渲染意图（terminal/read/diff/search/web）；未注册工具名落通用卡；生命周期四态只来自冻结事件切片 | **抄**（P0，F6） |
| 工具 | 工具详情五 tab：Summary / Payload / Result / Schema / Timing | **抄**（P1，F6） |
| 侧栏 | 状态点优先级：待决交互（琥珀）> 运行（蓝）> 后代运行 > 未读完成（绿）；子代理会话不进侧栏、从父会话目录进 | **抄**（P0，§4.2） |
| 侧栏 | 占位新会话行（首条消息前无菜单无时间）；hover 卡复制完整路径/标题；自动标题 + 手动改名 pin 住 | **抄**（P0/P1，F2；标题见 OQ2） |
| 轨迹 | 开发者视图：Turn·Step 导航、SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 着色流、指标 chips、内联 JSON 参数 → 结果 | **抄**（P1，F13） |
| 承载 | 桌面壳令牌只在主进程、渲染层拿不到令牌（自定义协议 + cookie 独占） | **不抄**：纯浏览器壳下 token 进 localStorage 是已知妥协（OQ8 ticket 可改善） |
| 组合 | UI 组件全 slot 注册、53 个 client-ui 包、视图/节点可插件注入 | **不抄**：mini 不做插件化 UI；reducer 按 key 分发即可 |

---

## 4. 信息架构与布局

### 4.1 三栏总布局

```
┌────────────┬───────────────────────────────┬───────────────────┐
│ 左栏 240px │  中栏（自适应，最宽）           │ 右栏 0–640px 可折叠 │
│            │                               │                   │
│ [新会话]    │  会话头（标题·工作区·模型·审批）  │  目标区（相位/轮次） │
│            │  [视图：对话 | 轨迹]            │  ─────────────    │
│ 工作区      │  ┌───────────────────────┐     │  工件 / 工具详情   │
│  ▸ 工作区A  │  │ 对话画布（滚动区）        │     │  （详情五 tab：    │
│   ● 会话1  │  │  轮分隔线 [轮 2/8]       │     │  Summary/Payload  │
│   ○ 会话2  │  │  用户气泡 / 上下文披露行   │     │  /Result/Schema   │
│  ▸ 未分组   │  │  思考行（跟随摘要，折叠）  │     │  /Timing）        │
│   ● 会话3  │  │  正文（流式）            │     │                   │
│            │  │  工具卡 bash…（折叠）    │     │                   │
│            │  │  压缩行（checkpoint）    │     │                   │
│            │  └───────────────────────┘     │                   │
│            │  Todo 计划条（空自隐）· QueueDock │                   │
│ ─────────  │  composer（多行 + / + @ + 权限） │                   │
│ token 计量  │   ↑审批/问答原位接管 composer   │                   │
│ 底部免责    │                               │                   │
└────────────┴───────────────────────────────┴───────────────────┘
```

- 响应式底线：窗口 < 1000px 时右栏收起为抽屉；< 720px 时左栏收起——**中栏永远可用**。
- 画布左缘 16px 为历史索引轨（F4，P1），不占正文宽度；右缘留给滚动条与「回到最新」。
- 深浅色跟随系统，手动切换 P1。

### 4.2 左栏：会话与导航

- 顶部「新会话」（主按钮，见 F2）。⟪DSH⟫ **按工作区新建**：当前上下文是一个**工作区**（= 一个目录 + 它自己的默认值，§4.7），主按钮零表单在该工作区下建会话，只问一句任务；落点是**最后一次选中的工作区**（选中态跨刷新保留），从未选中或没有自建工作区时落「未分组」组（请求体不传 `workspace`）。旁边的「自定义…」仍打开全字段面板。
- 会话列表数据源 `GET /sessions`（启动扫描的磁盘索引 + 活句柄），按 **工作区** 两级展示（⟪DSH⟫ Group by = Workspace 默认；mini 的工作区 = 目录路径 + 壳侧标题 + 工作区默认值），未归类会话归「未分组」组（⟪DSH⟫ Ungrouped，恒排最后；**没有任何按钮**——无「＋」、无「…」菜单，点组头 = 取消选中工作区，见 §4.7.3）；工作区组头 = 文件夹图标 + 标题（空取路径末段），**不可折叠**；组内按 `created_at` 倒序；每组首屏 5 条 + 「显示更多」（每次 +5，不持久化）。
- 每项：单行 28px（最小高度 28px、`padding: 0 6px`、4px 圆角）：状态点、标题、相对时间与会话菜单同槽互换（静置只显时间；hover / `focus-within` / 菜单打开时同一槽位显示 24×24 `…` 菜单按钮，行底 `--surface-hover`）；`turns` 徽标已移除，轮/步计数只在 composer 卡下统计行展示。⟪DSH⟫ **状态点语义与优先级**：待决交互（琥珀点：等审批 / 等回答）＞运行中（蓝点）＞空闲/已结束（灰点）；hover 显示完整状态文案（无障碍同文案）。**待决态只对当前会话可判**：`GET /sessions` 没有 `pendingInteraction` 字段，非当前会话只按 `running` / `idle` / `ended` 显示，不得伪造（宿主扩展记 B 账）。
- ⟪DSH⟫ **子会话收纳**：`depth > 0` 的委派子会话不占主列表，缩进挂在父行下、点击进只读查看（不自动 resume，见 F13；M12 父子字段现成）；父行在子会话运行时继承运行指示。
- ⟪DSH⟫ **占位新会话**：刚建好还没发首条消息的会话渲染为占位行（无时间戳、无菜单），首条消息落地后才成为正常行。
- 底部：免责文案「内容由 AI 生成，请核实重要信息」（token 计量已移到 composer 输入卡下方的统计行，见 F12）。

### 4.3 中栏：对话画布 + composer

- ⟪DSH⟫ **常驻骨架（resident shell）**：新建/切换会话不重建页面骨架，同一滚动区与 composer 保留 DOM 身份，只有会话头与画布出口换内容——切会话不掉输入焦点。
- 会话头：session_id 短形、标题、工作区路径、模型组合、审批模式、status 徽标；视图 tab（对话 / 轨迹，F13）。
- 画布：按 §5 F3–F9 的组件渲染事件流；轮/步视觉语言见 §3.2-C；正文富文本与按钮图标见 §4.6。
- **输入坞**（composer 上方常驻条，⟪DSH⟫ 形态）：Todo 计划条（F8，空自隐）→ QueueDock 排队行（F5）。
- composer：见 F5（输入卡上下两层 + 卡下统计行）。

### 4.4 右栏：TRAE 式工具面板（文件 / 代码变更 / 工件 / 工具详情）

- 顶部为工具页签：**文件**（当前内容）/ **代码变更**（变更总览与 Diff）/ **工件**（F10 Preview）/ **工具详情**（F6 五 tab）；目标区（F8）保留为页签上方可折叠的 mini 专有摘要条，不与文件工作区争夺主区。
- 默认折叠；点击「打开文件」「查看变更」「工件卡」或「工具详情」时自动展开并切到对应页签。右上角常驻展开/收起按钮，快捷键对齐 TRAE：macOS `⌥⌘/`、Windows/Linux `Ctrl+Alt+/`；展开状态按会话保存在本地，切换会话不强行关闭。
- 宽度默认窗口的 40%，限制 `360–720px`，拖动中线调宽（P1）；<1000px 时改为右侧抽屉。展开/收起不改变会话数据、不暂停流式渲染，中栏 composer 保持 DOM 与焦点。
- **代码变更页**对齐 TRAE 的「总览 → 文件 → Diff」三层：头部显示本次变更的文件数与总 `+n −n`；其下为变更文件列表（路径、单文件 `+n −n`、当前选中态）；选中文件后右侧/下方展示该文件行级 Diff。多文件时列表与 Diff 同屏，窄抽屉时先列表、选中后进入单文件并保留返回。
- **文件页**：头部为工作区相对路径（省略中间段、hover 显全）、`内容 / Diff` 分段控件与关闭按钮；正文只读，代码带行号与等宽字体，Markdown 提供 `预览 / 源码`，图片适应面板宽度。文件后续被同一工具再次修改时刷新内容并显示「已更新」戳；**不提供接受/拒绝、回滚或保存按钮**——mini 工具写入已经生效，宿主没有 revert 协议。
- TRAE 对照依据：官方「SOLO 模式概览」的查看变更/代码变更流程与「工具面板」的编辑器、文档、终端、代码变更分工；mini 不搬浏览器、部署、集成与插件市场入口。

### 4.5 折叠行与行内按钮通用规范

适用于画布内所有「摘要行 + 展开体」节点：思考行（F4）、工具行（F6）、上下文披露行（F3）、压缩行（F12）、轮摘要行（F4）、子代理卡（F6）。

**4.5.1 结构与视觉**

```
┌──────────────────────────────────────────────────────────────┐
│ [图标16] 摘要（单行省略）· 元信息(更淡)     [动作按钮] [动作按钮] › │  ← 24px，摘要行
│ ▾                                                            │
│    展开体（左缩进 24px，无引导线、无边框无底色）                  │
│    …                                                          │
└──────────────────────────────────────────────────────────────┘
```

- 摘要行：最小高度 24px（行高 24px），左右 8px 内边距，无圆角（0）；图标 16px，摘要 14px（行高 24px），元信息（耗时/计数/路径）12px 更淡一档；chevron 12px，**展开时顺时针旋转 90°**，随行动画。
- 默认无边框无阴影无底色；hover 不出现底色，只把摘要文字升一档（`--fg-secondary` → `--fg`，非活跃父行 `--fg-muted` → `--fg-secondary`）；键盘 focus 2px outline，不断在圆角外。
- 展开体：左缩进 24px，无引导线（`border-left-width: 0`）；上下各 4px 内边距、左内边距 4px；子行间距 2px；自身不嵌套底色卡片。

**4.5.2 状态机**

```
running ──(tool/result | model/response | turn/end)──▶ settled
   │                                                     │
   └── 用户点开/收起（允许）                               ├── auto_fold_on  → folded
                                                         └── auto_fold_off → 保持用户当前态
```

| 态 | 摘要行 | chevron | 行内按钮 |
|---|---|---|---|
| running（未定稿） | 图标扫光、计时走秒 | 可用 | 只显示「详情」；不显示依赖结果的按钮（如「查看变更」） |
| settled + expanded | 图标静态 | 朝下 | 全部可用 |
| settled + folded | 图标静态 | 朝右 | 全部可用（折叠不影响右栏动作） |

- **定稿瞬间不抢用户控制权**：节点从 running→settled 时，若用户当前是展开态，保持展开，不自动收起；自动折叠只对「用户从未手动操作过」的节点生效（见 4.5.5）。
- 用户手动展开过的节点记 `userTouched=true`，会话内不再被自动折叠。

**4.5.3 点击区域与手势**

| 命中区域 | 动作 | 备注 |
|---|---|---|
| 摘要文字 / 元信息 / 空白区 / chevron | 切换展开 | 整行是一个 `<button aria-expanded>` |
| 行内动作按钮（打开文件 / 查看变更 / 详情） | 打开右栏对应页 | `stopPropagation`；**不**改变展开态 |
| 行内按钮 `hover` | 显示 tooltip（150ms 延迟）+ `aria-label` | 触屏长按同 tooltip |
| 右键 | 浏览器默认菜单 | 不做自定义右键菜单 |

- 双击摘要不选中文字（`user-select: none` 仅限摘要行；展开体可选中可复制）。
- 触屏：行内按钮常显（无 hover），命中区 ≥ 44×44。

**4.5.4 键盘**

- Tab 聚焦到摘要行；`Enter` / `Space` 切换展开；再 Tab 进入行内按钮；`Enter` 触发。
- 展开后焦点**不**自动跳入展开体（避免流式时焦点被拉走）；用户按 Tab 自然进入。
- 展开体内按 `Esc` 收起并把焦点还给摘要行。
- `aria-expanded` / `aria-controls` 指向展开体 id；展开体 `role="region"`。

**4.5.5 自动折叠规则**

- 开关：F16「对话流节点自动折叠」，默认开；只影响本地 UI 状态，不写日志。
- 触发：`turn/end` 到达后，对该轮内 `userTouched=false` 的工具节点与思考行执行收起；轮摘要行本身出现（见 F4 轮完成折叠）。
- 不触发的：用户已手动操作的节点；当前视口内正在被阅读（展开且鼠标悬停）的节点——等其离开视口或收起后再折叠。
- 历史回放（`/history/events?from=0` 全量）：已结束的轮直接按折叠态渲染，不播折叠动画。

**4.5.6 展开与流式**

- running 节点展开后，新增内容**追加到展开体尾部**；若用户位于展开体底部则跟随，否则停止跟随并在展开体底部显示「↓ 新内容」提示（与 F4 画布跟随同规则，各自独立判定）。
- 思考行展开时移除跟随摘要（F4 三段式）；工具行展开时实时显示 `tool/call` 参数与到目前为止的 stdout 增量（有则显示）。
- 展开体高度上限 320px（工具输出 / 思考正文），超出内部滚动，不撑开画布；轮摘要行的展开体无上限（它就是该轮过程的容器）。

**4.5.7 滚动与布局稳定**

- 展开/收起动画 140ms，只动 `height` + `opacity`；`prefers-reduced-motion` 下立即切换。
- 用户视口上方的节点折叠不得使当前阅读位置跳动：浏览器 scroll anchoring 之外，reducer 在折叠时记录锚点节点的 `getBoundingClientRect().top` 并补偿 `scrollTop`。
- 新节点插入画布尾部时遵循 F4「回到底部」规则，不受折叠态影响。

**4.5.8 按钮层级与上限**

- 一轮/一组文件变更只保留一个文字按钮「查看变更」（放在轮摘要行右侧）；单行工具节点最多两个图标按钮（优先「打开文件」「详情」），其余功能进右栏。
- 危险操作（取消、拒绝审批、删除）不放进 hover 行按钮；它们只出现在 composer 接管条或会话菜单。
- 按钮顺序固定：主动作在左，次动作在右，chevron 最右。

**4.5.9 判据**

- 点击「打开文件」不改变行展开态；点击摘要不打开右栏（Playwright 断言两者独立）。
- running→settled 且用户已展开：保持展开。
- 关闭自动折叠后，已结束轮的节点保持用户态。
- 回放历史会话首屏不播折叠动画。
- 键盘：Tab→Enter 展开→Tab 到按钮→Enter 打开右栏→Esc 关闭右栏且焦点回摘要行。
- 折叠视口上方节点，当前阅读位置偏移 ≤ 2px。

---

### 4.6 消息正文富文本与按钮图标化（V3，已实现）

现状：画布正文按 Markdown 子集渲染（规格「正文 Markdown 子集与流式渲染」），过程行图标、行内动作按钮已落地；用户消息为带 `--surface-raised` 底色的圆角气泡，助手正文保持无底色、无边框、无圆角。

**4.6.1 正文渲染管线**

- 作用域：只对 **assistant 正文**与**用户消息**启用 Markdown；过程行摘要、工具参数、事件视图 JSON 仍按纯文本。
- 安全：解析结果必须是 React 节点，**禁用 `dangerouslySetInnerHTML` / `innerHTML`**；原始 HTML 一律当文本显示（与规格现有条款一致，不放宽）。
- 支持子集：段落与硬换行、ATX 标题（h1–h4，视觉降级为最多两级字号）、有序/无序列表（解析器输出扁平列表，不产生嵌套）、粗体/斜体/删除线、行内代码、围栏代码块、引用块、链接、水平线、表格；**不支持**原始 HTML、数学公式、脚注、任务列表勾选交互。
- 排版节奏（对齐 DSH 一手值）：段落 `margin: 16px 0`；h1–h3 上 32 / 下 16，h4 上下 16（字号仍最多两级）；列表 `margin: 16px 0`、`padding-left: 18px`、相邻项间距 6px；引用块 `border-left: 2px` + `padding-left: 14px`、`margin: 16px 0 0`；`hr` 高 `0.5px`、上下 32px、无边框、底色 `--line`；行内 code `0.5px` 边框 + 左右 5px 内距 + 4px 圆角；链接默认无下划线，hover / `focus-visible` 出 dotted 下划线（offset 3px）。
- 用户消息气泡：带 `--surface-raised` 底色、`rounded-xl`（12px 圆角）、内距 10px 16px、无描边；助手正文保持无底色无边框无圆角。
- 流式：未闭合围栏按「已开代码块」渲染，闭合后不得重排或跳滚动；增量按 250ms 合并重解析，重解时保持滚动锚点与文本选区。
- 代码块：语言标签（缺省 `text`）、等宽字体、`overflow-x: auto`、不默认显示行号；hover 出现「复制」图标按钮，复制成功回显 1.5s；超过 400 行显示折叠条，展开不改滚动位置。
- 链接：仅 `https:` / `http:` 与显式工作区相对路径（P1 内链，点击进右栏文件页并滚到行）；`javascript:` / `data:` / `file://` 不渲染为链接；外链 `target="_blank" rel="noopener noreferrer"`；裸路径不自动变链接。
- 回归降级：解析异常时整条消息回落纯文本并保留原文，不得吞内容或显示半截。
- 判据方向（propose 时细化）：同一段文本在「首屏 snapshot」「durable 回放」「刷新」三条路径渲染一致；围栏未闭合→闭合不引起布局跳动；payload 含 `<img src=x onerror=...>` 时 DOM 无新增 `img`。

**4.6.2 按钮图标化**

- 图标集：统一 16px 线性描边图标，继承 `currentColor`；纯图标按钮必须有 `aria-label` 与 tooltip（150ms 延迟）；命中区 ≥ 32×32（触屏 ≥ 44×44）。
- 图标化（只留图标）：composer 的发送 / 停止、`/` 与 `@` 触发、权限模式；右栏展开/收起与关闭；`↓ 回到最新`；代码块复制；消息操作（复制、跳到事件 seq）；左栏折叠；会话项菜单。
- 保留文字：`新建任务`、`查看变更`、`打开文件`、`详情`（§4.5.8 的按钮层级）、审批/问答接管条的动作、删除/取消的最终确认。
- 一致性：同一动作在画布、右栏、composer 用同一图标；图标与文字并存时图标在左、间距 6px；图标不参与扫光（扫光只属于过程行与轮标题）。
- 状态：禁用 = 40% 不透明度且无 hover；加载中 = 图标静止 + `aria-busy`；`prefers-reduced-motion` 下不引入新动效。

### 4.7 工作区、预设与新建会话（V4，已实现）

> **apply 期间裁决（2026-12-13）**：①「未分组」组**恒在末**，即使没有未归类会话也渲染组头（否则「点组头取消选中」无处可点）；空列表文案仍显示在组内上方。②零工作区时自定义面板内联「先建工作区」，路径未定不可提交；若全局默认 `Settings.defaults.workspace` 已填，则视为已定路径可直接提交。③「改默认值」菜单编辑 `preset`；其余默认值（`profile`/`provider`/`fixture` 等）由工作区表单与全局默认给出。④E2E 宿主启动加 `--fixture`，让零表单请求走宿主默认 mock provider。

**问题**：S0–S4 + V2/V3 落地后，新建一次会话仍要把 provider / model / base_url / api_key_env / proxy / workspace / 三档预设 / max_steps 等十来个字段逐个填一遍（[NewSessionPanel.tsx](shell/src/components/NewSessionPanel.tsx)）。主流 harness 里这些**都不是每次要填的东西**：目录是持久实体，模型与权限是它的默认值，新建只问一句话。这层实体与 DSH 同名，叫**工作区**（= 一个目录 + 它自己的默认值）。

**术语**：「工作区」指壳侧持久实体 `Workspace`（含标题与新建会话默认值）；**会话的 `workspace` 字段**是宿主 `GET /sessions` 返回的目录字符串，归组只看「规范化后字符串相等」。两者不是同一个东西，正文不混用。

#### 4.7.1 一手对照（2026-12-13 调研）

| 来源 | 工作区如何建模 | 新建必填 | 默认值从哪继承 |
|---|---|---|---|
| ⟪DSH⟫ | 一等实体 `WorkspaceId` + 规范化路径（`realpath` 作唯一性）+ 标题 + 有序 `sessionIds`，持久化为 `workspace` 域 v2（`workspaces` 表 + 全局状态：顺序、`archivedSessionIds`、`pinnedSessionIds`、`defaultWorkspaceId`）；会话按 `SessionHeader.cwd` 归组 | 先选工作区（未选 composer 禁用）+ 一句 prompt | 模型：`agent-default-model` 的 provider/model/effort 存 profile patch，**只对新会话生效**；权限：`permission` 默认值同样只影响之后创建的会话；preset 记进会话日志供复用 |
| ⟪DSH⟫ Web 列表 | Group by = Workspace（默认）/ Workspace Tree；每组首屏 5 条 + Show more；排序 Last updated（按最近用户 prompt）/ Manual；pinned 置顶；归档三态过滤（默认隐藏） | — | — |
| Codex CLI | 无 project 实体：`~/.codex/config.toml`（全局）+ `.codex/config.toml`（仓库级，需 trust 且不能覆盖 provider/profile）+ `--profile` 预设文件 | 目录 + 一句 prompt | `model` / `approval_policy` / `sandbox_mode` 全在 config；`resume --last` 默认只列当前 cwd 的会话，`--all` 跨目录 |
| TRAE Work | 工作区 = 打开过的文件夹，左栏工作区 → 会话两级；顶栏「新会话」落在当前工作区 | 选工作区 + 指令 | 模型在输入框切换（全局选择） |
| WorkBuddy | 每个任务独立 workspace，未指定则自动建目录 | **只有「描述任务」必填** | 模式/模型/目录/技能/权限全有默认值 |

出处：DSH `packages/workspace/workspace/README.md` 与 `docs/subsystems/workspace.md`、`packages/client/ui-workspace/README.md`、`packages/core/agent-default-model/README.md`、`packages/client/ui-permission-presets/README.md`；Codex [config reference](https://developers.openai.com/codex/config-reference) 与 [CLI reference](https://developers.openai.com/codex/cli/reference)；TRAE Work 快速开始；WorkBuddy Task bar。**没查到一手资料的**：DSH 配置文件的确切磁盘路径、TRAE/WorkBuddy 是否把「每个目录的默认模型/权限」持久化（只见全局默认 + 单任务覆盖）——后者是本 PRD 的**主动加法**，不声称有对照。

#### 4.7.2 数据形状（壳侧，零协议改动）

```ts
// shell/src/core/workspaces.ts（纯函数）+ shell/src/runtime/prefs.ts（唯一持久化边界）
type Workspace = {
  id: string;                 // uuid，由壳生成（首次创建）
  path: string;               // **绝对**路径（必须以 / 开头），规范化 = trim + 去尾斜杠；相等即同一工作区
  title: string;              // 默认取路径末段，可改（不改 path）
  defaults: {                 // 全部可缺省；缺省字段不发给宿主，删键 = 回落全局默认
    preset: "standard" | "readonly" | "full";   // 展开成 sandbox + approval 两轴
    profile?: string;         // 指向 Settings.profiles[].name
    provider?: string; model?: string; base_url?: string; api_key_env?: string; proxy?: string;
    fixture?: string; append_system_prompt?: string;
    max_steps?: number; window?: number; reserve?: number;
  };
  createdAt: string;
};

type WorkspaceState = {
  version: 1;
  workspaces: Workspace[];
  order: string[];                  // 工作区在侧栏的显示顺序
  lastSelectedWorkspaceId?: string; // 最后一次选中的工作区；跨刷新保留。不设 = 未选中（顶部「新会话」落「未分组」）
};
```

**两级配置（工作区 `defaults` → 全局默认 `Settings` → 宿主默认）**：

| 层 | 在哪 | 内容 | 优先级 |
|---|---|---|---|
| **全局默认** | `shell:settings:1`（既有 `Settings`） | `profiles[]`（provider/model/base_url/api_key_env/proxy）+ `defaults`（preset/max_steps/window/reserve） | 基线：任何工作区没写的字段都用它；**只是配置层，不占侧栏工作区位** |
| **工作区级** | `shell:workspaces:1` 的 `Workspace.defaults` | 同名键的覆盖 | 覆盖全局默认；只作用于该工作区的新会话 |
| 宿主默认 | `POST /sessions` 的缺省语义 | 没传的字段由宿主决定 | 兜底 |

解析顺序固定为 **工作区 `defaults` → 全局默认 `Settings` → 宿主默认**，逐键取第一个有值者；工作区里删掉某键 = 回到全局默认的值，而不是清空。

**「未分组」是派生视图，不是实体**：会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）归「未分组」，标题恒为「未分组」、恒排最后、**没有任何按钮**（没有「＋」、没有「…」菜单），也不进 `WorkspaceState.workspaces[]` / `order[]`；点它的组头等价于「取消选中工作区」。用户级配置仍然存在，但只是**全局默认**（`Settings`：`profiles` + `defaults`），不占侧栏工作区位，也没有 `userLevelSessionIds` 之类的会话认领集合。在「未分组」里新建会话（顶部按钮在未选中工作区时的落点）**不传 `workspace`**，由宿主落到 `$MINIHNS_HOME/workspaces/<session_id>/`（用户目录下）；工作区内新建才把 `workspace` 固定成 `workspace.path`。

- 持久化键 `shell:workspaces:1`，工作区清单与 `lastSelectedWorkspaceId` 存同一份；读写只在 `runtime/prefs.ts`（`stores` 禁止碰 `localStorage`，`core` 禁止碰 DOM，见 `scripts/shell-gates.sh`）。
- 解析失败 / 结构不符 → 回落空集合，**不抛错、不阻塞启动**（与 `loadSettings` 同风格）。
- 壳侧工作区**不写宿主**：主机重启、换浏览器后会话仍在（`GET /sessions` 是真相），只是工作区标题与默认值丢失、这些会话落进「未分组」组（代价记 OQ20）。

#### 4.7.3 交互

- **侧栏两段**：顶部工具条常驻「新会话」（`new-session-open`）+「自定义…」（`new-session-custom`）→ 各工作区（按 `order`）→ 末尾「未分组」。会话归属：会话的 `workspace` 字段等于某工作区 `path` → 该工作区；其余 → 「未分组」。工作区组头 = **文件夹图标 + 标题**（空取路径末段），**不可折叠**（无 chevron、无 collapse 状态）；组头可点选（`data-selected`），点「未分组」组头等价于「取消选中工作区」。选中态写进 `lastSelectedWorkspaceId`（与工作区清单同一份持久化状态），刷新后保留；从未选中时没有选中工作区。
- **「未分组」组没有任何按钮**：不渲染「＋」、不渲染「…」菜单（因此也没有改名/改默认值/移除）。想在该组里新建，先点它的组头取消选中，再点顶部「新会话」——请求体不带 `workspace`（落用户目录下的会话目录）。
- **顶部「新会话」（默认路径）**：点击 = 直接 `POST /sessions`，落点 = **最后一次选中的工作区**；从未选中或没有自建工作区时落「未分组」组（**不传 `workspace`**，宿主落到用户目录下的会话目录）。目标为工作区时请求体 = 该工作区 `defaults` 覆盖全局默认后展开出的字段 + `workspace=workspace.path`，**零表单**；建好后画布进空态，焦点落 composer，首条消息就是任务。
- **工作区内新建**：工作区组头 hover 才出现「＋」（`new-session-in-<id>`）；它等价于「选中该工作区 + 顶部新会话」——目标固定为该工作区，且该工作区同时成为选中工作区（写 `lastSelectedWorkspaceId`）。
- **图标按钮**：「＋」与「…」都只在 hover 时出现，复用壳里既有的 `IconButton`（`label` 同时落 `aria-label` 与 `title`），不新造组件。
- **「自定义…」面板**：唯一能覆盖全部 `POST /sessions` 字段的入口，按「目标工作区默认值 → 无工作区时回落全局默认 `Settings`」预填；目标工作区初始值 = 当前选中工作区（无选中时「未分组」）。没有任何工作区时面板内联「先建工作区」区块，未填绝对路径前不能提交。路径可从「已知工作区下拉」选（来源 = `GET /sessions` 里出现过的会话 `workspace` 字段去重），也可手输（必须以 `/` 开头，否则拒绝）。
- **面板保留但折叠**：F2 原面板字段一个不少，收进 `<details>高级</details>`；默认折叠，手改只影响本次会话**不写回工作区**（改工作区默认走工作区设置）。
- **工作区设置**：组头「…」菜单 → 改名、改默认值（预设/profile/数值）、「设为默认工作区」（= 写 `lastSelectedWorkspaceId`，与点选组头同效）、移除（**只解除归属，不删目录、不删会话**）；预设回落与「路径被宿主拒绝」都以组头角标呈现，`title` 给全文。
- **记住上次取值**：新建工作区时以「最后一次成功创建的请求体」为初值（壳内内存 + `shell:settings:1` 已存 profile），之后以工作区 `defaults` 为唯一真相；**不再提供「跨会话记住表单」**这条隐式状态（DSH 的默认值也只作用于未来会话，不回溯）。
- **会话不会因工作区消失而丢**：工作区移除后其会话回到「未分组」组。

#### 4.7.4 默认值继承语义

- `POST /sessions` 的字段语义不变：**只有传了的才生效**，没传走宿主默认。解析顺序是「工作区 `defaults` → 全局默认 `Settings` → 宿主默认」，逐键取第一个有值者；「未分组」新建只走后两层。工作区删键 = 回落全局默认，不是清空。
- 围栏仍是两条轴：工作区存的是**具名预设**（§3.3 D1），提交时展开成 `sandbox` + `approval`；「完全访问」仍要 `/health.capabilities` 双开（OQ16）事前预判，未开时该预设在选择器里禁用并给原因，**不靠 400 事后才知道**。
- 工作区 `path` 与宿主启动期固定工作区冲突时（远程形态 `--workspace` 固定，请求体换路径 400），新建直接给出该 400 的人话文案并把工作区标为「不可用」，不静默失败。
- 路径**不做 `realpath` 归一**（前端不可知，符号链接与大小写由宿主校验）：同一目录的不同写法会产生两个工作区；不自动合并。

#### 4.7.5 明确不做

- **不做「用户级」工作区**：用户级配置仍然存在，但只是全局默认（`Settings`），不占侧栏工作区位、不做会话认领集合。工作区是一级平铺，不做多级树。
- **不做工作区组头的折叠/展开**：没有 chevron、没有 collapse 状态（长列表靠每组 5 条 + 显示更多控高）。
- **不做宿主侧 workspace 域持久化**（DSH 的 `workspace` 域 v2 / 全局顺序 / pin / 归档）：那是协议加法，记 OQ20 与 B 账；本 change 只做壳侧 localStorage。
- **composer 内切模型 / 切审批已放开**（v0.16，2026-12-15 人裁）：模型与权限都以会话内切换为准（`session-model-switch` / `shell-v5-permission-and-layout`）；权限以 `turn/start` 为每轮真相（ADR-0067）。
- **不做会话克隆 / fork**（DSH 的 Fork 从最后一个完成 turn 分叉；mini 无协议支持，`deferred`）。
- **不做会话归档 / pin**（OQ10）；**不做**「跨目录会话搜索」「工作区级技能/连接器」「工作区级记忆作用域」。
- **不改** `GET /sessions` 形状、不新增路由、不新增运行时依赖。

#### 4.7.6 判据方向（propose 时细化成 Scenario）

- 同一工作区连续新建两次会话，第二次**零次键盘输入**即完成创建（E2E 断言请求体字段与工作区 `defaults` 逐字段相等）。
- 顶部「新会话」落**最后一次选中的工作区**（刷新后仍如此，请求体 `workspace` 等于该工作区路径）；从未选中或没有自建工作区时请求体不含 `workspace`、会话落「未分组」组；点「未分组」组头后再点顶部按钮，请求体也不含 `workspace`。
- 刷新页面后工作区、顺序、`lastSelectedWorkspaceId` 与刷新前一致；`localStorage` 内容被改成非法 JSON 时页面照常启动且不出现工作区。
- 工作区路径与 `GET /sessions` 里某会话的 `workspace` 字段完全相同 → 该会话落进该工作区；路径仅尾斜杠不同也算同一工作区；`path` 不同的两个工作区各自建组；不匹配任何工作区的会话落「未分组」组。
- 「未分组」组头**没有任何按钮**；工作区组头无 chevron、点击不折叠；组头图标按钮都有可访问名（`aria-label` + `title`）。
- 「完全访问」预设在没有 `allow_*` 能力时不可选且给出原因；选中「标准」时请求体 `sandbox=workspace-write&approval=ask`。
- 删除工作区后其会话出现在「未分组」组，且不发送任何 `DELETE`。

---

## 5. 功能需求

优先级：**P0** = v1 必须；**P1** = v1 尽量；**P2** = v1 之后。每条给「依赖」（现有 API/事件）与「判据」（可验证）。

### F1 鉴权与启动（P0）

- 依赖：`MINIHNS_HOST_TOKEN`（≥32 字符）、Bearer 鉴权、Origin allowlist（v1 单用户远程；不再接受通配 CORS）、HTTPS/受信反代。本地 loopback 可走明文，非 loopback 默认拒绝明文。
- 描述：首屏登录框粘贴 token，存 localStorage，全程 `Authorization: Bearer`；401 一律回登录框并提示。壳不内置 token、不读环境变量。v1 只有一个 owner，token 即全部权限；多用户账号体系无限期后置、不排期。
- **OQ3**：静态资源由谁承载（host 加只读静态路由 / 独立静态服务 + 反代）。建议 host 加只读路由（小改，单独 change），开发期用 vite proxy 反代到 `127.0.0.1:19410`。**已落地（2026-12-08，`host-static-assets`）**：host 加可选 `--static-dir`，只读服务该目录；静态 `GET|HEAD` 免 Bearer，仍过 Host / Origin / `Sec-Fetch-Site` 栅栏；缺省不挂路由。
- 判据：无 token 或错 token 时无任何数据泄漏（全部 401 呈现）；SSE 用 `fetch` 流（`EventSource` 不能带 header，H1 已定）；非 loopback 明文请求被拒；跨源未列入 allowlist 的请求被拒；token 不出现在 URL、日志与错误正文里。

### F2 会话管理（P0）

- 依赖：`GET /sessions`、`POST /sessions`、`DELETE /sessions/{id}`、`POST /sessions/{id}/resume`。
- 列表：见 §4.2。标题见 OQ2 的落地结论：首条**人类** user 消息折叠空白后截 80 码点 + `…`（技能命令取 `raw_input`，`run` / 子会话取 `session/start.prompt`），兜底 `session_id 前 8 位`；DSH 的先例是「自动标题 + 手动改名 pin 住自动生成」，改名增强仍见 OQ2。
- 新建会话（v0.11 立、v0.12 改名为分组、v0.13 定名工作区，详见 §4.7）：**默认零表单**——顶部「新会话」落到最后一次选中的工作区（从未选中或没有自建工作区时落「未分组」组，请求体不传 `workspace`；选中态跨刷新保留），字段全部来自工作区 `defaults` 覆盖全局默认后的解析结果，只问一句任务；面板降级为「自定义…」（原字段一个不少，收进「高级」，预填工作区默认值，手改不写回工作区）。没有工作区时先建工作区（路径可从已知工作区下拉选）。
  - 任务输入（即 composer 首条消息，可空 = 只开会话）；
  - **模型组合**：预设下拉（openai / deepseek / openrouter / mock）+ `model` + `base_url` + `api_key_env` + `proxy`（对应 `POST /sessions` 请求体字段）；
  - **工作区**：默认（`$MINIHNS_HOME/workspaces/<id>/`）或指定绝对路径；
  - **权限预设（v0.8 修 D1）**：围栏是两条独立轴——`sandbox ∈ read-only / workspace-write / danger-full-access` 与 `approval ∈ ask / auto`，`POST /sessions` 收两个独立字段。面板给**具名预设**映射双字段：「标准」= workspace-write + ask（默认）、「只读」= read-only + ask、「完全访问」= danger-full-access + auto（= WorkBuddy「允许完全访问」toggle 的严肃版：red button + 二次确认；⟪DSH⟫ 确认弹窗须**勾选知情项才启用确认键**，cancel/Escape/遮罩点击都不提交；服务端 `allow_*` 开关未开时请求被拒，UI 报错呈现）；「高级」展开可单独改两轴（⟪DSH⟫ 权限预设目录经 `session.permissions` / `session.setPermission` RPC 投影 `PermissionOption`，boot 默认 workspace-write + ask；一手：repo `da0d9842537f` archived feature note 2026-07-23 + `packages/client/ui-permission-presets`；初稿误锚 `dsh-agent-preset` standard.patch.yml 已纠，见复核 M1）。预设合法性以 `/health` capabilities 事前预判（OQ16），不靠 400 事后才知道；
  - 高级：`max_steps` / `window` / `reserve` / `append_system_prompt` / `fixture`。
- 删除：`DELETE` 前二次确认（会话日志仍留在磁盘，删除只是关句柄——文案如实写「关闭会话」）。
- 历史打开（v0.8 修 D2；v0.17 去掉只读回放态）：打开 `status=ended` 且 `depth=0` 的顶层会话 SHALL 自动 `POST /resume`（同进程句柄与跨重启索引重装配同一路径，打开即续聊，不出现「只读回放」徽标、只读条或「继续此会话」按钮）；恢复失败显示按 `code` 分类的 `resume-error` 与「重试」，并回退 `/history/events?from=0` 展示历史（不显示「回放完成」终态）；`depth > 0` 的子代理子会话只读查看，只走 `/history/events?from=0`、不自动 resume。只读历史走 F13。
- 判据：429 `TOO_MANY_SESSIONS`、404、409 `SESSION_BUSY`、INVALID_ARGUMENT（未知字段/类型错）均有明确文案。

### F3 对话画布：基线、投影与分页（P0）

- 依赖：`GET /sessions/{id}/events?snapshot=1&from=N`、28 种 durable 事件、`session/projection` 帧（todos）。
- **首屏两段式**（roadmap 已定「首屏全量 replay + snapshot 快速基线」）：
  1. `snapshot=1` 拿折叠消息基线（模型上下文口径），先画出历史消息骨架；
  2. 第二连接**不带游标**（`/events` 无 `from` / `Last-Event-ID`）做全量 durable 事件回放，经客户端 reducer 重建完整 UI（工具卡、审批、目标等），按 seq 去重（`Last-Event-ID` 半开区间语义）。**v0.10 纠正**：宿主 `/events` 的 `?from=N` 是排他的（只发 `seq > N`），`from=0` 会丢 `seq=0` 的 `session/start`；只有无游标才从第一条开始，`from=0` 只用于 `/history/events`（含 0）。
- 事件量 > 阈值（暂定 2000 条）时降级：无游标全量回放时只保留最近 N 轮（**Turn 对齐分页**：从 `turn/start` 边界截断），更早的折叠为「历史 N 轮」摘要行。
- **投影纪律（对应不变量 A）**：UI 组件 = 纯函数 `reduce(event, prevState)` 的输出；禁止组件私下 fetch 补状态。服务端只信 `todos` 投影帧，其余全部客户端投影（ADR-0002：allowlist / 服务端投影暂缓）。
- ⟪DSH⟫ **非用户消息的折叠披露行**：`memory/loaded`、`context/assembled` 这类「不是用户说的上下文」渲染为默认折叠行——头行 = **角色名（记忆注入 / 装配摘要）+ 生产者名**，不展开也能分辨「注入了什么、来自谁」；展开体按内容形式渲染（topic 清单列条目名 = catalog 形式，其余按原文），141px 滚动上限。
- 判据：任一界面元素可在事件抽屉（F13）里指认来源 seq；刷新后画面与刷新前一致（幂等重放）。

### F4 流式渲染（P0）

- 依赖：ephemeral `model/delta` / `reasoning/delta`（不带 id、不落日志）、`model/response`（blocks 保序）、`model/attempt`、`model/retry`。
- 目标依赖（壳前 P2/P3）：统一 chunk 流——`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`；P2 为 ephemeral `model/chunk`，P3 为 durable `assistant/chunk`（`features` 含 `chunks`，可按 `seq` 回放）。**同一条流也供 chat/run/serve 消费**，壳与调试入口的语义必须一致；`run --events jsonl` 对齐 durable 帧，`serve --stream` 对齐完整帧序列。有 chunk 时「规划」相位可在 `model/response` 落盘前进入，重连可补过程；没有时用 `model/response.blocks` 判定，二者都不改变「`tool/call` 才是执行开始」的真相口径。
- 正文与思考分别流入对应容器。⟪DSH⟫ **思考行三段式**：默认折叠、摘要显示定稿首行；流式期间摘要切换为「最新非空行」且一行滚动窗跟随增量到行尾；**展开后移除跟随摘要**（阅读不与内滚打架）；`model/response` 定稿后恢复稳定首行摘要并替换流式文本（日志口径为准）。
- ⟪DSH⟫ **思考行的文字、图标与动效规格**（一手依据：`ui-chat` 包「Process rows share one text and icon color…tertiary at rest and secondary on hover」「timed running label ends with a space and '···'」「completion shows 'Completed in'」；产品页折叠文案 `Thought for a while`）：

  | 项 | 规格 |
  |---|---|
  | 结构 | 整行是一个 disclosure：`[点阵图标 16px] 状态文字  [chevron ▸]`，行高与普通正文一致 |
  | 运行中文案 | 按**相位**切换、统一 `正在X` 句式（相位表见下条）；带时长 `正在思考 · 12s`，按 DSH 规则以 `···` 收尾；时长锚定该相位起始事件的客户端接收时间、无前导零 |
  | 完成中文案 | 思考行 `已深度思考（用时 12 秒）`；轮级摘要 `已完成 · 用时 8s · 3 步 · 5 次工具调用` |
  | 图标 | **点阵木棉（原图像素轮廓）**：使用从用户上传徽标红色通道提取的 6 段独立 SVG 轮廓（中央蕊、左右内瓣、左右外卷瓣、底部花托），不再用椭圆或逗号路径近似；所有尺寸共用同一轮廓，只调整点距/点半径，不删花蕊；颜色随状态文字；chevron 随字号缩放 |
  | 颜色 | **对齐 Trae：整行只用中性灰，不用品牌色、不做彩色渐变**。浅色主题文字 `#8A8A8A`、次行 `#A8A8A8`；深色主题 `#9A9A9A` / `#6E6E6E`；hover 升 `#5F5F5F`。错误红、审批琥珀是仅有的语义色例外 |
  | 流光 | 低对比**灰→深灰→灰**扫光（不改色相），周期 ~1.6s 线性；**同一道扫光同时掠过点阵木棉**，点的不透明度从 35% 抬到 85%，形成「花开」错觉；`正在思考` 与 TTFT/重试状态行共用；同屏最多一条；正文思考不做特效 |
  | 降级动效 | `prefers-reduced-motion`：全部静止，保留静态「···」；不做无限循环的透明度呼吸 |
  | 交互 | 点击整行或 Enter/Space 展开/收起；展开后停止跟随、正文进普通流（141px 滚动上限），收起恢复首行摘要；`aria-expanded`/`aria-controls` 齐全，`aria-live="polite"` 只挂在状态文字上（不随每个 delta 播报），时长每秒更新不触发读屏 |
  | 模式 | DSH 的 Work details 四档（Compact/Standard/Detailed/Verbose，Compact 隐藏思考预览、Standard 起显示首行）**不抄**——v1 只有「折叠行 + 展开」；分档是 P2，先看真实使用再定 |
- **相位状态表（`正在X`，由事件推导，不借品牌词）**：

  | 相位 | 判定（事件） | 文案 | 次行（可选，更淡） |
  |---|---|---|---|
  | 等首 token | 见 `model/request`、零 delta | `正在等待模型响应` | 端点名 |
  | 思考 | `reasoning/delta` 流中 | `正在思考` | 最新思考行（单行跟随视窗） |
  | 规划 | `model/response.blocks` 已含 tool-call 且 `tool/call` 未到；或 chunk 的 `tool-call-delta` 流中 | `正在规划下一步` | — |
  | 搜索 | memory search / grep / glob 执行中 | `正在搜索` | 关键词或路径 |
  | 读取 | read 执行中 | `正在读取文件` | 路径 |
  | 写入 | write / edit 执行中 | `正在写入文件` | 路径 + `+n −n` |
  | 命令 | bash 执行中 | `正在运行命令` | 命令首行（截断） |
  | 生成 | `model/delta` 流中且无工具调用 | `正在生成回答` | — |
  | 重试 | `model/retry` | `正在重试（第 n 次）` | 倒计时 |
  | 审批 | `approval/request` 待决 | `等待你的审批` | 工具名 |
  | 问答 | `question/asked` 待决 | `等待你的回答` | 问题首行 |
  | 委派 | subagent 工具执行中 | `子代理执行中` | 目标摘要 |

  相位取**当前最新未完成事件**，事件推进即换词；同一相位持续时只走时长。审批/问答/错误三态压过其他相位（与侧栏状态点优先级一致）。
- **扫光实现（打在状态文字上，不改色相）**：`linear-gradient(100deg, var(--status-fg) 0 40%, var(--status-hi) 50%, var(--status-fg) 60% 100%)` + `background-size: 220% 100%` + `background-clip: text; color: transparent`，`background-position` `120% 0` → `-20% 0`，1.6s 线性无限循环；`--status-hi` 只是 `--status-fg` 深/浅一档（浅色主题 `#8A8A8A`→`#5F5F5F`，深色 `#9A9A9A`→`#CFCFCF`），**不引入蓝紫渐变**；相位切换或轮结束即停并切定稿文案。文案走 locale 常量。
  - 性能与可访问性：只动 paint、不逐字拆 DOM（逐字点亮需 4 span + 60ms 级联，v1 不做）；扫光文字就是真实状态文本，不重复朗读，`aria-live="polite"` 挂容器；`prefers-reduced-motion` 静态无渐变；`document.visibilityState !== 'visible'` 时暂停计时器。
  - 边界：状态行只出现在「过程区」，不侵入回答正文；不做全局文字特效、不用于按钮与标题。
- **点阵木棉实现**：内联 SVG，`viewBox="0 0 106 102"`，`<pattern>` 生成点网格，用**从原图红色像素提取并二次曲线平滑后的 6 段轮廓**作 `clipPath` 裁切；基准矢量存 [kapok-dot-icon.svg](kapok-dot-icon.svg)，前端直接复用同一份路径，禁止再手画近似。两层叠加：底点 35% 不透明度，亮点 85% 由同一条移动渐变带裁切（与文字扫光同拍 1.6s）。标准尺寸 16px；更小尺寸只调点阵参数，不删除任何轮廓，若 12px 实测不可辨则最小尺寸锁 16px。完成态停扫、保持静态 35%，与「已深度思考」文案同色。`prefers-reduced-motion` 只渲染静态层。
  - 与 Trae 的差别：Trae 是不可辨的点阵方块（纯质感），木棉是**可辨的图形**（品牌符号）——S0 视觉验收须将 16px 图标与原图轮廓叠图比对，六段相对位置、底部花托宽度与左右外卷瓣均不得变形。
  - 来源与合规：轮廓直接提取自用户提供的木棉徽标（构图近似广州城市徽标）；**内部界面自用无碍，对外作为产品标识使用前须确认许可**。
- ⟪DSH⟫ **轮完成折叠**：`turn/end` 到达后，该轮**过程区**（思考行、工具卡、上下文披露行、TTFT/重试行）折叠为一行摘要，**回答正文不折叠**（DSH：completed Turns fold while every Assistant reply stays visible）。摘要行：`已完成 · 用时 8s · 3 步 · 5 次工具调用`——时长取 `turn/start`→`turn/end` 之差、等宽 tabular 数字、无前导零；同一位置在运行中显示 `进行中 · 8s···`；hover 升色、点击展开过程（展开态按轮记忆，纯客户端，不写日志）；运行中的轮不出现摘要行。自动折叠可由 F16「对话流节点自动折叠」关闭，交互与 TRAE 已完成节点折叠一致。
  - **WorkBuddy 式过程统计**：折叠头右侧（窄屏换第二行）按事件聚合为 `已编辑 7 个文件 · 读取 3 个文件 · 执行 4 条命令`，零项省略；编辑文件数按路径去重，读取数按 read 调用计数，命令数按 bash 调用计数；它与轮/步计数来自同一 reducer，不另造统计状态。
- **滚动跟随与回到底部**：用户位于画布底部时，delta/工具行到达自动跟随；用户向上滚动即暂停跟随，不抢滚动条。暂停期间右下显示浮动 `↓ 回到最新`，有新增内容时附未读计数；点击平滑回底并恢复跟随。按钮只在「暂停跟随且有屏外新内容」时出现，流式结束不强制拉回。
- **历史索引轨（P1，画布左缘）**：位于滚动区左缘 16px 留白内的 8px 宽竖直轨，与消息流同高，**不占正文宽度**，滚动条出现也不位移。刻度由 reducer 投影生成：用户消息 = 4px 圆点、轮边界 = 2px 细横线、错误 = 4px 红点、当前视口 = 半透明竖条。仅在「内容溢出且 ≥3 条用户消息」时出现，进出时 120ms 淡入淡出；空会话不显示。
  - **静态（对齐 DSH 的静置纪律）**：静置只给形状不给文字——对照 DSH 完成检查点「静置只留图标，hover 或键盘聚焦才展开 disclosure」、侧栏行「静置只有状态槽，hover 卡才给全文」。刻度统一中性色（`--text-muted` 35% 不透明度），当前视口用 4% 中性底而非品牌色；刻度按**时间线性分布**，不按消息数均分；除错误外不使用任何语义色。
  - **hover**：指针停留刻度 120ms（与 DSH hover 延迟同量级）后，刻度加宽至 6px、不透明度升至 90%，并在轨右侧弹出只读 hover card——无箭头、8px 圆角、`--surface` 底 + 1px 边框、轻阴影；卡内两行：首行角色（你 / 轮 3/8 / 错误码），次行摘要（用户消息前 40 字或轮耗时），右下 12px 时间。卡片垂直居中于刻度，近画布上下缘时向内翻转，不遮挡正文；移出或按 Esc 即消失。
  - **点击与跳转**：点击刻度或卡片 = 平滑滚动，目标行顶部落在视口 1/3 处并高亮 600ms；视口竖条同步移动。hover card 内不放任何按钮。
  - **键盘**：整条轨一个 tab stop；聚焦后 ↑/↓ 在刻度间移动，Enter 跳转，Esc 退出回画布；焦点刻度的卡片与 hover 一致（`aria-label` 含时间、角色、摘要）。
  - **流式与回放**：新消息落流尾即追加刻度，无插入动画；无游标全量回放一次性生成；折叠/展开不改刻度位置（锚点绑消息与 seq，不绑像素）。>200 条时刻度按轮聚合，避免糊成一条。
  - **触屏**：轨隐藏，由「回到最新」与滚动承担；不提供拖拽（P2）。
  - **出处与偏离**：DSH 未发布左侧索引轨组件；本设计取其三条通用交互纪律——静置只给形状、hover/聚焦才披露标签与卡片、卡片只读且无箭头（`ui-chat` 完成检查点、`ui-workspace` 行 hover card、`ui-chat` 文件链接 hover 下划线）。

- ⟪DSH⟫ **重试状态行**：`model/retry` 连续节点投影成**一条**静默状态行——倒计时锚定客户端收到时间（避免时钟偏差）、向上取整到秒、1 秒下限、shimmer 动画、有限上限显示次数 / 无限显示 `∞`；点开才显示精确延迟与失败详情；**错误文案永不回显凭据片段**。失败步的流式尾部在下一尝试节点到达前移除；更晚的尝试成功后状态行保留为静态「已重试」。
- ⟪DSH⟫ **等首 token 空窗（TTFT）——不用灰色呼吸骨架条**：判定条件 = 该步已见 `model/request`（或 `step/start`），而尚无任何 `reasoning/delta` / `model/delta` / `tool/call` 落地。此期间画布尾部显示**一行静默状态行**（muted 文本 + 左到右 text shimmer，与重试行同一视觉族），文案按相位切换：思考开启 →「正在思考…」，否则 →「正在生成…」；**首个 delta 到达即移除状态行**，由思考行/正文接管，两者不共存。>10s 追加「仍在等待模型响应…」，>30s 提示可检查端点与连接。`prefers-reduced-motion` 下退化为静态文案、无动画。**禁止在正文区放行状骨架占位**：骨架条合成的是未经日志证实的内容形状（行数、段落都未知），违反不变量 A「每个可见元素可追溯到事件」；DSH 同样不用骨架条，只用真实信号——思考行跟随真实 reasoning 增量、重试行做文本 shimmer。
- 可选 P1：正文尾部 1 字符宽流式光标（闪烁块），仅装饰、复制时剔除。
- **interrupted 语义**：`model/attempt`（先吐部分再失败）→ 已流出内容保留并标记「被打断」，不是丢弃（判据用既有 attempt fixture）。
- 步容器：`step/start` → `step/end` 之间所有内容缩进为一个步块，步号可折叠。
- 判据：`--no-stream` 会话（无 delta）与流式会话最终画面一致；取消（F14）后正文渲染 interrupted message；TTFT 空窗（`model/request` 已到、零 delta）显示状态行且首 delta 到达后消失；`prefers-reduced-motion` 下无 shimmer。

### F5 Composer（P0 输入与发送；P1 `/` 与 `@`）

- 多行输入。Enter 发送、Shift+Enter 换行；Cmd/Ctrl+Enter 预留为第二手势（v1 与 Enter 等价；Steer 语义见 OQ9）。
- ⟪DSH⟫ **草稿跨会话保留**：composer 状态机独立于会话（InputHub 模式），切换会话不清空草稿，镜像进前端 store。
- 发送 = `POST /messages` → 202（`turn_id`）→ 本地立即渲染 user 气泡（durable `user/message` 到达后以日志为准去重）。
- **焦点纪律（P0）**：发送成功后焦点留在 composer（清空但不 blur）；流式增量、工具卡插入、轮完成自动折叠都不得移动焦点；切会话沿用 resident shell，焦点与该会话草稿光标位置一并保留；审批/问答接管时焦点进接管条，durable 应答到达恢复 composer 并回到原光标；页面首次进入且最近会话存在时自动聚焦，IME 组合中不抢焦点。
- **滚动不抢焦点**：发送后自动回到底部、`↓ 回到最新` 点击后，焦点仍在 composer，不跳到画布。
- **排队与 429**：`SESSION_BUSY`（队列满）→ 输入框抖动 + 「上一条还在跑」提示，**不丢草稿**；显示当前会话 status。
- ⟪DSH⟫ **QueueDock（v0.8 修 D4：mini 队列深度 = 1）**：运行中至多 1 条排队消息在输入坞展示（`queued: true`）；第二条提交即 429 `SESSION_BUSY`（输入框抖动 + 「上一条还在跑」，不丢草稿）；「≥2 条折叠为 n 条排队消息」分支**不存在，不写死代码**。v1 **只读**（mini 无队列编辑/删除/转向 API，操作缺口记 OQ11）。消息被 claim 后从 durable `user/message` 无缝交接——不重复、不闪烁（seq 去重）。
- ⟪DSH⟫ **block 契约**：不可发送的状态不用弹窗报错——输入区禁用、原因写进 placeholder（无会话时：「先新建或选择一个会话」）；审批/问答接管期间复用同一禁用姿态（F7）。
- **取消**：composer 右侧停止按钮 = `POST /cancel`；已流出的部分内容按 interrupted 呈现。
- `/` 唤起命令面板（P1）：`GET /commands`（含技能，渐进披露——先列名称与描述，选中后 `POST /commands` 展开为完整提示词，202 返回 `queued`）。句中 `/技能名` inline mention 已在 roadmap 排期（`skill-inline-mention`），壳的 composer 就绪即提前——本 PRD 把它的 UI 位形预留出来。
- `@`（P1）：输入 `@` 弹出说明「输入工作区内相对路径，模型会用 read 读取」；纯提示 + 高亮，不做文件浏览（OQ5）。
- 输入卡与底行：`composer-card` 为 `rounded-lg`（8px 圆角）、1px `--line` 边框、`--surface` 底色、上内距 8px、纵向行间距 12px、无 `overflow: hidden`；上层是无独立描边的多行输入（最小高 36px、14px 字号、24px 行高、内距 4px 8px 0 14px）；底行 `.composer-tools` 左侧权限模式 chip、右侧模型 chip 与发送 / 停止圆钮（32×32、`rounded-full`；chip 同形 28px、无边框、16px 图标，容器 ≤460px 只留图标）；卡下为 token 统计行（F12）。
- **不放置无协议支撑的能力入口**：`+` 附件、麦克风、语音波形按钮 v1 均不显示——宿主没有附件上传或音频输入协议，不做「点了再报不支持」的假按钮；`@` 只承担工作区路径引用，`/` 承担命令与技能。
- 判据：空白消息不发（与 CLI `blank-input-no-reprompt` 同语义）；命令面板只列 `user-invocable` 技能。

### F6 工具卡片（P0）

- 依赖：`tool/call`、`tool/result`、`tool/cancelled`。
- 可选增强（壳前 P2/P3）：统一 chunk 里的 `tool-call-delta` 按 `(step_id,index)` 建 provisional 工具行，`call_id` 到了用它做键；`tool/call` durable 到达时按 `tool_call_id` 提升，并以完整 `arguments` 覆盖预览。P3 durable chunk 可按 `seq` 回放，重连能补过程；P2 ephemeral 只在在线时可见。流结束仍无 `tool/call` 的 provisional 一律丢弃；没有 chunk 时工具卡仍从 `tool/call` 创建，**参数从不缺失**（`model/response.blocks` 已带完整参数）。
- 统一形状：图标 + 工具名 + 参数摘要行（bash 给命令、write/edit 给路径与字节数、memory 给 topic 与动作、goal 给动作）；默认折叠为单行，点击展开参数全文与结果全文。
- **人话行动词**（对齐 WorkBuddy 圈选样式）：成功后 bash = `命令已执行 {命令摘要}`、read = `已读取 {路径}`、write/edit = `已编辑 1 个文件`，卡内第二行给文件名与 `+n −n`；失败 = `命令执行失败` / `编辑失败 1 个文件`，失败行与成功行同高同密度。工具名仍保留在详情与事件来源中，摘要不抹掉可观测性。
- ⟪DSH⟫ **行内卡与详情共享同一纯卡片模型**：画布行只给摘要；右侧「详情」按钮打开右栏**工具详情**，五 tab——**Summary（人话摘要）/ Payload（`tool/call` 参数）/ Result（`tool/result`）/ Schema（工具体描述）/ Timing（`step/start`→`step/end` 时长）**，全部从既有 durable 事件投影，零协议改动。行 DOM 带锚点（`call:<tool_call_id>`）供轮分页与跳转。**点击摘要/chevron 只做行内展开，打开右栏只由独立按钮触发**（§4.5）。
- ⟪DSH⟫ **渲染意图分类**：按工具名归入 terminal（bash）/ read / diff（write/edit）/ search（memory·search）/ generic；未注册的工具名落通用卡、结果文本兜底——新增工具不崩版。生命周期四态（运行中/成功/失败/中断）只来自冻结的 `tool/call`+`tool/result` 事件切片。
- 结果态：成功（退出码 0）/ 失败（非零退出码或错误码，红色但**同等可见**）/ 取消；截断徽标（`bash` 输出超限时与 CLI 同口径提示）。
- 特殊卡：`memory` 工具卡显示 topic 与 8 KiB/4096 B 预算压力徽标；`subagent` 委派卡见下条。
- ⟪DSH⟫ **子代理呈现位形——对齐 DSH 固定栏目式，不学 Trae 内嵌流**：① 画布内 `subagent` 工具卡折叠行显示目标摘要 + 耗时 + 子会话 id，展开显示**子会话最终文本**（`tool/result` 的 content 即子会话的 `_final_text`，天然可显示）；② 会话头有**子代理目录**（该父会话的子会话清单，带 status），点击跳只读查看（不自动 resume）；③ 侧栏不重复列子会话（§4.2）。**不进 v1**：Trae 式父画布内嵌子会话实时流——子会话是独立日志，`/events` 只对活句柄开，看子会话要 resume（会动日志），须先立只读 events 访问（OQ13）。
- 判据：每一种已注册工具至少有一种渲染样例（fixture 驱动）；失败卡不比成功卡矮。

### F7 审批卡与问答卡（P0）

- 依赖：`approval/request` / `approval/response`、`POST /approvals/{tool_call_id}`、`question/asked` / `question/answered`、`POST /questions/{question_id}`。
- ⟪DSH⟫ **原位接管 composer，而非画布占位卡**：`approval/request` 到达时，composer 输入区原位替换为审批条（琥珀色、理由标题、被审工具的命令/参数一行、一次性 [批准] [拒绝]）；durable `approval/response` 到达即恢复 composer 与草稿。画布内只在对应工具卡上盖状态戳。审批期间用户不能发消息（mini 本就排队，UI 如实呈现队列态）。
- 审批条详情：bash 显示完整命令；write/edit 显示 diff 预览（F9）；拒绝 → 工具卡标记被拒、会话继续（B：失败也是结果）。
- 问答卡（`ask_user`）同款接管：输入框原位变答案框 + 提交；提交后答案定稿为人类轮气泡（durable `question/answered` 为准）。问不到人（会话 `awaiting_input`）时左栏状态点变色 + 卡片呼吸提示。
- ⟪DSH⟫ **权限芯片**：composer 底行常驻权限预设徽标（双轴映射，同新建面板），点击弹出预设菜单；「完全访问」项**先开页内确认弹窗 + 勾选知情项**（cancel/Escape/遮罩点击都不提交）。v0.16 起**会话内可切换**：提交 `POST /sessions/{id}/permission`（两条轴显式），在新 `turn/start` 落地前显示「待生效」；宿主未开对应启动开关时该项禁用并给原因。当前模式由最后一条带 `approval` 的 `turn/start` 派生（ADR-0067）。
- **审批超时呈现（v0.8 修 D5；2026-12-09 OQ18 裁为可配置）**：host 审批门缺省 300s 超时塌 `UNAVAILABLE`（默认拒绝），`--approval-timeout 0` 时为无限等待。接管条显示剩余倒计时；`0` 时改为**正计时 + 「无限等待」标记 + 取消入口**（无限等待必须有退出通道）。超时后原位留「审批已超时，工具被拒」状态戳与「重新发起」引导，**不静默消失**；左栏状态点同步回落。**语义钉死**：超时是 fail-closed 的工具失败结果（代码注释「不默认批准」），**不是自动批准**；过期的是进程内审批 future，**SSE 连接与 host 进程不受影响**，轮按 B 继续（失败也是结果）。`0` 时轮被占用：队列深度 1 → 第二条消息 429，UI 必须说明「等待审批中」。详见 OQ18。
- **多设备竞态（v0.8 修 D6）**：同一待决被其它客户端先解决时，后提交收 404 → 接管条**优雅退场**并显示已落定的结果（以 durable `approval/response` / `question/answered` 为准），不弹错误横幅。
- **待决串行**：审批/问答的接管条一次只显示一个待决（按 seq 顺序依次接管）；不做批量审批队列——与 DSH 的单 `PendingWait` 同构，保持精简。
- 判据：审批/问答提交后 UI 乐观更新与 durable 事件到达后不闪烁（以 seq 去重收口）；两客户端同时审批同一 `tool_call_id`，后提交者接管条优雅退场不弹错；超时审批留状态戳与重新发起引导。

### F8 目标与 Todo 面板（P0）

- 依赖：`goal/updated`、`todo/updated`、`session/projection`（todos）、`turn/start`（`[轮] n/cap` 口径：`rounds_started` / `max_rounds`）、`plan/mode`。
- ⟪DSH⟫ **Todo 进输入坞**：todo 清单以「计划条」常驻 composer 上方（读 `todos` 投影帧，SSE 主、REST 兜底）；**空表自隐藏**；默认折叠为标题行 + 按状态计数（`1 完成 · 2 进行中 · 1 待办`，零段省略）。`todo/updated` 与投影帧同源，不二次拉取。
- **单项状态图标**（对齐 TRAE 清单行的可读性）：`pending` 空心圆环；`in_progress` 旋转指示器 + 该项文字加一档字重；`completed` 实心勾形图标，文字降至 muted 并保持正常字重（**不做删除线**，勾选已足够表达）。颜色遵守 §3.4 中性灰纪律——**不用 TRAE 的绿色勾**，完成状态靠图标形状与降淡表达；只有错误态才允许语义色。零项省略规则同上，计数为 0 的状态段不渲染。
- **清单位置与 goal 的分工**：todo 是「本次任务的步骤清单」，goal 是「跨轮持续的目标」——两者可同时存在，todo 计划条在输入坞，goal 相位在右栏目标区，互不替代。若有 `plan/mode`，计划横幅只出现在轮首，不重复展开 todo 全文。
- 右栏**目标区**：目标正文 + 相位/武装位徽标（active / armed / paused / stalled / complete）+ 轮次进度条 `n/cap`。
- 画布内联：轮分隔线 `[轮 2/8]`；终态横幅三类——`已用尽`、`目标已暂停`、`停滞（连续 2 轮零工具调用）`——文案与 CLI stderr 完全一致。
- 画布操作（P1）：`/goal` 六条命令映射为按钮组（`edit` 弹 textarea、`complete`、`resume` 等，走 `POST /commands`；带 flag 的编辑提示走 CLI——与「flag 属于 CLI」决策一致，按钮只发无 flag 形式）。
- 判据：七轮自动续跑的真实会话（如贪吃蛇场次）回放时，轮分隔与进度条逐轮递增无跳变。

### F9 文件与 Diff 视图（P1）

- 依赖：`tool/call`/`tool/result`（read/write/edit）、围栏错误（`error/fence`）。
- write/edit 的工具卡行内展开显示该文件的摘要 Diff；右侧「查看变更」按钮打开右栏**代码变更页**（§4.4）：先显示本轮/本任务全部变更文件与增删行统计，再按文件查看完整行级 Diff。CAS（写前必读）的 UI 化为 before（上次 read 到的内容）→ after（本次写入），不引入「接受/拒绝」假操作。
- **OQ6**：diff 需要 before/after 文本。若 `tool/result` 回执不含旧文，两个选项（人裁）：① 壳 reducer 缓存同一路径最近的 read 结果拼 diff（纯客户端，零协议改动）；② 工具回执补差量（协议/工具面小改）。默认按 ① 写。
- **盲区声明（v0.8 修 D7）**：diff 与变更统计只覆盖 read/write/edit 事件；**bash 写入不产生 diff 事件**，代码变更页顶部常驻提示「bash 修改不计入变更统计」，围栏教学卡同提示。工作区级变更真相（git status/diff 或快照摘要端点）记 B 账触发式候选，不在 v1 造假全量。
- `error/fence` 渲染为围栏卡：说明哪条轴（工作区边界 / 写前必读）、涉及的路径、复述规矩（如「先 read 再 write」）。这是**教学元素**，让用户看懂为什么被拒。
- 判据：围栏错误样例（路径越界、未读直写）各有渲染 fixture；diff 视图不显示工作区外绝对路径的完整内容（只有路径本身）。

### F10 工件面板（P1）

- 依赖：`present/artifact`（`present_path` 工作区相对路径 + `present_title`）。
- 画布内联工件卡（标题 + 路径），点击右栏打开：v1 支持 Markdown / 纯文本 / 图片（png/jpg/webp/gif）；未知类型显示「在终端打开」指引。数据来自 `GET|HEAD /sessions/{id}/artifacts/{path}`（OQ4，**已落地 2026-12-08，`host-artifact-read`**）：html / svg 以源码（`text/plain`）呈现，未知扩展名 415。⟪DSH⟫ Preview 区多格式 tab 化；diff 类工件在工具行内联统计（`+n −n`），点击进右栏行级 diff。
- ⟪DSH⟫ **右栏文件浏览窗（与 OQ4 端点同源）**：read / write / edit / `present` 的卡片都带「打开文件」动作，共用同一个只读文件端点在右栏「文件」页浏览**当前内容**（行级 Diff 是「代码变更」页/F9 的另一视图）——点开任一被编辑/创建的文件 = 右栏展开该文件内容窗，不离开对话、不暂停流式。OQ4 端点不落地则整体降级为「diff-only + 终端打开指引」。
- **正文内链（P1）**：assistant Markdown 中指向工作区相对路径的链接（`docs/a.md`、`src/x.py#L10`）点击时拦截——打开右栏文件页并滚动到行；目标不存在时右栏显示「文件不存在」与路径，不弹全局错误。外部 `http(s)` 链接新标签打开（`noopener noreferrer`）；`file://`、`javascript:` 不渲染为链接。只识别显式 Markdown 链接与工具卡/工件卡，**不把裸路径文本自动变链接**。
- **OQ4**：宿主 API 没有「读工作区文件」端点。选项（人裁）：① `GET /sessions/{id}/artifacts/{path}` 只读端点，路径必须在会话工作区内（围栏轴同款校验），MIME 白名单；② `present` 事件直接内嵌内容（大内容会撑爆日志，不推荐）。默认按 ① 写，是本 PRD 唯一**必须的协议新增**。
- **预览升级路径（v0.8 记 D8）**：HTML/SVG 交互预览须**独立 origin 的 sandboxed iframe + CSP**（不是同域 innerHTML），记 P2 触发式；v1 维持 `text/plain` 源码降级。与「不做浏览器面板」决策不冲突——预览对象是工作区产物，不是任意 URL。
- 判据：`present` 产出的工件（UAT 判据既有「可打开的产物」）在壳内可读；工作区外路径 400。

### F11 记忆面板（P2）

- 依赖：`memory/loaded`（每轮注入）、memory 工具卡（已在 F6）。
- v1 只做**读呈现**：会话头徽标「本轮注入 N 个 topic」，展开列 topic 名清单；memory 工具卡自带读写可见性。
- 记忆管理（lint / split / 汶览 topic 全文）v1 不进壳，仍走 CLI——没有 host API；是否加端点记入 OQ7。
- 判据：注入徽标的 topic 数与 `memory/loaded` 事件逐轮一致。

### F12 计量与预算（P0 计量条；P2 汇总视图）

- 依赖：事件流累计（`model/response` 的 usage、`turn/end` 的 tool_calls）、`compaction/summary`。
- composer 卡下常驻统计行（`usage-bar`）：一行 12px 文本，按序显示 `{轮} 轮 {步} 步`、`TPOT <N> tok/s · TTFT <值>`（有则）、`{四桶合计} tok`、`缓存 {命中率}%`、`◷{占用}%`（>80% 琥珀、>95% 红色并附「超窗风险」）；点击统计行打开 `UsageBillPanel`，四桶分项（输入 / 缓存读 / 缓存写 / 输出 / reasoning）与窗口占用条（含 reserve 刻线、`title` 三值）在账单内展示；无 usage 时只显示 `—` 与仍在跑的 `TPOT … · TTFT …`。
- **TTFT 与 TPOT（P0）**：统计行只显示两项时延事实，不再分列思考与正文速率。`TPOT` = 会话内**已定稿步**的 `output` 之和 ÷ 各步生成秒数之和（首个 chunk → 末个 chunk，无 chunk 时用请求 → 响应的 ts 差）；`TTFT` = **已完成步**「`model/request` → 该步首个 `assistant/chunk`」的算术平均，千位内 `N ms`、过千 `N.N s`。流式中两项显示 `…`，无可用样本时不渲染；取消、provider 失败、上下文溢出等无 usage 的步不进 TPOT 样本。轨迹页每步只显示该步总速率。两者都是观测值，**不参与预算判断**，精确账单仍以 `model/response.usage` 为准（ADR-0077）。
- **窗口占用条口径**（账单内）：分子 = 最近一次带 usage 的 `model/response` 的四桶合计（`input_uncached + cache_read + cache_write + output`），分母 = 最近带 `window` 的 `model/request` 的 `window`（无则回落 `session/start`），`reserve` 以竖线标在条上；>80% 转琥珀、>95% 转红并附超窗风险提示；`title` 显示 `已用 / window / reserve` 精确值。尚无 usage、缺 `window` 或 `window <= 0` 时不渲染占用条与占用百分比，不估算假数。
- ⟪DSH⟫ **压缩行而非横幅**：`compaction/summary` 渲染为**画布流里 checkpoint 位置的单条折叠行**——不替换上方 transcript；头行显示被压缩条目数与估算 token 数，点击展开摘要正文；对应的 `/compact` 命令行（如有）折叠进同一行。摘要事件在已加载窗口之外时，行**可见但不可展开**。
- `error/context`（`CONTEXT_WINDOW_EXCEEDED`）→ 红色横幅 + 解释文案（不变量 D 的 UI 化）。
- 汇总报表（按步/按轮账单、导出 CSV）P2；精确账单仍以 `minihns usage` 为准（离线口径），壳只做实时近似并标注。
- 判据：壳内累计数与 `minihns usage` 对同一日志的汇总误差为 0（同事件源计算）。

### F13 轨迹与事件视图（P0 时间线；P1 轨迹导航）

- 依赖：durable 事件全量（**无游标** `/events` 首连已取；`/history/events?from=0` 用于子代理子会话只读查看与自动恢复失败回退，宿主 `?from` 排他、`from=0` 不用于活流）；**只读历史访问依赖 `host-history-access`（A④/OQ15）**；顶层已结束会话默认自动 resume，不再单列「只读回放」态。
- P0「事件时间线」：会话体第二视图 tab（⟪DSH⟫ view ring 形态），按 seq 一条一行（seq / 类型 / 摘要），点击展开 JSON payload；类型筛选器。
- P1「轨迹导航」（⟪DSH⟫ developer tools 形态）：**Turn·Step 结构化导航**的事件树 + 顶部指标 chips（总时长 / 轮数 / 工具调用数）；工具行内联 `tool/call` 参数 JSON → `tool/result` 摘要，点行进 F6 工具详情。
- 这是**可观测性（不变量 F）的产品化**，也是壳的开发者视图与 UAT 证据工具；**仍不做**「复制全文」按钮。**v0.14 起允许原始事件日志下载**：账单面板提供「导出事件日志 JSONL」，由 `/history/events?from=0` 全量重建 durable 事件（非宿主文件拷贝、不打包附件）；逐条查看与批量导出并存。
- 回放模式（P1）：轨迹顶部「重放」按钮——按 seq 间隔动画重演画布（速度可调）；这是 `minihns replay` 的壳内版。
- 判据：28 种事件类型 + `error/*` 样例各有渲染；任一画布元素可从「来源」跳到对应 seq；轨迹的轮/步分组与 `replay` 的轮校验口径一致。

### F14 会话运维与重连（P0）

- 依赖：SSE 游标（`from` / `Last-Event-ID`）、`stream/end`、`POST /cancel` / `resume`、`DELETE`。
- **重连状态机**（roadmap 壳时既定）：SSE 断开 → 保留游标 → 指数退避重连（1s/2s/4s…上限 30s）→ `from=cursor` 续读；**收到 `stream/end`（reason: session_ended）不重连**，画布盖「会话已结束」终态章。
- gap 指示：重连期间画布顶部黄条「连接中断，正在恢复…」；`LOG_UNREADABLE` → 红条 + 「日志不可读」终态（既有契约）。
- 页面卸载不主动 DELETE（会话留着，回来继续）；显式关闭走左栏菜单。
- 判据：物理断线 wire 验证（拔网线/杀 host）后恢复，画面无重复无丢失（seq 去重）；`stream/end` 后 UI 不再发起重连。

### F16 设置与偏好（P1）

- 依赖：`POST /sessions` 请求体字段（客户端默认值层面）、`GET /health`、`GET /commands`。
- 左栏标题行「设置」图标（与新建会话 / 自定义新建 / 新建分组同排）打开**居中浮窗**：四层内容不变，浮窗不撑开侧栏高度与滚动。
  1. **模型组合档案**：预设（openai/deepseek/openrouter/mock）+ `model` + `base_url` + `api_key_env`（**变量名**）+ `proxy` 的具名组合（如「验证端点 qwen」），存客户端 localStorage；新建任务面板从此填充。
  2. **新建默认值**：审批模式、`max_steps` / `window` / `reserve`、工作区默认策略——同属客户端偏好。
  3. **对话显示**：「对话流节点自动折叠」开关（默认开，对齐 TRAE）、跟随系统/浅色/深色主题、流式回到底部偏好；均只影响本地投影与展开状态，不写会话日志。
  4. **宿主状态**：protocol / features / 会话上限余量 / allow 开关 / 队列深度 / 审批超时——以 `GET /health` capabilities 为准（A⑤/OQ16 落地后事前可知；落地前仅 protocol/features 与 429 推断）。
- **三条边界（写死）**：① **密钥值不进壳**——mini 密钥只走环境变量（既有决策），壳只管理变量名（`api_key_env`），不出现密钥值输入框；② **host 级 defaults 运行中不可变**（来自启动 flags），设置面板只管客户端默认值，改 host 默认须重启；③ **「最大输出长度」无对应参数**——输出预算由 `window`/`reserve` 承担（不变量 D），单独的 max output tokens 不存在（OQ14）。
- 性能与用量：F12 统计行常驻 composer 卡下；本面板另放「历史会话累计」只读视图（P2，数据源 `minihns usage` 离线口径）。
- 判据：设置面板无任何密钥值输入控件；新建面板默认值与设置档案一致。

---

## 6. 关键交互时序

### 6.1 新会话首条消息

```
用户点「新建任务」→ 填模型组合/工作区/审批模式 → POST /sessions (201)
→ 壳开 SSE（snapshot=1 + 无游标全量回放，空日志）→ composer 输入 → POST /messages (202)
→ SSE: user/message → turn/start [轮 1] → step/start → reasoning/delta… model/delta…
→ tool/call (bash) → approval/request → 审批卡弹出 → 用户批准
→ approval/response → tool/result → model/response 定稿 → step/end → turn/end
→ goal/updated (armed, 2/8) → 下一轮自动 turn/start …
```

### 6.2 审批打断

审批卡置顶期间：composer 仍可输入但发送会进队列（`queued: true`，202 返回值如实显示「已排队」）；拒绝审批 → 工具卡标记被拒 → 模型继续（B：失败也是结果，会话不因此终止）。

### 6.3 断线重连

见 F14；强调两条契约：snapshot 是**消息基线**（不是 UI 全量，UI 靠 `from=cursor` 的 durable 事件补齐）；`stream/end` 是业务终止（不重连），物理断线才重连。

### 6.4 目标自动续跑

人发起一句话任务（goal-ux-one-line 语义：按任务性质自动建目标）→ 壳不插入任何 UI 干预，只呈现 `[轮 n/cap]` 逐轮推进；`ask_user` 打断 → 问答卡；`stalled` / `paused` → 终态横幅 + resume 操作位。**壳不做「自动确认」类代理操作**——人不在场就是等（无人值守入口条件见 §2.3 与威胁模型，v1 不做无人值守）。

---

## 7. 非功能需求

- **性能**：SSE 端到端（模型 token → DOM）视觉延迟 < 200ms；首屏（snapshot 骨架）< 1s；无游标全量回放 5000 事件 < 2s（虚拟滚动）。**v0.8 修 D9：计数口径区分「durable 业务事件」与「含 `assistant/chunk` 的总帧数」**——分页阈值（F3 暂定 2000）按轮对齐的业务事件计，chunk 行纳入虚拟滚动但不计入阈值；5000 回放预算按总帧数标注重测（P3 后一次长回答可产数百 chunk 帧）。
- **安全**：token 只存 localStorage、只在 header；壳不渲染密钥与 Authorization；错误 detail 原样呈现（宿主已保证不含密钥）；**loopback 明文 / 远程 HTTPS + 受信反代（ADR-0057；v0.8 修 D3，删除旧「loopback only」文案）**；不做 XSS 放大——事件 payload 一律按文本渲染，Markdown 渲染禁原始 HTML。
- **可靠性**：壳崩溃/刷新不损会话（状态全在服务端日志）；重连幂等（seq 去重）。
- **可维护性**：见 §8。

---

## 8. 技术方案建议（初稿建议，不锁死）

### 8.1 栈

- **React 18 + Vite + TypeScript（strict）+ Tailwind + Zustand**（2026-12-10 人裁，ADR-0062）。核心投影、传输与连接状态放在框架无关的 `shell/src/core/` 与 `shell/src/runtime/`，**投影 reducer 必须是可单测的纯函数**；Zustand 只做订阅与适配，不承载投影逻辑。分层与硬规则见 `shell/ARCHITECTURE.md`，由 `scripts/shell-gates.sh` 扫描钉住——换 UI 栈只重写组件与适配层。
- 样式 Tailwind；不引重组件库；diff 视图自实现或用轻量库。
- SSE：`fetch` + ReadableStream 手写解析（H1 决策：EventSource 不能带 header；一次性 ticket 是备选，归壳阶段——若手写解析成本超预期再评估 ticket，默认不做）。

### 8.2 壳代码位置与测试策略

- **已裁（2026-12-10）：放本仓库 `shell/` 目录**（与 `src/` 平级），包管理器用 npm 并入库锁文件：fixture 与差分测试要复用 `tests/` 的既有 host fixture，跨仓库成本高。生产产物 `shell/dist/` 由 `minihns web --static-dir` 托管，开发期 Vite proxy 到控制面 `127.0.0.1:19420`。
- 壳的测试不进四道门禁（那四道管 `src` / `tests`），自成三层：
  1. **reducer 纯函数单测**（vitest）：28 种事件 → 快照断言；
  2. **HTTP 契约 fixture 差分**：同一 fixture 喂 `chat`（既有）与壳 reducer，断言消息投影一致（roadmap「host↔chat 同 fixture 差分」）；
  3. **E2E**：mock provider + 真实 `minihns host` 起进程跑浏览器脚本（Playwright），覆盖 §11 场景。
- 七缝纪律：壳是「第 ⑥ 缝（CLI 黑盒）」的姊妹形态——**HTTP 黑盒**。若后续把壳相关判据写进 pytest（如契约差分跑在 CI），坐 ⑥ 的 subprocess 模式；壳自身前端测试留在 `shell/` 自辖。

### 8.3 与宿主的关系

- 壳是**纯客户端**：不改轮循环、不改工具、不改日志写入路径。
- 允许的宿主小改（各立 change）：① 静态资源只读路由（OQ3，✅）；② 工件读取端点（OQ4，F10，✅）；③ 列表带标题/摘要（OQ2，✅）；④ 历史访问：只读 events 端点 + 跨重启 resume 重装配（OQ15，`host-history-access`，✅ 2026-12-09）；⑤ capabilities 暴露（OQ16，`host-capabilities`，✅ 2026-12-09）。全部走 propose 流程，不在壳 change 里顺手改协议。

---

## 9. 里程碑切分

每个 S 是 1–2 个 OpenSpec change 的体量；顺序执行，S0 未过真实端点验收不进 S1。

| 阶段 | 范围 | 完成判据（真实端点 + UAT） |
|---|---|---|
| **S0 骨架联通** | F1、F2、F3（首屏两段式 + seq 去重 + 轮对齐分页）、F14（重连状态机）、F13 事件抽屉最小版；**含已结束会话只读回放（`/history/events`，v0.10）** | mock provider 起会话/发消息/收流/断线重连全链路；`stream/end` 后不重连（wire 验证）；刷新幂等；ended 会话只读可回看不可续聊 |
| **S1 对话体验** | F4（delta 流式 + interrupted）、F5（发送/排队/取消 + `/` 面板）、F6 工具卡片、F7 审批/问答 | 真端点（openrouter/qwen）跑一轮含审批的会话；attempt fixture 差分；429 不丢草稿 |
| **S2 代理工作台** | F8 目标/Todo、F9 diff、F10 工件（含 OQ4 端点）、`@` 提示 | 真端点多轮目标自动续跑可视化（对齐贪吃蛇类场次）；present 工件壳内可读；围栏错误卡 |
| **S3 收尾** | F11 记忆徽标、F12 计量、F13 轨迹导航 + 回放模式、F16 设置面板、R2 折叠/展开视觉 UAT、暗色模式 | 计量与 `minihns usage` 零误差；R2 视觉 UAT 人跑三场；全量门禁不受影响 |

**S 轨之外的 V 轨（视觉/交互专项，用户提出即插队）**：V1 视觉语言、V2 轮级过程分组、V3 正文 Markdown 与按钮图标化（§4.6）、**V4 工作区与预设（§4.7）**。V 轨不改变 S 轨的协议前置，也不重排 S5（管账）；V4 只动壳侧 `shell/`，零协议改动。

---

## 10. 风险与开放问题

**缺口总账（协议侧三层，回答「加壳还缺什么」）**

| 层 | 项 | 处置 |
|---|---|---|
| **A 壳前必须补（5 条协议改动，各立 change）** | ① ✅ 静态资源只读路由（OQ3）；② ✅ 工件/文件只读端点（OQ4）；③ ✅ 会话标题摘要（OQ2）；④ ✅ 历史访问（OQ15，`host-history-access`，2026-12-09 已归档）——S4 回看闭环与多用户故障转移的共同前置；⑤ ✅ server capabilities 暴露（OQ16，`host-capabilities`，2026-12-09 已归档）——allow 开关/会话上限/队列深度/审批超时事前可知 | ①–⑤ 全部已落；另 `host-protocol-freeze` 与 `host-approval-timeout` 已落 |
| **B 记账不阻塞 v1（11 条）** | Steer（OQ9）、归档（OQ10）、队列操作（OQ11）、`@` 文件浏览（OQ5）、usage API（F12 P2）、**子会话访问三件套（OQ13：运行中登记 + 事件发布订阅 + 免 resume 只读历史——Trae 内嵌实时流的前置；其中只读历史部分由 A④ 通用化覆盖）**、内容搜索、一次性 ticket（OQ8）、max output tokens（OQ14）、**工作区/会话宿主侧持久化（OQ20，V4 用 localStorage 顶住）**、**跨会话待决状态（`GET /sessions` 增 `pendingInteraction`，S6 只做当前会话）**；另记触发式候选：工作区变更真相端点（D7）、HTML 工件 sandboxed iframe 预览（D8）；**通知与移动审批已裁进 P1.5（OQ17，2026-12-09）**；**审批超时可配置已裁（OQ18，2026-12-09，须另立 change）** | 触发条件到了再裁 |
| **C 内核侧仍不足** | ✅ 宿主协议 v1 已冻结（R1，2026-12-09，ADR-0060）；✅ M15b 文件写拒绝已落（2026-12-08，远程强制开启）；子进程环境未清理（ADR-0046，密钥对 bash 可见）；bash 绕过记忆 CAS（ADR-0048 取代 0047，人裁接受）；无人值守入口条件未满足（M15a/M15b 已过，审批归属与配额未做） | 壳 v1 定位有人值守个人壳，均不阻塞；壳后逐项补 |
| **D1 v1 单用户远程（2026-12-07 人裁新增）** | ✅ `host-single-user-remote`、✅ `m15b-write-deny` 已落（2026-12-08）；✅ 宿主协议已冻结（R1，2026-12-09）；多设备/重连靠 durable chunks（✅ P3 已落） | **v1 前必须**：`host-protocol-freeze` + A④⑤ —— 均已完成 |
| **D2 多用户（无限期后置）** | 账号、会话归属、每用户 workspace、密钥/记忆隔离、审批归属、配额、审计、管理员 | **不排期**；只有人重新裁决才启动，不阻塞壳 v1 |

**风险**

- R1 **协议漂移**：壳期宿主协议仍可能动。缓解：事件消费只进 reducer 一处；`/health.protocol` 不符时壳显示「协议不兼容」拒绝渲染（fail loud）。
- R2 **轮/步视觉模型**：用户（即使是自己）可能看不懂轮/步/目标三层。缓解：默认折叠成「任务推进」一层，轮/步标签在事件抽屉与分隔线处渐进披露；S3 的视觉 UAT 专门验证。
- R3 **范围蔓延**：WorkBuddy 的产品面（市场/定时/浏览器）诱惑大。缓解：§2.3 与 §3.3 的取舍表是合同，越界须新 PRD。
- R4 **`danger-full-access` 误开**：red button + 二次确认 + 会话头常驻红徽标；无人值守 v1 不做。

**开放问题（按影响排序，逐个人裁）**

- **OQ0 v1 单用户远程的部署与认证**：TLS 终止放内置还是受信反代、token 存放与轮换、Origin allowlist、绑定地址；未定之前不得把 host 绑到非 loopback。**多用户**（账号来源、会话归属、工作区隔离粒度、配额与审计）无限期后置、不排期，见 D2。
- **OQ1 壳代码放本仓库还是独立仓库**？**已裁（2026-12-10）：本仓库 `shell/`（§8.2）**，包管理器 npm；代价是仓库变重。同批人裁：前端 React 18 + Zustand 且核心层框架无关（ADR-0062）、无登录页（首访/401 用 token 弹窗）、S0 含已结束只读回放。
- **OQ2 会话标题来源**：v1 兜底 `id 前 8 位`（§5 F2）；P1 选项：索引扫描时带首条消息摘要（协议小改）/ 壳懒加载逐会话 snapshot（成本高）。DSH 先例：`sessionTitle` 服务做自动标题，手动改名即 pin 住自动生成——「改名 pin」这个语义 v1 无改名 API，不做，记为协议增强方向。**已落地（2026-12-08，`host-session-title`）：`GET /sessions`、详情、resume、delete 都带 `title`；取首条人类 `user/message`（排除注入与目标轮次），技能命令取 `command/run.raw_input`，`run` / 子会话回退 `session/start.prompt`，兜底 `session_id` 前 8 位；空白折叠、80 码点截断加 `…`。**
- **OQ3 静态资源承载**：host 只读路由 vs 独立静态服务（§8.3）。DSH 先例：`npx dsh web` 由 CLI 直接服务 UI（127.0.0.1:3080）——host 加只读路由与其同构，倾向前者。**已落地（2026-12-08，`host-static-assets`）：host `--static-dir` 只读路由。**
- **OQ4 工件读取端点**：本 PRD 唯一必须的协议新增（§5 F10）；不做则 F10 降级为「路径 + 终端打开指引」。**已落地（2026-12-08，`host-artifact-read`）：`GET|HEAD /sessions/{id}/artifacts/{path}` 只读、必带 Bearer；路径 resolve 后必须在会话工作区内（越界 400、缺失 404、落在 `--session-dir` 内 403、未知扩展名 415）；v1 只承诺 md/text/图片，html/svg 降级 `text/plain` 源码。**
- **OQ5 `@` 文件浏览**：是否加工作区文件列举端点（composer 的 `@` 补全、右栏文件树共用）；v1 明确不做。DSH 有 fs/workspaceFiles 服务与目录选取流（native OS 对话框 / in-app browse 两个组合），mini 引入时照此分缝。
- **OQ6 diff 的 before 来源**：客户端 read 缓存（默认）vs 回执补差量（§5 F9）。
- **OQ7 记忆管理端点**（lint/split/全文浏览进壳否）：P2 再议。
- **OQ8 一次性 ticket**：SSE 鉴权的替代路径，仅当 fetch 流实现成本超预期时评估（§8.1）。DSH 桌面壳的对照方案是「令牌不进渲染层」（主进程独占 cookie）；纯浏览器壳做不到同强度，这是 mini 已知的安全妥协。
- **OQ9 Steer（转向）语义**：DSH 的 `session.prompt(mode: 'steer')` 把消息注入正在跑的轮（QueueDock 每行有「严格转向」、空草稿 Cmd+Enter 全队列 FIFO 转向、输给窗口关闭则按普通队列投递不报错）。mini 的 `submit_message` 只有队列语义（人话优先在下一轮生效）。壳 v1 不做；要做须扩宿主协议（prompt 加 mode + 轮内注入点），单独 change。
- **OQ10 会话归档**：DSH 归档是非破坏收纳（日志保留、行从所有工作区消失、无恢复面）。mini 的 `DELETE` 是关闭会话；侧栏 v1 用「隐藏已结束」过滤即可，归档 API 不进 v1。
- **OQ11 队列操作**：DSH 的队列行可编辑/删除/严格转向。mini 无队列操作 API，QueueDock v1 只读；要操作须扩协议。
- **OQ13 子会话访问三件套**（Trae 式父画布内嵌实时流的全部前置，缺一不可）：
  1. **运行中登记**——子会话由内核委派机制在进程内 spawn，不经过 `POST /sessions`，收尾时才登记进索引（`register_child_session` 在结束时调用）：**运行中它在 `GET /sessions` 与 `HostState.sessions` 里都不存在**，宿主层看不见；须把子会话 spawn 时就登记为活句柄（改动坐 `HostState` 与委派缝 ⑦）。
  2. **事件发布与订阅**——`/events` 只对活句柄开；句柄不存在则订不了，且子会话的 durable 帧与 ephemeral delta 没有任何发布通道（父 SSE 只发父自己的事件）。①落地后②自动解决；父 SSE 多路复用子会话帧接近 WebSocket mux 的路子，倾向不做。
  3. **免 resume 的只读历史**——resume 会把只读浏览变成活会话（动日志）；选项：只读 events 端点（任意会话日志按游标读，鉴权同现有）vs resume 拆出只读模式。
  三件全不做进 v1；v1 的子代理呈现走 F6 固定栏目式（工具卡 + 会话头子代理目录 + 只读跳转）。
- **OQ14 max output tokens**：设置面板的「最大输出长度」在 mini 无对应参数（输出预算由 `window`/`reserve` 承担）；若要单列，是 provider/装配面协议小改。默认不加，设置面板只展示 window/reserve/max_steps。
- **OQ15 历史访问闭环（v0.8 新增，A④，`host-history-access` 已提案）**：host resume 仅复用同进程句柄、`/events` 仅对活句柄开放 ⇒ host 重启后磁盘索引会话既不能续聊也不能回放，S4 失效。提案形状：只读 events 端点（任意会话日志按游标逐条 SSE，不恢复不发布活会话、不写日志）+ 跨重启 resume 索引重装配（只面向已有 `session/end` 的干净收尾日志）。**人裁项**：只读逐条 SSE 与「不提供原始日志下载」契约的划界；重装配是否复用 CLI `--resume` 逻辑。**已裁（2026-12-09）：6 项全按建议**（见 change proposal 裁决行）。**2026-12-13 补充人裁**：原始事件日志下载放开（壳内经 `/history/events?from=0` 全量重建 JSONL），只读逐条 SSE 与批量导出不再互斥；仍不新增 host 导出端点、不读宿主文件路径。DSH 对照（复核 A 纠锚后）：repo master `da0d9842537f` 的 persistence seam 为 **handle-based**——`open(id,'read')` 读者 handle + `handle.read(offset?,length?)` 切片只读、`stat(id)` 免读日志取 header+revision、`list()` 轻量列表；resume 侧 `open(id,'write')` 单写者认领 + provider 冷恢复闭合（note 2026-08-27-handle-based-session-persistence）。**版本 skew 声明**：npm `@deepseek-ai/dsh-session-persistence@0.0.1-rc.1`（约 2026-08 发布）包文档的 id-addressed 四读面 `prepare/load/inspect/readFrom` 已被该 redesign 取代，初稿误以旧包文档为锚；本 PRD 与 `host-history-access` 以 master 形状为准。
- **OQ16 capabilities 暴露（v0.8 新增，A⑤，`host-capabilities` 已提案）**：`/health` 增 `capabilities` 对象（allow 开关、max_sessions、queue_depth、approval_timeout_seconds；`features` 保持顶层、不内嵌），UI 事前禁用非法预设而非事后 400。**人裁项**：公开契约新增字段（devops-loop §1.1 第 3 类）、命名/位置对齐基线、序列化类型 int vs number（复核 m7/M2）。**已裁（2026-12-09）：4 项全按建议**。DSH 对照：权限预设目录经 `session.permissions` RPC 客户端可见（simplified），服务端 allow 开关经 health 暴露无一手对照（deferred/added）。
- **OQ17 通知与移动审批（v0.8 新增；**已裁 2026-12-09：进 P1.5；**已交付 2026-12-14：`shell-p15-notifications` 只做页面存活通知 + 移动审批响应式验收**）**：远程单用户 + 审批超时/挂起使「人常离桌」的远程使用形态产生**静默拒绝或无限占用**；Jules/Claude Code web 均有完成通知。候选：浏览器 Notification（页面存活）+ Web Push/ntfy webhook（页面关闭），事件源即 durable 流、零内核改动；审批/问答接管条与左栏状态点做响应式验收。**已落**：`Notification`（审批/问答/轮结束，页面不在最前才发，静默基线，同会话同类替换，点击回到会话，设置缺省开 + 手势内请求权限），宿主协议与内核零改动。**仍 deferred**：页面关闭后的 Web Push/ntfy（需 service worker + VAPID + 控制面订阅存储）、跨会话待决（依赖 B 账的 `pendingInteraction`）、声音/标题闪烁/页内卡降级。UAT 的页面级 1px 横向滚动来自既有 `right-rail-toggle`，人裁不在本项修（记 R4 / B 账）。**与 OQ18 强耦合**：选了可配置/无限等待后，通知从「体验增强」升级为**正确性前提**（没有召人手段，无限挂起等于永久占用）。
- **OQ18 审批等待策略（v0.8 新增；**已裁 2026-12-09：选可配置 `--approval-timeout`，`0` = 无限**）**：三条路——① 现 fail-closed 300s（超时塌 UNAVAILABLE 工具失败，不自动批准、不断连接）；② DSH 式无限挂起；③ **可配置超时（采用）**：`--approval-timeout SECONDS`，缺省 300 保持现行为，`0` = 无限挂起。**采用理由**：一处开关同时覆盖桌面「人在场」与远程「人离桌」两种形态，不必为两种形态分叉两套语义；缺省不变故 v1 现有安全面不动。**代价与前置（必须一起落，不许只落开关）**：㋐ `0` 时轮被无限占用 → 队列深度 1 使第二条消息 429 `SESSION_BUSY`、会话槽位被占，UI 必须显示「等待审批中」并给取消入口；㋑ **必须补 SSE 心跳**（`0` 时空闲可超反代 `proxy_read_timeout 1h`，否则传输层断线、壳反复重连）；㋒ 无人值守入口条件必须显式禁止 `--approval-timeout 0`（无限等待 + 无人 = 永久挂死）；㋓ capabilities 的 `approval_timeout_seconds` 需能表达无限（约定 `0` 表示无限，见 A⑤）。**心跳注记**：SSE 心跳是**传输层保活**（空闲长连接被反代/LB/NAT 按 idle timeout 掐断），与审批寿命、与 capabilities 均无关；host 现无心跳，推荐部署已设 `proxy_read_timeout 1h` + `proxy_buffering off`，故缺省 300s 不需心跳，**`0` 或超 1h 才必需**。断线不丢数据（F14 游标重连补帧），心跳收益是少重连抖动。与 DSH 无限挂起的本质区别：DSH 用「无限占用轮/槽」换「人的决策必达」，mini 缺省用「可能丢失决策机会」换「有界占用」；现在两者都可达，由 operator 选。**实现前置**：本项是内核小改（新 flag + 心跳 + capabilities 语义），须另立 change 并按 propose 流程落，不在壳 change 里顺手改。
- **OQ19 控制面拓扑与双令牌（v0.9 新增；**已裁 2026-12-10：C1 提前、单用户、host 零改动**）**：壳 v1 的浏览器面职责（静态 UI、用户 Bearer、Host/Origin/`Sec-Fetch-Site` 栅栏、CORS、per-client 限流）原先全在 `cli/host.py::_guard` 一个中间件里，与协议语义（`session_id` 校验、413/405、错误信封、SSE 帧）混写。**采用**：新增 `minihns web` 控制面终结浏览器语义，`/api/*` 以独立服务令牌流式反代到只绑 loopback 的 host。**四条必须一起落的代价**：㋐ 控制面必须把 `Host` 重写为上游 authority 并剥掉 `Origin`/`Sec-Fetch-Site`/`X-Forwarded-*`，否则 host 来源栅栏 403；㋑ host 的 per-peer 限流在反代后退化为**全局**（`host-api` 明禁按转发头计），per-client 限流必须由控制面承担；㋒ SSE 必须流式不缓冲、客户端断连即取消上游，`: keepalive` 心跳注释须原样透传；㋓ **双令牌各自轮换**，用户令牌打 host 端口必 401。**明确不做**：删 host 的鉴权/来源/静态代码（命中 ADR-0060 破坏性面，须 `protocol` 加一），所以「host 更纯粹」这一步是**拓扑意义上的，不是删代码**；租户/账号/PG/Redis/编排仍属 C2–C6，不排期。详见 ADR-0061 与 `openspec/changes/web-control-plane-skeleton`。
- **OQ20 工作区的持久化位置（v0.11 新增，v0.12 改名分组，v0.13 定名工作区）**：`Workspace` 是壳侧 localStorage 还是宿主侧持久域？**已裁（2026-12-13）：V4 先做壳侧 localStorage，零协议改动**（`shell:workspaces:1`，`runtime/prefs.ts` 独占读写，含 `lastSelectedWorkspaceId`）。**代价**：换浏览器/清缓存/换设备后工作区标题与默认值丢失（会话本身在磁盘索引里不丢，落回「未分组」组）；协作与多设备同步要等宿主侧域。**宿主侧形状（DSH 对照，作后续 trigger）**：`workspaces` 表 + 全局状态（顺序 / `archivedSessionIds` / `pinnedSessionIds` / `defaultWorkspaceId`），新增 `/workspaces` 读写路由属 A 类协议加法，须另立 change 并按 propose 流程走。**触发条件**：出现第二台设备日常使用，或需要「归档/pin 跨端一致」时再裁。

---

## 11. 验收与完成判据

对照仓库「三半」文化，壳的验收同样有「mock 半」与「真实半」与「UAT 半」：

1. **mock 半（进 CI）**：reducer 单测全绿；host↔chat 同 fixture 差分全绿；Playwright 走 mock provider 的浏览器 E2E（S0–S2 各自判据）。⟪DSH⟫ 吸收项各有 fixture 判据：思考行三段式、重试行、TTFT 空窗状态行（首 delta 即退场）、压缩行、非用户披露行、审批/问答接管与恢复、QueueDock 交接不闪烁。壳测试不占四道门禁的地板口径，自成 `shell/` 门禁。
2. **真实半（不进 CI）**：openrouter/qwen 真端点跑 S1/S2 判据（含审批打断、多轮目标、present 工件）；物理断线 wire 验证（杀 host 进程 → 重启 → `from=cursor` 续读无重复）。
3. **UAT 半（人跑，不代跑）**：拿壳办三件真事（场次与观察表另立 `docs/verification/shell-v1-uat.md`）：① 一句话多轮任务全程旁观并中途 `ask_user` 应答；② 一次 write 审批 + diff 审阅 + 拒绝后追问；③ 回看一个历史会话并续聊（**跨重启场次依赖 A④ `host-history-access`；落地前 UAT 用同进程已结束会话，跨重启禁用态另验**）。R2 折叠/展开视觉 UAT 在 S3 并入。

---

## 附录 A：事件 → UI 映射表（reducer 契约）

| 事件（durable） | UI 组件 | 备注 |
|---|---|---|
| `session/start` | 会话头（工作区/模型/模式/entry=host） | |
| `session/end` | 终态章 | `stream/end` 联动 F14 |
| `user/message` | 用户气泡 | `.source` 区分 typed/queued/command 注入 |
| `turn/start` | 轮分隔线 `[轮 n/cap]` | n=`rounds_started` 口径 |
| `turn/end` | 轮收尾行（tool_calls/token 小结） | |
| `step/start` / `step/end` | 步容器开/闭 | 步号折叠 |
| `context/assembled` | 折叠摘要行（装配了什么） | 默认收起 |
| `memory/loaded` | 记忆注入徽标 | F11 |
| `model/request` | 思考块容器开 | |
| `model/retry` / `model/attempt` | 重试徽标 / interrupted 标记 | F4 |
| `model/response` | 步定稿（blocks 保序） | 替换流式文本 |
| `tool/call` | 工具卡（参数摘要） | F6 |
| `tool/result` / `tool/cancelled` | 工具卡结果态 / 取消戳 | 失败同等可见 |
| `approval/request` / `approval/response` | 审批卡 / 盖戳 | F7 |
| `question/asked` / `question/answered` | 问答卡 / 答案定稿 | F7 |
| `todo/updated` | Todo 面板（todos 投影帧同源） | F8 |
| `plan/mode` | 计划横幅 | |
| `goal/updated` | 目标卡（相位/轮次） | F8 |
| `present/artifact` | 工件卡 → 右栏 | F10 |
| `compaction/summary` | 压缩横幅 | F12 |
| `command/run` / `command/done` | 斜杠命令戳 | |
| `error/fence` | 围栏卡（教学文案） | F9 |
| `error/context` | `CONTEXT_WINDOW_EXCEEDED` 横幅 | F12 |
| `error/model` / `error/internal` / `error/abort` | 错误横幅 | |
| ephemeral `model/delta` / `reasoning/delta` | 流式正文 / 流式思考 | 低延迟快路径；不落日志，重连即弃 |
| 统一 chunk（P2 ephemeral `model/chunk` / P3 durable `assistant/chunk`） | provisional 工具行 / 参数预览 / 规划相位 / 重连补过程 | `tool-call-delta` 是其中一种；P3 durable 可回放，`tool/call` 覆盖 |
| SSE `snapshot` 帧 | 首屏消息基线 | 模型上下文口径，非 UI 全量 |
| SSE `session/projection` 帧 | todos 面板 | 服务端唯一投影 |
| SSE `stream/end` | 终止语义（reason 分支） | 不重连 |

## 附录 B：宿主 API → 壳功能映射

| 端点 | 功能 |
|---|---|
| `GET /health` | 版本兼容检查（protocol=1, features 含 delta/chunks）；capabilities 见 OQ16（提案） |
| `GET /sessions` | 左栏列表（含磁盘索引的已结束会话） |
| `POST /sessions` | 新建任务面板（模型组合/工作区/审批模式/预算） |
| `GET /sessions/{id}` | 会话头、子会话只读视图 |
| `POST /sessions/{id}/messages` | composer 发送（202/429） |
| `POST /sessions/{id}/commands` | `/` 命令面板、`/goal` 按钮组 |
| `GET /commands` | `/` 面板目录（渐进披露） |
| `POST /sessions/{id}/cancel` | composer 停止按钮 |
| `POST /sessions/{id}/resume` | 历史会话打开续聊（**仅同进程句柄**；跨重启重装配见 OQ15 提案） |
| `DELETE /sessions/{id}` | 显式关闭 |
| `POST …/approvals/{tool_call_id}` | 审批卡 |
| `POST …/questions/{question_id}` | 问答卡 |
| `GET …/projections/todos` | Todo 面板兜底拉取（SSE 帧主、REST 兜底） |
| `GET …/events?snapshot&from` | 画布数据主干（F3/F4/F13/F14；仅活句柄） |
| `GET\|HEAD …/artifacts/{path}` | 工件/文件只读浏览（F10，✅ `host-artifact-read`） |
| `GET …/history/events?from` | 子代理子会话只读查看与自动恢复失败回退历史（OQ15，✅ `host-history-access`） |

## 附录 C：与 WorkBuddy 截图的逐区对照

| WorkBuddy 区块 | 壳 v1 对应 | 差异说明 |
|---|---|---|
| 左栏「新建任务」 | F2 新建任务面板 | 模型组合/审批模式在面板里，不在 composer |
| 左栏「助理 BETA / 专家·技能·连接器」 | `/` 命令面板（技能渐进披露） | 无市场/连接器；技能即目录 |
| 左栏「定时任务 / 资料库 / 发现」 | **无** | 无对应能力（§2.3） |
| 左栏「最近 + 工作区（mini-harness）+ 状态点」 | 会话列表按 workspace 归组 + status 点 | 同构，数据源 `GET /sessions` |
| 中栏大标题 + 快捷 pill | 空状态：问候语 + 快捷 pill（跳到预设模板填充 composer） | 建议词 v1 静态写死 |
| composer「@ 上下文 / 技能指令」 | `@` 路径引用提示（P1）/ `/` 命令面板（P1） | `@` 不做文件浏览（OQ5） |
| composer `+` 附件入口 | **无** | 无附件上传协议，不放假按钮 |
| composer 麦克风 / 语音波形 | **无** | 无音频输入协议 |
| composer 停止按钮 | `POST /cancel` | 绿色实心停止块，运行中出现 |
| composer 模型选择器 | 会话级模型组合（新建面板） | 会话内不可换（多模型路由不做） |
| 画布顶部「编辑/读取/命令」聚合行 | F4 轮完成折叠的过程统计 | 同一 reducer 聚合，零项省略 |
| 思考 / 已读取 / 命令已执行行 | F4 思考行 + F6 人话工具卡 | 失败同等可见，不隐藏 |
| 文件卡 `文件名 +n −n` | F6 工具卡 + F9 diff + F10 文件浏览 | 点击右栏打开内容/diff |
| 画布右下 `↓` | F4 回到最新按钮 | 仅暂停跟随且有屏外新内容时出现 |
| 画布左侧点阵导航轨 | F4 P2 过程导航轨 | 不进 P0，复用 Turn·Step 投影 |
| 「允许完全访问」toggle | 权限预设「完全访问」（sandbox=danger-full-access + approval=auto，red button） | 语义严肃化：双轴预设 + 知情勾选 + 服务端开关（v0.8 修 D1） |
| 右栏浏览器面板 | 工件面板（工作区内文件） | 不做网页浏览 |
| 底部 AI 免责 | 底部免责 | 抄 |

## 附录 D：DSH Web UI 出处对照（⟪DSH⟫ 条款的一手来源）

引用纪律：均为官方一手资料（上游仓库 / npm 包文档 / 官方产品页）；`docs/dsh-reference/DSH逆向分析报告.md` 是本机安装版的逆向实测（桌面构建指纹 `dshBuildCommit: 04f392c9ddd144fa426da2045178797da6db6c11`），只作架构佐证。

| 条款 | 出处 |
|---|---|
| resident shell / block 契约 / view ring / Think row / 重试行 / 压缩行 / 非用户消息披露 / TodoDock·QueueDock / 审批问答接管 composer / 权限芯片 / 键盘语义 / 草稿保留 | `@deepseek-ai/dsh-client-ui-conversation` README（npm；repo `packages/client/ui-conversation/`） |
| 纯卡片模型 / 渲染意图（terminal·read·diff·search·web）/ 五 tab 工具详情 / 通用卡兜底 / 生命周期只来自事件切片 | `@deepseek-ai/dsh-client-ui-tool` README（npm；repo `packages/client/ui-tool/`） |
| 侧栏状态点优先级（pendingInteraction 三分类）/ 子代理收纳 / 占位新会话行 / hover 复制 / 自动标题 pin / 归档 / fork | `@deepseek-ai/dsh-client-ui-workspace` README（npm；repo `packages/client/ui-workspace/`） |
| 轨迹视图（Turn·Step 导航 / 指标 chips / Summary·Payload·Result·Schema·Timing）/ Preview 多格式 / Review·turn diff / 审批琥珀条视觉 | 官方产品页 `deepseek.com/en/harness/`（2026-12-01 抓取） |
| Web UI 使用流程（Settings → Models → Choose workspace → composer 解锁） / `npx dsh web` 于 127.0.0.1 服务 | repo README 与 `docs/user/guide/index.md`（2026-11-10 版） |
| 桌面壳架构（静态 UI 本地服务 + API 反代 127.0.0.1:19387 / 自定义协议 / 令牌不进渲染层 / UI 按 53 个 client-ui 包组合） | 本地逆向报告 §3.3–3.5、§4（`docs/dsh-reference/DSH逆向分析报告.md`） |
| `danger-full-access` 预设语义（sandbox + approval:never） | 本地逆向报告 §8「沙箱与预设」 + repo `da0d9842537f` archived feature note 2026-07-23（boot 默认 workspace-write+ask）与 `packages/sandbox/sandbox-policy` README（fail-safe read-only）；初稿误锚 `dsh-agent-preset` standard.patch.yml 已纠（复核 M1） |

---

*本稿按 2026-11-30 的 `main`（`377f0ae`）能力写成，2026-12-01 吸收 DSH Web UI 一手资料修订（v0.2，附录 D），2026-12-02 完成木棉原图轮廓提取与 WorkBuddy 圈选控件补全（v0.3）、TRAE 对话折叠与工具面板对齐（v0.4）、折叠行交互细则与 Todo 单项状态（v0.5），2026-12-03 补 composer 焦点、历史索引轨、token 速度与正文内链（v0.6），索引轨改置画布左缘并按 DSH 静置/hover 纪律细化（v0.7）；2026-12-09 按分析报告修必修/应修缺陷并增补 OQ15–OQ18 与 A 账④⑤（v0.8）；宿主契约以 `src/mini_harness/cli/host.py`、`src/mini_harness/events/vocabulary.py` 与 `docs/roadmap.md`「Host / Web 壳同步」节为准。*
