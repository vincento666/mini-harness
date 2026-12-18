# Tasks

## 1. 壳：原图优先与格式选择（seam ⑥）

- [x] 1.1 先写红：`attachments.test.ts` 断言阈值内 PNG 上传原 File、`compressed === false`；`needsImageProcessing` 与 `chooseImageFormat` 钉边界值；未知 bmp/avif/svg 显式拒绝（先红：实现仍无条件 WebP）
- [x] 1.2 实现 `needsImageProcessing` / `chooseImageFormat` / `normalizeImage` 与 `prepareAttachment` 注入点，转绿
- [x] 1.3 红：超过 20 MiB 且降采样后仍超的图片给文件、字节与上限文案；转绿
- [x] 1.4 红：WebP 主文件生成 PNG 副本、过大 PNG 生成 JPEG 副本；转绿

## 2. 壳上传：副本指针与一次上传（seam ⑥）

- [x] 2.1 红：`attachmentHeaderName` 把副本 id 写成 `~fb-<64hex>-<ext>` 且头长 ≤120；`uploadAll` 先传副本再传主文件；转绿
- [x] 2.2 红：副本上传失败不阻塞主文件发送；转绿

## 3. 附件存储与折叠：尺寸与副本字段（seam ④ / ⑥）

- [x] 3.1 红：`tests/test_cli_host_attachments.py` 上传真实 640×480 PNG，响应与 `user/message.payload.attachments` 含 `width/height`；`~fb-` 后缀剥离、`fallback_id/fallback_mime` 结构化；转绿
- [x] 3.2 红：`tests/test_context_fold.py` 新字段折叠、旧记录缺字段不报错；`context/assembled` 形状不因新字段变化；转绿
- [x] 3.3 实现 PNG/GIF/JPEG/WebP 尺寸解析与 `StoredAttachment.save` 后缀解析，转绿

## 4. 预算：按尺寸估（seam ①）

- [x] 4.1 红：`test_context_budget.py` 512² < 2048²、四张大图、旧附件字节分档；先红：仍是固定 1024
- [x] 4.2 实现 `image_token_estimate` 并接入 `_attachment_tokens`，转绿

## 5. provider：缓存与一次降级（seam ⑤）

- [x] 5.1 红：同一 provider 两轮同一附件，`b64encode` 只 1 次；转绿
- [x] 5.2 红：415 → 第二次请求 `data:image/png` → 200；转绿
- [x] 5.3 红：两次 415 的失败详情含「模型不支持该图片格式」「已自动降级一次」；后续轮直接副本；无副本不重试；转绿
- [x] 5.4 流式路径同样顺序处理（降级先于 `stream_options` 回退），红→绿

## 6. 收尾

- [x] 6.1 真实端点验收（无密钥时记录 `deferred` 与原因，不冒充通过）——见 `docs/verification/image-attachment-alignment-uat.md` §真实端点
- [x] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/image-attachment-alignment-uat.md`）——2026-12-18 由独立验收方在 `1bbff7cd` 上跑 U1–U6 并判决 **PASS**（观察表与偏差说明见该文件；U5 的「真实厂商端点」那一半仍 deferred）
- [x] 6.3 变异测试一轮（记录 `docs/verification/image-attachment-alignment-mutation.md`）——7/7 被杀死
- [x] 6.4 Learning Gate——并入 L-184（环境显式构造：`UV_NO_SYNC` 与基线红绿判别），收件箱保持 15 条不新增
