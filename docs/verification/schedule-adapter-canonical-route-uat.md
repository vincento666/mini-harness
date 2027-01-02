# schedule-adapter-canonical-route UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/schedule-adapter-canonical-route/specs/schedule-adapter-canonical-route/spec.md`（ADDED 2 条）与 `proposal.md` 的可执行验收 A1–A4。

## 人专场次

预计 0 个——纯路径口径与协议面减法，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 不在本 UAT 判据内

- **真实端点复验**（用户 2027-01-02 07:32 明确不在本任务范围，另有人做）。
- 11 契约 §2 的端点集合本身（不变）、workbench 侧 proposals 面（11 §2 已裁不启用）。
- 壳侧路径与 `cli/host.py` 的转发目标（本轮明确不动）。

## 跑前准备

```bash
cd <工作树>            # 含 openspec/changes/schedule-adapter-canonical-route 的仓库根
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
uv --version && node -v && pnpm -v
```

sidecar 依赖需已安装（`cd sidecar/schedule-adapter && pnpm install --frozen-lockfile`）。

## 场次

| 场次 | 做法 | 观察表 |
| --- | --- | --- |
| U1 双前缀同实现（核心回归点） | `cd sidecar/schedule-adapter && npx vitest run` | 新增用例「canonical /api/* 与兼容 /schedule/* 命中同一实现」通过；通过数 135 / 失败 1，失败只许是钉住的 `stage-wip-limit.test.ts::013.2` |
| U2 Node 门禁 | `cd sidecar/schedule-adapter && bash scripts/gate.sh` | 退出码 0；`tsc --noEmit` 无错；vitest 那行 135 passed / 1 failed；漂移对账末行 `共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0` |
| U3 mini 侧协议面减法 | 仓库根 `uv run pytest tests/test_schedule_tools.py -q` | 4 passed；含新用例「includePending 不存在、不再请求 /api/proposals」 |
| U4 静态门禁 | 仓库根 `uv run ruff check src tests`；`uv run mypy --strict src` | 两条均退出码 0、无错 |
| U5 规格校验 | `uv run openspec validate schedule-adapter-canonical-route --strict` | 退出码 0，无 error |
| U6 只读静态核对 | `grep -n 'includePending\|proposals' src/mini_harness/tools/schedule_tools.py`；`grep -c '"/schedule/' sidecar/schedule-adapter/src/adapter.ts`；`git diff origin/main --stat -- src/mini_harness/cli/host.py src/mini_harness/cli/web.py shell/` | 前两条输出为空 / 计数 0；第三条输出为空 |
| U7 归档门禁 | 仓库根 `bash scripts/check-change.sh schedule-adapter-canonical-route` | 退出码 0；**已知例外**：`scripts/check-import-boundaries.py` 报的 `provider -> attachments` 在 `origin/main@6917a46f` 基线上已是红的（来自基线提交 `f934df42`，与本 change 无关）——须确认改动前后是同一条红项 |
| U8 工作树状态 | `git status --short`；`git log --oneline -1` | 只有本 change 声明写域内的文件被改；未 push、未开 PR、未 merge |

## 观察表（独立代理执行并判决：session `mvs_4103744ad7394813af771b8927faf9ac`）

> 执行者与判决者均非实现者。第一轮判决 **FAIL**（唯一原因：本轮新增测试里的 `pytest.raises(Exception)` 触发 ruff B017，CI 同款门禁会红）；修复后复跑 **PASS WITH FINDINGS**（findings 为基线既有红项，见下）。

| 场次 | 原始证据（命令输出/日志片段） | 判决 |
| --- | --- | --- |
| U1 | `npx vitest run` → `Test Files 1 failed \| 18 passed (19)`；`Tests 1 failed \| 135 passed (136)`；失败仅钉住的 `× 013.2 the delete / undo restore sends the recorded stage's limit…`。新增用例 verbose 行：`✓ tests/adapter.test.ts > canonical /api/* 与兼容 /schedule/* 命中同一实现：同响应体、同 revision、同一份数据 118ms` | PASS |
| U2 | `bash scripts/gate.sh` 退出码 0；`vitest：135 passed / 1 failed（钉住的已知失败 1 条）`；`共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0` | PASS |
| U3 | `uv run pytest tests/test_schedule_tools.py -q` → `.... [100%]` / `4 passed in 0.35s` | PASS |
| U4 | `uv run ruff check src tests` → 首轮退出码 1（B017 `tests/test_schedule_tools.py:64`，本轮新增行；基线 `origin/main` 为 `All checks passed!`）；改用 `pytest.raises(ValidationError)` 后复跑 → `All checks passed!` 退出码 0；`uv run ruff format --diff src tests` → `214 files already formatted`；`uv run mypy --strict src` → `Success: no issues found in 78 source files` 退出码 0 | PASS（修复后） |
| U5 | `uv run openspec validate schedule-adapter-canonical-route --strict` 退出码 0 → `Change 'schedule-adapter-canonical-route' is valid` | PASS |
| U6 | `grep -n "includePending" src/mini_harness/tools/schedule_tools.py` → 无输出（exit 1）；`grep -n "proposals" src/mini_harness/tools/schedule_tools.py` → 无输出（exit 1）；`grep -c '"/schedule/' sidecar/schedule-adapter/src/adapter.ts` → `0`；`git diff origin/main --stat -- src/mini_harness/cli/host.py src/mini_harness/cli/web.py shell/` → 空输出 | PASS |
| U7 | `bash scripts/check-change.sh schedule-adapter-canonical-route` → 退出码 1；红项两处：① `依赖方向校验未通过：provider -> attachments（provider 只允许 contracts, events）：…/src/mini_harness/provider/openai_compat.py`——独立代理用 `git archive origin/main` 解到 `/tmp/baseline_main` 跑基线版脚本得**同一条消息、同一个文件**、`BASELINE_EXIT=1`，证明是基线既有（提交 `f934df42`），与本 change 无关；② 首轮报「缺 `docs/verification/schedule-adapter-canonical-route-uat.md` / `-mutation.md`」——本轮补齐两份证据文档后该红项消除 | PASS WITH FINDINGS（findings＝基线既有 import 边界红项） |
| U8 | `git status --short` → `M docs/agent-team/08-schedule-fusion-contract.md`、`M docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`、`M sidecar/schedule-adapter/src/adapter.ts`、`M sidecar/schedule-adapter/tests/adapter.test.ts`、`M src/mini_harness/tools/schedule_tools.py`、`M tests/test_schedule_tools.py`、`?? openspec/changes/schedule-adapter-canonical-route/`（另有本轮新增的两份 `docs/verification/` 证据文件）；`git log --oneline -1` → `6917a46f Merge pull request #286 from vincento666/change/schedule-vendored-core`（未 push、未开 PR、未 merge） | PASS |

**总结判决：PASS WITH FINDINGS** —— 四条行为判据（A1–A4）全部实测通过；findings 只有一条：基线既有的 `provider -> attachments` 依赖方向红项（不属本 change 写域，归 `change/provider-import-boundary` 那条线）。

## 补充证据（实现者补跑，2027-01-02）

| 项 | 命令 | 真实输出 |
| --- | --- | --- |
| 全量 pytest（基线对照） | `git archive origin/main` 解到 `/tmp/base_main` 后跑全量（默认 basetemp） | `1 failed, 2209 passed, 13 skipped in 584.95s`；失败仅 `tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope`——**基线同样失败**，与本 change 无关 |
| 本分支全量 pytest（默认 basetemp） | 仓库根 `pytest -q` 全量 | `2 failed, 2209 passed, 13 skipped in 571.12s`；除上面那条外多一条 `tests/test_cli_host_approval_timeout.py::test_a_bounded_timeout_falls_back_to_unavailable`——该用例单跑 3 次（本分支与基线各 3 次）均 `9 passed`，属超时敏感的全量并发下的偶发，非本 change 引入（本 change 未碰 host/approval 路径） |
| 全量 pytest（带 `--basetemp=.tmp/gates-*`） | 仓库根 `pytest -q --basetemp=.tmp/gates-z -p no:cacheprovider` 全量 | 本分支 `34 failed, 2177 passed, 13 skipped`；**基线同参数同结果**（`tests/test_skills.py` 24 failed + 其余 10 条）——basetemp 落在仓库内会让 skills 发现自举污染，属既有现象，与本 change 无关；单跑 `tests/test_skills.py`（不带 basetemp）在本分支与基线均 `53 passed` |
| 覆盖率 | `coverage erase` → `coverage run -m pytest -q --basetemp=.tmp/gates-* -p no:cacheprovider` → `scripts/coverage-report.sh` | `TOTAL 12413 622 94.99%`（地板 94，precision=2）——**通过** |
| openspec 全量 | `uv run openspec validate --all --strict` | 本分支 `57 passed, 2 failed (59 items)`；基线 `56 passed, 2 failed (58 items)`——同样两个既有 change（`agent-team-dsh-parity`、`main-gate-fix`）失败，本 change 新增项通过 |

## Learning Gate

- 可执行：无新增（本轮的判据已在本 change 内落地为 vitest 用例与 pytest 用例，落到 `sidecar/schedule-adapter/scripts/gate.sh` 与 `scripts/check-change.sh` 的既有链路）。
- 判断：前缀口径分歧应在**适配层**收敛——上游路径的 canonical 形态由上游契约（08 契约 §4）单点定义，下游各层（工具、宿主代理、壳）各自再写一遍前缀就会漂移；收敛时保留旧路径作为兼容别名，且两条前缀必须落同一张路由表而非两份实现。
- 一次性：`provider -> attachments` 的 import 边界红项是 `origin/main` 基线既有（`f934df42`），与日程链路无关，归 `change/provider-import-boundary` 那条线处理，不在本 change 内修。
