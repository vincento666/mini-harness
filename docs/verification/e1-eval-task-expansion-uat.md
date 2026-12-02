# e1-eval-task-expansion — UAT 场次手册

**状态**：2026-12-02 立骨架；2026-12-02 追加强反馈与 TB2 场次（agent 执行、用户授权真实端点与 Docker）。判的是「新增任务是否可跑、判定是否可信、报告是否可读」，不判模型排名。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 三新任务 mock | 3/3 success；报告落 `docs/verification/eval/2026-12-02/mock/` | 一条命令是否够 |
| 2 | 故意改坏报告 / 删读取 | check 变红且原因可读 | 判定是否能指出缺哪条事实 |
| 3 | 只读任务里加写操作（临时副本） | check 因 mutation 变红 | 错误信息是否指向工具名 |
| 4 | 真实端点三任务（人跑、先授权） | 报告 32 字段；success 与 check 一致；无密钥 | 成本与耗时是否可接受 |
| 5 | 读真实报告做判断 | 能区分「模型答错」与「任务判定太松」 | 是否缺来源/适配说明 |
| 6 | 十任务 mock 全跑 | 10/10 success；四机制任务各自出现压缩/失败/超时/审批信号 | 一条命令是否够 |
| 7 | 截断运行看报告 | `Final answer` 写 `(no final answer)`，思考不冒充回答 | 报告是否能直接判断 |
| 8 | 四机制任务真实端点 | 4/4 success；`compaction_count>0`、`approval_unavailable=1` 等读数可解释 | 强反馈信号是否真触发 |
| 9 | 同一任务 `--repeat 3` | `summary.json` 给出 success_rate 与方差 | 方差是否可读 |
| 10 | Terminal-Bench 2.0 小样本 | reward 与 verifier 输出一致；失败原因可归因 | 真实题库是否跑得通 |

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
| 6 | 2026-12-02 | agent（用户授权） | `--task all --mode mock` | 10/10 success；长上下文 mock 出现 1 次 compaction | PASS |
| 7 | 2026-12-02 | agent（用户授权） | max-steps 截断报告 | `Final answer` 为 `(no final answer; last step ended with tool calls)`，思考只在 `Reasoning` | PASS |
| 8 | 2026-12-02 | agent（用户授权） | 四机制任务真实 qwen3.8 | 4/4 success；长上下文 15 步 / 74 次工具 / 12 次压缩 / 省 32383 token；工具失败 5 步；超时 4 步；审批 `unavailable=1`、`FENCE_DENIED` | PASS |
| 9 | 2026-12-02 | agent（用户授权） | `tool-failure-recovery --repeat 3` | 3/3 success；steps mean 4.67 / std 0.58；input token std 2027（修正了只认「退出码 1」的判据形状） | PASS WITH FINDINGS |
| 10 | 2026-12-02 | agent（用户授权） | TB2 `fix-git` / `crack-7z-hash` / `cobol-modernization` | `fix-git` reward=1（2 passed）；`crack-7z-hash` 30 步用尽、reward=0；`cobol` 40 步用尽、reward=0；TB2 `test.sh` 退出码恒 0，改读 `/logs/verifier/reward.txt` | PASS WITH FINDINGS |
