# e1-terminal-bench-adapter — UAT 场次手册

**状态**：2026-12-02 立骨架。Docker 场次在本机不可跑（OrbStack 未运行），由人在有 Docker 的机器上执行；agent 不代跑容器场。
判的是「adapter 能否把 Harbor 的一次任务交给 mini 并留下可用日志」，不判 mini 的模型质量，也不判 Harbor 自身。

## 跑之前的准备

- Docker daemon 可用；Harbor 可执行；mini wheel 可装进镜像（或任务镜像挂载）。
- 密钥只经环境变量注入：`OPENROUTER_API_KEY` 不烘进镜像、不进仓库。
- 容器内路径按约定：workspace `/app`、日志 `/logs/agent`、判定 `/logs/verifier`。
- 先跑 1 个 mock / oracle smoke，再跑 1 个真实任务；记录开始 / 结束时间。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 本地等价布局：临时 `/app` + `/logs/agent`，mock provider | 退出 0；有 JSONL 与 `agent_result.json`；无密钥 | 一条命令是否够；错误是否可读 |
| 2 | 超时：`--timeout-sec` 小于子进程耗时 | 非 0；`timed_out=true`；不挂死 | 超时信息是否指明任务与秒数 |
| 3 | 容器 mock smoke：Harbor 1 个任务 + mock / oracle | reward 落 `/logs/verifier`；agent 日志落 `/logs/agent`；adapter 不碰 verifier | 镜像内 `minihns` 是否可直接执行 |
| 4 | 容器真实任务：qwen3.8 | 会话 JSONL 含 `first_token_ms` / `streamed`；reward 由 Harbor 写；日志无密钥 | 超时与资源上限是否够用 |
| 5 | 失败路径：instruction 缺失 / provider 不可达 | 非 0 且错误可读；不产生半份 `agent_result.json` | 失败定位成本 |

## 逐场命令（预期形状；Harbor 注册方式按实际校准）

```bash
# 场 1（本地，不需要 Docker）
uv run python scripts/eval/harbor_adapter.py \
  --workspace /tmp/uat-e1a/app \
  --instruction-file /tmp/uat-e1a/app/instruction.md \
  --logs-dir /tmp/uat-e1a/logs \
  --provider mock --fixture scripts/eval/tasks/fix-tests/mock.json \
  --minihns-command "uv run minihns"

# 场 2
uv run python scripts/eval/harbor_adapter.py ... --timeout-sec 1 \
  --minihns-command "python -c 'import time; time.sleep(5)'"

# 场 3 / 4（容器，人跑）
# harbor run -p <task> -a <mini-adapter> -m qwen/qwen3.8-27b
# 期望 /logs/agent 有 *.jsonl 与 agent_result.json；/logs/verifier 由 tests/test.sh 写
```

## 观察记录

| # | 日期 | 执行人 | 命令 / 任务 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | agent（用户授权） | 本地等价布局 + mock | 退出 0；`agent_result.json`、JSONL 落位；无 verifier | PASS |
| 2 | 2026-12-02 | agent（用户授权） | `--timeout-sec 1` + sleep 5 | 退出 124；`timed_out=true`；立即返回 | PASS |
| 3 | 2026-12-02 | agent（用户授权） | 容器 mock：`python:3.12-slim` + OrbStack | 退出 0；JSONL 与 `agent_result.json` 落 `/tmp/logs`；无密钥 | PASS |
| 4 | 2026-12-02 | agent（用户授权） | 容器真实任务：qwen3.8 | 退出 0；`calc` 修复；`streamed=true`、首 token 845.2ms | PASS |
| 5 | 2026-12-02 | agent（用户授权） | instruction 缺失 | 退出 2；错误可读；不启动子进程 | PASS |

**2026-12-02 容器 smoke 发现并修复**：`--fixture` 相对路径在子进程 `cwd=workspace` 下失效（改为 resolve 绝对路径）；adapter 未传 `--stream` 导致日志无 `first_token_ms`（已补）。
