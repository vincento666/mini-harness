# e1-eval-ab-attribution — UAT 场次手册

**状态**：2026-12-02 立骨架；2026-12-02 按 ADR-0050（UAT 由独立执行代理跑、独立判决代理判，非 tty 场次不升级给人）完成五场。原始证据在 `docs/verification/e1-eval-ab-attribution-evidence-independent/`，判决在 `docs/verification/e1-eval-ab-attribution-judgment-independent.md`。真实 A/B 已由用户授权。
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

| # | 日期 | 执行人 | 命令 | 原始证据 | 判决 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | fix-tests mock，A / B 两配置 | `evidence-independent/scene1/a/report.json`、`scene1/b/report.json`：`config` 分别 A / B+`--max-steps=4`，success 与计数可读（`scene1/a.exit`/`b.exit`=0） | PASS |
| 2 | 2026-12-02 | 独立执行代理 | `--compare A B` | `evidence-independent/scene2/compare.json`：`samples_per_side=1`，faster/cheaper/stabler 齐全，stabler=`insufficient`；`compare.exit`=0 | PASS |
| 3 | 2026-12-02 | 独立执行代理 | 不同任务两份报告 compare | `evidence-independent/scene3/compare.exit`=2；`compare.stderr.log` = `reports not comparable: task differs (...)`；`compare-attempt.ls.log` 证明未生成产物 | PASS |
| 4 | 2026-12-02 | 独立执行代理（用户授权真实端点） | 真实 A/B：default vs `--max-steps=4` | `evidence-independent/scene4/a/report.json`：success=true、5 steps、9013/12480/475 tokens、latency 13804.9ms；`scene4/b/report.json`：success=false（check exit=1，`test_mul`）、4 steps、4587/11904/359 tokens、latency 10087.9ms；无密钥 | PASS WITH FINDINGS（`cost_usd=null` 未核费用；B 更快/更省以任务失败为代价） |
| 5 | 2026-12-02 | 独立执行代理产出，独立判决代理判 | 读 `scene4/compare/compare.md` 做判断 | `evidence-independent/scene4/compare/compare.md`：更快 B -26.9%、更省 B -23.3%、更稳 A（success 不同）；`samples_per_side=1` 与描述性 note 齐全 | PASS WITH FINDINGS（归因未显式警告 B 的 token/latency 优势伴随任务失败；更省仅 token 口径，费用未核） |
