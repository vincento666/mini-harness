# 验证契约

**日期**：2026-12-23。这是人审的那一页；通过后进入 apply。

## 目标

让 `main` 上写的四道门禁与壳层门禁在新克隆 + Python 3.13 的环境里真能跑，并让 seatbelt 判据
在非 macOS 平台上不再确定性红。

## 可观察行为

1. `tests/test_write_deny.py` 在 Linux 上全绿（14 passed / 3 skipped），其中 profile 判据不再
   依赖本机装没装 `sandbox-exec`（seam ②/③）。
2. `scripts/bootstrap.sh`、`scripts/pre-commit.sh` 退出 0，不再因 `uv` 重新解析依赖半途退出
   （门禁入口）。
3. `scripts/gates.sh` 在 `.tmp/` 不存在时也能起 pytest，不再出现全量 ERROR（门禁入口）。
4. `scripts/shell-gates.sh` 单独打印 kernel-diff 判据结果，并说明判的是什么（壳门禁）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ②/③：`pytest -q tests/test_write_deny.py` 退出 0；profile 文本含三个可写根、含 `(deny file-write*)`、不含 `OUTSIDE_BASE`；`argv[:2]` 为 `["/usr/bin/sandbox-exec", "-p"]` |
| 2 | 两个脚本退出码 0，输出 `bootstrap 完成`；脚本内 `grep -c 'UV_FROZEN=1 uv run --frozen'` 等于命令条数 |
| 3 | 同一 `--basetemp=.tmp/<new>` 下 pytest 退出码 0（无 ERROR） |
| 4 | `shell-gates.sh` 输出含 `shell-gates: kernel-diff` 行且该步骤退出 0；`npx vitest run tests/core/kernel-diff.test.ts` 退出 0 |

## 坏法清单（变异种子）

1. profile 只列工作区与系统临时目录，漏 `/tmp` 的真实路径。
2. `shutil.which` 返回 None 时仍组装 argv（不 fail closed）。
3. profile 漏 `(deny file-write*)`（只 allow 不 deny，等于没限制）。
4. 只改 `bootstrap.sh` 漏 `pre-commit.sh`；或把 `--frozen` 写成 `--no-sync`。
5. `mkdir -p` 写成 `mkdir`（父目录已存在时反而失败）；或只建 `.tmp` 不建 basetemp。
6. kernel-diff 只在汇总 vitest 里跑，门禁日志没有独立行。

## 不验什么

- 不验 macOS 上 `sandbox-exec` 的真实写拒绝（保持 `skipif(not MACOS)`，由 macOS 端/真机覆盖）。
- 不验 Linux 上 bwrap 的真实写拒绝（本机无 `bwrap`，保持 `skipif`）。
- 不验 CI workflow 与 Playwright `webServer` 的 `uv run`（A-03/A-04，另立）。

## 待裁决

- 无。第 2 项把 `gates.sh` / `coverage-report.sh` 一并改 frozen 属同根因延伸，理由写在 proposal；
  如人裁要求严格只改两个脚本，回退这两个文件的改动即可。
