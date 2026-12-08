# e1-terminal-bench-adapter — UAT 场次手册

**状态**：2026-12-02 立骨架；2026-12-02 由独立执行代理在被审分支上重跑本地 3 场 + 容器 2 场，原始产物落在 `docs/verification/e1-terminal-bench-adapter-evidence/`。判决由独立判决代理依据这些产物给出（见下表「判决」）；执行者与判决者都不是实现者（ADR-0050）。
判的是「adapter 能否把 Harbor 的一次任务交给 mini 并留下可用日志」，不判 mini 的模型质量，也不判 Harbor 自身。

## 跑之前的准备

- Docker daemon 可用；mini wheel 可装进镜像（或任务镜像挂载）。
- 密钥只经环境变量注入：`OPENROUTER_API_KEY` 不烘进镜像、不进仓库。
- 容器内路径按约定：workspace `/app`、日志 `/logs/agent`、判定 `/logs/verifier`。
- Harbor 仍未安装，`harbor run` 的注册方式未验证；本表用「容器内直接调用 `harbor_adapter.py`」验证 adapter 契约本身，verifier 归 Harbor，adapter 不碰。

## 场次与原始证据

| # | 跑法 | 判据 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|---|---|
| 1 | 本地等价布局：`app/` + `logs/`，mock provider | 退出 0；有 JSONL 与 `agent_result.json`；无密钥 | 一条命令是否够；错误是否可读 | `evidence-independent/scene1/exit.txt`（0）、`scene1/logs/agent_result.json`、`scene1/logs/*.jsonl` | PASS |
| 2 | 超时：`--timeout-sec 1` 对 sleep 5 | 非 0（124）；`timed_out=true`；不挂死 | 超时信息是否指明秒数 | `evidence-independent/scene2/exit.txt`（124）、`scene2/logs/agent_result.json`、`scene2/adapter.stderr.log` | PASS |
| 3 | 容器 mock：`python:3.12-slim` + pip 装 wheel | 退出 0；JSONL 与 `agent_result.json` 落位；无密钥 | 镜像内 `minihns` 是否可直接执行 | `evidence-independent/scene3/exit.txt`（0）、`scene3/logs/agent_result.json`、`scene3/logs/*.jsonl`、`scene3/pip-install.log` | PASS WITH FINDINGS |
| 4 | 容器真实任务：qwen3.8，写 `answer.txt` | 退出 0；JSONL 含 `first_token_ms` / `streamed`；无密钥 | 代理与超时是否够用 | `evidence-independent/scene4/exit.txt`（0）、`scene4/logs/agent_result.json`、`scene4/logs/*.jsonl`、`scene4/app/answer.txt`（`ok`） | PASS WITH FINDINGS |
| 5 | 失败路径：instruction 缺失 | 非 0（2）且错误可读；不产生半份 `agent_result.json` | 失败定位成本 | `evidence-independent/scene5/exit.txt`（2）、`scene5/adapter.stderr.log` | PASS |

**独立判决（2026-12-02）**：3 PASS / 2 PASS WITH FINDINGS / 0 FAIL。判决代理未参与实现与执行，逐场引用上述产物；实现者另跑的 `evidence/` 仅作交叉核对，读数一致。

**Findings（不阻断归档）**：

1. **Harbor E2E 仍 deferred**：`harbor run` 注册、镜像构建与 reward 解析未验证，契约已列为「不验证什么」；adapter 结果文件不含 success/reward，符合「只转交、不判成功」。归档说明不得声称 Harbor E2E 通过。
2. **执行者身份不可自证**：产物无命令与容器 ID，文件层面只能佐证「容器内经 adapter 调用」；本表按独立执行代理声明记录，不臆测。
3. **JSONL 不做 redact**：adapter 只脱敏 stdout/stderr，会话 JSONL 原样复制（不变量 A）；本轮全目录无真实密钥，契约已注明该边界。

## 逐场命令（实际执行）

```bash
# 场 1：本地 mock（绝对路径，避免 --workspace/--session-dir 相对 cwd 叠加）
uv run python scripts/eval/harbor_adapter.py \
  --workspace "$PWD/docs/verification/e1-terminal-bench-adapter-evidence/scene1/app" \
  --instruction-file "$PWD/docs/verification/e1-terminal-bench-adapter-evidence/scene1/app/instruction.md" \
  --logs-dir "$PWD/docs/verification/e1-terminal-bench-adapter-evidence/scene1/logs" \
  --provider mock --fixture "$PWD/docs/verification/e1-terminal-bench-adapter-evidence/scene1/app/mock.json"

# 场 2：超时
uv run python scripts/eval/harbor_adapter.py ... --timeout-sec 1 \
  --minihns-command "python3 -c 'import time; time.sleep(5)'"

# 场 3 / 4：容器内（pip 装 wheel；场 4 用 --proxy host.docker.internal）
docker run --rm -v "$SCENE:/work" -v /tmp/wheel-adapter:/wheel:ro \
  -v "$PWD/scripts/eval/harbor_adapter.py:/work/harbor_adapter.py:ro" \
  -e OPENROUTER_API_KEY python:3.12-slim bash -c \
  "pip install --break-system-packages -i https://pypi.tuna.tsinghua.edu.cn/simple /wheel/*.whl && \
   python /work/harbor_adapter.py --workspace /work/app --instruction-file /work/app/instruction.md \
   --logs-dir /work/logs ..."
```

## 已知偏差

- **Harbor 未安装**：场 3/4 验证的是 adapter 在容器内的行为与产物落位，不验证 Harbor 的注册、镜像构建与 reward 解析；这些在契约里明确不验。
- **proxy**：本机容器直连 OpenRouter 会 TLS EOF，adapter 新增 `--proxy` 透传给 `minihns run`；这是运行环境需要，不改判定边界。
- **相对路径**：`--workspace` / `--logs-dir` 必须是绝对路径，否则 `minihns` 会把相对路径按子进程 `cwd` 再拼一次；证据已按绝对路径重跑。
