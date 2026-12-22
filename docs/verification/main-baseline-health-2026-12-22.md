# main 基线测试健康度核验（2026-12-22）

**结论：ISSUES**（四道门禁三道绿、覆盖率过线；测试套件两处红，其中一处为确定性平台守卫缺失）

**执行者**：测试工程师（独立会话，未参与实现）· **判决**：独立出结论，不采信任何开发自述
**改动**：零代码改动、零提交、未建 PR；本文件是唯一新增产物（未跟踪）

## 1. 基线事实（实测）

| 项 | 值 |
|---|---|
| `git rev-parse HEAD` | `dd454487a615e50f0ba25d8f1e3e144fe832515b` |
| `main` / `origin/main` | 与 HEAD 同一提交（`git rev-list --left-right --count main...HEAD` = `0 0`） |
| 提交时间 / 主题 | 2026-12-16 10:03:47 +0800 · `docs(openspec): 归档已结束会话自动恢复变更` |
| 工作区 | 干净（`git status --short` 无输出，核验前后各一次） |
| 平台 | Linux x86_64 · Python 3.13.5（`/usr/bin/python3`）· uv 0.12.5 · node v22.23.4 · npm 10.9.9 |
| 依赖安装 | `uv sync --frozen --all-groups` 退出 0；`npm ci` 退出 0（246 包） |

仓库没有 `tsc`/`vitest` 之外的第二套门禁：内核是 Python（uv + ruff + mypy + pytest + coverage），壳 `shell/` 是 TS（`tsc --noEmit` + `vitest`）。两侧都按仓库自带脚本跑。

## 2. 实际执行的命令与退出码

| # | 命令 | 退出码 | 结果 |
|---|---|---|---|
| 1 | `uv run --frozen ruff format --diff src tests` | 0 | 无 diff |
| 2 | `uv run --frozen ruff check src tests` | 0 | 无告警 |
| 3 | `uv run --frozen mypy --strict src` | 0 | `Success: no issues found in 60 source files` |
| 4 | `uv run --frozen coverage erase` | 0 | — |
| 5 | `uv run --frozen coverage run -m pytest -q` | **1** | **1514 passed / 29 skipped / 1 failed / 1 error**，745.57 s |
| 6 | `uv run --frozen coverage combine --keep` | 0 | 合并 370 份，跳过 198 |
| 7 | `uv run --frozen coverage report --fail-under=94 --keep-combined --show-missing` | 0 | `TOTAL 8241 476 94.22%`（地板 94，余量 0.22 pp） |
| 8 | `cd shell && npm run typecheck` | 0 | `tsc --noEmit` 无错 |
| 9 | `cd shell && npm test` | **1** | **535 passed / 1 failed**（76 文件，35.27 s） |
| 10 | `uv run ruff --version`（脚本原样写法） | **1** | 依赖重解析失败，见 §4 |
| 11 | `./scripts/bootstrap.sh` | **1** | 第 16 行 `uv run ruff format --diff` 撞同一个解析失败（hook 已装上，格式基线未验证到） |

覆盖率最低的 5 个模块（差异定位用）：`tools/write_deny.py` 71.05% · `tools/process_containment.py` 86.07% · `events/reader.py` 87.93% · `loop/turn_loop.py` 88.47% · `cli/host_trust.py` 90.71%。

## 3. 失败清单（可复核）

### F1（确定性，2/2 复现）`tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots`

```
mini_harness.tools.command_runner.SandboxUnavailable: 找不到 sandbox-exec：OS 写拒绝不可用
src/mini_harness/tools/write_deny.py:92
```

- 复现：`uv run --frozen pytest -q tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots` → 1 failed（0.32 s，单跑也红）。
- 根因（源码事实）：该用例在 [test_write_deny.py](file:///workspace/mini-harness-eltlk020/tests/test_write_deny.py#L251-L263) 直接构造 `MacSeatbeltWriteDeny`，但**缺 `@pytest.mark.skipif(not MACOS)`**；同文件 290 / 334 行的同类 Seatbelt 用例都有该守卫。
- 影响：任何 Linux 机器上必然红，`gates.yml` 的 `ubuntu-latest` 端会因此红——与交接记录里「ubuntu exit1 可复现」同一形态。macOS 端不受影响（因此历史上本机基线是绿的）。

### F2（间歇，2/5 复现）`tests/test_cli_web.py::test_user_token_cannot_open_data_plane`

```
ERROR ... AssertionError: 进程未优雅退出：-15   (assert -15 == 0)
tests/test_cli_web.py:83
```

- 复现：全量跑 1 次红；`uv run --frozen pytest -q tests/test_cli_web.py` 连跑 4 次 → 首跑红、后 3 次绿（33 passed）。
- 判据位置：[test_cli_web.py](file:///workspace/mini-harness-eltlk020/tests/test_cli_web.py#L69-L83) 的 `_stop()` 断言 `returncode == 0`；报错挂在最后一个用 `web_stack` 夹具的用例的 teardown 上。
- 该判据在 [lessons.md](file:///workspace/mini-harness-eltlk020/docs/lessons.md#L256) 已登记为 `partial`（L-154「常驻进程优雅退出进判据」），与实测一致：信号收尾仍会偶发 -15。

### F3（1/1，环境相关）`shell/tests/core/kernel-diff.test.ts`

```
Test Files 1 failed | 75 passed (76)   Tests 1 failed | 535 passed (536)
execFileSync("uv", ["run", "--project", "..", "python", "tests/kernel_projection.py", ...])
```

- 失败原因不是壳代码：该用例用裸 `uv run` 起 Python 子进程，撞上 §4 的依赖解析卡点（日志里原样带出 `aiohttp>=3.14.5 cannot be used`）。
- 结论：本环境不可判壳侧差分是否成立；要么修 §4，要么该用例改用 `--frozen`。

## 4. 卡点：裸 `uv run` 在本环境不可用（未扩改动）

- 现象：`uv run <任意命令>`、`uv lock --check` 均退出 1：

```
No solution found when resolving dependencies for split (markers: python_full_version >= '3.15'):
Because aiohttp>=4.0.0a0 was yanked ... and only the following versions of aiohttp are available:
    aiohttp<3.14.5
    aiohttp>=4.0.0a0
we can conclude that aiohttp>=3.14.5 cannot be used.
```

- 定位：本沙箱的 PyPI 索引是内网镜像 `https://mirrors.volces.com/pypi/simple/`（`~/.config/uv/uv.toml` 的 `default = true`），该镜像上 `aiohttp==3.14.5` 不可解析；`uv.lock` 走的是带 sha256 的直连 URL，所以 `--frozen` 路径正常。
- 已在 `/tmp` 副本上验证「收窄 `requires-python` 到 `<3.15`」**不能**绕过（同样无解），所以卡点属镜像可用性，不是 `pyproject.toml` 的写法问题。
- 因此仓库自带脚本原样不可跑：`scripts/gates.sh`、`scripts/coverage-report.sh`、`scripts/bootstrap.sh` 都会在第一条 `uv run` 上 exit 1。本次用等价路径执行：`uv sync --frozen --all-groups` 建环境，之后每条命令都加 `--frozen`；判据、命令与依赖集合与脚本一致。
- 对 CI 的影响**未验证**（inferred：GitHub 用官方 PyPI，`uv sync --frozen` + `uv run` 组合不在本环境结论内）。

## 5. 判据边界（PWF）

- 未跑 `shell-gates.sh` 的 Playwright 段（`npm run e2e`）：需要起真实 host/web 服务，属真实端点/UAT 一类，不在「类型检查 + 单元测试」范围内。浏览器二进制存在（`~/.cache/ms-playwright/chromium-1255`），所以这是范围外的选择，不是环境缺失。
- 未跑 `scripts/eval/tests`（E1 评测子集，按仓库约定不进四道门禁）。
- 29 skipped 未逐条展开原因；已知其中至少一员是该跳没跳（F1）。文档记录 macOS 基线为 7 skipped，本次 Linux 为 29，差异未核实（inferred）。
- 覆盖率 94.22% 是本环境读数；`pyproject.toml` 注明 macOS/Windows 分支结构不可达，跨平台读数不可直接比较。

## 6. 给架构规划师的三条客观事实

1. 静态面是干净的：ruff format / ruff check / mypy --strict 三道 0 退出，60 个源文件零告警——类型层面没有欠账。
2. 测试面有两处红且都不需要改产品代码就能定性：F1 是**测试自身的平台守卫缺失**（Linux 必红，会拖 ubuntu CI），F2 是**优雅退出判据的间歇失败**（已登记为 partial）。
3. 覆盖率余量只剩 0.22 pp（94.22 vs 地板 94）；`write_deny.py` 71.05% 是最大的单点缺口，且正是 F1 所在文件。
