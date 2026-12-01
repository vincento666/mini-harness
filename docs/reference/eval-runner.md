# E1 评测 runner 参考

**状态**：2026-12-01 选型文档；runner 实现见 `openspec/changes/e1-eval-runner`；外部集最小契约见 `scripts/eval/harbor_adapter.py`（`e1-terminal-bench-adapter`），容器 smoke 因本机 Docker 不可用暂 deferred。

## 三层形状

1. **内核最小 runner**：`scripts/eval/`，任务 = `prompt.md` + `workspace/` + `check.py`；mock 默认、real 按需，产出 `report.md` / `report.json`。
2. **adapter**：把「workspace + prompt」交给子进程 `minihns run`，等会话结束，从 JSONL 派生指标。
3. **外部集**：Terminal-Bench 2.0 / Harbor。本节只定适配面与 Docker 需求，不实现。

## 任务 check 的输入

`check.py` 在复制后的 `workspace/` 里运行，cwd 就是它；退出码 0 = `success`。需要看模型行为时读 `EVAL_SESSION_LOG` 指向的 JSONL：`tool/call` 的 `name` / `arguments` 可数 `read`、`write`、`bash` 次数，`model/response` 的 `content` 可判最终答复。这样 check 判的是「做了什么 + 结果如何」，不依赖模型自报。

## 任务目录与划分

任务目录必需 `prompt.md` / `workspace/` / `check.py` / `meta.json`；`meta.json` 只放 `split`，值为 `held-in` 或 `held-out`。`mock.json` 仅 mock 模式需要。

runner 启动前做一次泄漏筛查：把每个 held-out 任务的 `prompt.md` 与 `workspace/` 文本按行拆开，任何长度 ≥20 的行出现在 held-in 的 `prompt.md` 或 `workspace/` 里就报 `leak` 并退出 2。这是对「held-in 请求体不含 held-out 文本」的静态前置检查；真实 provider 的系统提示与工具描述由 runner 统一生成，不会混入任务文本。

## 输出布局

- 单任务：`<out>/report.json` + `report.md`。
- `--task all`：`<out>/<task>/report.json` + `report.md`，每个任务一份。
- 默认 `<out>` 是 `docs/verification/eval/<date>/`；`--out` 可换目录，测试用临时目录。

## report.json 字段

31 个字段：运行/判定/规模/时间/上下文/并发/成本；其中 `input_tokens` 是未缓存输入，`cache_read_tokens` / `cache_write_tokens` 单列，`peak_context` 取三者之和的最大值。

- `config`：`{"label": ..., "run_args": [...]}`，标识 A/B 的配置身份；`run_args` 原样追加给 `minihns run`。
- `split`：`held-in` 或 `held-out`。
- `human_review`：默认 `null`；人复核后写成 `{"status": "pass" | "fail", "note": "..."}`。
- `valid`：默认 `false`；只有真实运行且人复核 `status=pass` 才为 `true`，mock 永远为 `false`。
- `first_token_ms`：runner 以 `--stream` 跑 `minihns run`，从首个非压缩 `model/response.payload.first_token_ms` 取值（请求起点到第一个非空正文或思考 delta 的毫秒数）；没有 delta 时为 `null`。`streamed` 反映同一次运行是否收到过非空 delta。
- `peak_context`：非压缩 `model/response` 的 `input_tokens + cache_read_tokens + cache_write_tokens` 最大值。
- `compaction_count` / `tokens_saved`：来自 `compaction/summary` 的 `tokens_before - tokens_after`；`bytes_saved` 未测，恒 `null`。
- `max_concurrency`：`tool/call` → `tool/result` 区间的最大重叠数。
- `approvals` / `denials`：`approval/response.decision` 计数。
- `agent_ms` / `check_ms` / `replay_ms`：runner 端三段计时；`wall_clock` 是总秒数。
- `cost_usd`：传 `--input-price-per-mtok` 与 `--output-price-per-mtok` 才计算，否则 `null`。
- `report.md` 同步展示这些字段，不另建 review 文件。

## 自建任务与 Harbor 任务对照
| 维度 | E1 自建 | Harbor / Terminal-Bench 2.0 | 适配含义 |
|---|---|---|---|
| 指令 | `prompt.md` | `instruction.md` | 直接映射为 prompt |
| 配置 | 任务目录约定 | `task.toml`：`metadata`、`verifier.timeout_sec`、`agent.timeout_sec`、`environment.build_timeout_sec`、`docker_image`、`cpus`、`memory_mb`、`storage_mb` | adapter 必须尊重 agent / verifier 超时与资源上限 |
| 环境 | 复制 `workspace/` | `environment/Dockerfile` 或 `environment/docker-compose.yaml` | 容器环境无法用「复制 workspace」等价替代；需要容器执行 |
| 参考解 | `check.py` 里的期望 | `solution/solve.sh`（可选，oracle） | 用于 sanity check，不参与被测运行 |
| 判定 | `check.py` 返回 success | `tests/test.sh` 写 `/logs/verifier/reward.txt`（或 `reward.json`） | Harbor 拥有判定；E1 只把 reward 映射成 success |
| 特殊路径 | 临时工作区 | `/app`（常见工作目录）、`/tests`、`/oracle`、`/logs/agent`、`/logs/verifier` | adapter 要把会话日志写到 `/logs/agent`，不碰 `/logs/verifier` |

**Terminal-Bench 1 的旧形状**（`task.yaml` + `Dockerfile` + `solution.sh` + `run-tests.sh` + `tests/`）只作历史参照；官方 README 已指向 Harbor 跑 Terminal-Bench 2.0，新接入不再按 TB1 CLI 做。

## 推荐接入方向

**Harbor 外层 + mini agent adapter（推荐）**：Harbor 负责容器生命周期、镜像构建、测试执行与 reward；adapter 只负责在容器里把 instruction 交给 `minihns`，注入凭据，把 JSONL 与会话日志复制到 `/logs/agent`，并遵守 `agent.timeout_sec`。这样不复制 Harbor 的 Docker / 测试 / reward 逻辑。

**E1 外层 + Harbor 任务导入（不推荐）**：E1 自己建容器、跑 mini、跑 `tests/test.sh`、解析 reward。它要重做 Harbor 已做的镜像、超时、资源与日志约定，维护面大；只有在 Harbor adapter API 明确挡住时才考虑。

**只消费 Harbor 结果（fallback）**：Harbor 用别的 agent 跑 TB2，E1 只读结果做外部对照。它不能替代 mini 自身的 A/B，只适合校准外部水平。

## 适配面（最小契约）

- **入口**：`harbor run -p <task> -a <mini-adapter> -m <model>`（或 Harbor 等价的 agent 注册方式）；instruction 来自 `instruction.md`。
- **工作目录**：容器内 `/app`（或任务定义的工作目录）；`minihns run --workspace /app`，非交互审批策略（沿用现有 `--yes` 之类）避免等待 stdin。
- **Home 与日志**：`$MINIHNS_HOME` 指向容器内可写目录；会话 JSONL 与 stderr 复制到 `/logs/agent`；日志不得含密钥。
- **凭据**：`OPENROUTER_API_KEY` / `MINIHNS_API_KEY` 在运行时注入，绝不烘进镜像；用 `--api-key-env` 指定变量名。
- **网络**：provider 端点可达；任务自身需要的网络由镜像与 Harbor 环境决定，不默认走宿主代理。
- **超时**：`agent.timeout_sec` 映射为子进程超时；`verifier.timeout_sec` 由 Harbor 执行。
- **判定**：Harbor 的 `tests/test.sh` 写 reward；adapter 不自行判成功，只把 reward 映射进 E1 报告。
- **工具面**：容器 Linux 内的 `bash` + 文件工具；不假设宿主 macOS 的路径、代理或 shell 行为。

## Docker 需求

- **Docker daemon 可用**；Harbor 的 `--env docker` 检查 `environment/Dockerfile` 或 `environment/docker-compose.yaml`，云 sandbox 多数只支持 Dockerfile。
- **镜像内容**：Python 3.12、`uv`、mini 的 wheel（构建后安装或挂载）；`minihns` 入口可执行；基础镜像提供 `bash` / coreutils，任务专用工具由任务 Dockerfile 安装。
- **资源与超时**：按 `task.toml` 的 `cpus` / `memory_mb` / `storage_mb` / `build_timeout_sec` 限制；不要用宿主默认资源跑全量。
- **平台**：macOS 用 Docker Desktop；本机可行不代表 CI 可行——E1 不进 CI（ADR-0034），外部集只在人跑时执行。
- **磁盘与时间**：TB2 一个数据集包含多任务，逐任务构建镜像；先 smoke（1 个任务）再扩子集，不按每次提交跑全量。

## 成本与边界

- 不进门禁、CI、归档条件；不作模型排名或公开榜单。
- 外部集版本与任务子集必须写进报告；不自动跟随上游更新。
- **held-out 不混淆**：TB2 任务不是 mini 自建任务的 held-out；E1 的 held-out 仍是自建任务，两者分开报告。
- 后续 `e1-terminal-bench-adapter` 的最小任务：agent adapter、镜像与凭据注入、1 个 smoke 任务（mock agent 跑通 reward 0/1）、1 个真实任务（qwen3.8，日志与 reward 映射）、密钥 / 超时检查。
