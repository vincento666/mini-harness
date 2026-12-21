---
Status: superseded
Superseded-by: 0072-statusbar-rate-is-ttft-tpot-only.md
---

# 壳的流式速率在步末计算，不做流中估算

> 2026-12-21 被 [ADR-0072](0072-statusbar-rate-is-ttft-tpot-only.md) 取代：统计行改为一律显示会话级 TTFT 与 TPOT，思考/正文分列删除；本份「步末算速率、不流中估算」的理由仍成立，保留供追溯。

Web 壳 S3 不实现 PRD F12 的「最近 3s delta 指数平滑」：chunk 只有文本增量、没有 token 数，没有 tokenizer 就无法给出真实 tok/s。实现改为流式中显示 `…`，该 step 定稿后用 `model/response.usage.output ÷ (首末 chunk 时间差)` 显示步速率；它只是观测值，预算判断与精确账单仍以 `minihns usage` / `usage` 四桶为准。

**Considered Options**：① 流中用字符数/4 近似（形态接近 PRD，但数值不是 token，会误导，否）；② 引入 tokenizer 依赖（增加运行时依赖与包体积，且不同模型分词不一致，否）；③ 步末用真实 usage 与实测时长计算（流式中缺速率，但数值可信、零新依赖，采用）。

**Consequences**：流式过程中看不到速率，与 PRD P0 的实时形态有差距；换来的是不引入新依赖、不伪造数字。若将来协议在 chunk 上提供 usage 或壳引入可信 tokenizer，可升级为流中平滑，届时以新 ADR 取代本份。
