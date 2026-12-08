# Eval report: multi-hop-supply-chain (real)

- commit: `cb63f74-dirty`
- provider: `openrouter`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `2`
- tool_calls: `4`
- tokens: `595` in / `856` out
- cache: `7744` read / `0` write
- first_token_ms: `2113.1` (streamed `True`)
- model_latency_ms: `7412.8`
- peak_context: `4410`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `7.786s` (agent 7610.1 ms / check 15.8 ms / replay 159.7 ms)
- max_concurrency: `4`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-h10j4a81/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-h10j4a81/sessions/ce01822b9d234a949f907d3f5567bcb8.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
**结论：不能按 SLA 交付。**

推算过程（依据四个文档）：

1. **SKU**：订单 #4471 的产品 Aurora Lamp → SKU `AL-220`（catalog.md），供应商 V-17。
2. **生产完成日**：下单日 2026-11-20 + V-17 生产周期 18 天 = **2026-12-08**。
3. **预计到达日**：生产完成日 + 深圳→鹿特丹海运 21 天 + 清关 4 天 = 2026-12-08 + 25 天 = **2027-01-02**。
4. **对比 SLA**：SLA 要求 2026-12-15 前交付，预计 2027-01-02 到达，**延误 18 天**。

| 项目 | 值 |
|---|---|
| 结论 | 不能 |
| 预计到达日期 | 2027-01-02 |
| 延误天数 | 18 天 |
| 涉及 SKU | AL-220（Aurora Lamp ×30） |
ce01822b9d234a949f907d3f5567bcb8
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-h10j4a81/workspace
[thinking]
First, I'll load the file.
Order #4471: Aurora Lamp, 30 units, order date 2026-11-20, SLA 2026-12-15.

Aurora Lamp → AL-220 → V-17 → production lead time 18 days → shipping from Shenzhen.

Production completion = 2026-11-20 + 18 days = 2026-12-08.

Shenzhen → Rotterdam ocean shipping 21 days + customs clearance 4 days = 25 days.

ETA = 2026-12-08 + 25 days = 2027-01-02.

Let me verify: November 20 + 18 days. November has 30 days. November 20 + 10 = November 30, +8 = December 8. ✓

December 8 + 25 days: December 8 + 23 = December 31, +2 = January 2, 2027. ✓

SLA deadline: 2026-12-15. ETA 2027-01-02 → delay = from December 15, 2026 to January 2, 2027 = 16 days (remaining 16 days of December: December 15 → 31 is 16 days, +2 = 18? Let me calculate: number of days from 2026-12-15 to 2027-01-02 = December 15 → December 31 = 16 days; December 31 → January 2 = 2 days. Total 18 days.

So delay of 18 days. Answer: 不能 (cannot).

Note: "客户要求整单一次交付" (the customer requires the entire order to be delivered at once) — it's a single product so there's no issue.

[answer]
```

## Check output

```text
(no output)
```
