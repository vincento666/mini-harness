# composer-attachments-vision：design

## 1. 结论：内核必须动，最小面如下

壳单独做不到「模型理解图片」：壳没有写文件系统的通道，宿主也没有上传端点；`content` 是 `str`（[fold.py](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/events/fold.py#L105-L119)），`_wire_messages` 只产出 `{"role","content"}`（[openai_compat.py](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/provider/openai_compat.py#L57-L106)），provider 不知道任何「该模型能不能看图」的事实。所以最小改动面是下面 12 条；**K1–K12 整体是否授权 = P1，需用户拍板**。

| # | 面 | 具体改动 | 破坏性 |
|---|---|---|---|
| K1 | 新端点 | [host.py](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/cli/host.py#L396-L433) 注册 `POST /sessions/{id}/attachments`；读流计数并落存储 | 否（加法） |
| K2 | 新存储 | 新增 `attachments.py`：`sha256` 寻址、`magic` 判定、`0600`、上限；根目录沿用 `provider_store.config_dir()` | 否 |
| K3 | 消息入口 | `_post_message`（[host.py L662-L687](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/cli/host.py#L662-L687)）接受 `attachments: [id]`；`submit_message` 加参数；`HostSession.queue: deque[QueuedMessage]`（[session/host.py L598](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/session/host.py#L598)） | 否 |
| K4 | 日志 | `user/message.payload` 追加 `attachments`；`Message.attachments`（[fold.py L185-L216](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/events/fold.py#L185-L216)）；词表不变 | 否（payload 加法） |
| K5 | 设置 | `vision: bool` 进 `SETTINGS_FIELDS`（[config/load.py L12-L42](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/config/load.py#L12-L42)）、`EffectiveSettings`、`AssemblyRequest`、`SessionSettings`、`session/start.payload`（[turn_loop.py L1145-L1172](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/loop/turn_loop.py#L1145-L1172)）、`_RESUME_SETTING_FIELDS` | 否 |
| K6 | 会话内切换 | `MODEL_SELECTION_KEYS` 加 `vision`、`ModelSelection.vision`（[session/host.py L336](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/session/host.py#L336)）；`model/request` 追加 `vision` | 否 |
| K7 | wire | `OpenAICompatProvider` 构造加 `vision` 与 `attachment_root`；`_wire_messages` 构造 `content` 数组 / 占位文本 | 是（请求形状） |
| K8 | 装配 | [assembly.py L214](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/session/assembly.py#L214) 把 `vision` 与存储根传进 provider | 否 |
| K9 | 预算 | `estimate_tokens`（[budget.py L96-L104](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/context/budget.py#L96-L104)）计入图片常量与文本附件长度 | 是（估算值） |
| K10 | provider 档案 | `ProviderRecord.vision` + `public()` + `build_record` 校验 + `_bind_provider` 注入（[provider_store.py L45-L70](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/cli/provider_store.py#L45-L70)） | 否（字段加法） |
| K11 | 冻结面判据 | `tests/test_cli_host_protocol_surface.py` 的 `FROZEN_ROUTES` 加一行 | 否 |
| K12 | 壳 | 上传意图、拖拽、标签、发送门槛、provider 表单勾选（`components` / `stores` / `runtime` / `core` 各一层） | 否 |

`protocol` 保持 `1`：新端点、payload 追加字段都属于 `host-protocol`「协议版本策略」里的加法面，没有新 durable 事件类型。

## 2. 数据与接口形状

### 2.1 上传

```http
POST /sessions/{session_id}/attachments
Content-Type: image/png
X-Attachment-Name: screenshot.png
<裸字节>
```

- `201 {"id": "<sha256hex>", "name": "screenshot.png", "mime": "image/png", "bytes": 6349}`。
- 裸字节而非 multipart：`aiohttp` 的 multipart 需要额外依赖，且 base64 会多 33%；单文件上限靠 `request.content.iter_chunked()` 自行计数，**不改全局 `REQUEST_BODY_LIMIT`（1 MiB，[host.py L90](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/cli/host.py#L90)）**，其余端点仍受 1 MiB 保护。
- 失败：`400 INVALID_ARGUMENT`（名称缺失/非法）、`404 SESSION_NOT_FOUND`、`413 ATTACHMENT_TOO_LARGE`、`415 ATTACHMENT_TYPE_UNSUPPORTED`、`429 RATE_LIMITED`（沿用 mutating 窗口）。

### 2.2 消息体

```json
{"content": "这张图里是什么？", "attachments": ["<sha256>"]}
```

- `content` 非空 **或** `attachments` 非空即可发送；两者都空仍 `400`。
- `attachments` 最多 4 个，每个 id 必须是本会话上传过的 64 位小写十六进制；未知/越权 id `400 INVALID_ARGUMENT`（不区分「不存在」与「别处的」）。
- 队列深度仍为 1，队列项从 `str` 变成 `QueuedMessage{content, attachments}`。

### 2.3 `user/message.payload`

```json
{"turn_id": "s1", "content": "…", "source": {"kind": "user"},
 "attachments": [{"id": "…", "name": "screenshot.png", "mime": "image/png", "bytes": 6349}]}
```

- 只有元数据：**无 base64、无本地路径、无 provider URL**（对齐 DSH）。
- 缺 `attachments` 的旧记录是合法历史：读取按「没有附件」处理。

### 2.4 `Message`

```python
class Attachment(BaseModel):
    id: str
    name: str
    mime: str
    bytes: int

class Message(BaseModel):
    role: str
    content: str
    attachments: list[Attachment] = Field(default_factory=list)
    …
```

`content` 仍是 `str`；parts 只在 wire 层构造。`snapshot` 用 `message.model_dump()`（[host.py L1057](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/cli/host.py#L1048-L1064)），所以壳的基线自带附件元数据。

### 2.5 设置与 provider 档案

- `providers.json` 每条记录加 `"vision": false`；`GET /providers` 的 `public()` 带 `vision`；`POST /providers` 的 `vision` 必须是布尔。
- `provider_id` 解析时注入 `vision`（与 `base_url` / `model` 同路），`POST /sessions` 与 `POST /sessions/{id}/model` 都接受。
- `session/start.payload.vision` 是创建时快照；`model/request.payload.vision` 是该轮实际值；resume 取最后一条带 `vision` 的 `model/request` → `session/start` → 缺省 `false`。

### 2.6 wire

开启视觉且附件是图片：

```json
{"role": "user", "content": [
  {"type": "text", "text": "这张图里是什么？"},
  {"type": "image_url", "image_url": {"url": "data:image/png;base64,…"}}
]}
```

关闭视觉或非图片：保持字符串 `content`，附件变成稳定占位行（顺序与附件顺序一致）：

```text
[附件 screenshot.png（image/png, 6349 字节）：当前模型未开启视觉，未发送]
```

读不到字节时占位原因改为「附件字节不可读」，**不失败整轮**（同 DSH 的投影降级思路）。文本附件在开启/未开启视觉时都内联为 `--- 附件 <name> ---` 块，单文件 ≤ 32 KiB 且单消息合计 ≤ 64 KiB，超限转占位。

## 3. 机制（谁在何时做什么）

1. **上传（壳 → 宿主）**：选中/拖入即上传，标签从 `uploading` 进 `done` 或 `error`；失败标签可移除，不阻塞其它附件。
2. **发送（壳 → 宿主）**：壳只发 id；宿主任一 id 不合法即整体 `400`，**不留半条消息**。
3. **落盘（宿主）**：`turn_loop.run_turn` 写 `user/message` 时把附件元数据一起写（[turn_loop.py L1245-L1251](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/loop/turn_loop.py#L1245-L1251)）；队列项出队时同样带。
4. **折叠（读方）**：`fold._body_message` 读 `attachments` 挂到 `Message`；旧记录缺键即空表。
5. **组请求（provider）**：每轮按该轮 `vision` 决定 parts 或占位；字节在请求前从存储读一次，不缓存跨轮。
6. **降级**：`vision=false` 的占位是确定字符串，同一附件在重放、换模型、resume 后都得到同一行——日志不变，只改投影。
7. **呈现（壳）**：用户气泡与 composer 标签都从元数据渲染（图标 + 名称 + `PNG · 6.2 KB`）；无缩略图、无预览。

## 4. 待裁决项

| 项 | 选项 | 建议 | 代价 |
|---|---|---|---|
| P1 内核授权 | 授权 K1–K12 / 不做 | 授权 | 不做则只能保留「本地标记」占位 |
| P2 文档范围 | 仅图片 / 图片+纯文本 / 全格式 | 图片+纯文本 | 纯文本内联会额外吃 token；PDF 用户会看到 415 |
| P3 存储与回收 | 全局内容寻址不回收（DSH）/ 每会话目录随删 | 全局不回收 | 孤儿与删除会话的附件长期占盘 |
| P4 上限 | DSH 原值 / 收窄 | 单文件 20 MiB、4 个/消息、40 MiB/消息 | 手机原图常 >10 MiB，可能被 413 |
| P5 能力来源 | 手写布尔 / 远端能力 / 自动探测 | 手写布尔 | 换模型后可能忘改，导致误拦或 400 |
| P6 未开视觉 | 内核占位 / 宿主报错 / 壳拦截 | 内核占位 + 壳拦截 | 两处文案要同步 |
| P7 图片计费 | 常量 1024 / 按像素 / 不估 | 常量 | 估算偏差，压缩触发线可能偏晚 |

## 5. 风险清单

| # | 风险 | 现状事实 | 应对 | 残留 |
|---|---|---|---|---|
| R1 | 大小 | 全局 body 上限 1 MiB（`REQUEST_BODY_LIMIT`） | 新端点自行流式计数，上限 20 MiB；前端先判 | 超限只有 413 文案，无断点续传 |
| R2 | 格式 | 只认扩展名的白名单不足以信任 | magic bytes 判定图片；文本按 UTF-8 + 无 NUL；其余 415 | 伪造 magic 的畸形文件仍可能进 provider；不做解码校验 |
| R3 | token 成本 | `estimate_tokens` 只算字符（[budget.py L96-L104](file:///workspace/mini-harness-3gpsedjv/src/mini_harness/context/budget.py#L96-L104)） | 图片按常量计入；文本按长度 | 与真实计费有偏差，压缩可能晚一步 |
| R4 | 压缩 | 无 Pillow | 不做缩放；只做尺寸/像素上限提示 | 大图 base64 撑大请求体，provider 可能 413 |
| R5 | 传输与缓存 | base64 内联是唯一可行路径（宿主在 loopback，provider 访问不到） | 单请求内编码一次，不写盘缓存 | 请求体膨胀约 33%；provider 侧缓存命中率下降 |
| R6 | 安全（路径） | 无下载路由，id 为内容哈希 | id 正则校验 + 只拼 `<2hex>/<64hex>` | 无（不再有用户可控路径段） |
| R7 | 安全（恶意内容/注入） | 图片里的文字会被模型当数据读 | MIME 白名单、不执行、不渲染 HTML、UI 提示「附件内容视为数据」 | **无技术缓解**：图片内提示注入仍可能影响模型行为 |
| R8 | 隐私 | 附件落盘（0600）并发给第三方 provider | 日志零字节、壳不存字节、名称只取 basename | 磁盘长期留存；provider 侧留存不可控 |
| R9 | 日志 | 日志只追加、单行 JSONL | 只写元数据，不写字节 | 大量附件会让日志行变长，但仍在单行内 |
| R10 | 视觉不支持 | `vision=false` 或非视觉模型 | 内核稳定占位；壳发送前拦截 | 用户可能不理解「为什么模型没看到」；文案必须写清 |
| R11 | 离线上传 | 上传只到本机宿主，不需要外网 | — | 远程宿主时附件要过网络，TLS 与体积叠加 |
| R12 | 沙箱可见性 | 附件不在工作区 | 明确写进规格与 UI 提示 | 想让 `bash`/`read` 处理附件需人工复制 |
| R13 | 队列 | 队列深度 1、项为字符串 | 队列项改结构体 | 旧客户端不带 `attachments` 仍可工作 |
| R14 | 兼容 | 旧日志、旧客户端 | 缺字段按空；新端点 404 时壳 fail-loud | 旧宿主 + 新壳需明确报「宿主不支持附件」 |
| R15 | 孤儿 | 上传后未发送 / 发送失败 | 内容寻址去重 | 无回收，磁盘只增 |

## 6. 分层与 seam 边界

- 存储与端点属 seam ⑥（CLI 黑盒，真实 `minihns host` 子进程）；不新增存储单测缝。
- `user/message` ↔ `Message` 属 seam ④（日志追加与折叠）；旧记录兼容用同一缝。
- wire 形状与占位属 seam ⑤（Provider 接口，注入假 HTTP 层断言请求体）。
- 预算估算属 seam ①（回合循环，`CONTEXT_WINDOW_EXCEEDED` 同路径）。
- 壳：`core/attachments.ts` 纯函数（字节格式化、类型判定、请求体拼装）用 vitest；`components` 用 RTL 断言标签/门槛；E2E 用真实 host 断言上传 → 发送 → 模型回答。
- 协议冻结面变化同步 `FROZEN_ROUTES`（K11），三方对读（规格 ↔ 测试 ↔ 路由）在 UAT 兜底。

## 7. 兼容与迁移

- 日志 `schema_version` 不变：`attachments` / `vision` 都是 payload 追加字段，旧读取方忽略、新读取方按缺省处理。
- `protocol` 保持 `1`；壳对 404 `/attachments`（旧宿主）显示「宿主不支持附件上传」，不静默降级为「本地标记」。
- `providers.json` 的 `STORE_VERSION` 仍为 `1`：缺 `vision` 视为 `false`，写回时补齐。

## 8. 分片与依赖顺序

1. **C1 上传与落盘**（K1/K2/K3/K4/K11）：端点、存储、消息体、日志、折叠。
2. **C2 视觉与 wire**（K5/K6/K7/K8/K9/K10）：设置位、provider 档案、装配、请求形状、预算。
3. **C3 壳**（K12）：拖拽/选择/标签、发送门槛、provider 勾选、E2E。

C1 不依赖 C2，可并行；C3 的视觉拦截依赖 C2 的 `ProviderView.vision`，其余依赖 C1。

## 9. 测试策略（判据钉值）

- seam ⑥：上传返回的 `id` 等于独立计算的 sha256；超过上限的流被 413 且存储目录无新文件；非图片非文本 415；`user/message.payload.attachments` 逐字段等于上传响应；队列中的第二条消息出队后附件仍在。
- seam ④：带附件的 `user/message` 折叠出 `Message.attachments`；旧记录（无键）折叠为空表且不报错；`snapshot.messages[*].attachments` 与日志一致。
- seam ⑤：`vision=true` 的请求体含 `image_url` 且 `url` 以 `data:image/png;base64,` 开头；`vision=false` 的同一消息请求体是字符串且含稳定占位行、**不含** `base64`；字节读不到时占位原因变化但仍是 200 路径。
- seam ①：4 张图让估算值增加 4096（常量 × 数量）；图片不参与字符估算。
- 壳：标签文本形如 `PNG · 6.2 KB`；未开视觉时发送按钮禁用并显示 `composer-attachment-hint`；上传失败标签可移除且不阻塞发送。
