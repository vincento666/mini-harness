# e1-task-validity — UAT 场次手册

**状态**：2026-12-02 独立代理执行并判决，2 PASS / 2 PWF / 0 FAIL。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | `--validate-tasks` | oracle 全过、null 全不过 | 单条命令是否够 |
| 2 | 篡改一个 oracle | 验证变红且指出任务 | 错误是否可定位 |
| 3 | 改 check.py 后 compare | digest 不一致被拒 | 提示是否说明原因 |
| 4 | 人跑一个任务真实端点 | oracle / null / 真实三层结论一致 | 报告是否可读 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | `uv run python scripts/eval/run.py --validate-tasks --out docs/verification/e1-task-validity-uat-evidence/scene1` | exit 0；10/10 `verdict=pass`，每条 `oracle_exit=0`、`null_exit=1`（`e1-task-validity-uat-evidence/scene1/validation.json`、`scene1/stdout.txt`、`scene1/exit.txt`） | PASS |
| 2 | 2026-12-02 | 独立执行代理 | `cp -R scripts/eval/tasks /tmp/uat-validity-tasks`，仅给副本的 `fix-tests/oracle/solve.py` 追加 `raise SystemExit(1)`，再调用 `validate_tasks(discover_tasks(...), scene2)` | exit 1；`fix-tests` → `verdict=fail`、`oracle_exit=1`、`null_exit=1`、`reason="oracle/solve.py exit 1"`，其余 9 条 `pass`（`scene2/validation.json`、`scene2/stdout.txt`、`scene2/exit.txt`、`scene2/tampered-solve.py`） | PASS |
| 3 | 2026-12-02 | 独立执行代理 | `run.py --task fix-tests --mode mock --out .../scene3/run-a`；复制 report.json 为 run-b 并把 digest 改成 64 个 b；`run.py --compare .../run-a/report.json .../run-b/report.json --out .../scene3/compare` | run-a exit 0、`success=true`、digest `012cab4e…`；compare exit 2，stderr `reports not comparable: digest differs (012cab4e… vs bbbb…)`；`scene3/compare/compare.json` 不存在（`scene3/run-a/report.json`、`scene3/run-b/report.json`、`scene3/compare.exit.txt`、`scene3/compare.stderr.txt`） | PASS WITH FINDINGS |
| 4 | 2026-12-02 | 独立执行代理 | `run.py --task fix-tests --mode null --out .../scene4/null`；oracle 基线取 `.tmp/eval-validate/validation.json`，真实层取 `.tmp/eval-real-task-validity/report.json` | oracle：`oracle_exit=0`、`null_exit=1`、`verdict=pass`；null：`success=false`、digest `012cab4e…`；real：`provider=openrouter`、`success=true`、digest `012cab4e…`；三层 digest 一致（`scene4/baseline-validation.json`、`scene4/null/report.json`、`scene4/real-report.json`、`scene4/summary.md`） | PASS WITH FINDINGS |

**原始证据**：上表各行「读数」括号内的路径均在 `docs/verification/e1-task-validity-uat-evidence/` 下（目录清单与 `git status` 见其 `README.md`）。

## 独立判决（2026-12-02）

**计分：2 PASS / 2 PASS WITH FINDINGS / 0 FAIL。** 四场判据均被证据满足，判验收通过；下列 findings 须随 change 记录。

1. **场 3 未真的改 `check.py`**：执行代理直接手改 run-b 的 `report.json` 里的 digest，只证明了 `compare_reports` 的 mismatch 分支，没有端到端证明 digest 对 `check.py` 内容变化敏感（该点仅有契约测试覆盖）。场 2 同理只让 oracle 退出 1，未演示契约第 1 条的「oracle 改写 `prompt.md`/`workspace/`/`check.py` → 前后 digest 不同 → 判红并指出被改文件」路径。
2. **场 4 真实层来源未记录命令**：oracle 基线（`.tmp/eval-validate/validation.json`，17:03）与真实层（`.tmp/eval-real-task-validity/report.json`，17:09）都是从 `.tmp` 复制的产物，README 未给出产生它们的命令与退出码；场次内现跑的只有 null 层。真实端点只抽样 `fix-tests` 一个任务（契约允许的「至少一个」，代表性有限）。
3. **digest 不覆盖 `oracle/`**（契约第 3 条有意如此）：场 2 的 `fix-tests` digest 与场 1 相同可作佐证；因此 oracle 代码篡改只能靠 `oracle_exit` 捕获。`meta.json` 仅新增 `version`，未写 digest，符合契约。
4. **仓库污染核查**：`git status --short` 与执行代理 README 的记录逐条一致，UAT 期间新增的未跟踪项只有 `docs/verification/e1-task-validity-uat-evidence/`；`scripts/eval/run.py`、`scripts/eval/tasks/*/meta.json`、`scripts/eval/tests/test_runner.py` 与 10 个 `oracle/solve.py` 的 mtime 均落在 16:58–17:07（早于 17:09 起的取证）；我另按 `run.py` 的 `task_digest` 算法重算 10 个任务 digest，与场 1 证据全部 MATCH，未发现 UAT 期间对任务定义或 runner 的改动。
