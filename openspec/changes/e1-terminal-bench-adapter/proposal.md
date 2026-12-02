# E1a：Terminal-Bench / Harbor 适配最小契约

## Why

`docs/reference/eval-runner.md` 已定外部集的接入方向：**Harbor 外层 + mini agent adapter**。Harbor 负责容器生命周期、镜像构建、`tests/test.sh` 与 reward；mini 只负责在容器里接收 instruction、跑 `minihns run`、把会话日志写到 `/logs/agent`。本 change 只落这条最小契约与一个可复现的 smoke，不接入真实数据集、不改内核。

Docker 现状：本机无可用 daemon（OrbStack 未运行），因此真实容器 smoke 标记 deferred 并报人裁；契约与本地等价布局 smoke 先行，等 Docker 可用时只补一次容器验证。

## What Changes

- **adapter 契约**：`scripts/eval/harbor_adapter.py`，参数固定为 workspace / instruction / logs-dir / timeout / provider 与凭据变量名；遵守 Harbor 的 `/app`、`/logs/agent` 约定，不碰 `/logs/verifier`。
- **凭据与日志**：密钥只从环境变量读，不落盘；stdout / stderr 与会话 JSONL 复制到 logs-dir 前做 redact；`MINIHNS_HOME` 指向容器内可写目录。
- **超时**：`agent.timeout_sec` 映射为子进程超时；超时写 `agent_result.json` 并以非 0 退出，不挂死。
- **smoke**：用临时目录模拟 `/app` + `/logs/agent`，mock provider 跑通一次，断言 JSONL 与结果文件落位、无密钥；真实 Docker smoke 记为 deferred。
- **文档**：`scripts/eval/README.md` 与 `docs/reference/eval-runner.md` 补适配器入口与「判定归 Harbor」的边界。

## Impact

- 代码：只新增 `scripts/eval/harbor_adapter.py` 与其测试；`src/mini_harness/` 行为不变，不新增事件。
- 规格：`eval` 能力新增一条 Requirement（适配器契约与超时）。
- 测试：放 `scripts/eval/tests/`，不进四道门禁与覆盖率（ADR-0034）。
- 文档：更新两份现有文档；新增本 change 的验证契约、UAT 骨架与 DSH 对照（无对照）。

## Non-goals

- 不实现 Harbor / Terminal-Bench 的镜像构建、reward 解析、数据集下载与子集选择。
- 不在 adapter 里判成功；success / reward 归 Harbor 的 `tests/test.sh`。
- 不新增内核「评测模式」、不改 `turn_loop` / provider / 事件类型。
- 不把外部集结果混入 E1 自建 held-out 基线。
- 不做 CI、公开榜单或模型排名（ADR-0034）。

## 人裁与前置

1. **接入方向**：沿用 2026-12-01 选型文档的「Harbor 外层 + mini adapter」，不重做容器生命周期。
2. **Docker smoke**：本机 daemon 不可用，deferred；需人在有 Docker 的机器上跑一次容器 smoke 后才算外部集验收（ADR-0025 的真实那一半）。
3. **DSH 对照**：官方一手资料没有 eval adapter / Harbor 集成，结论 **无对照**；不把社区框架当 DSH 内建。
