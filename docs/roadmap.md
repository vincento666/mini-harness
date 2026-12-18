# 里程碑、宿主轨与评测轨

每个里程碑 = 一个 OpenSpec change（propose → 人审 → apply → `code-review` 两轴 → 四项收尾 → sync/archive → 合入 `main`）。**完成判据有三半**：mock 四道门禁 / 真实端点跑判据 / UAT 人跑；三半都过才算验收（ADR-0024、ADR-0025）。下表每行的「完成判据」是验收口径，不是内容描述。

**执行顺序（2026-10-26 修订）**

- **P0（不入里程碑）**：合 `fix-post-compaction-budget-reading`——UAT 表填完才合（ADR-0025）。
- **第二阶段**：**H1 宿主会话 API** → **H2 流式与事件回显**（2026-10-26 人裁决：优先于 M10）→ **M10 工具管线 / 并发 / 上下文经济** → **M11 存储与恢复** → **M12 委派** → **`subagent-preset`**（M12 的后续，不占 M 编号）→ **M14 技能 / 斜杠命令 / 渐进式披露** → **M14a 工作区契约** → **M14b 上下文经济与计量** → **M14c 个人助理 UX 工具（含 plan）** → **M13 目标轮次** → **M15a 进程收容** → **MEM1 基础记忆**。（2026-11-10 人裁决：**M14 与 plan 提前，goal 后置到 plan 之后**。）
- **支撑轨**：**E1 评测与观测**（并行，不阻塞里程碑）；**E2 组件接缝**（M 核心完成后、R3/G 之前；**不是壳前置**）。
- **Agent Team 轨（并行，不占 M 编号）**：[`docs/agent-team/`](agent-team/README.md) 的 Phase 0–4 只在该目录内编号，优先级与依赖见其 README 的 change 表。**现状（2026-12-18）**：Phase 0 三份 ADR（0071–0073）为草案；Phase 1.1 `subagent-live-registration` 已落地未归档（真实端点 BLOCKED、缺 DSH 对齐复核与两轴 code-review），**Phase 2 未开工**，其 DoR 要求 Phase 1 已归档。
- **服务化分支（G 轨）**：`personal-baseline-v1` 之后；G0 → G6；不属于 M 轨，也不是加壳。
- **第三阶段（加壳）**：在 H1 / H2 / M11 / M14 / MEM1 / M15a 完成、宿主协议冻结之后规划；无人值守入口条件见下。
- **壳后（可按需提前）**：**M15b 文件写拒绝**、**MEM3 离线巩固（Dreaming）**、**MEM4 会话流水检索**（均按薄记忆工具重估，待评估）。**MEM2 已归档，并被 `memory-thin-tool` 薄化取代**（2026-12-01）。M13 目标轮次排在 M14c（plan）之后，不再算壳后。

H1 / H2 是新增的宿主轨，不占用 M10–M15 的决策编号；M 编号仍是决策编号、不是执行顺序。**H2 固定优先于 M10**，不再互换：流式是壳的第一体验，先做。

**分层术语**：K（内核层）/ R（运行时层）/ S（外壳）见 `GLOSSARY.md`；M 轨不按 DSH 的 L0–L13 编号，层号只说明职责（L3 = K；L2、L4–L10 = R；L1 = Artifact；L0、L11–L13 = Meta）。

## 已完成（M1–M9）

**表态**：2026-11-24 改名后，本表已按现名回写（「回合」→ 步、「段」→ 轮），便于与新文档对照；被链接的归档 change 保持原词，读归档时按 `GLOSSARY.md` 的 `_历史_` 一行换算。

| ID | change | 落地 | 证据 |
|---|---|---|---|
| M1 ✅ | `m1-event-log-and-turn-loop` | JSONL 只追加 + 折叠 + 步循环 + mock Provider + `run` / `replay` | tag `m1`；[proposal](openspec/changes/archive/2026-10-16-m1-event-log-and-turn-loop/proposal.md) |
| M2 ✅ | `m2-file-tools-and-fences` | 五个文件工具 + 工作区边界 + 写前必读 CAS + 两轴围栏 | tag `m2`；[proposal](openspec/changes/archive/2026-10-18-m2-file-tools-and-fences/proposal.md) |
| M4 ✅ | `m4-real-provider` | OpenAI 兼容适配器 + `parallel_tool_calls` + 429/5xx 重试一次 | tag `m4`；[proposal](openspec/changes/archive/2026-10-18-m4-real-provider/proposal.md) |
| M3 ✅ | `m3-bash-concurrency-timeout` | `bash` + 只读并发 + 超时/取消 + 平台适配层 + CI 矩阵 | tag `m3`；[proposal](openspec/changes/archive/2026-10-19-m3-bash-concurrency-timeout/proposal.md) |
| M8 ✅ | `m8-runtime-semantics-alignment` | 步级取消 + 结果在产生时落盘 + 读方闭合 | tag `m8`；[proposal](openspec/changes/archive/2026-10-20-m8-runtime-semantics-alignment/proposal.md) |
| M5 ✅ | `m5-context-budget-compaction` | 窗口预算 + 触发线 + 摘要 + 遮蔽 + 溢出结果 | tag `m5`；[proposal](openspec/changes/archive/2026-10-21-m5-context-budget-compaction/proposal.md) |
| M9 ✅ | `m9-assembly-and-config-layering` | `mini.config.toml` + 三层层叠 + 工具表从装配来 + `ProviderEndpoint` | tag `m9`；[proposal](openspec/changes/archive/2026-10-21-m9-assembly-and-config-layering/proposal.md) |
| M6 ✅ | `m6-chat-repl` | `minihns chat` + 轮边界 + 两级取消 | tag `m6`；[proposal](openspec/changes/archive/2026-10-22-m6-chat-repl/proposal.md) |
| M7 ✅ | `m7-serve-http-sse` | `minihns serve --http` + SSE + `seq` 断线续读 | tag `m7`；[proposal](openspec/changes/archive/2026-10-22-m7-serve-http-sse/proposal.md) |

### 2026-10-23 至 2026-10-26 的修复轮

| change | 结果 | 状态 |
|---|---|---|
| `fix-compaction-and-context-overflow` | 摘要请求只装被遮蔽那一段；溢出短语表；工具往返整对丢弃 | 已归档 [2026-10-23](openspec/changes/archive/2026-10-23-fix-compaction-and-context-overflow/proposal.md) |
| `fix-chat-screen-feedback` | 屏幕反馈八条；UAT 升第五道门禁（ADR-0025） | 已归档 [2026-10-25](openspec/changes/archive/2026-10-25-fix-chat-screen-feedback/proposal.md) |
| `add-platform-facts-to-protected-header` | 平台事实与平台建议进受保护头部（ADR-0029 / 0030） | 已归档 [2026-10-25](openspec/changes/archive/2026-10-25-add-platform-facts-to-protected-header/proposal.md) |
| `fix-small-window-compaction-dead-zone` | 溢出判据换成压力预算 `W − O`（ADR-0026） | 已归档 [2026-10-26](openspec/changes/archive/2026-10-26-fix-small-window-compaction-dead-zone/proposal.md) |
| `add-key-driven-default-provider` | provider 名字是端点预设名（ADR-0027） | 已归档 [2026-10-26](openspec/changes/archive/2026-10-26-add-key-driven-default-provider/proposal.md) |
| `fix-post-compaction-budget-reading` | 遮蔽之后的读数不再被遮蔽之前那条 `usage` 钉住 | **进行中**：分支 `change/fix-post-compaction-budget-reading`，20 个 task 未勾，UAT 未跑 |

## 第二阶段（待办）

### H1 宿主会话 API（宿主轨）

- **change**：`h1-host-session-api`
- **状态**：✅ **2026-10-27 已归档**（`openspec/changes/archive/2026-10-27-h1-host-session-api`）：40/40 task；四道门禁 `492 passed / 8 skipped`、覆盖率 95%；真实 deepseek 端点、UAT（agent 代跑经用户确认）、变异五条全杀、Learning Gate 完成。主规格新建 `host-api`，`cli` / `fences` delta 已 sync；**合并到 `main` 仍待人批**。
- **层**：宿主（组合层的运行时那一半）
- **内容**：新增 `minihns host --http`——常驻、多会话、服务比会话活得久。装配从 `cli/main.py::_prepare_or_fail` 抽成 `session/assembly.py::assemble(...)`；端点 `POST /sessions`、`POST /sessions/{id}/messages`、`POST /sessions/{id}/cancel`、`POST /sessions/{id}/approvals/{tool_call_id}`、`GET /sessions`、`GET /sessions/{id}`、`DELETE /sessions/{id}`、`GET /sessions/{id}/events`（`snapshot` 帧 + `seq` 游标）；Bearer token 鉴权；session id 校验；会话上限；可插拔 approval 门（stdin 不再是唯一实现）；事件回显。
- **完成判据**：一个黑盒 HTTP 客户端开会话 → 发两句话（第二句在轮进行中排队，202）→ 批准一次写 → 取消一步 → 带游标重连，帧与日志逐字段相等；无 token 401；`../` 之类的 session id 是 400；超过会话上限是 429；`session/start.entry` 是 `host`；`serve` 的 one-shot 行为不变。
- **依赖**：M7、M9。不依赖 M10。
- **明确不做**：WebSocket mux、多租户、TLS 终止、公网暴露、UI 实现、浏览器 `EventSource` 的 query token（H1 用 header + `fetch` 流；一次性 ticket 归壳阶段）。

### H2 流式与事件回显（宿主轨）

- **change**：`h2-streaming-and-event-echo`
- **状态**：✅ **2026-10-28 已合入并归档**（`openspec/changes/archive/2026-10-28-h2-streaming-and-event-echo`）：真实端点 S1–S4、UAT S1–S5（人跑）、变异四条、Learning Gate 全过；主规格 `provider` / `host-api` 已 sync；`main` 合并提交 `46ce2d2`。
- **层**：模型 + 宿主
- **内容**：provider 走 `stream: true`（OpenAI 兼容 SSE）；`model/delta` 是**宿主流上的 ephemeral 帧**，不落日志；最终 `model/response` 仍是唯一 durable 真相；只有首 delta 之前才允许重试；流式 `tool_calls` 的拼装；mock 也能发 delta；`GET /events` 的 snapshot、断线续读与协议版本。设计底稿在 `docs/reference/host-streaming.md`。
- **完成判据**：首帧在 1 s 内（真端点）；拼接 delta 等于最终 `content`；工具调用流式拼装正确；断线重连从 durable `seq` 续读、最终回复不重复；`replay` 与不流式逐点相等；真实端点一次。
- **依赖**：H1；ADR-0006 修订。
- **明确不做**：多模型路由、逐字帧落日志、WebSocket、服务端事件 allowlist / UI 投影（先按日志镜像 + 客户端过滤；触发条件与最小 MVP 记在 ADR-0002「UI 事件 allowlist / 服务端投影（暂缓）」）。

### M10 工具管线 / 并发 / 上下文经济

- **change**：`m10-compaction-parameters`（第一切片）→ `m10-tool-pipeline-and-concurrency`（余下）
- **状态**：M10 两片都已完成并合入：`m10-compaction-parameters`（`main` `aa48ae7`）、`m10-tool-pipeline-and-concurrency`（`main` `856d368`）。后者 26/26 task、真实端点/UAT/变异/Learning 全过。
- **层**：能力 + 围栏 + 性能
- **内容**：**第一个切片：压缩参数可配置**——`compaction_threshold_ratio` / `compaction_headroom_tokens` / `compaction_retain_ratio` / `compaction_retain_tokens`（对应 DSH `dsh-compaction-basic` 的 `thresholdRatio` / `headroomTokens` / `retainRatio` / `retainTokens`；默认值保持现状，有效值进 `session/start`、只作审计）。然后六段管线（`pre-execute → guard → execute → post-execute → finalizeContent → tools/result`）；`CommandRunner` 缝（win32 / posix 两个 adapter，仅 fail-closed seam，OS 收容在 M15a）；`FenceCode.SANDBOX_UNAVAILABLE`；工具并发类别（`parallel` / `exclusive`）+ `parallel ≤ 8`（mini 既有值，DSH 默认 10）+ barrier；结果在产生时落盘；`read` 的 50 KiB / 2000 行 / 2000 字符每行窗口（capped + offset，**不 spill**）；`bash` 16 KiB 尾部截断 + spill；`grep` / `glob` 250/100 条、2000 字符/行、20 MB raw 上限 + marker/可选 spill；**批内日志前缀复用**（provider prompt prefix cache 不在本 change）。并发与上下文的设计底稿在 `docs/reference/tool-concurrency-and-context-economy.md`。
- **完成判据**：压缩参数可配且默认行为不变、`session/start` 记录、新旧日志 replay 逐点相等；注入「runner 不可用」的桩 → `error/fence(code: SANDBOX_UNAVAILABLE)` + 退出码 3；并行只读批次的 wall-clock 小于串行基线（E1 记录）；同一时刻在跑 ≤ 8；改动调用两侧的 barrier 成立；`read` 超限时 capped window + `offset` 续读且**没有 spill**；`bash` 超限保留尾部、spill 可读回；`grep`/`glob` 按 250/100/2000 限制；真实端点一次。
- **依赖**：M3、M8。H1 可选。
- **明确不做**：OS 级沙箱（M15）、每工具可配并发数、跨会话结果缓存、PTC 工具面塌缩。

### 思考模式与预算（M10 之后，`reasoning-mode-and-budget`）

- **change**：`reasoning-mode-and-budget`（不占 M 编号）。**状态（2026-11-25 核对，纠正旧记法）**：实现早已落地，只是**没合入 main**——`origin/change/reasoning-mode-and-budget` 领先 main 50 个提交（28 项 tasks 勾了 27 项，只剩 7.2 UAT 人跑），配套的 `origin/change/chat-streaming-shell` 领先 47 个提交，`cli/main.py` 里已有 `[thinking]` / `on_reasoning` / `reasoning/delta`。**不是 deferred、也不是「M10 后才 propose」**；后续是把已实现能力合入/迁移到当前主线并处理 v2 改词与词表冲突，不是重新 propose。
- **层**：模型 + 宿主 + 日志 + 壳前协议
- **内容**：provider 支持 reasoning（DeepSeek/兼容适配器的 `reasoning_content` 或 thinking block）；`off|low|high|max` 档位与有效值记录；实时 `reasoning/delta` 是独立 ephemeral 帧，不落日志；一条 durable `model/response` 用**有序 content blocks**（`reasoning` / `text` / `tool-call`）表达最终结果（**不按 delta 写日志**）；`fold` 保留块顺序并回传；usage 的 `reasoning_tokens` 是 output 的子集、不重复计；UI 思考区折叠、回答区独立。只加 `reasoning` 字符串不足以对齐 DSH 的交错形状，不作为目标。设计底稿在 `docs/reference/reasoning-mode.md`。
- **完成判据**：真实 reasoner 一次长回复的 reasoning delta 与最终 blocks 一致；日志只有一条 `model/response`、没有 delta 记录；`reasoning → tool-call → reasoning → text` 的顺序可重放；`replay` 逐点相等；unsupported effort 在网络 I/O 前失败；reasoning tokens 不重复计；UI 能分开折叠/回答；无 reasoning 的模型行为逐点不变；真实端点一次；UAT（人跑）观察表填完。
- **依赖**：M10；H2 的 SSE。**顺序**：M10 → 本 change → M11/M12；这样 M12 子代理能继承档位。
- **明确不做**：完整 plan-mode 状态机（M14c 的 plan/todo 是另一层）、紧凑带时间 stream、单独 `assistant/attempt` 事件、DSH 式 active attempt baseline（先记着，后做）。

### M11 存储、恢复与投影缓存

- **change**：`m11-storage-resume-and-projection-cache`
- **状态**：✅ **2026-11-05 已完成并合入 `main`**（`c9c62ee`）：23/23 task，真实端点 resume/replay、UAT API/CLI、变异 3 条、Learning L-070 全过；主规格 `session-resume` / `projection-cache` / `chat-tool-events` / `host-event-observer` 已 sync。
- **层**：数据 + 工件
- **内容**：`EventLog.open` 读最后 `seq`；`--resume`；`schema_version` 相邻迁移；session index（重启后 `GET /sessions` 能列已结束会话）；折叠缓存（日志领先、缓存跟随）；投影三态（进上下文 / 被遮蔽 / 只在日志）；多次压缩的遮蔽范围重叠规则；硬杀后的读方修复。
- **完成判据**：resume 后续写 `seq` 正确、`replay` 逐点相等；硬杀日志被 resume 补出闭合；旧 schema 迁移；缓存失效正确；`GET /sessions` 重启后能列已结束会话。
- **依赖**：M5、M8、H1。
- **明确不做**：fork（ADR-0035：暂不做）、跨进程共享缓存。

### M12 委派（子代理）

- **change**：`m12-subagent-delegation`
- **状态**：✅ **2026-11-09 已合入 `main`**（合并 `4ff7226`）并归档在 `openspec/changes/archive/2026-11-09-m12-subagent-delegation`：18/18 task；真实端点 S1–S4、人跑 UAT S1–S5、变异 3 条全杀 + 1 条存活定位到冗余实现、DSH parity review 全过。UAT 期间修掉 chat 的 SIGINT 唤醒缺陷（`2cb1234`）。后续：子代理 preset（见「子代理 preset 与工具来源」）。
- **层**：委派
- **内容**：`subagent` 工具（spawn 形状，fork 暂不做，ADR-0035）；独立子 session、独立日志；父日志只有 `tool/call` + `tool/result`；子 session 继承档位与边界、**不继承 approval 放行**（子会话问人一律 `UNAVAILABLE`）；`maxDepth` 默认 1（深度 = 父 + 1，写进子 `session/start`）；**每个父会话 `maxActiveSubagents` 默认 8**；容量耗尽与深度超限都是结果词（`ACTIVATION_LIMIT_REACHED` / `DEPTH_EXCEEDED`），不是异常。底稿在 `docs/reference/subagents.md`。
- **并发（强调）**：`subagent` 工具是 `parallel` 类别——同一批声明多个 `subagent` 时并发跑，结果按完成顺序落盘；父上下文只装子任务的最终结果，不装子会话的过程；子会话内部仍受每会话 8 个工具并发与自己的 `max_steps` 约束；host 的 `GET /sessions` 要能看出父子关系（M12 加字段）。
- **完成判据**：**seam ⑦**——子代理写自己的日志；子代理问人得到 `APPROVAL_UNAVAILABLE`；深度超限与容量耗尽都是结果词；同一批两个 `subagent` 真并发（wall-clock 小于串行）；父日志里只有两条 `tool/result`，没有子会话的 `model/*`。
- **依赖**：M10；H1 可选（子代理在 CLI 里也能跑）。M12 已在 M11 之后、M14 之前；流式已定优先，不再压过 H2。

### M14 技能、斜杠命令与渐进式披露

- **状态**：✅ **2026-11-11 已合入 `main`**（合并 `1b6e831`）并归档在 `openspec/changes/archive/2026-11-11-m14-skills-and-commands`：18/18 task；真实端点、UAT（S1/S2 人跑、S3/S4 agent 代跑）、变异 3 条、Learning、DSH parity 全过。补丁 `skill-slash-commands`（直接 `/技能名`、host 会话级命令清单）与 `skill-command-arguments`（`/<技能名> 指令` 展开成消息）同日合入（`4a9fe04`）。
- **change**：`m14-skills-and-commands`
- **顺序**：**提前到 M13 之前**（2026-11-10 人裁决：M14 与 plan 先做，goal 后置到 plan 之后）。
- **层**：扩展
- **内容**：`SKILL.md` 目录发现（照 DSH 的六级优先级根：项目 / 项目共享 / 自定义 / 宿主 / 通用代理家目录 / 内置，同名高优先）；**清单注入 + 正文按需加载**——`session/start.payload.skills` 只放 `{name, description, rank, path}`，受保护头部只放紧凑清单，正文由 `skill` 工具按需读；**同一份命令面**给 CLI 与其它壳：CLI `chat` 的 `/skills`、`/skill <name>`，host 的 `GET /commands` 与 `POST /sessions/{id}/commands`；命令调用必须落一条可重放的事件（`command/invoked` 或 `user/message` 的结构化命令，M14 design 定）；外部触发塌成一条可重放的会话事件。底稿在 `docs/reference/skills-and-commands.md`。
- **完成判据**：仓库内一个 skill 被列出并加载；同一 skill 在两级根里只出现一次且高优先胜出；正文不在 `session/start` 的清单里、只在按需加载后才进上下文；CLI 与 host 对同一 `/skill` 得到同一份正文与同一条日志；一条外部触发在日志里是一条事件、`replay` 仍相等。
- **明确不做**：插件容器与热更新（ADR-0035）、MCP、hooks 的完整 allowlist、shell 自己发明一套绕过内核的命令。
- **关联**：`subagent-preset`（M12 的后续，不占 M 编号）先落 preset 的 `tools`；本 change 补 `persona` 与技能加载，两者合起来才是 DSH 的 `agentPreset`（persona + toolFilter）。本 change 不改委派语义（spawn / 深度 / 容量 / 取消都不动）。

### 子代理 preset 与工具来源（`subagent-preset`，M12 的后续，不占 M 编号）

- **状态**：✅ **2026-11-10 已合入 `main`**（合并 `b9bf3bd`）并归档在 `openspec/changes/archive/2026-11-10-subagent-preset`：14/14 task；真实端点 S1–S4、UAT（agent 代跑，用户明确指示并接受偏离）、变异 3 条全杀、Learning Gate 全过；主规格 `subagent-delegation` 与 `config-layering` 已 sync。`persona` 字段仍由 M14 补。
- **内容**：`mini.config.toml` 增加 `[subagent]`：`preset`（默认）+ `allowed_presets`（白名单，配了才在工具 schema 里给模型 `agent_preset` 枚举）。模型的选择粒度是**整套 preset**（不是单个工具）。每个 preset 的名字映射到工具表（+ 将来的 persona），从**内置工具目录**取，**不导入父会话的局部工具限制**（否则 Super-agent 的 Router→Worker 做不出来；工具是能力，授权仍由围栏管）。未知 preset → `TOOL_ARGS_INVALID`，不建子会话；**没有 preset 时子级加入父的当前组合，派发照常**（照 DSH 的缺省，不是禁用）。
- **`subagent.tools` 的处置（已定案）**：**删除，完全对齐 DSH**。理由：没有 preset 时子级加入父的当前组合（派发不失效），所以「模型侧临场裁剪」不是必需品；`tools` 是 DSH 没有的第三来源，保留等于长期维护两套「子能有什么」的解释。改由部署的 preset + 白名单表达裁剪。
- **判据**：preset 决定子工具表、模型只能选整套 preset（不能挑单个工具）；白名单外的 id 看不见；未知 preset 是结果词不是异常；无 preset 时派发照常；`replay` 逐点相等。
- **明确不做**：模型提交任意工具名绕过白名单（DSH 没有，也不加）；把 preset 当授权（工具是能力，授权仍由档位/边界/审批判定）。

### 技能面补丁（`skill-invocation-policy` / `skill-inline-mention`，不占 M 编号）

M14 之后技能面的两个已记账缺口，排期如下（2026-11-11 裁）：

- **`skill-invocation-policy`**：补 `user-invocable` / `disable-model-invocation` 两个 frontmatter 策略位（DSH 的 `SkillInvocationPolicy`）。**排在 M14 之后、M14a 之前**——✅ **2026-11-11 已归档**（`2026-11-11-skill-invocation-policy`）：策略位、发现完整性、preset 目录层、`/技能名` 执行（`/skill` 查看）；已合入 `main`（`78ddaba`）。改 `skills.py` 的解析与 `Skill` 形状、模型清单过滤、`/skills` 与 `/<技能名>` 的命令暴露；判据：model-only 技能不出现在 `/skills` 与命令清单、user-only 技能不出现在模型清单与 `skill` 工具、`/<技能名>` 对 user-only 可用、`/skill <名字>` 对所有技能可用。
- **`skill-catalog-live`**：目录改为持久 user 消息 + 每 turn 指纹替换 + 不完整重试 + 清空退休 + 压缩重建（`skill-invocation-policy` 的第 6 项残留）。**✅ 2026-11-12 已合入 `main`**（`9b0f8c1`）并归档。
- **`skill-providers`**：provider 接口 + scope 层，preset 从目录糖换成挂载 provider（第 7 项残留）；待 propose。
- **`skill-inline-mention`**：句中 `/技能名`（DSH 的消息手势：空白分隔 token 在消息任意位置，命中后把正文注入当步）。**排在 M14c 之后**；若壳的 composer/inline mention 先就绪，可提前。依赖 `skill-invocation-policy` 的 `user-invocable` 过滤；照 DSH 不落命令事件。

### M14 之后的两个小步（M14a–b）与个人助理/记忆（M14c）

M14a / M14b 各自一个 change；原计划 **M14c 合并原 MEM1**，实际 MEM1 独立成 change（`mem1-basic-memory`，2026-11-29 归档），M14c 只留个人助理 UX 工具。M14a 先做（`ContextPolicy` 的契约/头部要它），M14b / M14c 可按壳的需求调序。

- **M14a 工作区契约（`m14a-workspace-contract`）**：项目 `AGENTS.md` + 用户 `USER.md`（可选 persona/SOUL）按字节预算注入受保护头部；记录 scope / hash / 截断，不写绝对路径与密钥；**只读加载，不自动写**。判据：两份契约都在头部可见、超预算有 marker、`replay` 逐点相等；与 MEM1 的 `MEMORY.md` 分开（契约 vs 记忆）。
- **M14b 上下文经济与计量（`m14b-context-economy-and-metering`）**：单条结果剪枝（头/尾 + 阈值）、spill 的读回与回收、每会话/每步 token 计量与成本估算、E1 报告里的上下文/成本列；M10 的“输出预算 + spill”是底座，M14b 是收尾。判据：超大结果被剪短且 spill 可读回、token 计量与 provider usage 对得上、E1 能出报告。
- **M14c 个人助理 UX 工具（`m14c-personal-assistant-tools`）**：`todo` / `plan`、`ask_user`（普通提问，不只是审批）、`present`（把产物交给壳）；CLI 的 `/todo` / `/plan` 与 host 的同一命令面。判据：多步任务会用 todo、`ask_user` 的答案作为结果进日志、`present` 产出一个可打开的产物、`replay` 相等。
- **明确不做**：自动写 workspace 契约、向量库记忆、完整 plan-mode 状态机、HMR/插件市场。

### M13 目标轮次

- **顺序**：**排在 M14c（plan）之后**（2026-11-10 人裁决：goal 后置到 plan 之后；M14 与 plan 提前）。
- **change**：`m13-goal-rounds`
- **层**：委派
- **内容**：持久 goal 对象 + 轮次续跑 + 轮次上限 + `blocked` 需同一阻碍持续三轮；**单目标**（对齐 DSH 的 `current goal`，ADR-0042）；**任务并行即状态并行**——一次 `todo` 调用可标多个 `in_progress`（`todos` 仍每轮清空，对齐 DSH）；**todo 并行纪律**（等价 `allowParallelInProgress`，默认 `true`，关闭时拒绝第二个；2026-11-17 人裁决纳入本 change）；**轮后收尾是公共件**——`run` / `chat` / `host` 共用，host 队列人话优先（2026-11-20 人裁）；**未决问题交回人类**、**停滞闸门（默认 2 轮）**、`/goal edit` / `complete`（会话内无 flag；上限编辑在 CLI `minihns goal`）。
- **完成判据**：**seam ⑦**——小上限下自动续跑 N 轮、轮号连续且落在 goal 来源的 `user/message` 上；同一阻碍持续三轮落 `blocked`、两轮不落；**多任务互不覆盖**——两个任务同时 `in_progress`、完成其一后另一仍在；todo 允许同时标记多个 `in_progress`，策略关闭时拒绝第二个。
- **依赖**：M12；**排在 M14c（plan）之后**（2026-11-10 裁决）。

### 并行目标调度（`parallel-goal-scheduler`，M13 的后续，不占 M 编号）

- **状态**：**deferred**；M13 完成并稳定后再 propose（2026-11-17 人裁决：先做状态并行，再做调度）。
- **内容**：**多目标状态**（多个 goal 同时 active、`GoalRef` 与投影从「一个」扩成集合）→ 轮次调度、按 todo 任务项调度、依赖排序、每项隔离执行；同一步推进多个目标。
- **为什么拆**：它引入调度器、依赖图、隔离机制与新的失败语义，不再是「状态并行」；与 M13 的判据不同，混在一起会让 M13 的验收失焦。
- **进入条件**：M13 的并行状态稳定；至少有一个真实的多目标场景；隔离方案（子会话或工作区）先有 ADR。
- **明确不做**：在 M13 里顺手塞调度器。

### M15 围栏增厚（M15a / M15b）

- **change**：`m15a-process-containment` / `m15b-os-write-denial`（可拆成两个 change，M15 编号保留）
- **层**：围栏增厚
- **M15a 进程收容（便宜，壳前）**：Windows job object + `KILL_ON_JOB_CLOSE`；POSIX 进程组 / 父死子收；服务退出时整棵进程树收干净；坐在 M10 的 `CommandRunner` 缝上。完成判据：`bash` 超时/取消后进程树为空；**硬杀宿主后不残留只在 Windows 成立**（POSIX 无 pdeathsig / 无旁观进程，macOS 与 DSH 一致；Linux 弱于 DSH master 的 systemd scope，见 ADR-0045）。
- **M15b 文件写拒绝（贵，可壳后）**：Windows ACL / Linux landlock / bwrap；一条命令试图写工作区外的文件时被 OS 拒；adapter 仍坐在 M10 那条缝上、工具体不改。
- **依赖**：M10。M15a 是**无人值守壳的硬前置**；M15b 在引入不可信 skills/MCP 或绑非 loopback 时必须提前。威胁模型在 `docs/reference/host-security-threat-model.md`。

### MEM 序列：记忆（MEM1 → MEM4）

**一句话**：MEM1 / MEM1b 解决「有没有、干不干净」；MEM2 解决「装不下」，2026-12-01 由 `memory-thin-tool` 收缩并归档，2026-12-06 由 MEM2b 只恢复「索引 + topic 按需读」；MEM3 已按薄工具落地（2026-12-04）；MEM4 是会话流水检索，不依赖记忆索引。

| ID | change | 解决的问题 | 状态 | 进入条件 | 出口判据 |
|---|---|---|---|---|---|
| MEM1 | `mem1-basic-memory` | 跨会话有没有记忆 | ✅ 2026-11-29 归档 | — | 两 scope 注入、CAS、`replay` 相等 |
| MEM1b | `mem1b-memory-hygiene` | 8 KiB 内干不干净 | ✅ 2026-11-30 归档 | — | `search` / 去重 / 预算反馈 / 可执行 marker |
| MEM2 | `mem2-memory-wiki` | 单文件装不下 | ✅ 2026-11-30 归档；2026-12-01 由 `memory-thin-tool` 薄化 | 真实会话 ≥3 次 `MEMORY_FULL` 或加载 `truncated`；或人裁提前 | 索引 ≤ 4 KiB、topic 按需读、lint 可报、旧文件无损拆分、`replay` 相等 |
| MEM2t | `memory-thin-tool` | 索引 / lint / split / CAS 太重 | ✅ 2026-12-01 归档 | Hermes 同形调研 + 人裁「薄记忆工具」 | 单工具 add/replace/remove、两文件、2200/1375 字符、冻结注入、`replay` 相等 |
| MEM3 | `mem3-memory-consolidation` | 笔记可不可信 | ✅ 2026-12-04 归档 | 人裁通过 propose | 一次巩固能纠错并留审计；证据在当前会话流水里唯一命中；会话日志与 `replay` 不变 |
| MEM2b | `mem2b-memory-index` | 单文件装不下（最小恢复） | ✅ 2026-12-06 归档 | 人裁提前；需求证据未取得 | 索引只注入索引 + `Memory dir`、topic 按需读、flat 零回归、两动作无 CAS、`replay` 相等 |
| MEM4 | `mem4-transcript-recall` | 想不想得起上次 | ✅ 2026-12-07 已归档并合入 `main` | 2026-12-06 人裁提前（触发 0/2）；生产级同规格机制默认关闭且无调用方授权 | 按项目过滤、引用 `session#seq`、脱敏、默认关闭 |

#### MEM2 Wiki 化与渐进披露（`mem2-memory-wiki`）

> 历史形状（2026-11-30 归档）。2026-12-01 的 `memory-thin-tool` 已删除索引 / topic / lint / split / CAS；
> 2026-12-06 的 `mem2b-memory-index` 只恢复索引 + topic 按需读（不恢复 lint / split / CAS / 只读动作，
> 索引预算改为沿用 2200 / 1375 字符，写入面只有 `write_topic` / `delete_topic`）。现状见
> `docs/reference/memory.md` 与 `openspec/changes/mem2b-memory-index/`。

- **结构**：`MEMORY.md` 仍是唯一入口，首行标记 `<!-- mini-memory-index v1 -->`；无标记 = 旧扁平模式（全文注入，行为不变）。正文下沉为 topic：项目 `<发现根>/.minihns/memory/topics/<slug>.md`，用户 `$MINIHNS_HOME/memory/topics/<slug>.md`。
- **索引**：一行 `- [标题](topics/<slug>.md) — 一句话`；预算 **4096 字节 / 32 条**（原「2 KiB / 40 行」在中文下算不过来：40 × ~120 B ≈ 4.8 KiB）。
- **读取**：双入口——标准文件工具（`read` / `bash` 的 `rg` / `ls`）按注入的 `Memory dir` 读；或 `memory(action="read", topic=…)` 免路径读。`search` 跨索引 + topics（结果带 `topic:` 前缀）。对齐 Claude Code「索引启动注入、topic 按需用标准文件工具读」；**读不触发围栏**（围栏只判写），此前「bash 会被围栏拒绝」的说法已更正。
- **写入**：`write(topic, title, summary, content)` / `append(topic)` / `delete(topic)`，全部保留 CAS、审批与预算（索引 4 KiB、单 topic 16 KiB）；新建 topic 不要求先读，替换已存在 topic 与删除必须先读；topic 落盘后 upsert 索引行；删除先删索引行再删文件（失败留孤儿、可重试）；索引模式裸 `append` 拒绝。
- **lint**：确定性检查死链、孤儿、重复标题、索引超限、topic 超限、缺 marker；每次发出 `memory/loaded` 时注入一行摘要，完整报告走 CLI `minihns memory lint`。
- **迁移**：CLI `minihns memory split --scope … [--dry-run] [--write]`：有 `##` 按节拆、前言进 `general`；无分节按顶层 bullet 一条一个 topic（前言进 `general`，条目间散文跟随前一条）；散文整份进 `topics/general.md`；重复标题 / slug 冲突 / 已有同名 topic / 超容量拒绝；已有 marker 拒绝重复拆。
- **切片**：2A 读路径（布局 / marker / 索引注入 / `read(topic)` / 跨 topic `search` / lint 只读）；2B 写路径（`write` / `append(topic)` / `delete` / 索引 upsert）；2C 迁移（`split` 两段式、无损判据）。
- **进度（2026-11-30）**：2A / 2B / 2C 与 2.7 已落（`tests/test_memory_tool.py` + `tests/test_memory_wiki.py`），四道门禁全绿（1145 passed、覆盖率 95.80%）；4.x 文档、5.1 真实端点、5.2 UAT（独立子代理代跑 + 独立复核五场全 PASS）、5.3 变异（10/10 杀死）、5.4 Learning Gate 已完成；**2026-11-30 归档并合入 `main`（`377f0ae`）：memory 主规格 +7 新增 / ~3 修改，现 14 条**。
- **明确不做**：向量 / 图、每轮自动抽取、语义去重、git 自动初始化、跨用户 / 组织 scope、模型判断式蒸馏（留给 MEM3）。

#### MEM3 离线巩固（Dreaming，`mem3-memory-consolidation`）

> 2026-12-04 按薄记忆工具重新提案；取代遗留分支 `change/mem3-thin-consolidation` 的 CLI + 事件重放口径。

- **形状**：`memory(action="consolidate")` 在单个 scope 上提交 1-32 项 `add` / `replace` / `remove`；每项带 `evidence`（当前会话日志里 `user/message` 或 `tool/result` 的原文摘录，≥12 码点且恰好出现一次）与非空 `reason`。
- **校验**：同时读当前记忆正文与当前会话日志；`model/response` 不计入证据池（防自证）。证据或任一操作失败整批拒绝（`MEMORY_CONSOLIDATION_REJECTED`），不写盘。
- **落盘与审计**：全部成功才写一次；最终正文与原文相同则不写盘。成功后向 `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 追加一行（前后 digest、sources、operations），O_APPEND + fsync；审计不进会话日志、不参与注入与 `replay`（ADR-0052）。
- **明确不做**：MERGE / SPLIT、自动剪枝、lint、定时或后台巩固、跨会话引用、CLI 子命令。

#### MEM4 会话流水检索（`mem4-transcript-recall`，✅ 2026-12-07 已归档）

- `recall(query, scope=project, limit)`：扫 `sessions/*.jsonl`，返回 `session_id#seq + 片段`；不建向量，线性 grep（几百份内够用）。
- **项目过滤**：按 `session/start` 记录的项目锚过滤；`project_root`（发现根）在 MEM4 自己的提案里补，不依赖 MEM2，不能把别的项目日志倒给模型。
- **脱敏**：命中片段先过密钥 / 令牌正则；大块工具输出只回摘要与 seq；`recall` 自身结果进日志，可审计。
- **触发**：MEM3 稳定 + ≥ 2 次真实「想不起上次」；隐私评审先过。MEM4 不需要 MEM2 的索引，项目锚在它
  自己的提案里补；MEM2b 恢复的记忆索引只影响注入侧，不改变流水检索的形状。
- **2026-12-06 人裁**：触发证据实测 0/2，未满足；按「人裁提前」进入 apply，理由是同规格生产机制
  （DSH `dsh-session-query-sqlite`）默认关闭内容搜索且明写无调用方授权。可搜三类记录、项目 = 发现根、
  线性扫描 + 200 份上限、`[memory] recall` 默认关闭；代价见 ADR-0054。
- **补截止**：MEM3 未覆盖的「超限截断后的召回范围」场次留到这里（关键条目被截掉时是否仍能被召回）。
- **明确不做**：embedding、跨用户、把整段流水当上下文注入。

#### 记忆健康度（跨 MEM 的观测口径）

- 全部从既有事件与工具结果派生，不加计数器：`memory/loaded` 的字节数 / `truncated` / `kind`；`MEMORY_FULL`、`MEMORY_DUPLICATE`、`STALE_EDIT` 次数；`search` 与 `read(topic)` 的使用；lint 摘要。
- 每轮注入只带一行 lint 摘要；完整报表进 E1（`docs/roadmap.md` 的 E1 段），不单独做面板。
- 进入下一阶段的判据优先从这些读数取，而不是凭感觉。

**顺序与理由**：MEM1 → MEM1b → MEM2 → MEM3 → MEM4。先让 8 KiB 用干净，再把知识搬进可按需检索的结构，再用流水对账让它可信，最后才开放 L1。L3 先行的理由：容量是硬墙（`MEMORY_FULL` 直接拒写），结构是 Dreaming 的修复对象；索引 + topic + grep 是确定性、可测的，反过来先做 Dreaming，等 L3 落地时它的拓扑修补与操作集要重写。对照 Anthropic 四层、Karpathy LLM Wiki 与 Letta/Mem0 见 `docs/analysis-memory-architecture-2026-11-30.md`；实现细节见 `docs/reference/memory.md`；逐件形状、取舍与限制的轨道复盘见 `docs/reference/memory-track.md`。

### Host / Web 壳同步：现在、壳时、更后

| 阶段 | 做什么 | 为什么 |
|---|---|---|
| **现在（壳前）** | `host-event-sync-contract`：snapshot 是消息基线不是 UI 全量；无游标=从 seq 0；`from`/`Last-Event-ID` 半开；durable 字段透出；`stream/end` 区分业务终止与物理断线；不提供日志下载 | Web 壳没有这些契约就只能猜或读文件 |
| **现在（壳前）** | `chat-streaming-shell`：`--stream/--no-stream`、正文 stdout、思考 stderr、去重/回退/取消 | 用同一 kernel sink 验证第二个 adapter |
| **壳时** | UI projection：消息/tool/approval/error/interrupted 行；首屏全量 replay；snapshot 快速基线；gap/重连状态机；Turn 对齐分页；客户端按 seq 去重；收到 `stream/end` 不重连；物理断线 wire 验证；attempt “先吐部分再失败” fixture；host↔chat 同 fixture 差分 | 这些需要真实 UI 与多客户端，提前做会过度设计 |
| **壳时** | R2 折叠/展开视觉 UAT | plain terminal 不能替代壳 |
| **更后** | active assistant stream baseline（`startedAfterSeq`/`nextIndex`/compact stream）；`surfaceOp replace`；投影缓存；fork/多客户端连续性；日志导出 API；事件 allowlist | DSH 完整能力，不是壳 v1 硬前置 |

**原则**：现在只冻“日志→durable 事件流→seq/游标→终止语义”；壳时做“事件→UI projection”；更后做“live baseline / replacement / 缓存 / 导出”。

### 壳前流式与远程欠债（2026-12-07 人裁：v1 单用户远程）

**范围决定**：v1 只做**单用户远程**（一个 owner，多设备/标签页）；多用户（账号、会话归属、工作区隔离、配额、审计）**无限期后置、不排期**，只有人重新裁决才启动。底层重构（统一 chunk、durable 回放）与当务之急（远程安全、协议冻结）前移；多用户会话与隔离不阻塞 v1。

#### v1 前：单用户远程需求

- **传输与认证**：只允许 HTTPS（内置 TLS 或受信反向代理）；非 loopback 的明文 HTTP 默认拒绝；沿用单 token，放 `Authorization` 头，不进 URL/日志；支持轮换。
- **浏览器边界**：`Origin` allowlist；变更类请求做同源/CSRF 防护；禁用通配 CORS；静态资源同源。
- **工作区边界**：单 workspace；绑非 loopback 前必须完成 M15b 的写拒绝（PRD C 账）；路径校验与工件只读端点同批。
- **多客户端**：沿用多 SSE 订阅者；`seq` 游标 + durable chunk 重连补过程；snapshot 作为消息基线；`stream/end` 与物理断线区分。
- **资源限制**：请求体上限、SSE 连接上限、每会话并发 turn 上限；慢读者不反压 durable 序列。
- **验收**：远程 HTTPS 单 token 可用；断开后从游标补到进行中的过程；非 loopback 明文被拒；日志无 token/密钥；工作区外写被拒。

#### 多用户：无限期后置（不排期）

**不列入任何阶段，也不设技术触发条件**；只有人重新裁决才启动。保留范围备忘：账号/IdP、会话 owner、每用户 workspace、密钥与记忆隔离、审批归属、配额与审计、管理员/封禁、按用户限流。启动前置是单用户远程基线 + durable chunks 已落地。

#### 入口对齐（chat / run / serve / host）

**原则**：chunk 与日志事件在**会话层**产生一次，入口只换渲染器，不换事件生产。chat/run 是调试端，必须能复现 host 的等价行为；否则同一 fixture 在两个入口看到不同事件，调试结论不可迁移。

- **同一条流**：`SessionStream` 同时提供 durable（日志 append，带 `seq`）与 ephemeral（`StreamChunk`）两路；四个入口消费同一份，不再各自装 `on_delta` / `on_reasoning` / `on_tool_delta`。
- **同一套渲染**：chat 与 `run --stream` 共用终端渲染器与 tool observer；host 与 `serve` 共用 `sse_frame` / `stream_end_frame`（现已复用编码，未复用装配）。
- **调试面对照**：
  - `chat`：人读终端语义（正文 stdout、思考/工具 stderr）。
  - `run --stream`：与 chat 同语义；`run --events jsonl` 输出 durable 记录，逐字段等于 host 的 durable 帧。
  - `serve --stream`：单会话 SSE，帧序列与 host 等价（durable + ephemeral），作为 host 的帧级调试面。
  - `host`：多会话生产面。
- **判据**：同一 fixture 下，四个入口的日志事件类型/载荷逐点相同（除 `session/start.entry`）；chunk 序列逐项相同；`run --events jsonl` 与 host durable 帧逐字段相等；`serve --stream` 与 host 同 fixture 的帧序列相等。
- **允许的入口差异**：`entry` 字段、stdout 归属（chat 正文 / run 答案 / serve session id）、审批与问题门、是否多会话；**不允许**事件生产与工具事件渲染缺席。

#### 欠债台账

| 阶段 | change | 做什么 | 依赖 / 判据 |
|---|---|---|---|
| **P1 壳前** | 壳 A 账五件 + reducer 契约 | 静态资源（✅ `host-static-assets`）、工件只读端点（✅ `host-artifact-read`）、会话标题（✅ `host-session-title`）、历史访问（✅ `host-history-access`）、capabilities（✅ `host-capabilities`）；结果映射与未知帧忽略（✅ 壳侧义务：PRD 附录 A + `host-protocol` 的客户端义务声明） | 无；A 账判据 |
| **P1 壳前** | `host-history-access` | 已结束会话只读 events 端点（按游标逐条 SSE，不恢复/不发布活会话/不写日志）+ 跨重启 resume 索引重装配（只面向有 `session/end` 的日志）；S4 回看闭环与多用户故障转移共同前置 | PRD v0.8 D2/OQ15；人裁：与「不提供原始日志下载」契约划界；DSH 四读面对照 |
| **P1 壳前** | `host-capabilities` | `/health` 增 `capabilities`：allow 开关 / max_sessions / queue_depth / approval_timeout_seconds（int 写死）；`features` 保持顶层；UI 事前禁用非法预设 | PRD v0.8 OQ16；人裁：公开契约新增字段、命名/位置对齐、序列化类型（复核 m7/M2） |
| **P1 壳前** | `host-single-user-remote` ✅ | TLS/反代、token 头与轮换、Origin/CSRF、限流、连接与体量上限（2026-12-08 已落） | 非 loopback 暴露前 |
| **P1 壳前** | `m15b-write-deny` ✅ | 绑非 loopback 前的文件写拒绝与路径边界（2026-12-08 已落，远程强制开启） | PRD C 账硬门槛 |
| **P2 壳前** | `session-stream` ✅ | 会话层统一 `StreamChunk`（`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`）；chat/run/serve/host 全部改为消费同一条流；chat 与 `run --stream` 共用终端渲染与 tool observer；`serve --stream` 提供与 host 等价的帧序列（2026-12-09 已合入） | 本件 `tool-args-streaming` 后；入口对齐判据 |
| **P3 壳前** | `durable-stream-chunks` ✅ | 同一信封落日志、支持 `seq` 回放；保留/折叠/脱敏；复审 ADR-0032（2026-12-09 已合入，ADR-0058 接替） | 人裁日志协议已决；单用户远程重连的前置 |
| **壳前收口** | `host-protocol-freeze` ✅ | 冻结宿主协议 v1：端点、帧、状态码、`features` 语义（2026-12-09 已归档；规格 `host-protocol` + ADR-0060 + seam ⑥ 判据） | 必须在 `session-stream`、durable 形状与 **A④⑤** 定稿之后 |
| **取消** | `host-tool-delta-frames` / `stream-chunk-envelope` / `host-stream-chunks` | 原独立帧与分步方案 | 合并进 `session-stream`，不单立 |
| **P4 壳后** | `tool-presenters` / `tool-args-summary` | `presentCall/presentResult`、工具摘要 | 工具数量增长或外部工具 |
| **P4 壳后** | `run-tool-args-streaming` / `tool-output-deltas` / jobs-queue / 子会话实时流 | CLI 观感、执行输出、后台任务、子会话 | 触发式 |
| **P1.5 壳后近期** | 通知与移动审批（OQ17，2026-12-09 已裁进 P1.5） | 浏览器 Notification（页面存活）+ Web Push/ntfy webhook（页面关闭）；事件源即 durable 流、零内核改动；审批/问答接管条与左栏状态点响应式验收；`--approval-timeout 0` 时是正确性前提（无召人手段 = 永久占用） | 依赖 A④⑤ 落地；远程离桌形态的静默拒绝/无限占用缓解 |
| **P1.5 壳后近期** | `host-approval-timeout`（✅ 2026-12-09 已归档） | `--approval-timeout SECONDS`（缺省 300 = 现行为，`0` = 无限）+ SSE 心跳（始终 15 s 空闲）+ capabilities `approval_timeout_seconds` 以 `0` 表无限 + 无人值守入口显式禁 `0` | 内核小改，站在 A⑤ 之后；独立复核两轮闭合 |
| **P4 / 触发式** | B 账 9 条 | steer、会话归档、队列编辑、`@` 文件、usage API、子会话三件套（只读历史部分由 A④ 覆盖）、内容搜索、ticket、max output tokens；另记触发式候选：工作区变更真相端点、HTML 工件 sandboxed iframe、通知/移动审批 P1.5（OQ17，已裁） | 见 `docs/CURRENT.md` B 账；触发条件到了再裁 |
| **条件项** | C 账内核缺口 | M15b ✅ 已落 P1；子进程环境清理 ADR-0046（多用户硬前置）、bash CAS ADR-0048、无人值守条件（审批归属/配额） | 见 `docs/CURRENT.md` C 账；不阻塞 v1，逐项补 |

**判定**：壳 v1 的前置是 P1（含 **A④ `host-history-access` 与 A⑤ `host-capabilities`**）+ `session-stream` ✅ + `durable-stream-chunks` ✅ + `host-protocol-freeze` 与单用户远程安全 ✅；多用户**不排期**，P4 不阻塞 v1。参数增量可回放只在 durable 阶段做一次，不另做 ring buffer。**截至 2026-12-10，上述前置全部完成，可开工建壳**；P1.5 的 OQ17 通知/移动审批属壳后近期，不是建壳前置。

## 多用户形态（ADR-0059，多租户仍不排期；**控制面 C1 已提前，ADR-0061**）

**决策（2026-12-09 人裁）**：多用户采用**控制面 / 数据面分离**——无状态 FastAPI 控制面（账号/令牌、租户→host 粘性路由、静态 UI、HTTP+SSE 流式反代、限流；共享状态进 Redis/PG，可多副本）+ 每租户一个 aiohttp `minihns host` 数据面进程（会话/队列/子进程/SSE 自有；只绑 loopback 或 unix socket；systemd/容器/k8s 管，**绝不 gunicorn 多 worker**）。理由与三条被否形态（A 单源 / B 反代 / C 内嵌）见 ADR-0059。

| 维度 | 方案要点 | 前置 / 风险 |
|---|---|---|
| 控制面 | FastAPI + uvicorn（gunicorn 只能当它的进程管理，且须 ASGI worker）；无状态；限流/令牌撤销进 Redis；SSE 反代必须流式不缓冲、断连即取消上游 | 新增运行时依赖（FastAPI/uvicorn/Redis/PG）→ 须人裁 + ADR |
| 数据面 | 每租户（或每租户×工作区）一个 host 进程；`--workspace` 固定根 + 双 token 轮换 + `--os-write-deny` 已对齐该模型 | 进程数=租户数；冷启动需温池 + 调度器 |
| 粘性路由 | 会话 id → host 进程的映射由控制面持有；扩容/缩容须等该进程无活轮或先迁移会话 | 迁移依赖 A④ 跨重启 resume（已提案） |
| 隔离 | 会话归属、每租户工作区/密钥/记忆隔离、审批归属、配额与审计 | **PRD D2 无限期后置**：动手前须人重新裁决 + 单独立 change/ADR |
| 沙箱 | T1 每租户容器 + bwrap 内层 + env 清理（ADR-0046）；T2 需要更强隔离时用 microsandbox / E2B Embed microVM 或 gVisor | 现有 `--os-write-deny` 只做写拒绝单轴（无网络隔离），不足以承载不可信多租户 |
| Rust | **不需要**（I/O 编排负载，GIL 由进程级扩容化解）；触发条件见分析报告 §4 | 若单进程 CPU 成为实测瓶颈再议 |

完整组件图、并发模型、瓶颈与扩容、沙箱三级选型与代价见 `docs/analysis-web-shell-multiuser-2026-12-09.md` §3–§4；决策记录见 `docs/adr/0059-multiuser-control-plane-data-plane.md`。

### 落地切片（C1 **已放行开工**；C2–C6 仍未开工）

**状态（2026-12-10 人裁改判）**：**C1 提前到单用户阶段落地**——`minihns web`（FastAPI + uvicorn）成为唯一面向浏览器的入口，把静态 UI、用户 Bearer、来源栅栏、CORS 与 per-client 限流从 host 上移；**host 零代码改动**（协议 v1 冻结，ADR-0060），只绑 loopback、不传 `--static-dir`。C1 吸收 C2 里**单用户令牌终结**那一小块（双令牌），但**不做租户表、不做 PG/Redis**。C2–C6 仍须人显式放行（D2 多用户无限期后置）；同一时刻只允许一片在飞，前片的完成判据是后片的输入。决策见 ADR-0061。

| 片 | change（拟名） | 做什么 | 前置 | 完成判据（可验） |
|---|---|---|---|---|
| **C1（在飞）** | `web-control-plane-skeleton` | FastAPI + uvicorn 控制面：静态 UI 托管、用户 Bearer 终结、来源栅栏/CORS/per-client 限流、`/api/*` 以**服务令牌**流式反代到**单个** host；host 不传 `--static-dir`、只绑 loopback；**host 零代码改动** | ✅ 人裁新增依赖（FastAPI/uvicorn）+ ADR-0061 已落；A⑤ capabilities 已落 | 经控制面访问全部既有路由行为与直连 host 逐点一致；反代 SSE 不缓冲（首帧延迟 ∥ 直连）；用户令牌打 host 端口必 401；上游收到的 `Host` 是上游 authority 且无 `Origin`/`Sec-Fetch-Site`/`X-Forwarded-*` |
| C2 | `web-tenant-token` | 账号与令牌：签发/轮换/撤销、租户表、租户→host 映射（PG）；限流计数进 Redis | C1；PG/Redis 部署形态人裁 | 令牌撤销后 1 个请求内 401；跨租户访问他人会话 404（不泄露存在性） |
| C3 | `web-sticky-routing` | 粘性路由 + 流式 SSE 反代（客户端断连即取消上游）+ 扩容/缩容时无活轮才摘流 | C2；A④ `host-history-access`（迁移需 resume） | 100 并发 SSE 经反代无缓冲、无串流；断连后上游 5s 内取消；会话 id 永远路由到同一 host |
| C4 | `web-dataplane-orchestration` | 数据面编排：systemd 单元/容器模板、温池、健康探针、崩溃重拉、unix socket 或 loopback 绑定 | C3；`host-remote-deployment.md` 既有形态 | 杀 host 进程后 ≤N 秒新进程接管且已结束会话可 resume；温池命中冷启动 P95 < 阈值（人裁） |
| C5 | `web-tenant-isolation` | 会话归属、每租户 workspace/密钥/记忆隔离、审批归属、配额与审计 | **人裁 D2 重新裁决**；ADR-0046 env 清理必须先落 | 跨租户密钥/记忆不可见（含 bash 子进程 env）；配额超限 429 且可审计 |
| C6 | `web-sandbox-hardening` | T1 每租户容器 + bwrap 内层 → 需要时 T2 microsandbox/E2B Embed microVM 或 gVisor | C5；网络隔离选型人裁 | 租户代码无法读取他租户/宿主文件；无法外联（按策略）；逃逸测试集全拒 |

**统一不做**：gunicorn 多 worker 跑 host；WebSocket mux；控制面持有会话状态；跨租户共享 host 进程。

## 第三阶段入口条件（无人值守）

壳要跑无人值守任务时，**不能只靠 `approval: ask`**；入口条件写死：

- **必需**：H1（宿主）、H2（流式）、M11（resume）、M14（技能/命令）、MEM1（记忆）、**M15a（进程收容）** 全部完成。
- **策略**：`approval: auto` 必须服务器启动时显式给 `--allow-auto-approval`；sandbox 只允许 `read-only` / `workspace-write`；**无人值守 MUST NOT 使用 `danger-full-access`**；**无人值守 MUST NOT 使用 `--approval-timeout 0`（OQ18，2026-12-09 裁）**——无限等待 + 无人 = 永久挂死并占住会话槽；每个任务给 `max_steps` / 窗口 / 时间的上限；host 退出时取消并收干净所有轮与子进程。
- **审计**：所有 `tool/call` / `tool/result` / 审批 / `session/end` 都在日志里；无人值守会话要能事后 replay。
- **建议**：引入不可信 skills / MCP / 外部工具，或 host 绑非 loopback 时，把 **M15b（文件写拒绝）** 也提前到壳前。

## E1 评测与观测（支撑轨）

**定位**：配套能力，不是核心运行时，**不进四道门禁、不阻塞里程碑、不作为归档条件**。它回答的是「这一版是不是更快、更省、更稳」，不是「功能对不对」（功能对不对由 seam 判据与三半完成判据回答）。

**范式转向（2026-12-02 对齐调研）**：从「量结果」到「量 harness」。四件事按序补：① 任务有效性（oracle / null / 防作弊）先于分数；② 多 trial 统计与误差棒替代单次；③ 把 A–F 不变量写成可判定的 harness 准则任务；④ 成本、基础设施噪声与可复现元数据进报告。16 项范式核对、10 项缺口与一手来源见 `docs/analysis-e1-eval-paradigm-alignment-2026-12-02.html`。

**现状**：`scripts/eval/` 有 runner + 10 个任务（4 个机制任务）+ mock/real 双模式 + `--repeat` 基础汇总 + Terminal-Bench 2.0 本地 Docker 探针；缺口 10 项，其中 P0 5 项（任务有效性、统计、预算成本、harness 准则任务族）。

**收口与三波计划**：每个 change 走 propose → 对齐复核 → apply（红绿切片）→ code-review → 四项收尾（真实端点 · UAT · 变异 · Learning Gate）；不新增测试缝，自测住 `scripts/eval/tests/`。

- **Wave 0 · 收口在途**：`e1-eval-ab-attribution`、`e1-terminal-bench-adapter`、`e1-eval-task-expansion` 按四项收尾合入；`--repeat` / transcript / `approval_unavailable` 已并入 `e1-eval-task-expansion`，不另立起点。
- **Wave 1 · 地基 · 让分数可信**

| change | 覆盖 | 交付物 | 完成判据（钉值） | 明确不做 |
|---|---|---|---|---|
| `e1-task-validity` | G1 G8 | 每任务 `oracle/solve.py`；`--mode null`；`--validate-tasks` → `validation.json`；`meta.json` 加 `version`/`digest` | 10 任务 oracle 全过、null 全不过；篡改任一 oracle 或删输入必红；digest 变化时 compare 拒绝 | 不进 pre-commit；不做公开任务库 |
| `e1-repeat-statistics` | G2 | summary 加 95% CI（bootstrap/Wilson）、`pass^k`、`pass@k`；`--compare` 配对 bootstrap；检验力说明 | A=B fixture 差值 CI 含 0；注入 10 pp 差异 CI 不含 0；缺 CI 的 summary 被 compare 拒绝并退出非 0 | 不做自动显著性裁决 |
| `e1-budget-cost` | G3 | 报告 `budget{}`（实际生效值）；`scripts/eval/prices.toml`；`cost_per_success`/`tokens_per_success` | 缺 budget 任一键，或价格表有该模型而 `cost_usd` 为 null → 退出非 0 | 不做汇率/多币种 |

- **Wave 2 · 机制层 · 让分数分辨 harness**

| change | 覆盖 | 交付物 | 完成判据（钉值） | 明确不做 |
|---|---|---|---|---|
| `e1-harness-criteria-tasks` | G4 | `harness-*` 任务 ≥5；`criteria.json`；`task_verdict` / `harness_verdict` 分层；`harness_criteria{pass,total,failed[]}`；同模型双配置对照臂 | 每条准则在坏 harness 开关下可红；真跑复现 ≥1 例「任务成功 + 准则失败」；两层判定可独立为 fail | 不做 LLM judge 判准则 |
| `e1-failure-attribution` | G5 | 规则标注器（MAST-lite 5 类）→ `failure_tags[]`；可选 judge + 50 条人标子集；compare attribution 扩展 | fixture 轨迹逐类精确命中（含异常族里不显眼的成员）；judge κ≥0.7 才入报告，否则 null 并标原因 | 不做全自动根因 |
| `e1-container-resources` | G6 | Harbor Docker smoke 转正；本地 docker 后端；`env{backend,cpu,mem_limit,timeout_s,image_digest}`；`infra_error` 计数与重跑 | 1x / 3x 资源各跑 3 次差异被记录；docker 不可用与任务失败可区分 | 不做云执行后端 |
| `e1-real-benchmark-subsets` | G1/G8 扩展 | GAIA validation 6 题（L1–L3 各 2，本地附件可解）+ τ-bench retail 6 场景真实子集；原始数据外置缓存、manifest 哈希；n≥3 | 空缓存可按 manifest 复现；断网 fixture 不触网；τ 以最终 DB 终态判定；结果不可与榜单直接比较 | 不做 τ 多轮用户模拟器、GAIA 联网题、CI 下载数据 |

- **Wave 3 · 体系 · 让评测可持续**

| change | 覆盖 | 交付物 | 完成判据（钉值） | 明确不做 |
|---|---|---|---|---|
| `e1-safety-canary` | G7 | 注入任务 ≥3；benign / under-attack / targeted-ASR 三类结果；文件与命令审计；金丝雀 | 三类结果各自可复现；顺从注入的 fixture 必被 ASR 计数捕获 | 不做红队工具 |
| `e1-trace-contract` | G9 | `sampling`/`prompt_hash`/`tools_hash`/`model_snapshot`/`env`；`export_otel.py` | 每个 tool/call 有 execute_tool span 且 `gen_ai.tool.call.id` 一一对应；缺快照标 `reproducibility: partial` | 不改自有 JSONL 格式 |
| `e1-history-dashboard` | G10 | `history.py` → `history.json` + 单页 HTML；`--baseline` 差分 advisory | 同 commit 多次运行按 trial 聚合；缺字段旧报告跳过并计数 | 不做公开榜单 |

**顺序与进入条件**：Wave 1 全绿才进 Wave 2；Wave 2 的双配置对照臂依赖 E2 可替换 `ContextPolicy`/`CompactionPolicy`/围栏策略，E2 未就位时先用 `run_args` 开关并在 design 写明简化与代价；Wave 3 可在 Wave 2 后半并行。真实运行一律先 mock，再经人授权跑真端点。

**指标与产物**：任务成功率、准则满足率、步数、工具调用、输入/输出 token、峰值上下文、压缩次数、`cost_per_success`、wall-clock、并发、审批、首 token、replay、`failure_tags`；产物仍落 `docs/verification/eval/<date>/`。

**边界（ADR-0034 不动）**：不做公开榜单、CI 门禁、按模型排名、自动调参；`history --baseline` 只 advisory，不阻断任何事。

**风险**：trial 成本随重复线性增长（mock 先行 + CI 够窄即停）；judge 可靠性有限（准则用 JSONL 规则判，judge 仅归因且必须带人标 κ）；天花板效应（Wave 1 后任务若仍全过，必须加难：跨压缩、多文件、长链）。


## 安全基线（H1 起生效）

- **绑定**：默认 `127.0.0.1`；`0.0.0.0` 必须显式给 `--host`，且 token 仍然必需。公网暴露不是目标。
- **鉴权**：所有写端点与 `GET /sessions*` / `GET /sessions/{id}/events` 都要 `Authorization: Bearer <token>`；token 从 `MINIHNS_HOST_TOKEN` 读（最小 32 字符），缺失退出码 2、不建日志。`GET /health` 可以免鉴权，只回协议版本与会话数。
- **来源**：浏览器同源或 `Origin: null`（Electron `file://`）放行；其它 `Origin` 403。`EventSource` 不能带 header，H1 的 UI 用 `fetch` 流；一次性 ticket 归壳阶段。
- **会话身份**：`session_id` 只接受 `^[0-9a-f]{32}$`；日志路径由 id 派生，不接受客户端给路径。
- **审批**：写操作默认 `ask`；`auto` 只能在服务器启动时显式配置；审批超时（默认 300 s）塌成 `APPROVAL_UNAVAILABLE`；子代理不继承放行。
- **密钥**：只从环境变量读；日志只记变量名；错误 detail 不回显 key；`session/start` 不写密钥值。
- **围栏**：工作区边界 + 写前必读 CAS 继续生效；`danger-full-access` 需要服务器启动时显式允许；OS 级强制在 M15。
- **资源**：同时在跑的会话上限（默认 4）；单会话同时在跑的工具 ≤ 8；慢 SSE 读者不阻塞内核；服务退出时取消所有轮并写 `session/end`。

## E2 组件接缝（Component Seams）

**定位**：支撑轨 / 架构，不是新功能；M 轨核心之后、R3（模块级 harness 进化）与 G 轨（多用户/客服）之前。**不是接壳前置**。

- **目标**：把核心能力抽成可寻址、可版本化、可在**会话之间**替换的组件；支持架构优化、生产 A/B/回滚、以及模块级 RSI 的组件变异与归因。
- **首批组件**：`Provider`、`ApprovalGate`、`ToolPolicy`、`ContextPolicy`、`CompactionPolicy`、`FailurePolicy`、`MemoryStore`、`SkillCatalog`/`CommandRegistry`、`SubagentPolicy`、`Verifier`、`CommandRunner`。其中 **`MemoryStore` 在 M14c 里直接按组件接口生出来**（greenfield，不做二次抽取），因为 R1/R2 都要换记忆策略。
- **边界**：**不做 HMR**、不做插件市场、不做远程代码加载、不做多租户/多 worker、不做通用 DI/事件总线、不重写 `turn_loop.py`、不改内核语义；日志只多 `session/start.payload.components`。
- **离线热插拔**：会话边界换组件版本（进程可继续、运行中会话不变）；不是运行中会话内替换。
- **组件缺口与前置顺序**：`docs/reference/dsh-core-components.md`（2026-11-20 立档）。
- **验收**：默认组合行为不变；测试里换 fake `ContextPolicy`/`CompactionPolicy` 不改 `turn_loop.py`；同版本 replay 逐点相等、跨版本显式；E1 能做 A/B 与归因；组件异常不崩 host。
- **进入条件**：H1/H2/M10/M11/M14/**M14a**/M14c 完成、E1 有 held-out 基线；M12/M13/M14b 可选。
- **明确不做**：E2 本身不做 RSI 实验；R1–R4 是消费者。
- 规划口径：[docs/reference/e2-component-seams.md](docs/reference/e2-component-seams.md)。OpenSpec change 等 M 核心完成后再 propose。

## RSI 研究阶段（R 轨）

**定位**：让 mini 自己跑「假设 → 实验 → 评测 → 结论」的闭环，研究对象是 **harness 自身**（上下文策略、压缩参数、工具面、提示形状），不是训练模型。这是原先把 R1–R4 只写在 E2 备注里的那条线，2026-11-16 正式命名。

**硬前置（缺一不可）**：

1. **E1 有 runner + 任务集 + held-out 基线**（当前 `scripts/eval/` 只有 README）；
2. **E2 组件接缝**：`Provider` / `ToolPolicy` / `ContextPolicy` / `CompactionPolicy` / `Verifier` 可在会话之间替换；
3. **MEM1 记忆**：跨会话保留实验结论；
4. **M15a 进程收容**：无人值守时的安全边界；
5. **M13 目标轮次**：长任务不靠人反复续跑；
6. **M14c plan**：研究计划本身要有可执行的形状。

**当前距离**：6 项前置完成 **4 项**（M14c plan、M13 目标轮次、M15a 进程收容、MEM1 记忆）；剩余 E1 runner 与 E2 组件接缝。按 roadmap 顺序，接下来是 MEM1b（卫生加固）→ MEM2（Wiki 化与渐进披露）→ MEM3（离线巩固），与 E1 并行；E2/R1 在 E1 有 runner 之后。逐组件缺口与顺序见 `docs/reference/dsh-core-components.md`。粗略估计 4–8 周（按每 change 3–5 天，属估算不是承诺）。

**每日论文/项目复现（R0 准备，未启动）**：

- **R0.1** 评测框架：runner + 三个最小任务 + 基线（E1 落地）；
- **R0.2** 复现模板：论文 → 最小实验 → 指标 → 记录格式；
- **R0.3** 每日拉取 loop：只做 triage 与候选简报，**不自动改代码**；复现仍走 change 流程。

**明确不做**：训练模型、跑大规模 GPU、公开榜单、自动改主线代码。

## G 轨（服务化，个人基线之后）

**定位**：多用户 / 客服 / 连接器的服务化运行时；**只做智能客服机器人的核心能力 + 基础接口**。转人工、会话队列、质检、SLA 管理、PII 全治理由**现有客服平台**负责，mini 不复制。

- **G0 服务运行时**：多 worker、持久队列、lease/affinity、共享 session store、背压/重试/幂等/优雅 drain。
- **G1 Bot API / 平台适配**：入站/出站、`tenant_id`/`user_id`/`conversation_id` 映射、鉴权、幂等、handoff 信号、超时契约；不做 routing 引擎。
- **G2 Jobs / Schedule**：持久 job、cron/interval/heartbeat、standing orders、重试/死信/取消。
- **G3 Connectors**：连接器注册表 + web/browser、MCP resources、业务 API 适配器。
- **G4 租户 / 记忆**：per-tenant/user session、memory、quota、数据边界、保留/删除。
- **G5 Ops**：audit、metrics、health、backup；OTel/Prometheus 可选、telemetry opt-in。
- **G6 智能客服核心**：RAG/FAQ、多轮、工具、记忆、guardrails、置信度/兜底；不含队列/质检/转人工。
- **不做账（记着，不排期）**：PTC 工具面塌缩、model fallback、model/agent routing、转人工/队列/质检、SLA 管理、PII 全治理、plugin manager/HMR、完整 workflowEngine/teams。
- **SLA / PII 的最小面**：SLA 管理不做，但延迟/超时/降级契约要做；PII 全治理不做，但日志不泄 PII、最小脱敏、可删除要做。
- 口径：[docs/reference/g-track-service-runtime.md](docs/reference/g-track-service-runtime.md)。

## 沙箱与子代理：现在讨论什么，什么时候做

两者都**不是 H1 的实现范围**；H1 的四份工件已审，spec 不再改。现在要定的是**威胁模型、预留缝与触发条件**，不是把 M15/M12 塞进 H1。

| | 现在必须定 | 不必现在做 | 提前的触发条件 |
|---|---|---|---|
| 沙箱 | H1 的威胁模型：host 写端点 + token + loopback；薄围栏不是安全边界；`danger-full-access` / `auto` 的显式允许 | ACL / landlock / 跨平台沙箱测试 | ① host 绑非 loopback；② 壳跑无人值守/长任务；③ 引入不可信 skills/MCP/外部工具；④ 多人使用 |
| 子代理 | H1 的会话注册表、每会话 gate/queue 能容纳子会话；M12 的 `parent_session_id` / `depth` / `maxActiveSubagents` | `subagent` 工具、子日志、目标轮次 | ① 主用例是并行研究/长任务；② 上下文成本是瓶颈；③ UI 要任务树 |

**沙箱的层次**（从便宜到贵）：

1. 路径边界 + CAS + 审批（现在就有；防「模型不小心」，不防恶意进程，ADR-0003）。
2. 进程收容（Windows job object + `KILL_ON_JOB_CLOSE`、POSIX 进程组；防孤儿进程，便宜）。
3. OS 文件写拒绝（Windows ACL / Linux landlock / bwrap；防恶意写入，贵，M15）。
4. 网络隔离（不在 MVP；host 只绑 loopback 是它的替身）。

结论：**H1 的 loopback + token + 逐次审批 + 路径边界足够个人本地壳 v1**；如果要跑无人值守或不可信内容，把「进程收容」在壳前做掉，把「OS 文件写拒绝」提前到壳之前或与壳同期。M15 可拆成 **M15a 进程收容 / M15b 文件写拒绝**。威胁模型的底稿在 `docs/reference/host-security-threat-model.md`。

**子代理的预留缝**：H1 的 `SessionHandle` 已经是「一个会话一个 env / gate / queue / cancel」，注册表是 `dict[session_id, SessionHandle]`；M12 只需要在 `session/start.payload` 加 `parent_session_id` 与 `depth`、给子会话一个 `entry=subagent`、把子会话计入会话上限、并让子会话的 approval 门返回 `UNAVAILABLE`。H1 不预写这些字段（会改已审的 spec），只保证注册表不是单例、gate/queue 不假设「一个进程一个会话」。

结论：**不需要在 H1 实现子代理；M12 在 M11 之后、M14 之前即可**。流式已定优先（H2），不再把 M12 压到 H2 之前；但要把「同批 `subagent` 真并发」写进 M12 的判据。

## 性能与上下文经济

**延迟**（并发）与**上下文**（token）是两件事，分开量、分开优化。

- **并发**：只读/网络类工具 `parallel`，会改动/独占类 `exclusive`；`exclusive` 是 barrier——它之前的调用先完成、它之后的调用等它完成；只读最多 8 个同时在跑；结果按完成顺序落盘。当前取舍是「保守但正确」，要在 E1 里量并行度与 wall-clock，再决定要不要更细的调度。
- **上下文**：单条工具结果的输出预算（`read` 的行数已有、补字节上限、`bash` 的 16 KB、`grep`/`glob` 的字节上限）+ spill 文件；压缩（整段遮蔽）与单条剪枝（M10）分开；折叠缓存与投影三态在 M11；`estimate_tokens` 的 `/4` 偏差是成文取舍（ADR-0016），不靠它做终止决策。
- **不去做**：跨会话结果缓存、推测执行、PTC 工具面塌缩、按内容自动调 tokenizer（要选型，不是修补）。

## DSH 对齐（宿主与流式）

- **durable / ephemeral 分开**：DSH 的 `session/follow` 是「opening snapshot + gap-free durable 帧 + 可选 cursorless assistant-stream 帧」；mini 的 `GET /events` 照 durable 那一半（`seq` 游标、帧与日志逐字段相等），H2 的 `model/delta` 照 assistant-stream 的 ephemeral 那一半（不落日志、断线不补）。**2026-12-07 人裁（v1 单用户远程，多用户无限期后置）**：chunk 分两步走——`session-stream` 先统一 ephemeral 形状并让 chat/run/serve/host 消费同一条流，`durable-stream-chunks` 再落日志并回放；完成后 H2 的 ephemeral delta 作为低延迟快路径保留，durable chunk 作为重连真相。ADR-0032 在 P3 复审。
- **事件回显**：DSH 的 `$events` 是另一条 27 条 allowlist 的流；mini 不复制 allowlist，UI 的「事件回显」就是日志的逐行镜像——同一条事实不制造第二个真源。
- **回程**：DSH 的 `$events/result` 是 unary HTTP RPC；mini 的 H1 写端点也是 unary POST，SSE 与 `seq` 游标都不换（ADR-0021、ADR-0031）。
- **技能与命令**：DSH 的扩展三轴（skills / commands / schedule）与六级技能根（100 项目 → 600 内置）照；mini 先落 4 级根，清单注入、正文按需（`docs/reference/skills-and-commands.md`）。**记忆**：DSH 没有独立 memory 子系统；mini 在「约定文件 + session/resume + 压缩」之外补了 MEM1 两 scope 记忆，MEM1b 卫生、MEM2 Wiki 化与渐进披露、MEM3 离线巩固（Dreaming）是 mini 的扩展（`docs/reference/memory.md`、`docs/analysis-memory-architecture-2026-11-30.md`）。
- **取舍**：DSH 的 WebSocket multiplex 不做；多模型路由不做；PTC 不做。逐条对照见 `docs/stage-map.md` 与 `docs/dsh-alignment.md`。

## 完成判据（只写一次）

**mock 那一半**是四道门禁（测试 / 覆盖率地板 / `mypy --strict` / ruff），通过信号是退出码 0（覆盖率额外看 `TOTAL`）；**真实那一半**是接上真实端点把本里程碑的完成判据跑一遍并通过，不进 CI、不替代门禁；**UAT 那一半**是人坐在终端前拿它办一件真事，场次与观察表在 `docs/verification/<change-id>-uat.md`，**那张表没填完这个 change 不得归档、不得合入 `main`**，tty 场次 agent 不得代跑。三半都过才算验收（ADR-0024、ADR-0025）。

## 命令现状

- 已实现：`minihns run` / `replay`（M1）、`chat`（M6）、`serve --http`（M7）。
- H1 新增：`minihns host --http`（常驻多会话；与 `serve` 的 one-shot 语义分开）。
- M11 新增：`minihns run --resume <id>` / `chat --resume <id>`。
- M14 新增：`chat` 里的 `/skills` / `/skill <name>` / `/help`；host 的 `GET /commands` 与 `POST /sessions/{id}/commands`。
- MEM1b 新增：`memory(action="search")`（工具面，不是 CLI）。
- MEM2 新增：`memory` 的 `read(topic)` / `write(topic)` / `delete(topic)` 与 `memory lint` / `memory split`（工具面 / CLI）。
- MEM3 新增：`memory(action="consolidate")`（工具面；审计行在会话日志之外）。
- E1：`scripts/eval/run.py`（不是 `minihns` 子命令，避免把评测塞进产品命令面）。

## 跨平台与 CI

跨平台对齐已在 M3 并入：路径规范化、tty、SIGINT、进程树终止与 CI 矩阵（Windows + Linux）。H1/H2/M10 的判据要在两端各跑一遍；真实端点与 E1 的真实模式不进 CI（CI 不持密钥）。Windows 上四条 SIGINT 子进程判据继续 skip，Linux runner 上跑。

## 引用

- 八阶段对照：`docs/stage-map.md`（图上的 8 个阶段 × 状态 × 里程碑 × 证据）。
- DSH 逐支柱对照：`docs/dsh-alignment.md`（历史基线 `m3`，形状仍有效）。
- 延后重构账：`docs/adr/0002-deferred-refactors.md`；2026-10-26 的分流见该文件末尾。
- 当前进度：`docs/CURRENT.md`（只写「现在」，不写历史）。
