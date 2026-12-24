# main-gate-fix：proposal

> 基线：`main@dd45448`。现状证据：本机 Python 3.13.5、uv 0.12.5；`uv run` 重解析失败原文见
> `docs/verification/main-gate-fix-report.md`。范围只含构建/门禁脚本与一条测试，不改运行时代码路径。

## 为什么

`main` 上的四道门禁在本机不可执行，且其中一条单元判据确定性红。门禁红着，后续任何 change 的
「测试 / 覆盖率 / `mypy --strict` / ruff 全绿」都只是叙事，不是事实。这四处各自独立，但合起来
的效果是「新克隆的仓库跑不动 `AGENTS.md` 里写的命令」。

## 做什么

1. **`seatbelt` 判据跨平台**：`tests/test_write_deny.py` 里
   `test_seatbelt_profile_lists_exactly_the_writable_roots` 在非 macOS 上直接调
   `MacSeatbeltWriteDeny().confine()`，而 `confine` 先 `shutil.which("sandbox-exec")`，
   找不到就抛 `SandboxUnavailable`，于是 Linux/Windows 上确定性红。把 exp 分支
   （`exp/agent-team-0.1.5`）的版本落地：profile 文本抽成纯函数 `macos_seatbelt_profile(workspace)`
   （由 `writable_roots` 派生，不查 `which`、不起进程），判据直接断言这个文本；argv 组装面把
   `shutil.which` 用 `monkeypatch` 钉住后再断言。真跑 `sandbox-exec` 的两条 macOS 用例保持原样。
2. **`uv run` 统一 frozen**：`scripts/bootstrap.sh` 与 `scripts/pre-commit.sh` 的裸 `uv run`
   在 Python 3.13 上触发重新解析，`aiohttp>=3.14.5` 因新版被 yank 而无解，脚本在 `set -e` 下
   半途退出。统一改 `UV_FROZEN=1 uv run --frozen`，并在脚本内留一行注释说明原因。同一根因也
   命中 `scripts/gates.sh` 与 `scripts/coverage-report.sh`（两者同属门禁路径，不改则第 3 项修完
   仍在第一条命令必失败），一并改。
3. **`gates.sh` 的 basetemp 父目录**：`pytest --basetemp` 只 mkdir 最后一级，`.tmp/` 不存在时
   每条用例 `FileNotFoundError`（单文件实测 10 errors；全量约 1313 errors）。在起 pytest 前
   `mkdir -p "$(dirname "$basetemp")"`。
4. **壳层 gates 显式输出 kernel-diff**：`scripts/shell-gates.sh` 只在 `npm run test` 的汇总里
   带过「内核 fold ↔ 壳 reducer」差分，红时看不出是哪条判据失守；且该用例的子进程是裸
   `uv run --project ..`，本机必失败。用例改为 `--frozen`，门禁加一条独立步骤，打印判据原文
   （同一段捕获帧在两侧的消息序列逐条相等）。

## 不做什么

- 不改 `src/mini_harness` 的运行时代码路径：唯一的生产代码改动是把 `_macos_profile(roots)`
  抽成 `macos_seatbelt_profile(workspace)`，profile 文本逐字节不变（纯函数、无新分支）。
- 不改 `pyproject.toml` / `uv.lock` / `requires-python` 上界：改支持面属人裁，本 change 只让
  现有锁可执行。
- 不改 CI workflow、不补 macOS 端、不碰 Playwright 配置里的 `uv run`（审查项 A-03：`webServer`
  启动用裸 `uv run`，本 change 只修壳门禁里的 kernel-diff，另立）。
- 不改 `scripts/check-change.sh` 的三处裸 `uv run`（`:74` / `:77` / `:79`，归档检查路径；
  同根因但不在本 change 的四道门禁判据内，另立或下一 change 处理）。
- 不改 `docs/` 里的示例命令、不新增运行时依赖。

## DSH 对照

本 change 不新增运行时机制，无 DSH 对应物，也不声称对齐：四处都是 mini 自有的构建/门禁
卫生问题（`scripts/*` 与 `tests/test_write_deny.py`），DSH 没有同名脚本可对照。唯一与 DSH
语义相关的是第 1 项：Seatbelt profile 的内容仍由 `writable_roots`（工作区 + 系统临时目录 +
`/tmp` 真实路径）派生，抽函数只改「怎么取到这段文本」，不改「哪些根可写」。

## 风险与代价

- `--frozen` 把「锁文件过期」从自动修复变成显式失败：改依赖后必须手动 `uv lock` 并提交，
  否则脚本报错。这是刻意取舍（可复现 > 方便）。
- `macos_seatbelt_profile` 是新增的公开名字：旧私有名 `_macos_profile` 无外部引用，直接替换，
  不留兼容别名。
- 壳门禁多跑一次 kernel-diff（约 1 秒），换来红点时能直接定位到「投影一致性」判据。
- 变异面：第 1 项可用「删掉 `/tmp` 根」「`which` 返回 None 仍组装 argv」两类改法验证判据有效；
  第 2–4 项以退出码与实测输出为判据，不做变异。

## 验收

判据与实测输出记在 `docs/verification/main-gate-fix-report.md`；UAT 场次骨架见
`docs/verification/main-gate-fix-uat.md`。
