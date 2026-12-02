# e1-eval-ab-attribution — 独立执行代理原始证据

- 仓库：`/Users/vincento/work/develop/mini-harness`
- 分支：`change/e1-eval-ab-attribution`
- commit：`d3285a9`（工作树含未跟踪文件，`src` / `scripts/eval` 无改动，报告中的 commit 为 `d3285a9`）
- 执行日期：2026-12-02
- 本目录只采集原始证据，不含 PASS/FAIL 判定。
- 全部证据已扫描：未出现 `sk-` 形式密钥，也未出现 `OPENROUTER_API_KEY` 的实际值。

## 场 1 — mock 配置身份

命令与退出码：

| 侧 | 命令 | 退出码 |
|---|---|---|
| A | `uv run python scripts/eval/run.py --task fix-tests --mode mock --config-label A --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene1/a` | 0（`scene1/a.exit`） |
| B | `uv run python scripts/eval/run.py --task fix-tests --mode mock --config-label B --run-arg=--max-steps=4 --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene1/b` | 0（`scene1/b.exit`） |

产物：

- `scene1/a.stdout.log`、`scene1/a.stderr.log`（stderr 为空）
- `scene1/a/report.json`、`scene1/a/report.md`
- `scene1/a/session/24acdf09b434419cae9013b4a06475cd.jsonl`
- `scene1/b.stdout.log`、`scene1/b.stderr.log`（stderr 为空）
- `scene1/b/report.json`、`scene1/b/report.md`
- `scene1/b/session/bcb86bc86c9a40b7b98b0cdaf349c0db.jsonl`

观察：

- 两份报告的 `config` 分别为 `{"label": "A", "run_args": []}` 与 `{"label": "B", "run_args": ["--max-steps=4"]}`，可区分。
- 两侧 `success` 均为 `true`；`steps=3`、`tool_calls=2`、`input_tokens=45`、`output_tokens=15` 完全相同；`model_latency_ms` 分别为 `5.7` / `5.8`。`--max-steps=4` 在该 mock 运行中未改变读数（mock 仅 3 步）。

## 场 2 — compare（mock）

命令：

```bash
uv run python scripts/eval/run.py --compare <scene1/a/report.json> <scene1/b/report.json> --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene2
```

退出码：0（`scene2/compare.exit`）。

产物：

- `scene2/compare.stdout.log`、`scene2/compare.stderr.log`（stderr 为空）
- `scene2/compare.json`、`scene2/compare.md`

观察：

- `samples_per_side=1`；`faster` 以 `model_latency_ms` 计（A 5.7 vs B 5.8，winner `a`）；`cheaper` 为 `total_tokens` 60 vs 60（winner `tie`）；`stabler` 为 `insufficient`，理由为 `success 相同，单次运行不足以判断稳定性`。
- 因 mock 两侧行为相同，差值方向不具真实区分度，仅验证产物形状。

## 场 3 — 不可比拒绝

命令与退出码：

| 步骤 | 命令 | 退出码 |
|---|---|---|
| 生成不同任务报告 | `uv run python scripts/eval/run.py --task small-refactor --mode mock --config-label A --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/small-refactor` | 0（`scene3/run.exit`） |
| 尝试 compare | `uv run python scripts/eval/run.py --compare docs/verification/e1-eval-ab-attribution-evidence-independent/scene1/a/report.json docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/small-refactor/report.json --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/compare-attempt` | 2（`scene3/compare.exit`） |

产物：

- `scene3/run.stdout.log`、`scene3/run.stderr.log`
- `scene3/small-refactor/report.json`、`scene3/small-refactor/report.md`
- `scene3/small-refactor/session/72fbd58c5bba477e8f23cf4e101e0b48.jsonl`
- `scene3/compare.stdout.log`（空）、`scene3/compare.stderr.log`
- `scene3/compare-attempt.ls.log`

`scene3/compare.stderr.log` 原文：

```text
reports not comparable: task differs (fix-tests vs small-refactor)
```

`scene3/compare-attempt.ls.log` 原文（目录未生成）：

```text
$ ls -la docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/compare-attempt
ls: docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/compare-attempt: No such file or directory
ls exit: 1
```

观察：compare 以退出码 2 拒绝，`scene3/compare-attempt/` 目录不存在，未写入任何 compare 产物。

## 场 4 — 真实 A/B（OpenRouter qwen/qwen3.8-27b）

执行前 `set -a; . ~/.config/minihns/openrouter.env; set +a`；env 文件内容未记录、未复制。

| 侧 | 命令 | 退出码 |
|---|---|---|
| A | `uv run python scripts/eval/run.py --task fix-tests --mode real --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --config-label default --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene4/a` | 0（`scene4/a.exit`） |
| B | `uv run python scripts/eval/run.py --task fix-tests --mode real --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --config-label max-steps-4 --run-arg=--max-steps=4 --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene4/b` | 0（`scene4/b.exit`） |
| compare | `uv run python scripts/eval/run.py --compare <scene4/a/report.json> <scene4/b/report.json> --out docs/verification/e1-eval-ab-attribution-evidence-independent/scene4/compare` | 0（`scene4/compare/compare.exit`） |

产物：

- `scene4/a.stdout.log`、`scene4/a.stderr.log`（stderr 为空）
- `scene4/a/report.json`、`scene4/a/report.md`
- `scene4/a/session/5c227062db854b7b837831d047febba0.jsonl`
- `scene4/b.stdout.log`、`scene4/b.stderr.log`（stderr 为空）
- `scene4/b/report.json`、`scene4/b/report.md`
- `scene4/b/session/910c45abc0d645d79033c8f1e0aa1bfb.jsonl`
- `scene4/compare/compare.stdout.log`、`scene4/compare/compare.stderr.log`（stderr 为空）
- `scene4/compare/compare.json`、`scene4/compare/compare.md`

真实读数：

| 指标 | A (`default`) | B (`max-steps-4`) |
|---|---|---|
| success | true | false |
| steps | 5 | 4 |
| tool_calls | 5 | 6 |
| input_tokens | 9013 | 4587 |
| cache_read_tokens | 12480 | 11904 |
| output_tokens | 475 | 359 |
| first_token_ms | 2287.7 | 2127.6 |
| model_latency_ms | 13804.9 | 10087.9 |
| wall_clock (s) | 15.092 | 11.201 |
| cost_usd | null | null |
| check exit | 0 | 1 |
| replay exit | 0 | 0 |

观察：

- B 侧 `check exit=1`，`report.md` 的 Check output 记录 `test_mul` 失败（`assert 7 == 12`），对应 `--max-steps=4` 在修复完成前截断。
- A 侧 `check exit=0`，同一测试通过。
- 两侧 `report.json` 的 `valid` 均为 `false`（尚未做 `--review-report`），`human_review` 为 `null`。
- 两次运行 `cost_usd` 均为 `null`（未传 `--input-price-per-mtok` / `--output-price-per-mtok`）。

## 场 5 — 用对比做判断的原始材料

无需额外运行。判决材料指向：

- `scene4/compare/compare.md`（存在，已核验内容完整）
- `scene4/compare/compare.json`（存在，JSON 解析通过）

两份文件中的归因结论为：`faster` winner `b`（`model_latency_ms` 13804.9 → 10087.9）、`cheaper` winner `b`（`total_tokens` 21968 → 16850）、`stabler` winner `a`（`success differs`）。是否据此下结论由判决代理裁决。

## 文件完整性核验

- 所有 `report.json` / `compare.json` 均通过 `json.load` 解析。
- 所有 `*.jsonl` 均逐行通过 `json.loads` 解析。
- `stderr` 仅在场景 3 compare 有内容；其余场景 stderr 为空。
- 未发现密钥泄漏。
