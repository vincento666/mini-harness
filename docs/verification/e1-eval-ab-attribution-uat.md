# e1-eval-ab-attribution — UAT 场次手册

**状态**：2026-12-02 立骨架，mock 场可由人或有授权的子代理执行；真实 A/B 场必须人跑且先授权。
判的是「两份报告放在一起能否在一分钟内回答更快 / 更省 / 更稳」，不判模型质量。

## 跑之前的准备

- 同一 commit、同一任务；两侧只差 `--config-label` / `--run-arg`（例如 `--max-steps` 或 `--window`）。
- 两侧报告落不同目录（`--out`），再 `--compare` 到第三个目录。
- 真实场用 `~/.config/minihns/openrouter.env`，先确认费用授权。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 同一任务 mock 两配置各跑一次 | 两份 `report.json.config` 不同；success 与计数可读 | 配置标签是否一眼可辨 |
| 2 | `--compare A B` | 产出 `compare.json` / `compare.md`；三项归因齐全；`samples_per_side=1` | 差值方向是否对；口径是否看懂 |
| 3 | 不可比：不同任务或不同 mode | 非 0 且说明不一致；不写 compare 产物 | 错误是否指向修法 |
| 4 | 真实 A/B：同任务两配置 | 两侧 success / token / latency 可比较；无密钥；费用可接受 | 单次差异是否足以支持判断 |
| 5 | 用对比做一次真实判断 | 能回答更快 / 更省；更稳因单次样本不足而明确拒绝下结论 | 是否诚实、是否缺指标 |

## 逐场命令（预期形状）

```bash
uv run python scripts/eval/run.py --task fix-tests --mode mock \
  --config-label A --out .tmp/ab/a
uv run python scripts/eval/run.py --task fix-tests --mode mock \
  --config-label B --run-arg=--max-steps=4 --out .tmp/ab/b
uv run python scripts/eval/run.py --compare .tmp/ab/a/report.json .tmp/ab/b/report.json \
  --out .tmp/ab

# 真实（人跑，先授权）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task fix-tests --mode real \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --config-label stream --out .tmp/ab-real/a
```

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | agent（用户授权） | fix-tests mock，A/B 两配置 | 两份 `config` 分别为 A / B，`run_args` 正确 | PASS |
| 2 | 2026-12-02 | agent（用户授权） | `--compare A B` | `compare.json/md`；三项归因齐全；`samples_per_side=1`；success 相同→`insufficient` | PASS |
| 3 | 2026-12-02 | agent（用户授权） | 不同任务两份报告 | 退出 2，stderr 指出 `task` 不一致，无产物 | PASS |
| 4 | 2026-12-02 | agent（用户授权） | 真实 A/B：default vs `--max-steps=4` | A success / 6 steps；B failure / 4 steps；B 快 47.8%、省 35.6% | PASS |
| 5 | 2026-12-02 | agent（用户授权） | 读 `compare.md` 做判断 | 能回答更快/更省；更稳明确选 A（success 不同）；单侧 1 次样本已标注 | PASS WITH FINDINGS |
