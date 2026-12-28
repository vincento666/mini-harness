# agent-team-messaging（Agent Team C-07）：proposal

> 基线 `change/subagent-live-control-impl@1cd6063`（C-06 合入后开工）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/agent-team-messaging-uat.md`。

## 术语

- **团队消息**：一个会话发给另一个会话的输入，写进**接收方**日志的 `user/message`。
- **投递**：把团队消息变成接收方某一轮的开启输入；本 change 只在**轮边界**投递。
- **边界**：`turn/start` 与 `turn/end` 之间是一条轮；边界即轮首。

## Why

Phase 2 的「队友能互相说话」在 mini 上会同时踩三处旧语义（评审 B-03，逐条 measured）：

1. **目标权威泄漏**：`message_source_of` 只认 `goal`，其余一律回落 `{"kind": "user"}`（`src/mini_harness/goals.py:343-350`）；`opened_by_human` 据此判轮（`goals.py:327-340`）。于是「队友消息开启 Lead 的轮」会被读成 `human_driven=True`，`create_goal` / `update_goal` 的人专属动作（`openspec/specs/goal/spec.md:40`）随之放行——等于把目标权威发给 teammate。
2. **第二份真相的诱惑**：成员消息若另起 `message/*` 事件或旁路队列文件，就违背不变量 A（日志是唯一真源）与 ADR-0060（协议冻结）。ADR-0072 已裁定用 `user/message` + `source.kind="agent"`，但它只写了「写接收方日志」，没写**单写者**（`seq` 只在 `EventLog` 实例内分配，`src/mini_harness/events/writer.py`）与**轮边界落账**（`run_turn` 一次只收一条 `user_message`，`loop/turn_loop.py:1232-1272`）两条纪律。
3. **人消息的队列会被挤**：宿主每会话只排一条（`QUEUE_DEPTH = 1`，`session/host.py:70`）。成员消息若复用它，队友的高频消息会把人的下一条消息挤掉，且「谁先谁后」不可解释。

外加两处消费者必须一起钉住：记忆证据池把 `user/message` 当「用户说过」的证据（`tools/memory.py:254-260`），折叠把每条 `user/message` 渲染成 `role=user`（`events/fold.py:191-193`）。

## What Changes

1. **载体**：团队消息写接收方日志的既有 `user/message`，payload 加法 `source: {kind: "agent", from_session_id, from_name?}`；不新增 durable 事件，`protocol` 仍 `1`（ADR-0072）。
2. **两条落账纪律**：只经**接收方自己的** `EventLog` 实例追加（`seq` 单点）；只在**轮边界**经接收方正常运行路径落账（新轮首条 `user/message` 与 `turn/start` 同批），工具执行中 MUST NOT 插入。
3. **投递队列**：进程内、每接收方独立、上限 64 条；人消息队列（`QUEUE_DEPTH=1`）**优先且不被占用**；队列满时 `send_message` 显式失败（建议词 `TEAM_QUEUE_FULL`，见 design F3），不静默丢弃；跨重启不承诺恢复。
4. **权威回归**：`source.kind` 的取值域扩为 `user` / `goal` / `agent`；由 `agent` 开启的轮 `human_driven` 为假，`create_goal` / `update_goal` 返回 `GOAL_AUTHORITY_REQUIRED`。
5. **证据池回归**：记忆证据池只认**人类来源**的 `user/message`；`agent` 来源不算「用户说过」。
6. **完成通知**：成员轮次收尾时给 Lead 发一条同一通道的完成通知（`user/message(agent)`），Lead 不必轮询；`wait_agent` 只是等待，不造事件。
7. **ADR-0072 转 `accepted`**（用户 2026-12-20 裁定），并把四处消费者 + 两条纪律写进它的 Consequences。

## 明确不做

- mid-step steer（步中途注入）：本 change 只在轮边界投递。
- 人直接向 teammate 发消息（P4-2，另立 change）：本 change 只做 agent ↔ agent / agent ↔ Lead。
- 新增 `message/*` / `team/*` durable 事件、改 `protocol`、改宿主协议形状（`GET /sessions` 九键不动）。
- 审批上抛、`ask_user`、跨重启队列恢复、消息持久化。
- 前端渲染（`source.kind` 的气泡区分）——属 C-11 的判据，本 change 只在 spec 里钉住「MUST NOT 当人类消息处理」。
- C-06 的条目形状、C-08 的预算。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-06 `team-member-surface`（成员条目、名字、roster） | propose 已落盘 | 寻址（`from_name` / `to`）以它的名字为准；**C-07 串行在 C-06 之后** |
| 1.3 / C-05 结构化回执 | 已合入基线 | 完成通知复用回执的 `status` / `summary`，不新造词表 |
| ADR-0072（载体与投递语义） | proposed，本轮转 accepted | 消费者清单在 design 与 delta 里落到判据 |
| ADR-0071「不得渗进 `turn_loop`」 | accepted | 本 change 的实现不新增循环、不改步内五阶段；落账点在轮首（既有 `run_turn` 入口）。design §6 F1 说明这条措辞的读法，若人裁要求改 ADR 措辞，另开一次 ADR 修订 |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/agent-team-messaging/**`、`docs/adr/0072-*.md`（状态与 Consequences）、`docs/verification/agent-team-messaging-uat.md`。

apply 阶段的落地面（另立分支）：`src/mini_harness/goals.py`（`message_source_of` / `opened_by_human`）、`src/mini_harness/session/host.py`（投递队列与轮首落账）、`src/mini_harness/tools/memory.py`（证据池）、`src/mini_harness/components.py`（Team 工具注册）、`tests/test_team_messaging.py`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 队友消息开启的轮：`turn/start` 之后第一条 `user/message` 的 `source.kind == "agent"`，`from_session_id` 是发送方；`replay` 逐点相等 | `uv run pytest tests/test_team_messaging.py -k agent_message_replay` |
| A2 | 权威：由 agent 消息开启的轮里调 `create_goal` / `update_goal` → `GOAL_AUTHORITY_REQUIRED`，日志无 `goal/updated` | 同上 `-k authority` |
| A3 | 证据池：只有 agent 消息的会话里 `memory` 的证据校验不把该消息算作证据 | 同上 `-k evidence` |
| A4 | 队列：人在跑一轮时连发两条 agent 消息 → 人的下一条消息仍按 `QUEUE_DEPTH=1` 放行；agent 队列上限 64，第 65 条 `send_message` 得到 `TEAM_QUEUE_FULL`（若裁定改名，按裁定值） | 同上 `-k queue` |
| A5 | 单写者：接收方日志的 `seq` 连续、无重复、无跳号；发送方日志只有自己的 `tool/call` 与 `tool/result` | 同上 `-k seq` |
| A6 | 冻结面：`protocol=1`、`GET /sessions` 九键、无新端点、无新 durable 事件（事件词表快照不变） | `uv run pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py` |

## 回滚

`git revert` 整支 change：`source.kind="agent"` 不再产生、投递队列与 Team 工具消失、`message_source_of` 回到只认 `goal`。已写下的 agent 消息在回滚后按旧规则读成人类来源——**这是回滚的已知代价**，需要按日志顺序人工确认那几轮的目标动作；没有 durable 格式变更、没有迁移。

## 可逆性

**代码完全可逆，语义不完全可逆**：回滚后历史里的 `source.kind="agent"` 消息会被旧代码读成人类消息（旧代码的回落规则）。因此回滚前应确认没有依赖「agent 轮」的 goal 动作；这一点写进 design §8。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `message_source_of` 对未知 kind 一律回落 `user`（`goals.py:343-350`） | measured（读码，基线 `1cd6063`） |
| `opened_by_human` 据此判 `human_driven`（`goals.py:327-340`） | measured（读码） |
| 证据池把 `user/message` 当证据（`tools/memory.py:254-260`） | measured（读码） |
| 折叠把 `user/message` 渲染成 `role=user`（`events/fold.py:191-193`） | measured（读码） |
| `run_turn` 一轮只收一条开启输入（`turn_loop.py:1232-1272`） | measured（读码） |
| 轮边界投递能满足「消息可见且 `replay` 一致」 | inferred（由 A1 钉住） |
| 队列满的词形（`TEAM_QUEUE_FULL`） | judged（待人裁，design F3） |

## DSH 对齐

一手出处均为 `fcc0ad46`，逐条对照见 `docs/verification/agent-team-dsh-parity-review.md`：

- **aligned**：成员间消息是**给接收方的输入**而不是广播——`docs/subsystems/subagent.zh.md` 把 agent 消息记到接收方的既有消息槽，只加 `source: {kind:'agent-message', form:'relay', senderSessionId}`（`user/message` 是 `source` 的必经槽，运行中注入另有 `agent/inbox/spliced`），发送方归属 durable。
- **aligned**：不新增 `message/*` durable 事件——DSH 同样复用既有消息事件（历史 `team-message` source 只解码、不再投递），`protocol` 不变。
- **simplified**：投递时机——DSH 的运行中目标接收 Steer（`agent/inbox/spliced`），mini v1 只在轮边界投递、不做 mid-step steer；代价是运行中无法改向，只能等边界或打断。
- **simplified**：持久性——DSH 的消息随 `user/message` 落目标日志、冷恢复仍可读；mini 的队列只在宿主进程内，跨重启丢。
- **simplified**：权限面——DSH 按 Session id 授权、名字解析不授权（`resolveName()`），`interrupt_agent` 只认祖先且自身 / 同级 / 过期调用报错；mini v1 只有名字寻址与「仅 Lead 可打断」，权限表留到 C-10。
- **deferred**：跨重启的消息恢复与队列持久化（本 change 明确不承诺）。
