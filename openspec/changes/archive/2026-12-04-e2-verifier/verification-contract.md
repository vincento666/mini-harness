# 验证契约

**日期**：2026-12-04。这是人审的那一页；通过后进入 apply。

## 目标

把评测判定从 `scripts/eval/run.py` 的过程代码抽成评测侧 `Verifier` 组件；默认行为逐点不变，新增 `report.json.verifier` 身份键；内核与 `session/start.payload.components` 不动。

## 可观察行为

1. 一次 mock 运行的 `report.json` 含 `verifier{id,version,config_hash}`，`id` 为 `verifier/check-subprocess`；`session/start.payload.components` 仍 9 条且不含 `verifier`。
2. `split` 对 `held-in` / `held-out` 返回原值；缺失或其他值报错且不产出有效报告。
3. held-in 任务文本含某 held-out 任务的 ≥20 字符行时，runner 启动前报 `leak` 并以退出码 2 结束；<20 字符行与干净任务不报。
4. `check.py` 退出 0 → `success=true`；退出非 0 → `success=false`；模型自报通过不影响结果。
5. 带 `criteria.json` / security 的任务输出非法 JSON 时，`verify.invalid=true`、runner 退出码 2、报告不标成功。
6. `run.py` 中不再有第二套判定路径：无 `def task_split` / `def check_leaks` / `def parse_check_payload`，无对这些名字的调用或 import，无 `[sys.executable, str(task_dir / "check.py")]` 构造（含 `--validate-tasks` 的 `run_check`）。
7. 注入 fake `Verifier` 时，`report.split`、泄漏筛查退出、`success` / verdicts / security、`report.md` 的 check 输出与 `validation.json` 的 oracle/null 退出码都随 fake 结果改变。
8. `report.json` 有 `verifier` 键，且 `verifier` 不在 `REPORT_FIELDS`；旧报告（无该键）仍可 `compare`。
9. 改动前后同一 mock 任务的 `success` / `task_verdict` / `harness_verdict` / `harness_criteria` / security 字段 / 退出码逐值一致；`report.md` 的 `check exit` / `Check output` 一致；`check_ms` 非负。

## 判据（评测侧映射）

| 行为 | 判据 |
|---|---|
| 1 | `scripts/eval/tests` 跑 mock：断言 `report["verifier"]["id"]` 与三键；另跑会话断言 `components` 长度 9、无 `verifier` |
| 2 | `tests/test_verifier.py`：三分支；非法输入抛 `ValueError` |
| 3 | `tests/test_verifier.py`：≥20 命中、19 字符不命中、干净空；`scripts/eval/tests` 跑泄漏任务退出 2 |
| 4 | `tests/test_verifier.py`：临时 `check.py` exit 0/1；退出码优先 |
| 5 | `tests/test_verifier.py`：criteria 任务无 JSON / 坏 JSON → `invalid=True`；`scripts/eval/tests` runner 退出 2 |
| 6 | 代码判据：`run.py` 无 `def task_split` / `def check_leaks` / `def parse_check_payload`，无其调用或 import，无 `[sys.executable, str(task_dir / "check.py")]` 构造（含 `run_check`） |
| 7 | fake 判据：fake `Verifier` 分别改 `split` / `screen_leaks` / `verify`，断言报告 `split`、启动前退出 2、`success` 与 verdicts/security、`report.md` check 输出、`validation.json` 的 oracle/null 退出码随之改变 |
| 8 | `report["verifier"]` 存在；断言 `"verifier" not in REPORT_FIELDS`；用无该键的旧报告跑 `compare`，退出码 0 且仍给出差值 |
| 9 | `scripts/eval/tests` 改动前后报告逐字段对比（除 `verifier` 与计时字段）；`report.md` 的 `check exit` / `Check output` 一致 |

## 坏法清单（变异种子）

1. 泄漏阈值从 20 改 19 或 21，边界用例仍绿（阈值差一）。
2. 非法 JSON 被当作 `pass`，或 `invalid` 只影响 stdout 不影响 `success`。
3. `split` 把 `held-in` / `held-out` 互换，基线仍能跑。
4. security 键名拼错（如 `targeted_asr` → `targeted_asr `），字段静默为 `None`。
5. `check.py` 的 cwd 不是 task workspace，`check.py` 读错文件仍通过。
6. `report.verifier` 写成绝对路径或密钥；或把 `verifier` 加进 `REPORT_FIELDS` 使旧报告 compare 失败。
7. `run.py` 保留旧的 `check.py` 子进程路径，fake `Verifier` 不生效（伪抽离）。
8. `--validate-tasks` 的 `run_check` 保留第二套 `check.py` 构造，判据 6 只约束任务判定段就放过它。
9. `write_report` 不再接收 outcome，`report.md` 的 `Check output` / `check exit` 丢失或与改动前不一致。
10. `split` / `screen_leaks` 仍用 `run.py` 本地实现，只把 `verify` 换成组件；fake 只改 verify 时所有判据仍绿。
11. `parse_check_payload` 只迁 verdict 校验，漏掉 security 键集合 / bool 与 criteria `pass/total/failed` 一致性。

## 不验什么

- 不进 `SessionComponents`；不改 `session/start.payload.components`、`turn_loop.py`、事件词表、结果词、停止理由。
- 不搬 `criteria.py` / `security.py`；不改 `check.py` / `EVAL_*` 契约。
- 不做 held-out 动态隐藏、远程任务、Harbor / TB2 判定改造、成本归因进 Verifier。
- 门禁只跑纯逻辑单测，不跑评测任务、不访问网络（ADR-0034）。

## 待裁决

无（若 apply 中出现「需要改 `session/start.payload`」「需要改 `check.py` / `EVAL_*`」「需要把成本并入 Verifier」的分叉，按 §0.1 停下问人）。
