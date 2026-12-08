# host-static-assets：host 只读服务 UI 静态资源

## Why

壳的第一屏必须由浏览器打开，而浏览器顶层导航无法携带 `Authorization: Bearer`（H1 已把
query token / 一次性 ticket 推迟到壳阶段）。当前 `minihns host` 只有 API 路由：`/` 与
`/assets/*` 落到 401/404，壳无法与 API 同源加载。A 账第一项（PRD OQ3）就是这条只读静态路由：
同源服务 UI 资源，免 CORS，开发期仍可由 vite proxy 反代 API。

DSH 的对照（二手汇编）是桌面壳把 `/`、`/index.html`、`/assets/*`、`/favicon.svg`、
`/manifest.webmanifest` 映射到 `dsh-web-frontend/dist`，其余反代到宿主，并在服务时做目录穿越
围栏；`npx dsh web` 由同一进程服务 UI（3080）。mini 只借这个形状，不做 Electron / 反代。

## What Changes

- `minihns host --http` 新增可选 `--static-dir PATH`：只读服务该目录下的 UI 构建产物。
  不给该 flag 时行为与现在逐点相同（不挂静态路由）。
- 静态路由只覆盖 `GET|HEAD /`、`/index.html`、`/assets/{path}`、`/favicon.svg`、
  `/manifest.webmanifest`；**没有 SPA catch-all**，未知路径仍按原样 401/404。
- 静态 `GET|HEAD` **免 Bearer**，但仍走 Host / Origin / `Sec-Fetch-Site` 栅栏；
  其余端点鉴权不变。
- 路径先 `resolve()` 再要求落在 resolve 后的静态根内（符号链接逃逸同样拒绝），缺失或越界
  一律 404；扩展名白名单决定 `Content-Type`，未知扩展名 404，并带
  `X-Content-Type-Options: nosniff`。
- 启动期校验：目录存在、是目录、含 `index.html`，否则 `INVALID_ARGUMENT` + 退出码 2，
  不 bind、不建日志。
- 规格：修改 `host-api` 的「鉴权是 Bearer token」与「错误是 JSON 信封」（静态 404 例外），
  新增一条静态路由 Requirement。

## Impact

- 代码：`cli/main.py`（host 子命令加 flag）、`cli/host.py`（`HostServer` 挂路由、中间件豁免、
  静态 handler 与 MIME 表）、`session/host.py` 不改。
- 规格：`host-api`。
- 测试：新增 seam ⑥ 黑盒用例（真实子进程 + 真 HTTP）；默认不传 flag 时现有断言不变。
- 文档：`docs/prd-web-shell.md` 的 OQ3 记一条落地结论；`docs/CURRENT.md` 归档条目。

## Non-goals

- 不实现壳、不做 SPA 回退、不做目录列表、不做 gzip/预压缩/ETag 调优、不做 CDN 或缓存策略。
- 不给 `serve` 加静态资源；不做 A② 工件端点与 A③ 会话标题。
- 不改 CORS 策略、不做一次性 ticket / cookie 登录、不做多用户或多 host 进程拓扑。
  多用户架构（控制面/数据面分离、FastAPI 网关）2026-12-08 讨论后**明确后置**，本 change
  不写 ADR、不引入新依赖。

## 人裁项（2026-12-08）

1. 静态资源**免 Bearer**：浏览器首屏无法带 header；仍保留来源栅栏与只读约束。
2. 静态目录**只在显式 `--static-dir` 时启用**，不设默认路径（壳仓库位置 OQ1 未定，
   不引入隐含部署约定）。
3. 多用户 / FastAPI 网关拓扑：**后置**；候选与建议方向记账进
   `docs/adr/0002-deferred-refactors.md`（2026-12-08），本 change 不实现、不写正式 ADR。

## 前置调研（apply 前）

- DSH 一手赋值点（`dsh-web-frontend/dist`、`serveWebDocument` 的穿越围栏与注入）只有二手
  汇编可达，结论记 `deferred`，不当作已对齐。
- 现有 `aiohttp` 的 `FileResponse` 是否处理 HEAD / Range / 条件请求；若不能，改为显式读文件
  的最小实现。
