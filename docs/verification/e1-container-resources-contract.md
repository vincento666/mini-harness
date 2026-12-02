# e1-container-resources 验证契约

**状态**：2026-12-02 实现前冻结。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 1. env 字段

`tb2_docker.py` 的报告新增：

```json
"env": {
  "backend": "docker",
  "cpu": 1.0,
  "mem_limit": "2048m",
  "timeout_s": 900.0,
  "image_digest": "sha256:…"
}
```

- `cpu` / `mem_limit`：本次实际传给 `docker run` 的值（1x 取 `task.toml` 的 `environment.cpus` / `memory_mb`，缺省 1 / 2048）。
- `timeout_s`：`[agent].timeout_sec`。
- `image_digest`：容器创建后 `docker image inspect --format '{{.Id}}' <image>` 的 `sha256:…`；拿不到且创建成功 → 记 `infra_error`。

## 2. 1x / 3x

- CLI `--resources 1x|3x`（默认 `1x`）。
- `3x`：`cpu = base_cpu * 3`，`mem_limit = f"{base_memory_mb * 3}m"`。
- `docker run` 必须带 `--cpus <cpu>` 与 `--memory <mem_limit>`。
- summary 记录两组 `env` 的 `resources` 倍率与结果差异；不把差异并入模型失败。

## 3. infra 错误

- 触发点：docker 可执行文件不存在 / daemon 不可用 / 镜像不存在或拉取失败（`docker run` 非 0）、digest 取不到。
- 行为：仍写 `report.json`，字段 `success=false`、`infra_error=1`、`infra_reason`（`docker_unavailable` / `image_unavailable` / `digest_unavailable`）、`agent_exit=-1`、`verifier_exit=-1`、metrics 全 0；进程退出码 **3**。
- `agent_timed_out` 与 verifier 非 0 不算 infra：前者是 agent 超时，后者是任务失败。
- `infra_red = infra_error > 0`；summary 的 `infra_errors` 为计数、`infra_red = infra_errors > 0`。
- 可测性：CLI `--docker-binary`（默认 `docker`），UAT 用 `/bin/false` 模拟不可用，不需要停 daemon。

## 4. 必须成立的验收判据

1. 正常 Docker 路径：`env` 五键齐全，`image_digest` 非空，`infra_error=0`，退出 0。
2. `--resources 3x`：`cpu` 与 `mem_limit` 为 1x 的 3 倍，且出现在 `docker run` 参数里。
3. `--docker-binary /bin/false`：退出 3，报告 `infra_error=1`、`infra_reason=docker_unavailable`、`success=false`，且 `failure` 类字段不被写成模型失败。
4. 镜像摘要在两个资源档位下都存在。
5. 1x / 3x 各跑一次同一 TB2 任务（`fix-git`），两份报告可并排比较 env 与 success。
6. summary 在任一 trial `infra_error=1` 时 `infra_red=true`。

## 5. 变异（收尾）

- `infra_error` 写成 `success=false` 的普通失败（退出 0）、digest 恒为 null、3x 倍率写死 1x、summary 的 `infra_red` 恒 false——每个至少被一条测试杀死。

## 6. 不验证什么

- 不做云后端、不做自动重跑策略、不改 TB2 题目与 verifier。
- `storage_mb` 不映射为 Docker 参数（核心里没有可移植实现），只在 `env` 外保留原文时说明。
- 不把 Docker 路径接入四道门禁；真实端点一次性跑两档。
