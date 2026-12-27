# mini-harness 定时 Agent Flow / 定时巡检：能力调研与设计

**日期**：2026-12-27 · **性质**：只读调研与设计，不改代码、不 push
**基线**：`main@dd45448`；对照分支 `exp/agent-team-0.1.5@360780c2`（只读 `git show` 查阅）
**目标场景**：对齐 Team 平台「09:00 周期启动 → 白天推进 → 18:00 汇总 → 夜间执行 → 小时巡检」的形态：按 cron 起一次多阶段 Agent 任务 → 各阶段产出 → 汇总报告 → 留档 → 失败可见可重试。

---

## 0. 结论（先看这里）

1. **mini 现在缺的不是「cron 解析」，而是「一次运行的身份与生命周期」**。`main` 与 `exp` 都没有定时/周期调度：依赖无 apscheduler/croniter/celery，源码无 `call_later`/`call_at`，CLI 无 schedule/cron/daemon 子命令（子命令只有 `run/serve/host/web/chat/replay/usage/goal`，见 `src/mini_harness/cli/main.py:235-344`）；host 只被动响应 HTTP，退出时取消所有轮并写 `session/end`（`src/mini_harness/session/host.py:1118-1147`、`src/mini_harness/cli/host.py:1180-1190`），跨重启只有显式 `POST /sessions/{id}/resume`（`src/mini_harness/session/host.py:1003-1026`）。
2. **两档路径的取舍很清楚**：
   - **A 档「外部桥」**（系统 cron / CI `schedule` 调 host API）改动最小，**补 1 个幂等触发端点 + 1 个 run 状态端点**即可覆盖「定时起会话 → 多阶段 → 报告 → 归档 → 外部通知」的主路径；但 job/run 持久化、misfire、同 job 不并行、按原因重试/死信、跨重启 human gate、产品内通知**天然做不到**，只能外挂或靠约定。
   - **B 档「产品内 job 层」**需要在 host 内做 job/run/attempt 持久账本 + scheduler + 启动恢复；它与 **ADR-0071 / ADR-0072 的「进程内、跨重启不承诺、`protocol` 仍 1」边界正面冲突**，也与 ADR-0060（协议 v1 冻结）、ADR-0042（单 goal）、ADR-0073（任务账本门控）相邻，**必须新立一份 ADR**（并重新裁决是否 `protocol` +1 / 是否新增事件类型）。
3. **如果只做一件事，先做「最小 run 台账 + 幂等触发端点」**（把「触发与执行分离」和「run 状态可查」合成一条竖切）。它同时解掉三个分水岭问题：**谁起（触发入口）、同一触发不重复跑（幂等键）、跑成没成（run 终态从日志派生）**；不碰 `turn_loop`、不新增 durable 事件、不改 `protocol`；A 档立刻能用，B 档之后只需把「时钟」从外部搬进 host，执行面与 run 接口不变。
4. **上线前必须先收口三条既有欠账**（否则「定时」会把这些从有人看着变成无人看着）：
   - **无人值守入口条件未满足**：审批归属与配额未做（`docs/CURRENT.md:120`）；
   - **`bash` 子进程继承宿主全部环境变量**，API key 对模型可跑的命令可见（`docs/CURRENT.md:123`、ADR-0046）；其触发条件原文就包括「跑无人值守」；
   - **审批/问答 future 只在进程内、默认 300s 超时 fail-closed**（`src/mini_harness/session/host.py:65-67,706-764`），且 host 退出会取消所有轮；无人值守长流程不能靠内存 future 跨重启。
5. **排期是决策项，不是本次能自定的**：`docs/CURRENT.md:121` 的「不抄清单」把「定时任务」列在 Web 壳不抄项里，`docs/roadmap.md:432` 把 `G2 Jobs / Schedule` 放在 G 轨（个人基线之后），`docs/analysis-workflow-design-2026-11-23.md:134` 还把 workflow 类能力排在 E1 之后。本报告是立项/裁决输入，不自行扩范围。

---

## 1. 现状基线（证据）

### 1.1 已经有的（可复用的事实）

| 事实 | 证据 |
|---|---|
| 会话日志是只追加 JSONL，`seq` 单点分配，可 `replay` | `src/mini_harness/events/writer.py:19-29,80-105` |
| 事件词表 28 种，**没有** job/schedule/workflow 事件 | `src/mini_harness/events/vocabulary.py:6-37` |
| 轮/步主循环 + `turn/end.stop_reason` + `session/end` | `src/mini_harness/loop/turn_loop.py:1200-1282,1757-1762` |
| goal 持久快照（`goal/updated`）与进程内 `armed`/`idle_rounds` | `src/mini_harness/goals.py:52-61,93-111`；`src/mini_harness/loop/goal_driver.py:39-69` |
| goal 默认 32 轮、阻塞门槛 3 轮、停滞闸门 2 轮 | `src/mini_harness/goals.py:19-25` |
| host 会话上限 4、每会话队列深度 1、审批超时 300s | `src/mini_harness/session/host.py:63-69` |
| host 路由：创建/消息/取消/resume/删除/审批/问答/投影/events/history/artifacts/health | `src/mini_harness/cli/host.py:376-407` |
| 工件只读端点、会话工作区边界、拒绝 session-dir 内路径 | `src/mini_harness/cli/host.py:536-571` |
| usage 按步聚合、CLI 输出 JSON；host **无** usage 路由 | `src/mini_harness/metering.py:87-107`；`src/mini_harness/cli/main.py:330-333,1357-1393`；`docs/CURRENT.md:119`（B 账） |
| `present/artifact` 事件与 `ask_user` 问答（`question/asked|answered`） | `src/mini_harness/tools/assistant.py:28-79`；`src/mini_harness/loop/turn_loop.py:309,499` |
| 子代理：同步 one-shot、`MAX_DEPTH=1`、每父 8 个活跃、收尾才登记索引 | `src/mini_harness/tools/subagent.py:161-258`；`src/mini_harness/session/delegation.py:13-16`；`src/mini_harness/session/host.py:194-213` |
| `exp` 的 Team 消息：接收方日志的 `user/message` + `source.kind="agent"`，轮边界投递，宿主进程内队列 | `exp/agent-team-0.1.5:src/mini_harness/session/host.py:469-499,1123,1155-1161,1627-1645`；`exp/agent-team-0.1.5:src/mini_harness/tools/team_messaging.py:32,61-80`；ADR-0072 |
| `exp` 的 Team 预算：`max_tokens`/`max_wall_seconds`/`max_steps`，超限 `STOP_TEAM_BUDGET_EXCEEDED`、退出码 6 | `exp/agent-team-0.1.5:src/mini_harness/config/assembly.py:53-56`；`exp/agent-team-0.1.5:src/mini_harness/loop/settings.py:85-99`；`exp/agent-team-0.1.5:src/mini_harness/cli/main.py:103,114` |

### 1.2 明确没有的（缺口）

- 没有定时器/调度循环：host 主流程只 `await stop.wait()` 等信号（`src/mini_harness/cli/host.py:1180-1190`）；SSE 每 15s 的 `: keepalive` 只是连接保活（`src/mini_harness/cli/host.py:95-96,1011`），不是任务心跳。
- 没有 job/run/attempt 任何持久实体：`HostState` 的会话表是内存 dict，启动索引只收「尾部闭合（末条 `session/end`）」的日志（`src/mini_harness/session/host.py:160-191,603-633`）。
- 没有「触发」概念：`POST /sessions` 只建空闲会话（写 `session/start`、`prompt=""`、不跑轮，`src/mini_harness/session/host.py:673-703`）；`POST /messages` 直接起轮或排队，**无幂等键**（`src/mini_harness/session/host.py:820-834`；`src/mini_harness/cli/host.py:662-687`）。
- 没有跨重启自动恢复：`resume_session` 只处理「同进程已结束」或「索引里尾部闭合的日志」，硬杀未闭合日志走 404（`src/mini_harness/session/host.py:160-177,1003-1026`）；且重装配后 goal 的 `armed` 是默认 `False`（`src/mini_harness/goals.py:104-111`；`src/mini_harness/loop/turn_loop.py:195`），需 `/goal resume` 才重新武装（`src/mini_harness/session/host.py:240-272`）。
- 没有 run 级超时/重试/死信/通知/心跳；只有会话内：provider 429/5xx 重试一次、bash 超时、审批超时、goal 停滞闸门。

---

## 2. 能力清单

> 两表列相同：**能力 / 为什么必须有（缺了会怎样）/ 最小可用形态 / 依赖哪些现有能力 / 与 G2 的关系**。
> 证据标注：代码/文档行号 = measured；「建议/推断」= 设计建议，待人裁。

### 2.1 调度与执行（C1–C8）

| 能力 | 为什么必须有（缺了会怎样） | 最小可用形态 | 依赖哪些现有能力 | 与 G2 的关系 |
|---|---|---|---|---|
| **C1 调度表达式与触发源**（cron、interval、事件、webhook） | 缺了只能人工触发；表达不了「每天 09:00 / 每周一 09:30」、时区与 DST；只有事件没有时间源就无法巡检 | job 定义内固定 schema 的 `schedule`：`cron(5 字段 + tz)`、`interval(seconds)`、`event(name)`、`webhook(secret)`；先落 cron+interval，event/webhook 留接口。cron 解析若引入 `croniter` 属新增运行时依赖，按 AGENTS.md 需人裁；否则自写 5 字段子集并钉时区/DST 判据 | pydantic 配置校验（已有）；host Bearer/Origin 栅栏（`cli/host.py:410-480`）；日志 `ts` 为 UTC（`events/writer.py:88`） | G2 明确要 cron/interval/heartbeat；event/webhook 超出 G2 字面，属 G1/G3 邻接，先留缝 |
| **C2 触发与执行的分离** | 触发若同步等执行，HTTP 长挂/超时、无法重试、无法去重；触发是「事实」，执行是「状态机」；没有分离，重投就会重跑 | 触发只做幂等登记 + 入队并立刻返回 `202 {run_id}`；执行由 host 内 asyncio task（或外部 worker）异步领走；run 状态可查 | host 已有异步起点：`POST /messages` 返回 202（`cli/host.py:680-687`）、`_begin_turn` 用 `asyncio.create_task`（`session/host.py:872-884`）；aiohttp | 是 G2 的核心形状（持久 job → 执行）；A 档只做到分离，触发源在外部 |
| **C3 任务与运行的持久化（job / run / attempt 三层是否必要）** | 不持久化则重启丢在途、查不到状态、无法去重/重试/死信/审计；运行中改 job 定义会让日志不可复现。**三层不是一开始都要**：`job`（定义/版本/策略）与 `run`（一次触发：幂等键、scheduled_for、状态、session_ids、artifacts、usage、error、attempt_count）必须持久；`attempt` 先作为 run 上的字段 + session_id 列表，当重试需要「每次独立证据/独立预算/独立人工确认」时再升第三层 | 建议：`$MINIHNS_HOME/jobs/` 下 append-only JSONL（与事件日志同纪律、零新依赖）或 stdlib `sqlite3`（事务/唯一键更直接）；单写者 host 持锁；**不塞进 session JSONL**（协议 v1 冻结，`protocol=1` 见 `cli/host.py:74`、ADR-0060）。三层判定：单会话线性任务 2 层够；多阶段 + 按原因重试 + 死信审计 → 3 层更清晰 | `EventLog` 只追加/seq 单点（`events/writer.py:19-29`）；`$MINIHNS_HOME` 既有约定（如 consolidations，`docs/CURRENT.md:49`）；workspace 固定（`cli/host.py:588-590`） | G2 的「持久 job」；G2 开放问题正是「SQLite 起步还是共享 DB；多 worker lease」（`docs/reference/g-track-service-runtime.md:137`）。三层是重试/死信证据需要，不是 G2 字面硬性要求 |
| **C4 到点唤醒（谁来起会话、起在哪个进程）** | 现在 host 只被动响应 HTTP（`cli/host.py:376-407`）；没人发请求就永不触发；host 退出还会取消所有轮（`session/host.py:1118-1147`）。缺了 B 档不成立 | A 档：外部 cron/CI 到点调 host（host 必须常驻，由 systemd/launchd 或手工看守）；B 档：host 进程内一个 scheduler asyncio task，读持久 `next_run_at`，到点调 `create_session()` + `submit_message()`；或独立 scheduler 进程只调 host API（仍是 A 形状但状态独立）。启动时扫未终态 run → 标 `interrupted` → 重试/死信。必须尊重 `MAX_SESSIONS=4`、`active_session_count()`、`QUEUE_DEPTH=1` | `create_session`（`session/host.py:673-703`）、`submit_message`（`:820-834`）、`resume_session`（`:1003-1026`）、`shutdown`（`:1118-1147`）、host 主循环（`cli/host.py:1180-1190`）、`MAX_SESSIONS`/`active_session_count`（`session/host.py:63-64,631-633`） | G2 的 cron/interval/heartbeat 落地机制；没有它 B 档只是纸面 |
| **C5 幂等与去重** | cron 抖动、CI 重投、webhook 重试、host 重启重扫都会重复触发；重复跑一次巡检 = 重复烧 token + 重复写报告/工作区。现有 host 无幂等：`POST /messages` 每次开一轮，队列满只是 429（`session/host.py:820-834`、`cli/host.py:676-678`） | 确定性 key：时间触发用 `job_id + scheduled_for`（对齐到触发时刻桶），webhook/事件用请求头 `Idempotency-Key`；run 账本唯一约束 / 先写 claim 后执行；同 key 返回既有 `run_id`（幂等响应）。A 档第一层靠外部 `flock`/CI concurrency，第二层靠 host run 记录；B 档靠账本唯一键 | run 账本（C3）；注意事件日志没有唯一约束，不能当去重表 | G2 的「持久 job/重试」隐含幂等；G2 完成判据只写「按时触发」没写「同一触发不重复跑」，**需补进判据** |
| **C6 错过的触发怎么补（misfire 策略）** | 机器休眠/进程重启/CI 排队时 09:00 没跑到：不管就漏报；全补就连跑 N 次烧钱。Team 式每日巡检需要「补一次或不补」，不是全量补 | 持久 `last_fired_at` / `next_run_at`；策略枚举 `skip | fire_once | catch_up(max)`，默认 `fire_once`（或按业务裁 `skip`）；补跑也写 run 记录（`trigger=makeup`）；A 档由外部调度器语义决定（system cron 停机期间不补；CI schedule 可能延迟/跳过），host 只按 `scheduled_for` 是否在 grace window 内决定接不接 | 持久 job 状态（C3）、时钟/时区；日志 `ts` 只记事实不参与调度 | G2 字面未列 misfire，但「按时触发」在重启后成立必须补这条语义 |
| **C7 并发与限流（同一 job 不并行、全局上限）** | 上一轮没跑完下一 tick 又到 → 并行跑同一任务互相踩工作区、重复写报告；全局无上限会打爆 `MAX_SESSIONS=4`、provider 限流与成本 | per-job `overlap: skip|queue|replace`，默认 `skip` 并写一条 skipped run 记录；全局并发取 `MAX_SESSIONS`（4）与 job 层信号量的较小值；超限排队/延后，不静默丢；子代理并发沿用 `MAX_ACTIVE_SUBAGENTS=8`/`MAX_DEPTH=1` | `MAX_SESSIONS`/`active_session_count`（`session/host.py:63-64,631-633`）、`TOO_MANY_SESSIONS`（`:679-684`）、`QUEUE_DEPTH=1`（`:69`）、subagent 上限（`session/delegation.py:13-16`）、host 变更限流 120/min（`cli/host.py:80-82`） | G2 的「取消/重试」与 G0 的背压相邻；**同一 job 不并行**是 G2 必需语义，应写进 G2 判据 |
| **C8 超时与取消（跑飞了怎么办）** | 无人值守跑飞会持续烧 token、占满 4 个会话槽；取消若不彻底，队列里的下一条还会开新轮（`cancel_session` 只取消当前轮，见 `session/host.py:945-959`；文档也写「队列不被清空」`docs/reference/runtime-layers-and-control-plane.md:323-325`） | 每 run 墙钟上限 + 步/轮上限：已有 `max_steps=8`（`loop/settings.py:38`）、goal `max_rounds=32` / `stall_rounds=2`（`goals.py:19-25`）；超时/取消走 `POST /cancel` 取消当前轮，再 `DELETE` 关闭会话（`close_session` 仅 idle 可写 `session/end`，`session/host.py:962-981`）；run 记 `cancelled`/`timeout`。可复用 `exp` 的 `[team.budget] max_tokens/max_wall_seconds/max_steps` + `STOP_TEAM_BUDGET_EXCEEDED`（退出码 6）模式 | `cancel_session`（`session/host.py:945-959`）、`close_session`（`:962-981`）、`run_turn`/`settle_turn`（`turn_loop.py:1200-1282,1839-1879`）、`exp` 预算（`exp/.../config/assembly.py:53-56`、`exp/.../loop/settings.py:85-99`） | G2 明确「取消可生效」；run 级超时是无人值守必需但 G2 字面未列，需补判据 |

### 2.2 流程、治理与可观测（C9–C17）

| 能力 | 为什么必须有（缺了会怎样） | 最小可用形态 | 依赖哪些现有能力 | 与 G2 的关系 |
|---|---|---|---|---|
| **C9 失败重试与死信** | provider 429/5xx、超时、宿主重启、审批无人应答都会失败；无重试要人守着重跑，无死信则失败无限重试或静默消失。模型自述「失败了」不可信，必须按结构化终态判 | run 级 `retry {max_attempts, backoff, retry_on}`，按结构化事实分类：`turn/end.stop_reason`（`ABORTED`/`FENCE_DENIED`/`PROVIDER_ERROR`/`CONTEXT_WINDOW_EXCEEDED`/`MAX_STEPS`，`goal_driver.py:18-25`）、`session/end`、`goal.phase`（`active/paused/blocked/complete`）、超时；每次重试**新开 session**（新日志、attempt+1）；超限进 `dead`（死信）并在账本/状态端点可见，支持人工 `retry`/`dismiss`；失败也是结果（不变量 B） | `turn/end.stop_reason` 词表（`turn_loop.py:1266-1279`）、`session/end`（`:1757-1762`）、`_run_turn` 失败标记（`session/host.py:887-942`）、run 账本（C3） | G2 明确「重试/死信」；完成判据「失败重试到死信」 |
| **C10 运行记录与报告归档** | 多阶段产出与最终报告必须留档、可回看、可定位「哪一步产出什么」；没有 run→session/artifact 映射，事后只剩一堆会话日志，回答不了「今天 09:00 那次结论是什么/哪次失败」 | run 记录含 `session_ids[]`、`artifacts[]`（`present/artifact` 或约定路径）、`report_path`、`usage`、`error`；报告写工作区内（如 `reports/<job>/<run>.md`），经 `GET /sessions/{id}/artifacts/{path}` 读；每阶段产物单独文件并登记进 run；归档目录**不要**放进 `--session-dir`（工件端点明确 403 拒绝 session-dir 内路径，`cli/host.py:558-559`） | `present/artifact`（`tools/assistant.py:69-79`、`turn_loop.py:309,499`）、`GET /artifacts`（`cli/host.py:536-571`）、`usage`（`metering.py:87-107`、`cli/main.py:1357-1393`）、会话索引（`session/host.py:160-191`） | G2「job 状态可查」；报告归档/产物索引是 Team 巡检效果的必需，G2 字面未写，建议写进 G2 或独立 change |
| **C11 通知与推送（人怎么知道跑完了）** | 无人值守跑完/失败，人要知道；只靠壳通知不够——壳通知是「页面存活」时由 durable 差量触发（`docs/CURRENT.md:13`），SSE 只在连接期间有效 | run 到终态（`succeeded/failed/dead/awaiting_human`）触发可插拔 sink：webhook POST（签名 + 重试，通知失败记通知失败、不改 run 结果）+ 可选命令；至少提供 `GET /runs?status=...` + 报告路径供人/外部轮询。A 档由外部 wrapper/CI 轮询后通知（前提是先有 run 终态，见 C2/C3）；B 档 run 驱动直接发 | host 路由（需加法新增 run 状态/通知配置）；壳通知现状（`CURRENT.md:13`）；`exp` Team Inbox 只适合 agent 间通知、不是人的推送通道（ADR-0072） | G2 只要求「job 状态可查」（拉）；推送属 G5 Ops/产品层，但「人怎么知道」必须有至少拉 + 可选推 |
| **C12 人工确认节点（flow 里的 human 节点）** | flow 里有些步骤必须人确认（对外发送/合并/改配置）；无人值守时审批门默认 300s 超时 fail-closed（`session/host.py:706-764`），人不在就失败；且 future 在内存，重启即丢，长等待跨重启不可恢复 | run/stage 状态显式 `awaiting_human`（持久），记录 gate 类型、问题/审批内容、超时策略；人经现有 `POST /sessions/{id}/approvals/{tool_call_id}` / `questions/{question_id}` 回答；超时按策略 `fail | skip | remind`（无人值守默认 fail-closed 或挂起，不自动批准）；跨重启靠 run 账本重新暴露 gate，而不是靠进程内 future。有人值守才用 `--approval-timeout 0` | `ask_user`（`tools/assistant.py:28-59`）、`approval/request|response`、`HostApprovalGate`/`HostQuestionGate`（`session/host.py:706-764`）、`--approval-timeout`（`cli/main.py:268-274`）、`awaiting_input`（`goal_driver.py:65-66`；L-186「等人不是暂停」）、workflow `human_gate` 设计（`docs/analysis-workflow-design-2026-11-23.md:219`） | G2 未列 human gate；这是「Agent Flow」必需、与 G1/G5 邻接；最小可先 approval + 人工值守，跨重启持久 gate 需 ADR |
| **C13 子流程与依赖（DAG/edges）** | 多阶段任务（采集→分析→写报告→校验）需要顺序、fan-out/fan-in 与依赖；纯 prompt 让模型自己记阶段会漂移、产出无结构、无法判 gate。但完整 DAG 引擎被明确不做（`docs/reference/g-track-service-runtime.md:32`、`docs/analysis-workflow-design-2026-11-23.md:130`），且 workflow 类能力排在 E1 之后（`:134`） | 固定 schema 阶段表（线性 `stages` + `gate`/`human_gate`，最多加 `fan_out`/`pipeline` 两个批量原语，照 `analysis-workflow-design:206-232`）；阶段间只支持顺序与 barrier 汇合；子流程 = 阶段内用 `subagent`（depth 1、每父 8 个）或独立 session；阶段产出写文件并进 run 记录；**不做 DSL/表达式/图解释器**；若要 `workflow/*` durable 事件，需新 ADR + protocol 决策（`:230-238`） | goal/todo（M13/M14c）、`subagent`（`tools/subagent.py:161-258`、`session/delegation.py:13-16`）、skills（M14）、`exp` roster/message（仅 exp；ADR-0071/0072）、`exp` 写租约（ADR-0076，仅 exp；**main 无跨会话写锁**，fan-out 并行写需限制写路径） | G2 不含 workflow；是独立轨（workflow 设计 P1/P2）。MVP 可先「单会话 + skill 写阶段 + goal 续跑」，不建阶段引擎 |
| **C14 权限与预算（谁能建、花多少 token）** | 谁能建/改 job 决定 prompt injection 能否给自己排定时任务；无人值守要限制 sandbox/approval；不限额会烧穿 token；多 job 争资源 | job 定义**只允许人**经 CLI/配置文件/host token 写，模型工具面不暴露 job 创建/修改；触发/管理端点走既有 Bearer + Origin 栅栏；webhook 用独立 secret + allowlist；每 run 固定 `workspace`、`sandbox`/`approval`（无人值守默认 `workspace-write`、不允许 auto approval，除非宿主显式开关）、预算上限（`max_steps`/`max_rounds`/`max_tokens`/`max_wall_seconds`）并落 run 记录；宿主级 `--allow-danger-full-access`/`--allow-auto-approval` 保持显式 | host 鉴权/来源/限流（`cli/host.py:410-480`）、permission 轴（ADR-0067；`turn/start` 落 `sandbox`/`approval`，`turn_loop.py:1235-1244`）、`--allow-*`（`cli/main.py:266-267`）、goal `max_rounds`（`goals.py:19-21`）、`exp` team budget（`exp/.../config/assembly.py:53-56`）、`usage`（`metering.py`） | G2 的 standing orders 含治理；quota 更接近 G4/G5；A 档无 per-job 权限（单 token 全有或全无） |
| **C15 可观测性（心跳、停滞判定）** | 定时任务最怕「以为在跑其实早死了」；宿主硬杀后日志尾部不闭合、索引不收（`session/host.py:160-191`），重启后幽灵/消失（ADR-0071 已记同款代价）；没有心跳/停滞判定，只能等报告不来才发现 | ①调度器心跳：scheduler 每次 tick 更新 `last_tick_at`，`GET /health` 暴露 scheduler 存活与 next_due；②run 心跳：从 session 日志最后事件 `ts`/`last_seq` 与 turn 状态派生 `last_activity_at`，连续 N 分钟无新事件且仍 running → `stalled` 告警；③重启恢复：启动时把无活跃句柄的 running run 标 `interrupted` 并按策略重试/死信；④状态查询端点/CLI。A 档无 scheduler 心跳，靠外部 cron 日志 + run 状态轮询 | goal 停滞闸门（`goal_driver.py:67-68`、`turn_loop.py:1852-1876`）、`/health`（`cli/host.py:482-490`）、SSE keepalive 15s（`cli/host.py:95-96,1011`，仅连接保活）、索引只收闭合日志（`session/host.py:160-191`）、ADR-0071 已知代价 | G2 明确「heartbeat」「job 状态可查」；停滞/中断恢复是 G2 判据要补的 |
| **C16 standing order 与定义版本快照** | 定时巡检的「任务本身」（prompt/skill/阶段/权限/预算）要可维护、可回滚；运行中改 job 不能影响在途 run，否则日志不可复现 | job 定义带 `version`/`updated_at`；触发时把定义快照进 run（至少 `job_version` + 展开后的 prompt/skill 名/阶段表）；变更 = 新版本，下一次触发生效；不热更新在途 run（照 ADR-0051/M14 技能快照语义） | skills 快照（M14，`session/start.skills`，`turn_loop.py:1161-1175`）、config layering、`session/start` 记录设置（`turn_loop.py:1122-1188`） | G2 明确「standing orders」 |
| **C17 无人值守安全边界** | 无人值守是现有欠账的触发条件：`bash` 子进程继承全部 env（`CURRENT.md:123`、ADR-0046）；审批归属与配额未做（`CURRENT.md:120`）；进程收容/逃逸后代（`CURRENT.md:124`、`roadmap.md:447-457`）。定时任务把这些从「有人看着」变成「无人看着」 | 上线前至少：①`bash` 子进程 env 清洗（丢 KEY/PASSWORD/SECRET/TOKEN）或只用受限 key；②M15a 进程收容；③无人值守 run 固定 `workspace-write`、禁 `danger-full-access`、审批 fail-closed（或显式挂起 `awaiting_human`）；④host 只绑 loopback 或按 ADR-0057 远程强制 TLS + `--os-write-deny`；⑤job 定义只人可写。先跑本地单人 loopback 需显式接受风险并记账 | ADR-0046、M15a/M15b（`roadmap.md:447-457`）、host remote（ADR-0057）、permission 两轴（ADR-0067） | G2 未含安全边界；这是 G2/无人值守的**进入条件**，不建议塞进 job 层顺手做 |

**关于 job / run / attempt 三层的一句话结论**：**job 与 run 必须持久；attempt 可以先做 run 上的字段**。只有当「每次重试要独立日志/独立预算/独立人工确认/独立验收证据」或「一个 run 跨多个阶段会话」时，才值得把 attempt 升成独立实体；否则三层只是多写一份状态，不增加可观察行为。

---

## 3. 两档实现路径

### 3.1 A 档「外部桥」：系统 cron / CI `schedule` 调 host API

**形态**：外部时钟（systemd timer / cron / launchd / CI `on: schedule`）→ 一个 wrapper 脚本 → `minihns host --http` 的 HTTP API。host 必须常驻（现在没有 daemon 子命令，`cli/main.py:235-344`；前台 `host` 进程等待 SIGINT/SIGTERM 后退出，`cli/host.py:1180-1190`）。

**需要补的最小接口**（全部是加法端点，`protocol: 1` 不动，`cli/host.py:74`）：

1. **`POST /runs/trigger`**（或 `POST /jobs/{job_id}/trigger`）
   - 请求：`{job_id, scheduled_for, idempotency_key, prompt? / skill? / workspace?}`（最小可只收 `job_id` + `scheduled_for` + `idempotency_key`，任务内容由 host 侧 job 文件/配置读，或由 wrapper 直接传 prompt）。
   - 行为：按 `idempotency_key` 查 run 记录 → 已存在返回既有 `run_id`（200，`deduped: true`）；不存在则检查 `MAX_SESSIONS`/队列 → `create_session()` → `submit_message()`（或写 `session/start.prompt` 后起轮）→ 写 run 记录 → 返回 `202 {run_id, session_id, cursor}`。
   - 为什么不能只用现有 `POST /sessions` + `POST /messages`：现有两接口无幂等、无 run 标识，重复调用会再开一轮（`session/host.py:820-834`）；队列满只返回 429，轮结束后重复请求仍会执行。
2. **`GET /runs/{run_id}`**（或 `GET /sessions/{id}/run`）
   - 返回：`{run_id, job_id, status, session_id, session_status, goal_phase, last_turn_stop_reason, artifacts, report_path, usage, error, started_at, ended_at}`。
   - **关键**：状态必须从 session 日志派生，不能靠内存：`turn/end.stop_reason`（`turn_loop.py:1266-1279`）、最后一条 `goal/updated` 快照（`goals.py:93-101`）、`session/end`（`turn_loop.py:1757-1762`）、`present/artifact`（`turn_loop.py:309,499`）；否则 `GET /sessions/{id}` 的 `status=idle` 分不清「完成」「停在 awaiting_input」「stalled」。
3. **可选（先不做，用外部/现有端点替代）**：
   - `POST /runs/{run_id}/cancel` → 可先组合现有 `POST /sessions/{id}/cancel` + `DELETE /sessions/{id}`；
   - `POST /runs/{run_id}/retry` → 外部以新 `idempotency_key` 再触发；
   - `GET /runs?status=...` → 最小先按 run 文件目录扫；
   - 通知 → 外部 wrapper/CI 轮询 `GET /runs/{run_id}` 后发（若不做第 2 条，外部只能解析 `/history/events` 或读日志文件，成本高且脆弱）。

**能覆盖到什么程度**：

| 维度 | A 档覆盖 |
|---|---|
| 定时触发（cron/interval） | ✅ 外部时钟；但依赖 host 常驻 |
| 触发/执行分离 | ✅ `202` + host asyncio task |
| 单会话内多轮/目标续跑 | ✅ goal 轮次（但跨重启 `armed` 丢失，需重新武装） |
| 阶段推进 / fan-out | ⚠️ 只能写进 skill/prompt + goal；`subagent` 同步 fan-out（depth 1、每父 8）可用，但无阶段状态机/gate 事件 |
| 报告落盘 / 读取 | ✅ 报告写 workspace，`GET /sessions/{id}/artifacts/{path}` 读；`usage` 走 CLI |
| 失败可见 | ⚠️ 需新加 `GET /runs/{id}`；现有 `/sessions/{id}` 只有 idle/running/ended，不暴露 stop_reason/goal 终态 |
| 取消 | ⚠️ `POST /cancel` 只取消当前轮、不清队列；`DELETE` 只能 idle 时关闭 |
| 人工确认 | ⚠️ 仅有人值守时可用；默认 300s 超时 fail-closed，future 在内存、重启丢 |
| 通知 | ❌ 产品内无；外部 wrapper/CI 通知 |
| 幂等 | ⚠️ 仅靠外部 `flock`/CI concurrency + 新端点的薄记录；host 自身无唯一约束 |
| 重启恢复 / 在途 run | ❌ host 退出取消所有轮并写 `session/end`（`session/host.py:1118-1147`）；外部 wrapper 必须自己检测并重触发 |

**天然做不到（不要在 A 档里假装能做）**：
- 产品内 job/run 持久化、attempt 历史、死信队列；
- misfire 的 `fire_once`/`catch_up` 语义（由外部调度器决定：system cron 停机跳过；CI schedule 可能延迟/跳过）；
- 同 job 不并行/全局队列/优先级（外部 concurrency 只到 workflow 级；host 4 槽超限返回 `TOO_MANY_SESSIONS`）；
- 按 `stop_reason` 分类重试、退避、attempt 记录（外部重跑是新 session/新日志）；
- 多阶段状态机、gate、跨重启 human gate；
- 调度器心跳/停滞告警、run 级预算（只能靠 goal `max_rounds`/session 设置）；
- job 级权限（单 token 全有或全无）。

**前提与限制**：
- **密钥**：真实端点不进 CI（CI 不持密钥，`docs/roadmap.md:496`）；GitHub Actions scheduled run 若用真实 provider 需要 repo secrets，与现行 CI 姿态冲突；system cron 跑在同机可读宿主 env/受限密钥文件，更贴近当前部署。
- **时区**：cron 表达式与 `scheduled_for` 必须显式带 `Asia/Shanghai`（或目标 tz），不要依赖宿主本地时区。
- **可验证的干跑**：不改代码就能先验证假设——用现有 `POST /sessions` → `POST /messages` → `GET /sessions/{id}` → `/history/events` → `/artifacts` → `minihns usage` 走一遍，把「外部到底缺哪些字段」记下来，再定最小端点 schema。

### 3.2 B 档「产品内 job 层」：在 mini 内部做 job/run 持久化与调度

**最小骨架（六件）**：

1. **job 定义存储（人写、版本化）**
   - 字段：`id`、`name`、`schedule`（cron/interval/tz/event/webhook）、`prompt` 或 `skill`/阶段表、`workspace`、会话设置（provider/model/sandbox/approval/max_steps/window/reserve）、策略（`overlap`/`misfire`/`retry`）、预算（`max_tokens`/`max_wall_seconds`/`max_steps`/`max_rounds`）、`enabled`、`version`。
   - 来源：CLI 子命令 / 配置文件；**不暴露为模型工具**（防 prompt injection 给自己排任务）。
2. **run / attempt 账本（持久）**
   - 唯一键：`(job_id, scheduled_for)` 或 `idempotency_key`；
   - 状态机：`triggered → queued → running → succeeded | failed | dead | cancelled | awaiting_human | interrupted`；重试 `attempt_count` 递增，每次新 session_id；记录 `artifacts[]`、`report_path`、`usage`、`error`、时间戳、`job_version`。
   - 存储建议：`$MINIHNS_HOME/jobs/` 下 append-only JSONL（零新依赖、与事件日志同纪律）或 stdlib `sqlite3`（唯一约束/事务更直接）；**单写者**（host 持锁）；**不写入 session JSONL**，避免触碰 `protocol: 1` 冻结面（ADR-0060、`events/vocabulary.py:6-37`）。
3. **host 内 scheduler loop**
   - 与 `HostServer` 同事件循环的 asyncio task；随 host 启动/关闭；tick 间隔可配置；到点 claim（写账本）→ 交给 run 驱动；写 scheduler 心跳（`last_tick_at`）；`GET /health` 暴露 scheduler 存活/next_due。
   - 也可拆成「独立 scheduler 进程只调 host API」——那仍复用 A 档的触发端点，但状态在独立进程的账本里；先做进程内更省事，代价是 host 重启/升级时调度暂停（重启后靠账本恢复）。
4. **run 驱动**
   - 起会话：`create_session()` → `submit_message()`（或 `session/start.prompt`）；每次 run 新建 session（隔离、日志清晰、重试天然新 attempt）；standing session 模式后置。
   - 监听终态：`_run_turn`/`settle_turn` 既有路径（`session/host.py:887-942`、`turn_loop.py:1839-1879`）；超时 watchdog；终态写账本；重试/死信；通知 sink。
   - 尊重 `MAX_SESSIONS=4` / `active_session_count()` / `QUEUE_DEPTH=1`（`session/host.py:63-69,631-633`）。
5. **启动恢复**
   - 扫账本：`running` 但无活句柄 → `interrupted` → 按 `retry` 策略重试/死信；`queued` 重新调度；`awaiting_human` 重新暴露 gate。
   - 注意：硬杀导致日志尾部未闭合 → `_scan_session_index` 不收（`session/host.py:160-191`）；恢复逻辑**不能**把它当成功，必须以账本状态为准。
6. **接口/CLI**
   - `GET /jobs`、`POST /jobs`（或仅 CLI 写）、`GET /runs`、`GET /runs/{id}`、`POST /runs/{id}/cancel|retry`；或 `minihns job ...`；全部加法演进，复用现有 Bearer/Origin/限流（`cli/host.py:410-480`）。

**与 ADR-0071 / ADR-0072 的进程内边界冲突在哪**：

| 现有边界 | 原文要点 | job 层为什么冲突 |
|---|---|---|
| **ADR-0071**（共享委派底座，两套策略面） | 运行中子会话只登记在宿主**进程内存**，不写 durable 事实，`protocol` 保持 1；硬杀后重启 `_scan_session_index` 不收，那次子会话完全不可见；再议触发条件：① 重启后必须继续或审计运行中子会话；② Team 成员需要跨重启存活；③ 冷恢复（`exp/agent-team-0.1.5:docs/adr/0071-...md:13-15`） | job 层要求 run 跨重启可查、可恢复、可审计，**直接命中触发条件 ①/②**；按 ADR-0071 原文，满足即需另立 ADR 并 `protocol` +1（至少重新裁持久化/协议） |
| **ADR-0072**（团队消息复用 `user/message`，轮边界投递） | 消息写接收方日志的 `user/message`，`source.kind="agent"`；队列只在宿主进程内、跨重启不承诺；`user/message` 外延扩大后四处消费者互相牵连：标题派生（`_is_human_message`）、目标轮次（`source.kind=="goal"`）、召回（`SEARCHABLE_TYPES`）、`QUEUE_DEPTH=1`（`exp/agent-team-0.1.5:docs/adr/0072-...md:7,11`） | 若 job 触发/阶段消息走「往 standing session 投递消息」，需要新的 `source.kind`（如 `job`/`schedule`）或复用 `agent` 语义，**必须逐条核对上述四处消费者**；若走「每次新建 session + `session/start.prompt`」可避开 `user/message` 外延，但 run↔session 映射要进账本 |
| **ADR-0060**（协议 v1 冻结） | v1 生命周期内不能悄悄改协议；新增 durable 事件类型成本显式化（`docs/adr/0060-freeze-host-protocol-v1.md:7`、`cli/host.py:74`） | 最小 B 档应把 job/run 事实放**独立账本**，不往 session JSONL 加 `job/*`/`schedule/*`/`workflow/*` 事件；若后续要做阶段事件（`workflow/phase` 等，`analysis-workflow-design:230-238` 提议），需另立 ADR 并决定是否 `protocol` +1 |
| **ADR-0042**（单 goal） | M13 只支持一个当前目标；多目标并存与轮次调度后置到 `parallel-goal-scheduler`（`docs/adr/0042-single-goal-task-parallelism.md:7,11`、`roadmap.md:152-163`） | 多阶段 flow 若拆成多个并发 goal 会撞单目标；MVP 只能单 goal 串行阶段，或阶段内 fan-out 用 subagent |
| **ADR-0073**（任务账本门控） | Phase 2 任务板保持会话树只读派生；只有四条触发条件与进入判据同时成立，才另立 ADR 选 A（日志内 durable 任务事件）或 C（独立账本）（`exp/agent-team-0.1.5:docs/adr/0073-...md`） | job/run 是**调度运行实体**，不是任务板任务卡，不自动触发 0073；但若把阶段验收也做成「独立于会话生命周期、可重开/可释放的任务」，就命中其条件 ④，需一并裁决 |
| **ADR-0076**（写作用域租约在进程内） | 租约是进程内易失账本，复用 `DENIED_BY_FENCE`，不落事件（`exp/agent-team-0.1.5:docs/adr/0076-...md`） | 仅 `exp` 有；`main` 上跨 session/子代理并行写无互斥；fan-out 阶段若并行写同一工作区需限制写路径或后续引入租约 |
| **ADR-0046 / 无人值守** | `bash` 子进程继承全部 env；触发条件包括「跑无人值守」（`docs/CURRENT.md:123`、ADR-0046）；审批归属与配额未做（`docs/CURRENT.md:120`） | B 档让无人值守成为常态，必须先把 env 清洗/进程收容/审批归属/配额收口，或显式限 loopback 单人并接受风险 |

**需要哪个 ADR**：

建议新立一份 ADR（编号按目标分支现有最大号 +1：`main` 当前到 0067，`exp` 当前到 0079），标题可为「**Job / Run 持久账本与调度归属**」，至少写清三层：

- **形状**：job / run / attempt 字段与状态机；存储位置与格式（append-only JSONL vs `sqlite3`）；idempotency key；`misfire` / `overlap` / `retry` / `dead` 默认值与边界；run→session/artifact/usage 映射。
- **机制**：谁在何时触发（host 内 scheduler vs 独立 scheduler 进程）；谁写账本（单写者/lease）；启动恢复如何判 `interrupted`；如何衔接 `create_session` / `submit_message` / `resume_session`；通知 sink 的失败语义。
- **语义**：与 `protocol: 1` / ADR-0060 的关系（不新增 durable 事件，或明确 +1）；与 ADR-0071/0072 进程内边界的取舍（明确扩写/推翻哪条、代价是什么）；若用 `user/message` 注入，source 外延与四处消费者逐条核对；与 goal 单目标/`armed` 不落盘的关系；权限与预算默认值；明确不做（DAG 引擎/DSL、多 worker lease、模型自建 job）。

若 job 触发经 `user/message` 注入 → 同时改 ADR-0072 的消费者清单或由新 ADR 取代相关条款；若引入 `workflow/*` 事件 → 另立事件/协议 ADR；若存储选 SQLite 且要跨进程 → 还要 G0 的 lease 语义（`docs/reference/g-track-service-runtime.md:137`）。

### 3.3 A / B 对照

| 维度 | A 档 外部桥 | B 档 产品内 job 层 |
|---|---|---|
| 时钟 / 触发源 | 系统 cron / CI `schedule`（进程外） | host 内 scheduler（或独立 scheduler 进程） |
| 持久化 | 外部调度器；host 可选薄 run 记录 | job/run/attempt 账本（产品内） |
| 重启恢复 | ❌ 外部重触发；在途 run 丢 | ✅ 启动扫账本 → interrupted → 重试/死信 |
| 幂等 | 外部锁 + host 薄记录（若加） | 账本唯一键 |
| misfire / overlap / retry / dead | 外部语义，难按原因分类 | 产品内策略可判 |
| 多阶段 / human gate | 单会话 prompt/goal，弱 | 可做阶段状态机（仍需 workflow 设计/ADR） |
| 通知 | 外部 wrapper/CI | 产品内 sink |
| 改动面 | 1–2 个加法端点 + runbook | host/session 层 + 新存储 + 新 ADR + 测试 |
| 主要风险 | 静默漏跑/重复跑/重启丢 | 撞 ADR-0071/0072/0060，需人裁协议/边界；安全前置 |

---

## 4. 能复用什么（逐项）

| 现有能力 | 可复用点（证据） | 缺口 / 要注意 |
|---|---|---|
| **会话 JSONL 日志** | 唯一真源、只追加、`seq` 单点、可 `replay`（`events/writer.py:19-29,80-105`）；每条带 `ts`；`turn/end.stop_reason`、`session/end`、`goal/updated`、`present/artifact` 都在里面（`turn_loop.py:1266-1279,1757-1762`；`goals.py:93-101`；`turn_loop.py:309,499`） | 没有 job/run 级事实（除非加法改 `session/start` payload 或另建账本）；跨 session 聚合要扫多份日志；硬杀未闭合日志不被 host 索引（`session/host.py:160-191`）；事件词表冻结（`events/vocabulary.py:6-37`），不能随手加 `job/*`/`schedule/*` |
| **`goal/updated` 快照** | 持久 goal 快照 + CAS 更新（`goals.py:52-61,93-101`；`tools/goal.py:80-170`）；`max_rounds`/`blocked_after`/`stall_rounds` 已有（`goals.py:19-25`）；轮后收尾三入口共用 `settle_turn`（`turn_loop.py:1839-1879`）；`awaiting_input`/`stalled` 语义已定义（`goal_driver.py:59-69`） | 单目标（ADR-0042）；`armed` 与 `idle_rounds` **不落盘**（`goals.py:104-111`），跨重启重装配后 `armed=False`（`loop/turn_loop.py:195`），需 `/goal resume` 或 job 驱动显式续跑（`session/host.py:240-272`）；goal 只覆盖单会话，不表达跨 session 阶段/依赖；没有多 goal 调度（`roadmap.md:152-163`） |
| **显式 resume** | 同进程已结束会话可置回 idle（清 `stream_ended`，`session/host.py:1012-1023`）；跨重启从尾部闭合日志重装配，零写盘，首条新消息才续写（`:1029-1115`）；从 `model/request`/`turn/start` 恢复模型/权限选择（`:1063-1099`）；轮/步编号从日志续数（`:1111-1113`） | 只索引尾部闭合日志；硬杀未闭合日志 404（`:160-177,1009-1010`）；不会自动 resume（需显式 POST）；resume 不恢复 goal `armed`、审批/问答 future、`exp` inbox（内存态）；不能 resume 运行中会话（`:1014-1015`）；没有「run 级 resume」（选哪个 session/阶段） |
| **`GET /sessions/{id}/artifacts/{path}`** | 只读、鉴权、工作区边界（`resolve()` 后必须落在 workspace 内）、MIME 白名单、拒绝 session-dir 内路径、`nosniff`/CSP sandbox（`cli/host.py:536-571`）；支持 HEAD/流式 | 无目录列举/索引端点（必须知道路径；run 账本需记 `artifacts[]`）；只读会话工作区根（不能指向独立归档目录）；无版本/保留/清理策略；报告必须落在 workspace 内且不能放进 `--session-dir` |
| **`usage`** | 按步聚合四桶（同 step 后写替换、总量求和，`metering.py:87-107`）；CLI `minihns usage <session_id>` 输出 `steps/total/cost` JSON（`cli/main.py:1357-1393`），`cost` 需 `[pricing]` 配置 | host **无** usage 路由（`docs/CURRENT.md:119` B 账）；无跨 session/run/attempt 聚合；无预算执行（`main` 上只有 goal `max_rounds`/`max_steps`；`exp` 才有 `[team.budget]` 与 `STOP_TEAM_BUDGET_EXCEEDED`，`exp/.../config/assembly.py:53-56`、`exp/.../cli/main.py:103,114`）；cache 桶可能为 0（`metering.py:1-6`） |
| **host HTTP 路由** | 已有 `POST /sessions`（201 + session_id + cursor，`cli/host.py:580-599`）、`POST /messages`（202 或 429，`:662-687`）、`POST /cancel`（`:740-747`）、`POST /resume`（`:749-754`）、`DELETE`（`:756-764`）、`POST /approvals/{id}`、`POST /questions/{id}`（`:766-813`）、`GET /sessions`/`{id}`（`:573-610`）、`/events`（SSE，snapshot+durable，keepalive 15s）、`/history/events`（`:834-`）、`/projections/{name}`（仅 `todos`，`events/projection.py:51`）、`/artifacts`、`/commands`、`/model`、`/permission`、`/health`（`:482-490`）；统一 Bearer + Host/Origin/Sec-Fetch-Site + 变更 120/min + 1 MiB（`:410-480`） | 无 job/run/schedule/usage 路由；无 `Idempotency-Key`；无 webhook/通知；无目录列举；无跨会话事件流；单 token 无 per-job 权限；会话表/索引内存态；退出取消所有轮并写 `session/end`（`session/host.py:1118-1147`）；`MAX_SESSIONS=4`/`QUEUE_DEPTH=1`（`:63-69`） |
| **Team Inbox 与轮边界注入**（仅 `exp`） | 可复用模式：接收方单写者把消息写成 `user/message` + `source.kind="agent"`（可 replay、可按 seq 订阅）；`deliver_to_session` 入队并唤醒空闲根会话（`exp/.../session/host.py:469-499`）；运行中排队到轮边界，`HostTeamChannel.take` 在 `turn_loop` 轮末取件（`exp/.../loop/turn_loop.py:2019-2020`、`exp/.../session/host.py:1155-1161`）；队列上限 64（`exp/.../tools/team_messaging.py:32`）；适合「run 完成 → 通知 Lead/协调者会话」的 agent 间通知 | **不在 `main` 上**（仅 exp）；队列在宿主进程内存、跨重启丢（ADR-0072）；无 mid-step steer；`user/message` source 外延已让标题/目标/召回/队列四处耦合（ADR-0072:11），加 `job`/`schedule` source 必须逐条核对；`AGENT_INBOX_DEPTH=64` 是内存上限不是持久队列；不是人的推送通道 |

---

## 5. 流程图（cron 触发 → run → 会话 → 阶段 → 汇总 → 归档 → 通知）

```text
                        ┌──────────────────────────────────────────────┐
                        │  时间源                                       │
                        │  [A] 系统 cron / systemd timer / CI schedule  │
                        │  [B] host 内 scheduler asyncio task           │
                        │      （读持久 next_run_at，写 last_tick_at）   │
                        └──────────────────────┬───────────────────────┘
                                               │
                                               ▼  ① 触发
      [A] wrapper: curl -X POST /runs/trigger -H "Authorization: Bearer …"
                   -d '{"job_id":"daily-patrol","scheduled_for":"2026-12-27T09:00+08:00",
                        "idempotency_key":"daily-patrol:2026-12-27T09:00"}'
      [B] scheduler.tick(): 算 due → 生成 run(triggered) → 写账本 claim
                                               │
                                               ▼  ② 创建 run / 去重
      [A] 薄 run 记录 + 外部 flock/CI concurrency；幂等命中 → 返回已有 run_id
      [B] runs 账本唯一键 (job_id, scheduled_for) / idempotency_key
                                               │
                                               ▼  ③ 起会话（A/B 共用现有 host 路径）
      host: create_session() → session/start(entry=host, prompt="")
            submit_message() → 202 → _begin_turn() → asyncio task
      [A] 靠外部 concurrency + host 429/TOO_MANY_SESSIONS
      [B] 额外检查 MAX_SESSIONS=4 / 同 job overlap=skip / 全局信号量
                                               │
                                               ▼  ④ 阶段推进（A/B 共用 turn_loop / goal / subagent）
      stage 1 ──▶ stage 2 ──▶ … ──▶ stage N
      ├─[A] 阶段写在 skill/SOP + goal 续跑；fan-out 用 subagent（depth 1, 每父 8）
      ├─[B] 可加固定 schema 阶段表 + gate（workflow.yaml 方向；workflow/* 事件需另立 ADR）
      └─ human gate：ask_user / approval
            [A] 有人值守可用；默认 300s 超时 fail-closed；future 在内存，重启丢
            [B] run=awaiting_human 持久化，重启后重新暴露 gate
                                               │
                                               ▼  ⑤ 汇总
      [A] 末阶段/单独 summary prompt 写 workspace/reports/<job>/<run>.md
      [B] run 驱动校验终态/gate，汇总写同一路径，present/artifact 记录
                                               │
                                               ▼  ⑥ 归档
      [A] 会话 JSONL + 外部 CI artifact；薄 run 记录
      [B] runs 账本 + session_ids[] + artifacts[] + report_path + usage
      读取统一走：GET /sessions/{id}/artifacts/{path}；minihns usage <session_id>
                                               │
                                               ▼  ⑦ 通知
      [A] 外部 wrapper/CI 轮询 GET /runs/{run_id}（需新增）后发通知
      [B] run 终态 → webhook/命令 sink（失败记通知失败，不改 run 结果）

      失败 / 重试 / 死信分支：
      [A] 外部重触发（新 idempotency_key），无 attempt 记录；难按 stop_reason 分类
      [B] failed/timeout/stalled → retry(attempt+1, 新 session) → … → dead（可见、可人工 retry）
```

---

## 6. 结论与下一步

### 6.1 如果只做一件事

**先做「最小 run 台账 + 幂等触发端点」**（A 档即可落地，B 档复用）：

- `POST /runs/trigger`：幂等键 → 建 run 记录 → `create_session()` + `submit_message()` → 返回 `202 {run_id, session_id}`；重复键返回既有 run。
- `GET /runs/{run_id}`：从 session 日志派生终态（`turn/end.stop_reason`、最后 `goal/updated` 的 `phase`、`session/end`、`present/artifact`、`usage`），并映射 `run_id → session_id`。
- run 记录落地为 `$MINIHNS_HOME` 下的小账本（先只记 `run_id/job_id/scheduled_for/idempotency_key/session_id/status/artifacts/usage/error`，不急着做 job/attempt 全套）。

**为什么它最划算**：

1. **一次解掉三个分水岭缺口**：谁起（触发入口）、同一触发不重复跑（幂等键）、跑成没成（run 终态）。没有这三样，「定时巡检」只是把人工聊天改成人工写 cron，失败仍然不可见。
2. **改动面最小、可逆**：不碰 `turn_loop`、不加 durable 事件、不改 `protocol: 1`；全部复用现有 `create_session`/`submit_message`/日志/artifacts/usage（`session/host.py:673-703,820-834`；`cli/host.py:536-571`；`metering.py:87-107`）。
3. **收敛 B 档的未知数**：以后把外部 cron 换成 host 内 scheduler，只换「时钟 + 触发源」，run 账本/状态/恢复接口不变；`attempt`/retry/dead/misfire/overlap 可以在同一账本上渐进加，不需要重写执行面。
4. **立刻能对标 Team 平台的 L0/L1**：`docs/process/devops-loop.md:145-156` 的每日 09:00 / 每周一 09:30 巡检，用外部 cron 调这个端点即可跑起来；报告写 workspace，失败状态可查，外部 wrapper 可通知。
5. **用真实数据决定要不要三层/protocol**：先跑几周真实巡检，量清楚「重试是否常发生、是否需要 attempt 独立证据、是否需要阶段事件」，再决定 B 档账本形态与是否 `protocol` +1，避免先付协议债（与 ADR-0073「触发条件门控」同一纪律）。

**它解锁了什么**：
- A 档端到端：cron → 幂等触发 → 新 session → goal/skill 多阶段 → 报告文件 → 归档 → 外部通知/轮询；
- 后续增量：`misfire`/`overlap`/`retry`/`dead`（账本字段扩展）、run 列表、通知 sink、B 档 scheduler、持久 human gate、阶段表/gate；
- 一个可验收的最小判据：同一 `idempotency_key` 连发两次只产生一个 session/run；`GET /runs/{id}` 在成功/失败/超时/停滞四种情况下返回不同且可解释的终态；报告文件经 `/artifacts` 可读；`usage` 可按 run 汇总。

### 6.2 先不做 / 后做

- 完整 job 定义管理（增删改查/版本迁移）、DAG/阶段引擎、host 内 scheduler、通知推送、多 worker lease、跨进程 SQLite —— 等 run 台账在 A 档跑过真实巡检再裁。
- 不把「定时任务」塞进 Web 壳 v1（`docs/CURRENT.md:121` 不抄清单仍有效）；本设计面向 host/内核侧能力。
- 不新建第二套 `TeamSession`/`TeamLoop` 或独立消息总线（ADR-0071 边界）；job 驱动只做「起会话 + 记账 + 恢复」，决策/执行仍在既有 `turn_loop`。

### 6.3 需要上报裁决的决策项（L2/L3）

| # | 决策项 | 选项 / 建议 | 为什么需要人裁 |
|---|---|---|---|
| D1 | 是否把调度能力从 G2 提前 | ① 留在 G 轨等 personal-baseline-v1（`roadmap.md:432`）；② 先做 A 档最小 run 台账（建议） | 涉及方向/排期，且与 `CURRENT.md:121` 不抄清单、`analysis-workflow-design:134` 排在 E1 之后存在张力 |
| D2 | run 账本存储 | ① append-only JSONL（零新依赖、与日志同纪律）；② stdlib `sqlite3`（事务/唯一键） | 引入第二持久真源，需要 ADR 说明与不变量 A 的边界；G2 开放问题也在此（`g-track:137`） |
| D3 | cron 解析 | ① 新增依赖（如 croniter）；② 自写 5 字段子集 | 新增运行时依赖按 AGENTS.md 必须人裁；自写要承担时区/DST 判据 |
| D4 | 若 B 档用 `user/message` 注入或新增 `workflow/*`/`job/*` 事件 | ① 避开：新建 session + `session/start.prompt`，事件放独立账本；② 接受 `protocol` +1 / 壳 fail-loud | 触碰 ADR-0060 协议冻结与 ADR-0071/0072 进程内边界，必须 ADR + 人裁 |
| D5 | 无人值守安全前置顺序 | ① 先做 ADR-0046 env 清洗 + M15a 进程收容 + 审批归属/配额（`CURRENT.md:120,123`）；② 先限 loopback 单人并显式接受风险 | 属安全边界/风险接受，且是现有记账的触发条件 |
| D6 | 通知通道与 job 写权限 | ① webhook 目标/secret 归属；② 明确 job 定义只人可写、模型工具不暴露（建议） | 涉及权限边界与外部网络行为（AGENTS.md 停下问人情形 ⑤） |

### 6.4 最小验证建议（不改代码）

用现有 host 手动走一遍 A 档干跑：`POST /sessions` → `POST /messages`（放一段「读状态 → 写报告」prompt/skill）→ `GET /sessions/{id}` → `GET /sessions/{id}/history/events` → `GET /sessions/{id}/artifacts/{path}` → `minihns usage <session_id>`；记录外部调用方实际缺的字段（run 终态、`stop_reason`、`goal.phase`、`artifacts[]`、`usage`）。这份缺口清单就是最小触发/状态端点的 schema 输入，也用来验证「先做 run 台账」是否真的足够。
