---
Status: accepted
---

# ADR-0077：统计行只留 TTFT 与 TPOT，不再分列思考/正文速率

统计行只保留两项时延事实：`TPOT {N} tok/s`（会话内已定稿步的 `output` 之和 ÷ 各步生成秒数之和）与 `TTFT {值}`（已完成步「`model/request` → 首个 `assistant/chunk`」的均值），删除按 `reasoning-delta` / `text-delta` 首末边界分列的「思考 R tok/s · 正文 T tok/s」；轨迹页的步级速率同理只给该步总数。理由是分列依赖两类 delta 都存在且边界可测，片段缺失时同一会话会在两种口径之间来回切换，而 TTFT/TPOT 只由既有 durable 记录与 `model/response.usage` 算出，不引入 tokenizer、不按字符数估算，字段与 provider 无关。代价是看不到思考与正文各自的生成速度，换来界面、规格与实现只有一套口径。

**Considered Options**：① 保留分列（两套口径并存，规格与界面都难收敛，否）；② 流中按字符数/4 估算（数值不是 token，会误导，否）；③ 只留 TTFT/TPOT（采用）。

**Consequences**：思考与正文的相对快慢只能在事件时间线里按 delta 时刻自行观察；若将来协议在 chunk 上提供 usage 或引入可信 tokenizer，可另开 ADR 恢复分列，届时以新份取代本份。
