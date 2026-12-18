# image-attachment-alignment：design

## 1. 结论与边界

本 change 只改三层：壳的图片准备（`shell/src`）、附件元数据与降级副本解析（`src/mini_harness/attachments.py`）、provider 的 data URL 缓存与一次降级（`provider/openai_compat.py`），以及预算估算（`context/budget.py`）。`events/fold.py` 只给 `Attachment` 加四个**可选、不参与 `model_dump`** 的运行时字段，用来把尺寸与降级指针带给预算和 provider；`session/host.py`、`session/assembly.py`、`cli/host.py` 不改。

## 2. 形状

### 2.1 壳

```ts
interface PreparedAttachment {
  file: File;              // 主上传文件；阈值内就是原 File
  fallback?: File;         // WebP→PNG、过大 PNG→JPEG
  kind: "image" | "text";
  size: number;
  compressed: boolean;     // 只表示主文件是否被重新编码
  width?: number;
  height?: number;
}
```

- `MAX_IMAGE_EDGE = 2048`、`IMAGE_PROCESS_BYTES = 5 MiB`、`MAX_ATTACHMENT_BYTES = 20 MiB`、`MAX_ATTACHMENTS = 4`。
- `needsImageProcessing(width, height, size)` 与 `chooseImageFormat(name, mime)` 是纯函数，单测直接钉值。
- `normalizeImage(file)` 是浏览器实现（`createImageBitmap` + canvas）；`prepareAttachment` 可注入 `normalize`，jsdom 不碰真实 canvas。
- 降级副本：主 WebP → PNG；主 PNG 且被处理过（超长边/超 5 MiB/超 20 MiB 后改 JPEG 除外）→ JPEG q0.85。主文件编码后仍 >20 MiB 时 `prepareAttachment` 拒绝，不生成副本。
- 上传顺序：先传副本拿 `id`，再传主文件；主文件头的名字追加 `~fb-<id>-<ext>`，壳展示仍用原文件名。

### 2.2 附件存储

`StoredAttachment` 增加可选 `width`、`height`、`fallback_id`、`fallback_mime`；`payload()` 只在非空时输出。`save()` 从 `name` 解析并剥离 `~fb-` 后缀，解析尺寸：

- PNG：`IHDR` 的宽高；
- GIF：逻辑屏幕宽高；
- JPEG：扫描 SOF0–SOF15（跳过 C4/C8/CC）的宽高；
- WebP：`VP8 ` / `VP8L` / `VP8X` 三种头。

解析失败不拒绝上传，只是不带尺寸。`fold.Attachment` 的同名字段 `Field(default=None, exclude=True)`，所以 `context/assembled` 的既有形状不变；`user/message.payload` 仍由 `StoredAttachment.payload()` 写入完整字段。

### 2.3 预算

`context/budget.py` 内部实现 `image_token_estimate(width, height)`，不 import `attachments`（依赖方向 `context -> events/contracts` 不变）：

```text
anthropic = ceil(w*h / 750)
scaled    = 等比缩到 max≤2048，再把短边缩到 ≤768
tiles     = ceil(w/512) * ceil(h/512)
openai    = 85 + 170 * tiles
estimate  = max(anthropic, openai)
```

无尺寸时按 `bytes` 分档 256 / 768 / 1536 / 2560。常量都带注释说明「估算，不是账单」。

### 2.4 provider

- `_wire_messages` / `_user_content` 增加 `fallback_ids: frozenset[str]`：附件 id 在集合里且带 `fallback_id` 时读副本字节，mime 用 `fallback_mime`。
- provider 实例内 `self._data_urls: dict[(id, mime), str]`；`_data_url()` 只在该键第一次出现时 `b64encode`。
- `self._degraded: set[str]` 记录已降级的附件 id；后续轮次构造初始请求时直接把它放进 `fallback_ids`。
- `generate` 预构造 `body` 与 `fallback_body`（仅当消息里至少一个图片有副本）。非流式：415/400-unsupported → 若 `fallback_body` 存在且当前不是降级请求，重发一次；否则返回 `ProviderFailure(code="PROVIDER_HTTP_STATUS", detail="模型不支持该图片格式（已自动降级一次仍失败）：HTTP ...")`。流式路径同序，且在 `stream_options` 的 400 回退之前判。
- 失败 detail 用固定前缀「模型不支持该图片格式」；有副本时追加「已自动降级一次」，无副本时追加「没有可用的降级副本」。不新增失败码。

## 3. 机制

1. 选文件：壳解码一次拿宽高；阈值内保留原文件，否则 canvas 重编码并生成副本。
2. 上传：副本先落存储；主文件头带副本 id；宿主解析后写结构化元数据，日志不含后缀。
3. 装配：provider 按 `fallback_ids` 选主/副本；data URL 实例内缓存。
4. 请求：先发主格式；415/400-unsupported 时同轮换副本重发一次；再失败 fail-loud。
5. 预算：折叠出的 `Attachment.width/height` 进估算；旧日志走字节分档。

## 4. seam 与测试策略

| seam | 判据 |
|---|---|
| ⑥ 壳（浏览器/canvas） | `attachments.test.ts` 注入 normalizer：原图同一对象、阈值边界、格式选择、20 MiB 拒绝、未知类型文案；E2E v15 出 1440/720 截图 |
| ④ 日志/折叠 | `test_context_fold.py`：带尺寸/副本的历史折叠出字段；旧记录缺字段按空 |
| ⑤ provider | `test_provider_openai.py`：编码一次、415→PNG 成功、两次 415 可见失败、后续轮直接副本、无副本不重试 |
| ① 预算 | `test_context_budget.py`：512² < 2048²、四张大图、旧附件字节分档 |
| ⑥ 上传端点 | `test_cli_host_attachments.py`：宽度高度回显、`~fb-` 后缀剥离、未知类型 415 |

## 5. 兼容与风险

- `protocol` 与 durable 事件类型不变；`user/message.payload.attachments` 只加可选字段，旧读取方忽略。
- `context/assembled` 不写新字段，旧 replay 判据不变。
- 降级副本多一次上传/存储；内容寻址存储本来不回收，记录为已知成本。
- 降级依赖壳在浏览器里生成副本；旧壳上传的 WebP 没有副本时，模型拒绝后只能 fail-loud。
- 预算估算保守高估，可能让压缩略早触发；这是刻意取舍。
- 不改 `cli/host.py` 的上传路由；副本指针走既有 `X-Attachment-Name` 头，属于协议内的内部命名约定，已写进 ADR-0071。
