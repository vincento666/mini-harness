# e1-eval-runner — UAT 场次手册

**状态**：runner 已实现，真实基线已跑（`docs/verification/eval/2026-12-01/`）；UAT 仍由人坐在终端前跑，agent 不代跑，尤其场 3 / 5（真实端点花钱、要判断报告是否支持决策）。
判的是「runner 是否好用、报告是否能支持一次真实判断」，不判内核功能正确性（那是七个 seam 与三半验收）。

## 跑之前的准备

- 已有真实报告可直接用于场 3 / 4 / 5 的阅读；要重跑场 3 才产生新的调用与费用。
- 每个场次独立 `--session-dir` 与报告目录；报告落 `docs/verification/eval/<date>/`。
- mock 场不联网；real 场用 `~/.config/minihns/openrouter.env`，key 不进仓库。
- 真实场先跑 1 个 smoke 任务，再跑三任务全量；记下开始 / 结束时间，token 数看 `report.json`。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 三任务 mock 全跑 | 三份 success 与 check 一致；`src/`、`tests/`、`scripts/eval/tasks/` 无变化；报告落 `docs/verification/eval/<date>/` | 命令是否一条就够；报告是否一眼能读 |
| 2 | 未知任务 + 故意失败的 check | 非 0 且错误可读；失败 report 的 `success=false`；不掩盖模型自报 | 错误信息是否指向修法 |
| 3 | 真实基线：`qwen/qwen3.8-27b` 三任务 | 29 字段齐全（`first_token_ms` 目前为 `null`，流式接入前不算缺陷）；held-in / held-out 分列；无密钥；`replay` 退出 0 | 耗时是否可接受；数字是否可信 |
| 4 | held-out 人复核 | 报告有 `human_review`；未填 `valid=false`；填后 `valid=true`；日志里看不到 held-out prompt | 复核字段是否好用；是否知道该看什么 |
| 5 | 用报告做一次真实判断 | 同一任务两次（两个 commit 或两种配置）的报告能回答「更快 / 更省 / 更稳」；更快看 `model_latency_ms` / 计时段，更省看 input+cache+output token，更稳看重复运行；`cost_usd` 不判（2026-12-01 人裁） | 是否能在 1 分钟内读懂；缺什么指标 |
| 6 | 断网跑 mock | 仍成功；没有真实 provider 请求；报告无密钥 | 断网 / 无 key 时是否静默失败 |

## 逐场命令（预期形状；apply 后按实际 CLI 校准）

```bash
# 准备
mkdir -p .tmp/uat-e1
export OPENROUTER_API_KEY=...   # 或用 ~/.config/minihns/openrouter.env，不写进仓库

# 场 1
uv run python scripts/eval/run.py --task all --mode mock --out .tmp/uat-e1/mock

# 场 2
uv run python scripts/eval/run.py --task missing --mode mock --out .tmp/uat-e1/missing

# 场 3（关键场次，人跑；已有报告可只读，不重跑）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task all --mode real \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/eval/2026-12-01

# 场 4（人复核后写回；mock 仍 valid=false）
uv run python scripts/eval/run.py \
  --review-report docs/verification/eval/2026-12-01/small-refactor/report.json \
  --review-status pass --review-note "复核人：..."

# 场 5
# 同一任务在两个 commit / 两种配置各跑一次，比较两份 report.json 的 success、
# steps、tool_calls、input/cache/output tokens、model_latency_ms、wall_clock、peak_context
# cost_usd 不判（2026-12-01 人裁：更省只看 token 量）

# 场 6
# 断网（或关 Wi-Fi）后重跑场 1；不应访问 provider
```

## 观察记录

> 2026-12-01 用户授权独立子代理执行；详细记录见 [e1-eval-runner-uat-agent.md](e1-eval-runner-uat-agent.md)。

| # | 日期 | 执行人 | session / 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-01 | 子代理 A | `--task all --mode mock` | 3/3 success，21 字段，split 正确，replay 0，仓库未变 | PASS |
| 2 | 2026-12-01 | 子代理 A | 未知任务 + 临时失败 check | 未知任务 exit 2；失败 check `success=false`、`valid=false` | PASS |
| 3 | 2026-12-01 | 子代理 B | 只读真实报告 | 29 字段、split、success、replay=0、无密钥；token/cache/peak 可复算；first_token/bytes/cost 为 null | PASS WITH FINDINGS |
| 4 | 2026-12-01 | 子代理 B | `--review-report` 副本 | real → valid=true；mock → false；缺字段 → exit 2 | PASS WITH FINDINGS |
| 5 | 2026-12-01 | 子代理 B | 两次 mock + 读真实报告 | 两次 mock 除计时外一致；model_latency/token 可用；缺首 token、成本、真实重复样本 | FAIL |
| 6 | 2026-12-01 | 子代理 A | 无 key + 死代理 + sandbox 禁网 | 3/3 success，provider=mock，无密钥 | PASS |
| 1 | 2026-12-01 | 子代理 C（第二轮） | `--task all --mode mock --out /tmp/uat2-mock` | 3/3 success，30 字段，first_token 1.4–1.5ms，streamed=true，replay=0，仓库未变 | PASS |
| 2 | 2026-12-01 | 子代理 C（第二轮） | 未知任务 + /tmp 临时恒失败 check | 未知任务 exit 2 并列出三任务；失败 check `success=false`、`valid=false` | PASS |
| 3 | 2026-12-01 | 子代理 C（第二轮） | 只读真实报告（`6a34fea`） | 30 字段、split 正确、success=true、replay=0、streamed=true、first_token < model_latency、无密钥；同日期 mock 目录仍是 29 字段旧产物、真实报告未提交 | PASS WITH FINDINGS |
| 4 | 2026-12-01 | 子代理 C（第二轮） | `--review-report` 副本（real / mock / 缺字段） | real→valid=true；mock→valid=false；缺字段→exit 2 | PASS WITH FINDINGS |
| 5 | 2026-12-01 | 子代理 C（第二轮，补跑真实重复后重判） | `small-refactor` 三次真实读数（6a34fea / 917232f×2） | 3/3 success、steps 5/5/5、replay 0/0/0；first_token 11681.6/4057.8/1753.1ms（均 < model_latency 27775.7/13103.6/18803.7）；token 总量 22322/21100/22593（约 6.6% 波动）；三次为同代码重复（917232f 仅文档），非 A/B | PASS WITH FINDINGS |
| 6 | 2026-12-01 | 子代理 C（第二轮） | 清空 key + sandbox 禁网跑 mock | 断网对照 curl exit 6；mock 3/3 success，provider=mock，无密钥 | PASS |
