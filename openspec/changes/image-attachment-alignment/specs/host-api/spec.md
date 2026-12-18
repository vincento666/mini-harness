## ADDED Requirements

### Requirement: 附件元数据携带尺寸与降级副本指针

上传端点 SHALL 在接受图片字节时解析图片尺寸，并在 `201` 响应与 `user/message.payload.attachments` 里给出可选的 `width` / `height`（正整数，解析失败时省略）。壳 MAY 在上传主附件前先上传一份降级副本，并通过主附件上传头的内部后缀 `~fb-<64hex>-<ext>` 指明副本 id 与格式；宿主 SHALL 在落盘前把该后缀从展示名里移除，并把 `fallback_id` / `fallback_mime` 写成结构化字段。日志里 MUST NOT 出现 `~fb-` 后缀本身。

不属于 png / jpeg / gif / webp 的字节 SHALL 继续以 `415 ATTACHMENT_TYPE_UNSUPPORTED` 拒绝，MUST NOT 按 UTF-8 文本收下。

旧日志的附件缺少 `width` / `height` / `fallback_id` / `fallback_mime` 时 SHALL 按「无尺寸 / 无降级副本」处理，MUST NOT 因缺字段拒绝该条历史。

#### Scenario: 上传 PNG 回尺寸

- **WHEN** 上传一个 640×480 的 PNG
- **THEN** 响应含 `"width": 640, "height": 480`，`user/message.payload.attachments` 里同名字段一致

#### Scenario: 降级副本写成结构化字段

- **WHEN** 上传头为 `shot.webp~fb-<64hex>-png`，且副本已上传
- **THEN** 响应的 `name` 为 `shot.webp`，带 `fallback_id` 与 `fallback_mime: "image/png"`，日志里没有 `~fb-` 字样

#### Scenario: 未知图片类型仍 415

- **WHEN** 上传 BMP 字节
- **THEN** 返回 `415 ATTACHMENT_TYPE_UNSUPPORTED`，不落盘
