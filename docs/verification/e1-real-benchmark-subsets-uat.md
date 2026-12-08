# e1-real-benchmark-subsets — UAT 场次手册

**状态**：2026-12-03 完成；独立代理执行并判决 **5/5 PASS**，总体 PASS。F1（相对 `--tasks-root`）已修复并补判据，见 `e1-real-benchmark-subsets-judgment-independent.md` 的「后续」。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 空缓存按 manifest 生成 GAIA 子集 | 哈希一致、6 题可跑 | 下载与许可提示是否清楚 |
| 2 | GAIA 子集 `--mode null` | 全不过 | null 是否真的没调模型 |
| 3 | τ-bench 一个场景改库 | check 判终态 | 是否信模型自述 |
| 4 | 两类各 3 trial 真跑 | success_rate / pass^k 可读 | 是否还会看单次分数 |
| 5 | 断网跑 fixture | 不触网 | 缓存是否自足 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立代理 | `set -a; . ~/.config/minihns/hf.env; set +a; uv run python scripts/eval/external/fetch_gaia.py --cache-root .tmp/uat-cache`；再 `uv run python scripts/eval/run.py --validate-tasks --tasks-root .tmp/uat-cache/generated/gaia-validation --out .tmp/uat-validate` | 退出 0；生成 6 个任务目录；manifest 5 个附件 sha256 全部一致；validate 6/6 pass（oracle absent 跳过，null 全失败） | PASS |
| 2 | 2026-12-03 | 独立代理 | `uv run python scripts/eval/run.py --task all --mode null --tasks-root .tmp/uat-cache/generated/gaia-validation --out .tmp/uat-null` | 6 个 report.json success 全 false；input/output/cache token 全 0；steps 0；provider null | PASS |
| 3 | 2026-12-03 | 独立代理 | 复制 `tau-retail-073/workspace` 到 `.tmp/uat-tau/ws`，`cp expected_db.json → ws/db.json`，设 `EVAL_TASK_DIR`/`EVAL_WORKSPACE` 跑 `check.py`；再改 orders 一处、再用初始 workspace 各跑一次 | expected 库 exit 0；改一处 exit 1（`db state mismatch`）；初始库 exit 1；check 只读 expected.json 与 db.json，不读模型自述 | PASS |
| 4 | 2026-12-03 | 独立代理 | 读 `docs/verification/eval/2026-12-02/tau-bench-retail-n3/*/summary.json`、`docs/verification/eval/2026-12-03/gaia-validation-n3/*/summary.json`，并核对 `run-*/report.json` 的 `budget.max_steps` 与 `config.run_args` | τ 6 题全 3/3、pass^3=1.0；GAIA 4 题 3/3、`9b54f9d9` 1/3、`9e1fc53b` 0/3；36 份 report 预算一致（τ=16、GAIA=24） | PASS |
| 5 | 2026-12-03 | 独立代理 | `uv run pytest scripts/eval/tests/test_external.py::test_gaia_check_offline -q` | `1 passed`；check 模板只 import 标准库；判分路径不触网 | PASS |
