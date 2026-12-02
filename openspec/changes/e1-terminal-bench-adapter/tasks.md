# Tasks: E1a Harbor adapter 最小契约

## 0. 决策与契约

- [x] 0.1 DSH 一手复核：官方无 eval adapter / Harbor 集成，结论 `无对照`，记 `docs/verification/e1-terminal-bench-adapter-dsh-review.md`
- [x] 0.2 写验证契约 `docs/verification/e1-terminal-bench-adapter-contract.md`（入口、路径、超时、凭据、判定边界）
- [x] 0.3 UAT 场次骨架 `docs/verification/e1-terminal-bench-adapter-uat.md`
- [x] 0.4 人裁：Docker smoke 在本机 deferred，是否接受先合契约与本地 smoke（2026-12-02 改为容器内直接调用 adapter 执行，产物在 `docs/verification/e1-terminal-bench-adapter-evidence/`）

## 1. 实现（seam ⑥ 之外，不进四道门禁）

- [x] 1.1 判据：adapter 缺 instruction 时非 0 且错误可读（`scripts/eval/tests/test_harbor_adapter.py`）
- [x] 1.2 实现参数解析与 instruction 读取，跑绿 1.1
- [x] 1.3 判据：mock 运行后 `--logs-dir` 有 JSONL 与 `agent_result.json`，退出码与子进程一致（`scripts/eval/tests/test_harbor_adapter.py`）
- [x] 1.4 实现子进程调用、日志复制与结果文件，跑绿 1.3
- [x] 1.5 判据：`--timeout-sec` 超时后 `timed_out=true` 且立即返回；日志中密钥被 redact（`scripts/eval/tests/test_harbor_adapter.py`）
- [x] 1.6 实现超时与 redact，跑绿 1.5（4 passed）

## 2. 文档

- [x] 2.1 `scripts/eval/README.md` 补 adapter 跑法与边界
- [x] 2.2 `docs/reference/eval-runner.md` 标注最小契约已实现、Docker smoke deferred

## 3. 收尾四项

- [x] 3.1 真实端点验收（容器内跑 1 个 mock smoke + 1 个真实任务；2026-12-02 产物在 `docs/verification/e1-terminal-bench-adapter-evidence/scene3`、`scene4`）
- [ ] 3.2 UAT 验收（人跑，手册见 `docs/verification/e1-terminal-bench-adapter-uat.md`）
- [ ] 3.3 变异测试一轮（至少：超时不杀、密钥未脱敏、adapter 自判 success）
- [ ] 3.4 Learning Gate
