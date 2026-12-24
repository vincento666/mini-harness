# main-gate-fix：design

## 边界

本 change 只碰三类文件：

- `tests/test_write_deny.py` 与 `src/mini_harness/tools/write_deny.py` 的 profile 派生点
  （seam ②/③：工具能力契约的 OS 写拒绝 provider）；
- `scripts/bootstrap.sh`、`scripts/pre-commit.sh`、`scripts/gates.sh`、
  `scripts/coverage-report.sh`、`scripts/shell-gates.sh`（构建/门禁入口）；
- `shell/tests/core/kernel-diff.test.ts`（子进程的依赖解析策略）。

不新增 seam：脚本类判据用「实跑退出码 + 输出原文」当证据，不写成 pytest；唯一新增/改写的
单元判据仍落在既有 `tests/test_write_deny.py`。

## 第 1 项：profile 文本与 argv 组装分离

`macos_seatbelt_profile(workspace: Path) -> str` 只做字符串派生：

- 输入：工作区路径；
- 内部：`writable_roots(workspace)`（工作区 realpath、`tempfile.gettempdir()` realpath、
  `/tmp` realpath，去重保序）；
- 输出：SBPL 文本，含 `(deny file-write*)`、逐个 `(subpath "...")`、`(literal "/dev/null")`。

`MacSeatbeltWriteDeny.confine()` 仍先 `shutil.which`（不可用即 `SandboxUnavailable`，fail
closed 语义不变），再调用纯函数组装 argv。测试策略：

- 跨平台判据：直接断言纯函数文本；argv 面用 `monkeypatch.setattr(shutil, "which", ...)`
  钉死可执行文件路径后断言 `argv[:2]` 与 `argv[2] == profile`。
- 期望根清单在测试里独立重算（`realpath` + 保序去重），不直接抄 `writable_roots` 的返回值，
  否则「漏掉 `/tmp`」这类改法仍然绿。
- 反向边界：`OUTSIDE_BASE`（macOS 为 `/private/var/tmp`）不得出现在可写根与 profile 里。
- 真跑用例保持 `skipif(not MACOS)`，Linux 的 bwrap 用例保持 `skipif(not (LINUX and BWRAP))`。

## 第 2 项：frozen 策略

`UV_FROZEN=1` 与 `--frozen` 同时写（前者覆盖脚本内部再拉起的 `uv` 子进程，后者是本次调用的
显式开关）。注释只写一句「为什么」：无上界的 `aiohttp>=3.14.5` 在新解析里不可用，
`set -e` 会把半途退出当门禁失败。`coverage-report.sh` 与 `gates.sh` 同根因，一并改。

## 第 3 项：basetemp

`basetemp` 先落变量，`mkdir -p "$(dirname "$basetemp")"` 再起 pytest。不删任何目录，保持
`gates.sh` 顶部「脚本内不做删除」的既有约束。

## 第 4 项：kernel-diff

`kernel-diff.test.ts` 的 `execFileSync` 参数加 `--frozen`（与第 2 项同一理由），保证用例在
干净环境可跑。`shell-gates.sh` 在 typecheck 之后、汇总 vitest 之前加一条独立步骤：

```
echo "shell-gates: kernel-diff（内核 fold ↔ 壳 reducer 消息序列逐条相等）"
npx vitest run tests/core/kernel-diff.test.ts --reporter=basic || exit 1
```

判据就是该用例本身：`shell/tests/fixtures/mock-turn.jsonl` 经内核 `fold` 与壳 `reduce`
投影出的 user/assistant 文本序列逐条相等，且条数 > 1。独立步骤让失败在门禁日志里可归因。

## 测试策略与坏法清单

| 修复 | 判据 | 做完但不对的样子 |
|---|---|---|
| 1 | `tests/test_write_deny.py` 在 Linux 上 14 passed / 3 skipped | profile 少 `/tmp`；`which` 缺失时仍组装 argv；把 `OUTSIDE_BASE` 加进可写根 |
| 2 | `scripts/bootstrap.sh`、`scripts/pre-commit.sh` 退出 0 | 只改 `bootstrap` 漏 `pre-commit`；用 `--no-sync` 冒充 frozen |
| 3 | 同一 `--basetemp` 全量 pytest 不再 ERROR | `mkdir -p` 写成 `mkdir`（父目录已存在时反而失败）；只建 `.tmp` 不建 basetemp |
| 4 | `shell-gates.sh` 打印 kernel-diff 单独结果且通过 | 只在汇总里跑过；用例仍裸 `uv run`（本机必红） |
