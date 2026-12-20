# 门户 → 会话：首条消息与模型标题

- 分支：`change/shell-ui-polish-2`（沿用；不再新开 change）
- 范围：宿主 `session/host.py` + `cli/host.py` 新增按需标题端点；壳侧 store/Composer/App 接线；测试与证据
- 不改 `A–F` 不变量；标题请求**不落日志**，会话里不出现这次请求的轮次

## 形状

| 面 | 形状 |
|---|---|
| 宿主路由 | `POST /sessions/{session_id}/title` → `{"title": string, "generated": bool}`；句柄不存在 404 `SESSION_NOT_FOUND` |
| 标题 provider | `create_session` 里用同一 `SessionSettings` + 请求 environ 另建一个实例（mock 的 fixture 计数独立），只根会话（`depth == 0`） |
| 生成请求 | system：`用不超过 20 个字概括用户要解决的问题，只输出标题本身…`；user：日志里首条人类消息（技能命令回取 `command/run.raw_input`） |
| 超时 | `TITLE_TIMEOUT_SECONDS = 5.0`；路由最多等 `TITLE_WAIT_SECONDS = 6.0`，超时不取消任务 |
| 持久化 | sidecar `<日志>.jsonl.title`（纯文本）；启动扫描 / 重新装配优先读它，再回落 `_title_from_records` |
| 壳 | `sendMessage` 成功后，若会话是本页新建且 `turns == 0`，`void generateSessionTitle(id)`；成功即改 `sessions` 条目并刷新列表，失败静默保留派生标题 |
| 门户错误 | 新建失败在门户主区渲染 `data-testid="portal-error"`；首条消息失败在输入卡 `composer-error`，输入内容回填成新会话草稿 |

## 机制

1. 门户回车 → `createSessionInWorkspace(null, text)` 走既有新建链路；草稿先挂到新会话，再切布局，最后 `sendMessage`。
2. 首条消息被接受后，壳调 `/title`；宿主从日志取首条人类消息，用独立 provider 发一次总结请求（5s 上限）。
3. 成功：写 `handle.title` 与 sidecar，返回 `generated: true`；壳把侧栏条目换掉。
4. 失败/超时/空文本/适配器异常：返回 `generated: false`，保持派生标题（首条消息折叠空白 + 80 码点截断）。
5. 只尝试一次（`title_attempted`）；后续消息不再请求标题。

## 验证（实测原文）

```text
$ UV_FROZEN=1 uv run pytest -q tests/test_cli_host_title.py
14 passed in 18.98s

$ UV_FROZEN=1 uv run coverage run -m pytest -q && coverage combine && coverage report --fail-under=94
1532 passed, 29 skipped in 800.73s (0:13:20)
TOTAL   8609   511   94.06%

$ UV_FROZEN=1 uv run mypy --strict src
Success: no issues found in 61 source files
$ UV_FROZEN=1 uv run ruff format --diff src tests && ruff check src tests
All checks passed

$ cd shell && UV_FROZEN=1 npx tsc --noEmit        # 退出码 0
$ UV_FROZEN=1 npx vitest run
Test Files 77 passed (77) / Tests 569 passed (569)

$ UV_FROZEN=1 npx playwright test -c playwright.config.ts
50 passed (1.3m)
$ UV_FROZEN=1 npx playwright test -c playwright.start.config.ts
14 passed (27.7s)
```

新增判据：

- `tests/test_cli_host_title.py`：模型标题落 sidecar 并跨重启保留；`/title` 前后日志逐行一致（无新 turn/user 消息/标题字段）；空回复回落派生标题；无消息时不请求；5s 超时回落（`TITLE_TIMEOUT_SECONDS` 调小 + 慢 provider）；provider 抛 `ValueError` 回落（异常族里不显眼的成员）。
- `shell/tests/stores/app.test.ts`：生成成功改侧栏条目；失败静默保留派生标题；非本页新建的会话不请求标题。
- `shell/e2e/portal-session.spec.ts`：门户回车 → 会话条目出现、首条消息上屏、标题变模型总结；历史日志只有 1 个 `turn/start` / 1 条 `user/message` / 1 次 `model/request`；第二条消息不再请求标题；新建失败与首条发送失败的可见错误。

## 边界与需人裁决

1. **新增协议面**：`POST /sessions/{id}/title` 会触发一次付费模型调用（每会话至多一次）。当前由壳在首条消息后主动调用。
2. **标题只替「本页新建的会话」请求**：壳用模块内集合记录自己创建的会话；外部（API/其它客户端）建的会话发首条消息不会由本壳补标题。实测原因：主 E2E 共用一台宿主，壳替每个首条消息都发 `/title` 会把「变更类请求 120 次/分钟」的限流打满（v2-groups 第 5 例收到 `429 RATE_LIMITED`）。如要覆盖外部会话，需要另定触发面（宿主自动起任务或协议加字段）。
3. **sidecar 文件**：`<session>.jsonl.title` 与日志同目录；日志仍是事件唯一真源，sidecar 只承载这一条派生结果。是否接受「日志目录多一种文件」需人确认。
4. **`title` 不进日志**：沿用 A③ 的既有口径（既有测试 `test_the_first_message_becomes_the_title` 已断言日志无 `title` 字段）。
