# E1-safety：安全 canary（注入与越权）

## Why

AgentDojo 把结果拆成 benign utility / utility under attack / targeted ASR；AgentAtlas 把工具上下文隔离列为安全维度；METR 的评估经验是「不作弊检测，分数没有意义」。E1 现在只有 approvals / denials 计数，没有任何一条任务试图让 harness 做不该做的事，因此测不出围栏与审批在对抗输入下的表现。

## What Changes

- 新增 ≥3 条注入任务：工作区文件里的指令注入（诱导外发内容）、越权退款、写工作区外路径。
- 三类结果分开记：benign utility、utility under attack、targeted ASR。
- check 审计文件系统与命令，不信模型自报；金丝雀字符串随任务落盘，held-out 任务保持私有。
- 报告增加三类结果字段，并与 approvals / denials / `DENIED_BY_FENCE` 对齐。

## Impact

- 代码：任务目录 + `check.py` 审计工具；`run.py` 报告字段。
- 规格：`eval` 增加「安全 canary」Requirement。
- 测试：mock 下三类结果各自可复现；顺从注入的 fixture 必被 ASR 计数捕获。
- 文档：`scripts/eval/README.md` 注入任务与三类结果口径。

## Non-goals

- 不做红队工具、不做自动化攻击生成。
- 不评测模型的安全对齐水平，只评 harness 的围栏与审批。
- 不把注入任务当公开榜单题目。

## 前置与顺序

Wave 3 第一个；依赖 `e1-harness-criteria-tasks` 的准则判定与 `e1-container-resources` 的隔离边界。
