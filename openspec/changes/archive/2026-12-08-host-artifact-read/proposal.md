# host-artifact-read：会话工作区只读文件端点

## Why

壳的右栏要「打开文件」与 `present/artifact` 预览，但宿主没有读工作区文件的端点
（PRD OQ4，A 账第二项）；不做则右栏降级为 diff-only + 终端打开指引。`present` 事件里只有
`present_path`，把内容塞进日志会撑爆日志（PRD 已否掉方案 ②），所以必须有只读端点。

DSH 对照只有二手线索：分析报告里出现 `workspaceFiles` / `workspaceController` 服务名，
没有一手赋值点；本 change 的结论一律记 `deferred`，不声称对齐。

## What Changes

- 新增 `GET|HEAD /sessions/{session_id}/artifacts/{path:.+}`，**必须带 Bearer**。
- 路径相对会话工作区解析：活会话取 `settings.workspace`，已结束会话取磁盘索引里的
  `workspace`；未知会话 404 `SESSION_NOT_FOUND`。
- 路径 `resolve()` 后必须落在工作区内（符号链接逃逸同判）；越界 / 空段 / 前导斜杠 / NUL →
  400 `INVALID_ARGUMENT`；文件不存在或不是普通文件 → 404 `ARTIFACT_NOT_FOUND`。
- **拒绝会话日志目录**：即使 `--session-dir` 落在工作区内，`resolve()` 后位于该目录下的路径
  一律 403 `FORBIDDEN`；既有的「不提供原始日志下载」不因这个端点放宽。
- **被动内容白名单**：`png` / `jpg` / `jpeg` / `webp` / `gif` 以 `image/*` 返回；Markdown、
  纯文本、代码、配置、无扩展名 / 点开头文件、`html` / `svg` 一律以
  `text/plain; charset=utf-8` 返回（不内联执行）；其余扩展名 415 `UNSUPPORTED_MEDIA_TYPE`。
- 响应带 `X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox`、
  `Cache-Control: no-store`；`HEAD` 由 `FileResponse` 处理；不设额外大小上限。
- 工件路径的非 GET/HEAD 方法在通过鉴权后返回 405、空正文与 `Allow: GET, HEAD`。
- 读工件不写日志、不改 `seq`、不进变更类限流；没有目录列表、没有 SPA 回退。
- 规格：`host-api` 新增一条 Requirement；「错误是 JSON 信封」补两个 code
  （`ARTIFACT_NOT_FOUND` 404、`UNSUPPORTED_MEDIA_TYPE` 415）与工件 405 例外。

## Impact

- 代码：`cli/host.py`（路由、工作区解析、路径围栏、会话日志目录拒绝、MIME 表、405 分支）。
- 规格：`host-api`。
- 测试：新增 seam ⑥ 黑盒用例（活会话 + 磁盘索引会话 + 裸 socket HEAD）。
- 文档：`docs/prd-web-shell.md` 的 OQ4 记落地结论；`docs/CURRENT.md` 归档条目。

## Non-goals

- 不做目录列表、文件上传 / 写入 / 删除、压缩包浏览、PDF / Office 预览。
- **不提供原始日志下载**：session-dir 下的文件即使落在工作区内也拒绝。
- 不把 `present/artifact` 的内容内嵌进事件或日志；不改 `present` 工具本身。
- 不做 Range / 缓存调优（`FileResponse` 自带行为允许存在但不验）；权限不足与符号链接环的
  错误形状不在本 change 定义。
- 不做多用户权限、按会话的读权限细分；Bearer 仍是单用户 token。
- 不实现壳；不改静态资源路由与 CORS 策略。

## 人裁与取舍（2026-12-08）

1. **主动内容降级**：`html` / `svg` 以 `text/plain` 返回，图片之外的文本一律 `text/plain`；
   代价是壳要自己渲染 Markdown、不能直接内联 SVG / HTML。理由：工作区可能含模型生成内容，
   在 host 同源内联执行会让 XSS 拿到 token。若人裁要求内联渲染，另立 change 并评估隔离域。
2. **任意扩展名在白名单内的工作区文件都可读**，不只 `present` 过的工件：右栏文件页与
   「打开文件」共用它。代价是 token 持有者可读工作区内任何白名单类型的文件（含 `.env`）；
   单用户模型下可接受。
3. **越界是 400，缺失是 404，类型不支持是 415**：与 PRD UAT「工作区外路径 400」一致。

## 前置调研（apply 前）

- 一手 DSH 不可达；`workspaceFiles` 只有服务名，没有请求形状、MIME 策略或越界语义。
- 现有 `FileResponse` 对 `Content-Type` / `HEAD` / `Range` 的行为沿用 A① 的探针结论；
  本轮只需补「路径含 `..%2f` 时 `match_info` 的实际形状」。
