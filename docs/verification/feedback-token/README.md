# feedback-token 证据

分支 `change/feedback-token`，基线 `change/uat-fixes-0.1.5` @ `bb952d1`。本 change 改 `src/mini_harness/cli/`（两个端点 + 落盘）与 `shell/`（弹窗）；不动事件 schema、A–F 不变量与内核轮循环。

## 门禁实测

| 门禁 | 命令 | 结果 |
|---|---|---|
| 壳类型 | `cd shell && ./node_modules/.bin/tsc --noEmit` | 0 |
| 壳单测 | `cd shell && UV_FROZEN=1 ./node_modules/.bin/vitest run` | **83 文件 / 648 passed**（新增 `FeedbackDialog.test.tsx` 4 条） |
| 壳构建 | `cd shell && UV_FROZEN=1 npm run build` | 通过（`dist/` 372.13 kB js / 71.90 kB css） |
| 主 E2E | `cd shell && UV_FROZEN=1 ./node_modules/.bin/playwright test` | **60 passed / 1 failed**；失败的是 `v2-groups.spec.ts:335`「滚动时父行随内容移动」，**基线同套件同一条也失败**（stash 掉本 change 后跑：58 passed / 同一条 failed），单跑该条通过——与本次改动无关的既有顺序 flake，见「已知问题」 |
| 启动 E2E | `cd shell && UV_FROZEN=1 ./node_modules/.bin/playwright test -c playwright.start.config.ts` | **14 passed** |
| 桌面壳单测 | `cd desktop && npm test` | **48 passed / 1 skipped** |
| Python 全量 | `UV_FROZEN=1 uv run coverage run -m pytest -q` → `coverage combine` → `coverage report --fail-under=94` | **1541 passed / 29 skipped**，`TOTAL 94.02%` |
| Python 格式 / 风格 / 类型 | `ruff format --diff src tests` / `ruff check src tests` / `mypy --strict src` | `167 files already formatted` / `All checks passed!` / `Success: no issues found in 62 source files` |

## 四条新增门禁

| 判据 | 证据 |
|---|---|
| token 不出现在日志/响应 | `tests/test_cli_host_feedback.py::test_create_issue_keeps_token_out_of_everywhere`：201 响应体、`feedback-ledger.jsonl`、宿主子进程 stdout/stderr 都不含 `github_pat_feedback_secret_…`；`GET /api/feedback/config` 只回 `{"configured": true}`（`test_remember_writes_0600_and_reuses`） |
| password 输入 | `FeedbackDialog.test.tsx`「未配置时 token 必填且输入框是 password」断言 `type="password"`；`e2e/feedback.spec.ts` 同断言 |
| 未填 token 不能提交 | 同上单测：正文已填、token 空 → `feedback-submit` disabled；E2E 在真实宿主上同断言（点不动） |
| 失败提示 | `test_bad_pat_maps_to_422_not_401`（422 `FEEDBACK_TOKEN_INVALID`，不是会被壳当成登出态的 401）；E2E「PAT 无效时显示具体原因」断言弹窗出现「反馈 token 无效或缺少 issues: write 权限」、无成功链接、token 输入框已清空 |

## 截图（1440 / 720）

| 文件 | 状态 |
|---|---|
| `01-unconfigured-1440.png` / `01-unconfigured-720.png` | 未配置：token 标签「必填」、输入框 `type=password`、提交按钮禁用（文字仍可读） |
| `02-configured-1440.png` / `02-configured-720.png` | 已配置：「已配置，可替换」+ 占位「已配置，可替换（留空沿用）」 |
| `03-failed-1440.png` / `03-failed-720.png` | 失败：红字给具体原因、无成功态、token 输入框已清空 |

生成命令（独立 host/home，不进主套件）：

```bash
cd shell && UV_FROZEN=1 ./node_modules/.bin/playwright test --config playwright.feedback.config.ts
```

## 形状与语义（实测钉住的）

- 端点：`GET /api/feedback/config` → `{"configured": bool}`；`POST /api/feedback` → `201 {"issue_url", "issue_number", "recorded": true}`。
- 错误码：`INVALID_ARGUMENT`(400) / `FEEDBACK_TOKEN_REQUIRED`(400) / `FEEDBACK_TOKEN_INVALID`(422) / `FEEDBACK_REJECTED`(502) / `FEEDBACK_UNREACHABLE`(502) / `FEEDBACK_FAILED`(502) / `FEEDBACK_TOKEN_WRITE_FAILED`(500)。
- 落盘：`$MINIHNS_HOME/feedback-token`（目录 0700、文件 0600、原子替换）、`$MINIHNS_HOME/feedback-ledger.jsonl`（0600，先 `pending` 后 `created`/`failed`，只记正文长度与 sha256 前 12 位）。
- `remember=false` 时带新 token 只用于本次，不改已存文件（`test_remember_false_keeps_stored_token`）。
- 外部出口只有显式 `MINIHNS_FEEDBACK_API`（缺省 `https://api.github.com`），`httpx` 走 `trust_env=False`，环境变量代理对本链路无效。

## 已知问题

- `v2-groups.spec.ts:335`：全量顺序跑到它时 `canvas-scroll` 的 `scrollTop` 赋值没生效（断言 `scrolled > 32` 失败），单跑与单文件跑都通过；stash 本 change 后同样失败，判定为既有顺序 flake，不在本 change 修（不在白名单里）。
- 本 change 的收尾四项（真实端点建真 issue、UAT、变异一轮、Learning Gate）尚未执行：等本轮 head 稳定、人安排后再跑。
