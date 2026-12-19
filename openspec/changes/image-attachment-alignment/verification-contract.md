# 验证契约

**日期**：2026-12-18。这是人审的那一页；通过后进入 apply。

## 目标

让图片附件在上传、预算与 provider 三层都按「原图优先、按尺寸估算、拒绝时降级一次」工作，且用户能看见失败原因。

## 可观察行为

1. 小图原样上传（壳，seam ⑥ 的浏览器侧）：png / jpeg / gif / webp 在阈值内时上传字节与选择文件逐字节相同，文件名与 mime 不变。
2. 超限图降采样且格式正确（壳，seam ⑥）：长边 >2048 或 >5 MiB 时输出长边 ≤2048；截图类输出 PNG、照片类输出 JPEG、原 WebP 输出 WebP；降完仍 >20 MiB 时拒绝并给出原因。
3. 预算随尺寸变化（seam ①）：同一附件 512×512 与 2048×2048 的估算不同，大面积图贡献更多 token；旧日志无尺寸时按文件大小分档。
4. 同一附件只编码一次（seam ⑤）：同一 provider 连续两轮重发同一附件，base64 编码只发生一次，第二次请求体里的 data URL 与第一次相同。
5. 降级一次且失败可见（seam ⑤）：首次 415/400-unsupported 后自动用 PNG/JPEG 副本重发；副本仍失败时返回的失败详情含「模型不支持该图片格式」「已自动降级一次」，不得返回 200 或静默删图。
6. 未知类型显式拒绝（壳与 seam ⑥）：bmp / avif / svg / tiff / PDF / DOCX 给「不支持」文案，不按 UTF-8 读、不发送。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | 壳 `shell/tests/attachments.test.ts`：注入 normalizer 返回原 File，断言 `file === 原 File`、`compressed === false`、`size` 不变 |
| 2 | 壳同文件：`needsImageProcessing` / `chooseImageFormat` 的纯函数判据；`prepareAttachment` 注入降采样结果，断言输出 mime、长边与拒绝文案 |
| 3 | `tests/test_context_budget.py`：同一 `Attachment` 用 512² 与 2048² 尺寸断言 token 递增；无尺寸按字节分档 |
| 4 | `tests/test_provider_openai.py`：同一 transport 连续两次 `generate`，`base64.b64encode` 计数为 1，两次请求体 data URL 相等 |
| 5 | `tests/test_provider_openai.py`：MockTransport 第一次 415、第二次 200，断言第二次请求 `data:image/png`；再一条两次 415，断言失败详情含两句话 |
| 6 | 壳 `attachmentKindOf` 判据 + seam ⑥ 上传 415 既有判据 |

## 坏法清单（变异种子）

1. 仍然无条件压 WebP（小图也转码）。
2. 超限只缩尺寸不选格式，截图被压成 JPEG。
3. 预算仍用固定 1024。
4. 每轮重新 base64（缓存键写成 attachment 对象而不是 id）。
5. 415 直接失败，或降级后仍失败却回 200/空占位。
6. 未知类型走文本分支（π 的乱码坏法）。

## 不验什么

- 不验真实厂商账单 token 与估算的误差。
- 不验 PDF / DOCX / 视频 / 音频。
- 不验图片内提示注入的缓解（无技术手段）。
- 不验降级副本的磁盘回收（附件存储本来就不回收）。

## 待裁决

- 无。写域按用户给定；`events/fold.py` 仅加可选字段（尺寸与降级指针），不改 A–F 语义，随本 change 一并复核。
