# Tasks

## 0. 调研与人裁（完成）

- [x] 0.1 DSH 对照：只有二手服务名 `workspaceFiles` / `workspaceController`，无请求形状、
  MIME 策略或越界语义；十项全记 `deferred`。产物：`docs/verification/host-artifact-read-dsh-review.md`。
- [x] 0.2 取舍（2026-12-08）：主动内容降级 `text/plain`；任意工作区文件可读；越界 400 /
  缺失 404 / 类型 415。
- [x] 0.3 UAT 场次骨架：`docs/verification/host-artifact-read-uat.md`。
- [x] 0.4 探针：`{path:.+}` 下 `..%2f` 的 `match_info` 形状；`FileResponse` 的 HEAD / 自定义
  `Content-Type` 沿用 A① 结论。

## 1. 路由与会话工作区（seam ⑥）

- [x] 1.1 判据：无 token 请求工件路径是 401；未知 32 位 id 是 404 `SESSION_NOT_FOUND`；
  `..` 作 id 是 400；活会话能读到刚写入工作区的文件；已结束会话（先 `run --provider mock`
  造日志，host 用不同的 `--workspace` 启动）也能读到；`--workspace` 是符号链接时仍 200；
  空 workspace 的索引条目是 404
- [x] 1.2 实现路由、活会话 / 索引两条工作区解析、请求内 resolve 根；跑绿 1.1
- [x] 1.3 坏法覆盖：只认活会话、按 host cwd 解析、根不 resolve、未鉴权也放行

## 2. 路径围栏（seam ⑥）

- [x] 2.1 判据：`..%2f..%2fsecret.txt`、工作区内指向区外的符号链接、`/artifacts//x`、
  `/artifacts/a.md/`、`/artifacts/a%00b.md` 都是 400 `INVALID_ARGUMENT`，正文不含
  `TOPSECRET`；不存在的文件与目录是 404 `ARTIFACT_NOT_FOUND`；`--session-dir` 落在工作区内时，
  请求其中的 `.jsonl` 是 403 `FORBIDDEN` 且不含日志内容
- [x] 2.2 实现空段 / 前导斜杠 / NUL 拒绝、resolve + `is_relative_to`、`is_file`、session-dir
  拒绝；跑绿 2.1
- [x] 2.3 坏法覆盖：不做围栏、先 `is_file` 再围栏、越界返回 404、detail 回显绝对路径、
  允许读 session-dir

## 3. 类型、响应头与 HEAD（seam ⑥）

- [x] 3.1 判据：`png` 是 `image/png`；`md` / `html` / `svg` 都是 `text/plain; charset=utf-8`；
  `.env` 与 `Makefile` 也是 `text/plain`；三者都带 `nosniff` / `sandbox` / `no-store`；
  `raw.bin` 是 415；`/artifacts` 与 `/artifacts/` 带 token 是 JSON 404；裸 socket `HEAD`
  200 且 wire 无 body
- [x] 3.2 实现 MIME 白名单、无扩展名 / 点开头规则、响应头与空路径路由；跑绿 3.1
- [x] 3.3 坏法覆盖：`html` / `svg` 用真实类型、未知扩展名给 octet-stream、HEAD 写正文、
  空路径落到默认 text/plain 404

## 4. 方法与状态不写（seam ⑥）

- [x] 4.1 判据：带 token 的 `POST .../artifacts/a.md` 是 405 + 空正文 + `Allow: GET, HEAD`；
  无 token 同一请求 401；读工件后会话目录文件数不变、`GET /sessions` 的 `last_seq` 不变；
  静态资源与 `GET /sessions` 行为不变
- [x] 4.2 实现/调整 405 分支（静态或工件路径共用）并确认零写入；跑绿 4.1
- [x] 4.3 坏法覆盖：405 变 401/200、读工件顺手 append 事件

## 5. 收尾

- [x] 5.1 真实端点验收：真实 host + mock provider 造会话，跑 1–4 组判据（产物
  `docs/verification/host-artifact-read-real-endpoint.md`）
- [x] 5.2 UAT 验收（独立代理跑与独立判决；场次 `docs/verification/host-artifact-read-uat.md`）
- [x] 5.3 变异测试一轮：8/8 全杀，记录 `docs/verification/host-artifact-read-mutation.md`
- [x] 5.4 Learning Gate：`NO-PROMOTION`（收件箱超 15 条，先消化；本轮无新的可执行项）
- [x] 5.5 文档收尾：`docs/prd-web-shell.md` OQ4 / F10 记落地结论（v1 只承诺 md/text/图片；
  html/svg 降级源码，未知类型 415 由壳显示终端指引），`docs/CURRENT.md` 归档条目
