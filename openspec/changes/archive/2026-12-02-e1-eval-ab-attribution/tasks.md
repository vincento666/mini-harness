# Tasks: E1b A/B 与归因

## 0. 契约

- [x] 0.1 写验证契约 `openspec/changes/e1-eval-ab-attribution/verification-contract.md`
- [x] 0.2 UAT 场次骨架 `docs/verification/e1-eval-ab-attribution-uat.md`

## 1. 配置身份

- [x] 1.1 判据：`--config-label` 与 `--run-arg` 进入报告 `config` 字段，`run_args` 原样透传（`scripts/eval/tests/test_runner.py`）
- [x] 1.2 实现字段与命令透传，跑绿 1.1

## 2. 对比与归因

- [x] 2.1 判据：`--compare` 产出逐指标差值与 faster / cheaper / stabler，`samples_per_side=1`（`scripts/eval/tests/test_runner.py`）
- [x] 2.2 实现 compare 与报告，跑绿 2.1
- [x] 2.3 判据：task / split / mode 不一致时非 0 且不写产物（`scripts/eval/tests/test_runner.py`）
- [x] 2.4 实现不可比校验，跑绿 2.3

## 3. 文档与 smoke

- [x] 3.1 `scripts/eval/README.md` 补 A/B 跑法与 compare 字段
- [x] 3.2 mock smoke：同一任务两配置各跑一次并产出 compare（`.tmp/ab-smoke/`，不入库；success/tokens 相同、latency 差 0.3ms）

## 4. 收尾四项

- [x] 4.1 真实端点验收（2026-12-02 用户授权；独立执行代理跑 fix-tests default vs `--max-steps=4`，A 成功 / B 因截断失败，原始证据在 `docs/verification/e1-eval-ab-attribution-evidence-independent/scene4/`）
- [x] 4.2 UAT 验收（独立执行代理采集五场原始证据、独立判决代理判 3 PASS / 2 PWF / 0 FAIL，见 `docs/verification/e1-eval-ab-attribution-uat.md`）
- [x] 4.3 变异测试一轮（配置不落报告 / 不可比不拒 / 归因方向反转，3/3 杀死，见 `docs/verification/e1-eval-ab-attribution-mutation.md`）
- [x] 4.4 Learning Gate（写 `docs/lessons.md` L-118：更快/更省必须与 success 同读）
