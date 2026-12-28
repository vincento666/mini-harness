# agent-team-restart-semantics：proposal

> 需求来源：BL-04「跨重启语义钉死（幽灵成员 / 队列丢失的显式表现）」，任务卡 `/trae/shared/agv2_48859e9e…/BL-04-task-card-2026-12-21.md`（SHA256 `2668b99d…`）与同一目录的 `exp-bottom-layer-backlog-2026-12-21.md` §BL-04。
> 基线：`exp/agent-team-0.1.5@7cf9069`（BL-01 已合入）。本分支 `change/agent-team-restart-semantics` 即自该提交切出，行号以它为准。

## 做什么

把「宿主重启后，已收尾的 Team 成员应当呈现什么」从**没人写清**变成一组钉值的判据，并把同一条日志在两个端点上的口径写成一句话：

1. **读面**：成员日志尾部闭合（末条 `session/end`）就按普通 `ended` 会话进索引，`parent_session_id` / `depth` / `parent_tool_call_id` 原样保留（现状，回归判据）。
2. **roster**：重启后 `HostState.children` 与 Inbox 都是空的进程内表——`GET /sessions/{root}` 的 roster 为空、`list_agents` 返回空表且 `max_members` 仍是 8、`send_message` 对旧成员名返回 `TEAM_TARGET_UNKNOWN`（现状，回归判据）。
3. **恢复面**：`POST /sessions/{id}/resume` 对索引里的已收尾成员**允许重装配**，重装配出来的是**根会话**（`depth=0`、父链三键为 `null`），父链只作历史事实留在日志与重装配前的索引条目里（现状；本 change 把它写进规格与代码注释，不新增守卫拒绝、不新增错误码）。
4. **取消面**：同一条已收尾成员，`POST /sessions/{id}/cancel` 返回 `200 {"cancelled": false}`（不是 404）；404 只给索引里不存在的会话（现状，回归判据）。
5. **硬杀**：末条不是 `session/end` 的成员日志不进索引，`GET` 与 `cancel` 都是 404（现状，回归判据）。

**真正的缺口是口径不一致，不是行为错误**：取消面认它是「已收尾的子会话」（200 `cancelled:false`），恢复面没有父会话守卫、会把它当根会话重生。两处各自都合理，但没有一条规格说清「哪个才是对的」。本 change 按人裁 **A 案**定案：允许恢复成根会话，父链只作历史事实。

## 不做什么

- **不加父会话守卫拒绝恢复（B 案）**：那需要新错误码或复用词并承担语义矛盾，属 L3；本卡已裁 A。
- **不新增错误码、不扩结果词表、不新增事件类型**；`protocol` 仍为 `1`。
- **不改读面十键**（`session/host.py::_session_entry`），不加 `capabilities.agent_team`，不碰 UI 与壳。
- **不改 `_scan_session_index` 的尾部闭合口径**：硬杀日志仍不索引，缺口留给 CLI `--resume`。
- **不做 roster / 消息队列的持久化**（ADR-0071 / ADR-0072 已裁：进程内、不承诺恢复），不做冷恢复、不引入 `subagent/descriptor` 等价物。
- **不改 `/messages` 的既有口径**：它只认活句柄，跨重启必须先 `/resume`（既有规格，见 design §3.2）。

## DSH 对照

- **DSH 这么做**：运行中的子会话在父日志里留 durable 的 `subagent/catalog` 事实，因此重启后仍可发现；冷恢复另有版本化的 `subagent/descriptor`（ADR-0071「已知代价」与「一手复核」两节，出处 `packages/subagent/subagent/README.zh.md` @ `fcc0ad46`）。
- **mini 版故意简化**：不写 `subagent/catalog`、不做冷恢复；重启后成员只以「已收尾会话」的身份留在列表里，活表与队列不恢复。代价已写进 ADR-0071，本 change 不放宽它，只把它的可观察后果钉成判据。

## 风险与代价

- 「成员可被恢复成根会话」意味着复活后它**没有 Lead**：旧父会话的 roster 里仍然没有它，它也不能再给旧队友发消息（`TEAM_TARGET_UNKNOWN`）。这是 A 案的确定性代价，写进规格，不留给下一个人猜。
- 已收尾**根**会话的取消面仍是 404（索引里有、但没有父链），与成员不同口径。本 change 不动它，也不写判据冻结它，只在 design §6 记为已知不一致。
- 判据会在「谁把恢复面改成拒绝」时立刻变红——这是本 change 的主要价值；代价是 A 案的取舍从此不许无证据地翻转。

## 规模

5 个文档 + 1 个测试文件 + 1 处注释，约 330 改动行（代码 0 行行为、注释约 8 行、测试约 240 行、规格与文档约 80 行），在单 PR ≤400 行 / ≤20 文件之内，不拆段。
