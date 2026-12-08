# Tasks

## 0. 调研与人裁（完成）

- [x] 0.1 DSH 对照：二手汇编记录桌面壳把 `/`、`/index.html`、`/assets/*`、`/favicon.svg`、
  `/manifest.webmanifest` 映射到 `dsh-web-frontend/dist`，服务时做穿越围栏；一手赋值点不可达，
  结论记 `deferred`。产物：`docs/verification/host-static-assets-dsh-review.md`。
- [x] 0.2 人裁（2026-12-08）：静态 `GET|HEAD` 免 Bearer；目录只由 `--static-dir` 显式给；
  多用户 / FastAPI 拓扑后置并记账 `docs/adr/0002-deferred-refactors.md`。
- [x] 0.3 UAT 场次骨架：`docs/verification/host-static-assets-uat.md`。
- [x] 0.4 框架行为探针（aiohttp 3.14.1，记录在 dsh-review §4）：`{path}` 只吃单段；`..%2f` 才会
  带 `../` 进 handler；`POST` 静态路径是 405 非 JSON；`FileResponse` 不补 charset。
- [x] 0.5 第二轮独立复核判 GAPS（3 条）：`../` 的因果说明、`/assets//x` 与 `/assets/app.js/`
  的豁免形状、405 与 401 的先后；已按建议改 design / spec / contract / UAT。

## 1. 启动校验（seam ⑥）

- [x] 1.1 判据：`host --http --static-dir` 指到不存在路径 / 普通文件 / 缺 `index.html` 的目录 /
  `index.html` 逃出根（符号链接）时，退出码 2，stderr 含 `INVALID_ARGUMENT`，会话目录不存在或
  为空；用已被占用的端口 + 坏目录重跑，stderr 报静态目录而不是绑定失败（证明校验先于 bind）；
  不给 flag 时启动行为不变
- [x] 1.2 实现 `--static-dir` 参数与 `host_main` 内、bind 前的目录校验，把 resolve 后的根传给
  `HostServer`；跑绿 1.1
- [x] 1.3 坏法覆盖：校验晚于 bind、只查存在不查 `index.html`、`index.html` 符号链接逃逸放行、
  相对路径按 cwd 二次解释

## 2. 静态路由与鉴权边界（seam ⑥）

- [x] 2.1 判据：不传 flag 时 `GET /` 无 token 是 401；传合法目录时 `/`、`/index.html`、
  `/assets/app.js`、`/assets/langs/zh.js`（嵌套）、`/favicon.svg`、`/manifest.webmanifest`
  无 token 是 200；`GET /sessions` 无 token 仍是 401；`/nope`、`/assets`、`/assets/` 无 token
  仍是 401；`/assets//x`、`/assets/app.js/` 免 token 但 404；`POST /assets/app.js` 无 token
  是 401、带 token 是 405 + 空正文 + `Allow: GET, HEAD`
- [x] 2.2 实现路由注册（`/assets/{path:.+}`）、静态路径匹配器、中间件豁免与 405 处理；跑绿 2.1
- [x] 2.3 坏法覆盖：豁免按 `/assets` 粗前缀、豁免所有 GET、flag 缺省时也注册路由、
  路由用 `{path}` 导致嵌套资源 404

## 3. 路径围栏、MIME 与响应头（seam ⑥）

- [x] 3.1 判据：根内指向根外的符号链接、`/assets/..%2f..%2fsecret.txt`、`/assets/x.bin`、
  `/assets/nope.js` 都是 404 且不含根外内容；合法文件 200 且 `Content-Type` 显式来自白名单
  （html/js 带 charset，manifest 是 `application/manifest+json`）、带
  `X-Content-Type-Options: nosniff`；`index.html` 带 `Cache-Control: no-store`；裸 socket
  `HEAD /` 在 wire 上无 body
- [x] 3.2 实现 resolve + `is_relative_to` + `is_file` 判定、扩展名白名单、显式 Content-Type
  与响应头；跑绿 3.1
- [x] 3.3 坏法覆盖：拼接不 resolve、`is_relative_to` 方向写反、用 `mimetypes.guess_type`
  代替白名单、404 时回退 `index.html`

## 4. 收尾

- [x] 4.1 真实端点验收：真实 host 进程 + 静态目录 fixture，跑 1–3 组判据（产物
  `docs/verification/host-static-assets-real-endpoint.md`）
- [x] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；场次 `docs/verification/host-static-assets-uat.md`）
- [x] 4.3 变异测试一轮：8/8 全杀，记录 `docs/verification/host-static-assets-mutation.md`
- [x] 4.4 Learning Gate：`NO-PROMOTION`（收件箱超过 15 条，先消化；本轮无新的可执行项）
