# PR #202 独立验收报告

- **结论：PASS**
- **验收时间**：2026-12-25（Asia/Shanghai）
- **验收角色**：测试工程师（独立新会话，只读；未 merge、未 push、未改产品代码）
- **验收对象**：`vincento666/mini-harness` PR #202（draft）
  - base：`exp/agent-team-0.1.5` @ `1140016381f041e7c2c1e4d78605bbfce1021a24`
  - head：`fix/win32-mypy-process-containment` @ `4c604a3fcafabd110d819cb0a2fd370d309b217d`
  - 提交：`1140016` → `88c6e08`（fix）→ `4c604a3`（docs），线性 2 提交
  - 文件：2 个（`src/mini_harness/tools/process_containment.py`、`docs/verification/win32-mypy-process-containment.md`）
- **验收环境**：独立克隆到 `/tmp/pr202-verify` 并 `git checkout 4c604a3`，`uv sync --frozen`；Python 3.13.5、uv 0.12.5、mypy 2.4.0、ruff 0.17.1、pytest 9.1.1、coverage 7.16.2（全部 measured）。

## 判据逐条结论

| # | 判据 | 结果 | 标注 |
|---|---|---|---|
| 1 | `mypy --strict src --platform win32` 与 `mypy --strict src` 均 exit 0 | PASS | measured |
| 2 | ruff format / check 绿 | PASS | measured |
| 3 | `pytest -q tests/test_process_containment.py` 10 passed；`bash scripts/gates.sh` 1755 passed / 31 skipped | PASS | measured |
| 4 | `coverage report --fail-under=94` TOTAL 94.39% exit 0 | PASS | measured |
| 5 | diff 仅源码 + 验证文档，`pyproject.toml` 零改动；无全局 ignore / 降 strict / `# noqa`；POSIX 仍取原生 `killpg`/`SIGKILL`，行为面不变 | PASS | measured（POSIX 运行时实测；Windows 路径仅静态核对） |
| 6 | 无 force、base 正确 | PASS | measured（API/远端 ref 核对） |

## 命令与日志原文

### 基线复现（base `1140016`，独立克隆 `/tmp/pr202-base`）

```text
$ uv run --frozen mypy --strict src --platform win32
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:76: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:81: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:86: error: Module has no attribute "killpg"  [attr-defined]
src/mini_harness/tools/process_containment.py:133: error: Module has no attribute "SIGKILL"; maybe "SIGILL"?  [attr-defined]
src/mini_harness/tools/process_containment.py:217: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:272: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:285: error: Unused "type: ignore" comment  [unused-ignore]
src/mini_harness/tools/process_containment.py:290: error: Unused "type: ignore" comment  [unused-ignore]
Found 9 errors in 1 file (checked 62 source files)
exit=1
```

与 PR 描述、验证文档所列 9 条完全一致（行号、错误码、条数均一致）。

### 判据 1：mypy（head `4c604a3`）

```text
$ uv run --frozen mypy --strict src --platform win32
Success: no issues found in 62 source files
exit=0

$ uv run --frozen mypy --strict src
Success: no issues found in 62 source files
exit=0
```

### 判据 2：ruff（head `4c604a3`）

```text
$ uv run --frozen ruff format --diff src tests
177 files already formatted
exit=0

$ uv run --frozen ruff check src tests
All checks passed!
exit=0
```

### 判据 3：单文件测试 + 全量 gates

```text
$ uv run --frozen pytest -q tests/test_process_containment.py
..........                                                               [100%]
10 passed in 15.67s
exit=0
```

```text
$ bash scripts/gates.sh
177 files already formatted
All checks passed!
Success: no issues found in 62 source files
...
1755 passed, 31 skipped in 827.79s (0:13:47)
exit=0
```

### 判据 4：覆盖率（gates 之后 combine + report）

```text
$ ls .coverage* | wc -l
602
$ uv run --frozen coverage combine --keep
Combined 400 files, skipped 202
exit=0

$ uv run --frozen coverage report --fail-under=94 --show-missing
...
src/mini_harness/tools/process_containment.py     127     17  86.61%   78, 101-102, 110-111, 136, 148-150, 200, 209-210, 320-321, 325-327
...
TOTAL                                            9587    538  94.39%
exit=0
```

- 总计 `9587 / 538 / 94.39%`，与验证文档一致；`process_containment.py` 86.61% 也与文档一致。
- 新增辅助函数 `_posix_killpg` / `_posix_sigkill`（第 66–72 行）不在 missing 列表内，未新增不可达语句（measured）。

### 判据 5：diff 范围与约束

```text
$ git diff --stat 1140016..4c604a3
 docs/verification/win32-mypy-process-containment.md | 72 ++++++++++++++++++++++
 src/mini_harness/tools/process_containment.py      | 36 ++++++++---
 2 files changed, 98 insertions(+), 10 deletions(-)

$ git diff 1140016..4c604a3 -- pyproject.toml | wc -l
0

$ git diff --check 1140016..4c604a3
exit=0
```

- 新增 `type: ignore` / `noqa` 检索：diff 的新增行中**没有**实际指令；仅在中文注释/文档里出现「type: ignore」字样。原 4 处 `# type: ignore[attr-defined]` 已删除。
- `pyproject.toml` 中 `strict = true`、覆盖率地板 `fail_under = 94` 与基线完全相同（零 diff）。
- POSIX 运行时实测（`PYTHONPATH=src`）：

```text
SIGKILL native: 9 helper: 9 equal: True
killpg dispatch calls: [(424242, 9)]
native os.killpg is orig: True
alive before: True
alive after SIGKILL: False
```

即：`_posix_sigkill()` 返回原生 `signal.SIGKILL`（9）；monkeypatch `os.killpg` 能拦截到 `_posix_killpg(424242, 9)`，证明运行时仍走原生 `os.killpg`；真实新会话进程组 `_group_alive` 由 `True` 经 `_posix_killpg(..., SIGKILL)` 变为 `False`。结合 7 条 POSIX 行为用例全绿，POSIX 行为面不变（measured）。
- Windows 路径未在 Windows 上执行（inferred）：`_CtypesJobApi` 仍仅在 win32 构造、`# pragma: no cover` 保留，`getattr(ctypes, "WinDLL"/"get_last_error", None)` 在 win32 typeshed/运行时下取到原生对象，调用序列不变。

### 判据 6：base 与 force 核对

```text
$ git ls-remote origin refs/heads/exp/agent-team-0.1.5 refs/heads/fix/win32-mypy-process-containment
1140016381f041e7c2c1e4d78605bbfce1021a24	refs/heads/exp/agent-team-0.1.5
4c604a3fcafabd110d819cb0a2fd370d309b217d	refs/heads/fix/win32-mypy-process-containment

$ git merge-base 4c604a3 1140016
1140016381f041e7c2c1e4d78605bbfce1021a24

$ git log --format='%H %P %s' 1140016..4c604a3
4c604a3fcafabd110d819cb0a2fd370d309b217d 88c6e086acc9c8b431cfab3bcc8b5c1482ba413c docs(verification): 记录 process_containment win32 mypy 修复证据与回滚
88c6e086acc9c8b431cfab3bcc8b5c1482ba413c 1140016381f041e7c2c1e4d78605bbfce1021a24 fix(types): 修复 process_containment 的 win32 mypy 9 条既有错误
```

- GitHub API：PR `base.sha = 1140016…`、`head.sha = 4c604a3…`、`draft = true`、`changed_files = 2`、`commits = 2`、`mergeable_state = clean`；base 分支与 head 分支远端 tip 均与上述 SHA 一致。
- Timeline API 仅返回 2 条 `committed` 事件，无 `head_ref_force_pushed` / force-push 记录；提交链为线性快进（`1140016` → `88c6e08` → `4c604a3`），未改写基线历史（measured，基于 GitHub timeline 与远端 ref）。

## 非阻塞观察

1. PR head 上的 GitHub Actions `gates` check 状态为 **SKIPPED**（conclusion `SKIPPED`），即本次未取得三端远端 CI 结果；本次验收为本地独立复跑全量 `scripts/gates.sh`（exit 0）。若合入前流程要求三端 `gates` 全绿，需另行触发/确认，**不影响本次判据 1–6 的 PASS 结论**。
2. 验证文档所述耗时（833.16s）与本轮实测（827.79s）同量级，通过数完全一致（1755 passed / 31 skipped）。
3. `_posix_killpg` / `_posix_sigkill` 在 win32 上若被误调用会得到 `None`（静态 `cast` 不改变运行时），但现有调用路径均先按 `platform == "win32"` 分流，Windows 上不可达；属既有分支边界，不构成回归。

## 复现步骤

```bash
git clone -q /workspace/mini-harness-cvxz0m98 /tmp/pr202-verify
cd /tmp/pr202-verify
git fetch -q origin 4c604a3fcafabd110d819cb0a2fd370d309b217d
git checkout -q -b verify-pr202 4c604a3fcafabd110d819cb0a2fd370d309b217d
uv sync --frozen
uv run --frozen mypy --strict src --platform win32
uv run --frozen mypy --strict src
uv run --frozen ruff format --diff src tests
uv run --frozen ruff check src tests
uv run --frozen pytest -q tests/test_process_containment.py
bash scripts/gates.sh
uv run --frozen coverage combine --keep
uv run --frozen coverage report --fail-under=94 --show-missing
```

## 范围声明

本次验收仅读：未 merge、未 push、未修改被验收分支与产品代码；产物仅为本报告与 PR #202 上的验收结论评论。验收工作区 `/workspace/mini-harness-cvxz0m98` 的分支（`trae/agent-06642ddc47a478f2` @ `dd45448`）与已跟踪文件未动，仅新增本报告这一未跟踪文件。
