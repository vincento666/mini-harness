# 验证契约

**日期**：2026-12-17。这是人审的那一页；P1 通过后进入 apply。

## 目标

用户在 composer 里选图或拖图，标签排在输入框上方；发送后，若当前 provider 勾了「视觉」，模型能真的读懂图片；没勾时不会假装看到。

## 可观察行为

1. 上传：图片/文本文件成为宿主侧一个内容寻址的附件，返回 `id/name/mime/bytes`。
2. 落盘与折叠：`user/message.payload.attachments` 只有元数据，`snapshot` 与重放都能还原标签。
3. 请求：`vision=true` 的请求体带 `image_url` data URL；`vision=false` 的同一消息带稳定占位行且无 base64。
4. 壳：标签文案 `PNG · 6.2 KB`；未开视觉时发送被拦截并给原因。

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | seam ⑥：上传响应的 `id` 等于测试里独立算出的 sha256；同字节两次上传同 id 且目录只有一份；>20 MiB 返回 413 且目录无新文件 | 跑到 |
| 2 | seam ④：带附件记录折叠出 `Message.attachments`；无该键的旧记录折叠为空表；`snapshot.messages[*].attachments` 与日志逐字段相等 | 跑到 |
| 3 | seam ⑤：假 HTTP 层抓到 `content` 是数组且 `image_url.url` 前缀为 `data:image/png;base64,`；`vision=false` 时 `content` 是字符串、含占位行、不含 `base64` | 跑到 |
| 3 | seam ①：4 张图让 `estimate_tokens` 增加 4096 | 跑到 |
| 4 | 组件：`composer-attachments` 里标签文本匹配 `PNG · 6.2 KB`；未开视觉时发送按钮禁用且 `composer-attachment-hint` 非空 | 跑到 |
| 4 | E2E：真实视觉模型对一张含可读文字的图回答正确；真实非视觉模型在发送前被拦截 | 真实应用复现 |

## 坏法清单（变异种子）

1. 附件 id 用随机 uuid 而不是内容哈希（去重与定位失效）。
2. 只按扩展名判类型，改后缀的文本冒充 png 能上传。
3. `vision=false` 时仍发 `image_url`（模型报错或静默丢图）。
4. 占位行不带原因，用户以为模型看过图。
5. `estimate_tokens` 忽略图片，预算低估。
6. 队列里的第二条消息丢附件。
7. 旧记录缺 `attachments` 时折叠报错。
8. 壳发送时把标签清空但日志里没有附件（假成功）。

## 不验什么

- 多模态输出、PDF/DOCX 解析、OCR、缩略图预览、粘贴上传、附件删除/回收。
- 服务端图片缩放/转码（本 change 不做）。
- 恶意图片的检测效果（只验 MIME 白名单与尺寸上限）。

## 待裁决

- P1 内核授权（K1–K12）。
- P2 文档范围：仅图片 / 图片+纯文本 / 全格式。
- P3 存储回收：全局不回收 / 每会话随删。
- P4 上限数值与是否引入 Pillow 做归一化。
- P5 视觉来源：手写布尔 / 远端能力。
- P7 图片 token 常量取值。
