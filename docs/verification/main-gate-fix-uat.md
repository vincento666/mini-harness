# main-gate-fix：UAT 观察表

执行者与判决者都不得是实现者。本 change 没有界面与观感，四个场次都是「跑脚本看退出码与输出」，
不需要人眼，由独立代理代跑；代理无法复现环境（缺 uv / node）时升级问人。

- 执行与判决：独立代理（UAT），结论 **PASS**
- 环境：Python 3.13 + uv 0.12.5 + Node 22；仓库根 `change/main-gate-fix`；`.tmp/` 事先不存在
- 时间：2026-12-23
- 验收轮 = `14c99e2`，随 `d31c24b` 归档，U1 场景 delta 已由 `d31c24b` 复验独立覆盖。
- 判据：`PASS` / `FAIL` / `PWF`（平台或环境限制，需写证据）
- 文件来源说明：验收方工作区在本轮交接时不可达，未取回其原文件；本表按其回传的 **PASS** 结论
  与其实跑输出重建，证据列指向 `docs/verification/main-gate-fix-report.md` 的同一命令原文，
  未改动任何已有证据。若需验收方逐场原始日志，以该 report 与门禁日志为准。

| 场 | 操作 | 观察点 | 判决 | 原始证据 |
|---|---|---|---|---|
| U1 | `UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py` | 退出 0；无 `SandboxUnavailable`；3 条 skip / 2 类原因 | PASS | 15 passed / 3 skipped；见 report §1「绿」 |
| U2 | `./scripts/bootstrap.sh` 与 `./scripts/pre-commit.sh` | 两个都退出 0；bootstrap 打印完成行；不再出现 `aiohttp` 解析失败 | PASS | `bootstrap 完成：pre-commit 已启用，格式基线 OK`，两脚本 exit 0；见 report §2「绿」 |
| U3 | `rm -rf .tmp` 后跑 `scripts/gates.sh` | 不出现 `FileNotFoundError` 的 ERROR；basetemp 目录被创建 | PASS | 全量 `1516 passed, 29 skipped`、exit 0；见 report「门禁与规格」 |
| U4 | `cd shell && npx vitest run tests/core/kernel-diff.test.ts`；再确认 `shell-gates.sh` 有独立 kernel-diff 行 | 用例 1 passed；门禁日志有 `shell-gates: kernel-diff` 与判据说明 | PASS | `Test Files 1 passed`；壳全量 536 passed；见 report §4「绿」 |

判决汇总：U1–U4 全部 PASS，验收方结论 **PASS**。U3 的原始全量输出为验收轮实测（本表重建时
沿用该读数）；无 FAIL、无 PWF。
