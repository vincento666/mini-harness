# composer-attachments-vision：proposal

> 基线：`change/turn-viewport-and-rate`（`c3cf1ce9`）；交叉参考 pristine 的 `change/uat-fixes-0.1.5`（`48c02ee7`）。现状：壳的 composer 已有「仅本地标记、不上传」的占位附件行（`composer-file-input` + `attach-row`，文件来自 `7eace213` 的静态原型移植），provider 配置在宿主侧（`/providers` + `providers.json`），消息体只有 `content: str`，`/models` 只回模型 id。

## 决策状态

本 change 只到 propose：**方案与风险已写清，未获人裁前不进入 apply**。核结论是「要让模型理解图片，必须动内核」；下面 P1 是唯一的前置拍板项，其余是建议默认。

- **P1（需用户拍板）**：授权本 change 动内核的最小面（§design 1 的 K1–K12）。不动内核则只能保留现状的「本地标记」，目标（模型理解图片）不可达。
- **P2**：附件范围 = 图片（png/jpeg/gif/webp）+ 纯文本类（UTF-8、无 NUL）；PDF / DOCX / Office / 音视频一律 415，不做 OCR 与文档解析（不引入新运行时依赖）。
- **P3**：附件字节存宿主侧内容寻址旁路存储（`~/.config/minihns/attachments/v1/objects/<2hex>/<64hex>`，0600、去重、不自动删除）；日志只留定位符，不回收孤儿。
- **P4**：上限收窄于 DSH——单文件 20 MiB、单消息 4 个、单消息合计 40 MiB、图片 8192 边长；不做服务端缩放/转码（无 Pillow）。
- **P5**：「视觉」是宿主 provider 档案上的一个布尔位（默认 `false`），随 `provider_id` 进装配，可在会话内 `/model` 切换；`/models` 不提供能力位，不自动探测。
- **P6**：未开启视觉时，内核把图片降级为稳定占位文本（日志仍保留附件元数据，只有投影降级，对齐 DSH 的 image projection），壳在发送前另行拦截提示。
- **P7**：图片按固定常量计入上下文预算（建议 1024 tokens/张），不按像素精确计价。

## 做什么

1. 宿主新增 `POST /sessions/{id}/attachments`（裸字节 + `X-Attachment-Name`），写入内容寻址存储，返回 `{id, name, mime, bytes}`；**不提供任何下载路由**。
2. `POST /sessions/{id}/messages` 接受 `attachments: [id]`（≤4），与文本一起落 `user/message.payload.attachments`；深度 1 队列同样携带附件。
3. `fold` 把附件元数据挂到 `Message.attachments`；`snapshot` 与重放因此带得回标签。
4. provider 请求按 `vision` 决定：开启且是图片 → `content` 数组 + `image_url` data URL；关闭 → 稳定占位文本；文本附件在限额内内联，超限转占位。
5. provider 档案加 `vision` 布尔位（`providers.json` / `GET /providers` / 设置表单勾选「视觉」），`session/start` 与 `model/request` 记录该值，resume 可恢复。
6. 壳 composer：选择/拖拽上传、标签按参考图（图标 + 文件名 + `PNG · 6.2 KB`）排在输入框上方、上传中/失败态、发送门槛（有附件可空文本；有图片但模型未开视觉则拦截并提示）。

## 不做什么

- 不改 CLI `chat` / `run` 的入口参数，不给它们加上传；附件能力只在宿主协议面。
- 不做多模态**输出**（模型回图/音频）、不做图片 OCR、PDF 解析、缩略图预览、粘贴上传、附件删除/GC、ZIP 打包。
- 不新增 durable 事件类型（`protocol` 保持 `1`）；不改 `Message.content: str` 的类型（parts 只在 wire 层构造）。
- 不把附件复制进工作区，沙箱内工具（`bash` / `read`）看不到附件字节（见风险 R8）。
- 不做附件内容的命令注入检测、不做图片内文字的安全过滤（残留风险 R7）。

## DSH 对照

- **附件存储**：DSH 用 `~/.dsh/attachments/v1/objects/<2hex>/<64hex>` 内容寻址、`0600`、相同字节只存一份、永不自动删除；日志里只有定位符，**不含** path / URL / base64。mini 照此，仅把根目录换成 `~/.config/minihns`（与 `provider_store` 同根）。
- **图片投影**：DSH 的持久 `ImageBlock` 只对支持图片的模型变成路由专属请求版本，纯文本模型收到**稳定占位符**，换模型不改日志只改投影；图片超 `LlmImageRequestBudget` 报 `IMAGE_OFFLOAD_REQUIRED`，并把老图换成「命名该附件 + 只读路径」的文本。mini 取「占位符」这一半，**不做** offload 与图片预算拒绝。
- **能力来源**：DSH `resolveModelInfo` 解析每个模型的 `inputModalities`，候选可带、**缺失表示未知**（不是不支持）。mini 简化为 provider 档案上的手写布尔位，缺失即不支持，代价是换模型要人手动改勾选。
- **上限**：DSH 是 20 MiB/张、20 张/消息、200 MiB/消息、64 MP、8192 边长、归一化 2048×2048。mini 无 Pillow，故收窄图片张数与总量（P4），并明确不做归一化。
- **`@path` 不是附件**：DSH 的 `@path` 只是文本 mention，绝不读文件；mini 的 `@` 提示同理，二者不混用。

## 风险与代价（摘要，全文见 design §5）

- 隐私：附件字节**落盘**在宿主配置目录（0600），并**发给第三方 provider**；日志与壳的 localStorage 都不含字节，但磁盘上可长期留存（P3 不回收）。
- 成本：图片 token 按常量估，可能低估真实计费；4 张 10 MiB 图片的 base64 请求体可达数十 MB，provider 侧可能 413。
- 安全：路径穿越面已用「id=sha256 + 不提供下载路由」消掉；恶意文件靠 MIME 白名单 + 不执行 + 尺寸上限；**图片内提示注入**无技术缓解，只能靠 UI 提示与人工审查。
- 兼容：旧日志缺 `attachments` / `vision` 必须合法；旧客户端读新日志不受影响；新客户端对旧宿主会 404，需 fail-loud。
- 沙箱：附件不在工作区内，模型只能通过 vision 看到图片；希望 `bash`/`read` 处理附件时仍要人手动放进工作区。

## 验收（三半）

mock 门禁（pytest + 覆盖率 + `mypy --strict` + ruff）、真实端点（真实视觉模型认图 + 真实非视觉模型降级）、UAT（独立代理跑与判，见 `docs/verification/composer-attachments-vision-uat.md`）。三半全过才算验收。
