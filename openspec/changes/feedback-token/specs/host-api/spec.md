## ADDED Requirements

### Requirement: 反馈建单端点

`minihns host --http` SHALL 提供 `GET /api/feedback/config` 与 `POST /api/feedback`。配置端点 MUST 只返回 `{"configured": bool}`，MUST NOT 回显 token、长度、前缀或任何派生值。建单端点 SHALL 接受 `{title?, body, token?, remember?}`，用细粒度 PAT 调 `POST https://api.github.com/repos/vincento666/mini-harness/issues`，成功 SHALL 返回 `201 {"issue_url", "issue_number", "recorded": true}`。`body` 仅空白或超过 8000 字、`title` 超过 120 字、字段类型不符或出现白名单外字段时 MUST 返回 400 `INVALID_ARGUMENT`。

MUST NOT 把 token 写进任何响应、任何日志（stdout/stderr/宿主日志）或任何 durable 事件；token 只作为本次 GitHub 请求的 `Authorization` 头。MUST NOT 用 401 表达「PAT 无效」（401 在壳侧表示宿主登录失效）：GitHub 401/403 SHALL 映射 422 `FEEDBACK_TOKEN_INVALID`，422 SHALL 映射 502 `FEEDBACK_REJECTED`，连接失败/超时（10s）SHALL 映射 502 `FEEDBACK_UNREACHABLE`，其它非 2xx SHALL 映射 502 `FEEDBACK_FAILED`。所有 `detail` MUST 只由固定文案与 GitHub 的 `message` 组成。

#### Scenario: 带 token 建单成功

- **WHEN** 桩 GitHub 收到带 `Bearer <token>` 的建单请求
- **THEN** 端点回 201，响应含 issue 链接与编号；响应体、宿主 stdout/stderr、台账文件都不含 token 原文

#### Scenario: 已配置时留空沿用

- **WHEN** `$MINIHNS_HOME/feedback-token` 存在且请求体不带 token
- **THEN** `GET /api/feedback/config` 回 `configured: true`，建单用文件里的 token，响应仍不含它

#### Scenario: 未配置且没带 token

- **WHEN** 本机没有 token 文件且请求体 `token` 缺省
- **THEN** 回 400 `FEEDBACK_TOKEN_REQUIRED`，不发起任何外网请求，台账留一行 `failed`

### Requirement: 反馈 token 与台账的落盘

勾选「记住到本机」时，宿主 SHALL 把 token 写到 `$MINIHNS_HOME/feedback-token`（`MINIHNS_HOME` 缺省 `~/.mini-harness`），目录 0700、文件 0600、临时文件 + `os.replace` 原子替换；未勾选时 MUST NOT 改动已存文件。写入失败 SHALL 返回 500 `FEEDBACK_TOKEN_WRITE_FAILED` 且不继续建单。

每次尝试 SHALL 向 `$MINIHNS_HOME/feedback-ledger.jsonl`（0600）追加记录：先 `pending`，调用返回后再追加 `created` 或 `failed`。记录 MUST NOT 含 token，MUST NOT 含正文全文（只记长度与 sha256 前 12 位）。台账写失败 MUST NOT 阻断建单。

#### Scenario: 记住则 0600 落盘并沿用

- **WHEN** 带新 token 且 `remember: true` 提交（GitHub 回 401）
- **THEN** token 文件存在且权限 0600、内容为新 token；下一次不带 token 提交仍会用这份新 token

#### Scenario: 不记住不改已存文件

- **WHEN** 已存 token A，带 token B 且 `remember: false` 提交
- **THEN** 文件仍是 A；建单请求用的是 B
