# 验证契约

**日期**：2026-12-08。这是人审的那一页；通过后进入 propose。

## 目标

让 `minihns host` 能在显式指定目录时，与 API 同源地只读服务 UI 构建产物；不指定时行为完全不变。

## 可观察行为

1. 不给 `--static-dir` 时，`/` 与 `/assets/*` 的行为与现在逐点相同（seam ⑥）。
2. 给合法目录时，`/`、`/index.html`、`/assets/{path}`（含嵌套目录）、`/favicon.svg`、
   `/manifest.webmanifest` 的 `GET|HEAD` 免 Bearer 返回 200，`Content-Type` 来自白名单
   （seam ⑥）。
3. 静态请求仍受 Host / Origin / `Sec-Fetch-Site` 栅栏约束（seam ⑥）。
4. 越界路径（含编码斜杠）、符号链接逃逸、白名单外扩展名、缺失文件都是 404，不回退
   `index.html`；不在静态路由里的路径不享受豁免（seam ⑥）。
5. 鉴权豁免不外溢：`/sessions` 等 API 仍要 token；静态路径的非 GET/HEAD 方法返回 405（seam ⑥）。
6. 坏 `--static-dir`（不存在 / 是文件 / 缺 `index.html` / `index.html` 逃出根）启动即退出码 2，
   且校验发生在 bind 之前（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `GET /`、`GET /assets/app.js` 无 token 均 401；`GET /health` 仍 200 |
| 2 | `GET /` 200 且 `Content-Type: text/html; charset=utf-8`、`X-Content-Type-Options: nosniff`、`Cache-Control: no-store`；`GET /assets/app.js` 200 且 `text/javascript`；`GET /assets/langs/zh.js` 200（嵌套）；`GET /manifest.webmanifest` 200 且 `application/manifest+json`；裸 socket `HEAD /` 200 且 wire 上无 body |
| 3 | 带 `Origin: https://evil.example`、`Origin: null` 或 `Sec-Fetch-Site: cross-site` 的静态 GET 返回 403，body 不含文件内容 |
| 4 | 根内指向根外的符号链接、`/assets/..%2f..%2fsecret.txt`、`/assets/x.bin`、`/assets/nope.js` 全部 404；`/nope`、`/assets`、`/assets/` 无 token 401；`/assets//x`、`/assets/app.js/` 免 token 但 404 |
| 5 | 静态启用时，`GET /sessions` 无 token 仍 401；带 token 200；`POST /assets/app.js` 无 token 401、带 token 是 405 + 空正文 + `Allow: GET, HEAD` |
| 6 | 四种坏目录分别启动，退出码 2、stderr 含 `INVALID_ARGUMENT`、会话目录为空；用已占用端口 + 坏目录重跑，stderr 报静态目录而非绑定失败 |

## 坏法清单（变异种子）

1. catch-all 回退 `index.html`，顶掉 API 的 401/404。
2. 路径拼接后不复核 `is_relative_to`，可读根外文件（用 `..%2f` 形态杀死）。
3. 豁免按 `/assets` 粗前缀，`/assets/../sessions` 绕过鉴权。
4. 豁免扩大到所有 GET，`/sessions` 无 token 可读。
5. 无扩展名白名单，`.txt` 被当 HTML 返回。
6. 坏目录静默降级，启动成功但 UI 全 404；或校验晚于 bind。
7. 豁免判断先于来源栅栏，跨站可读静态资源。
8. `HEAD` 写正文（裸 socket 才判得出）。
9. `/assets/{path}` 不含 `{path:.+}`，嵌套资源全 404。
10. 静态路径的非 GET/HEAD 走默认 405 非空正文，破坏错误信封例外。

## 不验什么

- 壳页面内容、构建、history 路由、SPA 回退、服务时注入。
- gzip / 预压缩 / ETag / Last-Modified / 304 / 206 / Range（允许存在但不验）。
- `serve` 静态资源、A② 工件端点、A③ 会话标题。
- TLS、反代部署、多用户、配额、审计、一次性 ticket。

## 待裁决

- 已裁（2026-12-08）：静态资源免 Bearer；目录只由 `--static-dir` 显式给、无默认。
- 已记账（2026-12-08）：多用户 / FastAPI 网关拓扑记入 `docs/adr/0002-deferred-refactors.md`，
  本 change 不实现、不写正式 ADR。
