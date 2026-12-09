# Web 壳 PRD 全面检查与多用户架构方案分析报告

**日期**：2026-12-09 · **性质**：分析报告，不是 OpenSpec change；文中所有落地项均须另立 change 走 propose 流程，多用户启动须人重新裁决（roadmap D2）。

**证据基线**：本仓库 worktree（`main` = `bd92d47`；`durable-stream-chunks` 实现已落 worktree、四道门禁绿，真实端点 / UAT / 变异 / 归档待做，ADR-0058 取代 ADR-0032）；PRD v0.5（2026-12-07 人裁版，worktree 已补 durable 结论）；外部一手资料见附录 A，仓库证据见附录 B。

**范围**：① PRD 与主流 harness web 产品的功能 / 决策 / 交互对齐检查；② mini 内核对壳的前提工作与缺陷；③ 多用户多进程并发的完整架构方案（组件、并发模型、瓶颈、扩容、沙箱）；④ Rust 重构判断；⑤ 落地路线。



***

## 0. 结论速览



1. **PRD 质量高，单会话工作台深度超过多数主流产品的公开规格**（事件溯源 UI 纪律、折叠行状态机、焦点 / 滚动 / 无障碍细则、三半验收）。但存在 **3 处必修缺陷**：围栏双轴被混写成一轴、host 重启后「回看 / 续聊」场景不闭环、§7 残留 loopback-only 旧文案；另有 6 处应修项（队列深度、审批超时呈现、多设备竞态、bash 写入 diff 盲区、工件预览降级、chunk 时代的性能判据）。

2. **内核侧 A 账三件与远程安全基线已全部落地**；真正卡壳的不是已记账的 B/C 账，而是一个**未入账的硬缺口：跨重启 resume 与已结束会话的只读事件回放**。它同时是多用户故障转移的硬前置。

3. **多用户架构采用控制面 / 数据面分离（参考对话方案 D 的严格化）**：无状态控制面（FastAPI + uvicorn 多副本）+ 每租户一个 `minihns host` 进程（aiohttp，loopback/unix socket，粘性路由）+ PG/Redis 共享状态。这与 OpenHands 企业版（Keycloak + PG + Redis + Runtime API 温池 + 每会话一个沙箱 pod）的已验证形态同构。

4. **沙箱按信任分三级**：现有 Seatbelt/bwrap 写拒绝只够单用户；多用户可信团队用「每租户容器 + 现有内层写拒绝 + 环境清理」；不可信 / 公网用 microVM（microsandbox 或 E2B Embed）或 gVisor。**隔离单位是租户 / 工作区，不是每条 bash 命令**。

5. **不需要为「生产级」把内核重写为 Rust**。harness 是 I/O 编排负载，瓶颈在 provider 延迟与磁盘；GIL 限制被进程级扩容天然化解。Codex 的 Rust 重写动机是 CLI 分发与原生沙箱绑定，不是服务端吞吐。保留 Python，先做日志索引 / 缓存 / 组提交等热路径优化，用压测数据决定是否需要 sidecar。



***

## 1. PRD 全面检查

### 1.1 与主流 harness web 产品的功能域对齐矩阵

对照对象：DSH Web（PRD 的架构照抄对象）、OpenHands（开源 + 企业版）、OpenAI Codex cloud、Claude Code on the web、Google Jules、Manus、TRAE SOLO。✓ = 有，◐ = 部分 / 降级，✗ = 无，— = 定位不同不适用。



| 功能域                           | mini PRD v0.5                 | DSH Web | OpenHands       | Codex cloud | Claude Code web | Jules           | Manus           |
| ----------------------------- | ----------------------------- | ------- | --------------- | ----------- | --------------- | --------------- | --------------- |
| 会话列表 / 分组 / 状态点               | ✓ F2                          | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 流式正文 / 思考 / 工具参数              | ✓ F4（chunk 统一流）               | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 工具卡透明化（失败同权）                  | ✓ F6                          | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 审批 / 问答人机回环                   | ✓ F7 原位接管                     | ✓       | ✓               | ✓           | ✓               | ✓ 计划审批          | ✓               |
| 计划 / Todo / 目标进度              | ✓ F8（goal 轮次独有）               | ✓       | ✓               | ◐           | ✓               | ✓               | ✓ todo.md       |
| Diff 审阅                       | ◐ F9（CAS 口径，bash 盲区）          | ✓       | ✓ git           | ✓ git       | ✓ git           | ✓ git           | ✓               |
| 工件预览                          | ◐ F10（md / 文本 / 图片，HTML 降级源码） | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 子代理可见性                        | ◐ F6 固定栏目（无实时流）               | ✓       | ✓               | ✗           | ✓               | ✗               | ✓ Wide Research |
| 断线重连 / 游标回放                   | ✓ F14 + P3 durable chunk      | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 轨迹 / 开发者视图                    | ✓ F13                         | ✓       | ✓ 事件流           | ◐           | ◐               | ✓ activity feed | ✓               |
| 计量 / 预算                       | ✓ F12                         | ✓       | ✓ LiteLLM 账单    | ✓           | ✓               | ✓               | ✓               |
| 转向（steer）/ 队列操作               | ✗ OQ9/OQ11 记账                 | ✓       | ✓               | ✓           | ✓               | ✓ 改计划           | ✓               |
| **完成 / 待审批通知**                | ✗ 未提                          | 未详      | ✓ Slack/webhook | ✓           | ✓               | ✓ 浏览器通知         | ✓               |
| **git 集成 / PR 出口**            | ✗（无 git 工具）                   | 未详      | ✓               | ✓ 核心出口      | ✓ git proxy     | ✓ 核心出口          | ✓               |
| **环境 / 仓库管理**（clone、setup、快照） | ✗（workspace 启动期固定）            | ◐ 目录选取  | ✓ 镜像            | ✓ 两阶段环境     | ✓ setup 脚本      | ✓ VM + 快照       | ✓ VM            |
| **检查点 / 回滚**                  | ✗ 明确不做                        | 未详      | ✓ git           | ✓ git       | ✓ checkpoints   | ✓ git           | 未详              |
| 附件上传                          | ✗（@ 路径替代）                     | 未详      | ✓               | ✓           | ✓               | —               | ✓               |
| 移动端                           | ✗ 桌面优先                        | ✗       | 未详              | ✓           | ✓               | 未详              | ✓               |
| 会话分享 / 导出                     | ✗ 明确不做                        | 未详      | 未详              | ✓           | ✓               | 未详              | ✓               |
| 多任务并行 / 任务队列                  | ◐ 4 会话上限                      | ✓       | ✓               | ✓           | ✓               | ✓               | ✓               |
| 内容搜索                          | ✗ B 账                         | ✓       | ✓               | ✓           | ✓               | ◐               | ◐               |
| 多用户 / 账号 / 配额                 | ✗ D2 无限期后置                    | ✗ 单用户   | ✓ 企业版           | ✓           | ✓               | ✓               | ✓               |

**判读**：



* PRD 在「单会话工作台」纵深（交互细则、可观测性、验收纪律）上不输甚至严于主流；缺口集中在**任务生命周期外围**：通知、git/PR 出口、环境管理、检查点回滚、移动端。

* 这些缺口多数是**有意取舍且与 mini 定位自洽**（个人工作台 ≠ 云端异步编码代理）：mini 没有 git 工具与仓库管理，是因为它定位为「本地 / 远程个人 agent 工作台」而非 Codex/Jules 式「clone 仓库 → 异步干活 → 提 PR」。这个定位差异应当在 PRD §2 显式写成一条产品决策，避免后续被「主流都有」反复冲击。

* 但有两项**与 v1「单用户远程」定位直接冲突**，建议重估（见 1.2 第 10、11 条）：通知与移动端审批。远程 + 有人值守 + 审批 300s 超时，意味着「人不在电脑前」是常态场景，Jules 与 Claude Code web 都把完成通知当标配。

### 1.2 缺陷与疏漏清单（分级）

#### 必修（P0：PRD 自相矛盾或与协议错位，照写必然返工）

**D1・围栏双轴被混写成一轴（F2 / F7 / §3.2-E）。**

PRD F2 新建面板写「审批模式：`ask`（默认）/ `auto` / `danger-full-access`」，F7 权限芯片写「三级菜单」。但内核是两条独立轴（不变量 E）：`sandbox ∈ {read-only, workspace-write, danger-full-access}` 与 `approval ∈ {ask, auto}`（`loop/settings.py:19-25`），`POST /sessions` 接受的是两个独立字段（`cli/host.py:214-228`）。把 `danger-full-access` 当审批模式值发送必然 `INVALID_ARGUMENT`。

**修法**：新建面板给两个控件（沙箱档位 + 审批模式），或照 DSH preset 形态做**具名预设**（如「标准 = workspace-write + ask」「完全访问 = danger-full-access + auto」），预设映射到两个字段；red button 与知情勾选挂在「完全访问」预设上。§3.2-E 的「权限开关 = 审批模式选择」同步改写。这正好也是 PRD 自己引用的 DSH `dsh-agent-preset`（standard.patch.yml）的同构做法。

**D2・host 重启后 S4「回看 / 续聊」不闭环，且缺口未入账。**

PRD F2 写「点击已结束会话 = `POST /resume` → 直接续聊」，S4 写「历史会话列表 → 打开续聊或只读回放」。但内核事实是：



* `resume_session` 只查 `state.sessions`（同进程句柄），磁盘索引里的会话直接 `SESSION_NOT_FOUND`（`session/host.py:654-665`）；`docs/reference/storage-resume-and-cache.md:22` 明写「完全重启后的 Host resume 仍需把 index 条目重新装配」—— 未实现。

* `/events` 只对活句柄开放（`cli/host.py:716-720`），已结束会话（无论是否重启）都没有只读事件流。

  PRD 的 OQ13-③ 只把「免 resume 只读历史」记在**子会话**名下，但这个缺口适用于**所有已结束会话**。v1 定位是常驻远程 host，重启是运维常态（证书续期、部署、崩溃），届时左栏列出的历史会话全部点不开 ——S4 场景整体失效。

  **修法**：把「跨重启 resume（索引条目重新装配）+ 已结束会话只读 events 端点」补进缺口总账（建议升 A 账，至少 S4 验收前落地）；只读端点按游标读任意会话日志、鉴权同现有、不写日志不改状态，与「不提供原始日志下载」契约不冲突（逐条 SSE ≠ 批量下载，需在规格里显式划界）。它同时是多用户故障转移的硬前置（见 §3.3）。

**D3・§7 非功能需求残留「loopback only」。**

与 v0.5「单用户远程」人裁直接矛盾（§2.4 已允许 HTTPS 远程）。属 v0.1 旧文案漏改，照抄会把远程部署判成违规。改为「loopback 明文 / 远程 HTTPS + 受信反代，按 ADR-0057」。

#### 应修（P1：不修会产生死代码、误导验收或体验黑洞）

**D4・QueueDock「≥2 条折叠」永不可达。** mini 队列深度 = 1：运行中再收一条即 `SESSION_BUSY`（`session/host.py:519-533`）。PRD F5 的设计「≥2 条折叠为 n 条排队消息」是死分支。要么明写「至多 1 条排队、第二条即 429 抖动」，要么把队列扩容立为协议 change（DSH 队列是多条的）。现状建议前者，零协议改动。

**D5・审批 300s 超时零呈现。** `HostApprovalGate` 超时塌成 `UNAVAILABLE`（默认拒绝，`session/host.py:55-56, 419-436`）。远程场景人离开 5 分钟，审批静默过期 → 工具失败 → 模型继续，用户回来只看到一条失败卡。F7 应加：接管条倒计时、过期后的「已超时，可重新发起」状态戳；这也是通知功能（D10）的最强论据。

**D6・多设备审批竞态未写判据。** 两台设备同时看到待决审批，后提交者收 404（future 已 resolve）。F7 判据只有「乐观更新与 durable 事件不闪烁」，应补「待决已被其它客户端解决 → 接管条优雅退场并显示结果，不弹错误」。多设备是 v1 明确场景，这条必测。

**D7・代码变更面板对 bash 写入全盲。** F9 的 diff 来源是 read/write/edit 事件 + 客户端 read 缓存（OQ6 方案①）。模型用 `bash` 改文件（`sed`、重定向、脚本）不产生任何 diff 事件，右栏「代码变更」页会**漏报变更**—— 而主流产品的变更真相全部来自 git 工作区 diff（Codex/Claude Code/Jules/OpenHands）。mini 无 git 工具，短期修法：PRD 显式声明盲区 + 围栏教学卡提示「bash 写入不计入变更统计」；中期把「工作区变更摘要端点」（git status/diff 或快照哈希）记入 B 账触发式候选。

**D8・HTML/SVG 工件只给源码，与主流预览体验差距最大的一处。** 安全降级（`text/plain` + CSP sandbox）合理，但 Claude Artifacts / TRAE / Manus 的 HTML 交互预览是「agent 产出可玩东西」的核心体验。v1 维持降级没问题，PRD 应把升级路径写明：**独立 origin 的 sandboxed iframe + CSP**（不是同域 innerHTML），记 P2。这与 mini「不做浏览器面板」的决策不冲突 —— 预览的是工作区产物，不是任意 URL。

**D9・chunk 时代的性能判据需要重标。** P3 已按「一 chunk 一条记录」实现（提案人裁项 1），日志可增大一到两个数量级。F3 的「2000 条事件降级分页」、§7 的「5000 事件回放 < 2s」、F13 的全量时间线，在 chunk 粒度下语义全变：一次长回答可能产生数百条 `assistant/chunk`。判据应区分「durable 业务事件数」与「含 chunk 的总帧数」，分页阈值按**轮对齐**而非裸条数（PRD 已有轮对齐机制，把阈值口径钉死即可）；虚拟滚动必须覆盖 chunk 行。

#### 建议重估（P2：产品决策层面，不是文本缺陷）

**D10・通知缺位。** 远程单用户 + 审批 300s 超时 + 多轮目标自动续跑（可能跑几十分钟），「完成 / 待审批 / 停滞」三类通知是刚需。Jules 用浏览器通知，Claude Code web 完成任务时通知用户。建议 P1.5：浏览器 Notification API（页面存活时）+ 可选 Web Push /ntfy webhook（页面关闭时），事件源就是 durable 流，零内核改动。

**D11・移动端「能用即可」与远程定位冲突。** 远程单用户的高频动作恰是「手机上批一个审批」。不必做全量移动适配，但审批 / 问答接管条、会话列表状态点应作为 P1 响应式验收项（PRD §4.1 已有 <720px 左栏收起的底线，把接管条加进去即可）。

**D12・检查点 / 回滚是主流标配、mini 明确不做。** 决策本身可接受（无 revert 协议、日志只追加），但建议在 PRD 记一条未来方向：每轮 git shadow commit（Claude Code checkpoints 同构），触发条件是「出现真实误写事故」。不阻塞 v1。

**D13・小项**：§1.1「13 个端点」已过时（现基础路由 17 条注册，另有可选静态 5 条）；F16 设置面板可补「审批超时时长、队列深度、会话上限」的只读展示（依赖 capabilities 暴露，见 §2.2）；空状态建议词已覆盖 onboarding，无需加。

### 1.3 应当保持的优点（防止修订时误伤）



* **事件溯源 UI 纪律**（不变量 A → 「每个可见元素可追溯到 seq」）：比主流产品更严格，是壳的长期护城河，修订时不得为「体验」开口子（如骨架条禁令）。

* **fail-loud 协议兼容**（`/health.protocol` 不符拒绝渲染）与 **reducer 单点收敛**：协议漂移期的正确保险。

* **三半验收 + fixture 差分 + 七缝纪律**：壳测试策略与仓库文化一致，保持。

* **DSH 一手引用纪律**（附录 D）：所有 ⟪DSH⟫ 条款有出处，修订新增条款时延续。



***

## 2. mini 内核：对壳的前提工作与缺口

### 2.1 就绪度（截至 2026-12-09 worktree）



| 项                 | 状态               | 说明                                                           |
| ----------------- | ---------------- | ------------------------------------------------------------ |
| A① 静态资源只读路由       | ✅ 2026-12-08     | `--static-dir`，免 Bearer 但过来源栅栏                               |
| A② 工件只读端点         | ✅ 2026-12-08     | 工作区内 resolve 校验、MIME 白名单、日志目录 403                            |
| A③ 会话标题           | ✅ 2026-12-08     | 首条人类消息派生，零写盘                                                 |
| P1 单用户远程基线        | ✅ 2026-12-08     | TLS / 反代、双 token 轮换、Origin/Host 栅栏、限流、固定工作区（ADR-0057）        |
| M15b OS 写拒绝       | ✅ 2026-12-08     | macOS Seatbelt / Linux bwrap，远程强制开启（ADR-0056）                |
| P2 统一 chunk 流     | ✅ 2026-12-09     | 四入口同流，`features=["delta","chunks"]`                          |
| P3 durable chunk  | 🔄 实现已落 worktree | 门禁绿（1394 passed / 94.65%）；`assistant/chunk` 带 seq 可回放；收尾四项待做 |
| 协议冻结              | ⏳ 未开始            | 必须在 P3 形状定稿后（roadmap 顺序正确）                                   |
| 跨重启 resume / 只读回放 | ❌ **未入账**        | 见 D2，本报告建议升 A 账                                              |
| capabilities 暴露   | ❌ B 账            | 见 §2.2                                                       |

### 2.2 硬缺口（阻塞壳 v1 的特定场景或验收）



1. **跨重启 resume + 只读 events**（D2）。内核侧工作：索引条目重新装配为活句柄（复用 `assemble` + `session/start.workspace` 恢复，CLI `--resume` 已有同款逻辑可搬）；只读 events 端点（任意日志按游标读，不订阅、不写、不进变更限流）。这是 S4 验收与多用户故障转移的共同前置。

2. **server capabilities 暴露**（B 账，建议升 A 账）：`/health` 或 `GET /capabilities` 返回 `allow_danger_full_access / allow_auto_approval / max_sessions / queue_depth / approval_timeout / features`。现状 UI 只能「被 429/400 拒了才知道」，新建面板无法预判合法性，F2 的「服务端开关未开时请求被拒，UI 报错呈现」是事后报错而非事前禁用 —— 主流产品（DSH 权限芯片、Codex 预设）都是事前可知。改动极小（`_health` 已持有全部状态），收益大。

3. **协议冻结**：壳 S0 可先行（reducer 单点 + fail-loud 已缓解漂移），但 S3 收尾前必须冻结，否则壳的「协议不兼容拒绝渲染」会在每次内核升级时误伤自己。

### 2.3 安全缺口（不阻塞单用户 v1，阻塞多用户与无人值守）



| 缺口                      | 现状证据                                     | 多用户下的后果                      | 处置                                                                                  |
| ----------------------- | ---------------------------------------- | ---------------------------- | ----------------------------------------------------------------------------------- |
| 子进程环境未清理（ADR-0046）      | bash 继承全部 env，`OPENROUTER_API_KEY` 对模型可见 | 租户 A 的模型可读宿主密钥；跨租户密钥泄露       | **多用户硬前置**；DSH `scrubbedParentEnv` 同构（丢 \`KEY                                       |
| 限流按连接 peer 计            | 部署文档明写不采信 `X-Forwarded-*`，反代后所有客户端共享一个桶  | 单用户多设备已可能互相挤兑；多用户下一人打满全员 429 | 限流上移控制面按 user 计；host 侧保留 peer 限流作兜底                                                 |
| 单 token = 全部权限          | 无 scope、无会话归属                            | 任一租户 token 可操作所有会话、代答他人审批    | 控制面签发短时效 ticket，绑定 user + session（+ tool\_call\_id）                                 |
| Linux 逃逸后代（ADR-0045）    | `setsid` 后代不收，无 systemd scope            | 租户进程退出后残留进程占资源 / 越权          | 容器 /microVM 边界整体回收（§3.5），或 cgroup kill                                              |
| bash 绕过记忆 CAS（ADR-0048） | 人裁接受，漂移下次注入才可见                           | 跨租户记忆污染（若共享 HOME）            | 每租户独立 `MINIHNS_HOME` 后风险收敛为租户内，维持人裁                                                 |
| 记忆 / 技能 / 配置发现根共享       | 用户级 `MEMORY.md` 锚 `$MINIHNS_HOME`        | 租户间记忆互读互写                    | 每租户独立 HOME/workspace/session\_dir（host 已有 `--workspace` 固定与 `session_dir` 参数，装配缺口小） |

### 2.4 性能相关的内核事实（供 §3.4 瓶颈分析）



* `read_events` 每次**全量读文件并解析**（`events/reader.py:51`）；SSE 连接时 snapshot 与 backlog 各读一遍，`/projections`、`run_command` 也全量读。

* `EventLog.append` **每事件 open/write/close**（`events/writer.py:91`），无持久句柄、无组提交。P3 后 chunk 逐条落盘，此路径成为写放大热点。

* 启动索引扫描**全量读所有历史日志**（`session/host.py:143-170`）；进程频繁起停（多用户 idle 回收）时启动成本线性于历史总量。

* SSE 泵为 **20ms 轮询**（`cli/host.py:88`），每连接一个协程；连接数大时唤醒开销可观。

* 单进程单 asyncio 循环承载全部会话与子代理（子代理进程内 spawn，depth 上限 1）；bash 是独立进程组（M15a），不占循环 CPU。

这些在单用户 4 会话规模下都不是问题；它们是长会话 + chunk 落盘 + 多用户规模下的**第一批瓶颈**，且全部有不动内核语义的缓解手段（§3.4）。



***

## 3. 多用户多进程并发架构方案

> 前提声明：roadmap D2 已裁「多用户无限期后置、不排期」。本节是
>
> **被人重新裁决启动时的执行方案**
>
> ，不是排期建议。参考对话的方案 D（控制面 / 数据面分离）方向正确，本节将其严格化到可落地粒度。

### 3.1 总体拓扑



```mermaid
flowchart LR
  B[浏览器 SPA<br/>壳构建产物] --> E[边缘反代<br/>TLS 终止]
  E --> CP[控制面 FastAPI ×N<br/>鉴权·路由·反代·限流·配额]
  CP --> PG[(PostgreSQL<br/>账号·会话归属·审计)]
  CP --> RD[(Redis<br/>路由缓存·ticket·限流)]
  CP --> SCH[租户调度器<br/>进程生命周期·温池]
  SCH --> H1[租户A host 进程<br/>aiohttp · loopback/unix socket]
  SCH --> H2[租户B host 进程<br/>同构]
  H1 --> V1[(租户A 卷<br/>workspace + JSONL 日志)]
  H2 --> V2[(租户B 卷)]
  H1 --> EG[出口代理<br/>密钥注入·域名白名单]
  H2 --> EG
  EG --> LLM[Provider API]
```

三条结构性决策（与参考对话一致，并给出行业佐证）：



1. **host 是有状态数据面，绝不跑多 worker**。会话表、深度 1 队列、审批 future、SSE 订阅全在进程内存（`HostSession`），gunicorn 多 worker 不共享状态，必然错乱。并发单位是「租户进程」，不是「worker」。

2. **控制面无状态、可水平扩展**。账号、归属、配额、审计进 PG；路由缓存、ticket、限流进 Redis。控制面副本之间不共享内存状态。

3. **每会话 / 每租户一个隔离执行环境是行业已验证形态**：OpenHands 企业版 = Keycloak（IdP）+ PostgreSQL + Redis + LiteLLM 代理 + Runtime API（温池管理）+ 每活跃会话一个沙箱 pod，agent 在沙箱内跑、事件流回传；Codex cloud = K8s 编排的 ephemeral 容器；Claude Code web = 每会话隔离 VM/gVisor 沙箱；Jules = 每任务 GCP VM；Manus = 每任务完整 VM。mini 的「每租户一个 host 进程 + 容器 /microVM 边界」是同一形态的轻量实现。

### 3.2 组件清单与职责



| 组件       | 选型                                             | 职责                                                                                | 状态要求         |
| -------- | ---------------------------------------------- | --------------------------------------------------------------------------------- | ------------ |
| 边缘反代     | nginx/caddy（现有部署文档形态 A 延续）                     | TLS、静态 UI 缓存、SSE 不缓冲（`proxy_buffering off`）                                       | 无状态          |
| 控制面 API  | FastAPI + uvicorn（gunicorn 仅作进程管理，ASGI worker） | OIDC 登录、token→短时效 ticket、租户路由、HTTP+SSE 流式反代、按 user 限流 / 配额、审计写入                   | 无状态，多副本      |
| 租户调度器    | 控制面内模块起步，规模后独立 worker                          | host 进程 spawn / 健康检查 /idle TTL 回收 / 温池预热、容量水位、故障标记                                | 状态进 PG/Redis |
| 数据面 host | **现有&#x20;**`minihns host`**，零重写**             | 会话 / 队列 / 审批 / SSE / 日志 / 工具；每租户独立 `MINIHNS_HOME`、`--workspace`、`session_dir`、env | 有状态，一租户一进程   |
| 关系存储     | PostgreSQL                                     | 账号、会话归属（session\_id→tenant）、配额账本、审计索引、路由真源                                        | 共享           |
| 缓存 / 协调  | Redis                                          | 路由缓存、ticket 撤销、限流计数、调度锁                                                           | 共享           |
| 文件存储     | 每租户卷 / 目录（规模后对象存储冷归档）                          | JSONL 日志 + workspace；日志是唯一真源不变                                                    | 按租户隔离        |
| 出口代理     | 自建轻量代理或 microsandbox 网络层注入                     | provider 密钥在代理侧注入、域名白名单、按租户计量                                                     | 无状态可扩        |
| 可观测      | OTel（E1 已有 `export_otel.py` 先例）+ Prometheus    | SSE 连接数、队列深度、provider 延迟、日志追加速率、进程水位                                              | —            |

**为什么控制面选 FastAPI 而不是继续 aiohttp**：不是性能，是生态 ——OIDC / 表单 / 管理端点 / Pydantic 校验在 FastAPI 侧现成；host 协议契约（路径、错误信封、SSE、Bearer）不变，控制面只是适配器。这属于新增运行时依赖，按仓库纪律须 ADR + 人裁（参考对话已预判此点）。host 侧**不迁移**，aiohttp 选型不动。

**SSE 反代三条硬规则**：流式转发不缓冲；客户端断连立即取消上游连接（host 侧已有慢读者 / 断连回收）；反代层按 user 设连接上限（host 的全局 8 / 每会话 4 上限保留为租户内兜底）。

### 3.3 多进程并发模型（细到执行单元）



```mermaid
flowchart LR
  subgraph CP[控制面 · N 副本 · 无状态]
    W1[uvicorn worker 1<br/>asyncio] 
    W2[uvicorn worker 2<br/>asyncio]
  end
  subgraph TA[租户A 边界 · 容器/microVM]
    HA[host 进程 · 单 asyncio 循环]
    HA --> S1[会话1 turn task]
    HA --> S2[会话2 turn task]
    S1 --> BG1[bash 子进程组<br/>bwrap/Seatbelt 包装]
    S1 --> SUB1[子代理 · 进程内 task<br/>depth≤1]
  end
  W1 -->|粘性路由 session→tenant| HA
  W2 -->|同租户同进程| HA
```



* **三级并发**：控制面 worker（无状态协程，可任意扩）→ 租户 host 进程（单循环，`MAX_SESSIONS=4` 活跃会话，每会话同一时刻 1 个 turn task + 深度 1 队列 + 进程内子代理）→ 工具子进程（独立进程组，OS 写拒绝包装）。

* **粘性路由**：`session_id → tenant → host endpoint` 映射持久化在 PG、缓存在 Redis；同一会话的所有请求（含审批回传、SSE）必须落到同一进程 —— 审批 future 与队列都在那里。ticket 绑定 user + session（审批再加 tool\_call\_id），杜绝跨租户代答。

* **故障转移**：host 崩溃 → 调度器标记不健康 → 新请求路由到重新装配的进程。**前提是跨重启 resume 已实现（D2）**：从 JSONL 日志恢复会话上下文，SSE 客户端带游标重连补帧。日志是唯一真源（不变量 A）使这件事天然可行 —— 这是 mini 架构相对内存态竞品的优势。

* **容量估算（假设值，须压测校准）**：单 host 进程受 GIL 限制约吃满 1 核，但负载以 provider I/O 等待为主，4 活跃会话通常远低于 1 核；8 vCPU 机器预留控制面 / 系统后可跑 6–8 个租户进程；100 活跃租户 ≈ 12–16 台 8 核机器或等价 k8s 配额。SSE 侧：控制面每连接一协程可撑数千；host 侧 20ms 轮询在每进程 ≤8 连接时无感，若未来放大连接数应改事件驱动（§3.4）。

* **无人值守与配额**：每租户进程天然形成资源配额边界（cgroup / 容器限额）；会话级 `max_steps`/window/reserve 已有；控制面再加租户级「日 token 预算、并发会话数、存储配额」账本。

### 3.4 性能瓶颈分析与扩容方式



| # | 瓶颈                           | 证据 / 机理                                           | 缓解（不改语义）                                                                                 | 扩容方式                         |
| - | ---------------------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------- | ---------------------------- |
| 1 | **Provider 延迟与限流**（真实吞吐天花板）  | 每轮多次模型调用，流式长连接；OpenRouter 429                     | 控制面出口代理按 key 并发池 + 排队 + 多 key 轮换；重试语义遵守「产生 chunk 后不重试」（P3）                               | 加 key / 加 provider 配额，与进程数无关 |
| 2 | GIL 单核                       | 单进程 Python 字节码串行                                  | 不做线程池幻想；CPU 热点走 §4 热路径优化                                                                 | **进程级横向**：每租户一进程，加机器即加容量     |
| 3 | 全量日志读                        | `read_events` 全量解析；SSE 双读；启动全量索引扫描；P3 后体积 ×10–100 | 字节偏移索引 /sqlite sidecar；snapshot 缓存（key 带内容指纹，L-076 教训）；索引懒扫描 / 增量维护                      | 读路径分离：只读回放走副本 / 对象存储，不占 host |
| 4 | 每事件 open/close 追加            | `writer.py:91`；chunk 逐条落盘写放大                      | 持久句柄 + 组提交 / 批量 flush（durability 取舍须 ADR）；chunk 打包（DSH `tool-call-chunks` 同构，现 deferred） | 日志卷独立 NVMe；冷日志归档对象存储         |
| 5 | SSE 20ms 轮询 + 每连接 backlog 全读 | `cli/host.py:88`；连接建立即全量读                         | 事件驱动 notify 替代轮询；backlog 用偏移索引只读增量                                                       | 控制面承接连接扇出；host 侧连接上限保留       |
| 6 | 磁盘容量与 IOPS                   | JSONL 只追加 + chunk 放大                              | 每租户存储配额；压缩归档；保留策略（P3 人裁项 3 的后续）                                                          | 分布式存储 / 对象存储                 |
| 7 | 控制面反代 SSE                    | 缓冲会毁流式；断连不取消会泄漏上游                                 | `proxy_buffering off`；断连取消；按 user 连接上限                                                   | 控制面无状态多副本                    |
| 8 | 内存                           | 每会话上下文 + fold 缓存驻留                                | 进程内 LRU（内容指纹 key）；idle 会话落盘回收                                                            | 每租户进程上限 + idle TTL 回收 + 温池   |

**扩容阶梯**：单机多进程（systemd/Docker）→ 多机 + 调度器（k8s）→ 温池 + 快照恢复（OpenHands warm runtimes、E2B pause/fork 先例：预热环境把冷启动从秒级压到百毫秒级）→ 读写分离（历史回放不打扰活会话）。每一级都不需要改内核语义，只需要 §2.2 的跨重启装配与只读端点先落地。

### 3.5 沙箱：每个 agent 子进程要不要独立沙箱？

**结论：隔离单位是「租户 / 工作区」，不是「每条 bash 调用」。** 现有 m15b 是 per-bash 的写拒绝包装，它保护的是「宿主文件不被模型误写」，不是「租户之间互不侵犯」。两个关键事实：



* `write`/`edit` 工具与 host 进程本身**不在 bwrap 包装内**（m15b 只包 bash），只受路径围栏约束；租户边界必须覆盖整个 host 进程，而不是只包工具子进程。

* 文件隔离与网络隔离**缺一不可**：没有网络隔离，被注入的 agent 可以外泄 SSH key；没有文件隔离，恶意进程可绕过沙箱取得网络（Anthropic 沙箱工程文明确此点）。现有 Seatbelt/bwrap 配置只有写拒绝单轴，无网络轴。

**三级方案**：



| 级别 | 场景         | 边界                                                                                      | 现状差距                        |
| -- | ---------- | --------------------------------------------------------------------------------------- | --------------------------- |
| T0 | 单用户远程（v1）  | loopback / 反代 + token + per-bash 写拒绝                                                    | **已满足**，维持                  |
| T1 | 可信团队多用户    | **每租户容器**（Docker/Podman）装整个 host 进程 + 独立 UID/HOME/ 卷 + env 清理 + 现有 bwrap 内层 + cgroup 配额 | 需容器化 + ADR-0046 清理 + 每租户参数化 |
| T2 | 不可信内容 / 公网 | **microVM per 会话 / 租户**（独立内核）或 gVisor；密钥经出口代理注入，不进沙箱                                    | 需调度器对接沙箱运行时                 |

**主流佐证**：Claude Code web = gVisor 沙箱 + 隔离 VM + git 代理（scoped credential，真 token 永不进沙箱）+ 网络白名单代理；Codex cloud = 两阶段网络（setup 联网装依赖、agent 阶段默认断网，secrets 只在 setup 存在）+ K8s ephemeral 容器；Codex 本地 = macOS Seatbelt / Linux Landlock+seccomp + 网络代理 crate；Jules/Manus = 每任务完整 VM；OpenHands = 每会话 Docker pod。**没有任何一家把「每条命令一个沙箱」当租户边界**—— 命令级包装是内层，租户 / 会话级环境才是外层。

**轻量开源沙箱选型**（已有 bwrap 不满足 T1/T2，推荐如下）：



| 方案                        | 隔离级别                    | 启动                     | 依赖 / 许可                                           | 适配 mini 的位置                                                           |
| ------------------------- | ----------------------- | ---------------------- | ------------------------------------------------- | --------------------------------------------------------------------- |
| bubblewrap（已用）            | namespace + 写拒绝         | 毫秒                     | Linux，GPL                                         | T1 内层，保留                                                              |
| Docker/Podman 每租户容器       | 共享内核 + namespace/cgroup | 数百毫秒                   | Linux，Apache-2.0                                  | **T1 首选边界**（OpenHands 同构），运维最省                                        |
| gVisor（runsc）             | 用户态内核，syscall 拦截        | 毫秒                     | Linux，Apache-2.0，无需 KVM                           | T1.5/T2；I/O 与 syscall 开销显著，Docker-in-sandbox 不支持（实测），bash 重 I/O 场景需评估 |
| **microsandbox**（libkrun） | 独立内核 microVM            | <200ms，无 daemon 无 root | Linux KVM / macOS Hypervisor.framework，Apache-2.0 | **T2 轻量自托管首选**；网络层密钥注入（guest 只见占位符）直接解决 ADR-0046；项目较新需评估              |
| E2B / E2B Embed           | Firecracker microVM     | 快照启动，容器级速度             | Linux x86-64 + KVM，Apache-2.0                     | T2 成熟选项；pause/fork 快照契合会话恢复与温池；单机 Embed 可自托管                          |
| Daytona                   | 容器（默认）+ VM 选项           | <90ms                  | AGPL-3.0                                          | T1/T2 备选；snapshot/fork 好，注意 AGPL 传染                                   |
| Kata Containers           | 独立内核 VM                 | 150–300ms              | KVM，Apache-2.0                                    | 比 Firecracker 重，非首选                                                   |
| nsjail / Landlock+seccomp | 进程级加固                   | 毫秒                     | Linux                                             | T1 内层替代（Codex Linux 同构）                                               |

**推荐组合**：T1 = 每租户 Docker 容器（host 进程整体在内）+ 保留 bwrap 内层 + env 清理 + cgroup 配额；T2 = microsandbox（自托管轻）或 E2B Embed（要快照 /fork/ 成熟度），调度器统一沙箱 API。**密钥治理**无论哪级都走出口代理注入（microsandbox 网络层注入 / Codex network-proxy / Claude git proxy 同构），把「密钥对 bash 可见」从根上消掉，而不是只靠 env scrub。

### 3.6 多用户硬前置工作清单（启动时的执行顺序）



1. **跨重启 resume + 只读 events 端点**（D2；同时是故障转移前置）。

2. **协议冻结 + capabilities 暴露**（壳与多用户共同依赖的稳定契约）。

3. **env 清理（ADR-0046）+ 每租户 HOME/workspace/session\_dir 参数化验证**（host 已有固定工作区与 session\_dir 参数，缺口小，须补判据）。

4. **控制面 MVP**：OIDC 登录、会话归属表、ticket 签发 / 撤销、粘性路由反代（含 SSE 流式）、按 user 限流。新增 FastAPI 依赖须 ADR + 人裁。

5. **租户调度器**：进程生命周期、健康检查、idle 回收、容量水位；先 systemd/Docker，规模后 k8s。

6. **配额 / 审计 / 管理端**：租户 token 预算、并发与存储配额、控制面审计日志（host 事件日志已是会话级审计）。

7. **T1 容器化 + 出口代理密钥注入**；T2 仅在引入不可信内容 / 公网时启动。

每一项对应仓库纪律：单独立 change、propose → 对齐复核 → 人审 → apply → 三半验收；涉及选型变更（FastAPI、容器运行时、日志组提交）一律 ADR。



***

## 4. 是否需要重构为 Rust？

**结论：不需要 —— 至少现在不需要，且「生产级部署」本身不构成理由。**

**论据一：负载性质。** harness 内核是 I/O 编排器：provider HTTP 流式等待、子进程管理、文件追加、JSON 解析。CPU 占比低，延迟预算被 provider 主导（真实端点首 token 实测 2.3–11.7s，见 CURRENT）。Python asyncio 单进程承载 4 活跃会话的 I/O 绰绰有余；换语言不改变 provider 延迟，也不改变磁盘物理。

**论据二：行业证据双向。** Codex CLI 的 Rust 重写四大动机是**零依赖安装、原生沙箱绑定（Seatbelt/Landlock）、无 GC、跨语言 wire protocol**—— 主要服务 CLI 分发与 OS 沙箱集成，不是服务端吞吐；Claude Code 至今 TypeScript；DSH 是 TypeScript/Node；OpenHands 用 Python 跑企业级多用户生产。语言不是生产级的分水岭，**架构（隔离、状态外置、水平扩展）才是**。OpenAI 把某高 QPS 在线服务从 Python 重写为 Rust 获得 6× CPU / 15× 内存效率，那是**每秒千万级短请求**场景，与长会话、I/O 密集、每进程 4 会话的 harness 负载不同质，不能直接类比。

**论据三：架构已化解 GIL。** 本方案的并发单位是租户进程，单进程单核限制被多进程天然绕开；Rust 的进程内真并行优势在「每租户一进程」模型下兑现不了。

**论据四：成本与纪律。** src 约 15.5k 行 + 1387 条测试 + 32 份规格 + TDD / 变异 / 三半验收文化全部要重建；单人开发，机会成本远超收益；且推翻已定选型须 ADR + 人裁（AGENTS.md 技术选型节）。

**何时重议（触发条件，写进 ADR 备忘）**：



* py-spy 火焰图证明 CPU-bound（JSON 解析 /fold 占 >50%）且索引 / 缓存 / 组提交优化后仍不达标；

* 单进程需要 >16 活跃会话且因部署约束无法拆进程；

* 需要向最终用户分发单二进制 CLI（那是 Codex 的动机，不是服务端动机）。

**中间路径（推荐先做）**：热路径优化 —— 日志字节偏移索引、snapshot 内容指纹缓存、持久句柄 + 组提交、orjson/uvloop（新增依赖须裁）；仍不足时把**只读回放 / 索引服务**下沉为 Rust/Go sidecar（边界小、日志格式是稳定契约），内核保持 Python。先建压测基线（k6/locust 打 host + py-spy 采样），让数据决定，而不是让语言偏好决定。



***

## 5. 落地路线与人裁项



```mermaid
flowchart LR
  P0[阶段0 壳前收口<br/>P3收尾四项<br/>PRD修D1-D3<br/>跨重启resume/只读events<br/>capabilities暴露→协议冻结] --> P1[阶段1 壳S0-S3<br/>按PRD验收<br/>通知/移动审批P1.5候选]
  P1 --> P2[阶段2 多用户启动<br/>须人重新裁决D2<br/>控制面MVP+T1容器化<br/>env清理+配额审计]
  P2 --> P3[阶段3 规模化<br/>调度器温池·读写分离<br/>T2 microVM触发式<br/>压测驱动热路径优化]
```

**阶段 0（现在）**：P3 收尾四项（真实端点 / UAT / 变异 / 归档）→ 协议冻结；PRD 必修三项（D1 双轴、D2 回看闭环、D3 旧文案）；跨重启 resume / 只读 events 与 capabilities 暴露各立 change。壳 S0 可与协议冻结并行（reducer 单点收敛已缓解漂移）。

**阶段 1**：按 PRD S0–S3 推进；D4–D9 随对应 S 修订；通知与移动审批作为 P1.5 候选由人裁。

**阶段 2/3**：仅在人重新裁决多用户后启动，按 §3.6 顺序；Rust 问题按 §4 触发条件重议。

**需要人裁的决策清单**：



| # | 决策                | 选项与建议                                                                 |
| - | ----------------- | --------------------------------------------------------------------- |
| 1 | P3 收尾与体积治理        | 人裁已按提案落定（ADR-0058 取代 0032）；剩真实端点 / UAT / 变异 / 归档；体积代价用 §3.4 索引 / 打包缓解 |
| 2 | D2 缺口升 A 账        | 建议升；否则 S4 验收与远程定位不成立                                                  |
| 3 | 围栏双轴 UI 形态        | 两控件 vs 具名预设；建议预设（DSH 同构）+ 高级展开两轴                                      |
| 4 | 通知 / 移动审批进 P1.5   | 建议进；远程定位的刚需                                                           |
| 5 | 控制面 FastAPI 新依赖   | 多用户启动时裁；host 不迁移                                                      |
| 6 | T1 容器运行时与 T2 沙箱选型 | Docker + bwrap 内层；T2 microsandbox vs E2B Embed 压测后定                   |
| 7 | 日志组提交 / 持久句柄      | durability 取舍，须 ADR                                                   |
| 8 | Rust sidecar      | 仅压测触发后议                                                               |



***

## 附录 A：外部一手来源



| 编号  | 来源                                                                                                                                                                                                                                                                                                                                                                                                                | 用于                                                           |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| S1  | OpenHands Enterprise Architecture — [https://docs.openhands.dev/enterprise/architecture](https://docs.openhands.dev/enterprise/architecture)                                                                                                                                                                                                                                                                      | 控制面 / 数据面分离、Keycloak/PG/Redis/LiteLLM、Runtime API 温池、每会话 pod |
| S2  | OpenHands Runtime Architecture — [https://docs.openhands.dev/openhands/usage/architecture/runtime](https://docs.openhands.dev/openhands/usage/architecture/runtime) ；论文 [https://arxiv.org/html/2407.16741](https://arxiv.org/html/2407.16741)                                                                                                                                                                    | 每会话 Docker 沙箱 + 容器内 action execution server                  |
| S3  | GPT-5.3-Codex System Card — [http://www.shturl.cc/879364b1c0c79e5f673f51399b189834](http://www.shturl.cc/879364b1c0c79e5f673f51399b189834)                                                                                                                                                                                                                                                                        | 云容器默认断网、本地 Seatbelt/Landlock+seccomp                         |
| S4  | Inside the Codex sandbox — [http://www.shturl.cc/0492bf9bea479f601e6b51e99691faca](http://www.shturl.cc/0492bf9bea479f601e6b51e99691faca)                                                                                                                                                                                                                                                                         | 网络代理 crate、域名规则、审批联动                                         |
| S5  | Codex Agent approvals & security — [http://www.shturl.cc/15209b8312b360c3fd184a16d8b3eb52](http://www.shturl.cc/15209b8312b360c3fd184a16d8b3eb52)                                                                                                                                                                                                                                                                 | 两阶段运行时（setup 联网 /agent 离线、secrets 仅 setup）                   |
| S6  | Codex Security Whitepaper — [https://d2xo500swnpgl1.cloudfront.net/slide-upload/oaiacademy/Codex-Security-Whitepaper-a9d6a446-3e82-4783-8c2f-3a15287f70d1-1778256939604.pdf](https://d2xo500swnpgl1.cloudfront.net/slide-upload/oaiacademy/Codex-Security-Whitepaper-a9d6a446-3e82-4783-8c2f-3a15287f70d1-1778256939604.pdf)                                                                                      | K8s CaaS、ephemeral 容器、orchestrator→executor 流                |
| S7  | Anthropic sandboxing 工程文 — [https://www.anthropic.com/engineering/claude-code-sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)                                                                                                                                                                                                                                                           | 文件 + 网络双隔离、gVisor 沙箱、git proxy scoped credential             |
| S8  | Claude Code on the web 文档 — [https://docs.anthropic.com/en/docs/claude-code/claude-code-on-the-web](https://docs.anthropic.com/en/docs/claude-code/claude-code-on-the-web)                                                                                                                                                                                                                                        | 每会话隔离 VM、网络白名单、凭据不进沙箱                                        |
| S9  | Jules 发布文 — [https://blog.google/technology/google-labs/jules/](https://blog.google/technology/google-labs/jules/)                                                                                                                                                                                                                                                                                                | 云 VM、计划审批、并行任务、浏览器通知、audio changelog                         |
| S10 | Manus Wide Research — [https://manus.im/blog/manus-wide-research-solve-context-problem](https://manus.im/blog/manus-wide-research-solve-context-problem)                                                                                                                                                                                                                                                          | 每子代理完整 VM、主控协调、并行扇出                                          |
| S11 | E2B Embed — [https://e2b.dev/enterprise.md](https://e2b.dev/enterprise.md) ；[https://e2b.dev/resources/introducing-e2b-embed](https://e2b.dev/resources/introducing-e2b-embed)                                                                                                                                                                                                                                    | Firecracker、Apache-2.0 单机自托管、pause/fork、egress 密钥注入          |
| S12 | microsandbox — [https://microsandbox.dev/platform/local](https://microsandbox.dev/platform/local) ；[https://tekai.dev/catalog/microsandbox](https://tekai.dev/catalog/microsandbox)                                                                                                                                                                                                                               | libkrun、<200ms、无 daemon、网络层密钥注入、macOS Hypervisor.framework   |
| S13 | Daytona — [https://www.daytona.io/docs/en/sandboxes/](https://www.daytona.io/docs/en/sandboxes/) ；[https://rywalker.com/research/daytona](https://rywalker.com/research/daytona)                                                                                                                                                                                                                                  | <90ms、容器默认 + VM 选项、AGPL-3.0、snapshot/fork                    |
| S14 | gVisor/Kata/Firecracker 对比 — [https://northflank.com/blog/kata-containers-vs-gvisor](https://northflank.com/blog/kata-containers-vs-gvisor) ；[https://www.digitalocean.com/community/tutorials/agent\_isolation\_boundaries](https://www.digitalocean.com/community/tutorials/agent_isolation_boundaries) ；[https://dl.acm.org/doi/10.1007/S10586-021-03517-8](https://dl.acm.org/doi/10.1007/S10586-021-03517-8) | 隔离级别、启动时间、I/O 开销、Docker-in-sandbox 限制                        |
| S15 | Codex Rust 重写 — [https://www.36kr.com/p/3322004396468741](https://www.36kr.com/p/3322004396468741) ；[https://codex.danielvaughan.com/2026/03/28/codex-rs-rust-rewrite-architecture/](https://codex.danielvaughan.com/2026/03/28/codex-rs-rust-rewrite-architecture/)                                                                                                                                              | 四大动机（分发 / 沙箱绑定 / 无 GC/wire protocol）                         |
| S16 | OpenAI 在线服务 Python→Rust — [http://www.shturl.cc/fe62914c2b9e509f05515a967a8c6168](http://www.shturl.cc/fe62914c2b9e509f05515a967a8c6168)                                                                                                                                                                                                                                                                          | 6× CPU / 15× 内存（高 QPS 短请求场景，负载不同质）                           |

## 附录 B：仓库证据索引



| 事实                         | 位置                                                                                         |
| -------------------------- | ------------------------------------------------------------------------------------------ |
| 围栏双轴取值                     | `src/mini_harness/loop/settings.py:19-25`；`session/assembly.py:276-277`                    |
| 请求体字段（sandbox/approval 独立） | `src/mini_harness/cli/host.py:214-228`                                                     |
| 队列深度 1                     | `src/mini_harness/session/host.py:519-533`                                                 |
| 审批超时 300s → UNAVAILABLE    | `src/mini_harness/session/host.py:55-56, 419-436`                                          |
| resume 仅同进程                | `src/mini_harness/session/host.py:654-665`；`docs/reference/storage-resume-and-cache.md:22` |
| /events 仅活句柄               | `src/mini_harness/cli/host.py:716-720`                                                     |
| 全量日志读                      | `src/mini_harness/events/reader.py:51`；`cli/host.py:743, 767`                              |
| 每事件 open/close 追加          | `src/mini_harness/events/writer.py:91`                                                     |
| 启动索引全量扫描                   | `src/mini_harness/session/host.py:143-170`                                                 |
| SSE 20ms 轮询、连接上限、慢读者       | `src/mini_harness/cli/host.py:73-91, 724-728`                                              |
| 远程安全基线 / 限流按 peer          | `docs/host-remote-deployment.md`；ADR-0057                                                  |
| env 未清理 / 逃逸后代 /bash 绕 CAS | `docs/CURRENT.md` 开放缺口；ADR-0046/0045/0048                                                  |
| P3 体积与重试边界                 | `openspec/changes/durable-stream-chunks/proposal.md` 人裁项 1/3                               |
| 威胁模型分层                     | `docs/reference/host-security-threat-model.md`                                             |



***

*本报告为分析件：不修改任何规格与代码；所有「修法 / 建议」落地时按 AGENTS.md 流程单独立 change，涉及选型与不变量变更一律 ADR + 人裁。*