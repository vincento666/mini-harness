# e1-eval-runner — UAT 场次手册（骨架，待跑）

**状态**：propose 阶段骨架。UAT 由人坐在终端前跑；agent 不代跑，尤其场 3 / 5（真实端点花钱、要判断报告是否支持决策）。
判的是「runner 是否好用、报告是否能支持一次真实判断」，不判内核功能正确性（那是七个 seam 与三半验收）。

## 跑之前的准备

- 先按本手册的命令形状实现 runner；apply 时若 CLI 有调整，回来同步本手册。
- 每个场次独立 `--session-dir` 与报告目录；报告落 `docs/verification/eval/<date>/`。
- mock 场不联网；real 场用 `~/.config/minihns/openrouter.env`，key 不进仓库。
- 真实场先跑 1 个 smoke 任务，再跑三任务全量；记下开始 / 结束时间，token 数看 `report.json`。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 三任务 mock 全跑 | 三份 success 与 check 一致；`src/`、`tests/`、`scripts/eval/tasks/` 无变化；报告落 `docs/verification/eval/<date>/` | 命令是否一条就够；报告是否一眼能读 |
| 2 | 未知任务 + 故意失败的 check | 非 0 且错误可读；失败 report 的 `success=false`；不掩盖模型自报 | 错误信息是否指向修法 |
| 3 | 真实基线：`qwen/qwen3.8-27b` 三任务 | 18 字段齐全（含 `first_token_ms`）；held-in / held-out 分列；无密钥；`replay` 退出 0 | 耗时 / 费用是否可接受；数字是否可信 |
| 4 | held-out 人复核 | 报告有 `human_review`；未填 `valid=false`；填后 `valid=true`；日志里看不到 held-out prompt | 复核字段是否好用；是否知道该看什么 |
| 5 | 用报告做一次真实判断 | 同一任务两次（两个 commit 或两种配置）的报告能回答「更快 / 更省 / 更稳」 | 是否能在 1 分钟内读懂；缺什么指标 |
| 6 | 断网跑 mock | 仍成功；没有真实 provider 请求；报告无密钥 | 断网 / 无 key 时是否静默失败 |

## 逐场命令（预期形状；apply 后按实际 CLI 校准）

```bash
# 准备
mkdir -p .tmp/uat-e1
export OPENROUTER_API_KEY=...   # 或用 ~/.config/minihns/openrouter.env，不写进仓库

# 场 1
uv run python scripts/eval/run.py --task all --mode mock

# 场 2
uv run python scripts/eval/run.py --task missing --mode mock

# 场 3（关键场次，人跑）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task all --mode real \
  --provider openrouter --model qwen/qwen3.8-27b

# 场 4
# 读 docs/verification/eval/<date>/report.json：
#   human_review 缺失 / false 时 valid 应为 false；填完后 valid=true

# 场 5
# 同一任务在两个 commit / 两种配置各跑一次，比较两份 report.json 的 success、
# steps、tool_calls、tokens、first_token_ms、wall_clock、peak_context

# 场 6
# 断网（或关 Wi-Fi）后重跑场 1；不应访问 provider
```

## 观察记录

> 人跑后填写；agent 不代填。

| # | 日期 | 执行人 | session / 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
| 6 | | | | | |
