# E1-container：容器、资源与基础设施噪声

## Why

Anthropic 实测：同模型同任务，只改资源与时限配置在 TB2.0 就差 6 pp（p<0.01），执行错误率压到 0.5% 才可信；HAL 报告部分基准约 40% 的运行遭遇环境错误。E1 现在本机裸跑、无资源字段，infra 错误与模型失败混在同一个 `success=false` 里，无法判断「没跑成」与「跑失败」。

## What Changes

- `tb2_docker.py` 的本地 Docker 路径转正，并补 Harbor Docker smoke 的可复现入口；镜像 digest 入报告。
- 报告新增 `env{backend,cpu,mem_limit,timeout_s,image_digest}`。
- 新增 `infra_error` 计数，不计入模型失败；同一任务 infra_error 超阈值时报告标红。
- 支持 1x / 3x 资源对照跑法，差异被记录而不是吞掉。

## Impact

- 代码：`scripts/eval/tb2_docker.py`、`run.py` 的报告字段；不改内核执行路径。
- 规格：`eval` 增加「容器与基础设施噪声」Requirement。
- 测试：docker 不可用 vs 任务失败的退出码与报告区分；资源参数透传。
- 文档：`scripts/eval/README.md` 后端与资源字段说明。

## Non-goals

- 不做云执行后端（Daytona 等）。
- 不做自动重跑策略学习；只记录与阈值标红。
- 不改 TB2 题目内容与 verifier。

## 前置与顺序

Wave 2 第三个；依赖 `e1-harness-criteria-tasks` 的准则字段来区分「准则失败」与「infra 未跑成」。
