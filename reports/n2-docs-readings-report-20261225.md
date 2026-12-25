# #206 组合 PR 内 N2 文档旧读数修复 · 交付报告

- 仓库：`vincento666/mini-harness` ｜ 对象 PR：[#206](https://github.com/vincento666/mini-harness/pull/206) ｜ base `exp/agent-team-0.1.5@3673af1`
- 分支：`change/n2-plus-shell-encoding`
- 执行时间：2026-12-25 07:00–08:52（Asia/Shanghai）
- 结论：**PASS**（docs-only；三端 gates 在最终 head 上全绿），未合并、未 force、未改代码与判据

## 1. 新 head 与推送

| 项 | 值 |
|---|---|
| 原 head | `de62226` |
| **新 head** | **`7cdfc49`**（`7cdfc49bef158dbe6dabc74c46ccfc6b7fc9f6e4`） |
| 推送方式 | `de62226..1677e15` → `1677e15..bb61334` → `bb61334..7cdfc49`，三次都是快进，**无 force** |
| 新增提交 | `1677e15` docs: N2 读数统一到 run 51675637020<br>`bb61334` docs: ADR-0078 与交付报告的 guard 行号/行数对齐<br>`7cdfc49` docs: 记录 POSIX 端覆盖率的 2 行 run 间抖动 |
| 改动范围 | 只 3 个 `docs/**` 文件（`git diff --shortstat de62226 7cdfc49` = 3 files, +66 −55）；`src/**`、`tests/**`、`shell/**`、`pyproject.toml`、`.github/**` 零 diff |

## 2. gates（PR 事件）与 run 记录

**最终 head 的结论 run：[51694337234](https://github.com/vincento666/mini-harness/actions/runs/51694337234)**（`event=pull_request`，head `7cdfc49`）—— **三端 success**：

| 端 | job | pytest | 覆盖率 `--fail-under=94` | mypy --strict |
|---|---|---|---|---|
| ubuntu-latest | [159800224400](https://github.com/vincento666/mini-harness/actions/runs/51694337234/job/159800224400) | `1774 passed, 12 skipped` | `9507 495 94.79%` exit 0 | Success（62 files） |
| windows-latest | [159800224091](https://github.com/vincento666/mini-harness/actions/runs/51694337234/job/159800224091) | `1740 passed, 46 skipped` | `9507 537 94.35%` exit 0 | Success（62 files） |
| macos-latest | [159800224500](https://github.com/vincento666/mini-harness/actions/runs/51694337234/job/159800224500) | `1773 passed, 13 skipped` | `9507 495 94.79%` exit 0 | Success（62 files） |

PR #206 的 check rollup（head `7cdfc49`）：`gates (ubuntu-latest)` / `gates (windows-latest)` / `gates (macos-latest)` / `key-check` / `real-endpoint` / `auto-pr` 全 `SUCCESS`。

**中间 head 的运行记录（如实留档）**：`bb61334` 触发的 run [51683274473](https://github.com/vincento666/mini-harness/actions/runs/51683274473) 未拿到三端——

1. attempt 1：macOS `cancelled`（hosted runner 容量），ubuntu `9507 497 94.77%`、windows `9507 537 94.35%` 均 success；
2. attempt 2：macOS 再次 `cancelled`；
3. attempt 3：macOS 真红在 `tests/test_cli_host_approval_timeout.py::test_a_bounded_timeout_falls_back_to_unavailable`（`StopIteration`，`1 failed / 1772 passed / 13 skipped`），后续步骤 skipped；
4. attempt 4：macOS 第三次 `cancelled`，随后 GitHub 拒绝再 rerun（`job ... cannot be rerun`）。

该 run 的红与本任务无关（docs-only 改动，且 `de62226` 上同一批用例在 run 51675637020 的 macOS 是 `1773 passed`），已由 `7cdfc49` 的 51694337234 覆盖。

## 3. 改动文件清单

```
docs/adr/0078-windows-coverage-gap-fixed-by-measurement-and-platform-exclusions.md   +4  −4
docs/verification/n2-windows-coverage.md                                            +47 −36
docs/verification/n2-windows-coverage-report.md                                     +16 −14
（相对 3673af1 的累计：9 文件 / +350 / −26 / 376 行，仍在 PR 体积门禁 ≤400 行、≤20 文件之内）
```

## 4. 统一/修正的读数与结论（逐条）

| # | 位置 | 旧（已删除或降级为历史） | 新（当前结论） | 依据 |
|---|---|---|---|---|
| 1 | n2-windows-coverage.md §7 表 | windows `9502/534/94.38%`、ubuntu `9502/497/94.77%`、macOS `cancelled` | windows `9507/537/94.35%`、ubuntu `9507/495/94.79%`、macOS `9507/495/94.79%` | run 51675637020 日志逐行；并在 head `7cdfc49` 的 51694337234 上复现 |
| 2 | 同上 §7 mypy 行 | windows **红**：9 条既有错误 | **三端 Success**（62 files） | 51675637020 三端 mypy 步骤原文；欠账由 #202（`88c6e08`）在 base 修掉 |
| 3 | 同上 §1 判据 4 | “Windows 端 mypy 的既有红灯单列” | “三端绿（欠账已由 #202 修掉）” | 同上 |
| 4 | 同上 §5 落点 | `(9502−534)/9502 = 94.38%`，ubuntu 94.77% | `(9507−537)/9507 = 94.35%`（余量 0.35pp），ubuntu/macOS 94.79% | 派生计算 + 两 run 一致 |
| 5 | 同上 §4 开头 | `process_containment` 122 → 80 | **127 → 85**（排除量仍是 42；差额来自 base 上 #202 的 +5 条语句） | 用 coverage 解析器对 `de62226` 源码计数：无 pragma 127 / 有 pragma 85；`fences` 187 → 149 不变 |
| 6 | 同上 §4.1 块表 | 49 / 75-78 / 81-83 / 86-93 / 96-107 / 110-121 / 133-142 | 49 / 87-90 / 93-95 / 98-105 / 109-119 / 122-133 / 145-154（1+2+3+9+9+9+9 = 42） | 逐块对 `de62226` 源码定位，语句数与块级排除实测一致 |
| 7 | 同上 §4 小结 | “7 条 import 期 def/装饰器行（81、86、96、97、110、184、198）” | “93、98、108、109、122、184、198”，73 条不变；删掉“另有 10 条在 ubuntu 上本来也没测到”（当前日志无法复核） | 排除集与源码行号对照；删句理由见下 §6 |
| 8 | 同上 §4.3、§6、ADR 归类口径 | host 派生 guard “5 行（`session/host.py:1843-1844`）”、“`cli/host.py` +30” | 9 行（`session/host.py:1843-1848` 实测 6 行）；`cli/host.py` windows-only 缺号 36 行、`session/host.py` 6 行 | 两 run 的 `Missing` 列集合差 |
| 9 | 同上 §8 回滚 | “回到 92.47%”、`git revert <commit>` | 回到 base `9587 725 92.44%`（dispatch 51671254613@3673af1）；提交号写成实际存在的 `8bc2d71` / `b265fbb` | 分支历史 + PR #206 记录 |
| 10 | n2-windows-coverage-report.md 头部/§1/§4/§5 | 分支 `change/windows-coverage-n2`、PR #198、mypy `ISSUES`、回滚号 `57581ec d8225ae`（仓库中不存在）、上报项 1/2 | 分支 `change/n2-plus-shell-encoding` / PR #206（#203 为来源）；mypy **PASS**；回滚号 `8bc2d71 b265fbb`；上报项 1、2 标“已关闭” | `git cat-file -t` 验证提交号；run 日志 |
| 11 | ADR-0078 正文 / Cost ① / Cost ④ | “预估 9502/534=94.38%”、“分母 9582→9502，94.6x%”、“windows mypy 本来就是红的…作为已知缺口记录” | 实测 `9507/537 = 94.35%`、ubuntu/macOS `94.79%`（分母 9587→9507）；旧预估明确标为已被取代；Cost ④ 改为“已由 #202 修掉，不再是已知缺口” | 同上 |
| 12 | n2-windows-coverage.md §7（新增段） | —（原文档隐含“读数恒定”） | POSIX 端总缺号在 495 ↔ 497 抖动，差额只在 `cli/host.py:1278-1279`（审批超时时序分支）；判据钉 ≥94.40 与地板 94 | run 51675637020 vs 51683274473 同树 ubuntu 逐文件 diff |

“旧 run 51642452148（windows 9502/534/94.38%、ubuntu 9502/497/94.77%、macOS cancelled、windows mypy 红 9 条）”只保留在两处**显式历史**语境：`n2-windows-coverage.md` §2（基线）与 §7「历史（已被 51675637020 取代，不作结论）」；ADR 里也只在“早先预估已被取代”一句中出现。**没有第二套当前结论。**

## 5. PR #206 正文

已更新（经 `PATCH /repos/.../pulls/206`，因为本机 `gh pr edit` 撞上 Projects classic 弃用报错）：

- head 指针 `de62226` → `7cdfc49`，写明三个 `docs/**` 提交与“`de62226 → 7cdfc49` 只动 3 个 docs 文件，+66/−55”；
- 新增 §5.1「docs 提交后的复跑」：run 51694337234 三端 success 的表（job id + pytest + 覆盖率 + mypy），并如实记录中间 head `bb61334` 的 run 51683274473（macOS 两次 cancelled + 一次 `test_cli_host_approval_timeout.py` 的 `StopIteration` 红）；
- §4 总改动改为 `3673af1..7cdfc49` = 9 文件 / +350 / −26 = 376 行、10 个提交；
- §7 回滚与 §8 状态同步（门禁全绿、等用户 09:00 决定合并，#203/#204/#207 未动）。

## 6. 判断与遗留

- **删掉“另有 10 条在 ubuntu 上本来也没测到”**：该句描述的是旧 base 上的状态，当前 run 的 ubuntu `Missing` 列不含任何被排除块的行，无法复核；换成“这 73 条在 ubuntu 上原本计分、排除后不再计分（分母缩小，实测 94.79%）”这一可由日志直接核对的说法。逐块 80 条 / 实减 73 条的账未变。
- **未新增/未放宽任何判据**：`fail_under = 94`、`precision = 2`、三端同地板、`ubuntu ≥ 94.40%` 均原样；没有新 pragma、没有改 `pyproject.toml`、没有改 workflow。
- **POSIX 覆盖率抖动（measured，未定因）**：同树上 ubuntu 495 / 497 两值只差在 `cli/host.py:1278-1279`。是否要把它作为独立缺陷单独立项，由人裁；本次只在文档里记事实与“判据钉区间不钉绝对值”。
- **macOS runner 容量**：本次共 5 个 macOS job（run 51683274473 的 4 个 attempt + run 51694337234 的 1 个），其中 3 次 `cancelled`、1 次 flake 红、1 次 success；容量问题只能重排队，非代码缺陷。
- **同支的 `#207`**（`[auto] change/n2-plus-shell-encoding`，draft，base `main`，作者 `app/github-actions`）由 workflow 自动创建，本任务未动（与 PR #206 正文既有说明一致）。
- **未做**：不合并、不改 base、不 force push、不碰 `#203` / `#204`、不碰代码与测试。

## 7. 复现命令

```bash
gh run view 51694337234 --repo vincento666/mini-harness --json jobs \
  --jq '.jobs[] | {name, databaseId, conclusion}'
gh run view 51694337234 --repo vincento666/mini-harness --log | grep -a 'TOTAL  '
gh run view 51675637020 --repo vincento666/mini-harness --log | grep -a 'TOTAL  '   # 旧三端齐全 run
git diff --numstat de62226 7cdfc49                                                # docs-only 增量
```

## 8. 证据标注

- measured：两 run 的三端 TOTAL / pytest / mypy 原文、job id、PR check rollup、`git diff` 数字、coverage 解析器计数（127/85、187/149）、`Missing` 列集合差。
- inferred：`cli/host.py:1278-1279` 抖动来自“审批超时时序分支”（由该文件跨度与 `tests/test_cli_host_approval_timeout.py` 的用例名推断，未做单点复现）。
- 未验证：本机 `uv sync` 因 `aiohttp>=3.14.5` 在 Python 3.13 上无法解析而失败，故四道门禁只在 CI 上跑（docs-only 提交本就不改代码）；本地未跑 ruff/mypy/pytest。
