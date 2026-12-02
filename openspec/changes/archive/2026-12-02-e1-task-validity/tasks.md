# Tasks: E1 任务有效性

## 0. 契约与骨架

- [x] 0.1 验证契约落 `docs/verification/e1-task-validity-contract.md`（oracle 协议、null 判据、digest 口径）
- [x] 0.2 UAT 场次骨架落 `docs/verification/e1-task-validity-uat.md`

## 1. oracle 与 null

- [x] 1.1 为 10 个任务各写 `oracle/solve.py`；判据：`--validate-tasks` 下 oracle 全过（scripts/eval 自测）
- [x] 1.2 `--mode null` 不调模型与工具直接结束；判据：任一任务 null 时 check 退出非 0
- [x] 1.3 `--validate-tasks` 写 `validation.json`（task/oracle_exit/null_exit/digest/verdict）

## 2. digest 与比对

- [x] 2.1 `meta.json` 加 `version`；digest 覆盖 prompt + workspace + check，现算不落 meta
- [x] 2.2 报告记录 digest；`--compare` 对 digest 不一致拒绝并退出非 0
- [x] 2.3 篡改 oracle 或删除输入后 `--validate-tasks` 必红（变异）

## 3. 收尾四项

- [x] 3.1 真实端点验收（至少 1 个任务经 oracle / null / 真实三层一致）
- [x] 3.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-task-validity-uat.md`）
- [x] 3.3 变异测试一轮（oracle 篡改、null 误判、digest 漏算）
- [x] 3.4 Learning Gate
