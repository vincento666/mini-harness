# release/0.2.0 暂停状态记录（2026-12-29）

## 决策

用户选 A：**先回填 credentials-provider、TTFT/TPOT 实现、失败子会话兜底登记，再发 0.2.0**。
`release/0.2.0` 保留但暂停推进：**不创建 PR、不合并、不打 tag、不 force push**；等回填合入 `exp/agent-team-0.1.5` 后，从新的 exp head 重切 `release/0.2.0`（不直接复用当前分支提交历史）。

## 分支与提交现状

- 基线：`exp/agent-team-0.1.5` = `1d6c1b81cd55b86cd46aa1e70aa18a3776ca0d7d`；`main` = `dd454487a615e50f0ba25d8f1e3e144fe832515b`；`main` 是 exp 祖先（fast-forward 可行）。
- 本地 `release/0.2.0`：`72999e0`（`release: 0.2.0 版本落点统一`，父提交 `1d6c1b81`），工作区干净。
- 远端 `origin/release/0.2.0`：`9d9af2f`（`feat: update workspace`，工作区自动快照提交）。它包含 `72999e0` 的版本改动、发布说明草稿 `docs/verification/release-0.2.0-notes.md`，以及 E2E 截图更新；**不是人工提交，未开 PR，未合并，未打 tag**。未做 force push 回退；重切时按新 exp head 处理。
- 已触发后取消：`gates.yml` workflow_dispatch run `52523256342`（取消时三端均 in_progress，无最终结论）。
- 未创建 PR：`gh pr list --head release/0.2.0` 无记录（也没有执行创建命令）。

## 已改的版本落点（提交 72999e0，共 7 文件 +9/-9）

由 `node scripts/version.mjs 0.2.0` 同步四处版本与两个 package-lock 根版本，并手改 `uv.lock` editable 包版本：

1. `pyproject.toml`：`version = "0.1.5"` → `"0.2.0"`
2. `src/mini_harness/__init__.py`：`__version__ = "0.1.5"` → `"0.2.0"`
3. `desktop/package.json`：`version = "0.1.1"` → `"0.2.0"`
4. `shell/package.json`：`version = "0.1.1"` → `"0.2.0"`
5. `desktop/package-lock.json`：根 `version` 与 `packages[""].version` → `"0.2.0"`
6. `shell/package-lock.json`：根 `version` 与 `packages[""].version` → `"0.2.0"`
7. `uv.lock`：`[[package]] name = "mini-harness"` 的 `version` → `"0.2.0"`

校验：`node scripts/version.mjs` 输出四个落点均为 `0.2.0`；`git show --stat 72999e0` 仅上述 7 个文件。

## 暂停前已完成的本地验证（基于 72999e0，measured）

- `uv run ruff format --diff src tests`：210 files already formatted（exit 0）
- `uv run ruff check src tests`：All checks passed!（exit 0）
- `uv run mypy --strict src`：Success: no issues found in 77 source files（exit 0）
- 壳：`cd shell && npm ci` → `npx tsc --noEmit`（exit 0）→ `UV_FROZEN=1 npx vitest run --reporter=basic`：**Test Files 87 passed (87) / Tests 709 passed (709)** → `npm run build`：✓ built in 1.98s（dist `index-BmaMTnj6.css` 81.43 kB、`index-N_5RXAb4.js` 428.80 kB）
- 桌面：`cd desktop && npm ci` → `node --test test/*.test.mjs`：**tests 49 / pass 48 / fail 0 / skipped 1**
- Python 构建：`uv build --no-sources` → `mini_harness-0.2.0-py3-none-any.whl`（337 KB）、`mini_harness-0.2.0.tar.gz`（29 MB）
- 本地 smoke（`minihns host` + `minihns web` 托管 shell dist）：`smoke: version=0.2.0`、`smoke: index=200`、`smoke: health=200`，`health_body` 报 `protocol: 1`、`features: ["delta","chunks"]`
- `openspec validate --all --strict`：**退出 1，25 passed / 30 failed（55 items）**；失败项均为既有 WARNING（Purpose 占位、Requirement >500 字符），无 ERROR。`main@dd45448` 基线为 7 passed / 27 failed（34 items）；本分支未改 openspec 文本。
- 未完成（暂停时中止）：
  - Python 全量 pytest + 覆盖率：停在约 27%（日志 `/tmp/pytest-0.2.0.log`，中途观察到 1 个 `F`，未到总结，未定位）。已 StopCommand 中止。
  - Shell 主 Playwright E2E：**66 passed / 3 failed / 2 skipped**；失败 3 条均与 `user/message` 事件计数有关：
    - `portal-session.spec.ts:36`（期望 1 条 `user/message`，实际 2 条）
    - `session-stream.spec.ts:99`、`session-stream.spec.ts:206`（同样多出 1 条）
    - 实证：失败会话日志中多出的是 `type=user/message`、`source=skill-catalog`、内容为 `.minihns/skills/harness-feedback` 注入的技能目录；两条 session-stream 失败单测重跑可复现。**属 exp 基线既有问题（harness-feedback 项目技能注入与旧 E2E 计数断言冲突），非版本提交引入**。
  - 壳其余 playwright 配置：`p15` 3 failed / 5 passed；`resume` 4 passed；`start` 1 failed / 8 passed / 5 did not run（均在暂停前并发运行，未逐条定位）。
  - 三端 gates 未拿到最终结论（run 已取消）。
  - 桌面 `desktop-package` 未触发（会创建 nightly tag/prerelease，违反「不打 tag」）。

## 未完成项 / 下一步

1. **等待回填合入 exp**：credentials-provider、TTFT/TPOT 实现、失败子会话兜底登记；合入 `exp/agent-team-0.1.5` 后，从新 head 重切 `release/0.2.0`。
2. 新分支重做版本落点统一（7 文件，目标版本仍 `0.2.0`；若 exp 期间版本有变再按新值）。
3. 重新跑：`openspec validate --all --strict`、Python 全量 pytest + 覆盖率、ruff/mypy、壳 tsc/vitest/build、桌面单测、三端 gates；需要决定 `openspec` 既存 30 项 warning 失败是否按人裁接受或先修（发布门禁要求全绿）。
4. 基线问题待处理/裁决：shell E2E 因 `.minihns/skills/harness-feedback` 注入多出 `user/message` 事件导致 3 条失败；Python 全量测试的 1 个 `F` 待完整跑出总结后定位；p15/start 失败待复核。
5. 重写发布说明七段（草稿在 `.tmp/release-0.2.0-notes-draft.md`，需按新 head 与新证据更新）。
6. 正式发布前仍需独立验收、UAT、真实端点、变异一轮、Learning Gate；**不自判 PASS**。
7. Known Issues 草案已包含：Win/mac 跨品牌迁移未测、真实 `latest` 通道未验证、userData 不迁移、v10.3 S1/S8a/S9a 未独立 UAT / S9b 未接后端 / S8a 占位入口、schedule-fusion E2E 依赖外部 schedule-workbench、三端 0.2.0 产物与 smoke 未跑、`openspec` 基线红、团队额度/预算/根收尾真实端点边界未覆盖。
