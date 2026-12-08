# Spec Delta

## MODIFIED Requirements

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`SESSION_BUSY` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 超限体量是 413

- **WHEN** 请求体超过上限
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`，不解析请求体、不写会话记录

#### Scenario: 静态资源缺失是空正文 404

- **WHEN** 启用静态资源后请求 `GET /assets/nope.js`
- **THEN** 返回 404，正文为空，不回退 `index.html`

#### Scenario: 工件缺失是 JSON 404

- **WHEN** 请求会话工作区内不存在的 `GET /sessions/{id}/artifacts/nope.md`
- **THEN** 返回 404 与 `ARTIFACT_NOT_FOUND`

#### Scenario: 工件类型不支持是 415

- **WHEN** 请求扩展名不在白名单的 `GET /sessions/{id}/artifacts/raw.bin`
- **THEN** 返回 415 与 `UNSUPPORTED_MEDIA_TYPE`

## ADDED Requirements

### Requirement: 会话工作区工件只读端点

`minihns host --http` SHALL 提供 `GET|HEAD /sessions/{session_id}/artifacts/{path:.+}`，且 MUST 要求 Bearer token；它 MUST NOT 加入静态资源的鉴权豁免。`session_id` SHALL 沿用 32 位小写十六进制校验，不合法是 400 `INVALID_ARGUMENT`。

路径 SHALL 相对**该会话的工作区**解析：活会话取 `HostSession.settings.workspace`，已结束会话或子会话取磁盘索引里的 `workspace`。工作区根 SHALL 在请求内先 `resolve()` 再参与比较。未知会话或空工作区 SHALL 返回 404 `SESSION_NOT_FOUND`。

相对路径 MUST 非空、不以 `/` 开头、没有空段、不含 NUL；拼接后 SHALL `resolve()` 并要求落在 resolve 后的工作区内（符号链接逃逸同判）。越界或形状不合法 SHALL 返回 400 `INVALID_ARGUMENT`，detail MUST NOT 回显工作区绝对路径。工作区内不存在或不是普通文件 SHALL 返回 404 `ARTIFACT_NOT_FOUND`。目标 resolve 后落在 `--session-dir` 内 SHALL 返回 403 `FORBIDDEN`（即使它在工作区内），既有「不提供原始日志下载」MUST NOT 被放宽。MUST NOT 有目录列表；`/sessions/{id}/artifacts` 与 `/sessions/{id}/artifacts/` 带 token 时 SHALL 返回 404 `ARTIFACT_NOT_FOUND`。

`Content-Type` SHALL 由扩展名白名单显式决定：`png` / `jpg` / `jpeg` / `webp` / `gif` 为对应 `image/*`；无扩展名或点开头文件、Markdown、纯文本、代码、配置、`html` / `svg` 等文本类为 `text/plain; charset=utf-8`（MUST NOT 以可执行的 `text/html` 或 `image/svg+xml` 内联返回）；其余扩展名 SHALL 返回 415 `UNSUPPORTED_MEDIA_TYPE`。所有成功响应 SHALL 带 `X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox` 与 `Cache-Control: no-store`。

工件路径上的非 GET/HEAD 方法（`OPTIONS` 除外，它仍走现有 204 分支，不论是否 CORS 预检），在通过来源栅栏与鉴权后 SHALL 返回 405、空正文与 `Allow: GET, HEAD`；未鉴权的同一请求 SHALL 仍是 401。读工件 MUST NOT 写日志、改 `seq`、订阅事件或进入变更类限流。

#### Scenario: 活会话读工作区文件

- **WHEN** 创建一个会话，在工作区写入 `docs/a.md`，带 token 请求 `GET /sessions/{id}/artifacts/docs/a.md`
- **THEN** 返回 200，`Content-Type` 为 `text/plain; charset=utf-8`，正文等于文件内容，带 `nosniff` / `sandbox` / `no-store`

#### Scenario: 已结束或子会话也可读

- **WHEN** 会话已写 `session/end`（或子会话只登记在索引里），host 重启后从磁盘索引列出它，
  带 token 请求其工作区内的文件
- **THEN** 返回 200 与文件内容

#### Scenario: 主动内容降级为纯文本

- **WHEN** 请求 `page.html` 与 `pic.svg`
- **THEN** 两者都是 200 且 `Content-Type` 为 `text/plain; charset=utf-8`，不是 `text/html` / `image/svg+xml`

#### Scenario: 图片按扩展名返回

- **WHEN** 请求 `img/x.png`
- **THEN** 返回 200 与 `image/png`

#### Scenario: 越界、NUL 与坏形状是 400

- **WHEN** 带 token 请求 `..%2f..%2fsecret.txt`、工作区内指向区外的符号链接、`/artifacts//x`、`/artifacts/a.md/` 或 `/artifacts/a%00b.md`
- **THEN** 都返回 400 `INVALID_ARGUMENT`，且响应里不出现工作区外文件内容

#### Scenario: 缺失与目录是 404

- **WHEN** 带 token 请求不存在的 `a-missing.md`、目录 `docs`、`/artifacts` 或 `/artifacts/`
- **THEN** 都返回 404 `ARTIFACT_NOT_FOUND`（后者是 JSON 信封，不是 text/plain）

#### Scenario: 类型不支持是 415

- **WHEN** 带 token 请求 `raw.bin`
- **THEN** 返回 415 `UNSUPPORTED_MEDIA_TYPE`

#### Scenario: 无扩展名与点开头文件是纯文本

- **WHEN** 带 token 请求 `.env` 与 `Makefile`
- **THEN** 都返回 200 且 `Content-Type` 为 `text/plain; charset=utf-8`

#### Scenario: 会话日志不可下载

- **WHEN** `--session-dir` 位于工作区内，带 token 请求该目录下的 `<session_id>.jsonl`
- **THEN** 返回 403 `FORBIDDEN`，正文不含日志内容

#### Scenario: 工作区根本身是符号链接

- **WHEN** `--workspace` 指向一个符号链接，文件在真实目录里，带 token 请求该文件
- **THEN** 返回 200 与文件内容（工作区根在请求内被 resolve）

#### Scenario: 空 workspace 的索引条目

- **WHEN** 磁盘索引里的会话没有 `session/start.workspace`，带 token 请求其工件路径
- **THEN** 返回 404 `SESSION_NOT_FOUND`

#### Scenario: 方法与鉴权边界

- **WHEN** 不带 token 或带 token 对 `/sessions/{id}/artifacts/a.md` 发 `POST`
- **THEN** 前者 401；后者 405、空正文、`Allow: GET, HEAD`

#### Scenario: 未知会话与坏 id

- **WHEN** 带 token 请求不存在的 32 位 id，或把 `..` 当 session id
- **THEN** 前者 404 `SESSION_NOT_FOUND`；后者 400 `INVALID_ARGUMENT`

#### Scenario: HEAD 在 wire 上不写正文

- **WHEN** 用裸 socket 对工件发 `HEAD`
- **THEN** 状态 200，`Content-Length` 与文件长度一致，响应头之后没有 body 字节

#### Scenario: 读工件不写状态

- **WHEN** 连续读取若干工件
- **THEN** 会话目录没有新日志，`GET /sessions` 的 `last_seq` 与 `turns` 不变
