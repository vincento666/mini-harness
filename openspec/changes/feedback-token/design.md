# feedback-token：design

## 形状

### HTTP

```
GET /api/feedback/config
200 {"configured": bool}

POST /api/feedback
body {"title"?: string, "body": string, "token"?: string, "remember"?: bool}
201 {"issue_url": string, "issue_number": int, "recorded": true}
4xx/5xx 宿主错误信封 {"error": {"code": ..., "detail": ...}}

code:
  INVALID_ARGUMENT      400  请求体不是对象 / 字段类型不对 / body 空或超 8000 字 / title 超 120 字
  FEEDBACK_TOKEN_REQUIRED 400  本机没有已存 token 且请求体没带
  FEEDBACK_TOKEN_INVALID  422  GitHub 回 401/403
  FEEDBACK_REJECTED       502  GitHub 回 422（detail 带 GitHub message）
  FEEDBACK_UNREACHABLE    502  连接失败 / 超时（10s）
  FEEDBACK_FAILED         502  其它非 2xx
```

`detail` 只由固定中文文案与 GitHub 的 `message` 拼成；MUST NOT 含 token、MUST NOT 含请求体全文。

### 模块

`src/mini_harness/cli/feedback.py`

- `home_dir(environ) -> Path`：`MINIHNS_HOME` 或 `~/.mini-harness`。
- `token_path(home) -> Path`、`ledger_path(home) -> Path`。
- `read_token(home) -> str`：文件不存在/读不出 → `""`；`strip()` 后返回。
- `write_token(home, token) -> None`：目录 0700；临时文件写后 chmod 0600 再 `os.replace`。
- `parse_request(body) -> FeedbackRequest | Failure`：字段白名单 + 长度夹取。
- `append_ledger(home, record) -> None`：追加一行 JSON（`ts` ISO、`status`、`code`、`digest`、`title`、`issue_url`、`issue_number`）。
- `submit(req, token, *, api_base, home) -> FeedbackResult`：先 `pending` 台账，再调 GitHub，再终结台账。

GitHub 调用：`httpx.AsyncClient(trust_env=False, timeout=10.0)`，`POST {api_base}/repos/vincento666/mini-harness/issues`，头 `Authorization: Bearer <token>`、`Accept: application/vnd.github+json`、`X-GitHub-Api-Version: 2022-11-28`，体 `{"title", "body"}`。`api_base` 缺省 `https://api.github.com`，可用 `MINIHNS_FEEDBACK_API` 覆盖（测试桩与企业版端点；不写进任何响应）。

### 壳

- `runtime/controller.ts`：`getFeedbackConfig()`、`sendFeedback(body)`。
- `runtime/types.ts`：`FeedbackConfig {configured: boolean}`、`FeedbackRequest`、`FeedbackCreated {issue_url, issue_number, recorded}`。
- `components/FeedbackDialog.tsx`：受控表单，状态机 `form → sending → created | failed`。
- `SessionSidebar.tsx`：`feedbackOpen` state；`openFeedback()` 改为打开 `Dialog`，不再 `window.open`。

## 机制（谁在何时做什么）

1. 用户点头像菜单「意见反馈」→ 壳打开 `FeedbackDialog`，并发起 `GET /api/feedback/config`。
2. 宿主读 `$MINIHNS_HOME/feedback-token`，只回布尔。
3. 用户填正文（必填）；未配置时 token 必填，已配置时占位「已配置，可替换（留空沿用）」。
4. 提交 → 壳把 `{title, body, token?, remember}` POST 给宿主；**立即清空 token state**（无论成败）。
5. 宿主：`parse_request` → 取 `token`（请求体优先，否则读文件）→ 空则 400 并记 `failed` 台账 → 否则台账 `pending` → 调 GitHub → 成功台账 `created` 并回 201；失败台账 `failed` 并回对应 code。
6. 若 `remember == true` 且请求体带了 token：**在调用 GitHub 之前**写 0600 文件（用户勾了「记住」，不该因为 GitHub 拒绝就把凭据丢掉）。
7. 壳按 201 显示 issue 链接（`target="_blank"`、`rel="noopener noreferrer"`）；按错误信封显示 `detail`，表单内容保留（token 已清空），可改后重试。

## 语义与边界

- `remember` 缺省 `false`；非布尔 → 400。`token` 缺省 `""` 等义于未提供。
- `title` 缺省（`""` 或省略）→ `[UI] mini-harness 反馈`；`body` 仅空白 → 400。
- 已存 token 只在「请求体没带 token」时使用；请求体带了就用新的（「可替换」），`remember=false` 时不改文件。
- 并发：同一进程内不排队、不合并；两次提交就是两次建单（GitHub 侧各自成 issue）。
- 限流：复用宿主既有 `MUTATING_RATE_LIMIT`（120/min）；不新增桶。
- 响应里没有 `configured` 之外的凭据事实；`has_token` 这类字段也不加。
- 台账写入失败不阻断建单（照常调 GitHub，只丢可观测的一半）；但 token 文件写失败 → 500 `FEEDBACK_TOKEN_WRITE_FAILED`，不继续建单（用户以为记住了、实际没记住比失败更糟）。
- 日志：不调用任何 logger 打印请求体；异常只转成 code + detail。

## 测试切面

- seam ⑤/⑥：`tests/test_cli_host_feedback.py` 起真实 host 子进程 + 本地 GitHub 桩（`ThreadingHTTPServer`），钉四条门禁里的 1、3、4 与路径权限、`remember` 语义、错误码分类。
- 壳单测：`shell/tests/components/FeedbackDialog.test.tsx` 钉 password、未配置必填、清空、失败文案、已配置占位。
- E2E：`shell/e2e/feedback.spec.ts` 走真实宿主 + `e2e/stub-github.mjs`，钉对话框行为与 `localStorage` 不含 token；截图 1440/720 由 `e2e/feedback-visual.spec.ts`（不进主套件）产出。
