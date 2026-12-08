# host-artifact-read：设计

## 1. 形状（D1）

- 路由：`GET|HEAD /sessions/{session_id}/artifacts/{path:.+}`（`allow_head` 默认开）。
- 鉴权：必须 Bearer；不加入静态资源的豁免。session id 的 32 位小写十六进制校验沿用中间件
  现有规则（`..` 之类先得 400）。
- 会话工作区：
  - 活会话：`HostSession.settings.workspace`；
  - 已结束 / 子会话：`HostState.index[session_id]["workspace"]` 字符串；
  - 未登记或 workspace 为空：404 `SESSION_NOT_FOUND`；
  - **请求内先 `resolve()` 工作区根**再参与比较（活会话存的是 `abspath`，索引存的是 resolve
    结果；`/tmp`、`/var` 上的符号链接根不 resolve 会误判越界）。
- 会话日志目录：`HostState.defaults.session_dir`（缺省 `cwd/sessions`）在服务启动时
  `resolve()` 一次；目标文件 `resolve()` 后落在该目录内 → 403 `FORBIDDEN`，即使它在工作区内。
- 成功响应：`FileResponse`，显式头 `Content-Type`、`X-Content-Type-Options: nosniff`、
  `Content-Security-Policy: sandbox`、`Cache-Control: no-store`。
- 空路径形状：`/sessions/{id}/artifacts` 与 `/sessions/{id}/artifacts/` 各注册一条 GET/HEAD，
  带 token 时返回 JSON 404 `ARTIFACT_NOT_FOUND`（不落到 aiohttp 默认 text/plain 404）。

## 2. 机制（D2）

- handler 从 `match_info["path"]` 取相对路径（aiohttp 已解码 `%2e` / `%2f`）。
- 拼接前拒绝：空串、前导 `/`、任一段为空（`a//b`、`a/`）、含 `\x00`；命中即 400。
- `root = workspace.resolve()`；`(root / rel).resolve()` 后要求 `is_relative_to(root)`，失败 →
  400 `INVALID_ARGUMENT`（PRD UAT：工作区外路径 400）；`is_file()` 失败 → 404
  `ARTIFACT_NOT_FOUND`；随后若落在 session-dir 内 → 403 `FORBIDDEN`。
- MIME 由扩展名决定，不猜内容：
  - 图片：`png` / `jpg` / `jpeg` / `webp` / `gif` → `image/*`；
  - 无扩展名或点开头（`.env`、`.gitignore`、`Makefile`）→ `text/plain; charset=utf-8`；
  - 文本与代码：`md` / `markdown` / `txt` / `log` / `json` / `yaml` / `yml` / `toml` / `csv` /
    `tsv` / `py` / `js` / `mjs` / `ts` / `tsx` / `jsx` / `css` / `scss` / `html` / `htm` /
    `svg` / `xml` / `sh` / `bash` / `zsh` / `sql` / `rs` / `go` / `java` / `c` / `h` /
    `cpp` / `hpp` / `rb` / `php` / `ini` / `cfg` / `conf` / `env` / `diff` / `patch`
    → `text/plain; charset=utf-8`；
  - 其它 → 415 `UNSUPPORTED_MEDIA_TYPE`。
- 工件路径的非 GET/HEAD 方法（`OPTIONS` 除外，它仍走现有 204 分支，不论是否 CORS 预检）：
  中间件捕获 `HTTPMethodNotAllowed`，返回 405、空正文、`Allow: GET, HEAD`；未鉴权仍是 401。
  判定用 `^/sessions/[^/]+/artifacts(?:/.*)?$`，不按宽泛 `/sessions/` 前缀，避免误改其它子路径。
- 不写日志、不改 `seq`、不订阅事件、不进变更类限流。

## 3. 语义（D3）

- 读不存在的会话 → 404 `SESSION_NOT_FOUND`；会话存在但文件缺失 / 是目录 → 404
  `ARTIFACT_NOT_FOUND`。
- 越界、符号链接逃逸、空段、前导斜杠、NUL → 400 `INVALID_ARGUMENT`，detail 不回显
  完整工作区绝对路径（只说「路径不在会话工作区内」）。
- 目标落在 session-dir 内 → 403 `FORBIDDEN`，detail 只说「会话日志不可读取」。
- 415 的 detail 带扩展名，不带文件内容。
- 无目录列表；`/artifacts` 与 `/artifacts/` 带 token 是 JSON 404 `ARTIFACT_NOT_FOUND`
  （未鉴权仍 401）。
- 读到的内容随文件变化，不缓存（`no-store`）。

## 4. 面（D4）

- 宿主：协议新增一条只读端点；`/health` 不新增字段。
- 日志：零写入；`GET /sessions` 的 `last_seq`、`turns` 不变。
- 模型：无关；不经过 provider。
- 人：壳右栏可打开工作区文件；主动内容不作为网页执行。

## 5. 资源与约束（D5）

- 不设单文件大小上限；`FileResponse` 流式发送，支持 HEAD；Range / 304 允许存在但不写判据。
- GET/HEAD 不计入变更类限流；鉴权失败照常计入。
- 路径判定每请求执行，不缓存；工作区根在请求时从会话取，避免会话切换后读错目录。

## 6. Seam 与测试策略（D6）

只写 seam ⑥（真子进程 + 真 HTTP / 裸 socket）：

1. 无 token：`GET /sessions/<id>/artifacts/a.md` 是 401。
2. 活会话：`POST /sessions`（host 用 mock provider）→ 在工作区写 `docs/a.md`、`img/x.png`、
   `page.html`、`pic.svg`、`raw.bin`，带 token 请求；Markdown / HTML / SVG 都是
   `text/plain; charset=utf-8`，PNG 是 `image/png`，都带 `nosniff` / `sandbox` / `no-store`。
3. 已结束会话：先用 `run --provider mock` 在同一 `--session-dir` 造一条有 `session/end`
   的日志，再启动 host；`GET /sessions` 能列出它，工件可读（验证索引分支）。
4. 越界：`..%2f..%2fsecret.txt`、根内指向根外的符号链接、`/artifacts//x`、`/artifacts/a.md/`
   → 400，响应不含 `TOPSECRET`。
5. 缺失：`a-missing.md` → 404 `ARTIFACT_NOT_FOUND`；目录 `docs` → 404。
6. 类型：`raw.bin` → 415 `UNSUPPORTED_MEDIA_TYPE`。
7. 方法：带 token 的 `POST .../artifacts/a.md` → 405、空正文、`Allow: GET, HEAD`；
   无 token 同一请求 → 401。
8. 会话：未知 32 位 id → 404；`..` 作 id → 400。
9. 裸 socket `HEAD`：200、`Content-Length` 与文件长度一致、wire 上无 body。
10. 读工件后会话日志文件数不变；`GET /sessions` 的 `last_seq` 不变。
11. 回归：静态资源路由与 `GET /sessions` 行为不变。
12. 会话日志目录：把 `--session-dir` 指到工作区内的子目录，创建一条会话后请求它的
    `<session_id>.jsonl` → 403 `FORBIDDEN`，正文不含日志内容。
13. 工作区根本身是符号链接：`--workspace` 给链接路径，文件在真实目录里，请求仍 200
    （证明请求内 resolve 了根）。
14. 无扩展名 / 点开头：`.env` 与 `Makefile` 都是 200 `text/plain`。
15. NUL：裸 socket 请求 `/artifacts/a%00b.md` → 400，不是 500。
16. 空 workspace 的索引条目（日志缺 `session/start.workspace`）→ 404 `SESSION_NOT_FOUND`。
17. `/artifacts` 与 `/artifacts/` 带 token → JSON 404 `ARTIFACT_NOT_FOUND`，不是 text/plain。

## 7. 坏法清单（变异种子）

1. 拼路径不做 `is_relative_to` → 可读工作区外文件。
2. 越界返回 404（与 PRD 的 400 判据不符）→ 判据变红。
3. 先 `is_file()` 再围栏，符号链接逃逸被当普通文件。
4. `html` / `svg` 用真实类型返回 → 主动内容内联风险，判据变红。
5. 未知扩展名给 `application/octet-stream` → 415 判据变红。
6. 405 改成 401 或 200 → 方法判据变红。
7. 只认活会话、不回退磁盘索引 → 已结束会话用例变红。
8. 路径按 host cwd 而不是会话 workspace 解析 → 活会话用例读不到文件。

## 8. 已知会变红的断言

- 现有 host 用例里没有 `/artifacts` 路径；新增路由不影响它们的 404/401。
- 错误信封表新增两个 code，但只新增，不改既有映射。
- 静态资源 405 分支改为「静态或工件路径共用」，静态用例断言不变。

## 9. 人裁与取舍记录（2026-12-08）

1. 主动内容降级为 `text/plain`（人裁保留项：若需内联渲染另立 change 与隔离域）。
2. 任意工作区文件可读，不只 `present` 过的工件（单用户 token 下接受）。
3. 越界 400 / 缺失 404 / 类型 415（对齐 PRD UAT 的「工作区外路径 400」）。

## 10. DSH 对照（十项，全部 deferred）

**证据等级**：只有 `docs/dsh-reference` 的二手服务名（`workspaceFiles` /
`workspaceController`），没有一手请求形状、MIME 策略或越界语义。全部 `deferred`。

- 形状：DSH 有 workspace files 服务；mini 是 HTTP 只读端点 → **deferred**（触发：拿到上游
  `workspaceFiles` 的请求 / 返回形状）。
- 机制：DSH 走桌面 IPC 服务；mini 走 aiohttp 路由 + FileResponse → **deferred**（触发：拿到
  上游 handler 或 `re/verified` 的赋值点）。
- 语义：越界 400 / 缺失 404 / 类型 415 是 mini 自定；DSH 无一手证据 → **deferred**（触发：
  查到上游对越界 / 缺失 / 类型的错误码）。
- 不变量：读不写日志，符合 A；DSH 是否记录读取无一手证据 → **deferred**（触发：上游日志
  事件表里出现读文件事件）。
- 面：mini 的路径 `/sessions/{id}/artifacts/{path}` 是 PRD OQ4 自定 → **deferred**（触发：
  上游暴露同等端点或协议文档）。
- 失败：404/415/400 的边界为 mini 自定 → **deferred**（触发：上游错误映射可核验）。
- 组合：与会话工作区绑定；DSH 的 workspace 绑定无一手证据 → **deferred**（触发：上游
  `workspaceFiles` 的根来源可核验）。
- 资源：无大小上限、流式发送；DSH 无对照 → **deferred**（触发：上游记录文件大小上限）。
- 信任：Bearer + 会话工作区围栏；DSH 桌面信任域不同 → **deferred**（触发：上游的授权模型
  可核验）。
- 回放：与日志无关；DSH 无一手证据 → **deferred**（触发：上游事件流里出现读文件记录）。

## 11. 不验什么

- 壳的 Markdown 渲染、右栏交互、内联 SVG / HTML 的替代方案；未知类型在壳里的「终端打开」
  指引由壳实现，本 change 只保证 415。
- Range / 304 / 预压缩 / 缓存策略；`FileResponse` 在权限不足或符号链接环时的错误形状不在
  本 change 定义、也不写判据。
- 文件上传 / 写入 / 删除、目录列表、压缩包、PDF / Office。
- 多用户权限、按会话的读权限细分、CORS 变更。
- 静态资源、A③ 会话标题、P2 统一流。
