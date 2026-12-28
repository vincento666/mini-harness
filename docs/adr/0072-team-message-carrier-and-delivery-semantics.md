---
status: accepted（2026-12-21，C-07 `agent-team-messaging` 按此实施：消息写接收方日志的既有 `user/message` + `source.kind="agent"`，轮边界投递，无新事件、`protocol` 仍 1；真实端点与 UAT 证据见 `docs/verification/agent-team-messaging-*.md`）
---

# 团队消息复用 `user/message`，在步边界投递

成员与 Lead 之间的消息写进**接收方**会话日志的既有 `user/message`，payload 加法 `source: {kind: "agent", from_session_id, from_name?}`；投递只发生在步/轮边界，运行中的接收方排队到最近边界，空闲成员被唤醒开新轮，v1 不做 mid-step steer。不新增 `message/*` durable 事件、不写旁路队列文件，`protocol` 保持 `1`；队列只在宿主进程内，跨重启不承诺并在 UI 明示。

**Considered Options**：① 新增 `message/*` durable 事件 —— 否，那是破坏性升级（协议 +1、所有客户端 fail-loud），Phase 2 的明确目标就是不新增事件；② 旁路 JSON 队列当真相 —— 否，第二真相源，违反不变量 A 与「只读派生」原则；③ 复用 `user/message` 加 `source.kind="agent"` —— 是，消息因此天然可 replay、可按 `seq` 订阅；④ step 中途注入（steer）—— 否，破坏步内因果与 `replay` 逐点相等。

**Consequences**：`user/message` 的外延被扩大，现有消费者必须逐条核对并被判据钉住——标题派生只认 `source.kind == "user"` 或缺 `source`（`session/host.py::_is_human_message`）、目标轮次靠 `source.kind == "goal"`、召回把 `user/message` 列进 `SEARCHABLE_TYPES`、`QUEUE_DEPTH = 1` 的排队口径；代价是这四处语义从此互相牵连，收益是零协议变更。若 design 发现任一处冲突（例如 agent 消息抢走会话标题、或队列深度装不下消息队列），必须停下另立 ADR 并按 `protocol` 2 处理，不得在 change 里放宽该冲突；「人直接向 teammate 发消息」不在本 ADR 内，若做必须走同一载体，不另开旁路。

**一手复核（2026-12-21，C-09）**：载体选择 **aligned**——DSH 的 agent 间消息同样落在接收方的既有消息槽上，只加 `source`（`{kind:'agent-message', form:'relay', senderSessionId}`；`user/message` 是 `source` 的必经槽，运行中注入另有 `agent/inbox/spliced`，见 `docs/subsystems/subagent.zh.md` @ `fcc0ad46` 与 `packages/session/session-format-v3-to-v4/src/message-sources.ts`）；`kind` / 字段名是命名层差异，不改变语义。两处 **simplified**：投递时机（DSH 运行中目标收 Steer，mini v1 只排队到轮边界，代价是运行中无法改向）与队列持久性（DSH 消息随 `user/message` durable，mini 只在宿主进程内，跨重启丢）。C-07 已按本 ADR 实施，实施记录不变；出处与逐条表见 `docs/verification/agent-team-dsh-parity-review.md`。
