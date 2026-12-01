# Tasks

## 0. 调研与人裁（未开始）

- [x] 0.1 DSH 一手复核：官方仓库与文档是否提供 eval runner / 任务定义 / held-out；结论只用 aligned / simplified / deferred / 无对照，产物 `docs/verification/e1-eval-runner-dsh-review.md`
- [x] 0.2 评测集选型：Terminal-Bench 适配面与 Docker 需求，产物 `docs/reference/eval-runner.md` 的「外部集」一节
- [x] 0.3 人裁五项（2026-12-01：`docs/verification/eval/<date>`；子进程 `minihns run`；runner 检查 + 人复核；三任务全跑；Terminal-Bench 另立 change）
- [x] 0.4 写验证契约并通过契约复核（六项检查 + DSH 十项；二轮 GAPS 修正后由人裁接受，2026-12-01；记录 `docs/verification/e1-eval-runner-contract-review.md`）
- [x] 0.5 UAT 场次骨架：`docs/verification/e1-eval-runner-uat.md`

## 1. Runner 骨架（`scripts/eval/`，不进七个 seam 的门禁）

- [x] 1.1 判据：`uv run python scripts/eval/run.py --task fix-tests --mode mock` 产出 `report.json`；未知任务退出码非 0 且错误可读；仓库工作区不被修改（`scripts/eval/tests/test_runner.py`）
- [x] 1.2 实现任务发现、workspace 复制与隔离，跑绿 1.1
- [x] 1.3 判据：adapter 用 `minihns run` 子进程执行 prompt，会话结束后从 JSONL 读出 steps / tool_calls / tokens；不新增内核事件（`scripts/eval/tests/test_runner.py`；mock 实测 steps=3 / tool_calls=2 / tokens=45/15）
- [x] 1.4 实现 adapter，跑绿 1.3
- [x] 1.5 判据：`report.md` / `report.json` 字段齐全（含 `first_token_ms`）、不含密钥、`replay` 结果被记录；同一输入重复运行的 mock 读数一致（`scripts/eval/tests/test_runner.py`；6 passed）
- [x] 1.6 实现报告生成，跑绿 1.5

## 2. 三个任务

- [x] 2.1 `fix-tests`：单文件两个 TODO + `pytest`；check 判测试通过与被改文件数
- [x] 2.2 `cross-file-answer`：三份文档 + 综合问题；check 判关键事实与读取次数
- [x] 2.3 `small-refactor`：两文件各改一处 + 一次 `bash` 跑测试；check 判测试通过与工具调用数
- [x] 2.4 mock 模式三任务全跑通，报告落盘

## 3. 真实基线与 held-out

- [x] 3.1 判据：held-in / held-out 标记进入任务清单与报告；held-out 的 prompt / check 不出现在模型上下文；泄漏筛查有明确结论
- [x] 3.2 实现划分与筛查检查，跑绿 3.1
- [x] 3.3 真实基线：OpenRouter `qwen/qwen3.8-27b` 三任务全跑（held-in + held-out 分列），报告落 `docs/verification/eval/<date>/`
- [x] 3.4 判据：同 commit / 同任务 / 同模式的重复运行指标可比较；`replay` 退出 0
- [x] 3.5 跑绿 3.4 并记录首次基线数字

## 4. 文档

- [x] 4.1 更新 `scripts/eval/README.md`：跑法、任务格式、报告字段、mock / real 边界
- [x] 4.2 写 `docs/reference/eval-runner.md`：三层形状、held-out、Terminal-Bench 选型与不做什么

## 5. 收尾四项

- [x] 5.1 真实端点验收（qwen3.8，三任务 mock + 三任务真实基线，按 held-in / held-out 分列）
- [x] 5.2 UAT 验收（人跑一次 runner 并读报告；E1 不判功能正确性）——2026-12-01 两轮独立子代理：第二轮 30 字段，场 1/2/3/4/6 通过，场 5 补三次真实重复后 PASS WITH FINDINGS（同代码重复，非 A/B；成本按人裁不判）
- [x] 5.3 变异测试一轮（至少：任务 check 被绕过、报告少字段、mock 不确定、泄漏筛查失效）
- [x] 5.4 Learning Gate
