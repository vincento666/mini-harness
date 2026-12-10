# shell-s0-skeleton — 契约与对齐复核（第 1 轮）

**日期**：2026-12-10。复核者：独立上下文子代理（只读，未参与撰写）。输入：change 的 proposal / design / spec / tasks / contract、PRD 相关节、`host-protocol` / `host-stream-sync` / `host-api` 主规格、`cli/host.py` 的 `_events` / `_history_events`、DSH 十项清单、`devops-loop.md` §0.4。

## 裁决

**GAPS**（无 blocker，5 条 major）。已按下列处置修改契约/规格/设计，进入第 2 轮复核。

## 六项检查

| # | 项 | 结论 | 发现与处置 |
|---|---|---|---|
| ① | 可追溯 | GAP → 已修 | spec 的发送/排队与安全渲染在 tasks 无对应切片。加 Composer/排队切片与集成切片（无 `dangerouslySetInnerHTML`、纯文本渲染）；契约补 F2/F13 行为与判据。 |
| ② | 可证伪 | GAP → 已修 | **首次全量用 `?from=0` 会丢 `seq=0`**（`/events` 的 `from` 排他，`_cursor` + `seq > after`）。改为「不带游标的 `/events`」；只读回放仍用 `/history/events?from=0`（含 0）。**重连带 `?from=` 会压过 `Last-Event-ID`**：规格明确重连 URL 不带 `from`。**回放游标初值**：明确为 -1，禁止用 `snapshot.last_seq` 初始化；补 scenario「全量回放含 seq 0」。 |
| ③ | 坏法覆盖 | GAP → 已修 | 坏法增至 7 条：丢 `seq=0`、重连保留 `from`、游标初值错、只读误用活流（其终止是 `session_ended` 而非 `history_complete`）。 |
| ④ | 范围 | GAP → 已修 | `DELETE` 只写 `session/end`，句柄与列表项保留（`close_session` + `GET /sessions`），规格原写「从列表移除」错误。改为「列表项仍在、转 ended、当前选中回空态」。另补 `depth > 0` 子会话不入左栏（PRD §3.4/OQ13）。 |
| ⑤ | 可读 | PASS | 目标一句可读；2000 口径（带 `id`、`assistant/chunk` 不计）与 PRD D9 一致。 |
| ⑥ | 对齐 | GAP → 已修 | design §7 对无一手赋值点的项补「无对照」并给单一结论；见下表。 |

## DSH 十项

| # | 结论 | 依据 / 无对照 |
|---|---|---|
| 1 形状 | aligned | `packages/client/ui-conversation` README：客户端消费事件流；帧形状照冻结协议 |
| 2 机制 | aligned | resident shell + 单 store / 单 reducer（同上 README） |
| 3 语义 | aligned | `stream/end` 语义见 `host-protocol`；fail-loud 无 DSH 赋值点，对照只覆盖协议段 |
| 4 不变量 | aligned | 无对照：A/F 是 mini 自身不变量，非 DSH 机制 |
| 5 面 | aligned | 官方产品页可见 trajectory 视图；无源码赋值点（声明级） |
| 6 失败 | simplified | 无一手对照（未找到断线重连/离线队列赋值点）；mini 无离线队列 |
| 7 组合 | simplified | repo README 声明 UI 按域拆包、slot 注册（`packages/client/ui-*`）；mini 不插件化 |
| 8 资源 | simplified | 无一手对照（未见虚拟化赋值点）；mini 2000 事件轮对齐折叠且不可展开 |
| 9 信任 | simplified | 二手（本地逆向报告）：桌面壳令牌不进渲染层；mini token 存 localStorage（OQ8） |
| 10 回放 | deferred | 无一手对照；客户端回放义务由 mini/PRD 自定，S1 再核 |

## 需人裁

四项 simplified 需人确认（均已在 PRD 记录）：无离线发送队列、不做插件化 UI、分页折叠不可展开、token 存 localStorage（OQ8）。已写入 proposal「人裁」与契约「待裁决」。

## 第 2 轮（2026-12-10，人裁切 React 与架构约束之后）

- **裁决**：GAPS。第 1 轮 5 条 major 全部闭合（from=0 丢 seq0、重连带 from、DELETE 后列表、子会话、tasks/契约覆盖）；旧栈痕迹：无。
- **新发现**：① 边界扫描清单漏了 `EventSource` / `setInterval`，且 runtime 禁框架、components 越层 import、stores 取数/定时器没有扫描或场景；② PRD F3 依赖行仍写 `from=0`，与 v0.10 纠正矛盾；③ 契约行为表缺 Composer 发送/排队；④ 坏法 #1/#6 挂错行为。
- **处置**：`shell/ARCHITECTURE.md` 与 spec 的扫描清单扩到 core/runtime/components/stores 四层并补「越层 import」；PRD 所有活流 `from=0` 改为无游标（仅 `/history/events` 保留 `from=0`）；契约补 Composer 行与坏法映射；tasks 1.1/1.25 同步扫描清单。
- **结论**：修复后未再跑第 3 轮（同一契约上限两轮），连同四项 simplified 一起交人审裁决。

## 备注

proposal 引用的本文件已落盘；第 2 轮后所有 known GAP 均已处置，无遗留 blocker。
