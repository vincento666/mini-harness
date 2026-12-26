# main-gate-fix：验证记录

**日期**：2026-12-23　**分支**：`change/main-gate-fix`（基线 `main@dd45448`）
**环境**：Linux x86_64，Python 3.13.5，uv 0.12.5，Node 22.23.4，npm 10.9.9。

> 本文是实现者的自测记录（measured），不等于 UAT 判决；UAT 由独立代理在
> `docs/verification/main-gate-fix-uat.md` 上独立跑、独立判。

## 1. seatbelt 判据跨平台

### 红（修复前，`main@dd45448`）

```
$ UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py -p no:cacheprovider
..
FAILED tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots
  - mini_harness.tools.command_runner.SandboxUnavailable: 找不到 sandbox-exec：OS 写拒绝不可用
1 failed, 13 passed, 3 skipped in 1.04s
```

根因：该用例直接调 `MacSeatbeltWriteDeny().confine()`，而 `confine` 先 `shutil.which`，
非 macOS 上必抛。它没有 `skipif`，所以是确定性红，不是平台跳过。

### 绿（修复后）

```
$ UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py -p no:cacheprovider
..............sss.                                                       [100%]
15 passed, 3 skipped in 0.47s
```

实现 = `write_deny.py` 把 `_macos_profile(roots)` 抽成 `macos_seatbelt_profile(workspace)`
（纯文本派生，不查 `which`）；测试断言三段：

1. profile 文本含三个可写根（工作区 / 系统临时目录 / `/tmp` 的 realpath，按独立重算的顺序去重），
   且含 `(deny file-write*)`、`(literal "/dev/null")`；
2. `monkeypatch` 把 `shutil.which` 钉成 `/usr/bin/sandbox-exec` 后，argv 前两项与第三项（profile）
   一致，末尾是 `/bin/sh -c true`；
3. 反向边界：`OUTSIDE_BASE`（Linux `/var/tmp`）不得出现在可写根与 profile 里。

### 与 exp 分支的差异

取自 `origin/exp/agent-team-0.1.5`（该分支上没有名为 `exp` 的开关，重写就在这条分支的历史里）：

- 相同：生产侧抽纯函数、测试改为断言文本 + 钉 `which`、真跑用例改用
  `default_command_runner` 与本解释器（`sys.executable -c "print('hi')"`）避免 Windows 无
  `/bin/sh`、`PosixCommandRunner` 走 `os.killpg` 的两处平台假设。
- 不同（本分支多一条）：新增 `test_seatbelt_confine_fails_closed_without_sandbox_exec`——
  exp 版没有覆盖「`which` 返回 None 时 `confine` 必须 fail closed」，这正是原红用例意外覆盖、
  重写后会丢掉的判据（变异 M2 验证了这条的必要性）。
- 不带入 exp 的其它改动（agent-team / 壳 / 工作流），本 change 只取这一处重写。

## 2. 脚本统一 frozen

### 红

```
$ ./scripts/bootstrap.sh
... Because aiohttp>=4.0.0a0 was yanked ... we can conclude that aiohttp>=3.14.5 cannot be used.
exit=1
```

`bootstrap.sh` 在 `set -e` 下于 `uv run` 处退出；`pre-commit.sh` 同样三行裸 `uv run`，
装好的 hook 会把任何提交挡下。

### 绿

```
$ ./scripts/bootstrap.sh
163 files already formatted
bootstrap 完成：pre-commit 已启用，格式基线 OK
exit=0

$ ./scripts/pre-commit.sh
163 files already formatted
All checks passed!
Success: no issues found in 60 source files
exit=0
```

改动：`bootstrap.sh`、`pre-commit.sh`、`gates.sh`、`coverage-report.sh` 的每条 `uv run` 前加
`UV_FROZEN=1` 与 `--frozen`，并在文件内留一行原因注释。`gates.sh` / `coverage-report.sh` 属
同根因延伸（不改则第 3 项修完，门禁仍在第一条命令失败），理由与回退方式见 proposal 与
verification-contract「待裁决」。

## 3. gates.sh 的 basetemp 父目录

### 红（`.tmp/` 不存在）

```
$ UV_FROZEN=1 uv run --frozen coverage run -m pytest -q \
    --basetemp=".tmp/gates-red" -p no:cacheprovider tests/test_write_deny.py
ERROR tests/test_write_deny.py::... - FileNotFoundError: [Errno 2] No such file or directory:
  '/workspace/mini-harness-gs9uqk6s/.tmp/gates-red'
4 passed, 3 skipped, 10 errors in 0.70s
```

单文件 10 errors；全量用例同因，数量随用例数放大（交接记录的全量实测为 1313 errors）。

### 绿

```
$ basetemp=".tmp/gates-green"; mkdir -p "$(dirname "$basetemp")"
$ UV_FROZEN=1 uv run --frozen coverage run -m pytest -q --basetemp="$basetemp" ...
14 passed, 3 skipped in 0.60s
```

（此绿证跑在新增 fail-closed 用例之前，故为 14 条；当前文件为 15 条。）

## 4. 壳层 kernel-diff 输出

### 红

```
$ cd shell && npx vitest run tests/core/kernel-diff.test.ts --reporter=basic
× 内核 fold ↔ 壳 reducer 差分 > 同一段捕获帧的消息序列逐条相等
  execFileSync 失败（uv 重新解析依赖，aiohttp>=3.14.5 无解）
 Test Files  1 failed (1)
      Tests  1 failed (1)
```

### 绿

```
$ cd shell && npx vitest run tests/core/kernel-diff.test.ts --reporter=basic
 ✓ tests/core/kernel-diff.test.ts (1 test) 267ms
 Test Files  1 passed (1)
      Tests  1 passed (1)
```

改动：用例的 `execFileSync` 参数加 `--frozen`；`shell-gates.sh` 在 typecheck 之后新增独立步骤

```
echo "shell-gates: kernel-diff（内核 fold ↔ 壳 reducer 消息序列逐条相等）"
npx vitest run tests/core/kernel-diff.test.ts --reporter=basic || exit 1
```

判据：`shell/tests/fixtures/mock-turn.jsonl` 经内核 `fold` 与壳 `reduce` 得到的 user/assistant
文本序列逐条相等，且条数 > 1。独立一步的价值是失败时可归因到「投影一致性」而不是 vitest 总数。

## 门禁与规格

四道门禁（`./scripts/gates.sh` 在 `.tmp/` 事先删除的情况下实跑，日志末行）：

```
163 files already formatted
All checks passed!
Success: no issues found in 60 source files
1516 passed, 29 skipped
gates exit=0
```

覆盖率（`./scripts/coverage-report.sh`，同一份 `.coverage`）：

```
TOTAL                                            8240    466  94.32%
exit=0
```

- `TOTAL 94.32% ≥ 94`，地板通过；`write_deny.py` 84.00%（未覆盖 77-88 探针、133-140 bwrap
  实跑分支、168，本机无 `bwrap` / 非 macOS）。
- 覆盖率随 `.coverage.*` partial 累积有浮动（实现轮 94.34%、复验 94.32%），末两位以复验实测
  为准，判据只看是否 ≥ 94。
- 壳：`npm run typecheck` 退出 0；`UV_FROZEN=1 npx vitest run` **536 passed**（含 kernel-diff）。
- `openspec validate main-gate-fix --strict`：`Change 'main-gate-fix' is valid`
  （`skip_specs: true`，纯工具改动，无运行时行为变更）。
- `openspec validate --all --strict`：`8 passed, 27 failed (35 items)`。与本分支基线
  `7 passed, 27 failed (34 items)` 相比，**只多一条绿（本 change），失败集合不变**。
  交接记录写的「21 绿 / 30 红（51 items）」在本沙箱不成立：本机 `openspec` 2.4.1 的计数是
  34 个主规格 + 1 个 change，已按仓库实况报告偏差。

## 未验 / 不适用

- macOS 上 `sandbox-exec` 的真实写拒绝与 Linux 上 bwrap 的实跑：本机平台/缺 bwrap，保持 skip。
- Playwright E2E 的 `webServer` 仍用裸 `uv run`（审查项 A-03），本 change 不碰；壳门禁的完整
  末段（Playwright）不在本 change 的判据内。
- 真实端点：本 change 不改 provider / 回合 / 工具执行路径，无可打判据，替代证据是上表退出码。
