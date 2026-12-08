# host-static-assets：设计

## 1. 形状（D1）

### 1.1 CLI

`minihns host --http [--static-dir PATH]`。

- 缺省 `None`：不注册任何静态路由，所有路径行为与现状逐点相同。
- 给了路径：启动期按下列顺序校验，任一失败都 `INVALID_ARGUMENT` + 退出码 2。校验与其它启动
  校验一起在 `host_main` 内、**bind 之前**完成（不占端口、不建日志）：
  1. 路径存在；
  2. 是目录；
  3. `index.html` 是普通文件，且 `resolve()` 后仍在 resolve 后的静态根内（符号链接逃逸算启动错误）。
- 校验通过后把 `Path.resolve()` 的结果作为静态根，后续所有请求都用这个根，不再读 cwd。

### 1.2 路由表（仅静态启用时）

| 方法与路径 | 目标 |
|---|---|
| `GET|HEAD /` | `<root>/index.html` |
| `GET|HEAD /index.html` | `<root>/index.html` |
| `GET|HEAD /assets/{path:.+}` | `<root>/assets/{path}`（含嵌套目录，如 `assets/langs/zh.js`） |
| `GET|HEAD /favicon.svg` | `<root>/favicon.svg` |
| `GET|HEAD /manifest.webmanifest` | `<root>/manifest.webmanifest` |

- 没有 catch-all。不在这张表里的路径不进入静态 handler，仍走既有 API 路由或默认 404。
- 文件不存在、路径越界、扩展名不在白名单：一律 404，**不回退 `index.html`**，正文为空。
- 只读：不实现 PUT/POST/DELETE；这些方法打到静态路径时仍走鉴权（未豁免），不会产生写副作用。
- `HEAD` 与 `GET` 同源同头，不读正文由 `FileResponse` 处理。

### 1.3 扩展名白名单 → `Content-Type`

`html`、`js`、`mjs`、`css`、`json`、`map`、`svg`、`png`、`jpg`/`jpeg`、`gif`、`webp`、`ico`、
`woff`、`woff2`、`ttf`、`txt`、`wasm`、`webmanifest`。不在表里的扩展名 404（fail closed）。
`Content-Type` SHALL 显式设置（不依赖 `FileResponse` 的推断；`html` 与 `js`/`css`/`txt` 带
`charset=utf-8`；`webmanifest` 是 `application/manifest+json`）。所有响应带
`X-Content-Type-Options: nosniff`；`index.html` 额外 `Cache-Control: no-store`，其余文件不设
缓存头。`FileResponse` 自带的 ETag / Last-Modified / 304 / 206 与同名预压缩兄弟文件属于
「允许但不验」，不写判据。

## 2. 机制（D2）

- `HostServer.__init__` 收一个 `static_root: Path | None`，只在非 `None` 时注册上表路由。
- 鉴权中间件在「`/health` 免鉴权」旁增加一个判定：静态启用、方法为 GET/HEAD、且路径被**同一个
  静态路径匹配器**命中 → 跳过 Bearer。匹配器与路由注册同源：`/assets` 与 `/assets/` 不命中，
  因此不豁免；`/assets//x`、`/assets/app.js/` 会命中（`{path:.+}` 的行为），因此免 token，
  但随后由围栏或 `is_file()` 返回 404，绝不返回文件内容。**豁免只在这一处**。
- 来源栅栏（Host / Origin / `Sec-Fetch-Site`）在鉴权之前执行，静态请求同样受约束；
  `Origin: null` 仍是 403，跨站仍是 403。GET/HEAD 不进入变更类限流，也不消耗鉴权失败配额。
- handler：把请求相对路径与静态根拼接后 `resolve()`，要求 `is_relative_to(root)` 且
  `is_file()`，再用白名单映射出的 `Content-Type` 构造响应。拼接与校验放在同一个纯函数里，
  URL 解码后的 `..`、`%2e%2e`、绝对路径、多余分隔符都由同一条判定覆盖。
- 不新增运行时依赖：优先用 `aiohttp.web.FileResponse`（负责 HEAD / Range / 条件请求）；
  若它无法覆盖 HEAD 或自定义头，改为打开文件流的最小实现。

## 3. 语义（D3）

- 被静态路由命中但文件缺失 / 越界 / 白名单外：404，正文为空，不是 JSON 信封；这是「错误是
  JSON 信封」的例外之一，规格 delta 明写。
- 通过来源栅栏与鉴权后的静态路径非 GET/HEAD 方法：405，正文为空，带 `Allow: GET, HEAD`；
  这是错误信封的第二个例外。未鉴权的同一请求仍是 401（鉴权先于方法判定）。
- 不在静态路由里的路径（如 `/nope`、`/assets`、`/assets/`）**不进入静态 handler、不享受豁免**：
  未鉴权仍是 401，带 token 仍是默认 404。
- 启动校验失败：stderr 一行 `INVALID_ARGUMENT: ...`，退出码 2，不 bind、不建日志。
- `--static-dir` 指到文件、空目录、无 `index.html` 的目录：都算启动错误，不静默降级；
  `index.html` 解析后逃出静态根（符号链接）也算启动错误。
- 不给 flag：路由不存在，`/` 仍按现状落到鉴权失败（无 token 401）。

## 4. 面（D4）

- 宿主：新路由只在显式启用时存在；`/health` 不新增字段（避免协议面扩张）。
- 日志：静态请求不写任何事件，不影响 `seq`、`replay`、会话列表。
- 模型：无关。
- 人：浏览器能看到 UI 首屏；API 仍要 token。

## 5. 资源与约束（D5）

- 单文件不设额外大小上限，交给 `FileResponse` 流式发送；不读入内存。
- 不新增并发上限；静态请求不占 SSE 配额，也不进入变更类限流。
- 目录穿越判定在每次请求执行，不缓存请求路径。

## 6. Seam 与测试策略（D6）

只写 seam ⑥（CLI 黑盒：真实子进程 + 真 HTTP）：

1. 不给 `--static-dir`：`GET /` 无 token 仍是 401；`GET /assets/x.js` 仍是 401；现有断言不变。
2. 给合法目录：`/`、`/index.html`、`/assets/app.js`、`/assets/langs/zh.js`（嵌套）、
   `/favicon.svg`、`/manifest.webmanifest` 无 token 返回 200，`Content-Type` 与白名单一致
   （html 带 `charset=utf-8`，manifest 是 `application/manifest+json`），
   `X-Content-Type-Options: nosniff` 存在。
3. `HEAD /` 用裸 socket 判：状态 200、`Content-Length` 与文件长度一致、wire 上没有 body 字节
   （HTTP 客户端会隐藏 body，测不出实现是否误写）。
4. 静态 miss：`/assets/nope.js` 无 token 是 404；`/nope`、`/assets`、`/assets/` 无 token 是 401
   （不享受豁免），带 token 的 `/nope` 是默认 404。
5. 越界：symbolic link 指向根外，以及真正到达 handler 的编码斜杠
   `GET /assets/..%2f..%2fsecret.txt`（`match_info` 是 `../../secret.txt`）都是 404，
   响应里不出现 `TOPSECRET`。`{path:.+}` 也会匹配 `/assets/../secret.txt`：它进入 handler、
   resolve 后是静态根内的 `secret.txt`，所以只证明路径归一；**根外围栏只由 `..%2f..%2f` 与
   符号链接证伪**，变异测试也只认这两条。
6. 鉴权边界：`GET /sessions` 无 token 仍 401；`POST /assets/app.js` 无 token 仍 401；
   带 token 的 `POST /assets/app.js` 是 405 + 空正文 + `Allow: GET, HEAD`；
   带 token 的 `GET /sessions` 仍 200。
7. 来源栅栏：带 `Origin: https://evil.example`、`Origin: null` 与 `Sec-Fetch-Site: cross-site`
   的静态请求仍 403。
8. 启动校验：`--static-dir` 指到文件、空目录、缺 `index.html` 的目录、`index.html` 指向根外的
   符号链接 → 退出码 2，stderr 含 `INVALID_ARGUMENT`；先用一个 socket 占住目标端口再跑其中
   一个坏目录用例，stderr 必须报静态目录而不是绑定失败（证明校验在 bind 之前）；会话目录
   不存在或为空。
9. `index.html` 有 `Cache-Control: no-store`；未知扩展名（如 `.bin`）404。
10. 符号链接用例在 Windows 上可能建不出来，按 `sys.platform == "win32"` 跳过并写明理由。
11. `/assets//x`、`/assets/app.js/` 与路由同源命中、免 token，但都是 404、不返回文件。

## 7. 坏法清单（≥3，变异种子）

1. 用 catch-all 把未知路径回退 `index.html` → API 的 401/404 被 UI 顶掉。
2. 路径拼接后不复核 `is_relative_to` → `/assets/../../secret` 泄漏根外文件。
3. 鉴权豁免按 `/assets` 前缀粗匹配 → `/assets/../sessions` 或 `/assets-other` 绕过鉴权。
4. 把豁免扩大到所有 GET → `/sessions` 无 token 可读。
5. 无扩展名白名单，按文件内容猜 `Content-Type`，`.txt` 可被当 HTML 执行。
6. `--static-dir` 不存在时静默关闭路由 → 启动成功但 UI 全 404，问题拖到浏览器。
7. 豁免判断放在来源栅栏之前 → 跨站 / `Origin: null` 能读静态资源。
8. `HEAD` 走 GET 的正文写入路径 → HEAD 返回 body 或 500。

## 8. 已知会变红的断言

- 默认不传 flag，现有 host 鉴权用例全部不变。
- 若现有用例断言「除 `/health` 外任何无 token 请求都 401」，且它请求 `/`，需要改成
  「静态未启用时」的前提；已在实现前搜过 `test_cli_host*`，当前没有对 `/` 的断言。

## 9. 人裁与取舍记录（2026-12-08）

1. 静态免 Bearer —— 人裁（浏览器首屏无法带 header）。
2. 目录来源 = 显式 `--static-dir`、无默认 —— 工程取舍：OQ1（壳仓库位置）未定，任何默认路径
   都是隐含部署约定；代价是用户必须显式给路径。
3. 多用户 / FastAPI 网关拓扑 —— 人裁后置；候选与建议方向记账进
   `docs/adr/0002-deferred-refactors.md`（2026-12-08），本 change 不实现、不写正式 ADR、不引入新依赖。
4. 不设 SPA catch-all —— 照 DSH 的精确路径表；代价是壳若需要 history 路由，须后续单独提案。

## 10. DSH 对照（十项各一行；二手证据一律 deferred）

**证据等级**：`docs/dsh-reference/` 是二手汇编，本机没有 `re/verified/dsh` 与上游 commit，因此
下列 DSH 侧结论**全部记 `deferred`**，不当作已对齐；spec / ADR / 汇报不得声称对齐。

- 形状：DSH 桌面壳有精确路径表，映射到 `dsh-web-frontend/dist`；mini 用 `--static-dir` 指同一类
  产物、路径表相同 → **deferred**（触发：拿到上游源码或 `re/verified` 挂载）。
- 机制：DSH 在自定义协议 handler 里分流静态与 API；mini 在 aiohttp 路由与中间件里分流 → **deferred**。
- 语义：DSH 服务时做穿越围栏、miss 不回退；mini 相同并另加扩展名白名单 → **deferred**（白名单是
  mini 自有；围栏无一手赋值点）。
- 不变量：静态请求不写日志、不改会话，符合 A/F；DSH 是否旁路会话状态无一手证据 → **deferred**。
- 面：DSH 桌面壳经自定义协议 + host cookie；mini 是 HTTP 同源 + 静态免 Bearer → **deferred**。
- 失败：DSH 缺文件 404；mini 相同，且坏目录启动期退出 2 → **deferred**（404 语义无一手证据）。
- 组合：DSH 静态根来自包内路径；mini 由部署者给 → **deferred**（OQ1 定案后重评）。
- 资源：二手未记录上限；mini 不设额外上限、流式发送 → **deferred**（无对照）。
- 信任：DSH 静态在壳信任域内；mini 免 Bearer 但保留来源栅栏 → **deferred**（豁免由人裁，
  不依赖 DSH 证据）。
- 回放：两边都与日志无关 → **deferred**（无一手证据确认 DSH 不落事件）。

## 11. 不验什么

- 壳的页面内容、构建流程、路由行为、SPA 回退、服务时注入。
- gzip / 预压缩 / ETag / Last-Modified / 304 / 206 / Range：`FileResponse` 自带行为允许存在，
  但不写判据。
- `serve` 的静态资源、A② 工件端点、A③ 会话标题。
- TLS、反代部署、多用户、配额与审计。
- CORS 策略变更与一次性 ticket。
