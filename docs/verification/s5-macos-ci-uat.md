# s5-macos-ci：UAT 场次手册（骨架，未执行）

> ADR-0025 / ADR-0050：执行者与判决者都不是实现者，判决独立。**本文件只有场次与观察表骨架，尚未跑、尚未判决**，change 不得据此归档。
> 本 change 只改 `.github/workflows/gates.yml`，所有场次都在 GitHub Actions 的 `macos-latest` runner 上跑；本开发沙箱是 Linux，无法代跑任何一场。

## 跑之前的准备

1. 确认待跑提交：实现提交 `c19f2531`（已随 `a7c26fc3` 进 `trial/agent-rd`），记下这次 workflow run 的 URL 与 `head_sha`。
2. 同一次 run 里取三个 job：`windows-latest` / `ubuntu-latest` / `macos-latest`，场次 1–3 都按同一 run 对照，不跨 run 拼证据。
3. 场次 2 需要 macOS 端 pytest 摘要里的 `passed / skipped` 计数，以及被跳过的用例名；场次 3 需要「覆盖率」那一步的摘要与 annotation 原文。

## 场次

### 场次 1 — macOS 端四道门禁与另两端同构

**步骤**：打开同一次 run 的 `macos-latest` job，逐条对照 `ubuntu-latest` 的步骤名单。

**期望**：job 为绿；步骤名单与另两端一致（`uv sync --frozen`、coverage erase/run/combine/report、mypy、ruff 都在）；`runs-on` 仍是 `${{ matrix.os }}`，没有给 macOS 单开的 job。

### 场次 2 — Seatbelt 判据由 skip 变 pass

**步骤**：读 macOS 端 pytest 摘要里与 `tests/test_write_deny.py`、`tests/test_cli_os_write_deny.py` 相关的用例。

**期望**：`skipif(not MACOS)` 的 Seatbelt 用例在 macOS 端是 passed（不再 skipped）；macOS 端的 skipped 计数比 `ubuntu-latest` 端少，差值等于这些用例的条数；被跳过名单里没有它们。

### 场次 3 — macOS 端覆盖率 TOTAL 可见

**步骤**：读「覆盖率」步骤的摘要与 annotation。

**期望**：macOS 端出现自己的 `TOTAL` 数字（不是三端合并的一个数），annotation 与摘要里的数字一致，且不低于 `pyproject.toml` 的地板。

### 场次 4 — 坏法可见性（反向）

**步骤**：在 `change/` 之外的临时分支上制造两个坏法各跑一次——① `matrix.os` 里的 `macos-latest` 拼错成 `macos-lates`；② 给 macOS 端临时加一条必失败判据。看 job 结果。

**期望**：① 该 job 起不来并以红收场（不是静默少跑一端）；② job 红，失败点在 macOS 端而不是被跳过或被 `continue-on-error` 吞掉。两次都记下 run URL，实验分支用完即删、不合入。

## 观察表

| 场次 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|
| 1 | macOS job 结论与步骤名单 | 待填（run URL + `head_sha` + 步骤截图/文本） | 未判 |
| 1 | `runs-on` 与 job 数 | 待填 | 未判 |
| 2 | Seatbelt 用例 passed、skip 名单 | 待填（pytest 摘要片段） | 未判 |
| 2 | macOS 与 ubuntu 的 skipped 差值 | 待填 | 未判 |
| 3 | `TOTAL` 出现在摘要与 annotation | 待填 | 未判 |
| 4 | 坏法 ① / ② 的 job 结论 | 待填（两次 run URL） | 未判 |

## 已知无法本地验证的部分

- macOS runner 上 `sandbox-exec` 是否可用、Seatbelt profile 与 Linux 环境假设是否冲突（`/private/var/tmp`、路径大小写）——只能由 CI 实跑判；冲突处置须人裁（见 `verification-contract.md` §3）。
- runner 的耗时与稳定性、是否设为必需检查（branch protection）不属本 UAT。
