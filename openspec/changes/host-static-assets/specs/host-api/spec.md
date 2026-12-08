# Spec Delta

## MODIFIED Requirements

### Requirement: 鉴权是 Bearer token

除 `GET /health`、合法的 CORS 预检（`OPTIONS` 且带 `Access-Control-Request-Method`）以及启用静态资源时的静态 `GET|HEAD` 外，所有端点 SHALL 要求 `Authorization: Bearer <token>`；当前 token 从 `MINIHNS_HOST_TOKEN` 读，可选的前一 token 从 `MINIHNS_HOST_TOKEN_PREVIOUS` 读，两者都至少 32 字符；任一缺失长度要求或两者相等 SHALL 让启动以退出码 2 结束且不建日志。两个 token 在轮换窗口内都 SHALL 被接受，比较 MUST 使用常量时间。token MUST NOT 进日志、错误 detail、`session/start` 或 URL；缺 token 或 token 不符 SHALL 返回 `401` 且不写会话记录。静态 `GET|HEAD` 的豁免范围严格等于「静态资源只读路由」里列出的路径；MUST NOT 扩展到其它 GET 或任何变更方法。

#### Scenario: 无 token 被拒

- **WHEN** 不带 Authorization 请求 `GET /sessions`
- **THEN** 返回 401，`error.code` 为 `UNAUTHORIZED`，没有新日志

#### Scenario: health 免鉴权

- **WHEN** 不带 token 请求 `GET /health`
- **THEN** 返回 200 与 `{protocol: 1, sessions: <n>, features: ["delta"]}`，不因缺少 token 被拒

#### Scenario: 静态资源免 token，但 API 不免

- **WHEN** 启用 `--static-dir`，不带 token 请求 `GET /` 与 `GET /assets/app.js`
- **THEN** 两者返回 200；同一进程里不带 token 请求 `GET /sessions` 仍返回 401

#### Scenario: 未启用静态资源时行为不变

- **WHEN** 不给 `--static-dir`，不带 token 请求 `GET /`
- **THEN** 返回 401，与改动前一致

#### Scenario: 轮换窗口内旧 token 仍可用

- **WHEN** 启动时同时设置 current 与 previous，分别用两者请求 `GET /sessions`
- **THEN** 两次都返回 200

#### Scenario: 相同的双 token 是启动错误

- **WHEN** `MINIHNS_HOST_TOKEN` 与 `MINIHNS_HOST_TOKEN_PREVIOUS` 取相同值
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不建日志

### Requirement: 错误是 JSON 信封

除静态资源路由的 404 与 405（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`SESSION_BUSY` 409、`PAYLOAD_TOO_LARGE` 413、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 超限体量是 413

- **WHEN** 请求体超过上限
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`，不解析请求体、不写会话记录

#### Scenario: 静态资源缺失是空正文 404

- **WHEN** 启用静态资源后请求 `GET /assets/nope.js`
- **THEN** 返回 404，正文为空，不回退 `index.html`

## ADDED Requirements

### Requirement: 静态资源只读路由

`minihns host --http` SHALL 接受可选 `--static-dir PATH`。给出时 SHALL 在 bind 之前校验：路径存在、是目录、且含普通文件 `index.html`；`index.html` resolve 后 MUST 仍在 resolve 后的静态根内（符号链接逃逸算失败）。任一不满足 SHALL 以 stderr 的 `INVALID_ARGUMENT` 与退出码 2 结束，MUST NOT bind、MUST NOT 建日志。未给出时 MUST NOT 注册任何静态路由，所有路径行为与改动前逐点相同。

静态路由 SHALL 只有 `GET|HEAD /`、`/index.html`、`/assets/{path:.+}`（含嵌套目录）、`/favicon.svg`、`/manifest.webmanifest` 五条，分别映射到静态根下的同名路径；MUST NOT 有 catch-all 或目录列表。命中静态路由但文件缺失、路径越界、白名单外扩展名 SHALL 返回 404，且 MUST NOT 回退 `index.html`。不在静态路由里的路径（如 `/nope`、`/assets`、`/assets/`）MUST NOT 进入静态 handler，也不享受鉴权豁免。

路径 SHALL 先 resolve 再要求落在 resolve 后的静态根内；符号链接逃逸同样拒绝。`Content-Type` SHALL 显式设置并来自固定扩展名白名单（`html` / `js` / `mjs` / `css` / `json` / `map` / `svg` / `png` / `jpg` / `jpeg` / `gif` / `webp` / `ico` / `woff` / `woff2` / `ttf` / `txt` / `wasm` / `webmanifest`）；`html` 与文本类 SHALL 带 `charset=utf-8`，`webmanifest` SHALL 是 `application/manifest+json`；所有静态响应 SHALL 带 `X-Content-Type-Options: nosniff`，`index.html` SHALL 带 `Cache-Control: no-store`。静态路径上的非 GET/HEAD 方法，在通过来源栅栏与鉴权后 SHALL 返回 405、空正文与 `Allow: GET, HEAD`；未鉴权的同一请求 SHALL 仍是 401。

静态请求 SHALL 仍受 Host / Origin / `Sec-Fetch-Site` 来源栅栏约束，且 MUST NOT 写日志、写会话或改变任何宿主状态。静态资源 MUST NOT 进入变更类限流，也 MUST NOT 消耗鉴权失败配额。

#### Scenario: 合法目录提供首屏

- **WHEN** 用含 `index.html`、`assets/app.js`、`assets/langs/zh.js`、`favicon.svg`、`manifest.webmanifest` 的目录启动 host，不带 token 请求 `GET /`
- **THEN** 返回 200，`Content-Type` 为 `text/html; charset=utf-8`，带 `X-Content-Type-Options: nosniff` 与 `Cache-Control: no-store`

#### Scenario: 资源按白名单给类型

- **WHEN** 请求 `GET /assets/app.js`、`GET /assets/langs/zh.js`、`GET /assets/logo.png`、`GET /manifest.webmanifest`
- **THEN** 依次返回 200 与 `text/javascript`（含 charset）/ `text/javascript`（含 charset）/ `image/png` / `application/manifest+json`，都带 `nosniff`

#### Scenario: HEAD 在 wire 上不写正文

- **WHEN** 用裸 socket 发 `HEAD /`
- **THEN** 状态 200，`Content-Length` 与文件长度一致，响应头之后没有 body 字节

#### Scenario: 越界与缺失一律 404

- **WHEN** 请求根内指向根外的符号链接、`/assets/..%2f..%2fsecret.txt`、`/assets/x.bin`、`/assets/nope.js`
- **THEN** 全部返回 404，且响应里不出现根外文件内容，也不出现 `index.html` 内容

#### Scenario: 不在静态路由的路径不享受豁免

- **WHEN** 启用静态资源后，不带 token 请求 `GET /nope`、`GET /assets`、`GET /assets/`
- **THEN** 都返回 401

#### Scenario: 命中静态路由的异常形状不返回文件

- **WHEN** 不带 token 请求 `GET /assets//x` 与 `GET /assets/app.js/`
- **THEN** 两者与路由同源命中（因此免 Bearer），但都返回 404，不返回任何文件内容

#### Scenario: 来源栅栏仍生效

- **WHEN** 启用静态资源后，带 `Origin: https://evil.example`、`Origin: null` 或 `Sec-Fetch-Site: cross-site` 请求 `GET /`
- **THEN** 都返回 403，不返回文件内容

#### Scenario: 豁免不外溢

- **WHEN** 启用静态资源后，不带 token 请求 `GET /sessions`，或对 `/assets/app.js` 发 `POST`
- **THEN** 都返回 401；带 token 的同一 `POST` 返回 405、空正文与 `Allow: GET, HEAD`

#### Scenario: 坏目录启动失败且先于 bind

- **WHEN** `--static-dir` 指向不存在的路径、普通文件、缺 `index.html` 的目录，或 `index.html` 指向根外的符号链接
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，会话目录不存在或为空；用已被占用的端口重跑其中一个坏目录用例时，stderr 报静态目录错误而不是绑定失败

#### Scenario: 静态请求不写状态

- **WHEN** 连续请求若干静态资源
- **THEN** 会话目录没有新日志，`GET /sessions` 的列表与 `seq` 不变
