# image-attachment-alignment 变异记录

**日期**：2026-12-18。一轮 7 个变异，全部被杀死；每个变异都改变可观察行为（dud mutant 不计）。

**方法**：脚本化改一处实现 → 跑对应判据 → 记录红在哪 → 还原文件。还原后 `git status --short` 为空（除本文件），基线可复现。

| # | 变异 | 改法 | 变红的判据 |
|---|---|---|---|
| M1 | 原图优先失效 | `needsImageProcessing` 恒真（所有图片都重新编码） | 壳 `attachments.test.ts`：阈值内的 PNG 原样上传 / 阈值边界 |
| M2 | 截图被压成 JPEG | `chooseImageFormat` 对 WebP 也返回 `jpeg` | 壳 `attachments.test.ts`：原 WebP 保留 WebP / 截图类保 PNG |
| M3 | 预算退回固定常量 | `image_token_estimate` 一开始就 `return 1024` | `test_context_budget.py`：`test_image_tokens_follow_pixels`、`test_four_large_images_lift_the_budget` |
| M4 | 每轮重新编码 | `_data_url` 不写缓存 | `test_provider_openai.py`：`test_the_same_attachment_is_encoded_once` |
| M5 | 拒绝后不降级 | `_rejects_image` 对 415 返回 `False` | `test_provider_openai.py`：降级成功 / 两次拒绝可见 / 无副本直接失败 |
| M6 | 副本指针落进日志 | `save()` 不调用 `split_fallback` | `test_cli_host_attachments.py`：`test_fallback_pointer_becomes_structured_fields` |
| M7 | 不解析尺寸 | `save()` 里 `size = None` | `test_cli_host_attachments.py`：`test_upload_returns_the_image_size` |

## 存活变异

无（7/7 被杀死）。降级副本的**生成**（canvas 重编码）在单测里由注入的 normalizer 代替、在浏览器里由 e2e 覆盖「原图不转码」；「超限图真的被降采样」没有浏览器级判据（e2e 造 4096×2048 样本成本高），属于已知缺口，记在 UAT 场次 U2/U3 由人/独立代理在真实壳里看。
