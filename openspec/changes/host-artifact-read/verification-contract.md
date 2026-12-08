# 验证契约

**日期**：2026-12-08。这是人审的那一页；通过后进入 propose。

## 目标

给宿主补一个只读端点，让壳能打开会话工作区里的文件，用于 `present/artifact` 预览与
read/write/edit 卡片的「打开文件」；不把内容塞进事件日志。

## 可观察行为

1. 无 token 请求工件路径是 401；鉴权与其它 API 一致（seam ⑥）。
2. 活会话与已结束会话都能读到各自工作区里的文件；未知会话 404，坏 id 400；工作区根是
   符号链接时仍可读（seam ⑥）。
3. 越界（编码斜杠、符号链接、空段、尾斜杠、NUL）是 400，且不泄漏工作区外内容；session-dir
   落在工作区内时读日志是 403（seam ⑥）。
4. 缺失文件、目录与 `/artifacts` 空路径是 404 `ARTIFACT_NOT_FOUND`；白名单外扩展名是 415；
   `.env` 与 `Makefile` 是 `text/plain`（seam ⑥）。
5. 图片按 `image/*`，文本 / 代码 / HTML / SVG 一律 `text/plain`；都带
   `nosniff` / `sandbox` / `no-store`（seam ⑥）。
6. 工件路径的非 GET/HEAD，未鉴权 401、带 token 405 + `Allow: GET, HEAD`；裸 socket `HEAD`
   无 body（seam ⑥）。
7. 读工件零写入：会话目录无新日志、`last_seq` 不变；静态资源与 `GET /sessions` 不变（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `GET /sessions/{id}/artifacts/a.md` 无 token 401；带 token 200 |
| 2 | 活会话写入 `docs/a.md` 后 200 且正文相等；`run --provider mock` 造结束会话后，host 用不同 `--workspace` 启动，索引里的会话工件 200；未知 id 404 `SESSION_NOT_FOUND`；坏 id 400 `INVALID_ARGUMENT`；工作区根为符号链接时 200 |
| 3 | `/artifacts/..%2f..%2fsecret.txt`、符号链接、`/artifacts//x`、`/artifacts/a.md/`、`/artifacts/a%00b.md` 都 400，body 无 `TOPSECRET`；session-dir 内的 `<id>.jsonl` 是 403 |
| 4 | `a-missing.md`、目录 `docs`、`/artifacts`、`/artifacts/` 都 404 `ARTIFACT_NOT_FOUND`（空路径是 JSON）；`raw.bin` 415 `UNSUPPORTED_MEDIA_TYPE`；`.env` 与 `Makefile` 200 `text/plain` |
| 5 | `img/x.png` 200 `image/png`；`docs/a.md`、`page.html`、`pic.svg` 都 200 且 `text/plain; charset=utf-8`；全带三个头 |
| 6 | 无 token POST 401；带 token POST 405 + 空正文 + `Allow: GET, HEAD`；裸 socket HEAD 200 无 body |
| 7 | 读若干工件后会话目录文件数与 `GET /sessions` 的 `last_seq` 不变；静态路由仍按 A① 工作 |

## 坏法清单（变异种子）

1. 不做 `is_relative_to`，可读工作区外文件。
2. 越界返回 404 而不是 400，与 PRD 判据不符。
3. 先 `is_file()` 再围栏，符号链接逃逸被当普通文件。
4. `html` / `svg` 用真实类型返回，主动内容内联。
5. 未知扩展名给 `application/octet-stream`，415 判据失效。
6. 405 改成 200 或 401。
7. 只认活会话，不回退磁盘索引。
8. 按 host cwd 而不是会话 workspace 解析，或根不 resolve。
9. 不拒绝 session-dir，原始 JSONL 可下载。
10. 空路径落到默认 text/plain 404，破坏错误信封。

## 不验什么

- 壳的 Markdown 渲染、右栏交互、内联 HTML / SVG 的替代方案。
- Range / 304 / 预压缩 / 缓存调优。
- 上传、写入、删除、目录列表、压缩包、PDF / Office 预览。
- 多用户权限细分、CORS 变更、静态资源、A③、P2。

## 待裁决

- 已裁（2026-12-08）：主动内容降级 `text/plain`；任意工作区文件可读；越界 400 / 缺失 404 /
  类型 415。
