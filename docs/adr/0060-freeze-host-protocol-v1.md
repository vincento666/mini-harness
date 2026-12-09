# 冻结宿主协议 v1

决定**冻结宿主协议 v1**：以 `openspec/specs/host-protocol` 为规范源，钉住端点/方法、SSE 帧类别、状态码与错误码、`protocol`/`features`/`capabilities` 语义，并用 seam ⑥ 黑盒判据防止实现侧漂移。`protocol: 1` 是 v1 唯一标识：**加法兼容**（新增端点、ephemeral 帧、`features` 字符串、`capabilities` 键、带兜底的错误码）保持 `1`；**破坏性变化**（删改名、改既有状态码映射、改 `stream/end` 的 reason/code 语义、改三个开关的既有语义、新增 durable 事件类型）必须 `protocol` 加一并新立 ADR，同时命中时取破坏性。理由是壳 v1 是协议的第二个消费者，A④⑤ 定稿后再不冻结，壳与内核会在同一时间窗互相漂移；DSH 的一手协议库明确没有版本协商与兼容承诺，因此 mini 的版本纪律是**自定增强**。ADR-0058 遗留的 live-only `model/delta` / `reasoning/delta` 一并裁为**保留**。

**Considered Options**：① 只写文档不立判据（无法发现漂移，否）；② 用单一 `PROTOCOL.md` 替代 OpenSpec 规格（与规格-实现对账机制重复，否）；③ 做版本协商/多版本共存（v1 只有一个消费者，代价大于收益，否）；④ 把 `serve --stream` 一并冻结（调试面随 CLI 演进，否）；⑤ 把客户端 fail-loud 写进本规格（本仓库无法验证，否）。

**Consequences**：v1 生命周期内不能悄悄改协议；每次改冻结面都要先改规格与判据，破坏性变化要额外 ADR 与壳的 fail-loud 配合；新增 durable 事件类型的成本被显式化（现在必须加版本），这是 ADR-0058 已记录的前向不兼容的直接后果；代价是内核演进变慢，收益是壳可以按版本稳定实现。

**Known exceptions（不阻塞冻结，触发修复时另立 change）**：`SESSION_BUSY` 同时对应 409（DELETE 轮进行中）与 429（`/messages` 队列满），冻结面如实写双映射，`host-api` 的「固定对应」单值表述与之相抵；非静态/非工件的 405 是 `text/plain`，与「错误是 JSON 信封」不完全一致；`POST /commands {"name":"help"}` 会 500（既有 `execute_command` 缺口）。
