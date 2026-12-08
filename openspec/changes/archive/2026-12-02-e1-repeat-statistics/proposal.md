# E1-stats：重复运行与统计推断

## Why

单次运行没有误差棒。HAL 的 pass@3 与 pass^3 可以差一倍；朴素标准误在大模型评测里能低估 3 倍。E1 现在的 `--repeat` 只出 count/mean/std/min/max，`--compare` 写死 `samples_per_side=1` 并自述「非统计显著」，A/B 的「更快 / 更省 / 更稳」无法分辨真实差异与噪声。

## What Changes

- `summary.json` 增加任务级 95% CI（bootstrap；n 小时用 Wilson）、`pass^k`（k 次全过）、`pass@k` 无偏估计。
- `--compare` 接受两份 summary：对每个指标做配对 bootstrap 差值 CI，输出方向性结论（faster / cheaper / stabler 各带 CI）。
- `samples_per_side=N` 真实写入报告；报告给出检验力说明：分辨 10 pp 差异大约需要多少 trial。
- 缺 CI 字段的旧 summary 被 compare 拒绝并退出非 0。

## Impact

- 代码：`scripts/eval/run.py` 的 summary / compare 路径；不新增加依赖（`statistics` + 自写 bootstrap）。
- 规格：`eval` 增加「统计推断」Requirement。
- 测试：`scripts/eval/tests/test_runner.py` 增加 A=B、注入 10 pp、缺 CI 三组判据；不进门禁。
- 文档：`scripts/eval/README.md` 增加 CI / pass^k / 检验力说明。

## Non-goals

- 不做自动显著性裁决，不因 CI 自动判定「更好」。
- 不做多模型排名，不引入 Bayesian 层级模型。
- 不改变 `report.json` 的单次运行字段语义。

## 前置与顺序

Wave 1 第二个；依赖 `e1-task-validity` 的 digest 保证同一任务可比。
