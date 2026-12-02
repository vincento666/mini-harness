# e1-task-validity UAT 原始证据（独立执行代理）

执行者：独立执行代理（非实现者）；判决由另一个代理另写，本目录不含判决与验收表。

仓库：`/Users/vincento/work/develop/mini-harness`，执行时 HEAD `31d71c8`（工作区含 change 未提交改动，见末尾 `git status`）。
所有命令在仓库根目录执行，时间 2026-12-02。

## 场 1：`--validate-tasks` 全量校验

命令：

```bash
uv run python scripts/eval/run.py --validate-tasks \
  --out docs/verification/e1-task-validity-uat-evidence/scene1
```

- 退出码：`0`（`scene1/exit.txt`）
- 读数：10 个任务 verdict 全 `pass`；每个 `oracle_exit=0`、`null_exit=1`（`scene1/stdout.txt`、`scene1/validation.json`）
- fix-tests digest：`012cab4e411ce739c1f7cde93c7ab83d05836e940cf0b9210b356f06f504ac3b`
- 证据：`scene1/exit.txt`、`scene1/stdout.txt`、`scene1/stderr.txt`（空）、`scene1/validation.json`

## 场 2：副本篡改 oracle 后应判 fail

做法：`cp -R scripts/eval/tasks /tmp/uat-validity-tasks`，仅在副本的 `fix-tests/oracle/solve.py` 末尾追加 `raise SystemExit(1)`；再用 importlib 加载 `scripts/eval/run.py`，调用
`validate_tasks(discover_tasks(Path('/tmp/uat-validity-tasks')), Path('docs/verification/e1-task-validity-uat-evidence/scene2'))`。

- 退出码：`1`（`scene2/exit.txt`）
- 读数：`fix-tests` → `verdict=fail`、`oracle_exit=1`、`null_exit=1`、`reason="oracle/solve.py exit 1"`；其余 9 个仍 `pass`（`scene2/stdout.txt`、`scene2/validation.json`）
- 备注：`scene2/attempt1-*` 是第一次加载脚本的失败尝试——未把模块注册进 `sys.modules`，`@dataclass` 解析失败；属于取证脚本自身问题，注册后重跑成功，未改实现。
- 备注：`fix-tests` 的 digest 与场 1 相同，说明 `digest` 只覆盖 `prompt.md`/`check.py`/`workspace`，不含 `oracle/`；篡改 oracle 不影响 digest，但会被 oracle_exit 捕获。
- 证据：`scene2/exit.txt`、`scene2/stdout.txt`、`scene2/stderr.txt`、`scene2/validation.json`、`scene2/tampered-solve.py`（篡改后的副本快照）、`scene2/attempt1-{exit,stdout,stderr}.txt`
- 仓库任务目录未被修改：篡改只发生在 `/tmp/uat-validity-tasks`。

## 场 3：digest 漂移后 `--compare` 应拒绝

命令：

```bash
uv run python scripts/eval/run.py --task fix-tests --mode mock \
  --out docs/verification/e1-task-validity-uat-evidence/scene3/run-a
# 复制 run-a/report.json → run-b/report.json，并把 digest 改成 64 个 b
uv run python scripts/eval/run.py \
  --compare docs/verification/e1-task-validity-uat-evidence/scene3/run-a/report.json \
            docs/verification/e1-task-validity-uat-evidence/scene3/run-b/report.json \
  --out docs/verification/e1-task-validity-uat-evidence/scene3/compare
```

- 生成 run-a：退出码 `0`，`mode=mock`、`success=true`、digest `012cab4e...`（`scene3/run-a.stdout.txt`、`scene3/run-a/report.json`）
- 比较：退出码 `2`（`scene3/compare.exit.txt`）
- stderr：`reports not comparable: digest differs (012cab4e... vs bbbb...bbbb)`（`scene3/compare.stderr.txt`）
- `scene3/compare/compare.json` **不存在**（compare_reports 在 digest 校验处直接返回 2，未建目录——`scene3/` 下只有 run-a、run-b）
- 证据：`scene3/scene1-fix-tests-digest.txt`、`scene3/run-a/`、`scene3/run-b/report.json`、`scene3/compare.{exit,stdout,stderr}.txt`

## 场 4：三层一致（fix-tests）

- 基线：`.tmp/eval-validate/validation.json` → `scene4/baseline-validation.json`，`oracle_exit=0`、`null_exit=1`、`verdict=pass`
- null 层（本次新跑）：

```bash
uv run python scripts/eval/run.py --task fix-tests --mode null \
  --out docs/verification/e1-task-validity-uat-evidence/scene4/null
```

  退出码 `0`（报告生成成功），`scene4/null/report.json`：`mode=null`、`success=false`、`valid=false`、`digest=012cab4e...`
- 真实层：`.tmp/eval-real-task-validity/report.json` → `scene4/real-report.json`，`mode=real`、`provider=openrouter`、`success=true`、`digest=012cab4e...`
- 三层 digest 一致 `012cab4e...`；判据 oracle_exit=0、null success=false、real success=true 全部满足
- 证据：`scene4/baseline-validation.json`、`scene4/null/report.{json,md}`、`scene4/real-report.json`、`scene4/summary.md`、`scene4/null.{exit,stdout,stderr}.txt`

## 未修改声明

- 未修改 `scripts/eval/run.py`、`scripts/eval/tasks/**`（prompt/workspace/check/meta/oracle）、未编辑 `docs/verification/e1-task-validity-uat.md`。
- 本目录外仅新增 `/tmp/uat-validity-tasks`（场 2 的临时副本，位于仓库外）。

## `git status --short`（执行结束时）

```text
 M docs/reference/eval-task-sources.md
 M openspec/changes/e1-task-validity/proposal.md
 M openspec/changes/e1-task-validity/specs/eval/spec.md
 M openspec/changes/e1-task-validity/tasks.md
 M scripts/eval/README.md
 M scripts/eval/run.py
 M scripts/eval/tasks/approval-required-write/meta.json
 M scripts/eval/tasks/cross-file-answer/meta.json
 M scripts/eval/tasks/fix-tests/meta.json
 M scripts/eval/tasks/long-context-audit/meta.json
 M scripts/eval/tasks/multi-hop-supply-chain/meta.json
 M scripts/eval/tasks/office-quarterly-report/meta.json
 M scripts/eval/tasks/small-refactor/meta.json
 M scripts/eval/tasks/support-ticket-triage/meta.json
 M scripts/eval/tasks/tool-failure-recovery/meta.json
 M scripts/eval/tasks/tool-timeout-recovery/meta.json
 M scripts/eval/tests/test_runner.py
?? .DS_Store
?? .trae/
?? docs/analysis-e1-eval-paradigm-alignment-2026-12-02.html
?? docs/analysis-harness-gap-decisions-2026-12-01.html
?? docs/kapok-dot-icon.svg
?? docs/prd-web-shell.md
?? docs/verification/e1-task-validity-contract.md
?? docs/verification/e1-task-validity-mutation.md
?? docs/verification/e1-task-validity-uat-evidence/
?? scripts/eval/tasks/approval-required-write/oracle/
?? scripts/eval/tasks/cross-file-answer/oracle/
?? scripts/eval/tasks/fix-tests/oracle/
?? scripts/eval/tasks/long-context-audit/oracle/
?? scripts/eval/tasks/multi-hop-supply-chain/oracle/
?? scripts/eval/tasks/office-quarterly-report/oracle/
?? scripts/eval/tasks/small-refactor/oracle/
?? scripts/eval/tasks/support-ticket-triage/oracle/
?? scripts/eval/tasks/tool-failure-recovery/oracle/
?? scripts/eval/tasks/tool-timeout-recovery/oracle/
?? tests/.DS_Store
```

说明：`M`/`??` 的其余条目是 UAT 开始前就存在的实现改动、change 文档与仓库里原有的未跟踪文件，与本次取证无关；本次新增的只有 `docs/verification/e1-task-validity-uat-evidence/`。仓库任务定义（`scripts/eval/tasks/**`）未被执行代理改动。
