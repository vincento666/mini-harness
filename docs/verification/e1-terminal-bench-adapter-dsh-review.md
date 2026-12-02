# e1-terminal-bench-adapter — DSH 一手对照

**结论**：`无对照`。

- DSH 官方仓库与站点只提供最小运行环境与 benchmark 场景说明（`deepseek-ai/deepseek-harness@841f76d`，<https://www.deepseek.com/harness/en/>），没有 eval adapter、Harbor 注册方式或外部数据集集成。
- 本 change 的适配面来自 Harbor / Terminal-Bench 2.0 的公开形状（`instruction.md`、`environment/Dockerfile`、`tests/test.sh` 写 reward、`/logs/agent` 与 `/logs/verifier` 分离），不是对 DSH 的照抄。
- 因此不存在「DSH 这么做 / mini 简化」的分叉，也没有需要落 ADR 的简化代价；边界按 `docs/reference/eval-runner.md` 的「推荐接入方向」执行。
