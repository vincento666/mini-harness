# shell-resume-on-open：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. store：打开已结束会话的状态分流（seam：stores）

- [x] 1.1 `startStream` 对 `status === "ended"` 按 `depth` 分流：`depth === 0` 自动调用 `resumeSession`（先红：现在只会调 `replayHistory`）；`depth > 0` 保持只走 `replayHistory`、不发 `resume`；先红 → 转绿
- [x] 1.2 `resumeSession` 按会话去重与守卫：同一 `sessionId` 在途时重入（含切走再切回）不发第二个 `POST`、返回同一结果；成功/失败都按「当前会话是否仍是它」落 `resuming` / `resumeError`；等待期间切走时仍替换列表条目但不接流、不污染新会话状态；先红 → 转绿
- [x] 1.3 自动恢复失败回退：写分类 `resumeError` 后用同一 controller 调 `replayHistory` 加载历史，`onConnection` 不置 `history_complete` 终态，回退请求失败被吞（如 `SESSION_NOT_FOUND` 时画布为空不崩）；成功后不调用 `replayHistory`；重试中保留 `resumeError` 可见、成功清空；先红 → 转绿

判据：`shell/tests/stores/resume.test.ts` 断言 `requestResume` / `replayHistory` 调用次数、条目状态、`resumeError` 精确文案、`connection.status` 不为 `ended`、切走场景新会话状态不被污染。

## 2. 组件：移除只读态 UI 与错误重试（seam：components）

- [x] 2.1 `SessionHeader` 删除 `readonly-badge`「只读回放」；ended 时状态徽标仍为「已结束」；先红 → 转绿
- [x] 2.2 `Composer` 删除 `composer-ended` 只读条与 `composer-resume` 按钮；placeholder 按状态：`ended` 子会话（`depth > 0`）「子代理会话（只读查看）」/ 恢复中「正在恢复会话…」/ 否则「会话已结束」；`ended` 的权限 / 模型 chip `title` 改「会话已结束：无法切换权限/模型（…）」且不含「恢复后才能切换」；先红 → 转绿
- [x] 2.3 `resume-error` 行加 `resume-retry`（「重试」，`resuming` 时 disabled 且重试中错误行仍可见），点击调 `resumeSession(currentSessionId)` 且不新增并发请求；同步更新既有 `SessionHeader` / `Composer` / `resume` 单测中旧只读锚点断言；先红 → 转绿

## 3. E2E（真实 host + `minihns web`，seam：黑盒）

> 自动恢复用例放独立配置 `playwright.resume.config.ts`（独立端口与 `.e2e-resume/`）：主套件共享 host 的变更限流（120 次/60s）与会话上限（4）都已被挤满，新增建会话/恢复用例应进独立配置（见 `docs/lessons.md`）。

- [x] 3.1 `resume-on-open.spec.ts`（独立 `playwright.resume.config.ts` + 独立 host/web，避免共享限流与 MAX_SESSIONS 额度）：打开已结束顶层会话自动恢复（恰一次 `POST /resume`、无徽标 / 只读条 / 继续按钮、输入可用、发消息可达、成功路径无 `/history/events`）；恢复失败显示按 code 分类的 `resume-error`、画布仍有历史、无 `history_complete` 终态、`resume-retry` 重试成功后可输入
- [x] 3.2 子会话只读查看 E2E（`resume-on-open.spec.ts`）：静态子会话夹具（`parent_session_id` + `depth: 1`）+ 父会话目录点击 → 只走 `/history/events?from=0`、无 `/resume`、无徽标 / 只读条 / 继续按钮、输入禁用且占位「子代理会话（只读查看）」、历史可见
- [x] 3.3 回归受影响 E2E：`composer.spec.ts` / `session-stream.spec.ts` / `s2-workbench.spec.ts` / `s6-session.spec.ts` / `s3-view.spec.ts` / `s5-accounting.spec.ts` / `v2-groups.spec.ts` 中已结束会话断言与请求白名单按新语义更新（静态夹具用例固定自动恢复失败回退历史；`scripts/shell-gates.sh` 串行跑第三套 `playwright.resume.config.ts`）

## 4. 门禁

- [x] 4.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0（2026-12-15 全绿；`src/` 零改动）
- [x] 4.2 pytest + 覆盖率（PWF）：1530 passed / 7 failed / 7 skipped，失败均为既有嵌套 `sandbox-exec` 环境受限项（`test_write_deny` 等，同 v6 前案）；覆盖率 94.69% ≥ 94；`src/` 零改动（`git diff main...HEAD -- src/` 为空）。注：本机 `pytest-of-unknown` basetemp 与 WorkBuddy 沙箱 shim 冲突需 `--basetemp` 重跑
- [x] 4.3 `cd shell && npm run test && npm run typecheck` 全绿（536 vitest；`tsc --noEmit` 0 错）
- [x] 4.4 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿（边界扫描 + vitest 536 + 主套件 48 + p15 套件 8 + resume 独立套件 4；末轮含 GAPS 修复后复跑见 code-review 证据）
- [x] 4.5 `openspec validate shell-resume-on-open --strict` 通过；真实 host `/health` `protocol: 1`；`git diff --name-only main...HEAD -- src/` 为空

## 5. 收尾（change 末尾固定）

- [x] 5.1 契约与对齐复核（§0.4 第一道）：`docs/verification/shell-resume-on-open-dsh-review.md`（第一轮 G1–G5 全闭合；第二轮独立确认因平台 429 PWF）
- [x] 5.2 真实端点验收（`docs/verification/shell-resume-on-open-real-endpoint.md`）：U1 自动恢复+真实模型续聊、U3 真实 `WORKSPACE_MISSING`+重试、U5 真实子代理子会话只读，均 PASS
- [x] 5.3 UAT 验收：独立代理跑并独立判决（`docs/verification/shell-resume-on-open-uat.md`），U1–U6 全 PASS
- [x] 5.4 变异一轮 8/8 全杀（`docs/verification/shell-resume-on-open-mutation.md`）：分流/跳过恢复/去重/切走守卫/BUSY 文案/chip title/placeholder/重试禁用
- [x] 5.5 Learning Gate：`docs/lessons.md` L-196 复现并更新（MAX_SESSIONS 预算 + 自动恢复活句柄泄漏）；**NO-PROMOTION**（未达晋升阈值）；`docs/prd-web-shell.md` S4/F2/F6/F13/附录已同步；`docs/CURRENT.md` 已加归档条目
- [x] 5.6 两轴 code-review 与交付前证据审计：`docs/verification/shell-resume-on-open-code-review.md`（子代理因平台 429 PWF，退回明确标注「未隔离」的自审；Standards 0 findings，Spec 2 findings 已修复）；`scripts/check-change.sh shell-resume-on-open` 通过；delta 已归档并合入 `main`
