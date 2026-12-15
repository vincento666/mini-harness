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

- [ ] 4.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 4.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing` 全绿（若命中既有嵌套 `sandbox-exec` 环境受限 PWF，按前案记录并保持 `src/` 零改动）
- [ ] 4.3 `cd shell && npm run test && npm run typecheck` 全绿
- [ ] 4.4 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿
- [ ] 4.5 `uv run openspec validate shell-resume-on-open --strict` 全绿；真实 host `GET /api/health` 的 `protocol` 仍为 `1`；`git diff --name-only main...HEAD -- src/` 输出为空

## 5. 收尾（change 末尾固定）

- [ ] 5.1 契约与对齐复核（§0.4 第一道）：`docs/verification/shell-resume-on-open-dsh-review.md`
- [ ] 5.2 真实端点验收：真实模型端点 + 真实 host/web 复验自动恢复 / 失败重试 / 子会话只读；记 `docs/verification/shell-resume-on-open-real-endpoint.md`
- [ ] 5.3 UAT 验收：独立代理跑并独立判决（`docs/verification/shell-resume-on-open-uat.md`）
- [ ] 5.4 变异一轮：改坏自动恢复分流 / 失败回退 / 竞态守卫 / 重试守卫，逐条确认被测试杀死；记 `docs/verification/shell-resume-on-open-mutation.md`
- [ ] 5.5 Learning Gate：教训写进 `docs/lessons.md` 收件箱（可执行 / 判断 / 一次性），无可晋升写 `NO-PROMOTION`；同步 `docs/prd-web-shell.md` F2/F13 与 `docs/CURRENT.md`
- [ ] 5.6 两轴 code-review（子代理）与交付前证据审计；`scripts/check-change.sh shell-resume-on-open`；归档 delta 进主规格并合入 `main`
