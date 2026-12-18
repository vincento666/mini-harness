## ADDED Requirements

### Requirement: 图片附件原图优先，只在超阈值时降采样

壳 SHALL 在本地准备图片附件时优先保留原文件：mime 为 `image/png`、`image/jpeg`、`image/gif`、`image/webp` 且长边 ≤2048、文件 ≤5 MiB 时，上传的字节 MUST 与用户选择的文件逐字节相同，文件名与 mime MUST 保持不变，MUST NOT 无条件转成 WebP。

超过长边 2048 或超过 5 MiB 时，壳 SHALL 先等比降采样到长边 ≤2048，再按内容类别选输出格式：截图类（原文件是 PNG / GIF，或文件名含 `screenshot`、`screen shot`、`capture`、`截屏`、`截图`）输出 PNG；照片类（原文件是 JPEG）输出 JPEG、质量 0.85；原文件是 WebP 时输出 WebP。MUST NOT 把截图类强制转成 JPEG，MUST NOT 把原 WebP 转成其他格式。

单张长边 MUST ≤2048，单文件 MUST ≤20 MiB，单条消息 MUST ≤4 张。原文件超过 20 MiB 时 SHALL 先降采样并重新编码；降采样后仍 >20 MiB 时 SHALL 拒绝并给出文件名、降采样后的字节数与 20 MiB 上限；MUST NOT 在未尝试降采样前直接拒绝图片。

BMP、AVIF、SVG、TIFF 等不支持的图片格式，以及 PDF / DOCX，SHALL 显式拒绝并说明只接受 PNG / JPEG / GIF / WebP 图片或 UTF-8 文本；MUST NOT 按 UTF-8 解码成文本、MUST NOT 上传。

#### Scenario: 阈值内原图不被转码

- **WHEN** 选择一个 640×480、200 KiB 的 PNG
- **THEN** 上传的字节、文件名与 `image/png` 都与原文件相同，附件状态不是「已压缩」

#### Scenario: 超大截图降采样后仍是 PNG

- **WHEN** 选择一个 4096×2048、8 MiB 的 PNG，文件名 `screenshot.png`
- **THEN** 上传的图片长边为 2048、mime 为 `image/png`

#### Scenario: 过大照片降采样后是 JPEG

- **WHEN** 选择一个 6000×4000、12 MiB 的 JPEG
- **THEN** 上传的图片长边为 2048、mime 为 `image/jpeg`

#### Scenario: 原 WebP 保留 WebP

- **WHEN** 选择一个长边 3000 的 WebP
- **THEN** 上传的图片长边为 2048、mime 仍为 `image/webp`

#### Scenario: 降完仍超 20 MiB 才拒绝

- **WHEN** 一个 30 MiB 的图片降采样并重新编码后仍有 21 MiB
- **THEN** 该附件被拒绝，提示含文件名、21 MiB 与「20 MiB 上限」，且没有发出上传请求

#### Scenario: 未知类型显式拒绝

- **WHEN** 选择一个 `.bmp` 或 `.svg` 文件
- **THEN** 提示「不支持该图片格式：只接受 PNG / JPEG / GIF / WebP」，不按文本读取、不上传

#### Scenario: 一条消息最多四张

- **WHEN** 已选 4 张图片后再选第 5 张
- **THEN** 第 5 张被忽略并提示「最多 4 个附件」
