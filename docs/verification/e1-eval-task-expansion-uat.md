# e1-eval-task-expansion — UAT 场次手册

**状态**：2026-12-02 立骨架。mock 场可跑；真实场需人授权后再跑。
判的是「新增三类任务是否可跑、判定是否可信、报告是否可读」，不判模型排名。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 三新任务 mock | 3/3 success；报告落 `docs/verification/eval/2026-12-02/mock/` | 一条命令是否够 |
| 2 | 故意改坏报告 / 删读取 | check 变红且原因可读 | 判定是否能指出缺哪条事实 |
| 3 | 只读任务里加写操作（临时副本） | check 因 mutation 变红 | 错误信息是否指向工具名 |
| 4 | 真实端点三任务（人跑、先授权） | 报告 31 字段；success 与 check 一致；无密钥 | 成本与耗时是否可接受 |
| 5 | 读真实报告做判断 | 能区分「模型答错」与「任务判定太松」 | 是否缺来源/适配说明 |

## 逐场命令

```bash
# 场 1
uv run python scripts/eval/run.py --task office-quarterly-report --mode mock \
  --out docs/verification/eval/2026-12-02/mock/office-quarterly-report
uv run python scripts/eval/run.py --task multi-hop-supply-chain --mode mock \
  --out docs/verification/eval/2026-12-02/mock/multi-hop-supply-chain
uv run python scripts/eval/run.py --task support-ticket-triage --mode mock \
  --out docs/verification/eval/2026-12-02/mock/support-ticket-triage

# 场 4（人跑，先授权）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task office-quarterly-report --mode real \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/eval/2026-12-02/office-quarterly-report
```

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | agent（用户授权） | 三新任务 mock | 3/3 success，报告落 `docs/verification/eval/2026-12-02/mock/` | PASS |
| 2 | | | | | |
| 3 | | | | | |
| 4 | 2026-12-02 | agent（用户授权） | 三新任务真实 qwen3.8 | 3/3 success；`replay=0`、`streamed=true`；首 token 1.9–2.1s | PASS |
| 5 | 2026-12-02 | agent（用户授权） | 读真实报告 | 多跳任务首次因日期口径歧义被误判，修正口径后重跑通过 | PASS WITH FINDINGS |
