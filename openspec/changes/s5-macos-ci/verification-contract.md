# s5-macos-ci：验证契约

**日期**：2026-12-15。门禁矩阵补 `macos-latest`，只改 `.github/workflows/gates.yml`。

## 0. 目标与证据等级

**一句话目标**：CI 的 gates job 在 macOS 上跑同一套四道门禁，让 Seatbelt 判据不再永远是 skip。

**可观察行为**：

1. 工作流 YAML 可解析，`jobs.gates.strategy.matrix.os` 恰为
   `windows-latest` / `ubuntu-latest` / `macos-latest` 三项（本机可跑）。
2. `jobs.gates.runs-on` 仍是 `${{ matrix.os }}`，步骤列表与另两端共用同一份（本机可跑）。
3. macOS runner 上 pytest 全量跑完，`skipif(not MACOS)` 的 Seatbelt 用例 pass（**只有 CI 能跑**）。
4. macOS 端的覆盖率 `TOTAL` 进入步骤摘要与 annotation（**只有 CI 能跑**）。

**证据等级**：1–2 = measured（本地 `yaml.safe_load` + 结构断言，提交 `c19f2531` 自述
「本地只做 YAML 解析与结构校验」）；3–4 = **unverified**（等 CI 实跑）。

## 1. 判据（映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| macOS 入矩阵 | 拼错 runner 名；只在注释里写 macOS 而矩阵没加；保留旧的「两端」列表 | `matrix.os` 逐项相等，含 `macos-latest` |
| 三端同构 | 给 macOS 单开 job 或 `runs-on: macos-latest` 写死，导致另两端不再跑 | `runs-on` 是 `${{ matrix.os }}`，gates job 唯一 |
| 步骤不缩水 | macOS 端跳过 pytest / coverage / mypy / ruff | 步骤名单与改动前一致 |
| Seatbelt 真跑 | CI 上仍 skip 或测试被条件排除 | macOS 端日志里对应用例显示 passed，skip 数比 Linux 端少 |

## 2. 不验什么

- 不验 `src/`、`tests/` 与运行时契约：本 change 不改它们。
- 不验 macOS 上的真实 provider 调用：门禁的 seam ⑥ 连本地假端点。
- 不验 macOS runner 的耗时与稳定性（只记 CI 结果，不加自定义超时）。
- 不验 `openspec validate --all --strict`：本沙箱无该 CLI。

## 3. 待裁决

- macOS 端首跑若暴露 Seatbelt 用例与 Linux 环境假设冲突（路径、`/private/var/tmp`、
  `sandbox-exec` 可用性），是改测试还是降级为 skip，须由人裁决，不在本 change 自行放宽。
- 是否把 macOS 端设为必需检查（branch protection）由 CI 接入方决定。
