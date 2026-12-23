# ci-sandbox-evidence：proposal

> 一句话：把门禁补成「能产出真实平台证据」的形状——ubuntu 端装 `bubblewrap`，让 S2/S3 的
> Linux 真行为判据不再永远 skip；超时按端给，macOS 端不再被 20 分钟上限掐断。
> 只改 `.github/workflows/gates.yml`，不动 `src/`、`tests/`、`shell/` 与运行时契约。
> 基线 `trial/agent-rd`（`e84a8e29`）。

## Why

- **Linux 真行为判据在 CI 上同样是 skip**：`tests/test_write_deny.py` 里 OS 写拒绝、敏感路径
  读遮蔽、默认断网三条真行为用例挂 `skipif(not (LINUX and BWRAP))`；ubuntu runner 不自带
  `bwrap`，不装这一端只剩 argv / profile 的规划层断言，S2/S3 的真实子进程行为一条都没跑。
- **macOS 端有超时风险**：S5 把 `macos-latest` 加进矩阵后整 job 仍共用 20 分钟；macOS
  runner 装依赖与跑全量都更慢，触顶时整端红，而且红的原因是超时不是判据。
- **每端缺口要各自可读**：超时写进矩阵，「哪个端被掐、预算几分钟」是三条独立事实。

## What Changes

- 唯一改动文件 `.github/workflows/gates.yml`：
  - `strategy.matrix` 从 `os: [三条]` 平铺改成 `include:` 三条 `{os, timeout}`；job 级
    `timeout-minutes` 改成 `${{ matrix.timeout }}`（windows 20 / ubuntu 20 / macOS 40），
    `runs-on` 仍取 `${{ matrix.os }}`。
  - 新增一步 `装 bubblewrap`：`if: runner.os == 'Linux'`，
    `sudo apt-get update && sudo apt-get install -y bubblewrap`，位置在 `uv sync --frozen`
    之后、`coverage erase` / pytest 之前。
  - 其余 step 与触发条件逐字不变；`macos-latest` 保留。

## 明确不做

- **不改 `src/` / `tests/`**：没有运行时行为变化，不新增 spec delta，不改主规格。
- **不钉 bubblewrap 版本、不加第三方源**：用发行版自带包；装不上就是这一步红，不静默降级成 skip。
- **不加缓存 / 新 job / 分支保护**：不拆 job、不加 secret、不动必需检查清单。
- **不补真实端点 / UAT / 变异 / Learning Gate**：本 change 只产出「CI 能真跑」的形状，
  行为证据要等 CI 实跑（见 `tasks.md` §3–4）。

## DSH 对齐

DSH 没有对应的 CI 门禁机制可引（`inferred`：本仓库 `docs/dsh-reference/` 无 CI 章节）。
本 change 沿用仓库既有的 D11 门禁矩阵形状，只补运行环境与超时预算，不引入新机制。
