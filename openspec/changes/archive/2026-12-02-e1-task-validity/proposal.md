# E1-validity：任务有效性（oracle / null / digest）

## Why

E1 现在的 check.py 只回答「模型做对了没有」，没有证据回答「这题是否可解」「不做是否也会过」。TB2.1 持续校验后发现约 1/3 任务有缺陷，ABC 实测 10 个热门基准里 7 个任务有效性有缺陷。没有这两条基线，后面的统计与准则任务都建立在不可信的任务上。

## What Changes

- 每个任务新增 `oracle/solve.py`：在隔离工作区里执行确定性解法，跑完后 `check.py` 必过。
- runner 新增 `--mode null`：不调模型、不调工具直接结束，`check.py` 必不过。
- 新增 `--validate-tasks`：逐任务跑 oracle 与 null，产出 `validation.json`（task / oracle_exit / null_exit / digest / verdict）。
- `meta.json` 新增 `version`（任务语义/格式版本）；digest 不落 meta，在 `--validate-tasks` 与每次运行时对 prompt + workspace + check 按路径排序现算，写入 `validation.json` 与报告；`--compare` 两侧 digest 不同时拒绝。
- 作弊审计：oracle 不得改写 `check.py`；check 拒绝「不读输入直接写期望输出」的已知形态。

## Impact

- 代码：`scripts/eval/run.py` 增加验证入口与摘要；任务目录增加 `oracle/`。
- 规格：`eval` 增加「任务有效性验证」Requirement。
- 测试：`scripts/eval/tests/test_runner.py` 增加 oracle/null/digest 判据；不进门禁。
- 文档：`scripts/eval/README.md` 增加验证跑法；`docs/reference/eval-task-sources.md` 记录 digest 口径。

## Non-goals

- 不做公开任务库、不把验证挂进 pre-commit 或四道门禁。
- 不引入 LLM judge 判任务有效性。
- 不重写已有任务的 check 语义，只补 oracle 与 null 基线。

## 前置与顺序

Wave 1 第一个；`e1-repeat-statistics` 与 `e1-budget-cost` 的 compare 判据依赖本 change 的 digest。
