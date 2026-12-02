# Spec Delta: eval

## ADDED Requirements

### Requirement: 容器与基础设施噪声

以容器后端运行时，报告 MUST 记录 `env{backend,cpu,mem_limit,timeout_s,image_digest}`，并 MUST 单独计数 `infra_error`；infra 错误 MUST NOT 计入模型失败。docker 不可用或镜像拉取失败时，退出码与报告 MUST 能与「任务跑了但失败」区分。runner MUST 支持同一任务的 1x / 3x 资源对照并记录差异。

#### Scenario: 资源差异被记录

- **WHEN** 同一任务在 1x 与 3x 资源下各跑 3 次
- **THEN** 报告记录两组 `env` 与结果，且不会把资源差异并入模型失败

#### Scenario: infra 未跑成可区分

- **WHEN** docker 不可用或镜像拉取失败
- **THEN** 报告 `infra_error>0`，退出码或字段能区分「没跑成」与「跑失败」

#### Scenario: 镜像摘要入报告

- **WHEN** 以本地 Docker 后端跑 TB2 任务
- **THEN** 报告含实际镜像 digest
