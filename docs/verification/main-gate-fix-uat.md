# main-gate-fix：UAT 观察表

执行者与判决者都不得是实现者。本 change 没有界面与观感，四个场次都是「跑脚本看退出码与输出」，
不需要人眼，先由独立代理代跑；若代理无法复现环境（缺 uv / node），升级问人。

- 执行与判决：独立代理（UAT）
- 环境：Python 3.13 + uv 0.12.5 + Node 22；仓库根 `change/main-gate-fix`；`.tmp/` 事先不存在
- 时间：待填
- 判据：`PASS` / `FAIL` / `PWF`（平台或环境限制，需写证据）

| 场 | 操作 | 观察点 | 判决 | 原始证据 |
|---|---|---|---|---|
| U1 | `UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py` | 退出 0；无 `SandboxUnavailable`；skip 只有 macOS/bwrap 三类 | 待填 | 待填 |
| U2 | `./scripts/bootstrap.sh` 与 `./scripts/pre-commit.sh` | 两个都退出 0；bootstrap 打印完成行；不再出现 `aiohttp` 解析失败 | 待填 | 待填 |
| U3 | `rm -rf .tmp` 后跑 `scripts/gates.sh`（可只跑 pytest 段） | 不出现 `FileNotFoundError` 的 ERROR；basetemp 目录被创建 | 待填 | 待填 |
| U4 | `cd shell && UV_FROZEN=1 npx vitest run tests/core/kernel-diff.test.ts`；再确认 `shell-gates.sh` 有独立 kernel-diff 行 | 用例 1 passed；门禁日志有 `shell-gates: kernel-diff` 与判据说明 | 待填 | 待填 |

判决汇总：待填。
