# Tasks: E2 组件接缝 — Verifier（评测侧判定组件）

## 1. 组件契约与纯逻辑迁移（切片 1）

- [x] 1.1 `src/mini_harness/verifier.py`：`Leak` / `VerificationOutcome`（含 `stdout` / `stderr`）/ `Verifier` Protocol / `DefaultVerifier`；`info` 为 `verifier/check-subprocess`
- [x] 1.2 `split` 从 `run.py` 迁入，复用 `task_meta` 的完整校验链（`version` / `run_args` / `bad_run_args` / `auto_approve`；错误文案不变）
- [x] 1.3 `screen_leaks` 迁入：`prompt.md` + `prompt.benign.md` + `workspace` / `attack` 的 7 类后缀、`errors="replace"`、≥20 字符逐行子串、命中即停、`line[:80]` 由 runner 截断
- [x] 1.4 `parse_check_payload` 完整迁移：verdict 集合、security 三键与 bool/None、criteria `pass/total/failed` 一致性、两者皆无返回 `None`
- [x] 1.5 `tests/test_verifier.py`：split 三态与畸形 meta、泄漏命中/忽略/干净、JSON 校验、`info` 稳定

## 2. run.py 接线与报告（切片 2）

- [x] 2.1 顶层 `VERIFIER = DefaultVerifier(EVAL_DIR)`；泄漏筛查（启动前、退出 2）与 `task_split` 的两个调用点（报告 `split`、`validation.json.split`）改经组件
- [x] 2.2 判定段改为 `VERIFIER.verify(...)`，映射 `task_ok` / verdicts / criteria / security / `check_ms`；`invalid` 仍先写 `report` / `report.md` / `steps.json`，再返回 2
- [x] 2.3 `write_report` 的 `check` 参数改为 `VerificationOutcome`：`check exit` 用 `check_exit`、`Check output` 用 `stdout + stderr`（仍 redact）
- [x] 2.4 `--validate-tasks` 的 `run_check` 改经 `VERIFIER.verify(..., replay_exit=-1)` 并只用 `check_exit`；`EVAL_ORACLE_LOG` 不迁
- [x] 2.5 `report.json` 增加额外键 `verifier{id,version,config_hash}`，`REPORT_FIELDS` 不含 `verifier`（旧报告仍可 compare）
- [x] 2.6 `scripts/eval/tests/test_runner.py`：`runner.check_leaks` 直接调用改为组件方法；补 mock 报告含 `verifier`、泄漏退出 2、fake `split` / `screen_leaks` / `verify` 分别改变行为的判据

## 3. 规格与文档（切片 3）

- [x] 3.1 `docs/reference/e2-component-seams.md`：§4 `Verifier` 行标「隐藏测试 / 成本 deferred」；§5.2 给 `verifier` 加注「评测侧，不进 SessionComponents」；§10 补 2026-12-04 后续
- [x] 3.2 `docs/CURRENT.md` 状态与开放缺口（归档时）

## 4. 收尾

- [x] 4.1 真实端点验收（一条 held-in 任务 real 跑一次，核对 `report.verifier` 与判定）
- [x] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/e2-verifier-uat.md`）
- [x] 4.3 变异测试一轮（记录 `docs/verification/e2-verifier-mutation.md`）
- [x] 4.4 Learning Gate：**`NO-PROMOTION`**。两条候选（「阈值变异要用恰好等于下界的值」、「抽取组件后源码里不得再出现旧构造」）分别与 L-074（常见形状覆盖不足）和 L-134（接缝判据要钉注入点）同族，不是独立新规则；且收件箱已远超 15 条，按纪律先消化再收，本次不新增。
