---
status: accepted
---

# 已结束成员 resume 保留团队归属，Lead 不在世则只读

本 ADR **推翻** 2026-12-21 的 A 案（`agent-team-restart-semantics` 把已收尾成员按根会话续聊）：S3-C1 起，索引里带 `depth=1` 与父链两键的条目走成员路径——从 Lead 日志里派发它的那条 `tool/call`（`team_spawn` 的入参）反查出名字 / preset / 任务，`assemble` 只负责日志与围栏，随后把父链三键与 `team_member_name` / `subagent_preset` 装回设置并登记进 `state.children`；于是 resume 之后 `depth` 仍是 1、`parent_session_id` 仍是原 Lead、Lead 的 `list_agents` 立刻看得见它，且不写 `session/start`、不占根会话的四个额度。Lead 不在世（句柄缺失或 `ended`）时会话只读：`resume` 与消息面都回 `SESSION_READ_ONLY`（HTTP 409，detail 以 `lead_unavailable` 开头），历史照旧整份回放。理由是只有保留归属，续聊的成员才重新进入同一 roster 与同一张写作用域表（ADR-0071 / ADR-0072 的进程内边界不变，仍然没有持久 roster）；把成员复活成根会话会让它对旧 Lead 与旧队友都不可寻址，团队语义当场丢失。

Considered options：持久 roster（sidecar 或新事件）——否，本卡只做 Lead 在世时的绑定，持久化留给 1a 阶段二（用户已裁决后置）；复活成根会话（旧 A 案）——否，见上；Lead 不在世时也允许续聊——否，没有 Lead 就没有回执与寻址，等于造一个假团队。

Cost：① 归属只活在进程内，硬杀后成员日志仍在但关系要靠 Lead 日志反查，认不出派发记录时回 `SESSION_NOT_FOUND`，不静默当根续聊；② 续聊追加的轮次永久留在成员日志里，`git revert` 不会撤销它们（日志层面不可逆）；③ preset 的工具收窄与 persona 没有重放（公开的 `SubagentPolicy` 协议没有 resume 口，硬读 `DefaultSubagentPolicy` 私有表会越过卡 4 的白名单），S3-C1b 上了消息入口之后这条仍然开着，续聊成员按装配结果的工具面运行，后续卡补 `SubagentPolicy` 的 resume 口再收敛；④ 续聊成员的轮驱动必须由宿主补（`run_session_env` 第一步固定写 `session/start`），「若干轮 → 收尾」从此有两处实现（S3-C1b 的 `_drive_resumed_member`），口径改动要同时落。
