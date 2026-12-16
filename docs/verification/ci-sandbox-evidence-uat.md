# ci-sandbox-evidence：UAT 场次手册（骨架，未执行）

> ADR-0025 / ADR-0050：执行者与判决者都不是实现者，判决独立。**本文件只有场次与观察表骨架，
> 尚未跑、尚未判决**，change 不得据此归档。
> 本 change 只改 `.github/workflows/gates.yml`，所有场次都在 GitHub Actions 的 runner 上跑；
> 本开发沙箱是 Linux 且未接入 CI，无法代跑任何一场。

## 跑之前的准备

1. 确认待跑提交：`trial/agent-rd` 上的 CI 补丁提交，记下这次 workflow run 的 URL 与 `head_sha`。
2. 同一次 run 里取三个 job：`windows-latest` / `ubuntu-latest` / `macos-latest`；场次 1–3 按同一
   run 对照，不跨 run 拼证据。
3. 场次 2 需要 ubuntu 端 pytest 摘要里的 `passed / skipped` 计数与被跳过的用例名。

## 场次

### 场次 1 — ubuntu 端装上了 bubblewrap 且在 pytest 之前

**步骤**：打开同一次 run 的 `ubuntu-latest` job，看步骤顺序与 `装 bubblewrap` 这一步的结论。

**期望**：该步骤存在、为绿，位置在 `uv sync --frozen` 之后、`pytest 全量` 之前；`windows-latest`
与 `macos-latest` 的步骤名单里没有这一步。

### 场次 2 — Linux 真行为判据由 skip 变 pass

**步骤**：读 ubuntu 端 pytest 摘要里 `tests/test_write_deny.py` 的 `test_bwrap_*` 用例。

**期望**：`skipif(not (LINUX and BWRAP))` 的用例在 ubuntu 端是 passed；skip 名单里没有它们，
且 ubuntu 端 skipped 数比改动前同一端少，差值等于这些用例的条数。

### 场次 3 — macOS 端在 40 分钟预算内跑完

**步骤**：读 `macos-latest` job 的总耗时与结论。

**期望**：总耗时小于 40 分钟且 job 为绿；若仍在 40 分钟触顶，说明预算不足，须回到 §3 待裁决。

### 场次 4 — 坏法可见性（反向）

**步骤**：在 `change/` 之外的临时分支上制造两个坏法各跑一次——① 删掉 `装 bubblewrap` 这一步；
② 把 `装 bubblewrap` 的 `if` 改成 `runner.os == 'Windows'`。

**期望**：① ubuntu 端 `test_bwrap_*` 回到 skipped（证明这一步是证据来源）；② 同样回到 skipped
或该步因找不到 `apt-get` 形态而红。两次都记 run URL，实验分支用完即删、不合入。

## 观察表

| 场次 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|
| 1 | bubblewrap 步存在、为绿、位置正确 | 待填（run URL + `head_sha` + 步骤文本） | 未判 |
| 1 | 另两端没有该步 | 待填 | 未判 |
| 2 | `test_bwrap_*` passed、skip 名单 | 待填（pytest 摘要片段） | 未判 |
| 2 | ubuntu 端 skipped 计数变化 | 待填 | 未判 |
| 3 | macOS 端总耗时与结论 | 待填 | 未判 |
| 4 | 坏法 ① / ② 的 job 结论 | 待填（两次 run URL） | 未判 |

## 已知无法本地验证的部分

- ubuntu runner 的 apt 源是否稳定提供 `bubblewrap`、`bwrap` 是否被允许在该 runner 的
  namespace 配置下起沙箱——只能由 CI 实跑判；装不上或跑不动时的处置须人裁（见
  `verification-contract.md` §3）。
- macOS runner 的真实耗时与稳定性、三端是否设为必需检查（branch protection）不属本 UAT。
