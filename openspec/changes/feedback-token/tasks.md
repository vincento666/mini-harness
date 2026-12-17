# Tasks

## C1 宿主端点（seam ⑥）

- [x] 1.1 `cli/feedback.py`：`home_dir` / `read_token` / `write_token`（0700 + 0600 + 原子替换）/ `append_ledger`，先红（模块不存在）→ 转绿；单测钉权限与「不记住不改文件」
- [x] 1.2 `parse_request`：字段白名单、`body` 1..8000、`title` ≤120 或缺省默认、`remember` 必须布尔，单测钉四类 400
- [x] 1.3 `submit`：台账先 `pending` 后终结；GitHub 401/403→422、422→502 `FEEDBACK_REJECTED`、超时→502 `FEEDBACK_UNREACHABLE`、其它→502；`detail` 不含 token
- [x] 1.4 `HostServer` 路由：`GET /api/feedback/config`、`POST /api/feedback`；`MINIHNS_FEEDBACK_API` 覆盖端点（缺省 `https://api.github.com`）
- [x] 1.5 `tests/test_cli_host_feedback.py`：真实 host 子进程 + 本地 GitHub 桩，钉四条门禁里的「token 不出现在日志/响应」「未配置不能提交」「失败提示」，以及 0600、`remember` 语义、台账 `pending → created/failed`

## C2 壳弹窗（seam ⑥ 的壳侧）

- [x] 2.1 `runtime/types.ts` + `runtime/controller.ts`：`getFeedbackConfig` / `sendFeedback`
- [x] 2.2 `components/FeedbackDialog.tsx`：正文必填、token `type=password`、未配置必填（按钮 disabled）、已配置「已配置，可替换」、记住勾选、帮助文案、提交后清空、成功回链接、失败显示 detail
- [x] 2.3 `SessionSidebar.tsx`：`openFeedback` 改为打开弹窗，删掉 `window.open(FEEDBACK_URL)`
- [x] 2.4 `shell/tests/components/FeedbackDialog.test.tsx`：password、未配置禁用、清空、失败文案、已配置占位

## C3 端到端与截图

- [x] 3.1 `shell/e2e/stub-github.mjs` + `playwright.config.ts` 第三个 webServer（19441），宿主带 `MINIHNS_FEEDBACK_API` 指过去
- [x] 3.2 `shell/e2e/feedback.spec.ts`：未配置必填、成功回链接、失败给原因、提交后清空、`localStorage` 不含 token
- [x] 3.3 `shell/e2e/feedback-visual.spec.ts`（不进主套件）：1440 / 720 的未配置、已配置、失败三态截图 → `docs/verification/feedback-token/`

## 收尾四项

- [ ] 4.1 真实端点：用真实 fine-grained PAT（仅 `issues: write`）建一张真 issue，记录 issue 链接与响应体不含 token
- [ ] 4.2 UAT：独立代理按 `docs/verification/feedback-token-uat.md` 跑并判决
- [ ] 4.3 变异一轮：改坏 token 文件权限 / 去掉 400 分支 / 让 401 直通，各跑全量，记录到 `docs/verification/feedback-token-mutation.md`
- [ ] 4.4 Learning Gate：可复用教训进 `docs/lessons.md` 收件箱，没有写 `NO-PROMOTION`
