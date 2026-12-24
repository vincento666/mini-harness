# 通过 ACP 接入外部 harness agent 作为团队一等成员 —— 最小 MVP 路线图

> 状态：立项输入文档（v2，含跨机器/远程前提与复核补漏）
> 日期：2026-12-24
> 适用对象：mini-harness Agent Team（以 exp 分支团队设计为底座，main 为协议与不变量基线）
> 本文档的作用：给后续立项与实现会话一份可直接拆 change / 写 ADR / 写验收判据的完整路线图；不替代 ADR，文中的「决策锚点」需要在 M0 由人裁决后落成 ADR。

---

## 0. 结论摘要

- **MVP 一句话**：让 Lead 能通过 `team_spawn` 创建一个由外部 ACP 进程承载的成员（Claude Code / Codex / Gemini CLI 等），它在 roster 里有名字、状态、可被 `send_message`、可被 `interrupt_agent`、结束交同一形状回执；**只读、单实例、不跨重启、protocol 1 加法**。
- **核心架构决策**：给成员加一条 **backend 轴**（`LocalDriver` / `AcpDriver`），而不是改团队语义；外部成员在日志里是一条 **代理会话**（proxy session），由驱动单写，复用三态推导 / roster / 壳投影 / replay。
- **为远程留口**：`AcpClient` 只依赖 `AcpTransport`（收发 JSON-RPC 消息的抽象），子进程与 stdio 属于 transport；MVP 只实现 `stdio`，其他 transport 显式报 `ACP_UNAVAILABLE`。未来 SSH 透传几乎零改动即可复用同一 stdio 实现；WebSocket / Streamable HTTP 换 transport 即可。
- **不升 protocol 2**：外部成员仍占子会话槽、仍写既有事件形状，只往 `session/start.payload` 与 roster 行加字段、用 ephemeral 帧转发流式输出。若 M0 核对发现「现有事件无法表达外部成员的终态/错误」或需要新 durable 事件，立即停下走 ADR + protocol 2。
- **权限与安全**：默认拒绝一切 ACP 权限请求、不向外部 agent 声明 client fs/terminal 能力、按 adapter 以只读/plan 模式启动、**Lead 模型永不代答权限**。
- **五条硬边界**（来自此前分析，全程不可破）：日志唯一真相源、单写者/写冲突、审批归属、预算/用量不可精确、恢复/回放不依赖外部 transcript。

---

## 1. MVP 定义

### 1.1 在范围内

| 维度 | MVP 承诺 |
|---|---|
| 成员形态 | 外部 ACP 进程承载的成员，roster 一行，名字同父唯一，`ended` 后可复用 |
| 后端 | `backend = "acp"`，transport 仅 `stdio`；preset 在配置中声明并绑定 adapter 命令与只读启动参数 |
| 能力 | 只读任务（评审、分析、查资料、回答）；`team_spawn` / `send_message` / `wait_agent` / `interrupt_agent` 全通；回执沿用现有八键形状 |
| 生命周期 | 进程存活到成员 `ended`；`ended` = 终态即回收；无定时回收器；不跨重启 |
| 协议 | protocol 1 加法：`session/start.payload` 加 `backend` / `agent_id` / `external_session_id`；roster 行加字段；ephemeral 帧转发 `session/update`；新结果词带兜底 |
| 并发限制 | 外部成员占团队 8 成员名额；单成员同一时刻只允许一个在途 prompt；另设并发外部进程上限（建议 2）、单 prompt 墙钟超时、单成员 prompt 次数上限 |
| 传输 | `AcpTransport` 抽象（send/recv/close）；MVP 只实现 `StdioTransport` |
| 权限 | `session/request_permission` 一律拒绝并记入回执；不声明 client `fs/*`、`terminal/*` 能力 |
| 日志 | 代理会话只落：`session/start`、投出的 prompt（`user/message`）、最终回复/回执、终态；`session/update` 不落 durable |

### 1.2 明确范围外（MVP 不做）

- 写类外部成员（改文件、执行写命令）、worktree 隔离、文件锁/写作用域租约
- durable 角色实体、任务账本、跨重启恢复、跨重启 claim
- 外部 transcript 镜像进我们日志、「回放外部成员全过程」
- 多实例池 / 单角色多实例 / 按需扩缩
- MCP 注入（`session/new` 的 `mcpServers` 保持空）
- ACP `authenticate` 流程、真人审批外部权限、远端 host 注册表与认证
- 非 stdio transport 的实现（只留接口与显式拒绝）
- mini 自己暴露 ACP server（成为别人的成员）

---

## 2. 现状基线（事实，带证据等级）

### 2.1 exp 团队设计（来自其他 agent 复核摘录，本地仓库无 exp 源码）

- Team = Lead 根会话 + 命名子会话，同一 `AgentSession` 底座；不建 `TeamSession` / `TeamLoop`；启用 Team 后顶层根会话即 Lead。
- 身份是 `session_id`；寻址只有 name（同 roster）/ `session_id`；`ended` 后同名可复用，跨根同名互不影响。
- `MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8`；roster 强制不重建、纯内存；三态（running / idle / ended）由日志推导；roster 聚成 N 行。
- `team_spawn` 只认编译好的 preset 白名单，未知 preset 返回 `invalid_args`；没有 `TeamPresetCatalog`。
- `send_message` 在轮边界取一条投递；`AgentMember.role` 只有 lead/member 两值。
- 预算每会话一份；SSE 全局 8 条上限（`MAX_STREAMS = 8`，超限 429 `TOO_MANY_STREAMS`）；子会话快照 status 写死 running（已知缺陷）。
- 冻结 `protocol = 1`、28 事件、39 工具词、回执八键。

### 2.2 main 协议与工程基线

- 加法兼容保持 protocol 1：新端点、ephemeral 帧、既有 payload 加字段、带兜底的新结果词均可；**新 durable 事件类型或改字段语义必须 protocol 2 + 新 ADR + 壳 fail-loud**。
- `features = ["delta", "chunks"]`；已有 `process-containment`（进程组/清理）、`EventQueue`、`GET /sessions/{id}/team` 规格。
- 仓库中无任何 ACP 实现；ACP 只出现在对 DSH 的调研文档里。`docs/reference/subagent-delegation.md:85` 记录 DSH 有 ACP / Codex app-server / Claude Code SDK / DSH SDK 四类进程外后端，mini 只有进程内 spawn。
- 工程纪律：`uv` / `mypy --strict` / `ruff` / `pytest-asyncio`；测试只写在七个 seam 上；里程碑收尾要跑真实端点、UAT、变异一轮、Learning Gate；流程文档受一进一出约束。

### 2.3 ACP 事实（来源见 §12）

- ACP 是 JSON-RPC 2.0，不用 batch；消息分 request/response/notification 两类<RichMediaReference>["https://agentclientprotocol.com/protocol/v2/overview"]</RichMediaReference>。
- **传输**：stdio 是标准绑定——客户端 spawn agent 子进程，agent 从 stdin 读、往 stdout 写，每条消息一行换行分隔；stderr 可做日志<RichMediaReference>["https://agentclientprotocol.com/protocol/v2/transports"]</RichMediaReference>。协议本身不绑死 stdio：Rust SDK 把字节流包装成可替换的 transport 层<RichMediaReference>["https://agentclientprotocol.github.io/rust-sdk/print.html"]</RichMediaReference>；Python SDK 有 Streamable HTTP / WebSocket transport<RichMediaReference>["https://agentclientprotocol.github.io/python-sdk/web-transport/"]</RichMediaReference>；社区有 `acpremote` 把 stdio agent 搬到 WebSocket 再镜像回本地 stdio<RichMediaReference>["https://pypi.org/project/acpremote/"]</RichMediaReference>。
- **会话流程**：`initialize`（协商协议版本与能力）→ `session/new`（或 load / resume）→ `session/prompt`（同 session 一般一次只允许一个在途）→ 服务端 `session/update` 流与权限请求 → `session/cancel` → idle 状态<RichMediaReference>["https://www.npmjs.com/package/@deepseek-ai/dsh-acp"]</RichMediaReference>。
- **权限请求**：`session/request_permission` 是每个客户端必须支持的方法；agent 给出带选项 ID、label、kind（`allow_once` / `allow_always` / `reject_once` / `reject_always`）的选项列表，客户端回答 `selected` + 选项 ID，或 `cancelled`<RichMediaReference>["https://safeguard.sh/resources/blog/agent-client-protocol-explained-how-editors-talk-to-coding-agents-and-how-to-secure-it"]</RichMediaReference>。
- **生态**：Claude Code（`claude-agent-acp`）、Codex（`codex-acp`）有官方 adapter；Gemini CLI、Cursor、OpenCode 原生支持；`acp-adapter` 可给没有 ACP 的 agent 套壳<RichMediaReference>["https://www.agentrq.com/blog/which-coding-agents-support-acp-agent-client-protocol"]</RichMediaReference>。WorkBuddy 是否支持 ACP 无证据。
- DSH 的 `@deepseek-ai/dsh-acp` 作为 ACP server：`session/new` 要求绝对 cwd，`mcpServers` / `additionalDirectories` 非空拒绝；`session/prompt` 同 session 一次在途、等整体 idle；取消或销毁返回 `cancelled`；`session/cancel` 只取消目标 agent。

---

## 3. 目标架构（最小形状）

### 3.1 分层

```
Team 工具面（语义不变：team_spawn / send_message / wait_agent / interrupt_agent / list_agents）
        │
   MemberBackend SPI（新，5 方法）
   ├── LocalDriver   → 现有 AgentSession（子会话 + turn loop）
   └── AcpDriver     → 外部 ACP agent 进程
                         │
                    AcpClient（纯协议状态机：JSON-RPC 报文 ↔ 会话语义）
                         │
                    AcpTransport（新 seam）
                    └── StdioTransport（MVP 唯一实现：spawn + 管道 + 进程组收尸）
                    └── 未来：SshStdioTransport / WsTransport / HttpTransport（MVP 只留接口与显式拒绝）
```

**关键点**：`AcpClient` 里不出现 `subprocess`、`Popen`、`killpg`、`sys.stdin`；这些只出现在 transport / launcher。这既是将来支持跨机器远程调用的前提，也便于用假 ACP 对端做测试（`AcpTransport` 可注入内存双工管道）。

### 3.2 代理会话（proxy session）

- 一个外部成员 = 一条子会话日志（新 `session_id`、父为 Lead），`session/start.payload` 带 `backend:"acp"`、`agent_id`、`external_session_id`、preset 名。
- 不走 turn loop、不跑 provider、不占模型预算通道；`AcpDriver` 是这条会话的**唯一写者**。
- 日志里只有：`session/start` → 每次投递的 `user/message` → 最终回复（归一到现有助手消息形状）与回执 → 终态。`session/update` 增量只转 ephemeral 帧，不落盘。
- 三态推导沿用现有日志推导：投出 prompt → running；prompt 返回（end_turn）→ idle（进程仍活、可继续投）；进程退出/cancel/失败/主动结束 → ended。**状态推导不得写状态机旁路**，仍从日志读。
- 外部 agent 的最终答复既写进代理会话，也按现有本地成员的结果回传路径投给 Lead（与 `send_message` 收件箱同一入口），保证 Lead 视角「和本地队员一样」。

### 3.3 MemberBackend SPI

```python
class MemberBackend(Protocol):
    async def spawn(self, cfg: MemberSpec) -> MemberHandle: ...      # 建成员 + 起驱动；返回 session_id
    async def prompt(self, h: MemberHandle, text: str) -> PromptOutcome: ...  # 投递一条任务，等回执
    async def cancel(self, h: MemberHandle, reason: str) -> None: ... # 取消在途 prompt（不终结成员）
    async def status(self, h: MemberHandle) -> MemberStatus: ...     # running / idle / ended(+reason)
    async def close(self, h: MemberHandle) -> None: ...              # 终态回收：kill 进程组、封存代理会话
```

`LocalDriver` 只做薄封装、委托现有逻辑，行为零回归。SPI 不暴露 ACP 概念，`AcpDriver` 内部才认识 `session/new` 之类。

### 3.4 ACP 报文 ↔ 团队语义映射表

| 团队动作 | ACP 报文 | 备注 |
|---|---|---|
| `team_spawn(preset)` | `initialize`（带 `protocolVersion`、`clientCapabilities` 里**不含** fs/terminal）→ `session/new(cwd=工作区根, mcpServers=[], additionalDirectories=[])` | 超时/失败 → `ACP_UNAVAILABLE` / `ACP_PROTOCOL_ERROR`；不提供 `fs/*`、`terminal/*` 能力 |
| `send_message(name, text)` | `session/prompt`（仅 idle 时允许） | 在途时直接返回 `AGENT_BUSY`（或既有等价词），不排队、不并发 |
| `session/update` 流 | ephemeral 帧（带 session_id 与 kind） | 不落 durable；壳只在团队面板订阅根会话流 |
| 完成一轮 | `session/prompt` 响应（`end_turn`）→ 写最终回复/回执 → idle | 回执折成现有八键 |
| `interrupt_agent(name)` | `session/cancel`（notification）→ 等 prompt 响应 `cancelled` → 短超时后强杀进程组 | 取消后成员是否仍 idle 可复用：建议可复用（cancel 只取消在途 prompt） |
| 权限请求 | `session/request_permission` → 选 `reject_once` / `reject_always`；若agent 未提供 reject 选项，回 `cancelled` | 拒绝原因写回执/日志，绝不自动 allow，Lead 模型永不代答 |
| 成员终态 | `close`：关 stdin、宽限期、kill 进程组；记终态事件 | 终态即回收，无定时回收器 |
| 外部进程退出 / 崩溃 | 读循环 EOF 或非零退出 → ended(failed) | 回执状态为失败并带原因词 |

### 3.5 传输 seam 与远程就绪（新增）

- `AcpTransport` 至少：`async send(msg: dict)`、`async recv() -> dict`、`async close()`；消息以单行 JSON 帧传递（换行不内嵌），与 ACP stdio 定界一致。
- **MVP 只实现 `StdioTransport`**：spawn 配置命令、管道、进程组、stderr 独立收集（单独文件或限长环形缓冲，不能混进 stdout）。
- 配置层加 `transport` 字段，MVP 仅接受 `"stdio"`；其他值在配置加载或 spawn 时返回显式 `ACP_UNAVAILABLE`，不半实现。
- **不声明 client fs / terminal 能力**：`clientCapabilities` 里不带它们。这既符合只读 MVP，也避免跨机器时出现「远程 agent 调我们本地读写文件」的错位。若某个 adapter 必须靠宿主 fs 才能工作，记录为 adapter 限制，不放宽能力声明。
- **未来远程形态与改动量**（写进 ADR 的「未来兼容性」一节，不立项）：
  1. SSH 透传 stdio：本地 spawn `ssh host -- agent --acp`，复用同一 `StdioTransport`，几乎零改动。
  2. WebSocket / Streamable HTTP：新增 `WsTransport` / `HttpTransport`；协议层不动；需要远端有人提供 ACP over WS/HTTP 入口。
  3. 远端常驻服务 + 会话路由：另一形态，不在本轨。
- **远程化时才会暴露、MVP 需提前写明前提的问题**：
  - **工作目录在远端**：`cwd` 语义变成远端路径；工作区边界校验（E 不变量）只对本地成立，远端要靠 host 预留目录约定，MVP 不做。
  - **生命周期不由我们完全掌控**：本地 kill 进程组对 SSH 断开后的远端进程无效；依赖远端侧包装器或协议 `session/cancel`。
  - **认证与信任**：stdio 隐含「本机进程可信」；网络化需 host 注册表 + 认证（SSH key / TLS token）+ 成员视为不可信外部进程。
  - **新失败模式**：断线、半开连接、prompt 在途断网 → 需 `ACP_DISCONNECTED` 与（未来）`session/load` 续跑；MVP 不承诺。
  - **会话归属**：session id 由远端生成并存储；代理会话里只是引用；跨重启恢复与远端持久化一起进 durable 阶段。

---

## 4. 路线图

### M0 · 定锚（1 个 ADR + 零代码，1–2 天）

产出一份 ADR（`docs/adr/NNNN-acp-external-member.md`）或三份小 ADR，写死：

1. **真相边界**：外部 transcript 不镜像；我们的日志只存「谁在什么时候被派了什么、回了什么、什么时候结束」。回放只回放到团队视角。
2. **协议**：MVP 压在 protocol 1 加法内；M0 必须逐条核对「现有 28 个事件能否表达代理会话的 start / 投递 / 最终回复 / 回执 / 终态 / 失败」；任何一步没有现成事件可表达 → 停，立 protocol 2 ADR 再继续。
3. **权限与只读**：默认拒绝一切权限请求 + 每个 adapter 的只读/plan 启动参数（不能只靠拒绝权限，有些 agent 会绕过审批自行改文件）；Lead 模型永不代答；不声明 client fs/terminal 能力。
4. **身份**：一外部成员 = 一代理会话 = roster 一行；`name` 同父唯一，沿用 `TEAM_NAME_TAKEN`。
5. **预算与上限**：单 prompt 墙钟超时、单成员 prompt 次数上限、并发外部进程上限（建议 2）；不承诺 token 精确。
6. **传输 seam 与未来远程前提**（§3.5 内容摘要）：AcpClient 不绑 stdio；MVP 只允许 `transport="stdio"`；不声明 fs/terminal。
7. **Preset / 配置校验**：ACP preset 必须显式声明在配置里，字段：`preset 名`、`backend="acp"`、`agent`、`command`、`args`、`cwd`（默认工作区根）、`env`（只列从宿主环境透传的变量名，不写密钥值）、`readonly_mode` 对应启动参数、`timeout_seconds`、`max_prompts`。`team_spawn` 只接受白名单 preset 名，绝不接受任意命令拼接。
8. **ACP 版本与能力**：MVP 针对 v1 最小子集（initialize / session/new / session/prompt / session/update / session/cancel / request_permission）；`initialize` 协商出的版本不在支持范围 → `ACP_PROTOCOL_ERROR`；登录态缺失 → `ACP_AUTH_REQUIRED`，不做交互登录。
9. **隔离与失败**：未知消息/未知帧忽略并记日志；stderr 不进日志真相源。

**M0 产出验收**：ADR 合入；一页「事件映射核对表」附在 ADR 或 change 里；三个最不确定点（事件映射、只读启动参数、adapter 能力差异）有人裁决。

### M1 · AcpDriver 闭环（subagent 层先跑，1 个 change）

不碰 Team，先给现有 `subagent` 工具挂 `backend=acp` 做 one-shot 调用，把驱动写稳。

**组件**
- `AcpTransport` 协议 + `StdioTransport`（spawn、管道、进程组收尸、stderr 单独收集、cwd 设工作区）。
- `AcpClient`：`initialize` 协商（协议版本、agentCapabilities、authMethods 存在则记 `ACP_AUTH_REQUIRED`）、`session/new`、`session/prompt`（含在途保护）、`session/update` 读取循环、`session/cancel`、权限回调（默认拒绝）、能力协商记录（loadSession / promptCapabilities / mcp）。
- `AcpDriver` 的 one-shot 路径：spawn → prompt → 等回执 → close；超时/取消/崩溃都走到显式结果词。
- 配置解析与校验（§M0 第 7 条）；启动前可用性探测（命令存在 + initialize 通过，否则 `ACP_UNAVAILABLE`）。
- 测试：假 ACP 服务端 fixture（一个讲 ACP 的 Python 脚本，可控地发 `session/update`、权限请求、取消、崩溃、假死），跑在 seam ⑥ CLI blackbox；协议状态机单测放 seam ② 工具/管线或 ⑤ Provider 接口附近（按仓库 seam 约定落位）。另有一个真实 adapter 的手工 smoke，不进 CI。

**验收**
1. 对一个只读问题拿到结构化回执，八键形状与本地 subagent 一致。
2. `session/cancel`（或超时）后进程收尾、无孤儿；崩溃返回 `ACP_DISCONNECTED` / 失败，不挂起调用方。
3. 权限请求被拒并出现在回执里；`clientCapabilities` 不含 fs/terminal。
4. 旧测试全绿、协议不变、`protocol=1` 检查通过；不改 Team 代码。

### M2 · 进 Team，成为一等成员（建议拆 2 个 change）

**M2a 内核与工具面**
- `MemberBackend` SPI 五方法落位；`LocalDriver` 薄封装现有逻辑，本地成员行为零回归。
- `team_spawn(preset)` 按 preset 的 backend 分派；本地 preset 白名单语义不变，ACP preset 走配置白名单。
- `send_message` / `interrupt_agent` / `wait_agent` 按成员行 backend 路由；新增结果词：`ACP_UNAVAILABLE`、`ACP_TIMEOUT`、`ACP_PERMISSION_DENIED`、`ACP_PROTOCOL_ERROR`、`ACP_DISCONNECTED`、`ACP_AUTH_REQUIRED`、`AGENT_BUSY`（若 exp 已有等价忙碌词则复用）。
- 代理会话写入路径：`session/start.payload` 加 `backend` / `agent_id` / `external_session_id`（加法）；回执折成八键；终态写入；roster 行加 `backend`、`agent_id`、`external_prompt_state`。
- 计数：外部成员占团队 8 成员名额；并发外部进程上限独立；`idle` 同样占额度，`ended` 后名字释放。
- `session/update` → ephemeral 帧（带 session_id/kind）；壳只从根会话的团队流收，不新开 SSE（避开 8 条流上限）。
- 宿主退出时：关 stdin → 宽限期 → kill 进程组；宿主被强杀时靠 stdin EOF 让外部 agent 退出（写进风险登记）。

**M2b 壳与体验**
- 角色面板成员卡片加 backend 徽标、外部筛选、外部 prompt 状态；流式输出复用团队流 ephemeral 帧。
- 代理会话在普通会话列表/详情页里的呈现：只读、标「外部」，不要当普通模型会话打开而崩；修掉子会话快照 status 写死 running 的缺陷（否则外部成员状态永远显示 running）。
- 旧壳忽略未知字段不崩（fail-loud 只对 protocol 不匹配）。

**验收**
1. Lead 同时带 1 个本地只读成员 + 1 个 ACP 只读成员完成一个任务，两者在 `GET /sessions/{id}/team` 与壳面板都可见、带 backend 标识。
2. 外部成员的 `send_message`/`interrupt_agent`/`wait_agent` 全通；在途时再 `send_message` 返回忙碌词；回执八键一致；`interrupt` 后成员仍可继续被派下一任务（若采用「cancel 只取消在途」口径）。
3. 权限请求全部被拒并留痕；外部进程崩溃/超时/宿主关闭均无孤儿。
4. `protocol` 仍为 1、无新 durable 事件、旧壳零回归、既有本地成员回归全绿。
5. 重启后：`list_agents` 为空，历史代理会话只读可见、不可寻址、不自动拉起外部进程。

### M3 · 硬化与后 MVP（按需立项）

- **崩溃与孤儿**：宿主异常退出后的外部进程清理策略（stdin EOF、进程组、启动时扫描遗留？）；外部 agent 支持 `session/load` 时再谈 reattach。
- **预算**：读 ACP usage 更新（若有）做参考，墙钟/次数硬上限；超限显式结果词。
- **写类外部成员**：串行 + 写作用域租约；worktree / 文件锁仍不做（对齐既有 D6 决议）。
- **远程链**：先 SSH 透传 stdio（复用 `StdioTransport`，最小改动），再 WebSocket / HTTP transport（依赖远端提供入口）、断线重连与 `ACP_DISCONNECTED` 恢复策略、远端认证与 host 允许清单；全部与 durable 角色、跨重启恢复一起设计。
- **与主路线合流**：等档 2 的 `role/created` 加 `backend` 字段，外部成员进角色队列与任务账本（protocol 2，独立 ADR）。
- **反向**：mini 自己暴露 ACP server，成为别人的成员——独立决策，不进本轨。
- **多外部成员/多实例**：受限于名额与进程上限，等角色弹性设计成熟后再放开。

---

## 5. 决策锚点（需人裁决后落 ADR）

| # | 锚点 | 建议默认 | 何时必须升级/停下 |
|---|---|---|---|
| A1 | 外部 transcript 不镜像，只存生命周期 + 收/派内容 + 回执 | 采用 | 产品要求「回放外部成员全过程」→ 新 durable 事件 → protocol 2 |
| A2 | MVP 压在 protocol 1 | 是 | M0 事件映射核对发现现有事件无法表达终态/错误/回执 → 停，protocol 2 ADR |
| A3 | 权限：默认拒绝 + adapter 只读/plan 启动 + 不声明 fs/terminal | 采用 | 要「真人批外部成员权限」→ 需宿主路由到根会话 UI，属新机制 |
| A4 | 写能力：MVP 只读 | 采用 | 放写前必须有写作用域租约与串行策略 |
| A5 | 预算：墙钟 + 次数 + 并发进程数，不做 token 精确 | 采用 | 要按 token 计费 → 依赖外部 usage 可信度，另议 |
| A6 | 外部会话 ref 存 `session/start.payload`，重启即失（同现状） | 采用 | 要跨重启恢复 → 依赖 ACP load/resume + durable 角色（protocol 2） |
| A7 | 外部成员占 8 成员名额 + 独立并发进程上限（建议 2） | 采用 | 要放开到多实例/池 → 与角色弹性一起设计 |
| A8 | ACP 版本：v1 最小子集，initialize 协商不符即 `ACP_PROTOCOL_ERROR` | 采用 | 要用 v2 `state_update`/usage 等语义逐项记录 |
| A9 | 工作目录与写：同一 checkout、只读；cwd 默认工作区根，配置可覆盖但不越界 | 采用 | 外部成员要写同一文件 → 冲突策略（当前无文件锁） |
| A10 | `send_message` 在途时拒绝（`AGENT_BUSY`）而非排队 | 采用 | 要排队 → 引入成员收件箱持久化，属 durable 阶段 |
| A11 | 认证：`ACP_AUTH_REQUIRED` 显式失败，不做交互登录 | 采用 | 要做登录 → 需要凭据管理/交互流程 |
| A12 | 失败后成员状态：崩溃 = ended（不可复用 context，名字可复用）；cancel = 保持 idle | 采用 | 要「取消后保留外部会话 resume」→ A6 同批 |
| A13 | 远程传输：MVP 只留接口，只允许 stdio | 采用 | 立项远程 → 新 ADR（SSH 透传优先） |

---

## 6. 风险登记表

| # | 风险 | 影响 | 缓解 / MVP 内的做法 |
|---|---|---|---|
| R1 | 外部进程失控/孤儿（宿主崩溃、SSH 断开、强杀） | 残留进程耗资源、改文件 | 进程组收尸 + 超时强杀 + stdin EOF 退出约定；宿主的 SIGKILL 场景列为 M3 硬化 |
| R2 | 权限逃逸 | 只读承诺失效 | 默认拒绝 + 只读启动参数双保险；不声明 fs/terminal；配置白名单禁止越过 preset 拼命令 |
| R3 | 协议漂移 / adapter 能力不一致 | 同一 preset 换个 adapter 行为不同 | initialize 协商记录能力；不支持项显式结果词；adapter 矩阵进 M1 发现任务；锁定被测版本 |
| R4 | 假预算 | 成本不可控被误认为可控 | 墙钟/次数/进程数硬上限；文档与壳写明「不精确」；usage 只作参考 |
| R5 | 日志膨胀或第二真相源 | 日志真相源被污染 | `session/update` 只走 ephemeral；stderr 单存；代理会话只落生命周期+回执 |
| R6 | 壳期待差 | 用户以为能回放/续聊外部成员 | 壳标「外部/只读/不回放」；重启后只读展示；文档明示 |
| R7 | 事件映射对不上 | 无法在 protocol 1 内落地 | M0 先核对；对不上即停走 protocol 2 ADR |
| R8 | 在途并发 | ACP 同 session 只允许一个在途 prompt，误投会协议错 | 驱动层在途锁；`send_message` 返回 `AGENT_BUSY`；`wait_agent` 阻塞等待口径写清 |
| R9 | 长任务挂死 | 调用方永久等待 | 每 prompt 墙钟超时 → `ACP_TIMEOUT` → cancel + 强杀 |
| R10 | 共享 checkout 写冲突 | 只读 MVP 不触发，但未来隐患 | ADR 写明当前无文件锁；写类能力上线前必须先有租约/串行 |
| R11 | 既有机件缺陷被外部成员放大 | 子会话快照 status 写死 running 会让外部成员状态失真 | M2b 必须一并修或至少让外部成员走正确状态源 |
| R12 | 环境/密钥泄漏到外部进程 | 外部 agent 拿到不该拿的宿主变量 | env 只透传配置白名单里的变量名；密钥不写配置文件；stderr/日志脱敏 |

---

## 7. 能力/组件取舍点

**必须保留（省不得）**
代理会话单写者 · 回执八键归一 · `interrupt` 取消 + 强杀兜底 · 权限默认拒绝且 Lead 永不代答 · 进程收尸 · backend 徽标 · `protocol` 1 · `AcpTransport` seam · 不声明 fs/terminal · preset 配置白名单。

**可以砍（MVP 不做）**
durable 角色/任务账本 · 队列 claim · 跨重启恢复 · transcript 镜像 · 多实例池 · MCP 注入 · 外部成员写文件 · 真实 token 预算 · `authenticate` 交互登录 · 非 stdio transport · 远端常驻服务 · mini 作为 ACP server。

**最容易做错的**
1. 把外部成员当「特殊工具调用」——不进 roster、壳看不见、状态不可推导。
2. 把外部 transcript 当第二真相源——与「日志唯一真源」冲突。
3. AcpClient 里写死子进程/stdio——将来远程要重写整个 driver。
4. 只靠「拒绝权限」保证只读——不限制启动模式，agent 可能自批改文件。
5. 把墙钟上限当成本可控——误导预算决策。

---

## 8. 总验收判据（MVP 结束）

1. Lead 用 `team_spawn` 起一个 ACP 只读成员；roster、`GET /sessions/{id}/team`、壳面板三处可见且带 backend 标识。
2. `send_message` 能投、`wait_agent` 能等、`interrupt_agent` 能停；在途再投返回忙碌；回执八键与本地成员一致。
3. 权限请求一律被拒并留痕；外部进程无孤儿；崩溃/超时/断连都是显式结果词。
4. `protocol` 仍为 1、无新 durable 事件、旧壳零回归、本地成员行为不变。
5. 重启后外部成员不复活：`list_agents` 空、历史代理会话只读、不拉起进程。
6. 测试：假 ACP 服务端 fixture 覆盖正常/权限请求/取消/超时/崩溃/假死六类场景，全部进 CI；真实 adapter 有一次手工 smoke 记录。

---

## 9. 与既有路线的关系

- 本路线是 **main 核心之后、durable 角色实体之前** 的一条独立支撑轨：不依赖档 2 的 durable 角色与任务账本，也不阻塞它们。
- 合流点只有一个：档 2 的 durable 角色事件（`role/created` 等）加 `backend` 字段后，ACP 成员可升级为按角色派单、队列认领、跨重启续跑；那一步天然是 protocol 2。
- 远程演进（SSH / WebSocket）与跨重启恢复、durable 角色同批评估，不提前做。

---

## 10. 待裁决的开放问题（立项评审时拍板）

1. M0 事件映射核对的结果：现有事件是否足以表达代理会话的回执/终态/失败？（若要新增 → protocol 2 提前）
2. ACP 成员 `cancel` 后是保持 idle 可复用，还是视作 ended 重开？（A12）
3. `send_message` 在途是拒绝还是单条排队？（A10）
4. 外部成员是否与本地成员共用 8 成员名额，还是单独配额？（A7）
5. 首个要支持的 adapter 选 Claude Code 还是 Codex？（影响只读启动参数与能力矩阵）
6. 壳上「外部成员」的最小展示面：只在团队面板，还是同时在普通会话列表标注？
7. 真实 adapter 的权限请求行为是否稳定到足以靠「拒绝 + 只读参数」保证不改文件——需要 M1 实测确认。

---

## 11. 参考来源

- ACP 协议总览（JSON-RPC 2.0、无 batch）：https://agentclientprotocol.com/protocol/v2/overview
- ACP 传输（stdio 规范）：https://agentclientprotocol.com/protocol/v2/transports
- ACP Rust SDK（transport 抽象 / 字节流）：https://agentclientprotocol.github.io/rust-sdk/print.html
- ACP Python SDK Web Transport：https://agentclientprotocol.github.io/python-sdk/web-transport/
- `acpremote`（stdio ↔ WebSocket 远程桥）：https://pypi.org/project/acpremote/
- DSH ACP 包说明（session 生命周期与在途约束）：https://www.npmjs.com/package/@deepseek-ai/dsh-acp
- ACP 权限请求与客户端方法（`session/request_permission` 选项语义）：https://safeguard.sh/resources/blog/agent-client-protocol-explained-how-editors-talk-to-coding-agents-and-how-to-secure-it
- 各 coding agent 的 ACP 支持情况：https://www.agentrq.com/blog/which-coding-agents-support-acp-agent-client-protocol
- 仓库内既有文档：`docs/reference/subagent-delegation.md:85`、`docs/reference/dsh-subagent-design.md:97`
> （注：部分内容由豆包 AI 生成）