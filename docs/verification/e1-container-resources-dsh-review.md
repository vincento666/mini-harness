# e1-container-resources — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`：无 eval runner、无容器后端或资源字段（同 `e1-eval-runner-dsh-review.md`）。
- 外部一手：Harbor 0.27.0（`harbor download terminal-bench/terminal-bench-2`）与 TB2 `task.toml` 的 `[environment]`：`docker_image` / `cpus` / `memory_mb` / `storage_mb` `agent.timeout_sec`。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无 `env{}` / `infra_error` | 报告加 `env{backend,cpu,mem_limit,timeout_s,image_digest}` 与 `infra_error` / `infra_reason` / `infra_red` | `deferred`（无对照；字段 mini 自定） |
| 机制 | 无 Docker 执行 | `tb2_docker.py` 本地 Docker 路径转正 | `deferred`（无对照） |
| 资源 | 无 | 1x / 3x 由 `task.toml` 的 `cpus` / `memory_mb` 乘倍率 | `deferred`（无对照） |
| 语义 | 无 infra 与模型失败分离 | docker 不可用 → 退出 3 + `infra_error=1`，不计入模型失败 | `deferred`（无对照） |

## 明确不声称对齐 DSH 的部分

1. `env{}`、`infra_error`、1x/3x 是 E1 自建；不能写「对齐 DSH」。
2. 1x 基准取 `task.toml` 的 `environment.cpus` / `memory_mb`（缺省 1 / 2048），3x 为 3 倍；不做自动调参。
3. 只覆盖本地 Docker；Harbor 编排与云后端不在范围。
