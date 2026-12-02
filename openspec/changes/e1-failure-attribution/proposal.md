# E1-attribution：失败归因

## Why

E1 的 compare 只有「更快 / 更省 / 更稳」三问，没有失败类别，无法回答「为什么 B 比 A 好」。MAST 给出 14 类失败模式（人标 κ=0.88），TB2 用 LLM judge 照它分类 κ=0.93；AgentRewardBench 同时警告规则评审 recall 55.9%、LLM judge precision ≤70%，所以 judge 必须对人标校准，不能替代规则。

## What Changes

- 规则标注器（MAST-lite 5 类）：step repetition、premature termination、no verification、loss of context、reasoning-action mismatch；从 JSONL 派生 `failure_tags[]`。
- 可选 LLM judge：必须先在 50 条人标子集上达到 κ≥0.7 才允许写进报告，且与规则并列而非替代。
- compare attribution 扩展为「哪条准则 / 哪类失败」，保留原三问。

## Impact

- 代码：`scripts/eval/attribute.py`（规则）+ `run.py` 报告字段；judge 可选路径默认关闭。
- 规格：`eval` 增加「失败归因」Requirement。
- 测试：fixture 轨迹逐类精确命中；κ 低于阈值时字段 null。
- 文档：`scripts/eval/README.md` 规则类别与 judge 校准门槛。

## Non-goals

- 不做全自动根因分析，不替代人读报告。
- 不在未校准时把 judge 输出当结论。
- 不新增前端面板。

## 前置与顺序

Wave 2 第二个；依赖 `e1-harness-criteria-tasks` 的准则字段，归因可作为准则失败的原因子集。
