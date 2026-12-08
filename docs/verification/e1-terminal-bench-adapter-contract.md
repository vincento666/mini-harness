# e1-terminal-bench-adapter 验证契约

**状态**：2026-12-02 propose 时立；2026-12-02 在容器内直接调用 adapter 重跑 mock 与真实任务，产物在 `docs/verification/e1-terminal-bench-adapter-evidence/`（Harbor 未安装）。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「mock 契约测试 + 容器 smoke + 独立代理 UAT」三半。

## 被测对象

`scripts/eval/harbor_adapter.py`：Harbor 容器内的 mini agent adapter。它只做四件事——读 instruction、跑 `minihns run --yes`、把会话 JSONL / stdout / stderr 落到 `--logs-dir`、写 `agent_result.json`。success 与 reward 由 Harbor 的 `tests/test.sh` 决定，adapter 不判。

## 必须成立的行为（判据）

1. **入口与路径**：`--workspace`、`--instruction-file`、`--logs-dir`、`--timeout-sec` 必需或带默认；容器内不写 `/logs/verifier`，不假设 macOS 路径。
2. **失败可读**：instruction 缺失 → 非 0、stderr 有可读错误、不启动子进程。
3. **结果落位**：一次 mock 运行后 `--logs-dir` 下有 ≥1 个 `*.jsonl` 与 `agent_result.json`；`agent_result.json` 含退出码、是否超时、耗时、日志路径。
4. **超时**：`--timeout-sec` 到点终止子进程，`timed_out=true`，adapter 非 0 返回，不挂死。
5. **凭据**：密钥只从环境变量读；命令行、结果文件、日志中不出现密钥值；stdout / stderr 复制前 redact。会话 JSONL 原样复制（不变量 A：日志唯一真源），不在此层改写；若模型把密钥写进会话内容，属 provider/模型侧泄漏，需单独处理。
6. **判定边界**：adapter 不写 reward、不读 `tests/`、不声明 success。
7. **代理**：`--proxy` 原样透传给 `minihns run`（容器内直连不可用时由调用方给出）。

## 测试策略

- `scripts/eval/tests/test_harbor_adapter.py`：临时目录模拟 `/app` + `/logs/agent`，用 mock provider 与 `sys.executable` 引导 `minihns`，覆盖 2–5。
- 变异（收尾）：超时不杀、redact 失效、adapter 自判 success —— 每个变异至少被一条测试杀死。
- 本地 smoke 命令写进 `scripts/eval/README.md`；容器 smoke 等 Docker 可用后补。

## 不验证什么

- Harbor 自身的镜像构建、`task.toml` 超时、reward 解析、数据集子集选择。
- Terminal-Bench 任务内容的正确性与指标排名。
- 内核 `turn_loop` / provider / 事件形状（本 change 不改）。
- adapter 与 E1 自建 held-out 的混用。

## 外部依赖与风险

- **Docker**：2026-12-02 已启动本机 OrbStack（29.8.2），容器 mock 与真实任务均通过；Harbor 仍未安装，真实 Harbor 注册方式未验证。
- **Harbor CLI 接口**：未安装 Harbor，入口参数按选型文档的最小契约定义；真实 Harbor 注册方式可能不同，属 deferred 风险。
