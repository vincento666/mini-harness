# Tasks

> 一个切片一个红→绿提交，提交信息带 task 编号。脚本类判据的「红」是修复前实测输出（见
> `docs/verification/main-gate-fix-report.md`），「绿」是修复后退出码 0 与输出原文。

## 1. seatbelt 判据跨平台（seam ②/③：工具能力契约）

- [x] 1.1 红：`UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py` 复现
      `test_seatbelt_profile_lists_exactly_the_writable_roots` 在 Linux 上因 `sandbox-exec`
      不存在而 `SandboxUnavailable`
- [x] 1.2 绿：抽 `macos_seatbelt_profile(workspace)` 纯函数；测试改为断言 profile 文本 +
      `monkeypatch` 钉 `which` 后断言 argv；`tests/test_write_deny.py` 在本平台 14 passed / 3 skipped

## 2. 脚本 uv frozen（门禁入口，无 seam）

- [x] 2.1 红：`./scripts/bootstrap.sh` 退出 1，原文 `aiohttp>=3.14.5 cannot be used`
- [x] 2.2 绿：`bootstrap.sh` / `pre-commit.sh` / `gates.sh` / `coverage-report.sh` 统一
      `UV_FROZEN=1 uv run --frozen` + 一行原因注释；`./scripts/bootstrap.sh` 退出 0

## 3. gates.sh basetemp 父目录（门禁入口，无 seam）

- [x] 3.1 红：`--basetemp=.tmp/gates-red` 且 `.tmp/` 不存在时 pytest 每条用例
      `FileNotFoundError`（单文件 10 errors）
- [x] 3.2 绿：`mkdir -p "$(dirname "$basetemp")"` 后同一命令 14 passed / 3 skipped

## 4. 壳层 kernel-diff 输出（壳门禁，无新 seam）

- [x] 4.1 红：`npx vitest run tests/core/kernel-diff.test.ts` 因裸 `uv run --project ..`
      重新解析依赖而 1 failed
- [x] 4.2 绿：`kernel-diff.test.ts` 的 `execFileSync` 加 `--frozen`；
      `shell-gates.sh` 增加独立 kernel-diff 步骤（判据：捕获帧在两侧的消息序列逐条相等）

## 5. 收尾

- [x] 5.1 真实端点验收：**不适用**——本 change 不改 provider / 回合 / 工具执行路径，没有可打的
      真实端点判据；替代证据是四道门禁的实跑输出与脚本退出码（见 report）
- [x] 5.2 UAT 验收（独立代理跑与判决；场次手册 `docs/verification/main-gate-fix-uat.md`）：
      U1–U4 全 PASS；表由验收结论重建（原文件工作区不可达），见文件内来源说明
- [x] 5.3 变异测试一轮（记录 `docs/verification/main-gate-fix-mutation.md`）：3 个变异全杀；
      M1 原先在默认 `TMPDIR=/tmp` 下是 dud，验收后判据内钉 `TMPDIR`，默认环境也能杀
- [x] 5.4 Learning Gate：**NO-PROMOTION**——本轮是构建卫生，没有新的可执行/判断类教训；
      唯一候选（跨平台差异会让变异变 dud）已在 mutation 文档里按证据记录，收件箱已满 15 条不新增
- [x] 5.5 `openspec validate main-gate-fix --strict` 通过；`--all --strict` 不新增红
