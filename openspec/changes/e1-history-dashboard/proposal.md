# E1-history：评测历史与回归视图

## Why

HAL 与 Reliability Dashboard 的价值不在单次分数，而在跨版本趋势；Anthropic 的 evals 指南强调「监控评测饱和而非模型饱和」。E1 的报告按日期目录散落，没有聚合，无法回答「这个 commit 把 E1 跑退了吗」，也无法看出任务是否已经全员通过、失去分辨力。

## What Changes

- 新增 `scripts/eval/history.py`：聚合所有 `report.json` → `history.json` + 单页 HTML（按任务 / 按 commit / 按 harness 配置）。
- 同 commit 的多次运行按 trial 聚合，不重复计数；缺字段的旧报告跳过并计数。
- 新增 `--baseline <report>` 差分，advisory 不阻断，输出成功率与成本变化。
- 页面直接呈现天花板效应与基础设施错误占比。

## Impact

- 代码：`scripts/eval/history.py`；`run.py` 不改报告格式。
- 规格：`eval` 增加「评测历史与回归视图」Requirement。
- 测试：聚合去重、旧报告跳过、baseline 差分方向。
- 文档：`scripts/eval/README.md` 生成与查看方式。

## Non-goals

- 不做公开榜单、不做跨项目对比。
- 不把 baseline 差分变成阻断门禁。
- 不引入数据库，输入仍是 `docs/verification/eval/**/report.json`。

## 前置与顺序

Wave 3 第三个；依赖 Wave 1 的 digest 与 Wave 2 的准则 / 成本字段才能做有意义的趋势。
