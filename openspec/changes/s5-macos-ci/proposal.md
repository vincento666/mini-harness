# s5-macos-ci：proposal

> 门禁矩阵补 `macos-latest` 一端，让 `skipif(not MACOS)` 的 Seatbelt 判据在 CI 上真跑。
> 只改 `.github/workflows/gates.yml`，不动 `src/`、`tests/` 与运行时契约。基线 `trial/agent-rd`
> （`2e9743f7`）；实现提交 `c19f2531`，已随 `a7c26fc3` 合入试运行分支。

## Why

- **Seatbelt 判据长期是 skip**：`tests/test_write_deny.py` 里写拒绝、读遮蔽、出站断网三条
  macOS 真行为用例都挂 `skipif(not MACOS)`；门禁只有 windows / ubuntu 两端时，它们在任何
  CI 上都跑不到，macOS 后端等于没有验收。
- **平台缺口要各端各自可读**：现有工作流已经把覆盖率 `TOTAL` 按端写进步骤摘要；加第三端
  后，「Windows 多少、Linux 多少、macOS 多少」是三条独立事实，不是一个合并数字。

## What Changes

- **唯一改动文件**：`.github/workflows/gates.yml`。
- `jobs.gates.strategy.matrix.os` 从 `[windows-latest, ubuntu-latest]` 改为
  `[windows-latest, ubuntu-latest, macos-latest]`；其余步骤（`uv sync --frozen`、coverage
  erase/run/combine/report、mypy、ruff）与另两端完全一致。
- 顶部注释与覆盖率步骤文案从「两端」改为「各端」，把 macOS 端的目的（S5）写在文件里。

## 明确不做

- **不改测试**：`skipif(not MACOS)` 的判据由既有测试提供，本 change 只提供运行环境。
- **不加 CI 缓存/矩阵参数/新 job**：不拆 job、不改超时、不加 secret；macOS runner 与另两端
  共用同一条 `runs-on: ${{ matrix.os }}`。
- **不补真实端点 / UAT / 变异 / Learning Gate**：本 change 是 CI 配置，真实 macOS 行为由
  CI 运行结果证明；四项收尾等 CI 与本机环境具备后再补（见 `tasks.md` §3–4）。
- **不改主规格**：没有运行时行为变化，不新增 spec delta；归档时只记本 change。

## DSH 对齐

DSH 没有对应的 CI 门禁机制可引（本仓库 `docs/dsh-reference/` 无 CI 章节，`inferred`）。
本 change 沿用仓库既有 D11 门禁矩阵形状（AGENTS.md「命令」四道），不引入新机制。
